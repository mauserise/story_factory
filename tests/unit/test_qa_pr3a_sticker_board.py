"""Pure-Python unit tests for PR 3A sticky_academy_v2 Sticker-Board engine foundation."""

from __future__ import annotations

import copy
import dataclasses
import json
from pathlib import Path

from scripts.audit_dom import (
    _build_full_canvas_doc,
    _key_ticks_for_scene,
    build_synthetic_matrix,
)
from scripts.audit_visuals import (
    audit_episode_visuals_with_warnings,
    compute_rendered_beat_offsets_sec,
)
from scripts.cli import remap_scene_timeline
from scripts.core.config_loader import (
    find_repo_root,
    load_channel_config,
    load_episode_script,
    load_visual_invariants,
)
from scripts.core.contracts import (
    ColumnCardSide,
    ColumnCardsSpec,
    EpisodeScript,
    EvidenceChartPoint,
    IncrementalLayerEvent,
    LayoutPayload,
    QuantityGridSpec,
    SceneAudioTiming,
    SpeechNoteSpec,
    SplitColumnSpec,
    StageChromeSpec,
    WordByWordTitleSpec,
    WordTimestamp,
)
from scripts.render.playwright_stage import (
    PlaywrightStageRenderer,
    _build_base_plate_html,
    _build_bobble_microlife_js,
    _build_overlay_html,
    _build_type_c_html,
    _build_type_d_html,
    compute_overlay_active_windows,
    compute_type_d_active_windows,
    compute_type_d_beats,
    resolve_palette_colors,
)
from scripts.render.sticky_layouts import (
    build_sticky_layout_html,
    compute_evidence_card_beats,
    compute_split_divider_beats,
    compute_sticky_layout_active_windows,
)
from scripts.render.theme_and_assets import resolve_scene_theme
from scripts.validate_build import check_configs_and_data_banks, validate_episode_dir


def _load_fixtures():
    root = find_repo_root()
    cfg = load_channel_config(repo_root=root)
    inv = load_visual_invariants(repo_root=root)
    ep12 = load_episode_script(
        root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json",
        repo_root=root,
    )
    smoke = load_episode_script(
        root / "episodes" / "_fixtures" / "smoke_ep000" / "script.json",
        repo_root=root,
    )
    colors = resolve_palette_colors(ep12, cfg)
    return root, cfg, inv, ep12, smoke, colors


def test_stage_chrome_and_microlife_theme_defaults_overrides_and_schema(tmp_path: Path) -> None:
    root, cfg, _, ep12, smoke, _ = _load_fixtures()

    # Active ep12 is sticky_academy_v2 (all 5 flags default False)
    ep12_theme = resolve_scene_theme(ep12, ep12.scenes[3], cfg)
    assert ep12_theme.show_ground_line is False
    assert ep12_theme.show_prop_card is False
    assert ep12_theme.show_focal_halo is False
    assert ep12_theme.show_callout_pill is False
    assert ep12_theme.enable_microlife is False

    # Legacy presets keep all 5 flags True
    legacy_ep = dataclasses.replace(ep12, visual_preset="sticky_academy")
    legacy_theme = resolve_scene_theme(legacy_ep, legacy_ep.scenes[3], cfg)
    assert legacy_theme.show_ground_line is True
    assert legacy_theme.show_prop_card is True
    assert legacy_theme.show_focal_halo is True
    assert legacy_theme.show_callout_pill is True
    assert legacy_theme.enable_microlife is True

    classic_ep = dataclasses.replace(ep12, visual_preset="classic_stick")
    classic_theme = resolve_scene_theme(classic_ep, classic_ep.scenes[3], cfg)
    assert (
        classic_theme.show_ground_line,
        classic_theme.show_prop_card,
        classic_theme.show_focal_halo,
        classic_theme.show_callout_pill,
        classic_theme.enable_microlife,
    ) == (True, True, True, True, True)

    smoke_theme = resolve_scene_theme(smoke, smoke.scenes[0], cfg)
    assert (
        smoke_theme.show_ground_line,
        smoke_theme.show_prop_card,
        smoke_theme.show_focal_halo,
        smoke_theme.show_callout_pill,
        smoke_theme.enable_microlife,
    ) == (True, True, True, True, True)

    # sticky_academy_v2 inherits clean_white/rounded/bobble and turns all 5 flags False
    v2_ep = dataclasses.replace(ep12, visual_preset="sticky_academy_v2")
    clean_sc = dataclasses.replace(
        ep12.scenes[3],
        canvas_style=None,
        font_style=None,
        character_style=None,
        stage_chrome=None,
        enable_microlife=None,
    )
    v2_theme = resolve_scene_theme(v2_ep, clean_sc, cfg)
    assert v2_theme.canvas_style == "clean_white"
    assert v2_theme.font_style == "rounded"
    assert v2_theme.character_style == "bobble"
    assert v2_theme.show_ground_line is False
    assert v2_theme.show_prop_card is False
    assert v2_theme.show_focal_halo is False
    assert v2_theme.show_callout_pill is False
    assert v2_theme.enable_microlife is False

    # Partial per-scene opt-in overrides work independently
    opt_sc = dataclasses.replace(
        clean_sc,
        stage_chrome=StageChromeSpec(show_ground_line=True, show_callout_pill=True),
        enable_microlife=True,
    )
    opt_theme = resolve_scene_theme(v2_ep, opt_sc, cfg)
    assert opt_theme.show_ground_line is True
    assert opt_theme.show_prop_card is False
    assert opt_theme.show_focal_halo is False
    assert opt_theme.show_callout_pill is True
    assert opt_theme.enable_microlife is True

    # JSON schema + EpisodeScript.from_dict round-trip
    raw = json.loads(
        (root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json").read_text(
            encoding="utf-8"
        )
    )
    mut = copy.deepcopy(raw)
    mut["visual_preset"] = "sticky_academy_v2"
    mut["scenes"][3]["stage_chrome"] = {"show_focal_halo": True, "show_ground_line": False}
    mut["scenes"][3]["enable_microlife"] = False
    mut["scenes"][3]["speech_notes"][0]["exit_offset_sec"] = 4.5
    mut["scenes"][3]["incremental_layers"][0]["exit_offset_sec"] = 5.0
    ep_file = tmp_path / "script.json"
    ep_file.write_text(json.dumps(mut), encoding="utf-8")
    loaded = load_episode_script(ep_file, repo_root=root)
    assert loaded.scenes[3].stage_chrome == StageChromeSpec(
        show_ground_line=False, show_focal_halo=True
    )
    assert loaded.scenes[3].enable_microlife is False
    assert loaded.scenes[3].speech_notes[0].exit_offset_sec == 4.5
    assert loaded.scenes[3].incremental_layers[0].exit_offset_sec == 5.0
    assert EpisodeScript.from_dict(mut).scenes[3].enable_microlife is False


def test_base_and_overlay_chrome_suppression_and_opt_in() -> None:
    _, cfg, _, ep12, _, colors = _load_fixtures()
    v2_ep = dataclasses.replace(ep12, visual_preset="sticky_academy_v2")
    sc = dataclasses.replace(
        ep12.scenes[3],
        layout_template="character_prop_stage",
        character_pose="standing_explain",
        character_expression="curious",
        prop_ids=("wallet",),
        canvas_style=None,
        font_style=None,
        character_style=None,
        stage_chrome=None,
        enable_microlife=None,
        incremental_layers=(
            IncrementalLayerEvent(
                offset_sec=0.8,
                exit_offset_sec=3.0,
                layer_type="prop_add",
                description="Add product can",
                prop_id="product_can",
            ),
            IncrementalLayerEvent(
                offset_sec=3.2,
                exit_offset_sec=5.0,
                layer_type="pose_expression_change",
                description="Swap pose",
                target_pose="pointing_callout",
                target_expression="confident",
            ),
        ),
        kinetic_callouts=("SHOULD BE HIDDEN",),
    )

    v2_base = _build_base_plate_html(v2_ep, sc, cfg, colors)
    v2_ov = _build_overlay_html(v2_ep, sc, cfg, colors)
    for token in ("stage-ground", "ground-path", "prop-stage-card", "focal-halo"):
        assert token not in v2_base
    for token in (
        "ov-char-ground",
        "ov-ground-path-1",
        "ov-ground-path-2",
        "ov-secondary-halo",
        "callout-banner",
    ):
        assert token not in v2_ov

    # Per-scene opt-in restores selected chrome cleanly
    opt_sc = dataclasses.replace(
        sc,
        stage_chrome=StageChromeSpec(
            show_ground_line=True,
            show_prop_card=True,
            show_focal_halo=True,
            show_callout_pill=True,
        ),
    )
    opt_base = _build_base_plate_html(v2_ep, opt_sc, cfg, colors)
    opt_ov = _build_overlay_html(v2_ep, opt_sc, cfg, colors)
    for token in ("stage-ground", "ground-path", "prop-stage-card", "focal-halo"):
        assert token in opt_base
    for token in ("ov-char-ground", "ov-ground-path-1", "ov-secondary-halo", "callout-banner"):
        assert token in opt_ov

    # Legacy sticky_academy keeps chrome intact
    legacy_ep = dataclasses.replace(ep12, visual_preset="sticky_academy")
    leg_base = _build_base_plate_html(legacy_ep, sc, cfg, colors)
    leg_ov = _build_overlay_html(legacy_ep, sc, cfg, colors)
    assert "stage-ground" in leg_base
    assert "prop-stage-card" in leg_base
    assert "focal-halo" in leg_base
    assert "ov-ground-path-1" in leg_ov
    assert "ov-secondary-halo" in leg_ov
    assert "callout-banner" in leg_ov


def test_zero_continuous_microlife_loops_on_sticky_academy_v2() -> None:
    _, cfg, _, ep12, _, colors = _load_fixtures()
    renderer = PlaywrightStageRenderer(cfg)

    disabled_js = _build_bobble_microlife_js(5000.0, enabled=False)
    assert "const __SF_ML_ENABLED = false;" in disabled_js
    assert "__SF_APPLY_BOBBLE_MICROLIFE" not in disabled_js

    v2_ep = dataclasses.replace(ep12, visual_preset="sticky_academy_v2")
    legacy_ep = dataclasses.replace(ep12, visual_preset="sticky_academy")
    sc = dataclasses.replace(
        ep12.scenes[3],
        layout_template="character_prop_stage",
        layout_payload=None,
        character_style="bobble",
        character_cast=(),
        stage_chrome=None,
        enable_microlife=None,
    )
    assert renderer._count_live_bobble_characters(v2_ep, sc) == 0
    assert renderer._count_live_bobble_characters(legacy_ep, sc) >= 1

    # Opt-in enables microlife counting and JS again
    sc_opt = dataclasses.replace(sc, enable_microlife=True)
    assert renderer._count_live_bobble_characters(v2_ep, sc_opt) >= 1

    v2_base = _build_base_plate_html(v2_ep, sc, cfg, colors, speech_duration_sec=6.0)
    v2_ov = _build_overlay_html(v2_ep, sc, cfg, colors, speech_duration_sec=6.0)
    assert "__SF_APPLY_BOBBLE_MICROLIFE" not in v2_base
    assert "__SF_APPLY_BOBBLE_MICROLIFE" not in v2_ov
    assert 'class="ov-char-microlife' not in v2_ov

    type_c_sc = dataclasses.replace(
        sc, motion_tier="type_C", layout_template="standard", character_style="bobble"
    )
    v2_type_c = _build_type_c_html(type_c_sc, cfg, colors, episode=v2_ep, duration_sec=6.0)
    assert "__SF_APPLY_BOBBLE_MICROLIFE" not in v2_type_c
    assert "const __SF_ML_ENABLED = false;" in v2_type_c

    chalk_sc = dataclasses.replace(
        next(s for s in ep12.scenes if s.layout_template == "chalkboard_stage"),
        character_style="bobble",
    )
    v2_chalk = build_sticky_layout_html(v2_ep, chalk_sc, cfg, colors, speech_duration_sec=6.0)
    assert "__SF_APPLY_BOBBLE_MICROLIFE" not in v2_chalk
    assert "const __SF_ML_ENABLED = false;" in v2_chalk

    # Full-canvas doc builder in audit_dom respects theme.enable_microlife
    dom_v2_chalk = _build_full_canvas_doc(v2_ep, chalk_sc, cfg, colors, 6.0)
    dom_leg_chalk = _build_full_canvas_doc(legacy_ep, chalk_sc, cfg, colors, 6.0)
    assert "__SF_APPLY_BOBBLE_MICROLIFE" not in dom_v2_chalk
    assert "__SF_APPLY_BOBBLE_MICROLIFE" in dom_leg_chalk


def test_exit_offset_sec_validation_remap_html_and_active_windows(tmp_path: Path) -> None:
    root, cfg, inv, ep12, smoke, colors = _load_fixtures()
    _, study_bank, roadmap = check_configs_and_data_banks(root, cfg)
    assert study_bank is not None and roadmap is not None
    raw_smoke = json.loads(
        (root / "episodes" / "_fixtures" / "smoke_ep000" / "script.json").read_text(
            encoding="utf-8"
        )
    )

    # Valid exit_offset_sec passes validator and audit_visuals
    valid_sc = dataclasses.replace(
        smoke.scenes[0],
        duration_sec=6.0,
        speech_notes=(
            SpeechNoteSpec(text="Wait... why?", offset_sec=0.5, exit_offset_sec=3.0),
        ),
        incremental_layers=(
            IncrementalLayerEvent(
                offset_sec=1.0,
                exit_offset_sec=3.5,
                layer_type="prop_add",
                description="Add can",
                prop_id="product_can",
            ),
        ),
    )
    valid_dir = tmp_path / "valid" / "smoke_ep000"
    valid_dir.mkdir(parents=True, exist_ok=True)
    valid_raw = copy.deepcopy(raw_smoke)
    valid_raw["scenes"][0]["duration_sec"] = 6.0
    valid_raw["scenes"][0]["speech_notes"] = [
        {"text": "Wait... why?", "offset_sec": 0.5, "exit_offset_sec": 3.0}
    ]
    valid_raw["scenes"][0]["incremental_layers"] = [
        {
            "offset_sec": 1.0,
            "exit_offset_sec": 3.5,
            "layer_type": "prop_add",
            "description": "Add can",
            "prop_id": "product_can",
        }
    ]
    (valid_dir / "script.json").write_text(json.dumps(valid_raw), encoding="utf-8")
    v_ok, _ = validate_episode_dir(valid_dir, cfg, study_bank, roadmap, inv)
    assert not [v for v in v_ok if v.code == "SB-LAYER-OFFSET"]

    # Invalid exit_offset_sec <= offset_sec or > duration_sec fails both validators
    bad_sc = dataclasses.replace(
        valid_sc,
        speech_notes=(
            SpeechNoteSpec(text="Too early", offset_sec=2.0, exit_offset_sec=2.0),
        ),
        incremental_layers=(
            IncrementalLayerEvent(
                offset_sec=1.0,
                exit_offset_sec=9.0,
                layer_type="prop_add",
                description="Too late",
                prop_id="product_can",
            ),
        ),
    )
    bad_dir = tmp_path / "bad" / "smoke_ep000"
    bad_dir.mkdir(parents=True, exist_ok=True)
    bad_raw = copy.deepcopy(valid_raw)
    bad_raw["scenes"][0]["speech_notes"] = [
        {"text": "Too early", "offset_sec": 2.0, "exit_offset_sec": 2.0}
    ]
    bad_raw["scenes"][0]["incremental_layers"] = [
        {
            "offset_sec": 1.0,
            "exit_offset_sec": 9.0,
            "layer_type": "prop_add",
            "description": "Too late",
            "prop_id": "product_can",
        }
    ]
    (bad_dir / "script.json").write_text(json.dumps(bad_raw), encoding="utf-8")
    v_bad, _ = validate_episode_dir(bad_dir, cfg, study_bank, roadmap, inv)
    bad_msgs = [v.message for v in v_bad if v.code == "SB-LAYER-OFFSET"]
    assert any("Layer exit_offset_sec" in m for m in bad_msgs)
    assert any("Speech note exit_offset_sec" in m for m in bad_msgs)

    bad_ep = dataclasses.replace(smoke, scenes=(bad_sc, *smoke.scenes[1:]))
    av_bad, _ = audit_episode_visuals_with_warnings(bad_ep, cfg, inv)
    av_codes = {v.code for v in av_bad}
    assert "VIS-SPEECH-NOTE-OFFSET" in av_codes
    assert "VIS-LAYOUT-OFFSET" in av_codes

    # Timeline remap scales exit_offset_sec and preserves span on anchor matches
    anchor_sc = dataclasses.replace(
        valid_sc,
        incremental_layers=(
            IncrementalLayerEvent(
                offset_sec=1.0,
                exit_offset_sec=3.0,
                layer_type="prop_add",
                description="Add can on sign",
                prop_id="product_can",
                anchor_word="sign",
            ),
        ),
    )
    timing = SceneAudioTiming(
        scene_number=1,
        start_sec=0.0,
        speech_duration_sec=8.0,
        tail_pad_sec=0.4,
        silent_pause_sec=0.0,
        total_duration_sec=9.0,
        frame_count=270,
    )
    words = [
        WordTimestamp(word="Look", start_sec=0.2, end_sec=0.5, scene_number=1),
        WordTimestamp(word="sign", start_sec=2.15, end_sec=2.5, scene_number=1),
    ]
    remapped = remap_scene_timeline(anchor_sc, timing, words)
    rem_layer = remapped.incremental_layers[0]
    assert rem_layer.offset_sec == 2.0
    assert rem_layer.exit_offset_sec is not None
    assert rem_layer.exit_offset_sec > rem_layer.offset_sec
    assert remapped.speech_notes[0].exit_offset_sec is not None
    assert remapped.speech_notes[0].exit_offset_sec > remapped.speech_notes[0].offset_sec

    # Overlay HTML wires exit_ms and <=120ms Sticker-Board pop-in
    v2_ep = dataclasses.replace(ep12, visual_preset="sticky_academy_v2")
    ov_html = _build_overlay_html(v2_ep, valid_sc, cfg, colors)
    assert '"exit_ms": 3500.0' in ov_html
    assert '"exit_ms": 3000.0' in ov_html
    assert "const IS_STICKER_BOARD = true;" in ov_html
    assert "const PROP_IN_MS = 100.0;" in ov_html
    assert "const NOTE_IN_MS = 100.0;" in ov_html
    assert "const STAMP_IN_MS = 100.0;" in ov_html
    assert "const ARROW_IN_MS = 120.0;" in ov_html

    # Active windows include exit timestamps
    wins = compute_overlay_active_windows(valid_sc, cfg, duration_sec=6.0)
    assert any(a <= 3500.0 <= b for a, b in wins)
    assert any(a <= 3000.0 <= b for a, b in wins)


def test_progressive_reveals_for_evidence_split_and_type_d() -> None:
    _, cfg, inv, ep12, _, colors = _load_fixtures()
    v2_ep = dataclasses.replace(ep12, visual_preset="sticky_academy_v2")

    # 1. evidence_card (quote, chart, combined)
    quote_sc = dataclasses.replace(
        ep12.scenes[0],
        scene_number=1,
        motion_tier="static_layered",
        layout_template="evidence_card",
        duration_sec=10.0,
        narration="Field research reveals how limits shift shopper baselines upward.",
        kinetic_callouts=(),
        incremental_layers=(),
        speech_notes=(),
        word_by_word_title=None,
        layout_payload=LayoutPayload(
            mode="quote",
            source="Journal Brief",
            date_badge="1998",
            headline="Higher limits doubled average soup purchases in field tests.",
            highlight_phrase="doubled average soup purchases",
            footnote="Wansink et al. (1998)",
        ),
    )
    comb_sc = dataclasses.replace(
        quote_sc,
        scene_number=2,
        layout_payload=LayoutPayload(
            mode="combined",
            source="Lab Trial",
            headline="Anchors lift purchase counts immediately.",
            highlight_phrase="lift purchase counts",
            footnote="Study 2",
            chart_type="bar",
            chart_points=(
                EvidenceChartPoint(label="Control", value=3.3),
                EvidenceChartPoint(label="Limit 4", value=3.5),
                EvidenceChartPoint(label="Limit 12", value=7.0),
            ),
            trend_label="+112%",
        ),
    )
    chart_sc = dataclasses.replace(
        quote_sc,
        scene_number=3,
        layout_payload=LayoutPayload(
            mode="chart",
            source="Store Audit",
            title="Cans per Basket",
            chart_type="line",
            chart_points=(
                EvidenceChartPoint(label="A", value=2.0),
                EvidenceChartPoint(label="B", value=4.0),
                EvidenceChartPoint(label="C", value=7.0),
            ),
            footnote="Field sample",
        ),
    )
    for sc in (quote_sc, comb_sc, chart_sc):
        plan = compute_evidence_card_beats(sc, duration_sec=10.0)
        assert max(plan["all_beats_ms"]) > 2600.0
        doc = build_sticky_layout_html(v2_ep, sc, cfg, colors, duration_sec=10.0)
        assert 'id="ev-masthead"' in doc
        assert "FOOTNOTE_MS" in doc
        wins = compute_sticky_layout_active_windows(sc, cfg, duration_sec=10.0)
        late_beat = max(plan["all_beats_ms"])
        assert any(a <= late_beat <= b for a, b in wins)

    # 2. split_divider_stage with metric + points + quantity_grid
    split_sc = dataclasses.replace(
        quote_sc,
        scene_number=4,
        layout_template="split_divider_stage",
        duration_sec=10.0,
        layout_payload=LayoutPayload(
            title="Same Soup, Different Cue",
            left=SplitColumnSpec(
                title="No Sign",
                metric="3.3 CANS",
                tone="positive",
                points=("Feels ordinary", "Low anchor"),
                quantity_grid=QuantityGridSpec(prop_id="product_can", count=3),
            ),
            right=SplitColumnSpec(
                title="Limit 12",
                metric="7.0 CANS",
                tone="warning",
                points=("Feels urgent", "High anchor"),
                quantity_grid=QuantityGridSpec(prop_id="product_can", count=4),
            ),
        ),
    )
    split_plan = compute_split_divider_beats(split_sc, duration_sec=10.0)
    assert len(split_plan["sub_anims"]) == 6
    assert max(split_plan["all_beats_ms"]) > 2600.0
    split_doc = build_sticky_layout_html(v2_ep, split_sc, cfg, colors, duration_sec=10.0)
    assert 'id="split-left-metric"' in split_doc
    assert 'id="split-right-pt-1"' in split_doc
    split_wins = compute_sticky_layout_active_windows(split_sc, cfg, duration_sec=10.0)
    assert any(a <= max(split_plan["all_beats_ms"]) <= b for a, b in split_wins)

    # 3. type_D progressive reveals beyond 620ms
    type_d_sc = dataclasses.replace(
        quote_sc,
        scene_number=5,
        motion_tier="type_D",
        layout_template="split_comparison",
        duration_sec=10.0,
        layout_payload=None,
        column_cards=ColumnCardsSpec(
            left=ColumnCardSide(
                title="INTUITION",
                metric="HARD CAP",
                prop_id="price_tag",
                points=("Feels safe", "Stops hoarding"),
            ),
            right=ColumnCardSide(
                title="MECHANISM",
                metric="HIGH TARGET",
                prop_id="iron_anchor",
                points=("Resets norm", "Lifts cart size"),
            ),
        ),
    )
    d_plan = compute_type_d_beats(type_d_sc, cfg, duration_sec=10.0)
    assert len(d_plan["sub_anims"]) == 6
    assert max(d_plan["all_beats_ms"]) > 620.0
    d_doc = _build_type_d_html(type_d_sc, cfg, colors, episode=v2_ep, duration_sec=10.0)
    assert 'id="col-l-metric"' in d_doc
    assert 'id="col-r-pt-1"' in d_doc
    assert "SUB_ANIMS" in d_doc
    d_wins = compute_type_d_active_windows(type_d_sc, cfg, duration_sec=10.0)
    assert any(a <= max(d_plan["all_beats_ms"]) <= b for a, b in d_wins)

    # VIS-RENDERED-HOLD passes with 0 violations on 10s sticky_academy_v2 episode
    v2_prog_ep = dataclasses.replace(
        v2_ep,
        is_smoke_fixture=True,
        scenes=(quote_sc, comb_sc, chart_sc, split_sc, type_d_sc),
    )
    v_prog, w_prog = audit_episode_visuals_with_warnings(v2_prog_ep, cfg, inv)
    hold_errs = [v for v in v_prog if v.code == "VIS-RENDERED-HOLD"]
    assert hold_errs == [], f"Unexpected VIS-RENDERED-HOLD errors: {hold_errs}"
    assert w_prog == []

    # Rendered beat offsets include exit_offset_sec on stage scenes
    exit_stage_sc = dataclasses.replace(
        ep12.scenes[3],
        scene_number=6,
        layout_template="character_prop_stage",
        duration_sec=8.0,
        kinetic_callouts=("HIDDEN",),
        word_by_word_title=WordByWordTitleSpec(text="Exit Test Cue", start_offset_sec=0.2),
        speech_notes=(
            SpeechNoteSpec(text="Wait... really?", offset_sec=0.5, exit_offset_sec=3.5),
        ),
        incremental_layers=(
            IncrementalLayerEvent(
                offset_sec=1.5,
                exit_offset_sec=5.5,
                layer_type="prop_add",
                description="Add can",
                prop_id="product_can",
            ),
            IncrementalLayerEvent(
                offset_sec=4.0,
                layer_type="kinetic_callout",
                description="Hidden callout should not count",
                label="NOT SHOWN",
            ),
        ),
    )
    rendered_beats = compute_rendered_beat_offsets_sec(v2_ep, exit_stage_sc, cfg)
    assert 3.5 in rendered_beats
    assert 5.5 in rendered_beats
    assert 4.0 not in rendered_beats

    # ep012 stays at 0 blocking violations
    v_ep12, _ = audit_episode_visuals_with_warnings(ep12, cfg, inv)
    assert v_ep12 == []


def test_audit_dom_microlife_gating_matrix_entry_and_exit_ticks() -> None:
    root, cfg, _, _, _, _ = _load_fixtures()
    src = (root / "scripts" / "audit_dom.py").read_text(encoding="utf-8")
    assert "enable_microlife=True" not in src

    entries = build_synthetic_matrix(cfg)
    by_label = {label: (ep, sc) for label, ep, sc in entries}
    assert "sticky_v2_sticker_board" in by_label
    v2_ep, v2_sc = by_label["sticky_v2_sticker_board"]
    assert v2_ep.visual_preset == "sticky_academy_v2"
    v2_theme = resolve_scene_theme(v2_ep, v2_sc, cfg)
    assert v2_theme.show_ground_line is False
    assert v2_theme.show_prop_card is False
    assert v2_theme.show_focal_halo is False
    assert v2_theme.show_callout_pill is False
    assert v2_theme.enable_microlife is False

    ticks = _key_ticks_for_scene(v2_sc, cfg, v2_sc.duration_sec * 1000.0)
    # speech_note 0.5..3.0 -> mid 1750, post 3150; stamp 3.6..5.4 -> mid 4500, post 5550
    for expected_ms in (240.0, 1750.0, 3150.0, 2000.0, 3350.0, 4300.0, 5350.0, 4500.0, 5550.0):
        assert expected_ms in ticks
