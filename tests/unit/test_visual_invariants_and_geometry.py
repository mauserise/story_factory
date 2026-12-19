"""Unit tests for single-source visual invariants, stage slot geometry, and visual auditor."""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path

from scripts.audit_visuals import audit_episode_visuals, rects_overlap_area
from scripts.audit_visuals import main as audit_main
from scripts.core.config_loader import (
    find_repo_root,
    load_channel_config,
    load_episode_script,
    load_visual_invariants,
)
from scripts.core.contracts import EpisodeScript, IncrementalLayerEvent, Scene
from scripts.render.playwright_stage import (
    STAGE_LAYOUT_VARIANTS,
    VALID_PROPS,
    _build_base_plate_html,
    _build_overlay_html,
    _load_prop_svg,
    compute_stage_slots,
    resolve_layout_variant,
    resolve_palette_colors,
)

NEW_RETAIL_PROPS = ("product_can", "store_shelf", "shopping_cart", "sign_board")


def test_visual_invariants_config_loads() -> None:
    repo_root = find_repo_root()
    inv = load_visual_invariants(repo_root=repo_root)
    assert inv.forbid_duplicate_prop_add is True
    assert inv.max_arrow_scene_ratio == 0.25
    assert inv.max_single_prop_ratio == 0.30
    assert inv.require_zero_slot_overlap is True
    assert inv.bracing_pull_requires_left_char is True


def test_compute_stage_slots_zero_overlap_across_all_variants() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    w, h = cfg.width, cfg.height
    slot_keys = ("character", "prop_primary", "prop_secondary")

    for variant in STAGE_LAYOUT_VARIANTS:
        slots = compute_stage_slots(w, h, variant)
        for key in slot_keys:
            r = slots[key]
            assert r["x"] >= 0 and r["y"] >= 0
            assert r["x"] + r["w"] <= w
            assert r["y"] + r["h"] <= h
        for i, a_key in enumerate(slot_keys):
            for b_key in slot_keys[i + 1 :]:
                assert rects_overlap_area(slots[a_key], slots[b_key]) == 0, (
                    f"Overlap between {a_key} and {b_key} in variant {variant}"
                )

    end_slots = compute_stage_slots(w, h, "end_screen_safe")
    assert end_slots["end_screen_zone"] is not None
    es_x = end_slots["end_screen_zone"]["x"]
    assert end_slots["prop_secondary"]["x"] + end_slots["prop_secondary"]["w"] <= es_x

    mirrored_slots = compute_stage_slots(w, h, "mirrored")
    assert mirrored_slots["char_flip_x"] is True
    assert mirrored_slots["character"]["x"] > mirrored_slots["prop_secondary"]["x"]


def test_bracing_pull_rope_spans_past_split_and_stub_removed() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    ep = load_episode_script(
        repo_root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json",
        repo_root=repo_root,
    )
    colors = resolve_palette_colors(ep, cfg)

    svg_text = (repo_root / "assets" / "svg" / "characters" / "bracing_pull.svg").read_text(
        encoding="utf-8"
    )
    assert "M 224 234 L 314 250" not in svg_text
    assert "Pull Rope Segment" not in svg_text

    # Scene 1 is thumbnail_mirror + bracing_pull
    s1 = ep.scenes[0]
    assert resolve_layout_variant(s1) == "thumbnail_mirror"
    base_html = _build_base_plate_html(ep, s1, cfg, colors)
    assert 'class="stage-rope"' in base_html
    assert 'id="pull-rope-core"' in base_html

    slots = compute_stage_slots(cfg.width, cfg.height, "thumbnail_mirror")
    ra = slots["rope_anchor"]
    assert ra["x1"] < cfg.width * 0.44 < ra["x2"]
    assert slots["prop_primary"]["x"] <= ra["x2"] <= (
        slots["prop_primary"]["x"] + slots["prop_primary"]["w"]
    )

    # Scene 3 (index % 3 == 2) would normally be mirrored, but bracing_pull stays left-char
    forced_scene = Scene(
        scene_number=3,
        block_role="value_beat_1",
        duration_sec=6.0,
        narration="Pull test.",
        stage_spec="Character braces and pulls anchor.",
        characters_in_scene=("maya",),
        motion_tier="type_A",
        character_pose="bracing_pull",
        prop_ids=("iron_anchor",),
        incremental_layers=(
            IncrementalLayerEvent(offset_sec=0.0, layer_type="kinetic_callout", description="Pull"),
        ),
        kinetic_callouts=("PULL",),
        silent_pause_after_sec=0.0,
    )
    assert resolve_layout_variant(forced_scene) == "standard"


def test_new_retail_svgs_inline_and_labeled_props_render_text() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)

    for prop_id in NEW_RETAIL_PROPS:
        assert prop_id in VALID_PROPS
        svg_path = repo_root / "assets" / "svg" / "props" / f"{prop_id}.svg"
        assert svg_path.is_file(), f"Missing {svg_path}"
        inlined = _load_prop_svg(cfg, prop_id)
        assert f'data-prop="{prop_id}"' in inlined
        assert 'width="100%" height="100%"' in inlined

    sign_svg = _load_prop_svg(cfg, "sign_board", "LIMIT 12")
    assert "<text " in sign_svg
    assert ">LIMIT 12</text>" in sign_svg

    tag_svg = _load_prop_svg(cfg, "price_tag", "$0.79")
    assert "<text " in tag_svg
    assert ">$0.79</text>" in tag_svg

    # Long labels (> 12 chars) fall back to clean bar artwork without cramped text
    long_sign = _load_prop_svg(cfg, "sign_board", "WAY TOO LONG TEXT")
    assert "<text " not in long_sign


def test_zero_collision_prop_add_and_varied_arrow_seeds_and_anchors() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    ep = load_episode_script(
        repo_root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json",
        repo_root=repo_root,
    )
    colors = resolve_palette_colors(ep, cfg)

    # Scene 1: iron_anchor baked in prop_primary; sign_board enters prop_secondary via overlay
    s1 = ep.scenes[0]
    base_html = _build_base_plate_html(ep, s1, cfg, colors)
    ov_html = _build_overlay_html(ep, s1, cfg, colors)
    slots = compute_stage_slots(cfg.width, cfg.height, "thumbnail_mirror")
    p2 = slots["prop_secondary"]

    assert 'data-prop="iron_anchor"' in base_html
    assert 'data-prop="sign_board"' not in base_html
    assert 'class="prop-secondary"' not in base_html

    assert 'data-prop="sign_board"' in ov_html
    assert ">LIMIT 12</text>" in ov_html
    assert f"left: {p2['x']}px; top: {p2['y']}px;" in ov_html
    assert f"width: {p2['w']}px; height: {p2['h']}px;" in ov_html
    assert "PROP_ADD_EVENTS" in ov_html
    assert "pOut = Math.max(0, 1.0 - (ms - nextMs) / 220.0)" in ov_html

    # Check varied arrow_rough seeds and slot-derived anchor routes across scenes
    arrow_scenes = [
        s for s in ep.scenes if any(ev.layer_type == "arrow_rough" for ev in s.incremental_layers)
    ]
    assert len(arrow_scenes) >= 4
    seeds: set[int] = set()
    routes: set[str] = set()
    for sc in arrow_scenes:
        html_doc = _build_overlay_html(ep, sc, cfg, colors)
        for m in re.finditer(r'data-arrow-seed="(\d+)" data-arrow-route="([^"]+)"', html_doc):
            seeds.add(int(m.group(1)))
            routes.add(m.group(2))
    assert len(seeds) == len(arrow_scenes)
    assert len(routes) >= 3


def test_audit_visuals_passes_ep12_and_catches_synthetic_failures(tmp_path: Path) -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    inv = load_visual_invariants(repo_root=repo_root)
    ep12_dir = repo_root / "episodes" / "ep012_limit_12_quantity_anchor"

    # CLI exits 0 on cleaned Episode 12
    assert audit_main(["--episode", str(ep12_dir), "--repo-root", str(repo_root)]) == 0

    # Synthetic duplicate prop_add + arrow overuse + prop overuse
    raw = json.loads((ep12_dir / "script.json").read_text(encoding="utf-8"))
    mutated = copy.deepcopy(raw)
    mutated["scenes"][0]["prop_ids"] = ["iron_anchor", "sign_board"]
    for s in mutated["scenes"][:30]:
        if not any(ev["layer_type"] == "arrow_rough" for ev in s["incremental_layers"]):
            s["incremental_layers"].append(
                {
                    "offset_sec": 1.0,
                    "layer_type": "arrow_rough",
                    "description": "Synthetic redundant arrow",
                }
            )
    for s in mutated["scenes"][1:26]:
        s["prop_ids"] = ["price_tag"]

    bad_dir = tmp_path / "ep999_bad_visuals"
    bad_dir.mkdir(parents=True, exist_ok=True)
    bad_script = bad_dir / "script.json"
    bad_script.write_text(json.dumps(mutated, indent=2), encoding="utf-8")

    # CLI exits 1 on failing synthetic fixture
    assert audit_main(["--episode", str(bad_script), "--repo-root", str(repo_root)]) == 1

    bad_ep = EpisodeScript.from_dict(mutated)
    codes = {v.code for v in audit_episode_visuals(bad_ep, cfg, inv)}
    assert "VIS-DUP-PROP-ADD" in codes
    assert "VIS-ARROW-OVERUSE" in codes
    assert "VIS-PROP-OVERUSE" in codes
