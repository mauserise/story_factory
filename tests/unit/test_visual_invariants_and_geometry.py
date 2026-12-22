"""Unit tests for single-source visual invariants, stage slot geometry, and visual auditor."""

from __future__ import annotations

import copy
import dataclasses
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
    PRICE_TAG_SAFE_TEXT_W,
    PRICE_TAG_TEXT_CENTER,
    ROPE_PROP_ATTACH,
    SIGN_BOARD_SAFE_TEXT_W,
    STAGE_LAYOUT_VARIANTS,
    VALID_PROPS,
    _build_base_plate_html,
    _build_overlay_html,
    _build_prop_label_svg,
    _load_prop_svg,
    _resolve_prop_label,
    compute_stage_slots,
    quad_bezier_rect_hits,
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
    assert inv.max_typography_card_ratio == 0.25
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

    # Scene 1 is thumbnail_mirror; test legacy sticky_academy + bracing_pull rope geometry
    legacy_ep = dataclasses.replace(ep, visual_preset="sticky_academy")
    s1 = dataclasses.replace(
        ep.scenes[0], character_style="bobble", character_pose="bracing_pull", character_cast=()
    )
    assert resolve_layout_variant(s1) == "thumbnail_mirror"
    base_html = _build_base_plate_html(legacy_ep, s1, cfg, colors)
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
    legacy_ep = dataclasses.replace(ep, visual_preset="sticky_academy")
    s1_layers = list(ep.scenes[0].incremental_layers)
    s1_layers[0] = dataclasses.replace(
        s1_layers[0], prop_id="sign_board", label="LIMIT 12"
    )
    s1 = dataclasses.replace(
        ep.scenes[0], character_style="bobble", incremental_layers=tuple(s1_layers)
    )
    base_html = _build_base_plate_html(legacy_ep, s1, cfg, colors)
    ov_html = _build_overlay_html(legacy_ep, s1, cfg, colors)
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
    mutated["scenes"][0]["incremental_layers"][0]["prop_id"] = "sign_board"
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
        s["layout_template"] = "character_prop_stage"
        s.pop("layout_payload", None)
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


def test_audit_catches_dropped_base_prop_and_implicit_prop_add() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    inv = load_visual_invariants(repo_root=repo_root)
    raw = json.loads(
        (repo_root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json").read_text(
            encoding="utf-8"
        )
    )

    mutated = copy.deepcopy(raw)
    # Scene 2 with 2 base props + prop_add -> VIS-DROPPED-BASE-PROP
    mutated["scenes"][1]["layout_template"] = "character_prop_stage"
    mutated["scenes"][1].pop("layout_payload", None)
    mutated["scenes"][1]["prop_ids"] = ["scale_balance", "sign_board"]
    mutated["scenes"][1]["incremental_layers"].append(
        {
            "offset_sec": 2.0,
            "layer_type": "prop_add",
            "description": "Extra price tag",
            "prop_id": "price_tag",
        }
    )
    # Scene 3 with implicit prop_add (no prop_id) whose description matches base prop 'brain_bulb'
    mutated["scenes"][2]["layout_template"] = "character_prop_stage"
    mutated["scenes"][2]["prop_ids"] = ["brain_bulb", "clock_timer"]
    mutated["scenes"][2]["incremental_layers"].append(
        {
            "offset_sec": 7.5,
            "layer_type": "prop_add",
            "description": "Drop brain bulb right now",
        }
    )
    bad_ep = EpisodeScript.from_dict(mutated)
    violations = audit_episode_visuals(bad_ep, cfg, inv)
    by_code_loc = {(v.code, v.location.split(":")[0]) for v in violations}
    assert ("VIS-DROPPED-BASE-PROP", "scene_2") in by_code_loc
    assert ("VIS-DUP-PROP-ADD", "scene_3") in by_code_loc


def test_prop_label_shift_clamp_and_prose_filtering() -> None:
    cx, cy = PRICE_TAG_TEXT_CENTER
    assert (cx, cy) == (132.0, 126.0)
    tag_markup = _build_prop_label_svg("price_tag", "$0.79")
    assert f'x="{cx:g}" y="{cy:g}"' in tag_markup
    assert f'transform="rotate(45 {cx:g} {cy:g})"' in tag_markup

    wide_tag = _build_prop_label_svg("price_tag", "WWWWWWWWWWWW")
    assert f'textLength="{PRICE_TAG_SAFE_TEXT_W:g}"' in wide_tag
    assert 'lengthAdjust="spacingAndGlyphs"' in wide_tag

    wide_sign = _build_prop_label_svg("sign_board", "WWWWWWWWWWWW")
    assert f'textLength="{SIGN_BOARD_SAFE_TEXT_W:g}"' in wide_sign
    assert 'lengthAdjust="spacingAndGlyphs"' in wide_sign

    def _scene_with(callouts: tuple[str, ...]) -> Scene:
        return Scene(
            scene_number=8,
            block_role="value_beat_1",
            duration_sec=8.0,
            narration="Test scene.",
            stage_spec="Price tag.",
            characters_in_scene=("maya",),
            motion_tier="static_layered",
            prop_ids=("price_tag",),
            incremental_layers=(),
            kinetic_callouts=callouts,
            silent_pause_after_sec=0.0,
        )

    assert _resolve_prop_label(_scene_with(("USUAL ANSWER",)), "price_tag") is None
    assert _resolve_prop_label(_scene_with(("I KNOW NOW",)), "price_tag") is None
    assert _resolve_prop_label(_scene_with(("ONE QUESTION",)), "sign_board") is None
    assert _resolve_prop_label(_scene_with(("$7.29 BID",)), "price_tag") == "$7.29 BID"
    assert _resolve_prop_label(_scene_with(("10% OFF",)), "price_tag") == "10% OFF"
    explicit_ev = IncrementalLayerEvent(
        offset_sec=0.0,
        layer_type="prop_add",
        description="Add sign",
        prop_id="sign_board",
        label="limit 12",
    )
    assert _resolve_prop_label(_scene_with(("USUAL ANSWER",)), "sign_board", explicit_ev) == (
        "LIMIT 12"
    )


def test_bracing_pull_back_hand_and_per_prop_rope_anchors() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    ep = load_episode_script(
        repo_root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json",
        repo_root=repo_root,
    )
    colors = resolve_palette_colors(ep, cfg)

    anchor_slots = compute_stage_slots(cfg.width, cfg.height, "thumbnail_mirror", "iron_anchor")
    bulb_slots = compute_stage_slots(cfg.width, cfg.height, "spotlight_card", "brain_bulb")
    default_slots = compute_stage_slots(cfg.width, cfg.height, "standard", "unknown_prop")

    for slots, expected_id in (
        (anchor_slots, "iron_anchor"),
        (bulb_slots, "brain_bulb"),
        (default_slots, "default"),
    ):
        ra = slots["rope_anchor"]
        assert ra["prop_id"] == expected_id
        assert ra["x0"] < ra["x1"] < ra["x2"]
        p1 = slots["prop_primary"]
        lx, ly = ROPE_PROP_ATTACH[expected_id]
        scale = min(p1["w"] / 240.0, p1["h"] / 240.0)
        exp_x = int(round(p1["x"] + (p1["w"] - 240.0 * scale) * 0.5 + lx * scale))
        exp_y = int(round(p1["y"] + (p1["h"] - 240.0 * scale) * 0.5 + ly * scale))
        assert ra["x2"] == exp_x and ra["y2"] == exp_y

    # Legacy base plate + bracing_pull emits back-hand->front-hand path and gripping fists
    legacy_ep = dataclasses.replace(ep, visual_preset="sticky_academy")
    s1_pull = dataclasses.replace(
        ep.scenes[0], character_style="bobble", character_pose="bracing_pull", character_cast=()
    )
    s1_html = _build_base_plate_html(legacy_ep, s1_pull, cfg, colors)
    ra1 = anchor_slots["rope_anchor"]
    assert f"M {ra1['x0']} {ra1['y0']} L {ra1['x1']} {ra1['y1']} Q " in s1_html
    assert s1_html.count('class="rope-grip"') == 2
    assert 'data-rope-prop="iron_anchor"' in s1_html

    s17_pull = dataclasses.replace(
        ep.scenes[16],
        character_style="bobble",
        character_pose="bracing_pull",
        character_cast=(),
        prop_ids=("brain_bulb",),
    )
    s17_html = _build_base_plate_html(legacy_ep, s17_pull, cfg, colors)
    assert 'data-rope-prop="brain_bulb"' in s17_html


def test_mirrored_counter_flip_badge_alignment_and_zero_crossing_arrows() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    ep = load_episode_script(
        repo_root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json",
        repo_root=repo_root,
    )
    colors = resolve_palette_colors(ep, cfg)

    # Scene 6 (mirrored head_scratch): counter-flip CSS + left-aligned callout band
    s6_base = _build_base_plate_html(ep, ep.scenes[5], cfg, colors)
    assert 'class="char-stage flipped"' in s6_base
    assert ".char-stage.flipped svg text" in s6_base
    assert "transform: scaleX(-1);" in s6_base

    s6_ov = _build_overlay_html(ep, ep.scenes[5], cfg, colors)
    assert "justify-content: flex-start;" in s6_ov

    # Scene 63 (end_screen_safe): left-aligned band with right edge clamped before end-screen zone
    s63_ov = _build_overlay_html(ep, ep.scenes[62], cfg, colors)
    assert "justify-content: flex-start;" in s63_ov
    es_x = compute_stage_slots(cfg.width, cfg.height, "end_screen_safe")["end_screen_zone"]["x"]
    assert f"right: {cfg.width - es_x + 16}px;" in s63_ov

    # Mirrored char_to_prop_primary arrow has zero intersection with prop_secondary (margin=20)
    m_slots = compute_stage_slots(cfg.width, cfg.height, "mirrored")
    assert m_slots["callout_band_side"] == "left"
    assert (
        quad_bezier_rect_hits(
            m_slots["arrow_anchors"]["char_to_prop_primary"],
            m_slots["prop_secondary"],
            margin=20,
        )
        is False
    )

    # Arrow route selection skips prop_secondary routes when scene has no secondary/overlay prop
    solo_scene = Scene(
        scene_number=2,
        block_role="value_beat_1",
        duration_sec=8.0,
        narration="Single prop arrow test.",
        stage_spec="Single prop.",
        characters_in_scene=("maya",),
        motion_tier="static_layered",
        prop_ids=("iron_anchor",),
        incremental_layers=(
            IncrementalLayerEvent(
                offset_sec=2.0,
                layer_type="arrow_rough",
                description="Arrow to solo prop",
            ),
        ),
        kinetic_callouts=("SOLO PROP",),
        silent_pause_after_sec=0.0,
    )
    solo_ov = _build_overlay_html(ep, solo_scene, cfg, colors)
    route_match = re.search(r'data-arrow-route="([^"]+)"', solo_ov)
    assert route_match is not None
    assert "prop_secondary" not in route_match.group(1)


def test_zero_pose_expression_change_noops_in_ep12() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    ep = load_episode_script(
        repo_root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json",
        repo_root=repo_root,
    )
    colors = resolve_palette_colors(ep, cfg)

    checked = 0
    swap_scenes = 0
    beat_scenes = 0
    for sc in ep.scenes:
        if not any(ev.layer_type == "pose_expression_change" for ev in sc.incremental_layers):
            continue
        checked += 1
        ov_html = _build_overlay_html(ep, sc, cfg, colors)
        ev_match = re.search(r"const EVENTS = (\[.*?\]);", ov_html)
        assert ev_match is not None
        events = json.loads(ev_match.group(1))
        pose_events = [e for e in events if e["kind"] in {"pose_swap", "pose_beat"}]
        assert pose_events, f"Scene {sc.scene_number} pose_expression_change became a no-op"
        for pe in pose_events:
            if pe["kind"] == "pose_swap":
                swap_scenes += 1
                assert f'id="{pe["id"]}"' in ov_html
            else:
                beat_scenes += 1
                assert "callout-pill.beat-emphasis" in ov_html
    assert checked == 31
    assert swap_scenes == 29
    assert beat_scenes == 3


def test_left_callout_band_order_dynamic_badge_arrow_js_and_crisp_pose_cut() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    ep = load_episode_script(
        repo_root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json",
        repo_root=repo_root,
    )
    legacy_ep = dataclasses.replace(ep, visual_preset="sticky_academy")
    colors = resolve_palette_colors(legacy_ep, cfg)

    # Left-aligned bands emit #callout-banner before .ov-stat so it stays flush left at t = 0
    icon_ev = IncrementalLayerEvent(
        offset_sec=1.0,
        layer_type="icon",
        description="Warning stat badge",
        prop_id="warning_stamp",
        label="2x",
    )
    for scene_num in (9, 30, 63):
        left_sc = dataclasses.replace(
            ep.scenes[scene_num - 1],
            layout_template="mirrored",
            character_style="bobble",
            kinetic_callouts=("LIMIT 12",),
            incremental_layers=ep.scenes[scene_num - 1].incremental_layers + (icon_ev,),
        )
        ov_html = _build_overlay_html(legacy_ep, left_sc, cfg, colors)
        assert ov_html.index('id="callout-banner"') < ov_html.index('class="ov-stat"')

    # Right-aligned band keeps .ov-stat before #callout-banner so pill stays flush right
    s7_sc = dataclasses.replace(
        ep.scenes[6],
        layout_template="standard",
        character_style="bobble",
        kinetic_callouts=("LIMIT 12",),
        incremental_layers=ep.scenes[6].incremental_layers + (icon_ev,),
    )
    s7_ov = _build_overlay_html(legacy_ep, s7_sc, cfg, colors)
    assert s7_ov.index('class="ov-stat"') < s7_ov.index('id="callout-banner"')

    # Dynamic badge-anchored arrow JS covers primary and secondary badge routes with fallback
    for scene_num in (7, 1):
        ov_html = _build_overlay_html(legacy_ep, ep.scenes[scene_num - 1], cfg, colors)
        assert "BADGE_ARROW_ROUTES" in ov_html
        assert "measureSettledCalloutRect" in ov_html
        assert "getBoundingClientRect()" in ov_html
        assert "pillRect.bottom + 12" in ov_html
        assert "pillRect.left + padX" in ov_html
        assert "pillRect.right - padX" in ov_html
        assert "let x1 = ar.x1;" in ov_html

    # Pose swaps cut cleanly without a 180ms cross-dissolve ghost frame
    s4_ov = _build_overlay_html(legacy_ep, ep.scenes[3], cfg, colors)
    assert "el.style.opacity = dt >= 0 ? '1' : '0';" in s4_ov
    assert "dt / 180.0" not in s4_ov
