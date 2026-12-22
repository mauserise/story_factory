#!/usr/bin/env python3
"""Zero-Chromium pre-render visual invariant auditor for story_factory episodes."""

from __future__ import annotations

import argparse
import json
import re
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
    _resolve_impact_text_beats,
    _resolve_layer_prop,
    _resolve_pose,
    _resolve_rapid_word_flash_beats,
    _resolve_section_card_beats,
    _resolve_word_by_word_title_beats,
    compute_multi_character_slots,
    compute_speech_note_rect,
    compute_stage_slots,
    compute_type_d_beats,
    compute_word_by_word_title_rect,
    pose_swap_feasible,
    resolve_layout_variant,
)
from scripts.render.sticker_library import (  # noqa: E402
    LEGACY_TO_PILL_BOBBLE_POSE,
    get_sticker_path,
)
from scripts.render.sticky_layouts import (  # noqa: E402
    compute_evidence_card_beats,
    compute_split_divider_beats,
)
from scripts.render.theme_and_assets import (  # noqa: E402
    STICKY_STRUCTURED_LAYOUTS,
    STICKY_VISUAL_PRESETS,
    TYPOGRAPHY_CARD_LAYOUTS,
    iter_layout_payload_offsets,
    iter_layout_payload_refs,
    resolve_scene_theme,
)

RETENTION_V2_CODES = frozenset(
    {
        "VIS-RAPID-FLASH-DURATION",
        "VIS-RENDERED-HOLD",
        "VIS-DUP-CALLOUT-TEXT",
        "VIS-SPEECH-NOTE-ECHO",
    }
)
_SEMANTIC_TOKEN_RE = re.compile(r"[a-z0-9]+")
_ECHO_STOP_WORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "but",
        "by",
        "for",
        "from",
        "had",
        "has",
        "have",
        "he",
        "her",
        "his",
        "in",
        "is",
        "it",
        "its",
        "just",
        "me",
        "my",
        "not",
        "of",
        "on",
        "or",
        "our",
        "out",
        "she",
        "so",
        "that",
        "the",
        "their",
        "them",
        "then",
        "they",
        "this",
        "to",
        "up",
        "us",
        "was",
        "we",
        "were",
        "what",
        "when",
        "who",
        "why",
        "will",
        "with",
        "you",
        "your",
    }
)


@dataclass(frozen=True)
class VisualAuditViolation:
    code: str
    location: str
    message: str
    severity: str = "error"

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
    if episode.visual_preset in STICKY_VISUAL_PRESETS:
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
            sticker_svg = get_sticker_path(prop_id, repo_root=cfg.repo_root)
            if sticker_svg is None or not sticker_svg.is_file():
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
    pill_bobble_dir = chars_dir / "pill_bobble"
    for ref in char_refs:
        ref_style = ref.style or scene_style
        ref_pose = ref.pose or pose_fallback
        ref_expr = ref.expression or expr_fallback
        if ref_style == "pill_bobble":
            eff_pose = (
                ref.pose
                if ref.pose is not None
                else LEGACY_TO_PILL_BOBBLE_POSE.get(ref_pose, ref_pose)
            )
            pb_svg = pill_bobble_dir / f"{eff_pose}.svg"
            if not pb_svg.is_file():
                violations.append(
                    VisualAuditViolation(
                        "VIS-MISSING-SVG", loc, f"Missing pill_bobble pose SVG: {pb_svg.name}"
                    )
                )
            continue
        expr_svg = exprs_dir / f"{ref_expr}.svg"
        if not expr_svg.is_file():
            violations.append(
                VisualAuditViolation(
                    "VIS-MISSING-SVG", loc, f"Missing character expression SVG: {expr_svg.name}"
                )
            )
        if ref_style == "bobble":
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
        if note.exit_offset_sec is not None and (
            note.exit_offset_sec <= note.offset_sec
            or note.exit_offset_sec > scene.duration_sec
        ):
            violations.append(
                VisualAuditViolation(
                    "VIS-SPEECH-NOTE-OFFSET",
                    f"{loc}:speech_note_{n_idx}",
                    (
                        f"speech_note exit_offset_sec {note.exit_offset_sec}s must satisfy "
                        f"{note.offset_sec}s < exit_offset_sec <= {scene.duration_sec}s"
                    ),
                )
            )

    for ev_idx, ev in enumerate(scene.incremental_layers):
        if ev.exit_offset_sec is not None and (
            ev.exit_offset_sec <= ev.offset_sec or ev.exit_offset_sec > scene.duration_sec
        ):
            violations.append(
                VisualAuditViolation(
                    "VIS-LAYOUT-OFFSET",
                    f"{loc}:incremental_layers[{ev_idx}]",
                    (
                        f"incremental_layers[{ev_idx}] exit_offset_sec {ev.exit_offset_sec}s "
                        f"must satisfy {ev.offset_sec}s < exit_offset_sec <= {scene.duration_sec}s"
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


def _normalize_semantic(text: str) -> str:
    return " ".join(_SEMANTIC_TOKEN_RE.findall(text.lower()))


def _semantic_tokens(text: str, *, drop_stopwords: bool = False) -> set[str]:
    tokens = _SEMANTIC_TOKEN_RE.findall(text.lower())
    if drop_stopwords:
        return {t for t in tokens if t not in _ECHO_STOP_WORDS}
    return set(tokens)


def _jaccard_ratio(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    union = a | b
    return len(a & b) / float(len(union)) if union else 0.0


def _even_step_sec(duration_sec: float, count: int, *, start_sec: float = 0.25) -> list[float]:
    if count <= 0:
        return []
    usable = max(0.6, duration_sec - start_sec - 0.55)
    step = usable / float(max(1, count))
    return [start_sec + idx * step for idx in range(count)]


def _pick_rendered_sec(
    explicit_sec: float | None,
    idx: int,
    ev_offsets: list[float],
    even_secs: list[float],
    duration_sec: float,
) -> float:
    if explicit_sec is not None:
        val = max(0.0, float(explicit_sec))
    elif idx < len(ev_offsets):
        val = ev_offsets[idx]
    elif idx < len(even_secs):
        val = even_secs[idx]
    else:
        val = idx * 0.55
    return min(max(0.0, duration_sec - 0.35), max(0.0, val))


def compute_rendered_beat_offsets_sec(
    episode: EpisodeScript,
    scene: Scene,
    cfg: ChannelConfig,
) -> list[float]:
    """Compute actual rendered visual beat timestamps in [0, scene.duration_sec].

    Structured layouts use payload beat schedules (NOT unrendered incremental_layers),
    falling back to incremental_layers only when the renderer itself falls back.
    Stage layouts ignore no-op kinetic_callout events whose label repeats the active callout.
    """
    theme = resolve_scene_theme(episode, scene, cfg)
    dur = max(0.0, float(scene.duration_sec))
    beats: list[float] = [0.0]
    ev_offsets = [max(0.0, float(ev.offset_sec)) for ev in scene.incremental_layers]
    layout = scene.layout_template

    if layout == "rapid_word_flash":
        for b in _resolve_rapid_word_flash_beats(scene, duration_sec=dur):
            beats.append(max(0.0, min(dur, b["offset_ms"] / 1000.0)))
        return sorted(set(round(t, 4) for t in beats))

    if layout == "section_card":
        _, sec_beats = _resolve_section_card_beats(scene)
        for b in sec_beats:
            beats.append(max(0.0, min(dur, b["offset_ms"] / 1000.0)))
        return sorted(set(round(t, 4) for t in beats))

    if layout == "impact_text":
        for b in _resolve_impact_text_beats(scene):
            beats.append(max(0.0, min(dur, b["offset_ms"] / 1000.0)))
        return sorted(set(round(t, 4) for t in beats))

    if layout in STICKY_STRUCTURED_LAYOUTS:
        payload = scene.layout_payload
        if layout in {"chalkboard_stage", "numbered_list_stage"}:
            if payload is not None and payload.items:
                even_secs = _even_step_sec(dur, len(payload.items[:6]), start_sec=0.35)
                for idx, item in enumerate(payload.items[:6]):
                    beats.append(
                        _pick_rendered_sec(item.offset_sec, idx, ev_offsets, even_secs, dur)
                    )
            else:
                beats.extend(min(dur, t) for t in ev_offsets)
        elif layout == "split_divider_stage":
            split_plan = compute_split_divider_beats(scene, duration_sec=dur)
            for t_ms in split_plan["all_beats_ms"]:
                beats.append(min(dur, float(t_ms) / 1000.0))
        elif layout == "flow_diagram_stage":
            if payload is not None and payload.nodes:
                nodes = list(payload.nodes[:4])
                even_secs = _even_step_sec(dur, len(nodes), start_sec=0.20)
                node_secs = [
                    _pick_rendered_sec(n.offset_sec, idx, ev_offsets, even_secs, dur)
                    for idx, n in enumerate(nodes)
                ]
                beats.extend(node_secs)
                for ei, edge in enumerate(payload.edges):
                    if edge.offset_sec is not None:
                        beats.append(min(max(0.0, dur - 0.35), max(0.0, float(edge.offset_sec))))
                    elif ei + 1 < len(node_secs):
                        beats.append(max(0.0, node_secs[ei + 1] - 0.12))
            else:
                beats.extend(min(dur, t) for t in ev_offsets)
        elif layout == "hub_spoke_stage":
            if payload is not None and payload.spokes:
                spokes = list(payload.spokes[:6])
                even_secs = _even_step_sec(dur, len(spokes), start_sec=0.35)
                for idx, sp in enumerate(spokes):
                    beats.append(_pick_rendered_sec(sp.offset_sec, idx, ev_offsets, even_secs, dur))
            else:
                beats.extend(min(dur, t) for t in ev_offsets)
        elif layout == "equation_stage":
            if payload is not None and (payload.lhs or payload.rhs is not None or payload.stamps):
                lhs_terms = list(payload.lhs[:2])
                total_slots = len(lhs_terms) + 1 + (1 if payload.stamps else 0)
                even_secs = _even_step_sec(dur, total_slots, start_sec=0.20)
                for idx, term in enumerate(lhs_terms):
                    t_s = _pick_rendered_sec(term.offset_sec, idx, ev_offsets, even_secs, dur)
                    beats.append(t_s)
                if payload.rhs is not None:
                    rhs_idx = len(lhs_terms)
                    rhs_s = _pick_rendered_sec(
                        payload.rhs.offset_sec, rhs_idx, ev_offsets, even_secs, dur
                    )
                    beats.append(rhs_s)
                for st in payload.stamps[:4]:
                    if st.offset_sec is not None:
                        beats.append(min(max(0.0, dur - 0.35), max(0.0, float(st.offset_sec))))
            else:
                beats.extend(min(dur, t) for t in ev_offsets)
        elif layout == "evidence_card":
            ev_plan = compute_evidence_card_beats(scene, duration_sec=dur)
            for t_ms in ev_plan["all_beats_ms"]:
                beats.append(min(dur, float(t_ms) / 1000.0))
        elif layout == "media_spotlight":
            from scripts.render.media_cards import compute_media_spotlight_beats

            ms_plan = compute_media_spotlight_beats(scene, duration_sec=dur)
            for t_ms in ms_plan["all_beats_ms"]:
                beats.append(min(dur, float(t_ms) / 1000.0))
        return sorted(set(round(t, 4) for t in beats))

    if scene.motion_tier == "type_C":
        hold_sec = float(cfg.visual_style.motion_tiers.type_C_min_hold_sec)
        draw_sec = max(0.4, dur - hold_sec)
        t_cur = 0.0
        while t_cur < draw_sec:
            beats.append(min(dur, t_cur))
            t_cur += 1.0
        beats.append(min(dur, draw_sec))
        return sorted(set(round(t, 4) for t in beats))

    if scene.motion_tier == "type_D":
        d_plan = compute_type_d_beats(scene, cfg, duration_sec=dur)
        for t_ms in d_plan["all_beats_ms"]:
            beats.append(min(dur, float(t_ms) / 1000.0))
        return sorted(set(round(t, 4) for t in beats))

    # Stage layouts: ignore no-op kinetic_callout duplicating already displayed callout
    active_callout_norm = (
        _normalize_semantic(scene.kinetic_callouts[0])
        if (theme.show_callout_pill and scene.kinetic_callouts)
        else ""
    )
    for ev in scene.incremental_layers:
        t_ev = max(0.0, min(dur, float(ev.offset_sec)))
        if ev.layer_type == "kinetic_callout":
            if not theme.show_callout_pill:
                continue
            lbl_norm = _normalize_semantic(ev.label or "")
            if not lbl_norm or lbl_norm == active_callout_norm:
                continue
            active_callout_norm = lbl_norm
            beats.append(t_ev)
        elif (
            ev.layer_type == "pose_expression_change"
            and not theme.show_callout_pill
            and not pose_swap_feasible(scene, ev)
        ):
            continue
        else:
            beats.append(t_ev)
        if ev.exit_offset_sec is not None and ev.offset_sec < ev.exit_offset_sec <= dur:
            beats.append(min(dur, float(ev.exit_offset_sec)))
    for note in scene.speech_notes:
        if note.text.strip():
            beats.append(max(0.0, min(dur, float(note.offset_sec))))
            if note.exit_offset_sec is not None and note.offset_sec < note.exit_offset_sec <= dur:
                beats.append(min(dur, float(note.exit_offset_sec)))
    if scene.word_by_word_title is not None:
        wbw_beats = _resolve_word_by_word_title_beats(
            scene, scene.word_by_word_title, duration_sec=dur
        )
        for wb in wbw_beats:
            beats.append(max(0.0, min(dur, wb["offset_ms"] / 1000.0)))
    return sorted(set(round(t, 4) for t in beats))


def _check_retention_invariants(
    episode: EpisodeScript,
    scene: Scene,
    cfg: ChannelConfig,
    inv: VisualInvariants,
    *,
    severity: str,
) -> list[VisualAuditViolation]:
    findings: list[VisualAuditViolation] = []
    loc = f"scene_{scene.scene_number}"

    # 1. VIS-RAPID-FLASH-DURATION
    if (
        scene.layout_template == "rapid_word_flash"
        and scene.duration_sec > inv.max_rapid_word_flash_sec + 1e-9
    ):
        findings.append(
            VisualAuditViolation(
                "VIS-RAPID-FLASH-DURATION",
                loc,
                (
                    f"rapid_word_flash duration {scene.duration_sec:.2f}s exceeds "
                    f"max {inv.max_rapid_word_flash_sec:.2f}s"
                ),
                severity=severity,
            )
        )

    # 2. VIS-RENDERED-HOLD
    rendered_beats = compute_rendered_beat_offsets_sec(episode, scene, cfg)
    timeline = sorted(set([0.0, *rendered_beats, float(scene.duration_sec)]))
    if len(timeline) >= 2:
        max_gap = max(b - a for a, b in zip(timeline, timeline[1:]))
        if max_gap > inv.max_rendered_hold_sec + 1e-9:
            findings.append(
                VisualAuditViolation(
                    "VIS-RENDERED-HOLD",
                    loc,
                    (
                        f"Max rendered static hold {max_gap:.2f}s exceeds "
                        f"max {inv.max_rendered_hold_sec:.2f}s "
                        f"(rendered_beats={rendered_beats})"
                    ),
                    severity=severity,
                )
            )

    # 3. VIS-DUP-CALLOUT-TEXT
    emitted_dup_pairs: set[tuple[str, str]] = set()
    if scene.incremental_layers and scene.kinetic_callouts:
        l0 = scene.incremental_layers[0]
        if l0.label and _normalize_semantic(l0.label) == _normalize_semantic(
            scene.kinetic_callouts[0]
        ):
            findings.append(
                VisualAuditViolation(
                    "VIS-DUP-CALLOUT-TEXT",
                    f"{loc}:layer_0",
                    (
                        f"incremental_layers[0].label {l0.label!r} duplicates "
                        f"kinetic_callouts[0] {scene.kinetic_callouts[0]!r} (no-op first beat)"
                    ),
                    severity=severity,
                )
            )
            emitted_dup_pairs.add(("layer0", "callout0"))

    channels: list[tuple[str, str, set[str]]] = []
    if scene.word_by_word_title is not None and scene.word_by_word_title.text.strip():
        wbw_txt = scene.word_by_word_title.text.strip()
        channels.append(("word_by_word_title", wbw_txt, _semantic_tokens(wbw_txt)))
    for n_idx, note in enumerate(scene.speech_notes):
        if note.text.strip():
            nt = note.text.strip()
            channels.append((f"speech_note_{n_idx}", nt, _semantic_tokens(nt)))
    for ev_idx, ev in enumerate(scene.incremental_layers):
        if ev.layer_type == "speech_note" and ev.label and ev.label.strip():
            nt = ev.label.strip()
            channels.append((f"layer_speech_note_{ev_idx}", nt, _semantic_tokens(nt)))
        if ev.layer_type == "prop_add" and ev.label and ev.label.strip():
            pl = ev.label.strip()
            channels.append((f"prop_label_{ev_idx}", pl, _semantic_tokens(pl)))
    for c_idx, callout in enumerate(scene.kinetic_callouts):
        if callout.strip():
            ct = callout.strip()
            channels.append((f"callout_{c_idx}", ct, _semantic_tokens(ct)))

    for i in range(len(channels)):
        name_a, txt_a, tok_a = channels[i]
        base_a = name_a.rsplit("_", 1)[0]
        for j in range(i + 1, len(channels)):
            name_b, txt_b, tok_b = channels[j]
            base_b = name_b.rsplit("_", 1)[0]
            if base_a == base_b:
                continue
            pair_key = tuple(sorted((name_a, name_b)))
            if pair_key in emitted_dup_pairs:
                continue
            ratio = _jaccard_ratio(tok_a, tok_b)
            if ratio > inv.max_semantic_overlap_ratio + 1e-9:
                emitted_dup_pairs.add(pair_key)
                findings.append(
                    VisualAuditViolation(
                        "VIS-DUP-CALLOUT-TEXT",
                        f"{loc}:{name_a}+{name_b}",
                        (
                            f"Semantic overlap {ratio:.2f} > {inv.max_semantic_overlap_ratio:.2f} "
                            f"between {name_a} ({txt_a!r}) and {name_b} ({txt_b!r})"
                        ),
                        severity=severity,
                    )
                )

    # 4. VIS-SPEECH-NOTE-ECHO
    narr_norm = _normalize_semantic(scene.narration)
    narr_content = _semantic_tokens(scene.narration, drop_stopwords=True)
    wbw_tokens = (
        _semantic_tokens(scene.word_by_word_title.text)
        if (scene.word_by_word_title is not None and scene.word_by_word_title.text.strip())
        else set()
    )
    notes_to_check: list[tuple[str, str]] = [
        (f"speech_note_{idx}", note.text.strip())
        for idx, note in enumerate(scene.speech_notes)
        if note.text.strip()
    ]
    for ev_idx, ev in enumerate(scene.incremental_layers):
        if ev.layer_type == "speech_note" and ev.label and ev.label.strip():
            notes_to_check.append((f"layer_speech_note_{ev_idx}", ev.label.strip()))

    for n_name, n_text in notes_to_check:
        n_norm = _normalize_semantic(n_text)
        n_tokens = _semantic_tokens(n_text)
        n_content = _semantic_tokens(n_text, drop_stopwords=True)
        wbw_ov = _jaccard_ratio(n_tokens, wbw_tokens) if wbw_tokens else 0.0
        narr_ov = (
            len(n_content & narr_content) / float(len(n_content))
            if len(n_content) >= 2 and narr_content
            else 0.0
        )
        exact_sub = len(n_norm.split()) >= 3 and bool(n_norm) and n_norm in narr_norm
        if (
            exact_sub
            or wbw_ov > inv.max_semantic_overlap_ratio + 1e-9
            or narr_ov > inv.max_semantic_overlap_ratio + 1e-9
        ):
            reason = (
                "matches narration verbatim"
                if exact_sub
                else (
                    f"echoes word_by_word_title (overlap={wbw_ov:.2f})"
                    if wbw_ov > inv.max_semantic_overlap_ratio + 1e-9
                    else f"echoes narration content (overlap={narr_ov:.2f})"
                )
            )
            findings.append(
                VisualAuditViolation(
                    "VIS-SPEECH-NOTE-ECHO",
                    f"{loc}:{n_name}",
                    f"speech_note {n_text!r} {reason}; add contrast/reaction/humor instead",
                    severity=severity,
                )
            )

    return findings


def audit_episode_visuals_with_warnings(
    episode: EpisodeScript,
    cfg: ChannelConfig,
    invariants: VisualInvariants | None = None,
    *,
    strict_v2: bool = False,
) -> tuple[list[VisualAuditViolation], list[VisualAuditViolation]]:
    """Audit an EpisodeScript and return (blocking_violations, advisory_warnings)."""
    warnings: list[VisualAuditViolation] = []
    violations = audit_episode_visuals(
        episode,
        cfg,
        invariants=invariants,
        strict_v2=strict_v2,
        warnings_out=warnings,
    )
    return violations, warnings


def audit_episode_visuals(
    episode: EpisodeScript,
    cfg: ChannelConfig,
    invariants: VisualInvariants | None = None,
    *,
    strict_v2: bool = False,
    warnings_out: list[VisualAuditViolation] | None = None,
) -> list[VisualAuditViolation]:
    """Audit an EpisodeScript against single-source visual invariants and SVG asset presence."""
    inv = invariants if invariants is not None else load_visual_invariants(repo_root=cfg.repo_root)
    violations = _check_slot_geometry(cfg, inv)
    enforce_retention_hard = strict_v2 or episode.visual_preset == "sticky_academy_v2"
    retention_severity = "error" if enforce_retention_hard else "warning"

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
        retention_findings = _check_retention_invariants(
            episode, scene, cfg, inv, severity=retention_severity
        )
        if enforce_retention_hard:
            violations.extend(retention_findings)
        elif warnings_out is not None:
            warnings_out.extend(retention_findings)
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

            # SVG existence checks (classic stick + optional bobble kit + static pill_bobble)
            scene_style = resolve_scene_theme(episode, scene, cfg).character_style
            pill_bobble_dir = chars_dir / "pill_bobble"
            stick_poses: set[str] = set()
            checked_exprs: set[str] = set()
            bobble_poses: set[str] = set()
            bobble_micros: set[str] = set()
            pill_bobble_poses: set[str] = set()
            if scene_style == "pill_bobble":
                eff_pb_pose = (
                    scene.character_pose
                    if scene.character_pose is not None
                    else LEGACY_TO_PILL_BOBBLE_POSE.get(pose, pose)
                )
                pill_bobble_poses.add(eff_pb_pose)
            elif scene_style == "bobble":
                bobble_poses.add(pose)
                bobble_micros.update(scene.character_micro_emotions)
                checked_exprs.add(expr)
            else:
                stick_poses.add(pose)
                checked_exprs.add(expr)
            for member in scene.character_cast:
                m_style = member.style or scene_style
                m_pose = member.pose or pose
                m_expr = member.expression or expr
                if m_style == "pill_bobble":
                    eff_m_pose = (
                        member.pose
                        if member.pose is not None
                        else LEGACY_TO_PILL_BOBBLE_POSE.get(m_pose, m_pose)
                    )
                    pill_bobble_poses.add(eff_m_pose)
                elif m_style == "bobble":
                    bobble_poses.add(m_pose)
                    bobble_micros.update(member.micro_emotions or scene.character_micro_emotions)
                    checked_exprs.add(m_expr)
                else:
                    stick_poses.add(m_pose)
                    checked_exprs.add(m_expr)
            for ev in scene.incremental_layers:
                if ev.layer_type == "pose_expression_change":
                    if ev.target_pose:
                        if scene_style == "pill_bobble":
                            pill_bobble_poses.add(ev.target_pose)
                        elif scene_style == "bobble":
                            bobble_poses.add(ev.target_pose)
                        else:
                            stick_poses.add(ev.target_pose)
                    if ev.target_expression and scene_style != "pill_bobble":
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
            for pb_pose in sorted(pill_bobble_poses):
                pb_svg = pill_bobble_dir / f"{pb_pose}.svg"
                if not pb_svg.is_file():
                    violations.append(
                        VisualAuditViolation(
                            "VIS-MISSING-SVG",
                            loc,
                            f"Missing pill_bobble pose SVG: {pb_svg.name}",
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
                if (
                    target_key not in {"primary", "secondary"}
                    and target_key not in VALID_PROPS
                    and get_sticker_path(target_key, repo_root=cfg.repo_root) is None
                ):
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
                    sticker_svg = get_sticker_path(prop_id, repo_root=cfg.repo_root)
                    if sticker_svg is None or not sticker_svg.is_file():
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
        "--strict-v2",
        action="store_true",
        help=(
            "Enforce v2 retention invariants (VIS-RAPID-FLASH-DURATION, VIS-RENDERED-HOLD, "
            "VIS-DUP-CALLOUT-TEXT, VIS-SPEECH-NOTE-ECHO) as blocking errors on legacy presets."
        ),
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit violations as a JSON array instead of plain text.",
    )
    parser.add_argument(
        "--summary",
        action="store_true",
        help="Print compact warning/violation counts and final PASSED/FAILED line only.",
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

    violations, warnings = audit_episode_visuals_with_warnings(
        episode, cfg, invariants, strict_v2=args.strict_v2
    )
    if args.json:
        payload = [
            {
                "code": item.code,
                "location": item.location,
                "message": item.message,
                "severity": item.severity,
            }
            for item in (*violations, *warnings)
        ]
        print(json.dumps(payload, indent=2))
        return 1 if violations else 0

    if args.summary:
        if warnings:
            w_counts = Counter(w_item.code for w_item in warnings)
            w_summary = ", ".join(f"{k}={w_counts[k]}" for k in sorted(w_counts))
            print(f"WARN {episode.episode_id}: {len(warnings)} advisory ({w_summary})")
        if violations:
            v_counts = Counter(v_item.code for v_item in violations)
            v_summary = ", ".join(f"{k}={v_counts[k]}" for k in sorted(v_counts))
            print(
                f"FAIL {episode.episode_id}: {len(violations)} violation(s) ({v_summary})",
                file=sys.stderr,
            )
            print(
                f"Visual audit FAILED for {episode.episode_id} "
                f"({len(episode.scenes)} scenes, {len(violations)} violation(s), "
                f"{len(warnings)} warning(s)).",
                file=sys.stderr,
            )
            return 1
        print(
            f"Visual audit PASSED for {episode.episode_id} "
            f"({len(episode.scenes)} scenes, 0 violations, {len(warnings)} advisory warning(s))."
        )
        return 0

    for w_item in warnings:
        print(f"WARN {w_item.format()}")
    if warnings:
        counts = Counter(w_item.code for w_item in warnings)
        summary = ", ".join(f"{k}={counts[k]}" for k in sorted(counts))
        print(
            f"Advisory retention warnings for {episode.episode_id}: "
            f"{len(warnings)} total ({summary})."
        )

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
        f"({len(episode.scenes)} scenes, 0 violations, {len(warnings)} advisory warning(s))."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
