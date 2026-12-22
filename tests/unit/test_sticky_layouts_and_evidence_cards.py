"""Unit tests for the Sticky Academy 7-layout visual pack and layout-rhythm guard."""

from __future__ import annotations

import copy
import json

import pytest

from scripts.audit_visuals import audit_episode_visuals
from scripts.core.config_loader import (
    find_repo_root,
    load_channel_config,
    load_episode_script,
    load_visual_invariants,
    validate_against_schema,
)
from scripts.core.contracts import (
    CharacterCastMember,
    ChartSeriesSpec,
    ChartSpec,
    ColumnCardSide,
    ColumnCardsSpec,
    EpisodeScript,
    EquationTermSpec,
    EvidenceChartPoint,
    FlowEdgeSpec,
    FlowNodeSpec,
    HubCenterSpec,
    HubSpokeSpec,
    IncrementalLayerEvent,
    LayoutListItem,
    LayoutPayload,
    QuantityGridSpec,
    Scene,
    SplitColumnSpec,
    StampBadgeSpec,
    VisualInvariants,
)
from scripts.render.playwright_stage import (
    FULL_CANVAS_ANIMATED_LAYOUTS,
    STICKY_STRUCTURED_LAYOUTS,
    _build_base_plate_html,
    resolve_layout_variant,
    resolve_palette_colors,
)
from scripts.render.sticky_layouts import (
    build_sticky_layout_html,
    compute_quantity_grid_geometry,
    compute_sticky_layout_active_windows,
    compute_sticky_safe_rect,
)
from scripts.validate_build import check_engine_hygiene

EXPECTED_LAYOUTS = {
    "chalkboard_stage",
    "numbered_list_stage",
    "split_divider_stage",
    "flow_diagram_stage",
    "hub_spoke_stage",
    "equation_stage",
    "evidence_card",
}


def _make_scene(
    *,
    scene_number: int = 2,
    layout_template: str,
    layout_payload: LayoutPayload | None = None,
    characters_in_scene: tuple[str, ...] = ("maya",),
    prop_ids: tuple[str, ...] = ("product_can",),
    kinetic_callouts: tuple[str, ...] = ("ANCHOR TRAP", "BUY TWELVE"),
    incremental_layers: tuple[IncrementalLayerEvent, ...] = (),
    column_cards: ColumnCardsSpec | None = None,
    chart_spec: ChartSpec | None = None,
    duration_sec: float = 6.0,
) -> Scene:
    return Scene(
        scene_number=scene_number,
        block_role="value_beat_1",
        duration_sec=duration_sec,
        narration="Secret narration line that must never leak to HTML output.",
        stage_spec="Secret stage direction that must never leak to HTML output.",
        characters_in_scene=characters_in_scene,
        motion_tier="static_layered",
        incremental_layers=incremental_layers,
        kinetic_callouts=kinetic_callouts,
        silent_pause_after_sec=0.0,
        layout_template=layout_template,
        character_pose="standing_explain",
        character_expression="curious",
        prop_ids=prop_ids,
        column_cards=column_cards,
        chart_spec=chart_spec,
        layout_payload=layout_payload,
    )


def _assert_common_sticky_invariants(
    html_doc: str,
    scene: Scene,
    layout_name: str,
    safe: dict[str, int],
) -> None:
    assert f'data-layout-variant="{layout_name}"' in html_doc
    assert 'data-canvas-style="clean_white"' in html_doc
    assert 'class="paper-grain"' not in html_doc
    assert "Fredoka" in html_doc
    assert "Nunito" in html_doc
    assert f"left: {safe['x']}px; top: {safe['y']}px;" in html_doc
    assert f"width: {safe['w']}px; height: {safe['h']}px;" in html_doc
    assert "window.__SF_ON_TICK" in html_doc
    assert "window.__SF_STEP_TO" in html_doc
    for forbidden in (
        scene.narration,
        scene.stage_spec,
        *(ev.description for ev in scene.incremental_layers),
    ):
        assert forbidden and forbidden not in html_doc, f"Leaked metadata {forbidden!r}"


def test_constants_safe_rect_and_palette_tokens() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    assert STICKY_STRUCTURED_LAYOUTS == EXPECTED_LAYOUTS | {"media_spotlight"}
    assert EXPECTED_LAYOUTS.issubset(FULL_CANVAS_ANIMATED_LAYOUTS)

    safe = compute_sticky_safe_rect(cfg)
    assert safe["x"] == 115
    assert safe["right"] == 1805
    assert safe["y"] >= 80
    assert safe["bottom"] <= 840

    tokens = cfg.visual_style.palette_tokens
    assert tokens["chalkboard_surface"] == "#1E242B"
    assert tokens["chalkboard_wood_frame"] == "#8B5A2B"
    assert tokens["thumb_pair1_bright_yellow"] == "#FFD60A"
    assert tokens["thumb_pair3_red_urgency"] == "#C81E2B"

    inv = load_visual_invariants(repo_root=repo_root)
    assert inv.max_consecutive_same_layout == 2

    # Engine hygiene check ensures zero hardcoded hexes / resolutions / fps in scripts/
    hygiene = check_engine_hygiene(repo_root, cfg)
    assert not hygiene, [v.format() for v in hygiene]


def test_chalkboard_and_numbered_list_stage_render() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    ep = load_episode_script(
        repo_root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json",
        repo_root=repo_root,
    )
    colors = resolve_palette_colors(ep, cfg)
    safe = compute_sticky_safe_rect(cfg)

    chalk_scene = _make_scene(
        layout_template="chalkboard_stage",
        layout_payload=LayoutPayload(
            title="3 Pricing Anchors",
            subtitle="Field study summary",
            show_character=True,
            character=CharacterCastMember(
                character_id="maya", style="bobble", pose="pointing_callout", expression="confident"
            ),
            items=(
                LayoutListItem(text="High shelf tag sets baseline", stamp_id="check"),
                LayoutListItem(text="Limit signs boost cart size"),
                LayoutListItem(text="Bundle framing hides unit cost", prop_id="price_tag"),
            ),
        ),
    )
    assert resolve_layout_variant(chalk_scene) == "chalkboard_stage"
    chalk_html = _build_base_plate_html(ep, chalk_scene, cfg, colors)
    _assert_common_sticky_invariants(chalk_html, chalk_scene, "chalkboard_stage", safe)
    assert "#8B5A2B" in chalk_html
    assert "#1E242B" in chalk_html
    assert "3 Pricing Anchors" in chalk_html
    assert "Field study summary" in chalk_html
    assert "High shelf tag sets baseline" in chalk_html
    assert 'data-character-style="bobble"' in chalk_html

    list_scene = _make_scene(
        layout_template="numbered_list_stage",
        layout_payload=LayoutPayload(
            title="Why People Buy More",
            show_character=True,
            character=CharacterCastMember(character_id="maya", style="bobble"),
            items=(
                LayoutListItem(text="Limit acts as a cue", stamp_id="check", offset_sec=0.3),
                LayoutListItem(text="Shoppers skip unit math", stamp_id="cross", offset_sec=1.2),
                LayoutListItem(
                    text="Cart feels safer full", prop_id="shopping_cart", offset_sec=2.1
                ),
            ),
        ),
    )
    list_html = build_sticky_layout_html(ep, list_scene, cfg, colors)
    _assert_common_sticky_invariants(list_html, list_scene, "numbered_list_stage", safe)
    assert "Why People Buy More" in list_html
    assert "is-active" in list_html
    assert 'data-stamp-id="check"' in list_html
    assert 'data-stamp-id="cross"' in list_html
    assert 'data-prop-id="shopping_cart"' in list_html
    assert 'data-character-style="bobble"' in list_html


def test_split_divider_stage_quantity_grid_exact_counts_and_autosize() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    ep = load_episode_script(
        repo_root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json",
        repo_root=repo_root,
    )
    colors = resolve_palette_colors(ep, cfg)
    safe = compute_sticky_safe_rect(cfg)

    for count in range(1, 25):
        geom = compute_quantity_grid_geometry(count, 720, 380)
        assert geom["cols"] * geom["rows"] >= count
        assert geom["grid_w"] <= 720
        assert geom["grid_h"] <= 380
        assert geom["item_size"] >= 16

    split_scene = _make_scene(
        layout_template="split_divider_stage",
        layout_payload=LayoutPayload(
            title="Same Soup, Different Sign",
            divider_label="VS",
            left=SplitColumnSpec(
                title="No Limit Sign",
                metric="3.3 CANS AVG",
                tone="positive",
                quantity_grid=QuantityGridSpec(prop_id="product_can", count=3, label="3 cans"),
            ),
            right=SplitColumnSpec(
                title="Limit 12 Sign",
                metric="7.0 CANS AVG",
                tone="warning",
                quantity_grid=QuantityGridSpec(prop_id="product_can", count=7, label="7 cans"),
            ),
        ),
    )
    split_html = build_sticky_layout_html(ep, split_scene, cfg, colors)
    _assert_common_sticky_invariants(split_html, split_scene, "split_divider_stage", safe)
    assert split_html.count('data-grid-side="left" data-grid-index=') == 3
    assert split_html.count('data-grid-side="right" data-grid-index=') == 7
    assert split_html.count('data-prop="product_can"') == 10
    assert "split-divider-line" in split_html
    assert "3.3 CANS AVG" in split_html
    assert "7.0 CANS AVG" in split_html


def test_flow_diagram_hub_spoke_and_equation_stage() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    ep = load_episode_script(
        repo_root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json",
        repo_root=repo_root,
    )
    colors = resolve_palette_colors(ep, cfg)
    safe = compute_sticky_safe_rect(cfg)

    flow_scene = _make_scene(
        layout_template="flow_diagram_stage",
        layout_payload=LayoutPayload(
            title="Quantity Anchor Loop",
            nodes=(
                FlowNodeSpec(id="sign", label="Limit 12 Sign", prop_id="sign_board"),
                FlowNodeSpec(id="brain", label="Mental Anchor", prop_id="brain_bulb"),
                FlowNodeSpec(id="cart", label="Bigger Cart", prop_id="shopping_cart"),
                FlowNodeSpec(id="bill", label="Higher Total", stamp_id="cross", tone="warning"),
            ),
            edges=(
                FlowEdgeSpec(from_id="sign", to_id="brain", style="solid_black", label="Sets cue"),
                FlowEdgeSpec(from_id="brain", to_id="cart", style="solid_black"),
                FlowEdgeSpec(from_id="cart", to_id="bill", style="dashed_red", label="Overspend"),
            ),
        ),
    )
    flow_html = build_sticky_layout_html(ep, flow_scene, cfg, colors)
    _assert_common_sticky_invariants(flow_html, flow_scene, "flow_diagram_stage", safe)
    assert flow_html.count('class="flow-node"') == 4
    assert 'data-edge-style="solid_black"' in flow_html
    assert 'data-edge-style="dashed_red"' in flow_html
    assert "<mask " in flow_html
    assert "stroke-dasharray" in flow_html

    # Hub-spoke with bobble center and 6 radial spokes
    hub_scene = _make_scene(
        layout_template="hub_spoke_stage",
        layout_payload=LayoutPayload(
            title="What Pulls the Choice",
            center=HubCenterSpec(
                label="Shopper",
                use_character=True,
                character=CharacterCastMember(character_id="maya", style="bobble"),
            ),
            spokes=(
                HubSpokeSpec(label="Shelf Height", prop_id="store_shelf"),
                HubSpokeSpec(label="Limit Sign", prop_id="sign_board"),
                HubSpokeSpec(label="Time Rush", prop_id="clock_timer", arrow_style="dashed_red"),
                HubSpokeSpec(label="Price Tag", prop_id="price_tag"),
                HubSpokeSpec(label="Cart Size", prop_id="shopping_cart"),
                HubSpokeSpec(label="Habit Cue", stamp_id="double_question"),
            ),
        ),
    )
    hub_html = build_sticky_layout_html(ep, hub_scene, cfg, colors)
    _assert_common_sticky_invariants(hub_html, hub_scene, "hub_spoke_stage", safe)
    assert hub_html.count('class="spoke-chip"') == 6
    assert 'data-character-style="bobble"' in hub_html
    assert 'data-arrow-style="dashed_red"' in hub_html

    # Hub-spoke with prop center
    hub_prop_scene = _make_scene(
        layout_template="hub_spoke_stage",
        layout_payload=LayoutPayload(
            center=HubCenterSpec(label="Price Anchor", prop_id="iron_anchor"),
            spokes=(
                HubSpokeSpec(label="Cue A"),
                HubSpokeSpec(label="Cue B"),
                HubSpokeSpec(label="Cue C"),
                HubSpokeSpec(label="Cue D"),
            ),
        ),
    )
    hub_prop_html = build_sticky_layout_html(ep, hub_prop_scene, cfg, colors)
    assert hub_prop_html.count('class="spoke-chip"') == 4
    assert 'data-prop="iron_anchor"' in hub_prop_html

    # Equation A + B = C with bottom stamp row
    eq_scene = _make_scene(
        layout_template="equation_stage",
        layout_payload=LayoutPayload(
            title="Why Deals Backfire",
            lhs=(
                EquationTermSpec(label="BIG ANCHOR", prop_id="iron_anchor"),
                EquationTermSpec(label="TIMER", prop_id="clock_timer"),
            ),
            lhs_operator="+",
            operator="=",
            rhs=EquationTermSpec(label="OVERSPEND", prop_id="credit_statement", tone="warning"),
            stamps=(
                StampBadgeSpec(stamp_id="prohibition", label="NOT A DEAL"),
                StampBadgeSpec(stamp_id="check", label="CHECK UNIT PRICE"),
                StampBadgeSpec(stamp_id="cross", label="SKIP DEFAULT"),
            ),
        ),
    )
    eq_html = build_sticky_layout_html(ep, eq_scene, cfg, colors)
    _assert_common_sticky_invariants(eq_html, eq_scene, "equation_stage", safe)
    assert 'id="eq-op-lhs"' in eq_html
    assert 'id="eq-op-main"' in eq_html
    assert 'class="eq-stamps-row"' in eq_html
    for sid in ("prohibition", "check", "cross"):
        assert f'data-stamp-id="{sid}"' in eq_html

    # Equation A = B
    eq2_scene = _make_scene(
        layout_template="equation_stage",
        layout_payload=LayoutPayload(
            lhs=(EquationTermSpec(label="TINY MIN DUE"),),
            operator="=",
            rhs=EquationTermSpec(label="LONGER DEBT"),
        ),
    )
    eq2_html = build_sticky_layout_html(ep, eq2_scene, cfg, colors)
    assert 'id="eq-op-lhs"' not in eq2_html
    assert 'id="eq-op-main"' in eq2_html


def test_evidence_card_quote_chart_and_combined_modes() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    ep = load_episode_script(
        repo_root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json",
        repo_root=repo_root,
    )
    colors = resolve_palette_colors(ep, cfg)
    safe = compute_sticky_safe_rect(cfg)

    quote_scene = _make_scene(
        layout_template="evidence_card",
        layout_payload=LayoutPayload(
            mode="quote",
            source="Journal of Marketing Research",
            date_badge="1998",
            headline="Purchase limits doubled average soup purchases in field tests.",
            highlight_phrase="doubled average soup purchases",
            footnote="Wansink, Kent & Hoch (1998), Study 1",
        ),
    )
    quote_html = build_sticky_layout_html(ep, quote_scene, cfg, colors)
    _assert_common_sticky_invariants(quote_html, quote_scene, "evidence_card", safe)
    assert 'data-evidence-mode="quote"' in quote_html
    assert "ev-marker" in quote_html
    assert "#FFD60A" in quote_html
    assert "doubled average soup purchases" in quote_html
    assert "Journal of Marketing Research" in quote_html

    line_scene = _make_scene(
        layout_template="evidence_card",
        layout_payload=LayoutPayload(
            mode="chart",
            source="Store Field Trial",
            title="Cans Bought per Basket",
            chart_type="line",
            chart_points=(
                EvidenceChartPoint(label="No Limit", value=3.3),
                EvidenceChartPoint(label="Limit 4", value=3.5),
                EvidenceChartPoint(label="Limit 12", value=7.0),
            ),
            chart_unit=" cans",
            start_callout="3.3 cans",
            end_callout="7.0 cans",
            trend_label="+112%",
        ),
    )
    line_html = build_sticky_layout_html(ep, line_scene, cfg, colors)
    _assert_common_sticky_invariants(line_html, line_scene, "evidence_card", safe)
    assert 'data-evidence-mode="chart"' in line_html
    assert 'data-chart-type="line"' in line_html
    assert 'data-trend-arrow="red"' in line_html
    assert "#C81E2B" in line_html
    assert "3.3 cans" in line_html
    assert "7.0 cans" in line_html
    assert "+112%" in line_html

    bar_scene = _make_scene(
        layout_template="evidence_card",
        layout_payload=LayoutPayload(
            mode="chart",
            source="Retail Audit",
            chart_type="bar",
            chart_points=(
                EvidenceChartPoint(label="Base", value=3.3),
                EvidenceChartPoint(label="Anchored", value=7.0),
            ),
        ),
    )
    bar_html = build_sticky_layout_html(ep, bar_scene, cfg, colors)
    assert 'data-chart-type="bar"' in bar_html
    assert bar_html.count('class="ev-bar"') == 2

    combined_scene = _make_scene(
        layout_template="evidence_card",
        layout_payload=LayoutPayload(
            mode="combined",
            source="University Lab",
            headline="Higher limits pull baskets upward fast.",
            highlight_phrase="baskets upward fast",
            chart_type="bar",
            chart_points=(
                EvidenceChartPoint(label="Control", value=3.3),
                EvidenceChartPoint(label="Limit 12", value=7.0),
            ),
            trend_label="2.1x",
        ),
    )
    comb_html = build_sticky_layout_html(ep, combined_scene, cfg, colors)
    assert 'data-evidence-mode="combined"' in comb_html
    assert "ev-marker" in comb_html
    assert 'data-trend-arrow="red"' in comb_html


def test_layout_payload_fallbacks_for_all_seven_layouts() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    ep = load_episode_script(
        repo_root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json",
        repo_root=repo_root,
    )
    colors = resolve_palette_colors(ep, cfg)
    safe = compute_sticky_safe_rect(cfg)

    col_cards = ColumnCardsSpec(
        left=ColumnCardSide(title="No Sign", metric="3.3", prop_id="product_can"),
        right=ColumnCardSide(title="Limit 12", metric="7.0", prop_id="sign_board"),
    )
    c_spec = ChartSpec(
        x_label="Step",
        y_label="Count",
        x_ticks=("A", "B"),
        series=(ChartSeriesSpec(label="Avg", tone="warning", points=((0.0, 3.0), (1.0, 7.0))),),
    )
    fallback_layers = (
        IncrementalLayerEvent(
            offset_sec=0.5,
            layer_type="kinetic_callout",
            description="Secret fallback desc one",
            label="Step One",
        ),
        IncrementalLayerEvent(
            offset_sec=1.5,
            layer_type="stamp",
            description="Secret fallback desc two",
            stamp_id="check",
            label="Step Two",
        ),
    )

    for layout in sorted(EXPECTED_LAYOUTS):
        sc = _make_scene(
            layout_template=layout,
            layout_payload=None,
            incremental_layers=fallback_layers,
            column_cards=col_cards if layout == "split_divider_stage" else None,
            chart_spec=c_spec if layout == "evidence_card" else None,
        )
        doc = build_sticky_layout_html(ep, sc, cfg, colors)
        _assert_common_sticky_invariants(doc, sc, layout, safe)
        wins = compute_sticky_layout_active_windows(sc, cfg)
        assert wins

    # Evidence card with no chart_spec falls back to quote mode
    ev_quote_fb = _make_scene(layout_template="evidence_card", layout_payload=None)
    assert 'data-evidence-mode="quote"' in build_sticky_layout_html(ep, ev_quote_fb, cfg, colors)


def test_schema_validation_and_auditor_rhythm_and_legacy_safety() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    inv = load_visual_invariants(repo_root=repo_root)
    ep_schema = repo_root / "config" / "schemas" / "episode_script.schema.json"

    # Legacy episodes remain at 0 violations
    ep12_path = repo_root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json"
    smoke_path = repo_root / "episodes" / "_fixtures" / "smoke_ep000" / "script.json"
    ep12 = load_episode_script(ep12_path, repo_root=repo_root)
    smoke = load_episode_script(smoke_path, repo_root=repo_root)
    assert audit_episode_visuals(ep12, cfg, inv) == []
    assert audit_episode_visuals(smoke, cfg, inv) == []

    # Schema accepts all 7 layouts + visual_preset + layout_payload
    base_ep = json.loads(smoke_path.read_text(encoding="utf-8"))
    ok_ep = copy.deepcopy(base_ep)
    ok_ep["visual_preset"] = "sticky_academy"
    ok_ep["scenes"][0]["layout_template"] = "split_divider_stage"
    ok_ep["scenes"][0]["layout_payload"] = {
        "title": "Compare Cans",
        "left": {"title": "Base", "quantity_grid": {"prop_id": "product_can", "count": 3}},
        "right": {"title": "Anchored", "quantity_grid": {"prop_id": "product_can", "count": 7}},
    }
    ok_ep["scenes"][1]["layout_template"] = "evidence_card"
    ok_ep["scenes"][1]["layout_payload"] = {
        "mode": "quote",
        "source": "Study Brief",
        "headline": "Anchors raise quantities fast.",
        "highlight_phrase": "quantities fast",
    }
    ok_ep["scenes"][2]["layout_template"] = "equation_stage"
    ok_ep["scenes"][2]["layout_payload"] = {
        "lhs": ["Cue", {"label": "Rush", "prop_id": "clock_timer"}],
        "lhs_operator": "+",
        "operator": "=",
        "rhs": {"label": "Overspend"},
        "stamps": ["prohibition", {"stamp_id": "check", "label": "PAUSE"}],
    }
    assert validate_against_schema(ok_ep, ep_schema) == []
    assert audit_episode_visuals(EpisodeScript.from_dict(ok_ep), cfg, inv) == []

    # Schema rejects unknown layout_payload keys, out-of-range quantity_grid count, bad template
    bad_key = copy.deepcopy(ok_ep)
    bad_key["scenes"][0]["layout_payload"]["unexpected_field"] = True
    assert validate_against_schema(bad_key, ep_schema)

    bad_count_zero = copy.deepcopy(ok_ep)
    bad_count_zero["scenes"][0]["layout_payload"]["left"]["quantity_grid"]["count"] = 0
    assert validate_against_schema(bad_count_zero, ep_schema)

    bad_count_high = copy.deepcopy(ok_ep)
    bad_count_high["scenes"][0]["layout_payload"]["left"]["quantity_grid"]["count"] = 25
    assert validate_against_schema(bad_count_high, ep_schema)

    bad_tpl = copy.deepcopy(ok_ep)
    bad_tpl["scenes"][0]["layout_template"] = "not_a_real_layout"
    assert validate_against_schema(bad_tpl, ep_schema)

    # Auditor skips legacy prop-slot checks & does not count toward typography card ratio
    ep12_raw = json.loads(ep12_path.read_text(encoding="utf-8"))
    skip_ep = copy.deepcopy(ep12_raw)
    skip_ep["visual_preset"] = "classic_stick"
    for idx, layout in enumerate(sorted(EXPECTED_LAYOUTS), start=1):
        sc = skip_ep["scenes"][idx]
        sc["layout_template"] = layout
        sc["prop_ids"] = ["brain_bulb", "clock_timer", "price_tag"]
        sc["incremental_layers"].append(
            {
                "offset_sec": 1.0,
                "layer_type": "prop_add",
                "description": "Ignored on structured layout",
                "prop_id": "brain_bulb",
            }
        )
    # Also turn extra scenes into alternating structured layouts (>25% total) to verify
    # structured layouts do NOT trigger VIS-TYPO-CARD-OVERUSE
    alt = ("chalkboard_stage", "flow_diagram_stage")
    for idx in range(8, 28):
        skip_ep["scenes"][idx]["layout_template"] = alt[idx % 2]
    skip_codes = {
        v.code for v in audit_episode_visuals(EpisodeScript.from_dict(skip_ep), cfg, inv)
    }
    assert "VIS-DUP-PROP-ADD" not in skip_codes
    assert "VIS-DROPPED-BASE-PROP" not in skip_codes
    assert "VIS-TYPO-CARD-OVERUSE" not in skip_codes
    assert "VIS-LAYOUT-RHYTHM" not in skip_codes

    # Rhythm rule PASS (max 2 consecutive) vs FAIL (3 consecutive)
    rhythm_pass = copy.deepcopy(ok_ep)
    rhythm_pass["scenes"][0]["layout_template"] = "chalkboard_stage"
    rhythm_pass["scenes"][1]["layout_template"] = "chalkboard_stage"
    rhythm_pass["scenes"][2]["layout_template"] = "evidence_card"
    assert audit_episode_visuals(EpisodeScript.from_dict(rhythm_pass), cfg, inv) == []

    rhythm_fail = copy.deepcopy(ok_ep)
    rhythm_fail["scenes"][0]["layout_template"] = "chalkboard_stage"
    rhythm_fail["scenes"][1]["layout_template"] = "chalkboard_stage"
    rhythm_fail["scenes"][2]["layout_template"] = "chalkboard_stage"
    fail_codes = {
        v.code for v in audit_episode_visuals(EpisodeScript.from_dict(rhythm_fail), cfg, inv)
    }
    assert "VIS-LAYOUT-RHYTHM" in fail_codes

    # VisualInvariants validation rejects invalid max_consecutive_same_layout
    inv_raw = json.loads((repo_root / "config" / "visual_invariants.json").read_text("utf-8"))
    for bad_val in (0, -1, True, "2"):
        mut = copy.deepcopy(inv_raw)
        mut["max_consecutive_same_layout"] = bad_val
        with pytest.raises(ValueError):
            VisualInvariants.from_dict(mut)
