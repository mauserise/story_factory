"""Pure-Python unit tests for Systemic QA PR 2A stage, contrast, micro-life, and hardening fixes."""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

from scripts.audit_visuals import audit_episode_visuals, rects_overlap_area
from scripts.cli import main as cli_main
from scripts.cli import remap_scene_timeline
from scripts.core.config_loader import (
    find_repo_root,
    load_channel_config,
    load_episode_script,
    load_visual_invariants,
)
from scripts.core.contracts import (
    CharacterCastMember,
    IncrementalLayerEvent,
    LayoutPayload,
    SceneAudioTiming,
    WordByWordTitleSpec,
    WordTimestamp,
)
from scripts.render.ffmpeg_muxer import MediaVerificationError, verify_rendered_media
from scripts.render.playwright_stage import (
    BOBBLE_BLINK_DURATION_MS,
    PlaywrightStageRenderer,
    _build_base_plate_html,
    _build_bobble_character_svg,
    _build_overlay_html,
    _build_rapid_word_flash_html,
    _build_type_c_html,
    _build_type_d_html,
    _resolve_rapid_word_flash_beats,
    _resolve_word_by_word_title_beats,
    compute_stage_slots,
    compute_word_by_word_title_rect,
    resolve_palette_colors,
)
from scripts.render.scene_cache import (
    CORE_RENDERER_MODULES,
    collect_scene_asset_paths,
    compute_renderer_source_hash,
)
from scripts.render.sticky_layouts import _tone_css_var, build_sticky_layout_html
from scripts.render.theme_and_assets import resolve_tone_foreground, wcag_contrast_ratio


def _load_ep12():
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    ep = load_episode_script(
        repo_root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json",
        repo_root=repo_root,
    )
    colors = resolve_palette_colors(ep, cfg)
    return repo_root, cfg, ep, colors


def test_rapid_word_flash_zero_blank_frame0_and_balanced_holds() -> None:
    _, cfg, ep, colors = _load_ep12()

    # S05 HTML renders Beat 0 immediately at opacity 1 and subsequent transitions >= 0.85
    s5 = dataclasses.replace(
        ep.scenes[4],
        layout_template="rapid_word_flash",
        flash_words=("SOUP AISLE", "BRIGHT SIGN", "LIMIT 12", "PER CUSTOMER"),
    )
    html_s5 = _build_rapid_word_flash_html(ep, s5, cfg, colors, duration_sec=4.6)
    assert "wordEl.style.opacity = '1';" in html_s5
    assert "const op = 0.85 + 0.15 * ease;" in html_s5
    assert "window.__SF_ON_TICK(0);" in html_s5

    # Extreme skew on S05 (BRIGHT SIGN 3.88s vs LIMIT 12 0.71s) gets rebalanced cleanly
    skewed_s5 = _resolve_rapid_word_flash_beats(
        s5,
        layer_offsets_sec=[0.01, 3.89, 4.30],
        duration_sec=4.60,
    )
    offsets_s5 = [b["offset_ms"] / 1000.0 for b in skewed_s5]
    assert offsets_s5 == sorted(offsets_s5)
    holds_s5 = [
        (offsets_s5[i + 1] if i + 1 < len(offsets_s5) else 4.60) - offsets_s5[i]
        for i in range(len(offsets_s5))
    ]
    assert max(holds_s5) < 2.60
    assert holds_s5[2] >= 1.0  # focal LIMIT 12 >= 1.0s

    # Extreme skew on S16 (4.54s vs 0.71s) and S35 (4.84s vs 0.35s)
    s16 = dataclasses.replace(
        ep.scenes[15],
        layout_template="rapid_word_flash",
        flash_words=("HIGH ANCHOR", "SHIFTS", "REFERENCE", "POINT"),
    )
    s35 = dataclasses.replace(
        ep.scenes[34],
        layout_template="rapid_word_flash",
        flash_words=("PRICE TAG", "NEXT DOOR", "STEERS", "WHAT YOU PAY"),
    )
    for sc, dur in ((s16, 5.25), (s35, 5.19)):
        beats = _resolve_rapid_word_flash_beats(
            sc,
            layer_offsets_sec=[0.01, dur - 0.71],
            duration_sec=dur,
        )
        offs = [b["offset_ms"] / 1000.0 for b in beats]
        assert offs == sorted(offs)
        holds = [(offs[i + 1] if i + 1 < len(offs) else dur) - offs[i] for i in range(len(offs))]
        assert holds[-1] >= 1.0
        assert max(holds) < dur * 0.65


def test_bobble_4_eyebrow_suppression_and_type_c_hub_spoke_microlife() -> None:
    _, cfg, ep, colors = _load_ep12()
    assert BOBBLE_BLINK_DURATION_MS == 180.0

    # Base brows suppressed when brows_raised or brows_furrowed is active
    for me in ("brows_raised", "brows_furrowed"):
        svg = _build_bobble_character_svg(
            cfg, "standing_explain", "curious", None, colors["cobalt"], micro_emotions=(me,)
        )
        assert '<g class="bobble-brows"></g>' in svg
        assert f'data-micro-emotion="{me}"' in svg

    # Base brows remain intact when no brow micro-emotion is present
    svg_plain = _build_bobble_character_svg(
        cfg, "standing_explain", "curious", None, colors["cobalt"], micro_emotions=("sweat_drop",)
    )
    assert '<g class="bobble-brows"></g>' not in svg_plain

    # type_C on legacy sticky_academy wires bobble micro-life JS and counts it
    legacy_ep = dataclasses.replace(ep, visual_preset="sticky_academy")
    type_c_scene = dataclasses.replace(
        ep.scenes[0],
        motion_tier="type_C",
        layout_template="standard",
        character_style="bobble",
        character_cast=(),
    )
    html_c = _build_type_c_html(type_c_scene, cfg, colors, episode=legacy_ep, duration_sec=6.0)
    assert "__SF_APPLY_BOBBLE_MICROLIFE" in html_c
    assert 'data-bobble-microlife="true"' in html_c

    renderer = PlaywrightStageRenderer(cfg)
    assert renderer._count_live_bobble_characters(legacy_ep, type_c_scene) == 1

    classic_ep = dataclasses.replace(ep, visual_preset="classic_stick")
    classic_c = dataclasses.replace(type_c_scene, character_style=None)
    assert renderer._count_live_bobble_characters(classic_ep, classic_c) == 0

    # Fallback hub_spoke_stage (center=None, no prop_ids, has characters_in_scene) counts 1 bobble
    hub_fallback = dataclasses.replace(
        ep.scenes[0],
        layout_template="hub_spoke_stage",
        character_style="bobble",
        character_cast=(),
        prop_ids=(),
        characters_in_scene=("maya",),
        layout_payload=LayoutPayload(title="Hub", center=None),
    )
    assert renderer._count_live_bobble_characters(legacy_ep, hub_fallback) == 1


def test_word_by_word_title_cadence_multi_char_zero_overlap_and_s01_dedup() -> None:
    _, cfg, ep, colors = _load_ep12()

    # S04: late narration match ("Three" at 4.8s) must NOT push Word 0 out to 4-6s
    s4 = dataclasses.replace(
        ep.scenes[3],
        word_by_word_title=WordByWordTitleSpec(
            text="Three Cans Planned", start_offset_sec=0.2, highlight_word="Three"
        ),
    )
    assert s4.word_by_word_title is not None
    late_words = [
        WordTimestamp(word=f"filler{i}", start_sec=i * 0.25, end_sec=i * 0.25 + 0.2, scene_number=4)
        for i in range(18)
    ] + [
        WordTimestamp(word="Three", start_sec=4.8, end_sec=5.1, scene_number=4),
        WordTimestamp(word="cans", start_sec=5.1, end_sec=5.4, scene_number=4),
    ]
    beats_s4 = _resolve_word_by_word_title_beats(
        s4, s4.word_by_word_title, duration_sec=8.0, word_timestamps=late_words, scene_start_sec=0.0
    )
    assert beats_s4[0]["offset_ms"] <= s4.word_by_word_title.start_offset_sec * 1000.0 + 10.0
    for i in range(1, len(beats_s4)):
        assert beats_s4[i]["offset_ms"] - beats_s4[i - 1]["offset_ms"] <= 500.0

    # S06: lonely "Why" at 0.0s with "More" at 4.3s must cap inter-word gap <= 0.50s
    s6 = ep.scenes[5]
    assert s6.word_by_word_title is not None
    sparse_words = [
        WordTimestamp(word="Why", start_sec=0.1, end_sec=0.3, scene_number=6),
        WordTimestamp(word="shoppers", start_sec=1.5, end_sec=2.0, scene_number=6),
        WordTimestamp(word="More", start_sec=4.3, end_sec=4.6, scene_number=6),
    ]
    beats_s6 = _resolve_word_by_word_title_beats(
        s6, s6.word_by_word_title, duration_sec=7.0, word_timestamps=sparse_words
    )
    for i in range(1, len(beats_s6)):
        assert beats_s6[i]["offset_ms"] - beats_s6[i - 1]["offset_ms"] <= 500.0

    # Ultra-short scene with word_step_sec == 0.0 must not force +0.06s drift
    zero_step_spec = WordByWordTitleSpec(text="Fast Hook", start_offset_sec=0.0, word_step_sec=0.0)
    beats_zero = _resolve_word_by_word_title_beats(s4, zero_step_spec, duration_sec=0.45)
    assert [b["offset_ms"] for b in beats_zero] == [0.0, 0.0]

    # multi_character word_by_word_title has 0 px^2 overlap with prop_primary & prop_secondary
    w, h = cfg.width, cfg.height
    sl = cfg.visual_style.stage_layout
    sx = int(round(w * sl.safe_margin_pct / 100.0))
    sy = int(round(h * sl.safe_margin_pct / 100.0))
    mc_slots = compute_stage_slots(w, h, "multi_character")
    for has_band in (False, True):
        rect = compute_word_by_word_title_rect(w, h, mc_slots, sx, sy, has_callout_band=has_band)
        assert rects_overlap_area(rect, mc_slots["prop_primary"]) == 0
        assert rects_overlap_area(rect, mc_slots["prop_secondary"]) == 0
        assert rects_overlap_area(rect, mc_slots["character"]) == 0

    # Legacy S01 sign_board prop-label dedup suppresses initial "LIMIT 12" callout pill
    legacy_ep = dataclasses.replace(ep, visual_preset="sticky_academy")
    s1 = ep.scenes[0]
    ov_s1 = _build_overlay_html(legacy_ep, s1, cfg, colors)
    assert '<div id="callout-banner" class="callout-pill"></div>' in ov_s1
    assert "if (!activeLabel.trim())" in ov_s1


def test_universal_focal_halo_centering_and_dead_js_removed() -> None:
    _, cfg, ep, colors = _load_ep12()
    legacy_ep = dataclasses.replace(ep, visual_preset="sticky_academy")
    base_scene = ep.scenes[0]
    variants = ("standard", "mirrored", "thumbnail_mirror", "end_screen_safe", "spotlight_card")
    for variant in variants:
        sc = dataclasses.replace(
            base_scene,
            layout_template=variant,
            prop_ids=("sign_board",),
            canvas_style="clean_white",
            incremental_layers=(),
        )
        html_doc = _build_base_plate_html(legacy_ep, sc, cfg, colors)
        assert 'data-halo-mode="primary_centered"' in html_doc
        assert "__SF_HALO_EXPAND_MS" not in html_doc

    # Secondary halo overlay emitted for standard single-prop scene with prop_add
    sc_add = dataclasses.replace(
        base_scene,
        layout_template="standard",
        prop_ids=("sign_board",),
        canvas_style="clean_white",
        incremental_layers=(
            IncrementalLayerEvent(
                layer_type="prop_add",
                offset_sec=2.0,
                description="Add cart",
                prop_id="shopping_cart",
                label="Cart",
            ),
        ),
    )
    ov_add = _build_overlay_html(legacy_ep, sc_add, cfg, colors)
    assert 'id="ov-secondary-halo"' in ov_add


def test_wcag_palette_tokens_tone_alignment_and_type_d_refit() -> None:
    _, cfg, ep, colors = _load_ep12()
    tokens = cfg.visual_style.palette_tokens
    for key in (
        "accent_warning",
        "accent_positive",
        "thumb_pair3_red_urgency",
        "speech_note_positive",
    ):
        ratio = wcag_contrast_ratio(tokens[key], "#FFFFFF")
        assert ratio >= 4.5, f"{key}={tokens[key]} contrast {ratio:.2f} < 4.5"

    # _tone_css_var aligns with _TONE_COLOR_KEY_MAP
    assert _tone_css_var("cobalt") == "var(--cobalt)"
    assert _tone_css_var("highlight") == "var(--highlight)"
    assert _tone_css_var("yellow") == "var(--thumb-yellow)"
    assert _tone_css_var("thumb_yellow") == "var(--thumb-yellow)"
    assert resolve_tone_foreground("cobalt", colors) == "var(--white)"
    assert resolve_tone_foreground("yellow", colors) == "var(--ink)"

    # _build_type_d_html wires post-font refit + shrinkToFit
    type_d_scene = dataclasses.replace(
        ep.scenes[0], motion_tier="type_D", layout_template="standard"
    )
    html_d = _build_type_d_html(type_d_scene, cfg, colors, episode=ep)
    assert "refitTypeDText" in html_d
    assert "window.StoryRough.shrinkToFit" in html_d

    # _build_overlay_html refits .stat-label
    ov_html = _build_overlay_html(ep, ep.scenes[0], cfg, colors)
    assert "document.querySelectorAll('.stat-label')" in ov_html

    # evidence_card builds cleanly with resolve_tone_foreground for trend pill
    ev_scene = next(s for s in ep.scenes if s.layout_template == "evidence_card")
    ev_html = build_sticky_layout_html(ep, ev_scene, cfg, colors)
    assert "ev-chart-svg" in ev_html or "ev-quote" in ev_html


def test_pr70_hardening_cli_muxer_cache_and_audit(tmp_path: Path) -> None:
    repo_root, cfg, ep, _ = _load_ep12()
    inv = load_visual_invariants(repo_root=repo_root)

    # 1. remap_scene_timeline: exact-before-substring anchor ("cap" vs "caps")
    sc_anchor = dataclasses.replace(
        ep.scenes[0],
        duration_sec=6.0,
        incremental_layers=(
            IncrementalLayerEvent(
                layer_type="kinetic_callout",
                offset_sec=1.0,
                description="Cap anchor",
                anchor_word="cap",
            ),
        ),
    )
    timing = SceneAudioTiming(
        scene_number=1,
        start_sec=0.0,
        speech_duration_sec=5.5,
        tail_pad_sec=0.5,
        silent_pause_sec=0.0,
        total_duration_sec=6.0,
        frame_count=180,
    )
    words = [
        WordTimestamp(word="caps", start_sec=0.5, end_sec=0.8, scene_number=1),
        WordTimestamp(word="cap", start_sec=3.15, end_sec=3.4, scene_number=1),
    ]
    remapped = remap_scene_timeline(sc_anchor, timing, words)
    assert remapped.incremental_layers[0].offset_sec == pytest.approx(3.0, abs=1e-4)

    # Silent scene (speech_plus_pad == 0) scales beats proportionally to total_duration_sec
    silent_timing = SceneAudioTiming(
        scene_number=1,
        start_sec=0.0,
        speech_duration_sec=0.0,
        tail_pad_sec=0.0,
        silent_pause_sec=3.0,
        total_duration_sec=3.0,
        frame_count=90,
    )
    sc_silent = dataclasses.replace(
        ep.scenes[0],
        duration_sec=6.0,
        incremental_layers=(
            IncrementalLayerEvent(
                layer_type="kinetic_callout", offset_sec=4.0, description="Silent beat"
            ),
        ),
    )
    remapped_silent = remap_scene_timeline(sc_silent, silent_timing, ())
    assert remapped_silent.incremental_layers[0].offset_sec == pytest.approx(2.0, abs=1e-4)

    # --preview-seconds <= 0 raises ValueError
    with pytest.raises(ValueError, match="preview-seconds"):
        cli_main(["--episode", "episodes/_fixtures/smoke_ep000", "--preview-seconds", "0"])

    # 2. verify_rendered_media hardening (100% ffmpeg-free with mocked probe)
    mp4 = tmp_path / "out.mp4"
    srt_ok = tmp_path / "ok.srt"
    srt_ok.write_text("1\n0:00:00,000 --> 0:00:05,500\nHello world\n", encoding="utf-8")
    timings = [timing]

    def _probe(fps_str: str = "30/1", avg_str: str = "30/1") -> dict:
        return {
            "format": {"duration": "6.0"},
            "streams": [
                {
                    "codec_type": "video",
                    "codec_name": "h264",
                    "width": cfg.width,
                    "height": cfg.height,
                    "pix_fmt": cfg.pixel_format,
                    "r_frame_rate": fps_str,
                    "avg_frame_rate": avg_str,
                    "duration": "6.0",
                },
                {
                    "codec_type": "audio",
                    "codec_name": "aac",
                    "sample_rate": str(cfg.voice_profile.mastering.sample_rate_hz),
                    "duration": "6.0",
                },
            ],
        }

    # 1-digit hour SRT passes
    res = verify_rendered_media(mp4, timings, srt_ok, cfg, probe=_probe(), audio_max_volume_db=-1.5)
    assert res["ok"] is True

    # 12fps avg_frame_rate fails even if r_frame_rate says 30/1
    with pytest.raises(MediaVerificationError, match="fps"):
        verify_rendered_media(mp4, timings, srt_ok, cfg, probe=_probe("30/1", "12/1"))

    # Missing SRT fails
    with pytest.raises(MediaVerificationError, match="missing"):
        verify_rendered_media(mp4, timings, tmp_path / "missing.srt", cfg, probe=_probe())

    # Empty SRT fails
    srt_empty = tmp_path / "empty.srt"
    srt_empty.write_text("", encoding="utf-8")
    with pytest.raises(MediaVerificationError, match="no valid cues"):
        verify_rendered_media(mp4, timings, srt_empty, cfg, probe=_probe())

    # Inverted SRT cue (end < start) fails
    srt_inv = tmp_path / "inv.srt"
    srt_inv.write_text("1\n00:00:04,000 --> 00:00:02,000\nInverted\n", encoding="utf-8")
    with pytest.raises(MediaVerificationError, match="inverted"):
        verify_rendered_media(mp4, timings, srt_inv, cfg, probe=_probe())

    # Empty scene_timings fails
    with pytest.raises(MediaVerificationError, match="scene_timings"):
        verify_rendered_media(mp4, [], srt_ok, cfg, probe=_probe())

    # Digital silence (-inf dB) fails
    with pytest.raises(MediaVerificationError, match="silent"):
        verify_rendered_media(
            mp4, timings, srt_ok, cfg, probe=_probe(), audio_max_volume_db=float("-inf")
        )

    # 3. scene_cache: ffmpeg_muxer.py & cli.py in CORE_RENDERER_MODULES + invalidation on edit
    assert "ffmpeg_muxer.py" in CORE_RENDERER_MODULES
    assert "cli.py" in CORE_RENDERER_MODULES
    fake_mux = tmp_path / "ffmpeg_muxer.py"
    fake_mux.write_text("# v1\n", encoding="utf-8")
    h1 = compute_renderer_source_hash(renderer_paths=[fake_mux])
    fake_mux.write_text("# v2 modified\n", encoding="utf-8")
    h2 = compute_renderer_source_hash(renderer_paths=[fake_mux])
    assert h1 != h2

    # type_D fallback prop uses iron_anchor, and chalkboard_list includes pointing_callout
    td_scene = dataclasses.replace(
        ep.scenes[0], motion_tier="type_D", prop_ids=(), column_cards=None, incremental_layers=()
    )
    td_names = {p.name for p in collect_scene_asset_paths(ep, td_scene, cfg)}
    assert "iron_anchor.svg" in td_names
    cb_scene = dataclasses.replace(
        ep.scenes[0], layout_template="chalkboard_list", character_style="bobble"
    )
    cb_names = {p.name for p in collect_scene_asset_paths(ep, cb_scene, cfg)}
    assert "pointing_callout.svg" in cb_names

    # 4. audit_visuals: checks missing expression/stick pose in cast & pose_expression_change
    bad_scene = dataclasses.replace(
        ep.scenes[0],
        layout_template="standard",
        character_style="bobble",
        character_cast=(
            CharacterCastMember(
                character_id="maya",
                style="stick",
                pose="nonexistent_pose",
                expression="nonexistent_expr",
            ),
        ),
        incremental_layers=(
            IncrementalLayerEvent(
                layer_type="pose_expression_change",
                offset_sec=1.0,
                description="Swap pose",
                target_pose="missing_swap_pose",
                target_expression="missing_swap_expr",
            ),
        ),
    )
    bad_ep = dataclasses.replace(ep, scenes=(bad_scene,), is_smoke_fixture=True)
    v_list = audit_episode_visuals(bad_ep, cfg, inv)
    msgs = "\n".join(v.message for v in v_list)
    assert "nonexistent_pose.svg" in msgs
    assert "nonexistent_expr.svg" in msgs
    assert "missing_swap_expr.svg" in msgs
    assert repo_root.is_dir()
