"""Deterministic per-scene SHA-256 hash cache and partial --reroll-scenes manager."""

from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

from scripts.core.contracts import (
    ChannelConfig,
    EpisodeScript,
    Scene,
    SceneAudioTiming,
    WordTimestamp,
)
from scripts.render.contact_sheet import parse_scene_selection

SCENE_CACHE_SCHEMA_VERSION = "4.0.0"

_BUNDLED_FONT_FILES = (
    "Fredoka-SemiBold.woff2",
    "Fredoka-Bold.woff2",
    "Fredoka-Variable.ttf",
)
_VALID_CHARACTER_STYLES = frozenset({"stick", "bobble"})
_VALID_POSES = frozenset(
    {
        "standing_explain",
        "bracing_pull",
        "pointing_callout",
        "leaning_inspect",
        "head_scratch",
        "arms_crossed_skeptic",
        "straining_lift",
    }
)
_VALID_EXPRESSIONS = frozenset(
    {"curious", "worried", "shocked", "realization", "calm", "confident"}
)


def parse_reroll_scenes(spec: str | None, total_scenes: int) -> set[int]:
    """Parse --reroll-scenes comma/range spec (e.g. '2,5,10-12') reusing contact_sheet parser."""
    if spec is None or not spec.strip():
        return set()
    parsed = parse_scene_selection(spec, total_scenes)
    return set(parsed) if parsed is not None else set()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _assets_root(cfg: ChannelConfig) -> Path:
    candidate = cfg.repo_root / "assets"
    if candidate.is_dir():
        return candidate
    return Path(__file__).resolve().parents[2] / "assets"


def _infer_trait_kind(desc: str) -> str | None:
    low = desc.lower()
    for candidate in ("tie", "glasses", "hat", "scarf"):
        if candidate in low:
            return candidate
    return None


def _resolve_scene_pose_fallback(scene: Scene) -> str:
    if scene.character_pose in _VALID_POSES:
        return scene.character_pose
    text = f"{scene.stage_spec} {scene.block_role}".lower()
    if "pull" in text or "brace" in text or "anchor" in text:
        return "bracing_pull"
    if "point" in text:
        return "pointing_callout"
    if "compar" in text or "inspect" in text or "look" in text:
        return "leaning_inspect"
    if "strain" in text or "lift" in text or "heavy" in text:
        return "straining_lift"
    if "skeptic" in text or "doubt" in text:
        return "arms_crossed_skeptic"
    if "confus" in text or "scratch" in text or "why" in text:
        return "head_scratch"
    return "standing_explain"


def _resolve_scene_expr_fallback(scene: Scene) -> str:
    if scene.character_expression in _VALID_EXPRESSIONS:
        return scene.character_expression
    text = f"{scene.stage_spec} {scene.block_role}".lower()
    if "shock" in text or "surpris" in text:
        return "shocked"
    if "anchor" in text or "trap" in text or "worr" in text or "stress" in text:
        return "worried"
    if "realiz" in text or "aha" in text or "twist" in text:
        return "realization"
    if "calm" in text or "shift" in text:
        return "calm"
    if "confid" in text or "bridge" in text:
        return "confident"
    return "curious"


def collect_scene_asset_paths(
    episode: EpisodeScript,
    scene: Scene,
    cfg: ChannelConfig,
) -> list[Path]:
    """Collect all existing JS, font, and SVG asset paths that affect a scene render."""
    assets_dir = _assets_root(cfg)
    chars_dir = assets_dir / "svg" / "characters"
    bobble_dir = chars_dir / "bobble"
    exprs_dir = chars_dir / "expressions"
    props_dir = assets_dir / "svg" / "props"
    stamps_dir = assets_dir / "svg" / "stamps"
    overlays_dir = assets_dir / "svg" / "overlays"
    traits_dir = assets_dir / "svg" / "traits"

    found: set[Path] = set()

    def _add(path: Path) -> None:
        if path.is_file():
            found.add(path.resolve())

    # Always include shared rough helper and bundled fonts
    _add(assets_dir / "js" / "rough_stage.js")
    for fname in _BUNDLED_FONT_FILES:
        _add(assets_dir / "fonts" / fname)

    default_style = (
        scene.character_style
        if scene.character_style in _VALID_CHARACTER_STYLES
        else (
            cfg.visual_style.characters.style
            if cfg.visual_style.characters.style in _VALID_CHARACTER_STYLES
            else "stick"
        )
    )
    default_pose = _resolve_scene_pose_fallback(scene)
    default_expr = _resolve_scene_expr_fallback(scene)

    prop_ids: set[str] = set(scene.prop_ids)
    stamp_ids: set[str] = set()
    face_moods: set[str] = set(scene.prop_face_overlays.values())
    styles_used: set[str] = {default_style}
    poses_used: set[str] = {default_pose}
    exprs_used: set[str] = {default_expr}
    micros_used: set[str] = set(scene.character_micro_emotions)
    char_ids_used: set[str] = set(scene.characters_in_scene)

    for member in scene.character_cast:
        if member.character_id:
            char_ids_used.add(member.character_id)
        if member.style in _VALID_CHARACTER_STYLES:
            styles_used.add(member.style)
        if member.pose in _VALID_POSES:
            poses_used.add(member.pose)
        if member.expression in _VALID_EXPRESSIONS:
            exprs_used.add(member.expression)
        micros_used.update(member.micro_emotions)

    for ev in scene.incremental_layers:
        if ev.prop_id:
            prop_ids.add(ev.prop_id)
        elif ev.layer_type == "icon":
            prop_ids.add("warning_stamp")
        elif ev.layer_type == "prop_add":
            prop_ids.update({"iron_anchor", "credit_statement"})
        if ev.stamp_id:
            stamp_ids.add(ev.stamp_id)
        elif ev.layer_type == "stamp":
            stamp_ids.add("check")
        if ev.face_overlay:
            face_moods.add(ev.face_overlay)
        if ev.target_pose in _VALID_POSES:
            poses_used.add(ev.target_pose)
        if ev.target_expression in _VALID_EXPRESSIONS:
            exprs_used.add(ev.target_expression)

    if scene.column_cards is not None:
        for side in (scene.column_cards.left, scene.column_cards.right):
            if side.prop_id:
                prop_ids.add(side.prop_id)

    payload = scene.layout_payload
    if payload is not None:
        for item in payload.items:
            if item.prop_id:
                prop_ids.add(item.prop_id)
            if item.stamp_id:
                stamp_ids.add(item.stamp_id)
        for col in (payload.left, payload.right):
            if col is None:
                continue
            if col.prop_id:
                prop_ids.add(col.prop_id)
            if col.stamp_id:
                stamp_ids.add(col.stamp_id)
            if col.quantity_grid is not None and col.quantity_grid.prop_id:
                prop_ids.add(col.quantity_grid.prop_id)
            if col.quantity_grid is not None and col.quantity_grid.face_overlay:
                face_moods.add(col.quantity_grid.face_overlay)
        for node in payload.nodes:
            if node.prop_id:
                prop_ids.add(node.prop_id)
            if node.stamp_id:
                stamp_ids.add(node.stamp_id)
        if payload.center is not None and payload.center.prop_id:
            prop_ids.add(payload.center.prop_id)
        for spoke in payload.spokes:
            if spoke.prop_id:
                prop_ids.add(spoke.prop_id)
            if spoke.stamp_id:
                stamp_ids.add(spoke.stamp_id)
        for term in (*payload.lhs, *((payload.rhs,) if payload.rhs is not None else ())):
            if term.prop_id:
                prop_ids.add(term.prop_id)
            if term.stamp_id:
                stamp_ids.add(term.stamp_id)
        for st in payload.stamps:
            stamp_ids.add(st.stamp_id)
        for ref in (
            payload.character,
            payload.center.character if payload.center is not None else None,
        ):
            if ref is None:
                continue
            styles_used.add(ref.style if ref.style in _VALID_CHARACTER_STYLES else "bobble")
            if ref.character_id:
                char_ids_used.add(ref.character_id)
            if ref.pose in _VALID_POSES:
                poses_used.add(ref.pose)
            if ref.expression in _VALID_EXPRESSIONS:
                exprs_used.add(ref.expression)
            micros_used.update(ref.micro_emotions)

    # Structured layouts default to bobble when showing a character
    if scene.layout_template in {"chalkboard_stage", "numbered_list_stage", "hub_spoke_stage"}:
        styles_used.add("bobble")

    # Include default fallback prop assets for scenes without explicit prop_ids
    if not prop_ids:
        prop_ids.update({"credit_statement", "coin_stack"})

    for pid in sorted(prop_ids):
        _add(props_dir / f"{pid}.svg")
    for sid in sorted(stamp_ids):
        _add(stamps_dir / f"{sid}.svg")
    if face_moods:
        _add(overlays_dir / "face_overlay.svg")
        for mood in sorted(face_moods):
            _add(overlays_dir / f"face_{mood}.svg")

    if "stick" in styles_used:
        for pose in sorted(poses_used):
            _add(chars_dir / f"{pose}.svg")
    if "bobble" in styles_used:
        _add(bobble_dir / "heads" / "round_base.svg")
        for pose in sorted(poses_used):
            _add(bobble_dir / "bodies" / f"{pose}.svg")
        for me in sorted(micros_used):
            _add(bobble_dir / "micro_emotions" / f"{me}.svg")
    for expr in sorted(exprs_used):
        _add(exprs_dir / f"{expr}.svg")

    all_chars = (*episode.characters.core_recurring, *episode.characters.supporting)
    if not char_ids_used and episode.characters.core_recurring:
        char_ids_used.add(episode.characters.core_recurring[0].character_id)
    for cdef in all_chars:
        if cdef.character_id in char_ids_used:
            tkind = _infer_trait_kind(cdef.distinct_visual_trait)
            if tkind:
                _add(traits_dir / f"{tkind}.svg")

    return sorted(found, key=lambda p: p.as_posix())


def compute_scene_cache_hash(
    episode: EpisodeScript,
    scene: Scene,
    cfg: ChannelConfig,
    *,
    timing: SceneAudioTiming,
    remapped_offsets: Sequence[float],
    scene_words: Sequence[WordTimestamp],
    encoder_args: Sequence[str],
    ken_burns_direction: str | None = None,
) -> str:
    """Compute a deterministic SHA-256 hex digest covering all scene render inputs."""
    repo_root = cfg.repo_root.resolve()
    asset_hashes: dict[str, str] = {}
    for asset_path in collect_scene_asset_paths(episode, scene, cfg):
        try:
            rel_key = asset_path.relative_to(repo_root).as_posix()
        except ValueError:
            rel_key = asset_path.as_posix()
        asset_hashes[rel_key] = _sha256_file(asset_path)

    section_card_index: int | None = None
    if scene.layout_template == "section_card":
        section_card_index = max(
            1,
            sum(
                1
                for s in episode.scenes
                if s.layout_template == "section_card" and s.scene_number <= scene.scene_number
            ),
        )

    payload: dict[str, Any] = {
        "schema_version": SCENE_CACHE_SCHEMA_VERSION,
        "episode_visual_context": {
            "episode_id": episode.episode_id,
            "visual_preset": episode.visual_preset,
            "visual_lock": dataclasses.asdict(episode.visual_lock),
            "characters": dataclasses.asdict(episode.characters),
            "section_card_index": section_card_index,
        },
        "scene": dataclasses.asdict(scene),
        "timing_local": {
            "scene_number": timing.scene_number,
            "speech_duration_sec": round(timing.speech_duration_sec, 4),
            "tail_pad_sec": round(timing.tail_pad_sec, 4),
            "silent_pause_sec": round(timing.silent_pause_sec, 4),
            "total_duration_sec": round(timing.total_duration_sec, 4),
            "frame_count": int(timing.frame_count),
            "remapped_offsets": [round(float(x), 4) for x in remapped_offsets],
            "word_timestamps": [
                [
                    wt.word,
                    round(wt.start_sec - timing.start_sec, 4),
                    round(wt.end_sec - timing.start_sec, 4),
                ]
                for wt in scene_words
            ],
        },
        "ken_burns_direction": ken_burns_direction,
        "visual_style": dataclasses.asdict(cfg.visual_style),
        "kinetic_callout_max_words": cfg.voice_profile.subtitles.kinetic_callout_max_words,
        "encoder_args": list(encoder_args),
        "assets": asset_hashes,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class CacheStats:
    cached: int
    rendered: int
    rerolled: int
    enabled: bool
    cache_dir: str

    def summary_line(self) -> str:
        return f"cached: {self.cached}, rendered: {self.rendered}, rerolled: {self.rerolled}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "cached": self.cached,
            "rendered": self.rendered,
            "rerolled": self.rerolled,
            "enabled": self.enabled,
            "cache_dir": self.cache_dir,
            "summary": self.summary_line(),
        }


class SceneCache:
    """Content-addressed per-scene MP4 cache with atomic writes and JSON manifest."""

    def __init__(self, cache_dir: Path, *, enabled: bool = True) -> None:
        self.cache_dir = cache_dir
        self.enabled = enabled
        self.clips_dir = cache_dir / "clips"
        self.manifest_path = cache_dir / "manifest.json"
        self._manifest: dict[str, Any] = self._load_manifest() if enabled else self._empty_doc()

    @staticmethod
    def _empty_doc() -> dict[str, Any]:
        return {"schema_version": SCENE_CACHE_SCHEMA_VERSION, "entries": {}}

    def _load_manifest(self) -> dict[str, Any]:
        if not self.manifest_path.is_file():
            return self._empty_doc()
        try:
            raw = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return self._empty_doc()
        if (
            not isinstance(raw, dict)
            or raw.get("schema_version") != SCENE_CACHE_SCHEMA_VERSION
            or not isinstance(raw.get("entries"), dict)
        ):
            return self._empty_doc()
        return raw

    def _save_manifest(self) -> None:
        if not self.enabled:
            return
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=".manifest_", suffix=".json", dir=self.cache_dir)
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(self._manifest, fh, indent=2, sort_keys=True)
                fh.write("\n")
            os.replace(tmp_path, self.manifest_path)
        finally:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)

    @staticmethod
    def _entry_key(episode_id: str, scene_number: int) -> str:
        return f"{episode_id}:scene_{scene_number:03d}"

    def clip_path_for_hash(self, scene_hash: str) -> Path:
        return self.clips_dir / f"{scene_hash}.mp4"

    def lookup(
        self,
        episode_id: str,
        scene_number: int,
        scene_hash: str,
        *,
        expected_frame_count: int,
        force_reroll: bool = False,
    ) -> Path | None:
        """Return cached MP4 Path when valid and not forced to reroll, else None."""
        if not self.enabled or force_reroll:
            return None
        clip_path = self.clip_path_for_hash(scene_hash)
        if not clip_path.is_file() or clip_path.stat().st_size <= 0:
            return None
        entry = self._manifest["entries"].get(self._entry_key(episode_id, scene_number))
        if isinstance(entry, dict):
            if entry.get("hash") == scene_hash:
                if int(entry.get("frame_count", expected_frame_count)) != expected_frame_count:
                    return None
        return clip_path

    def store(
        self,
        episode_id: str,
        scene_number: int,
        scene_hash: str,
        source_mp4: Path,
        *,
        frame_count: int,
        duration_sec: float,
        encoder_args: Sequence[str],
    ) -> Path:
        """Atomically store a rendered scene MP4 and update the cache manifest."""
        if not self.enabled:
            return source_mp4
        self.clips_dir.mkdir(parents=True, exist_ok=True)
        dest = self.clip_path_for_hash(scene_hash)
        fd, tmp_name = tempfile.mkstemp(prefix=".clip_", suffix=".mp4", dir=self.clips_dir)
        os.close(fd)
        tmp_path = Path(tmp_name)
        try:
            shutil.copy2(source_mp4, tmp_path)
            os.replace(tmp_path, dest)
        finally:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
        self._manifest["entries"][self._entry_key(episode_id, scene_number)] = {
            "hash": scene_hash,
            "clip": dest.name,
            "frame_count": int(frame_count),
            "duration_sec": round(float(duration_sec), 6),
            "encoder_args": list(encoder_args),
        }
        self._save_manifest()
        return dest
