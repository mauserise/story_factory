#!/usr/bin/env python3
"""Zero-Chromium pre-render visual invariant auditor for story_factory episodes."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT_DEFAULT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT_DEFAULT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT_DEFAULT))

from scripts.core.config_loader import (  # noqa: E402
    find_repo_root,
    load_channel_config,
    load_episode_script,
    load_visual_invariants,
)
from scripts.core.contracts import (  # noqa: E402
    ChannelConfig,
    ConfigValidationError,
    EpisodeScript,
    Scene,
    VisualInvariants,
)
from scripts.render.playwright_stage import (  # noqa: E402
    STAGE_LAYOUT_VARIANTS,
    VALID_NOTE_SLOTS,
    VALID_PROPS,
    _assets_root,
    _resolve_expression,
    _resolve_layer_prop,
    _resolve_pose,
    compute_multi_character_slots,
    compute_speech_note_rect,
    compute_stage_slots,
    compute_word_by_word_title_rect,
    resolve_layout_variant,
)
from scripts.render.theme_and_assets import (  # noqa: E402
    STICKY_STRUCTURED_LAYOUTS,
    TYPOGRAPHY_CARD_LAYOUTS,
    iter_layout_payload_offsets,
    iter_layout_payload_refs,
    resolve_scene_theme,
)


@dataclass(frozen=True)
class VisualAuditViolation:
    code: str
    location: str
    message: str

    def format(self) -> str:
        return f"[{self.code}] {self.location}: {self.message}"


def rects_overlap_area(a: dict[str, int], b: dict[str, int]) -> int:
    """Return intersection area in square pixels between two {x, y, w, h} rects."""
    ox = max(0, min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"]))
    oy = max(0, min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"]))
    return ox * oy


def _resolve_episode_script_path(target: Path) -> Path:
    if target.is_file() and target.name == "script.json":
        return target
    return target / "script.json"


def _check_slot_geometry(
    cfg: ChannelConfig,
    invariants: VisualInvariants,
) -> list[VisualAuditViolation]:
    violations: list[VisualAuditViolation] = []
    if not invariants.require_zero_slot_overlap:
        return violations

    w, h = cfg.width, cfg.height
    sl = cfg.visual_style.stage_layout
    safe_x = int(round(w * sl.safe_margin_pct / 100.0))
    safe_y = int(round(h * sl.safe_margin_pct / 100.0))
    slot_names = ("character", "prop_primary", "prop_secondary")
    for variant in STAGE_LAYOUT_VARIANTS:
        slots = compute_stage_slots(w, h, variant)
        for name in slot_names:
            r = slots[name]
            if r["x"] < 0 or r["y"] < 0 or r["x"] + r["w"] > w or r["y"] + r["h"] > h:
                violations.append(
                    VisualAuditViolation(
                        "VIS-SLOT-BOUNDS",
                        f"layout:{variant}:{name}",
                        f"Rect {r} falls outside canvas {w}x{h}",
                    )
                )
        for i, name_a in enumerate(slot_names):
            for name_b in slot_names[i + 1 :]:
                area = rects_overlap_area(slots[name_a], slots[name_b])
                if area > 0:
                    violations.append(
                        VisualAuditViolation(
                            "VIS-SLOT-OVERLAP",
                            f"layout:{variant}",
                            (
                                f"Slots {name_a} {slots[name_a]} and {name_b} {slots[name_b]} "
                                f"overlap by {area}px^2"
                            ),
                        )
                    )
        for count in (2, 3, 4):
            mc_slots = compute_multi_character_slots(w, h, count, variant)
            for idx, r in enumerate(mc_slots):
                if r["x"] < 0 or r["y"] < 0 or r["x"] + r["w"] > w or r["y"] + r["h"] > h:
                    violations.append(
                        VisualAuditViolation(
                            "VIS-SLOT-BOUNDS",
                            f"layout:{variant}:multi_{count}:char_{idx}",
                            f"Rect {r} falls outside canvas {w}x{h}",
                        )
                    )
                for p_name in ("prop_primary", "prop_secondary"):
                    area = rects_overlap_area(r, slots[p_name])
                    if area > 0:
                        violations.append(
                            VisualAuditViolation(
                                "VIS-SLOT-OVERLAP",
                                f"layout:{variant}:multi_{count}",
                                (
                                    f"Character slot {idx} {r} overlaps {p_name} "
                                    f"{slots[p_name]} by {area}px^2"
                                ),
                            )
                        )
            for i, rect_a in enumerate(mc_slots):
                for j, rect_b in enumerate(mc_slots[i + 1 :], start=i + 1):
                    area = rects_overlap_area(rect_a, rect_b)
                    if area > 0:
                        violations.append(
                            VisualAuditViolation(
                                "VIS-SLOT-OVERLAP",
                                f"layout:{variant}:multi_{count}",
                                (
                                    f"Character slots {i} {rect_a} and {j} {rect_b} "
                                    f"overlap by {area}px^2"
                                ),
                            )
                        )
        for note_slot in sorted(VALID_NOTE_SLOTS):
            nr = compute_speech_note_rect(w, h, slots, note_slot, safe_x, safe_y)
            if nr["x"] < 0 or nr["y"] < 0 or nr["x"] + nr["w"] > w or nr["y"] + nr["h"] > h:
                violations.append(
                    VisualAuditViolation(
                        "VIS-SLOT-BOUNDS",
                        f"layout:{variant}:speech_note:{note_slot}",
                        f"Rect {nr} falls outside canvas {w}x{h}",
                    )
                )
        char_note_rect = compute_speech_note_rect(w, h, slots, "character", safe_x, safe_y)
        top_min_y = int(round(h * 0.074))
        bot_max_y = int(round(h * 0.778))
        for has_callout_band in (False, True):
            tr = compute_word_by_word_title_rect(
                w, h, slots, safe_x, safe_y, has_callout_band=has_callout_band
            )
            if (
                tr["x"] < safe_x
                or tr["x"] + tr["w"] > w - safe_x
                or tr["y"] < top_min_y
                or tr["y"] + tr["h"] > bot_max_y
            ):
                violations.append(
                    VisualAuditViolation(
                        "VIS-SLOT-BOUNDS",
                        f"layout:{variant}:word_by_word_title:band_{has_callout_band}",
                        f"Rect {tr} falls outside subtitle-safe top band",
                    )
                )
            overlap_targets: list[tuple[str, dict[str, int]]] = [
                ("character", slots["character"]),
                ("speech_note:character", char_note_rect),
                ("prop_primary", slots["prop_primary"]),
                ("prop_secondary", slots["prop_secondary"]),
            ]
            for t_name, t_rect in overlap_targets:
                area = rects_overlap_area(tr, t_rect)
                if area > 0:
                    violations.append(
                        VisualAuditViolation(
                            "VIS-SLOT-OVERLAP",
                            f"layout:{variant}:word_by_word_title:band_{has_callout_band}",
                            f"Title rect {tr} overlaps {t_name} {t_rect} by {area}px^2",
                        )
                    )
    return violations


def _episode_uses_sticky_preset(episode: EpisodeScript) -> bool:
    if episode.visual_preset == "sticky_academy":
        return True
    if episode.visual_preset == "classic_stick":
        return False
    return any(s.layout_template in STICKY_STRUCTURED_LAYOUTS for s in episode.scenes)


def _audit_layout_payload_assets(
    episode: EpisodeScript,
    scene: Scene,
    cfg: ChannelConfig,
    props_dir: Path,
    stamps_dir: Path,
    bobble_dir: Path,
    overlays_dir: Path,
    chars_dir: Path,
    exprs_dir: Path,
) -> list[VisualAuditViolation]:
    violations: list[VisualAuditViolation] = []
    if scene.layout_payload is None:
        return violations
    loc = f"scene_{scene.scene_number}"

    prop_refs: set[str] = set()
    stamp_refs: set[str] = set()
    face_moods: set[str] = set()
    char_refs = []
    for kind, val in iter_layout_payload_refs(scene):
        if kind == "prop":
            prop_refs.add(val)
        elif kind == "stamp":
            stamp_refs.add(val)
        elif kind == "face_overlay":
            face_moods.add(val)
        elif kind == "character":
            char_refs.append(val)

    for prop_id in sorted(prop_refs):
        prop_svg = props_dir / f"{prop_id}.svg"
        if not prop_svg.is_file():
            violations.append(
                VisualAuditViolation(
                    "VIS-MISSING-SVG", loc, f"Missing prop SVG: {prop_svg.name}"
                )
            )
    for stamp_id in sorted(stamp_refs):
        stamp_svg = stamps_dir / f"{stamp_id}.svg"
        if not stamp_svg.is_file():
            violations.append(
                VisualAuditViolation(
                    "VIS-MISSING-SVG", loc, f"Missing stamp SVG: {stamp_svg.name}"
                )
            )
    if face_moods:
        wrapper_svg = overlays_dir / "face_overlay.svg"
        if not wrapper_svg.is_file():
            violations.append(
                VisualAuditViolation(
                    "VIS-MISSING-SVG",
                    loc,
                    f"Missing face overlay wrapper SVG: {wrapper_svg.name}",
                )
            )
        for mood in sorted(face_moods):
            mood_svg = overlays_dir / f"face_{mood}.svg"
            if not mood_svg.is_file():
                violations.append(
                    VisualAuditViolation(
                        "VIS-MISSING-SVG",
                        loc,
                        f"Missing face overlay mood SVG: {mood_svg.name}",
                    )
                )

    scene_style = resolve_scene_theme(episode, scene, cfg).character_style
    pose_fallback = _resolve_pose(scene)
    expr_fallback = _resolve_expression(scene)
    for ref in char_refs:
        ref_pose = ref.pose or pose_fallback
        ref_expr = ref.expression or expr_fallback
        expr_svg = exprs_dir / f"{ref_expr}.svg"
        if not expr_svg.is_file():
            violations.append(
                VisualAuditViolation(
                    "VIS-MISSING-SVG", loc, f"Missing character expression SVG: {expr_svg.name}"
                )
            )
        if (ref.style or scene_style) == "bobble":
            head_svg = bobble_dir / "heads" / "round_base.svg"
            if not head_svg.is_file():
                violations.append(
                    VisualAuditViolation(
                        "VIS-MISSING-SVG", loc, f"Missing bobble head SVG: {head_svg.name}"
                    )
                )
            body_name = f"{ref_pose}.svg"
            body_svg = bobble_dir / "bodies" / body_name
            if not body_svg.is_file():
                violations.append(
                    VisualAuditViolation(
                        "VIS-MISSING-SVG", loc, f"Missing bobble body SVG: {body_name}"
                    )
                )
            for me in ref.micro_emotions:
                me_svg = bobble_dir / "micro_emotions" / f"{me}.svg"
                if not me_svg.is_file():
                    violations.append(
                        VisualAuditViolation(
                            "VIS-MISSING-SVG", loc, f"Missing bobble micro-emotion SVG: {me}.svg"
                        )
                    )
        else:
            pose_svg = chars_dir / f"{ref_pose}.svg"
            if not pose_svg.is_file():
                violations.append(
                    VisualAuditViolation(
                        "VIS-MISSING-SVG", loc, f"Missing character pose SVG: {pose_svg.name}"
                    )
                )
    return violations


DUPLICATE_MICRO_EMOTION_STAMPS = frozenset({"sweat_drop", "tear"})


def _check_duplicate_micro_emotion_stamps(scene: Scene, loc: str) -> list[VisualAuditViolation]:
    """Flag scenes combining a character micro_emotion with the same stamp (sweat_drop/tear)."""
    active_micros: set[str] = set(scene.character_micro_emotions)
    for member in scene.character_cast:
        active_micros.update(member.micro_emotions)

    active_stamps: set[str] = {
        ev.stamp_id
        for ev in scene.incremental_layers
        if ev.layer_type == "stamp" and ev.stamp_id
    }

    for kind, val in iter_layout_payload_refs(scene):
        if kind == "character":
            active_micros.update(val.micro_emotions)
        elif kind == "stamp":
            active_stamps.add(val)

    duplicates = sorted((active_micros & active_stamps) & DUPLICATE_MICRO_EMOTION_STAMPS)
    return [
        VisualAuditViolation(
            "VIS-DUP-MICRO-STAMP",
            loc,
            f"Scene combines character micro_emotion {dup!r} with redundant stamp {dup!r}",
        )
        for dup in duplicates
    ]


def _check_scene_beat_offsets(scene: Scene, loc: str) -> list[VisualAuditViolation]:
    """Validate speech_notes, word_by_word_title, and layout_payload offsets on EVERY layout."""
    violations: list[VisualAuditViolation] = []
    for n_idx, note in enumerate(scene.speech_notes):
        if note.offset_sec < 0 or note.offset_sec > scene.duration_sec:
            violations.append(
                VisualAuditViolation(
                    "VIS-SPEECH-NOTE-OFFSET",
                    f"{loc}:speech_note_{n_idx}",
                    (
                        f"speech_note offset {note.offset_sec}s outside "
                        f"[0, {scene.duration_sec}s]"
                    ),
                )
            )

    if scene.word_by_word_title is not None:
        wbw_off = scene.word_by_word_title.start_offset_sec
        if wbw_off < 0 or wbw_off > scene.duration_sec:
            violations.append(
                VisualAuditViolation(
                    "VIS-WBW-TITLE-OFFSET",
                    f"{loc}:word_by_word_title",
                    (
                        f"word_by_word_title start_offset_sec {wbw_off}s outside "
                        f"[0, {scene.duration_sec}s]"
                    ),
                )
            )

    for field_path, off_sec in iter_layout_payload_offsets(scene):
        if off_sec < 0 or off_sec > scene.duration_sec:
            violations.append(
                VisualAuditViolation(
                    "VIS-LAYOUT-OFFSET",
                    f"{loc}:{field_path}",
                    (
                        f"{field_path} offset_sec {off_sec}s outside "
                        f"[0, {scene.duration_sec}s]"
                    ),
                )
            )
    return violations


def audit_episode_visuals(
    episode: EpisodeScript,
    cfg: ChannelConfig,
    invariants: VisualInvariants | None = None,
) -> list[VisualAuditViolation]:
    """Audit an EpisodeScript against single-source visual invariants and SVG asset presence."""
    inv = invariants if invariants is not None else load_visual_invariants(repo_root=cfg.repo_root)
    violations = _check_slot_geometry(cfg, inv)

    assets = _assets_root(cfg)
    chars_dir = assets / "svg" / "characters"
    bobble_dir = chars_dir / "bobble"
    exprs_dir = chars_dir / "expressions"
    props_dir = assets / "svg" / "props"
    overlays_dir = assets / "svg" / "overlays"
    stamps_dir = assets / "svg" / "stamps"

    total_scenes = len(episode.scenes)
    arrow_scenes: list[int] = []
    typography_card_scenes: list[int] = []
    prop_scene_counts: Counter[str] = Counter()

    for scene in episode.scenes:
        loc = f"scene_{scene.scene_number}"
        violations.extend(_check_duplicate_micro_emotion_stamps(scene, loc))
        violations.extend(_check_scene_beat_offsets(scene, loc))
        if scene.layout_payload is not None:
            violations.extend(
                _audit_layout_payload_assets(
                    episode,
                    scene,
                    cfg,
                    props_dir,
                    stamps_dir,
                    bobble_dir,
                    overlays_dir,
                    chars_dir,
                    exprs_dir,
                )
            )

        is_typo_card = scene.layout_template in TYPOGRAPHY_CARD_LAYOUTS
        is_sticky_structured = scene.layout_template in STICKY_STRUCTURED_LAYOUTS
        if is_typo_card:
            typography_card_scenes.append(scene.scene_number)
        if is_typo_card or is_sticky_structured:
            if any(ev.layer_type == "arrow_rough" for ev in scene.incremental_layers):
                arrow_scenes.append(scene.scene_number)
            payload_props = {
                val for kind, val in iter_layout_payload_refs(scene) if kind == "prop"
            }
            for pid in payload_props:
                prop_scene_counts[pid] += 1
        else:
            pose = _resolve_pose(scene)
            expr = _resolve_expression(scene)
            variant = resolve_layout_variant(scene, pose)
            slots = compute_stage_slots(cfg.width, cfg.height, variant)

            # bracing_pull left-character enforcement
            if inv.bracing_pull_requires_left_char and pose == "bracing_pull":
                if slots["character"]["x"] >= slots["prop_primary"]["x"]:
                    violations.append(
                        VisualAuditViolation(
                            "VIS-BRACING-PULL-SIDE",
                            loc,
                            f"bracing_pull requires character left of prop_primary in {variant!r}",
                        )
                    )

            # SVG existence checks (classic stick + optional bobble kit)
            scene_style = resolve_scene_theme(episode, scene, cfg).character_style
            stick_poses: set[str] = {pose}
            checked_exprs: set[str] = {expr}
            bobble_poses: set[str] = set()
            bobble_micros: set[str] = set()
            if scene_style == "bobble":
                bobble_poses.add(pose)
                bobble_micros.update(scene.character_micro_emotions)
            for member in scene.character_cast:
                m_style = member.style or scene_style
                m_pose = member.pose or pose
                m_expr = member.expression or expr
                checked_exprs.add(m_expr)
                if m_style == "bobble":
                    bobble_poses.add(m_pose)
                    bobble_micros.update(member.micro_emotions or scene.character_micro_emotions)
                else:
                    stick_poses.add(m_pose)
            for ev in scene.incremental_layers:
                if ev.layer_type == "pose_expression_change":
                    if ev.target_pose:
                        if scene_style == "bobble":
                            bobble_poses.add(ev.target_pose)
                        else:
                            stick_poses.add(ev.target_pose)
                    if ev.target_expression:
                        checked_exprs.add(ev.target_expression)

            for s_pose in sorted(stick_poses):
                pose_svg = chars_dir / f"{s_pose}.svg"
                if not pose_svg.is_file():
                    violations.append(
                        VisualAuditViolation(
                            "VIS-MISSING-SVG",
                            loc,
                            f"Missing character pose SVG: {pose_svg.name}",
                        )
                    )
            for c_expr in sorted(checked_exprs):
                expr_svg = exprs_dir / f"{c_expr}.svg"
                if not expr_svg.is_file():
                    violations.append(
                        VisualAuditViolation(
                            "VIS-MISSING-SVG",
                            loc,
                            f"Missing character expression SVG: {expr_svg.name}",
                        )
                    )
            if bobble_poses:
                head_svg = bobble_dir / "heads" / "round_base.svg"
                if not head_svg.is_file():
                    violations.append(
                        VisualAuditViolation(
                            "VIS-MISSING-SVG",
                            loc,
                            f"Missing bobble head SVG: {head_svg.name}",
                        )
                    )
                for b_pose in sorted(bobble_poses):
                    b_pose_svg = bobble_dir / "bodies" / f"{b_pose}.svg"
                    if not b_pose_svg.is_file():
                        violations.append(
                            VisualAuditViolation(
                                "VIS-MISSING-SVG",
                                loc,
                                f"Missing bobble body SVG: {b_pose_svg.name}",
                            )
                        )
                for b_me in sorted(bobble_micros):
                    b_me_svg = bobble_dir / "micro_emotions" / f"{b_me}.svg"
                    if not b_me_svg.is_file():
                        violations.append(
                            VisualAuditViolation(
                                "VIS-MISSING-SVG",
                                loc,
                                f"Missing bobble micro-emotion SVG: {b_me}.svg",
                            )
                        )

            # Face overlay targets & SVG checks
            face_moods_used: set[str] = set()
            for target_key, mood in scene.prop_face_overlays.items():
                if target_key not in {"primary", "secondary"} and target_key not in VALID_PROPS:
                    violations.append(
                        VisualAuditViolation(
                            "VIS-INVALID-FACE-TARGET",
                            loc,
                            (
                                f"Invalid prop_face_overlays target {target_key!r}; "
                                "must be 'primary', 'secondary', or a valid prop_id"
                            ),
                        )
                    )
                face_moods_used.add(mood)

            explicit_props = list(scene.prop_ids)
            base_props = set(explicit_props)
            scene_stage_props = set(base_props)
            referenced_props = set(base_props)
            prop_add_events: list[tuple[int, str]] = []

            has_arrow = False
            for ev_idx, ev in enumerate(scene.incremental_layers):
                if ev.layer_type == "arrow_rough":
                    has_arrow = True
                if ev.face_overlay:
                    face_moods_used.add(ev.face_overlay)
                if ev.layer_type == "stamp":
                    if not ev.stamp_id:
                        violations.append(
                            VisualAuditViolation(
                                "VIS-MISSING-STAMP-ID",
                                f"{loc}:layer_{ev_idx}",
                                "stamp layer requires explicit stamp_id",
                            )
                        )
                    else:
                        stamp_svg = stamps_dir / f"{ev.stamp_id}.svg"
                        if not stamp_svg.is_file():
                            violations.append(
                                VisualAuditViolation(
                                    "VIS-MISSING-SVG",
                                    f"{loc}:layer_{ev_idx}",
                                    f"Missing stamp SVG: {stamp_svg.name}",
                                )
                            )
                if ev.prop_id:
                    referenced_props.add(ev.prop_id)
                if ev.layer_type == "prop_add":
                    resolved_pid = (
                        ev.prop_id if ev.prop_id else _resolve_layer_prop(ev, explicit_props)
                    )
                    prop_add_events.append((ev_idx, resolved_pid))
                    if ev.prop_id or explicit_props:
                        scene_stage_props.add(resolved_pid)
                        referenced_props.add(resolved_pid)
                    if inv.forbid_duplicate_prop_add and resolved_pid in base_props:
                        violations.append(
                            VisualAuditViolation(
                                "VIS-DUP-PROP-ADD",
                                f"{loc}:layer_{ev_idx}",
                                (
                                    f"prop_add duplicates base prop_id {resolved_pid!r} "
                                    f"already in scene.prop_ids"
                                ),
                            )
                        )

            if face_moods_used:
                wrapper_svg = overlays_dir / "face_overlay.svg"
                if not wrapper_svg.is_file():
                    violations.append(
                        VisualAuditViolation(
                            "VIS-MISSING-SVG",
                            loc,
                            f"Missing face overlay wrapper SVG: {wrapper_svg.name}",
                        )
                    )
                for mood in sorted(face_moods_used):
                    mood_svg = overlays_dir / f"face_{mood}.svg"
                    if not mood_svg.is_file():
                        violations.append(
                            VisualAuditViolation(
                                "VIS-MISSING-SVG",
                                loc,
                                f"Missing face overlay mood SVG: {mood_svg.name}",
                            )
                        )

            if prop_add_events:
                added_ids = {pid for _, pid in prop_add_events}
                remaining_base_props = [p for p in explicit_props if p not in added_ids]
                if len(remaining_base_props) > 1:
                    violations.append(
                        VisualAuditViolation(
                            "VIS-DROPPED-BASE-PROP",
                            loc,
                            (
                                f"prop_add occupies prop_secondary, silently dropping base prop(s) "
                                f"{remaining_base_props[1:]!r} from scene.prop_ids"
                            ),
                        )
                    )

            if scene.column_cards is not None:
                for side in (scene.column_cards.left, scene.column_cards.right):
                    if side.prop_id:
                        referenced_props.add(side.prop_id)
                        scene_stage_props.add(side.prop_id)

            for prop_id in sorted(referenced_props):
                prop_svg = props_dir / f"{prop_id}.svg"
                if not prop_svg.is_file():
                    violations.append(
                        VisualAuditViolation(
                            "VIS-MISSING-SVG",
                            loc,
                            f"Missing prop SVG: {prop_svg.name}",
                        )
                    )

            if has_arrow:
                arrow_scenes.append(scene.scene_number)
            for pid in scene_stage_props:
                prop_scene_counts[pid] += 1

    # Skip ratio thresholds only on the tiny 3-scene CI smoke fixture
    if total_scenes > 0 and not episode.is_smoke_fixture:
        arrow_ratio = len(arrow_scenes) / float(total_scenes)
        if arrow_ratio > inv.max_arrow_scene_ratio + 1e-9:
            violations.append(
                VisualAuditViolation(
                    "VIS-ARROW-OVERUSE",
                    episode.episode_id,
                    (
                        f"arrow_rough appears in {len(arrow_scenes)}/{total_scenes} scenes "
                        f"({arrow_ratio:.1%}), exceeding max {inv.max_arrow_scene_ratio:.0%}. "
                        f"Scenes: {arrow_scenes}"
                    ),
                )
            )

        typo_ratio = len(typography_card_scenes) / float(total_scenes)
        if typo_ratio > inv.max_typography_card_ratio + 1e-9:
            violations.append(
                VisualAuditViolation(
                    "VIS-TYPO-CARD-OVERUSE",
                    episode.episode_id,
                    (
                        f"Typography cards appear in {len(typography_card_scenes)}/{total_scenes} "
                        f"scenes ({typo_ratio:.1%}), exceeding max "
                        f"{inv.max_typography_card_ratio:.0%}. Scenes: {typography_card_scenes}"
                    ),
                )
            )

        for prop_id, count in sorted(prop_scene_counts.items()):
            prop_ratio = count / float(total_scenes)
            if prop_ratio > inv.max_single_prop_ratio + 1e-9:
                violations.append(
                    VisualAuditViolation(
                        "VIS-PROP-OVERUSE",
                        f"{episode.episode_id}:prop:{prop_id}",
                        (
                            f"Prop {prop_id!r} appears in {count}/{total_scenes} scenes "
                            f"({prop_ratio:.1%}), exceeding max {inv.max_single_prop_ratio:.0%}"
                        ),
                    )
                )

    if total_scenes > 0 and _episode_uses_sticky_preset(episode):
        max_run = inv.max_consecutive_same_layout
        run_layout: str | None = None
        run_start = 0
        run_scenes: list[int] = []
        for scene in episode.scenes:
            eff_layout = scene.layout_template or "character_prop_stage"
            if eff_layout == run_layout:
                run_scenes.append(scene.scene_number)
            else:
                if run_layout is not None and len(run_scenes) > max_run:
                    violations.append(
                        VisualAuditViolation(
                            "VIS-LAYOUT-RHYTHM",
                            f"{episode.episode_id}:scenes_{run_start}_{run_scenes[-1]}",
                            (
                                f"Layout {run_layout!r} repeats for {len(run_scenes)} consecutive "
                                f"scenes ({run_scenes}), exceeding max {max_run}"
                            ),
                        )
                    )
                run_layout = eff_layout
                run_start = scene.scene_number
                run_scenes = [scene.scene_number]
        if run_layout is not None and len(run_scenes) > max_run:
            violations.append(
                VisualAuditViolation(
                    "VIS-LAYOUT-RHYTHM",
                    f"{episode.episode_id}:scenes_{run_start}_{run_scenes[-1]}",
                    (
                        f"Layout {run_layout!r} repeats for {len(run_scenes)} consecutive "
                        f"scenes ({run_scenes}), exceeding max {max_run}"
                    ),
                )
            )

    return violations


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Pre-render visual invariant auditor for story_factory episodes. "
            "Reads thresholds from config/visual_invariants.json with zero Chromium dependency."
        )
    )
    parser.add_argument(
        "--episode",
        type=Path,
        required=True,
        help="Path to episode directory or script.json.",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=None,
        help="Optional repository root override.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit violations as a JSON array instead of plain text.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    root = (args.repo_root or find_repo_root(args.episode)).resolve()
    ep_target = args.episode if args.episode.is_absolute() else (Path.cwd() / args.episode)
    script_path = _resolve_episode_script_path(ep_target.resolve())

    try:
        cfg = load_channel_config(repo_root=root)
        invariants = load_visual_invariants(repo_root=root)
        episode = load_episode_script(script_path, repo_root=root)
    except ConfigValidationError as exc:
        print(f"FAIL [VIS-CONFIG] {exc}", file=sys.stderr)
        return 1

    violations = audit_episode_visuals(episode, cfg, invariants)
    if args.json:
        payload = [
            {"code": v.code, "location": v.location, "message": v.message} for v in violations
        ]
        print(json.dumps(payload, indent=2))
        return 1 if violations else 0

    if violations:
        for v in violations:
            print(f"FAIL {v.format()}", file=sys.stderr)
        print(
            f"Visual audit FAILED for {episode.episode_id} with {len(violations)} violation(s).",
            file=sys.stderr,
        )
        return 1

    print(
        f"Visual audit PASSED for {episode.episode_id} "
        f"({len(episode.scenes)} scenes, 0 violations)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
