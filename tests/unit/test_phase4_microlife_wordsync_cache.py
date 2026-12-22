"""Pure-Python unit tests for Phase 4: bobble micro-life, word-sync, titles, cache, stage fixes."""

from __future__ import annotations

import copy
import dataclasses
import json
import re
import shutil
from pathlib import Path

import pytest

import scripts.cli as cli_mod
from scripts.audit_visuals import audit_episode_visuals, rects_overlap_area
from scripts.core.config_loader import (
    find_repo_root,
    load_channel_config,
    load_episode_script,
    load_visual_invariants,
    validate_against_schema,
)
from scripts.core.contracts import (
    EpisodeScript,
    Scene,
    SceneAudioTiming,
    WordTimestamp,
)
from scripts.render.contact_sheet import _build_full_canvas_scene_html
from scripts.render.playwright_stage import (
    BOBBLE_BLINK_DURATION_MS,
    BOBBLE_BLINK_OFFSETS_MS,
    BOBBLE_BLINK_PERIOD_MS,
    STAGE_LAYOUT_VARIANTS,
    VALID_EXPRESSIONS,
    _build_base_plate_html,
    _build_bobble_character_svg,
    _build_character_svg,
    _build_impact_text_html,
    _build_overlay_html,
    _build_rapid_word_flash_html,
    _build_section_card_html,
    _resolve_rapid_word_flash_beats,
    compute_bobble_microlife_state,
    compute_speech_note_rect,
    compute_stage_slots,
    compute_word_by_word_title_rect,
    resolve_palette_colors,
)
from scripts.render.scene_cache import (
    SCENE_CACHE_SCHEMA_VERSION,
    SceneCache,
    compute_scene_cache_hash,
    parse_reroll_scenes,
)
from scripts.render.sticky_layouts import build_sticky_layout_html
from scripts.validate_build import check_engine_hygiene


def _load_ep12_and_cfg():
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    ep = load_episode_script(
        repo_root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json",
        repo_root=repo_root,
    )
    colors = resolve_palette_colors(ep, cfg)
    return repo_root, cfg, ep, colors


def test_bobble_microlife_state_and_svg_layers_leave_classic_stick_untouched() -> None:
    _, cfg, ep, colors = _load_ep12_and_cfg()

    # Never blink or open mouth at t=0
    assert compute_bobble_microlife_state(0.0, 8000.0, 2) == ((False, False), (False, False))

    # Crisp 140ms blink cycle every 3200ms, staggered per character index
    o0, o1 = BOBBLE_BLINK_OFFSETS_MS[0], BOBBLE_BLINK_OFFSETS_MS[1]
    assert compute_bobble_microlife_state(o0 + 50.0, 8000.0, 2)[0][0] is True
    assert compute_bobble_microlife_state(o0 + 50.0, 8000.0, 2)[1][0] is False
    after_blink = o0 + BOBBLE_BLINK_DURATION_MS + 10.0
    assert compute_bobble_microlife_state(after_blink, 8000.0, 2)[0][0] is False
    next_blink = o0 + BOBBLE_BLINK_PERIOD_MS + 20.0
    assert compute_bobble_microlife_state(next_blink, 8000.0, 2)[0][0] is True
    assert compute_bobble_microlife_state(o1 + 40.0, 8000.0, 2)[1][0] is True

    # 2-frame talking mouth strictly during 0 < t_ms <= speech_end_ms, char 0 only
    assert compute_bobble_microlife_state(220.0, 8000.0, 2) == ((False, True), (False, False))
    assert compute_bobble_microlife_state(400.0, 8000.0, 2)[0][1] is False
    assert compute_bobble_microlife_state(8500.0, 8000.0, 2)[0][1] is False

    # All 6 bobble expressions split cleanly into brows/eyes/mouth micro-life groups
    for expr in sorted(VALID_EXPRESSIONS):
        svg = _build_bobble_character_svg(
            cfg, "standing_explain", expr, "scarf", colors["warning"], char_index=0
        )
        assert 'data-bobble-microlife="true"' in svg
        assert 'class="bobble-brows"' in svg
        assert 'class="bobble-eyes-open"' in svg
        assert 'class="bobble-eyes-closed"' in svg
        assert 'class="bobble-mouth-closed"' in svg
        assert 'class="bobble-mouth-open"' in svg
        assert "ns0:" not in svg

    # classic_stick remains 100% untouched
    stick_svg = _build_character_svg(
        cfg, "standing_explain", "curious", "tie", colors["cobalt"], style="stick"
    )
    assert "data-bobble-microlife" not in stick_svg
    assert "bobble-eyes-closed" not in stick_svg
    assert "bobble-mouth-open" not in stick_svg

    # Legacy sticky_academy + bobble base_plate & overlay both carry micro-life hooks
    legacy_ep = dataclasses.replace(ep, visual_preset="sticky_academy")
    s4 = dataclasses.replace(
        ep.scenes[3],
        layout_template="character_prop_stage",
        layout_payload=None,
        character_style="bobble",
        character_cast=(),
    )
    s4_base = _build_base_plate_html(legacy_ep, s4, cfg, colors, speech_duration_sec=8.0)
    s4_ov = _build_overlay_html(legacy_ep, s4, cfg, colors, speech_duration_sec=8.0)
    assert 'data-bobble-microlife="true"' in s4_base
    assert "window.__SF_APPLY_BOBBLE_MICROLIFE" in s4_base
    assert "const __SF_ML_SPEECH_END_MS = 8000.00;" in s4_base
    assert 'id="ov-microlife-0"' in s4_ov
    assert "bobble-eyes-closed-patch" in s4_ov
    assert "bobble-mouth-open-patch" in s4_ov
    assert "const __SF_ML_SPEECH_END_MS = 8000.00;" in s4_ov

    # Type B S02 does not render static face patch overlays over Ken Burns zoom
    s2 = ep.scenes[1]
    assert s2.motion_tier == "type_B"
    s2_ov = _build_overlay_html(legacy_ep, s2, cfg, colors, speech_duration_sec=6.0)
    assert 'id="ov-microlife-0"' not in s2_ov

    # Structured sticky layout wires __SF_APPLY_BOBBLE_MICROLIFE; contact sheet disables it
    chalk_scene = dataclasses.replace(
        next(s for s in ep.scenes if s.layout_template == "chalkboard_stage"),
        character_style="bobble",
    )
    chalk_html = build_sticky_layout_html(
        legacy_ep, chalk_scene, cfg, colors, speech_duration_sec=7.5
    )
    assert "const __SF_ML_ENABLED = true;" in chalk_html
    assert "const __SF_ML_SPEECH_END_MS = 7500.00;" in chalk_html
    assert "window.__SF_APPLY_BOBBLE_MICROLIFE(ms);" in chalk_html

    cs_chalk = _build_full_canvas_scene_html(legacy_ep, chalk_scene, cfg, colors)
    assert "const __SF_ML_ENABLED = false;" in cs_chalk


def test_rapid_word_flash_tts_sync_stem_match_and_fallback() -> None:
    _, cfg, ep, colors = _load_ep12_and_cfg()
    s5 = dataclasses.replace(
        ep.scenes[4],
        layout_template="rapid_word_flash",
        flash_words=("SOUP AISLE", "BRIGHT SIGN", "LIMIT 12", "PER CUSTOMER"),
    )
    assert list(s5.flash_words) == ["SOUP AISLE", "BRIGHT SIGN", "LIMIT 12", "PER CUSTOMER"]

    # Fallback without word_timestamps or layer_offsets_sec preserves exact 25% spacing
    fb = _resolve_rapid_word_flash_beats(s5, duration_sec=7.0)
    assert [b["offset_ms"] for b in fb] == [0.0, 1750.0, 3500.0, 5250.0]

    # Realistic 7.0s TTS words where "Limit" is spoken at 5.1s (NOT 3.5s quarter)
    tokens = [
        ("She", 0.0, 0.2),
        ("turns", 0.2, 0.5),
        ("into", 0.5, 0.7),
        ("the", 0.7, 0.8),
        ("soup", 0.8, 1.2),
        ("aisle", 1.2, 1.6),
        ("and", 1.6, 1.8),
        ("spots", 1.8, 2.2),
        ("a", 2.2, 2.3),
        ("bright", 2.3, 2.8),
        ("display", 2.8, 3.3),
        ("sign.", 3.3, 3.8),
        ("In", 3.9, 4.1),
        ("bold", 4.1, 4.4),
        ("letters", 4.4, 4.8),
        ("reads", 4.8, 5.1),
        ("Limit", 5.1, 5.5),
        ("12", 5.5, 5.9),
        ("per", 5.9, 6.1),
        ("customer.", 6.1, 6.7),
    ]
    base_start = 10.0
    words = [
        WordTimestamp(word=w, start_sec=base_start + st, end_sec=base_start + en, scene_number=5)
        for w, st, en in tokens
    ]
    synced = _resolve_rapid_word_flash_beats(
        s5, duration_sec=7.0, word_timestamps=words, scene_start_sec=base_start
    )
    by_text = {b["text"]: b["offset_ms"] for b in synced}
    assert by_text["SOUP AISLE"] == 0.0
    assert by_text["BRIGHT SIGN"] == pytest.approx(2200.0, abs=10.0)
    assert by_text["LIMIT 12"] == pytest.approx(5000.0, abs=10.0)
    assert by_text["LIMIT 12"] > 4500.0  # strictly later than premature 3500ms quarter
    assert by_text["PER CUSTOMER"] == pytest.approx(5800.0, abs=10.0)

    # Layer-offsets-only sync snaps LIMIT 12 to Layer 1's resolved offset
    layer_only = _resolve_rapid_word_flash_beats(
        s5, layer_offsets_sec=[2.4, 5.05, 5.85], duration_sec=7.0
    )
    layer_map = {b["text"]: b["offset_ms"] for b in layer_only}
    assert layer_map["LIMIT 12"] == pytest.approx(5050.0, abs=10.0)
    assert layer_map["PER CUSTOMER"] == pytest.approx(5850.0, abs=10.0)

    # Stem matching: "steer" matches "STEERS" in S35
    s35 = dataclasses.replace(
        ep.scenes[34],
        layout_template="rapid_word_flash",
        flash_words=("PRICE TAG", "NEXT DOOR", "STEERS", "WHAT YOU PAY"),
    )
    assert s35.layout_template == "rapid_word_flash"
    s35_words = [
        WordTimestamp("unrelated", 0.5, 1.0, 35),
        WordTimestamp("price", 1.5, 1.8, 35),
        WordTimestamp("tag", 1.8, 2.1, 35),
        WordTimestamp("next", 2.8, 3.1, 35),
        WordTimestamp("door", 3.1, 3.4, 35),
        WordTimestamp("steer", 4.6, 5.0, 35),
        WordTimestamp("what", 5.2, 5.4, 35),
        WordTimestamp("you", 5.4, 5.6, 35),
        WordTimestamp("pay", 5.6, 6.0, 35),
    ]
    s35_beats = _resolve_rapid_word_flash_beats(
        s35, duration_sec=7.0, word_timestamps=s35_words, scene_start_sec=0.0
    )
    s35_map = {b["text"]: b["offset_ms"] for b in s35_beats}
    assert s35_map["STEERS"] == pytest.approx(4500.0, abs=10.0)
    assert s35_map["WHAT YOU PAY"] == pytest.approx(5100.0, abs=10.0)

    flash_html = _build_rapid_word_flash_html(
        ep, s5, cfg, colors, duration_sec=7.0, word_timestamps=words, scene_start_sec=base_start
    )
    assert '"offset_ms": 5000.0' in flash_html


def test_word_by_word_title_schema_bounds_and_overlay_html() -> None:
    repo_root, cfg, ep, colors = _load_ep12_and_cfg()
    schema_path = repo_root / "config" / "schemas" / "episode_script.schema.json"
    inv = load_visual_invariants(repo_root=repo_root)

    raw_ep = json.loads(
        (repo_root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json").read_text(
            encoding="utf-8"
        )
    )
    assert validate_against_schema(raw_ep, schema_path) == []

    # String shorthand & object form both pass; bad field/length rejected
    ok_str = copy.deepcopy(raw_ep)
    ok_str["scenes"][3]["word_by_word_title"] = "Short Title Test"
    assert validate_against_schema(ok_str, schema_path) == []

    bad_obj = copy.deepcopy(raw_ep)
    bad_obj["scenes"][3]["word_by_word_title"] = {
        "text": "X" * 80,
        "unknown_key": True,
    }
    assert validate_against_schema(bad_obj, schema_path)

    # Safe bounds & zero overlap across all stage layout variants
    w, h = cfg.width, cfg.height
    sl = cfg.visual_style.stage_layout
    safe_x = int(round(w * sl.safe_margin_pct / 100.0))
    safe_y = int(round(h * sl.safe_margin_pct / 100.0))
    for variant in STAGE_LAYOUT_VARIANTS:
        slots = compute_stage_slots(w, h, variant)
        char_note = compute_speech_note_rect(w, h, slots, "character", safe_x, safe_y)
        for has_band in (False, True):
            rect = compute_word_by_word_title_rect(
                w, h, slots, safe_x, safe_y, has_callout_band=has_band
            )
            assert rect["x"] >= safe_x
            assert rect["x"] + rect["w"] <= w - safe_x
            assert rect["y"] >= 80
            assert rect["y"] + rect["h"] <= 840
            assert rects_overlap_area(rect, slots["character"]) == 0
            assert rects_overlap_area(rect, char_note) == 0
            if variant != "multi_character":
                assert rects_overlap_area(rect, slots["prop_primary"]) == 0
                assert rects_overlap_area(rect, slots["prop_secondary"]) == 0

    # Ep12 S06 renders bundled Fredoka + .wbw-word + .wbw-highlight
    for sn, hl_word in ((6, "Pull"),):
        sc = ep.scenes[sn - 1]
        assert sc.word_by_word_title is not None
        ov_html = _build_overlay_html(ep, sc, cfg, colors)
        assert 'id="wbw-title"' in ov_html
        assert "wbw-word wbw-highlight" in ov_html
        assert hl_word in ov_html
        assert "Fredoka" in ov_html

    # Out-of-bounds start_offset_sec flagged by audit_visuals
    bad_off = copy.deepcopy(raw_ep)
    bad_off["scenes"][3]["word_by_word_title"] = {"text": "Late", "start_offset_sec": 99.0}
    violations = audit_episode_visuals(EpisodeScript.from_dict(bad_off), cfg, inv)
    assert any(v.code == "VIS-WBW-TITLE-OFFSET" for v in violations)


def test_scene_cache_hash_hit_miss_reroll_and_cli_flags(tmp_path: Path) -> None:
    repo_root, cfg, ep, _ = _load_ep12_and_cfg()

    # parse_reroll_scenes parses comma lists + ranges and rejects invalid tokens
    assert parse_reroll_scenes(None, 15) == set()
    assert parse_reroll_scenes("  ", 15) == set()
    assert parse_reroll_scenes("2,5,10-12", 15) == {2, 5, 10, 11, 12}
    with pytest.raises(ValueError):
        parse_reroll_scenes("abc", 15)
    with pytest.raises(ValueError):
        parse_reroll_scenes("5-2", 15)

    # CLI flags parse cleanly
    args = cli_mod.build_parser().parse_args(
        [
            "--smoke",
            "--reroll-scenes",
            "2,3",
            "--no-scene-cache",
            "--cache-dir",
            str(tmp_path / "custom_cache"),
        ]
    )
    assert args.reroll_scenes == "2,3"
    assert args.no_scene_cache is True
    assert args.cache_dir == tmp_path / "custom_cache"

    # Build isolated cfg copy pointing at tmp assets so SVG mutation test never touches repo
    tmp_repo = tmp_path / "repo_copy"
    (tmp_repo / "assets").mkdir(parents=True)
    shutil.copytree(repo_root / "assets", tmp_repo / "assets", dirs_exist_ok=True)
    cfg_copy = copy.copy(cfg)
    object.__setattr__(cfg_copy, "repo_root", tmp_repo)

    s1 = ep.scenes[0]
    t1 = SceneAudioTiming(
        scene_number=1,
        start_sec=0.0,
        speech_duration_sec=5.0,
        tail_pad_sec=0.35,
        silent_pause_sec=0.0,
        total_duration_sec=5.366667,
        frame_count=161,
    )
    w1 = [WordTimestamp("Limit", 0.5, 0.9, 1)]
    enc = ["-c:v", "libx264", "-crf", "19"]

    h_a = compute_scene_cache_hash(
        ep, s1, cfg_copy, timing=t1, remapped_offsets=[0.0], scene_words=w1, encoder_args=enc
    )
    h_b = compute_scene_cache_hash(
        ep, s1, cfg_copy, timing=t1, remapped_offsets=[0.0], scene_words=w1, encoder_args=enc
    )
    assert h_a == h_b and len(h_a) == 64

    # Downstream shift (same scene-relative words) keeps EXACT cache hit!
    t1_shifted = SceneAudioTiming(
        scene_number=1,
        start_sec=4.2,
        speech_duration_sec=5.0,
        tail_pad_sec=0.35,
        silent_pause_sec=0.0,
        total_duration_sec=5.366667,
        frame_count=161,
    )
    w1_shifted = [WordTimestamp("Limit", 4.7, 5.1, 1)]
    h_shifted = compute_scene_cache_hash(
        ep,
        s1,
        cfg_copy,
        timing=t1_shifted,
        remapped_offsets=[0.0],
        scene_words=w1_shifted,
        encoder_args=enc,
    )
    assert h_shifted == h_a

    # Mutations invalidate hash
    t1_frames = SceneAudioTiming(
        scene_number=1,
        start_sec=0.0,
        speech_duration_sec=5.0,
        tail_pad_sec=0.35,
        silent_pause_sec=0.0,
        total_duration_sec=5.4,
        frame_count=162,
    )
    assert (
        compute_scene_cache_hash(
            ep,
            s1,
            cfg_copy,
            timing=t1_frames,
            remapped_offsets=[0.0],
            scene_words=w1,
            encoder_args=enc,
        )
        != h_a
    )
    assert (
        compute_scene_cache_hash(
            ep,
            s1,
            cfg_copy,
            timing=t1,
            remapped_offsets=[0.0],
            scene_words=w1,
            encoder_args=["-c:v", "h264_nvenc"],
        )
        != h_a
    )
    assert (
        compute_scene_cache_hash(
            ep,
            s1,
            cfg_copy,
            timing=t1,
            remapped_offsets=[0.0],
            scene_words=w1,
            encoder_args=enc,
            ken_burns_direction="push_in",
        )
        != h_a
    )
    s1_edited = Scene(**{**s1.__dict__, "kinetic_callouts": ("CHANGED CALLOUT",)})
    assert (
        compute_scene_cache_hash(
            ep,
            s1_edited,
            cfg_copy,
            timing=t1,
            remapped_offsets=[0.0],
            scene_words=w1,
            encoder_args=enc,
        )
        != h_a
    )
    anchor_svg = tmp_repo / "assets" / "svg" / "props" / "iron_anchor.svg"
    anchor_svg.write_text(
        anchor_svg.read_text(encoding="utf-8") + "<!-- edit -->", encoding="utf-8"
    )
    assert (
        compute_scene_cache_hash(
            ep, s1, cfg_copy, timing=t1, remapped_offsets=[0.0], scene_words=w1, encoder_args=enc
        )
        != h_a
    )

    # SceneCache store / lookup / force_reroll / disabled mode
    cache = SceneCache(tmp_path / "cache", enabled=True)
    src_mp4 = tmp_path / "clip.mp4"
    src_mp4.write_bytes(b"fake-mp4-bytes")
    assert cache.lookup("ep012", 1, h_a, expected_frame_count=161) is None
    stored = cache.store(
        "ep012", 1, h_a, src_mp4, frame_count=161, duration_sec=5.366667, encoder_args=enc
    )
    assert stored.is_file()
    assert cache.lookup("ep012", 1, h_a, expected_frame_count=161) == stored
    assert cache.lookup("ep012", 1, h_a, expected_frame_count=161, force_reroll=True) is None
    assert cache.lookup("ep012", 1, h_a, expected_frame_count=999) is None
    manifest = json.loads(cache.manifest_path.read_text(encoding="utf-8"))
    assert manifest["schema_version"] == SCENE_CACHE_SCHEMA_VERSION

    disabled = SceneCache(tmp_path / "disabled_cache", enabled=False)
    stored_dis = disabled.store(
        "ep012", 1, h_a, src_mp4, frame_count=161, duration_sec=5.0, encoder_args=enc
    )
    assert stored_dis == src_mp4
    assert not (tmp_path / "disabled_cache").exists()
    assert disabled.lookup("ep012", 1, h_a, expected_frame_count=161) is None


def test_s02_halo_centering_s03_s11_clean_white_and_hygiene() -> None:
    repo_root, cfg, ep, colors = _load_ep12_and_cfg()

    # Legacy S02 clean_white spotlight_card centers .focal-halo strictly on prop_primary
    legacy_ep = dataclasses.replace(ep, visual_preset="sticky_academy")
    s2 = dataclasses.replace(ep.scenes[1], layout_template="spotlight_card")
    s2_html = _build_base_plate_html(legacy_ep, s2, cfg, colors)
    assert 'data-halo-mode="primary_centered"' in s2_html
    halo_css = re.search(r"\.focal-halo\s*\{([^}]+)\}", s2_html)
    assert halo_css is not None
    css_body = halo_css.group(1)
    h_left = int(re.search(r"left:\s*(\d+)px", css_body).group(1))
    h_top = int(re.search(r"top:\s*(\d+)px", css_body).group(1))
    h_size = int(re.search(r"width:\s*(\d+)px", css_body).group(1))
    slots = compute_stage_slots(cfg.width, cfg.height, "spotlight_card")
    p1 = slots["prop_primary"]
    assert abs((h_left + h_size * 0.5) - (p1["x"] + p1["w"] * 0.5)) <= 1.0
    assert abs((h_top + h_size * 0.5) - (p1["y"] + p1["h"] * 0.5)) <= 1.0

    from scripts.core.contracts import IncrementalLayerEvent
    s2_legacy = dataclasses.replace(
        s2,
        layout_template="spotlight_card",
        layout_payload=None,
        prop_ids=("soup_can_stack",),
        incremental_layers=(
            IncrementalLayerEvent(
                offset_sec=1.8,
                layer_type="prop_add",
                description="Basket enters",
                prop_id="grocery_basket",
            ),
            IncrementalLayerEvent(
                offset_sec=5.0,
                layer_type="prop_add",
                description="Chart enters",
                prop_id="chart_bars_up",
            ),
            IncrementalLayerEvent(
                offset_sec=6.2,
                layer_type="stamp",
                description="Stamp marks jump",
                stamp_id="double_question",
                target_slot="prop_secondary",
            ),
        ),
    )
    s2_ov = _build_overlay_html(legacy_ep, s2_legacy, cfg, colors)
    assert 'id="ov-secondary-halo"' in s2_ov

    # S03 impact_text & S11 section_card render var(--clean-white) without grain/grid
    s3 = ep.scenes[2]
    s3_html = _build_impact_text_html(ep, s3, cfg, colors)
    assert 'data-canvas-style="clean_white"' in s3_html
    assert "background: var(--clean-white);" in s3_html
    assert '<div class="paper-grain"></div>' not in s3_html

    s11 = ep.scenes[10]
    s11_html = _build_section_card_html(ep, s11, cfg, colors)
    assert 'data-canvas-style="clean_white"' in s11_html
    assert "background: var(--clean-white);" in s11_html
    assert '<div class="card-grid"></div>' not in s11_html

    # Explicit paper override preserves paper/navy surfaces
    paper_s3 = Scene(**{**s3.__dict__, "canvas_style": "paper"})
    paper_s3_html = _build_impact_text_html(ep, paper_s3, cfg, colors)
    assert 'data-canvas-style="paper"' in paper_s3_html
    assert "background: var(--paper);" in paper_s3_html
    assert '<div class="paper-grain"></div>' in paper_s3_html

    paper_s11 = Scene(**{**s11.__dict__, "canvas_style": "paper"})
    paper_s11_html = _build_section_card_html(ep, paper_s11, cfg, colors)
    assert 'data-canvas-style="paper"' in paper_s11_html
    assert "background: var(--thumb-navy);" in paper_s11_html
    assert '<div class="card-grid"></div>' in paper_s11_html

    # Engine hygiene clean
    hygiene = check_engine_hygiene(repo_root, cfg)
    assert not hygiene, [v.format() for v in hygiene]
