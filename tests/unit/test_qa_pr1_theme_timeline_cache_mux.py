"""Pure-Python unit tests for Systemic QA PR 1 root-cause fixes.

Zero ffmpeg, zero ffprobe, and zero Chromium/Playwright dependencies (ubuntu-slim safe).
"""

from __future__ import annotations

import dataclasses
import shutil
from pathlib import Path
from typing import Any

import pytest

from scripts.audit_visuals import audit_episode_visuals
from scripts.cli import remap_scene_timeline
from scripts.core.config_loader import load_channel_config, load_episode_script
from scripts.core.contracts import (
    EpisodeScript,
    EquationTermSpec,
    FlowEdgeSpec,
    FlowNodeSpec,
    HubCenterSpec,
    HubSpokeSpec,
    IncrementalLayerEvent,
    LayoutListItem,
    LayoutPayload,
    SceneAudioTiming,
    SpeechNoteSpec,
    SplitColumnSpec,
    StampBadgeSpec,
    WordByWordTitleSpec,
    WordTimestamp,
)
from scripts.render import playwright_stage
from scripts.render.ffmpeg_muxer import MediaVerificationError, verify_rendered_media
from scripts.render.scene_cache import compute_renderer_source_hash, compute_scene_cache_hash
from scripts.render.sticky_layouts import build_sticky_layout_html
from scripts.render.theme_and_assets import (
    STICKY_STRUCTURED_LAYOUTS,
    format_css_font_family,
    resolve_scene_theme,
    resolve_tone_foreground,
    wcag_contrast_ratio,
)
from scripts.validate_build import check_engine_hygiene

REPO_ROOT = Path(__file__).resolve().parents[2]
EP12_PATH = REPO_ROOT / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json"
SMOKE_PATH = REPO_ROOT / "episodes" / "_fixtures" / "smoke_ep000" / "script.json"


def _load_bundle() -> tuple[Any, EpisodeScript, EpisodeScript]:
    cfg = load_channel_config(REPO_ROOT)
    ep12 = load_episode_script(EP12_PATH, repo_root=REPO_ROOT)
    smoke = load_episode_script(SMOKE_PATH, repo_root=REPO_ROOT)
    return cfg, ep12, smoke


def _minimal_layout_payload(template: str) -> LayoutPayload:
    if template == "numbered_list_stage":
        return LayoutPayload(
            title="List Title",
            items=(
                LayoutListItem(text="First item", number=1, tone="primary", offset_sec=1.0),
                LayoutListItem(text="Second item", number=2, tone="accent", offset_sec=2.0),
            ),
        )
    if template == "split_divider_stage":
        return LayoutPayload(
            title="Split Title",
            left=SplitColumnSpec(
                title="Left", metric="12 MAX", tone="accent", prop_id="soup_can", offset_sec=0.5
            ),
            right=SplitColumnSpec(
                title="Right", metric="NO LIMIT", tone="cobalt", prop_id="soup_can", offset_sec=1.5
            ),
        )
    if template == "flow_diagram_stage":
        return LayoutPayload(
            title="Flow Title",
            nodes=(
                FlowNodeSpec(id="a", label="Start", tone="accent", offset_sec=0.5),
                FlowNodeSpec(id="b", label="End", tone="primary", offset_sec=2.0),
            ),
            edges=(FlowEdgeSpec(from_id="a", to_id="b", offset_sec=1.2),),
        )
    if template == "hub_spoke_stage":
        return LayoutPayload(
            title="Hub Title",
            center=HubCenterSpec(label="Anchor"),
            spokes=(
                HubSpokeSpec(label="Cue 1", prop_id="price_tag", offset_sec=1.0),
                HubSpokeSpec(label="Cue 2", prop_id="credit_card", offset_sec=2.0),
            ),
        )
    if template == "equation_stage":
        return LayoutPayload(
            title="Equation Title",
            lhs=(
                EquationTermSpec(label="Anchor", offset_sec=0.5),
                EquationTermSpec(label="Scarcity", offset_sec=1.5),
            ),
            rhs=EquationTermSpec(label="Overspend", offset_sec=2.5),
        )
    if template == "evidence_card":
        return LayoutPayload(source="Journal", headline="Test headline", highlight_phrase="Test")
    if template == "media_spotlight":
        from scripts.core.contracts import MediaCardSpec

        return LayoutPayload(
            title="Limit Sign",
            media_cards=(MediaCardSpec(kind="retail_aisle_sign", header="LIMIT 12"),),
        )
    return LayoutPayload(title="Chalkboard Title")


def test_resolve_scene_theme_precedence_and_html_builders() -> None:
    cfg, ep12, smoke = _load_bundle()
    assert not hasattr(playwright_stage, "_is_clean_white_surface")

    primary_stack = format_css_font_family(cfg.visual_style.typography.primary_font)
    rounded_stack = format_css_font_family(cfg.visual_style.typography.rounded_font)
    assert "Fredoka" in rounded_stack

    # 1. smoke_ep000 (visual_preset=None) stays strictly classic paper/primary/stick
    assert smoke.visual_preset is None
    for sc in smoke.scenes:
        theme = resolve_scene_theme(smoke, sc, cfg)
        assert (theme.canvas_style, theme.font_style, theme.font_family, theme.character_style) == (
            "paper",
            "primary",
            primary_stack,
            "stick",
        )

    # 2. sticky_academy with omitted scene-level fields inherits clean_white / rounded / bobble
    ep_sticky = dataclasses.replace(ep12, visual_preset="sticky_academy")
    colors = playwright_stage.resolve_palette_colors(ep_sticky, cfg)
    base_scene = dataclasses.replace(
        ep12.scenes[1],
        canvas_style=None,
        font_style=None,
        character_style=None,
        motion_tier="type_A",
        layout_template="character_prop_stage",
    )
    for tier, tpl in [
        ("type_A", "character_prop_stage"),
        ("type_C", None),
        ("type_D", None),
        ("type_A", "section_card"),
        ("type_A", "impact_text"),
        ("type_A", "rapid_word_flash"),
        ("type_A", "numbered_list_stage"),
    ]:
        sc = dataclasses.replace(
            base_scene,
            motion_tier=tier,
            layout_template=tpl,
            layout_payload=(
                _minimal_layout_payload(tpl) if tpl in STICKY_STRUCTURED_LAYOUTS else None
            ),
        )
        resolved = resolve_scene_theme(ep_sticky, sc, cfg)
        assert (resolved.canvas_style, resolved.font_style, resolved.character_style) == (
            "clean_white",
            "rounded",
            "bobble",
        )
        assert "Fredoka" in resolved.font_family

    base_no_cast = dataclasses.replace(base_scene, character_cast=())
    base_html = playwright_stage._build_base_plate_html(ep_sticky, base_no_cast, cfg, colors)
    assert 'data-canvas-style="clean_white"' in base_html
    assert colors["clean_white"] in base_html
    assert "Fredoka" in base_html
    assert 'data-character-style="bobble"' in base_html

    type_c_scene = dataclasses.replace(
        base_scene,
        motion_tier="type_C",
        layout_template=None,
        stage_spec="Comparison chart with Maya pointing at price gap",
    )
    type_c_html = playwright_stage._build_type_c_html(
        type_c_scene, cfg, colors, episode=ep_sticky, duration_sec=8.0
    )
    assert "var(--clean-white)" in type_c_html
    assert 'data-canvas-style="clean_white"' in type_c_html
    assert "Fredoka" in type_c_html
    assert 'data-character-style="bobble"' in type_c_html
    assert "document.fonts.ready.then(" in type_c_html

    type_d_scene = dataclasses.replace(base_scene, motion_tier="type_D", layout_template=None)
    type_d_html = playwright_stage._build_type_d_html(type_d_scene, cfg, colors, episode=ep_sticky)
    assert "var(--clean-white)" in type_d_html
    assert 'data-canvas-style="clean_white"' in type_d_html
    assert "Fredoka" in type_d_html

    # 3. Explicit scene-level overrides beat sticky_academy
    override_scene = dataclasses.replace(
        base_scene, canvas_style="paper", font_style="primary", character_style="stick"
    )
    ov_theme = resolve_scene_theme(ep_sticky, override_scene, cfg)
    assert (ov_theme.canvas_style, ov_theme.font_style, ov_theme.character_style) == (
        "paper",
        "primary",
        "stick",
    )

    # 4. classic_stick stays classic even on structured layouts and rapid_word_flash
    ep_classic = dataclasses.replace(ep12, visual_preset="classic_stick")
    for tpl in ("numbered_list_stage", "rapid_word_flash"):
        sc = dataclasses.replace(
            base_scene,
            layout_template=tpl,
            layout_payload=(
                _minimal_layout_payload(tpl) if tpl in STICKY_STRUCTURED_LAYOUTS else None
            ),
        )
        c_theme = resolve_scene_theme(ep_classic, sc, cfg)
        assert (c_theme.canvas_style, c_theme.font_style, c_theme.character_style) == (
            "paper",
            "primary",
            "stick",
        )

    # 5. Post-font refit hook wired into all 7 sticky layouts, section_card, overlay, thumbnail
    for tpl in sorted(STICKY_STRUCTURED_LAYOUTS):
        st_scene = dataclasses.replace(
            base_scene,
            layout_template=tpl,
            layout_payload=_minimal_layout_payload(tpl),
        )
        st_html = build_sticky_layout_html(ep_sticky, st_scene, cfg, colors, duration_sec=8.0)
        assert "document.fonts.ready.then(" in st_html, f"missing fonts.ready refit in {tpl}"

    sec_scene = dataclasses.replace(base_scene, layout_template="section_card")
    assert "document.fonts.ready.then(" in playwright_stage._build_section_card_html(
        ep_sticky, sec_scene, cfg, colors
    )
    assert "document.fonts.ready.then(" in playwright_stage._build_overlay_html(
        ep_sticky, base_scene, cfg, colors, duration_sec=8.0
    )
    assert "document.fonts.ready.then(" in playwright_stage._build_thumbnail_html(
        ep_sticky, ep_sticky.packaging.variants[0], cfg, colors
    )


def test_resolve_tone_foreground_wcag_contrast_and_s47_badges() -> None:
    cfg, ep12, _ = _load_bundle()
    colors = playwright_stage.resolve_palette_colors(ep12, cfg)

    assert resolve_tone_foreground("accent", colors) == "var(--ink)"
    assert resolve_tone_foreground("yellow", colors) == "var(--ink)"
    assert resolve_tone_foreground("#FFD60A", colors) == "var(--ink)"
    assert wcag_contrast_ratio("#FFD60A", colors["ink"]) >= 4.5

    for dark_tone in ("primary", "cobalt", "warning", "positive", "ink"):
        assert resolve_tone_foreground(dark_tone, colors) == "var(--white)"

    # Ep12 S47 (index 46): numbered_list_stage with warning / accent / warning items
    s47 = ep12.scenes[46]
    assert s47.scene_number == 47
    assert s47.layout_template == "numbered_list_stage"
    s47_html = build_sticky_layout_html(ep12, s47, cfg, colors, duration_sec=s47.duration_sec)
    assert (
        '<div class="list-num" style="background: var(--accent); color: var(--ink);">2</div>'
        in s47_html
    )
    assert (
        '<div class="list-num" style="background: var(--warning); color: var(--white);">1</div>'
        in s47_html
    )

    # split_divider_stage accent metric badge
    split_scene = dataclasses.replace(
        s47,
        layout_template="split_divider_stage",
        layout_payload=_minimal_layout_payload("split_divider_stage"),
    )
    split_html = build_sticky_layout_html(ep12, split_scene, cfg, colors, duration_sec=8.0)
    assert "background: var(--accent); color: var(--ink);" in split_html
    assert "background: var(--cobalt); color: var(--white);" in split_html

    # flow_diagram_stage accent node badge
    flow_scene = dataclasses.replace(
        s47,
        layout_template="flow_diagram_stage",
        layout_payload=_minimal_layout_payload("flow_diagram_stage"),
    )
    flow_html = build_sticky_layout_html(ep12, flow_scene, cfg, colors, duration_sec=8.0)
    assert 'class="flow-step-badge" style="background: var(--accent); color: var(--ink);"' in (
        flow_html
    )
    assert 'class="flow-step-badge" style="background: var(--cobalt); color: var(--white);"' in (
        flow_html
    )


def test_remap_scene_timeline_scales_and_clamps_all_beat_sources() -> None:
    _, ep12, _ = _load_bundle()
    orig = dataclasses.replace(
        ep12.scenes[46],
        duration_sec=12.0,
        incremental_layers=(
            IncrementalLayerEvent(
                offset_sec=8.0,
                layer_type="kinetic_callout",
                description="Anchor hit",
                label="ANCHOR",
                anchor_word="scarcity",
            ),
            IncrementalLayerEvent(
                offset_sec=11.5,
                layer_type="kinetic_callout",
                description="Scaled fallback",
                label="LATE",
            ),
        ),
        speech_notes=(SpeechNoteSpec(text="Hold on!", offset_sec=11.8),),
        word_by_word_title=WordByWordTitleSpec(
            text="One Two Three Four",
            start_offset_sec=4.0,
            word_step_sec=2.0,
        ),
        layout_payload=LayoutPayload(
            title="Full Payload",
            items=(LayoutListItem(text="Item A", offset_sec=11.4),),
            nodes=(FlowNodeSpec(id="n1", label="Node", offset_sec=10.8),),
            edges=(FlowEdgeSpec(from_id="n1", to_id="n1", offset_sec=11.9),),
            spokes=(HubSpokeSpec(label="Spoke", offset_sec=9.6),),
            stamps=(StampBadgeSpec(stamp_id="cross", offset_sec=11.7),),
            left=SplitColumnSpec(title="L", offset_sec=3.0),
            right=SplitColumnSpec(title="R", offset_sec=11.2),
            lhs=(EquationTermSpec(label="T1", offset_sec=6.0),),
            rhs=EquationTermSpec(label="T2", offset_sec=11.9),
        ),
    )
    orig_snapshot = dataclasses.asdict(orig)

    timing = SceneAudioTiming(
        scene_number=orig.scene_number,
        start_sec=10.0,
        speech_duration_sec=4.6,
        tail_pad_sec=0.35,
        silent_pause_sec=0.0,
        total_duration_sec=5.0,
        frame_count=150,
    )
    words = [
        WordTimestamp(word="Then", start_sec=10.1, end_sec=10.3, scene_number=orig.scene_number),
        WordTimestamp(
            word="scarcity,", start_sec=12.15, end_sec=12.6, scene_number=orig.scene_number
        ),
    ]
    remapped = remap_scene_timeline(orig, timing, words)
    max_offset = max(0.0, timing.total_duration_sec - 0.4)

    # Original Scene must stay untouched
    assert dataclasses.asdict(orig) == orig_snapshot

    # Anchor word applies -0.15s visual lead relative to scene start (12.15 - 10.0 - 0.15 = 2.0)
    assert remapped.incremental_layers[0].offset_sec == pytest.approx(2.0, abs=1e-4)
    # Non-anchor offset scales proportionally: 11.5 * (4.95 / 12.0) = 4.74375 -> clamped to 4.6
    assert remapped.incremental_layers[1].offset_sec == pytest.approx(max_offset, abs=1e-4)

    for note in remapped.speech_notes:
        assert 0.0 <= note.offset_sec <= max_offset

    assert remapped.word_by_word_title is not None
    wbw = remapped.word_by_word_title
    assert 0.0 <= wbw.start_offset_sec <= max_offset
    assert wbw.word_step_sec is not None
    final_wbw_sec = wbw.start_offset_sec + 3 * wbw.word_step_sec
    assert 0.0 <= final_wbw_sec <= max_offset + 1e-4

    assert remapped.layout_payload is not None
    rp = remapped.layout_payload
    for val in (
        rp.items[0].offset_sec,
        rp.nodes[0].offset_sec,
        rp.edges[0].offset_sec,
        rp.spokes[0].offset_sec,
        rp.stamps[0].offset_sec,
        rp.left.offset_sec if rp.left else None,
        rp.right.offset_sec if rp.right else None,
        rp.lhs[0].offset_sec,
        rp.rhs.offset_sec if rp.rhs else None,
    ):
        assert val is not None
        assert 0.0 <= val <= max_offset
    assert rp.left is not None and rp.left.offset_sec == pytest.approx(
        3.0 * (4.95 / 12.0), abs=1e-4
    )

    # Tight WBW clamping edge case: final word stays <= max_offset
    tight_scene = dataclasses.replace(
        orig,
        word_by_word_title=WordByWordTitleSpec(
            text="A B C D E",
            start_offset_sec=11.8,
            word_step_sec=1.0,
        ),
    )
    tight_timing = SceneAudioTiming(
        scene_number=orig.scene_number,
        start_sec=0.0,
        speech_duration_sec=1.0,
        tail_pad_sec=0.35,
        silent_pause_sec=0.0,
        total_duration_sec=1.4,
        frame_count=42,
    )
    tight_remapped = remap_scene_timeline(tight_scene, tight_timing, [])
    tw = tight_remapped.word_by_word_title
    assert tw is not None and tw.word_step_sec is not None
    assert tw.start_offset_sec + 4 * tw.word_step_sec <= (1.4 - 0.4) + 1e-4


def test_audit_visuals_catches_out_of_range_offsets_on_structured_and_typography_layouts() -> None:
    cfg, ep12, smoke = _load_bundle()
    assert audit_episode_visuals(ep12, cfg) == []
    assert audit_episode_visuals(smoke, cfg) == []

    # Structured layout with out-of-range speech_note, word_by_word_title, and layout_payload
    bad_s47 = dataclasses.replace(
        ep12.scenes[46],
        speech_notes=(
            SpeechNoteSpec(text="Too late", offset_sec=ep12.scenes[46].duration_sec + 2),
        ),
        word_by_word_title=WordByWordTitleSpec(text="Neg Start", start_offset_sec=-0.5),
        layout_payload=dataclasses.replace(
            ep12.scenes[46].layout_payload,
            items=(LayoutListItem(text="Overrun", offset_sec=ep12.scenes[46].duration_sec + 1.0),),
        ),
    )
    scenes_struct = list(ep12.scenes)
    scenes_struct[46] = bad_s47
    ep_bad_struct = dataclasses.replace(ep12, scenes=tuple(scenes_struct))
    rules_struct = {v.code for v in audit_episode_visuals(ep_bad_struct, cfg)}
    assert {
        "VIS-SPEECH-NOTE-OFFSET",
        "VIS-WBW-TITLE-OFFSET",
        "VIS-LAYOUT-OFFSET",
    }.issubset(rules_struct)

    # Typography layouts (section_card, rapid_word_flash) also must not bypass beat offset checks
    for tpl in ("section_card", "rapid_word_flash"):
        bad_typo = dataclasses.replace(
            ep12.scenes[1],
            layout_template=tpl,
            speech_notes=(
                SpeechNoteSpec(text="Late note", offset_sec=ep12.scenes[1].duration_sec + 3.0),
            ),
            word_by_word_title=WordByWordTitleSpec(
                text="Late title", start_offset_sec=ep12.scenes[1].duration_sec + 1.5
            ),
        )
        scenes_typo = list(ep12.scenes)
        scenes_typo[1] = bad_typo
        ep_bad_typo = dataclasses.replace(ep12, scenes=tuple(scenes_typo))
        rules_typo = {v.code for v in audit_episode_visuals(ep_bad_typo, cfg)}
        assert "VIS-SPEECH-NOTE-OFFSET" in rules_typo, tpl
        assert "VIS-WBW-TITLE-OFFSET" in rules_typo, tpl


def test_scene_cache_renderer_source_hashing_invalidates_on_code_edit(tmp_path: Path) -> None:
    cfg, ep12, _ = _load_bundle()
    repo_copy = tmp_path / "repo_copy"
    shutil.copytree(REPO_ROOT / "scripts" / "render", repo_copy / "scripts" / "render")
    shutil.copytree(REPO_ROOT / "assets", repo_copy / "assets")
    cfg_copy = dataclasses.replace(cfg, repo_root=repo_copy)

    scene = ep12.scenes[46]
    timing = SceneAudioTiming(
        scene_number=scene.scene_number,
        start_sec=0.0,
        speech_duration_sec=5.0,
        tail_pad_sec=0.35,
        silent_pause_sec=0.0,
        total_duration_sec=5.366667,
        frame_count=161,
    )
    h_src_1 = compute_renderer_source_hash(cfg_copy)
    h_src_2 = compute_renderer_source_hash(cfg_copy)
    assert h_src_1 == h_src_2

    h_scene_1 = compute_scene_cache_hash(
        ep12,
        scene,
        cfg_copy,
        timing=timing,
        remapped_offsets=[ev.offset_sec for ev in scene.incremental_layers],
        scene_words=[],
        encoder_args=["-c:v", "libx264"],
    )
    h_scene_2 = compute_scene_cache_hash(
        ep12,
        scene,
        cfg_copy,
        timing=timing,
        remapped_offsets=[ev.offset_sec for ev in scene.incremental_layers],
        scene_words=[],
        encoder_args=["-c:v", "libx264"],
    )
    assert h_scene_1 == h_scene_2

    # Mutate sticky_layouts.py -> hash must change automatically
    sticky_copy = repo_copy / "scripts" / "render" / "sticky_layouts.py"
    sticky_copy.write_text(sticky_copy.read_text(encoding="utf-8") + "\n# cache bump\n")
    h_src_3 = compute_renderer_source_hash(cfg_copy)
    h_scene_3 = compute_scene_cache_hash(
        ep12,
        scene,
        cfg_copy,
        timing=timing,
        remapped_offsets=[ev.offset_sec for ev in scene.incremental_layers],
        scene_words=[],
        encoder_args=["-c:v", "libx264"],
    )
    assert h_src_3 != h_src_1
    assert h_scene_3 != h_scene_1

    # Mutate theme_and_assets.py -> hash must change again
    theme_copy = repo_copy / "scripts" / "render" / "theme_and_assets.py"
    theme_copy.write_text(theme_copy.read_text(encoding="utf-8") + "\n# theme bump\n")
    h_src_4 = compute_renderer_source_hash(cfg_copy)
    h_scene_4 = compute_scene_cache_hash(
        ep12,
        scene,
        cfg_copy,
        timing=timing,
        remapped_offsets=[ev.offset_sec for ev in scene.incremental_layers],
        scene_words=[],
        encoder_args=["-c:v", "libx264"],
    )
    assert h_src_4 != h_src_3
    assert h_scene_4 != h_scene_3


def test_verify_rendered_media_pass_and_failure_modes(tmp_path: Path) -> None:
    cfg, _, _ = _load_bundle()
    sr = cfg.voice_profile.mastering.sample_rate_hz
    mp4 = tmp_path / "dummy.mp4"
    srt = tmp_path / "captions.srt"
    srt.write_text(
        "1\n00:00:00,000 --> 00:00:09,800\nHello world.\n",
        encoding="utf-8",
    )
    timings = [
        SceneAudioTiming(1, 0.0, 4.6, 0.35, 0.0, 5.0, 150),
        SceneAudioTiming(2, 5.0, 4.6, 0.35, 0.0, 5.0, 150),
    ]

    def _valid_probe() -> dict[str, Any]:
        return {
            "streams": [
                {
                    "codec_type": "video",
                    "codec_name": "h264",
                    "width": cfg.width,
                    "height": cfg.height,
                    "pix_fmt": cfg.pixel_format,
                    "r_frame_rate": "30/1",
                    "duration": "10.000000",
                },
                {
                    "codec_type": "audio",
                    "codec_name": "aac",
                    "sample_rate": str(sr),
                    "duration": "10.020000",
                },
            ],
            "format": {"duration": "10.020000"},
        }

    ok = verify_rendered_media(mp4, timings, srt, cfg, probe=_valid_probe())
    assert ok["ok"] is True
    assert ok["width"] == cfg.width
    assert ok["height"] == cfg.height
    assert ok["av_drift_sec"] == pytest.approx(0.02, abs=1e-6)

    # 1. Missing video stream
    p = _valid_probe()
    p["streams"] = [s for s in p["streams"] if s["codec_type"] != "video"]
    with pytest.raises(MediaVerificationError, match="missing video stream"):
        verify_rendered_media(mp4, timings, srt, cfg, probe=p)

    # 2. Missing audio stream
    p = _valid_probe()
    p["streams"] = [s for s in p["streams"] if s["codec_type"] != "audio"]
    with pytest.raises(MediaVerificationError, match="missing audio stream"):
        verify_rendered_media(mp4, timings, srt, cfg, probe=p)

    # 3. Wrong resolution
    p = _valid_probe()
    p["streams"][0]["width"] = cfg.width - 16
    with pytest.raises(MediaVerificationError, match="unexpected video resolution"):
        verify_rendered_media(mp4, timings, srt, cfg, probe=p)

    # 4. Wrong pix_fmt
    p = _valid_probe()
    p["streams"][0]["pix_fmt"] = "rgb24"
    with pytest.raises(MediaVerificationError, match="unexpected pix_fmt"):
        verify_rendered_media(mp4, timings, srt, cfg, probe=p)

    # 5. Zero fps
    p = _valid_probe()
    p["streams"][0]["r_frame_rate"] = "0/0"
    p["streams"][0]["avg_frame_rate"] = "0/0"
    with pytest.raises(MediaVerificationError, match="video fps must be > 0"):
        verify_rendered_media(mp4, timings, srt, cfg, probe=p)

    # 6. Wrong audio sample rate
    p = _valid_probe()
    p["streams"][1]["sample_rate"] = str(sr // 2)
    with pytest.raises(MediaVerificationError, match="unexpected audio sample_rate"):
        verify_rendered_media(mp4, timings, srt, cfg, probe=p)

    # 7. A-V drift > 0.15s
    p = _valid_probe()
    p["streams"][1]["duration"] = "9.700000"
    with pytest.raises(MediaVerificationError, match="A-V duration drift"):
        verify_rendered_media(mp4, timings, srt, cfg, probe=p)

    # 8. Timeline drift > 0.25s
    p = _valid_probe()
    p["streams"][0]["duration"] = "9.600000"
    p["streams"][1]["duration"] = "9.600000"
    with pytest.raises(MediaVerificationError, match="timeline duration drift"):
        verify_rendered_media(mp4, timings, srt, cfg, probe=p)

    # 9. SRT cue overrun > a_dur + 0.15s
    bad_srt = tmp_path / "overrun.srt"
    bad_srt.write_text(
        "1\n00:00:00,000 --> 00:00:10,500\nToo late cue.\n",
        encoding="utf-8",
    )
    with pytest.raises(MediaVerificationError, match="SRT final cue end"):
        verify_rendered_media(mp4, timings, bad_srt, cfg, probe=_valid_probe())


def test_engine_hygiene_clean() -> None:
    cfg, _, _ = _load_bundle()
    assert check_engine_hygiene(REPO_ROOT, cfg) == []
