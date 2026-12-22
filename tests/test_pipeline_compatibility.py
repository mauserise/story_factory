"""Pipeline compatibility gate enforcing docs/style_bible/sticky_v2/07_qa_contract.json.

Pure-Python suite (no top-level cv2, numpy, or PIL imports) covering PR #1-#4 invariants,
legacy sticky_academy / ep012* backward compatibility, and non-destructive 30s preview slicing.
"""

from __future__ import annotations

import dataclasses
import json
import re
from pathlib import Path
from typing import Any

import pytest

from scripts.cli import main as cli_main
from scripts.cli import slice_episode_for_preview
from scripts.core.config_loader import (
    find_repo_root,
    load_channel_config,
    load_episode_script,
)
from scripts.core.contracts import (
    EpisodeScript,
    LayoutListItem,
    LayoutPayload,
    Scene,
)
from scripts.render.opencv_compositor import compute_camera_motion_params
from scripts.render.playwright_stage import (
    _build_base_plate_html,
    _build_overlay_html,
    _build_rapid_word_flash_html,
    build_comic_reaction_html,
    compute_multi_character_slots,
    compute_waist_up_slot,
    resolve_palette_colors,
    resolve_rig_v2_shirt_color,
)
from scripts.render.sticky_layouts import build_sticky_layout_html
from scripts.render.theme_and_assets import (
    CARD_FRAME_LAYOUTS,
    SUB_BEAT_STEP_CSS,
    compute_sub_beats,
    is_static_camera_locked,
    query_manifest_assets,
    resolve_asset_path_safe,
    resolve_backdrop_asset,
    resolve_scene_theme,
    schedule_pattern_interrupts,
)

QA_CONTRACT_REL_PATH = Path("docs/style_bible/sticky_v2/07_qa_contract.json")


def _load_qa_contract() -> dict[str, Any]:
    root = find_repo_root()
    return json.loads((root / QA_CONTRACT_REL_PATH).read_text(encoding="utf-8"))


def _repo_ctx():
    root = find_repo_root()
    cfg = load_channel_config(repo_root=root)
    smoke = load_episode_script(
        root / "episodes/_fixtures/smoke_ep000/script.json",
        repo_root=root,
    )
    colors = resolve_palette_colors(smoke, cfg)
    contract = _load_qa_contract()
    return root, cfg, colors, smoke, contract


def _clone_ep(base: EpisodeScript, preset: str, scenes: list[Scene]) -> EpisodeScript:
    return dataclasses.replace(base, visual_preset=preset, scenes=scenes)


def _make_scene(
    *,
    scene_number: int = 1,
    layout_template: str = "character_prop_stage",
    narration: str = "Tiny cues shape everyday spending decisions.",
    duration_sec: float = 10.0,
    kinetic_callouts: list[str] | None = None,
    flash_words: list[str] | None = None,
    layout_payload: LayoutPayload | None = None,
) -> Scene:
    return Scene(
        scene_number=scene_number,
        block_role="hook",
        duration_sec=duration_sec,
        narration=narration,
        stage_spec="clean_white stage",
        characters_in_scene=[],
        motion_tier="type_A",
        incremental_layers=[],
        kinetic_callouts=list(kinetic_callouts or []),
        silent_pause_after_sec=0.0,
        layout_template=layout_template,
        flash_words=list(flash_words or []),
        layout_payload=layout_payload,
    )


def _extract_rapid_beats(html_doc: str) -> list[dict[str, Any]]:
    match = re.search(r"const BEATS = (\[.*?\]);", html_doc, flags=re.S)
    assert match is not None, "Expected BEATS JSON array in rapid_word_flash HTML"
    return json.loads(match.group(1))


def test_qa_contract_schema_and_target_preset() -> None:
    contract = _load_qa_contract()
    assert contract["target_preset"] == "sticky_academy_v2"
    vis = contract["visual_invariants"]
    audio = contract["audio_invariants"]
    assert vis["allow_generic_rounded_cards"] is False
    assert vis["allow_camera_ken_burns_on_sticky_v2"] is False
    assert vis["allow_screen_shake"] is False
    assert vis["allow_css_fade_transitions"] is False
    assert audio["allow_transition_sfx"] is False
    assert audio["allow_pop_thud_sfx"] is False
    assert audio["active_tts_engine"] == "chatterbox_500m"


def test_open_canvas_chrome_rapid_word_flash_and_floating_narration() -> None:
    _root, cfg, colors, smoke, contract = _repo_ctx()
    preset = contract["target_preset"]
    vis = contract["visual_invariants"]

    # Standard scene strips generic card chrome under open_canvas
    std_scene = _make_scene(
        layout_template="character_prop_stage",
        narration="Hidden narration should stay off screen.",
        kinetic_callouts=[],
        duration_sec=3.0,
    )
    ep_std = _clone_ep(smoke, preset, [std_scene])
    theme_std = resolve_scene_theme(ep_std, std_scene, cfg)
    assert theme_std.open_canvas is True
    assert theme_std.show_prop_card is False
    assert theme_std.show_callout_pill is False

    overlay_html = _build_overlay_html(ep_std, std_scene, cfg, colors)
    assert 'data-open-canvas="true"' in overlay_html
    assert 'id="floating-narration"' in overlay_html
    assert "Hidden narration should stay off screen." not in overlay_html
    assert ".floating-narration {" in overlay_html
    assert "background: transparent;" in overlay_html
    assert "border: none;" in overlay_html
    assert "box-shadow: none;" in overlay_html

    # Intentional frames (evidence_card / checklist / chart) retain CARD_FRAME_LAYOUTS chrome
    evidence_scene = _make_scene(
        layout_template="evidence_card",
        layout_payload=LayoutPayload(
            title="Unit Price Study",
            items=(LayoutListItem(text="Shelf A", subtext="12% higher"),),
        ),
        duration_sec=3.0,
    )
    ep_ev = _clone_ep(smoke, preset, [evidence_scene])
    assert "evidence_card" in CARD_FRAME_LAYOUTS
    assert resolve_scene_theme(ep_ev, evidence_scene, cfg).open_canvas is False
    ev_html = build_sticky_layout_html(ep_ev, evidence_scene, cfg, colors)
    assert ev_html is not None
    assert "card" in ev_html.lower()

    chart_scene = _make_scene(layout_template="chart_focus", duration_sec=3.0)
    ep_chart = _clone_ep(smoke, preset, [chart_scene])
    assert "chart_focus" in CARD_FRAME_LAYOUTS
    assert resolve_scene_theme(ep_chart, chart_scene, cfg).open_canvas is False

    # rapid_word_flash stays single-word, unboxed, and within contract max duration
    max_rwf = float(vis["max_rapid_word_flash_sec"])
    rwf_dur = min(2.4, max_rwf)
    rwf_scene = _make_scene(
        layout_template="rapid_word_flash",
        flash_words=["  anchor price  ", "  habit  ", "   ", "two words"],
        duration_sec=rwf_dur,
    )
    ep_rwf = _clone_ep(smoke, preset, [rwf_scene])
    rwf_html = _build_rapid_word_flash_html(ep_rwf, rwf_scene, cfg, colors)
    beats = _extract_rapid_beats(rwf_html)
    assert beats
    for beat in beats:
        assert " " not in beat["text"]
        assert beat["text"] == beat["text"].upper()
    assert 'data-open-canvas="true"' in rwf_html
    assert "border: none;" in rwf_html
    assert "box-shadow: none;" in rwf_html


def test_two_layer_static_camera_lock() -> None:
    _root, cfg, colors, smoke, contract = _repo_ctx()
    preset = contract["target_preset"]
    vis = contract["visual_invariants"]
    assert vis["allow_camera_ken_burns_on_sticky_v2"] is False
    assert vis["allow_screen_shake"] is False

    scene = _make_scene(layout_template="character_prop_stage", duration_sec=3.0)
    ep_v2 = _clone_ep(smoke, preset, [scene])

    # Layer 1: HTML/CSS static camera lock
    assert is_static_camera_locked(ep_v2, scene) is True
    for html_out in (
        _build_base_plate_html(ep_v2, scene, cfg, colors),
        _build_overlay_html(ep_v2, scene, cfg, colors),
    ):
        assert 'data-camera-lock="static"' in html_out
        assert "animation: none !important;" in html_out
        assert "transition: none !important;" in html_out
        assert "transform: none !important;" in html_out
        assert "@keyframes" not in html_out

    # Layer 2: OpenCV motion math returns exact identity lock
    locked = compute_camera_motion_params(
        "push_in",
        0.5,
        cfg.width,
        cfg.height,
        static_camera_lock=True,
        shake_amp=12.0,
        jitter_amp=5.0,
    )
    assert locked["scale"] == 1.0
    assert locked["tx"] == 0.0
    assert locked["ty"] == 0.0
    assert locked["shake_amp"] == 0.0
    assert locked["jitter_amp"] == 0.0


def test_rig_v2_shirt_color_waist_up_group_blocking_and_reactions() -> None:
    _root, cfg, colors, _smoke, _contract = _repo_ctx()
    sl = cfg.visual_style.stage_layout
    safe_x = int(round(cfg.width * sl.safe_margin_pct / 100.0))
    safe_y = int(round(cfg.height * sl.safe_margin_pct / 100.0))

    # Safe shirt_color fallback rejects invalid/CSS-injection tokens
    fallback = resolve_rig_v2_shirt_color("not-a-color;url(x)", 2, colors)
    assert isinstance(fallback, str) and fallback.startswith("#")
    assert "url(" not in fallback
    assert resolve_rig_v2_shirt_color(None, 0, colors) == colors["bobble_shirt_default"]

    # Waist-up close-up stays inside canvas bounds
    waist = compute_waist_up_slot(cfg.width, cfg.height, safe_x=safe_x, safe_y=safe_y)
    assert waist["x"] >= 0
    assert waist["y"] >= 0
    assert waist["x"] + waist["w"] <= cfg.width
    assert waist["w"] > 0 and waist["h"] > 0

    # Group blocking supports 2-5 characters and clamps out-of-range counts
    for count in (2, 3, 4, 5):
        rects = compute_multi_character_slots(cfg.width, cfg.height, count, "multi_character")
        assert len(rects) == count
    assert len(compute_multi_character_slots(cfg.width, cfg.height, 1, "multi_character")) == 2
    assert len(compute_multi_character_slots(cfg.width, cfg.height, 9, "multi_character")) == 5

    # Unboxed comic reaction does not leak internal metadata
    reaction_html = build_comic_reaction_html(
        cfg,
        char_rect=waist,
        safe_x=safe_x,
        safe_y=safe_y,
        text="Whoa!",
        micro_emotion="surprised",
        side="right",
        open_canvas=True,
    )
    assert "Whoa!" in reaction_html
    assert "background: transparent" in reaction_html or "border: none" in reaction_html
    assert "micro_emotion" not in reaction_html


def test_sub_beat_pacing_conservation_and_zero_fade_css() -> None:
    _root, _cfg, _colors, _smoke, contract = _repo_ctx()
    preset = contract["target_preset"]
    vis = contract["visual_invariants"]
    audio = contract["audio_invariants"]
    max_hold = float(vis["max_rendered_hold_sec"])

    for dur in (10.0, 11.0, 12.0):
        beats = compute_sub_beats(dur, visual_preset=preset, max_beat_sec=max_hold)
        assert 3 <= len(beats) <= 4
        assert sum(b.duration_sec for b in beats) == pytest.approx(dur, abs=1e-6)
        for beat in beats:
            assert 2.5 <= beat.duration_sec <= max_hold + 1e-6

    assert vis["allow_css_fade_transitions"] is False
    assert "transition: none !important;" in SUB_BEAT_STEP_CSS
    assert "animation: none !important;" in SUB_BEAT_STEP_CSS
    assert audio["allow_transition_sfx"] is False
    assert audio["allow_pop_thud_sfx"] is False


def test_manifest_safe_lookup_and_pattern_interrupt_cadence() -> None:
    root, _cfg, _colors, _smoke, contract = _repo_ctx()
    preset = contract["target_preset"]
    vis = contract["visual_invariants"]
    lo_sec, hi_sec = vis["pattern_interrupt_every_sec"]
    allowed_layouts = set(vis["pattern_interrupt_layouts"])

    # Vector lookup tolerates entries without mood
    vectors = query_manifest_assets(layer_type="vector", repo_root=root)
    assert isinstance(vectors, list)
    for entry in vectors:
        assert isinstance(entry.get("path"), str)

    # Path traversal and URL paths are rejected
    for bad_path in ("../secret.json", "/etc/passwd", "https://example.com/a.png", ""):
        with pytest.raises(ValueError):
            resolve_asset_path_safe(bad_path, repo_root=root)

    # Empty backdrop/media bank degrades gracefully without crashing
    missing_backdrop = resolve_backdrop_asset(
        "nonexistent_backdrop_slug_xyz",
        repo_root=root,
    )
    assert missing_backdrop is None

    # Pattern interrupts respect contract cadence and layout pool
    durations = [10.0] * 30  # 300s synthetic timeline
    windows = schedule_pattern_interrupts(
        durations,
        visual_preset=preset,
        layouts=list(allowed_layouts),
    )
    assert len(windows) >= 2
    prev_start = 0.0
    for win in windows:
        gap = win.start_sec - prev_start
        assert float(lo_sec) <= gap <= float(hi_sec) + 1e-6
        assert win.layout_hint in allowed_layouts
        prev_start = win.start_sec


def test_legacy_sticky_academy_and_ep012_backward_compat() -> None:
    root, cfg, _colors, smoke, _contract = _repo_ctx()

    # Legacy preset keeps sticky_v2 features disabled
    legacy_scene = _make_scene(layout_template="character_prop_stage", duration_sec=10.0)
    ep_legacy = _clone_ep(smoke, "sticky_academy", [legacy_scene])
    assert is_static_camera_locked(ep_legacy, legacy_scene) is False
    assert compute_sub_beats(10.0, visual_preset="sticky_academy") == ()
    assert schedule_pattern_interrupts([10.0] * 20, visual_preset="sticky_academy") == ()

    # Protected ep012* loads cleanly and matches its declared preset consistently
    ep012_path = root / "episodes/ep012_limit_12_quantity_anchor/script.json"
    assert ep012_path.is_file()
    ep012 = load_episode_script(ep012_path, repo_root=root)
    assert ep012.episode_id.startswith("ep012")
    assert ep012.scenes
    expected_v2 = ep012.visual_preset == "sticky_academy_v2"
    assert is_static_camera_locked(ep012, ep012.scenes[0]) is expected_v2
    theme_012 = resolve_scene_theme(ep012, ep012.scenes[0], cfg)
    assert theme_012.static_camera_lock is expected_v2


def test_preview_slicer_non_destructive_and_dry_run_cli(
    capsys: pytest.CaptureFixture[str],
) -> None:
    root, _cfg, _colors, smoke, _contract = _repo_ctx()
    ep012_path = root / "episodes/ep012_limit_12_quantity_anchor/script.json"
    original_bytes = ep012_path.read_bytes()
    ep012 = load_episode_script(ep012_path, repo_root=root)

    # Preview None returns full episode untouched
    full_ep, full_meta = slice_episode_for_preview(ep012, None)
    assert full_meta["enabled"] is False
    assert len(full_ep.scenes) == len(ep012.scenes)

    # Invalid preview duration rejected
    with pytest.raises(ValueError):
        slice_episode_for_preview(ep012, 0.0)
    with pytest.raises(ValueError):
        slice_episode_for_preview(ep012, -5.0)

    # 30s preview slice on real episode stays bounded and non-destructive
    sliced, meta = slice_episode_for_preview(ep012, 30.0)
    assert meta["enabled"] is True
    assert 1 <= meta["selected_scene_count"] < len(ep012.scenes)
    assert len(sliced.scenes) == meta["selected_scene_count"]
    assert meta["selected_duration_sec"] >= 30.0 or (
        meta["selected_scene_count"] == len(ep012.scenes)
    )
    assert meta["selected_duration_sec"] <= 30.0 + sliced.scenes[-1].duration_sec + 1e-6
    assert ep012_path.read_bytes() == original_bytes

    # Synthetic multi-scene check matching exact 3x10s boundary
    scenes = [_make_scene(scene_number=i + 1, duration_sec=10.0) for i in range(6)]
    ep_syn = _clone_ep(smoke, "sticky_academy_v2", scenes)
    syn_sliced, syn_meta = slice_episode_for_preview(ep_syn, 30.0)
    assert [s.scene_number for s in syn_sliced.scenes] == [1, 2, 3]
    assert syn_meta["selected_duration_sec"] == 30.0
    assert len(ep_syn.scenes) == 6

    # CLI --dry-run --preview-sec 30 works end-to-end without touching disk
    rc = cli_main(
        [
            "--episode",
            str(ep012_path.parent),
            "--dry-run",
            "--preview-sec",
            "30",
        ]
    )
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["preview"]["enabled"] is True
    assert payload["scene_count"] == payload["preview"]["selected_scene_count"]
    assert ep012_path.read_bytes() == original_bytes
