"""Unit tests for sticky_academy_v2 PR #2: Rig v2, waist_up, group blocking, reactions."""

from __future__ import annotations

import dataclasses
import hashlib
from pathlib import Path

from scripts.core.config_loader import (
    find_repo_root,
    load_channel_config,
    load_episode_script,
)
from scripts.core.contracts import CharacterCastMember, EpisodeScript, Scene
from scripts.render.playwright_stage import (
    STICKY_V2_SHIRT_ROLE_TOKENS,
    _build_base_plate_html,
    _build_character_svg,
    _build_overlay_html,
    _resolve_scene_cast,
    apply_rig_v2_params,
    build_comic_reaction_html,
    compute_comic_reaction_rect,
    compute_multi_character_slots,
    compute_stage_slots,
    compute_waist_up_slot,
    resolve_palette_colors,
    resolve_rig_v2_shirt_color,
)


def _repo_ctx():
    root = find_repo_root()
    cfg = load_channel_config(repo_root=root)
    ep = load_episode_script(
        root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json",
        repo_root=root,
    )
    colors = resolve_palette_colors(ep, cfg)
    return root, cfg, ep, colors


def _as_v2(ep: EpisodeScript) -> EpisodeScript:
    return dataclasses.replace(ep, visual_preset="sticky_academy_v2")


def _as_legacy(ep: EpisodeScript) -> EpisodeScript:
    return dataclasses.replace(ep, visual_preset="sticky_academy")


def _make_scene(base: Scene, **overrides) -> Scene:
    return dataclasses.replace(base, **overrides)


def _rects_overlap(a: dict[str, int], b: dict[str, int]) -> bool:
    ax2, ay2 = a["x"] + a["w"], a["y"] + a["h"]
    bx2, by2 = b["x"] + b["w"], b["y"] + b["h"]
    return not (ax2 <= b["x"] or bx2 <= a["x"] or ay2 <= b["y"] or by2 <= a["y"])


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_rig_v2_shirt_color_parameterization_and_safe_fallback() -> None:
    root, cfg, ep, colors = _repo_ctx()
    assert resolve_rig_v2_shirt_color("pink", 0, colors) == colors[
        STICKY_V2_SHIRT_ROLE_TOKENS["pink"]
    ]
    assert resolve_rig_v2_shirt_color("green", 0, colors) == colors[
        STICKY_V2_SHIRT_ROLE_TOKENS["green"]
    ]
    assert resolve_rig_v2_shirt_color("#123456", 0, colors) == "#123456"
    # Invalid/empty strings safely fall back to ChannelConfig cycle without raising
    fallback = resolve_rig_v2_shirt_color("not-a-color;url(x)", 2, colors)
    assert fallback.startswith("#")
    assert resolve_rig_v2_shirt_color(None, 0, colors) == colors["bobble_shirt_default"]

    pb_disk = root / "assets" / "svg" / "characters" / "pill_bobble" / "pointing_explain.svg"
    disk_hash_before = _sha256(pb_disk)

    pb_svg = _build_character_svg(
        cfg,
        "pointing_explain",
        "curious",
        None,
        colors["cobalt"],
        style="pill_bobble",
        shirt_color="#123456",
        rig_v2=True,
    )
    assert 'data-rig-version="v2"' in pb_svg
    assert "--shirt-color: #123456" in pb_svg
    assert "--rig-contour-scale: 1" in pb_svg

    bobble_svg = _build_character_svg(
        cfg,
        "standing_explain",
        "curious",
        "glasses",
        colors["cobalt"],
        style="bobble",
        shirt_color="bad;color()",
        rig_v2=True,
    )
    assert 'data-rig-version="v2"' in bobble_svg
    assert "--shirt-color:" in bobble_svg
    assert "bad;color()" not in bobble_svg

    # Direct helper fallback on invalid shirt_color
    raw = '<svg viewBox="0 0 10 10"><circle cx="5" cy="5" r="4"/></svg>'
    patched = apply_rig_v2_params(raw, shirt_color="javascript:alert(1)", contour_scale=9.0)
    assert 'data-rig-version="v2"' in patched
    assert "--shirt-color: var(--accent-primary)" in patched
    assert "--rig-contour-scale: 1.5" in patched
    assert _sha256(pb_disk) == disk_hash_before


def test_waist_up_closeup_framing_and_pr1_compatibility() -> None:
    _, cfg, ep, colors = _repo_ctx()
    w, h = cfg.width, cfg.height
    sl = cfg.visual_style.stage_layout
    safe_x = int(round(w * sl.safe_margin_pct / 100.0))
    safe_y = int(round(h * sl.safe_margin_pct / 100.0))
    band_h = int(h * 0.14)

    waist = compute_waist_up_slot(w, h, safe_x=safe_x, safe_y=safe_y)
    assert waist["x"] >= safe_x
    assert waist["x"] + waist["w"] <= w - safe_x
    assert waist["y"] >= safe_y + band_h
    assert waist["y"] + waist["h"] >= h  # Clean lower-edge crop

    slots = compute_stage_slots(w, h, "standard", framing="waist_up")
    assert slots["framing"] == "waist_up"
    assert slots["character_slots"] == [compute_waist_up_slot(w, h)]

    v2_ep = _as_v2(ep)
    v2_scene = _make_scene(
        ep.scenes[0],
        layout_template="waist_up_narrator_caption",
        character_style="pill_bobble",
        character_pose="pointing_explain",
        character_cast=(
            CharacterCastMember(
                character_id="narrator",
                style="pill_bobble",
                pose="pointing_explain",
                shirt_color="pink",
            ),
        ),
    )
    pink_hex = colors[STICKY_V2_SHIRT_ROLE_TOKENS["pink"]]
    base_html = _build_base_plate_html(v2_ep, v2_scene, cfg, colors)
    assert 'data-open-canvas="true"' in base_html
    assert 'data-camera-lock="static"' in base_html
    assert 'data-framing="waist_up"' in base_html
    assert 'data-rig-version="v2"' in base_html
    assert f"--shirt-color: {pink_hex}" in base_html
    assert 'body[data-framing="waist_up"]' in base_html

    ov_html = _build_overlay_html(v2_ep, v2_scene, cfg, colors, duration_sec=4.0)
    assert 'data-open-canvas="true"' in ov_html
    assert 'data-camera-lock="static"' in ov_html
    assert 'data-framing="waist_up"' in ov_html
    assert 'body[data-open-canvas="true"] .comic-reaction' in ov_html


def test_group_blocking_2_to_5_characters_and_clamping() -> None:
    _, cfg, ep, colors = _repo_ctx()
    w, h = cfg.width, cfg.height

    for count in (2, 3, 4, 5):
        rects = compute_multi_character_slots(w, h, count, "multi_character")
        assert len(rects) == count
        for i, r in enumerate(rects):
            assert r["w"] > 0 and r["h"] > 0
            assert r["x"] >= 0 and r["x"] + r["w"] <= w
            assert r["y"] >= 0 and r["y"] + r["h"] <= h
            for j in range(i + 1, count):
                assert not _rects_overlap(r, rects[j])

    assert len(compute_multi_character_slots(w, h, 1, "multi_character")) == 2
    assert len(compute_multi_character_slots(w, h, 9, "multi_character")) == 5

    role_names = ("cyan", "green", "blue", "pink", "purple")
    five_cast = tuple(
        CharacterCastMember(
            character_id=f"c{i}",
            style="pill_bobble",
            pose="pointing_explain",
            shirt_color=color,
        )
        for i, color in enumerate(role_names)
    )
    scene5 = _make_scene(
        ep.scenes[0],
        layout_template="multi_character",
        character_cast=five_cast,
    )
    v2_cast = _resolve_scene_cast(_as_v2(ep), scene5, cfg, colors)
    legacy_cast = _resolve_scene_cast(_as_legacy(ep), scene5, cfg, colors)
    assert len(v2_cast) == 5
    assert [m["shirt_color"] for m in v2_cast] == [
        colors[STICKY_V2_SHIRT_ROLE_TOKENS[r]] for r in role_names
    ]
    assert len(legacy_cast) == 4


def test_comic_reaction_overlay_no_overlap_and_no_metadata_leak() -> None:
    _, cfg, ep, _ = _repo_ctx()
    w, h = cfg.width, cfg.height
    sl = cfg.visual_style.stage_layout
    safe_x = int(round(w * sl.safe_margin_pct / 100.0))
    safe_y = int(round(h * sl.safe_margin_pct / 100.0))
    band_h = int(h * 0.14)

    char_rect = compute_waist_up_slot(w, h, safe_x=safe_x, safe_y=safe_y)
    r_rect = compute_comic_reaction_rect(
        w, h, char_rect, safe_x=safe_x, safe_y=safe_y, side="above"
    )
    assert r_rect["y"] >= safe_y + band_h + 8
    assert r_rect["x"] >= safe_x
    assert r_rect["x"] + r_rect["w"] <= w - safe_x

    markup = build_comic_reaction_html(
        cfg,
        char_rect=char_rect,
        safe_x=safe_x,
        safe_y=safe_y,
        text="WAIT... [DEBUG] slot=top <script>x</script>?!",
        micro_emotion="sweat_drop",
        side="right",
        open_canvas=True,
    )
    assert 'data-reaction-kind="hybrid"' in markup
    assert 'data-micro-emotion="sweat_drop"' in markup
    assert 'data-open-canvas="true"' in markup
    assert "background: transparent; border: none; border-radius: 0; box-shadow: none;" in markup
    assert "[DEBUG]" not in markup
    assert "slot=top" not in markup
    assert "<script>" not in markup
    assert "WAIT..." in markup

    # Empty/metadata-only input returns empty string
    assert (
        build_comic_reaction_html(
            cfg,
            char_rect=char_rect,
            safe_x=safe_x,
            safe_y=safe_y,
            text="[META] id=123",
            micro_emotion="not_a_real_emotion",
        )
        == ""
    )


def test_legacy_sticky_academy_parity_unchanged() -> None:
    _, cfg, ep, colors = _repo_ctx()
    legacy_ep = _as_legacy(ep)
    scene = legacy_ep.scenes[0]
    base_html = _build_base_plate_html(legacy_ep, scene, cfg, colors)
    ov_html = _build_overlay_html(legacy_ep, scene, cfg, colors, duration_sec=4.0)
    assert 'data-open-canvas="true"' not in base_html
    assert 'data-framing="waist_up"' not in base_html
    assert 'data-rig-version="v2"' not in base_html
    assert 'data-framing="waist_up"' not in ov_html
    assert 'body[data-open-canvas="true"] .comic-reaction' not in ov_html

    # Legacy compute_stage_slots without framing kwarg leaves framing as None
    slots = compute_stage_slots(cfg.width, cfg.height, "standard")
    assert slots["framing"] is None
