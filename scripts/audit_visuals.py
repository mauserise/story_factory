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
    VisualInvariants,
)
from scripts.render.playwright_stage import (  # noqa: E402
    STAGE_LAYOUT_VARIANTS,
    TYPOGRAPHY_CARD_LAYOUTS,
    _assets_root,
    _resolve_expression,
    _resolve_layer_prop,
    _resolve_pose,
    compute_stage_slots,
    resolve_layout_variant,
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
    exprs_dir = chars_dir / "expressions"
    props_dir = assets / "svg" / "props"

    total_scenes = len(episode.scenes)
    arrow_scenes: list[int] = []
    typography_card_scenes: list[int] = []
    prop_scene_counts: Counter[str] = Counter()

    for scene in episode.scenes:
        loc = f"scene_{scene.scene_number}"
        if scene.layout_template in TYPOGRAPHY_CARD_LAYOUTS:
            typography_card_scenes.append(scene.scene_number)
            if any(ev.layer_type == "arrow_rough" for ev in scene.incremental_layers):
                arrow_scenes.append(scene.scene_number)
            continue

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

        # SVG existence checks
        pose_svg = chars_dir / f"{pose}.svg"
        if not pose_svg.is_file():
            violations.append(
                VisualAuditViolation(
                    "VIS-MISSING-SVG",
                    loc,
                    f"Missing character pose SVG: {pose_svg.name}",
                )
            )
        expr_svg = exprs_dir / f"{expr}.svg"
        if not expr_svg.is_file():
            violations.append(
                VisualAuditViolation(
                    "VIS-MISSING-SVG",
                    loc,
                    f"Missing character expression SVG: {expr_svg.name}",
                )
            )

        explicit_props = list(scene.prop_ids)
        base_props = set(explicit_props)
        scene_stage_props = set(base_props)
        referenced_props = set(base_props)
        prop_add_events: list[tuple[int, str]] = []

        has_arrow = False
        for ev_idx, ev in enumerate(scene.incremental_layers):
            if ev.layer_type == "arrow_rough":
                has_arrow = True
            if ev.prop_id:
                referenced_props.add(ev.prop_id)
            if ev.layer_type == "prop_add":
                resolved_pid = ev.prop_id if ev.prop_id else _resolve_layer_prop(ev, explicit_props)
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
