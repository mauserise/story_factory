"""Unit tests for sticky_academy_v2 PR #1: open_canvas, rapid_word_flash, camera lock."""

from __future__ import annotations

import dataclasses
import json
import re
from pathlib import Path

import pytest

from scripts.core.config_loader import (
    find_repo_root,
    load_channel_config,
    load_episode_script,
)
from scripts.core.contracts import (
    EpisodeScript,
    EquationTermSpec,
    FlowNodeSpec,
    HubCenterSpec,
    HubSpokeSpec,
    LayoutListItem,
    LayoutPayload,
    Scene,
    SplitColumnSpec,
)
from scripts.render.opencv_compositor import compute_camera_motion_params
from scripts.render.playwright_stage import (
    _build_base_plate_html,
    _build_overlay_html,
    _build_rapid_word_flash_html,
    _resolve_rapid_word_flash_beats,
    resolve_palette_colors,
)
from scripts.render.sticky_layouts import build_sticky_layout_html
from scripts.render.theme_and_assets import (
    CARD_FRAME_LAYOUTS,
    is_static_camera_locked,
    resolve_scene_theme,
)


def _repo_ctx():
    root = find_repo_root()
    cfg = load_channel_config(root)
    smoke = load_episode_script(root / "episodes/_fixtures/smoke_ep000/script.json")
    colors = resolve_palette_colors(smoke, cfg)
    return cfg, colors, smoke


def _clone_episode(base: EpisodeScript, preset: str, scene: Scene) -> EpisodeScript:
    return dataclasses.replace(base, visual_preset=preset, scenes=[scene])


def _make_scene(
    *,
    layout_template: str,
    narration: str = "Why do tiny labels change what we buy?",
    kinetic_callouts: list[str] | None = None,
    flash_words: list[str] | None = None,
    layout_payload: LayoutPayload | None = None,
    duration_sec: float = 3.0,
) -> Scene:
    return Scene(
        scene_number=1,
        block_role="hook",
        duration_sec=duration_sec,
        narration=narration,
        stage_spec="clean_white stage",
        characters_in_scene=[],
        motion_tier="type_A",
        incremental_layers=[],
        kinetic_callouts=kinetic_callouts if kinetic_callouts is not None else [],
        silent_pause_after_sec=0.0,
        layout_template=layout_template,
        flash_words=flash_words if flash_words is not None else [],
        layout_payload=layout_payload,
    )


def _extract_rapid_beats(html_text: str) -> list[dict]:
    match = re.search(r"const BEATS = (\[.*?\]);", html_text, re.DOTALL)
    assert match is not None, "Expected BEATS JSON in rapid_word_flash HTML"
    return json.loads(match.group(1))


def test_open_canvas_strips_card_chrome_on_standard_scenes() -> None:
    cfg, colors, base = _repo_ctx()
    scene = _make_scene(layout_template="character_prop_stage")
    ep_v2 = _clone_episode(base, "sticky_academy_v2", scene)
    theme = resolve_scene_theme(ep_v2, scene, cfg)

    assert theme.open_canvas is True
    assert theme.show_prop_card is False
    html_out = _build_base_plate_html(ep_v2, scene, cfg, colors)
    assert 'data-open-canvas="true"' in html_out
    assert '<div class="prop-stage-card"></div>' not in html_out

    sticky_cases = [
        (
            "split_divider_stage",
            LayoutPayload(
                left=SplitColumnSpec(title="A"),
                right=SplitColumnSpec(title="B"),
            ),
        ),
        (
            "flow_diagram_stage",
            LayoutPayload(nodes=[FlowNodeSpec(id="n1", label="Start")]),
        ),
        (
            "hub_spoke_stage",
            LayoutPayload(
                center=HubCenterSpec(label="Core"),
                spokes=[HubSpokeSpec(label="Leaf")],
            ),
        ),
        (
            "equation_stage",
            LayoutPayload(
                lhs=[EquationTermSpec(label="Price")],
                rhs=EquationTermSpec(label="Buy"),
            ),
        ),
    ]
    for layout_name, payload in sticky_cases:
        s = _make_scene(layout_template=layout_name, layout_payload=payload)
        ep = _clone_episode(base, "sticky_academy_v2", s)
        out = build_sticky_layout_html(ep, s, cfg, colors, duration_sec=4.0)
        assert 'data-open-canvas="true"' in out
        assert "border: none;" in out
        assert "box-shadow: none;" in out
        assert "border-radius: 0;" in out


@pytest.mark.parametrize(
    ("layout_name", "payload"),
    [
        ("evidence_card", LayoutPayload(source="Study", headline="Finding")),
        ("numbered_list_stage", LayoutPayload(items=[LayoutListItem(text="Rule 1")])),
    ],
)
def test_card_frame_layouts_retain_frames(layout_name: str, payload: LayoutPayload) -> None:
    cfg, colors, base = _repo_ctx()
    scene = _make_scene(layout_template=layout_name, layout_payload=payload)
    ep_v2 = _clone_episode(base, "sticky_academy_v2", scene)
    theme = resolve_scene_theme(ep_v2, scene, cfg)

    assert layout_name in CARD_FRAME_LAYOUTS
    assert theme.open_canvas is False
    out = build_sticky_layout_html(ep_v2, scene, cfg, colors, duration_sec=4.0)
    assert 'data-open-canvas="true"' not in out
    assert "border-radius:" in out
    assert "box-shadow:" in out


def test_chart_focus_retains_card_frame_classification() -> None:
    cfg, _, base = _repo_ctx()
    scene = _make_scene(layout_template="chart_focus")
    ep_v2 = _clone_episode(base, "sticky_academy_v2", scene)
    theme = resolve_scene_theme(ep_v2, scene, cfg)

    assert "chart_focus" in CARD_FRAME_LAYOUTS
    assert theme.open_canvas is False


def test_rapid_word_flash_v2_single_word_unboxed_overflow_safe() -> None:
    cfg, colors, base = _repo_ctx()
    scene = _make_scene(
        layout_template="rapid_word_flash",
        flash_words=["  two words  ", "  anchor  ", "   ", "big   deal"],
        duration_sec=2.4,
    )
    ep_v2 = _clone_episode(base, "sticky_academy_v2", scene)
    out = _build_rapid_word_flash_html(ep_v2, scene, cfg, colors)
    beats = _extract_rapid_beats(out)

    assert [b["text"] for b in beats] == ["TWO", "ANCHOR", "BIG"]
    for beat in beats:
        assert " " not in beat["text"]
    assert 'data-open-canvas="true"' in out
    assert 'data-camera-lock="static"' in out
    assert "align-items: center; justify-content: center;" in out
    assert "overflow: hidden;" in out
    assert "text-overflow: clip;" in out
    assert "color: var(--ink);" in out
    assert "border: none;" in out
    assert "box-shadow: none;" in out


def test_floating_above_head_narration_unboxed_under_open_canvas() -> None:
    cfg, colors, base = _repo_ctx()
    scene = _make_scene(
        layout_template="character_prop_stage",
        narration="Internal secret narration that must never leak",
        kinetic_callouts=[],
    )
    ep_v2 = _clone_episode(base, "sticky_academy_v2", scene)
    out = _build_overlay_html(ep_v2, scene, cfg, colors)

    assert 'data-open-canvas="true"' in out
    assert 'id="floating-narration"' in out
    assert 'data-band="above-head"' in out
    assert "Internal secret narration that must never leak" not in out
    assert ".floating-narration {" in out
    assert "background: transparent;" in out
    assert "border: none;" in out
    assert "box-shadow: none;" in out


def test_static_camera_lock_css_and_motion_output() -> None:
    cfg, colors, base = _repo_ctx()
    scene = _make_scene(layout_template="character_prop_stage")
    ep_v2 = _clone_episode(base, "sticky_academy_v2", scene)

    assert is_static_camera_locked(ep_v2, scene) is True
    base_html = _build_base_plate_html(ep_v2, scene, cfg, colors)
    overlay_html = _build_overlay_html(ep_v2, scene, cfg, colors)
    for html_out in (base_html, overlay_html):
        assert 'data-camera-lock="static"' in html_out
        assert "animation: none !important;" in html_out
        assert "transition: none !important;" in html_out
        assert "transform: none !important;" in html_out
        assert "@keyframes" not in html_out

    locked = compute_camera_motion_params(
        "push_in",
        0.5,
        1920,
        1080,
        static_camera_lock=True,
        shake_amp=12.0,
        jitter_amp=5.0,
    )
    assert locked == {
        "scale": 1.0,
        "tx": 0.0,
        "ty": 0.0,
        "shake_amp": 0.0,
        "jitter_amp": 0.0,
    }


def test_legacy_sticky_academy_parity() -> None:
    cfg, colors, base = _repo_ctx()
    scene = _make_scene(
        layout_template="character_prop_stage",
        narration="Legacy parity check",
        kinetic_callouts=["ANCHOR TRAP"],
    )
    ep_legacy = _clone_episode(base, "sticky_academy", scene)
    theme = resolve_scene_theme(ep_legacy, scene, cfg)

    assert theme.open_canvas is False
    assert theme.static_camera_lock is False
    assert theme.show_prop_card is True

    base_html = _build_base_plate_html(ep_legacy, scene, cfg, colors)
    overlay_html = _build_overlay_html(ep_legacy, scene, cfg, colors)
    assert 'data-open-canvas="true"' not in base_html
    assert 'data-camera-lock="static"' not in base_html
    assert '<div class="prop-stage-card"></div>' in base_html
    assert 'id="floating-narration"' not in overlay_html
    assert 'data-camera-lock="static"' not in overlay_html

    flash_scene = _make_scene(
        layout_template="rapid_word_flash",
        flash_words=["two words", "big deal"],
        duration_sec=2.0,
    )
    legacy_beats = _resolve_rapid_word_flash_beats(flash_scene)
    assert [b["text"] for b in legacy_beats] == ["TWO WORDS", "BIG DEAL"]

    unlocked = compute_camera_motion_params(
        "push_in",
        0.5,
        1920,
        1080,
        static_camera_lock=False,
        shake_amp=3.0,
        jitter_amp=1.5,
    )
    assert unlocked["scale"] > 1.0
    assert unlocked["shake_amp"] == 3.0
    assert unlocked["jitter_amp"] == 1.5


def test_edited_and_added_python_lines_under_100_chars() -> None:
    root = find_repo_root()
    test_file = Path(__file__)
    for rel in (
        "scripts/render/theme_and_assets.py",
        "scripts/render/opencv_compositor.py",
        str(test_file.relative_to(root)),
    ):
        for lineno, line in enumerate((root / rel).read_text(encoding="utf-8").splitlines(), 1):
            assert len(line) <= 100, f"{rel}:{lineno} exceeds 100 chars ({len(line)})"
