"""Pure-Python unit tests for PR 4A media cards, pill_bobble identities, and polish fixes."""

from __future__ import annotations

import dataclasses
import json
import re
from pathlib import Path

import pytest

from scripts.audit_dom import build_synthetic_matrix
from scripts.core.config_loader import find_repo_root, load_channel_config, load_episode_script
from scripts.core.contracts import (
    CharacterCastMember,
    LayoutPayload,
    MediaCardRow,
    MediaCardSpec,
)
from scripts.render.media_cards import (
    build_media_spotlight_html,
    build_mini_stat_chart_svg,
    build_receipt_card_html,
    build_retail_aisle_sign_html,
    extra_media_root,
    is_media_clean_white_opening,
    resolve_photo_data_uri,
    validate_photo_attribution,
    write_synthetic_photo_fixture,
)
from scripts.render.playwright_stage import _build_base_plate_html, resolve_palette_colors
from scripts.render.scene_cache import CORE_RENDERER_MODULES
from scripts.render.sticker_library import resolve_pill_bobble_pose_svg, resolve_sticker_svg
from scripts.render.sticky_layouts import build_sticky_layout_html

REPO = find_repo_root(Path(__file__))
EP012 = REPO / "episodes" / "ep012_limit_12_quantity_anchor"
BROW_RE = re.compile(r'<g class="bobble-brows">(.*?)</g>', re.DOTALL)


@pytest.fixture(scope="module")
def cfg():
    return load_channel_config(REPO)


@pytest.fixture(scope="module")
def matrix(cfg):
    return {label: (ep, scene) for label, ep, scene in build_synthetic_matrix(cfg)}


def _colors(cfg, ep, scene):
    del scene
    return resolve_palette_colors(ep, cfg)


def test_retail_aisle_sign_and_receipt_mockups():
    sign = build_retail_aisle_sign_html(
        MediaCardSpec(kind="retail_aisle_sign", header="LIMIT 12 PER CUSTOMER",
                      subheader="$0.79 / CAN", highlight=True)
    )
    assert "LIMIT 12 PER CUSTOMER" in sign and "$0.79 / CAN" in sign and "mc-ring" in sign
    rc = build_receipt_card_html(
        MediaCardSpec(kind="receipt_card", rows=(MediaCardRow("Planned", "3"),
                      MediaCardRow("Actual", "7", highlight=True)), total="$5.53", stamp="PAID")
    )
    assert rc.count("mc-rc-row") == 2 and "is-hl" in rc and "$5.53" in rc and "PAID" in rc


def test_mini_stat_chart_renders_real_bars():
    svg = build_mini_stat_chart_svg(
        MediaCardSpec(kind="mini_stat_chart", rows=(MediaCardRow("Planned", "3 cans", 3.0),
                      MediaCardRow("Actual", "7 cans", 7.0, True)), delta_label="+133%")
    )
    assert svg.count('class="mc-bar"') == 2 and "+133%" in svg and "<image" not in svg
    with pytest.raises(ValueError):
        build_mini_stat_chart_svg(MediaCardSpec(kind="mini_stat_chart"))


def test_photo_card_embeds_local_data_uri(tmp_path, cfg, matrix):
    ep, _ = matrix["sticky_v2_media_chart_photo"]
    rel = write_synthetic_photo_fixture(tmp_path)
    with extra_media_root(tmp_path):
        uri = resolve_photo_data_uri(ep, cfg, rel)
    assert uri.startswith("data:image/png;base64,")
    for bad in ("https://x.org/a.png", "../a.png", "/etc/a.png"):
        with pytest.raises(ValueError):
            resolve_photo_data_uri(ep, cfg, bad)


@pytest.mark.parametrize(
    "patch",
    [{"is_ai_generated": True}, {"license": "CC-BY-NC"}, {"source": ""}, {"file": "other.png"}],
)
def test_attribution_rejects_ai_or_bad_license(tmp_path, patch):
    rel = write_synthetic_photo_fixture(tmp_path)
    attr = tmp_path / "attribution.json"
    data = json.loads(attr.read_text())
    data["assets"][0].update(patch)
    attr.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        validate_photo_attribution(tmp_path, rel)


def test_media_spotlight_dispatch_all_cards(cfg, matrix):
    for label in ("sticky_v2_media_aisle_sign", "sticky_v2_media_chart_photo"):
        ep, scene = matrix[label]
        doc = build_sticky_layout_html(ep, scene, cfg, _colors(cfg, ep, scene))
        assert 'data-layout-variant="media_spotlight"' in doc
        assert "http://" not in doc.replace("http://www.w3.org", "")
        assert "https://" not in doc
    ep, scene = matrix["sticky_v2_media_chart_photo"]
    doc = build_media_spotlight_html(ep, scene, cfg, _colors(cfg, ep, scene), duration_sec=5.0,
                                     layer_offsets_sec=None)
    assert 'data-card-kind="mini_stat_chart"' in doc and 'data-card-kind="photo_card"' in doc
    receipt_scene = dataclasses.replace(
        scene, layout_payload=LayoutPayload(media_cards=(MediaCardSpec(kind="receipt_card"),))
    )
    assert 'data-card-kind="receipt_card"' in build_sticky_layout_html(
        ep, receipt_scene, cfg, _colors(cfg, ep, receipt_scene)
    )


@pytest.mark.parametrize(
    ("hair", "acc"),
    [("bob_hair", None), ("ponytail", None), ("short_spiky", "glasses"), (None, "cap")],
)
def test_pill_bobble_identity_overlays_keep_two_brows(hair, acc):
    svg = resolve_pill_bobble_pose_svg(
        "pointing_explain", shirt_color="#10B981", hair_style=hair, accessory=acc
    )
    assert 'style="--shirt-color: #10B981;"' in svg and 'class="identity-overlay' in svg
    assert 'data-character-style="pill_bobble"' in svg
    brows = BROW_RE.findall(svg)
    assert len(brows) == 1 and brows[0].count("<path") <= 2
    with pytest.raises(ValueError):
        resolve_pill_bobble_pose_svg("pointing_explain", hair_style="mohawk")


def test_distinct_characters_differ():
    maya = resolve_pill_bobble_pose_svg("thinking", shirt_color="#10B981", hair_style="ponytail")
    leo = resolve_pill_bobble_pose_svg("thinking", shirt_color="#F59E0B", accessory="glasses")
    plain = resolve_pill_bobble_pose_svg("thinking")
    assert len({maya, leo, plain}) == 3 and "identity-overlay" not in plain
    assert dataclasses.fields(CharacterCastMember)[-1].name == "accessory"


def test_percent_badge_label_hides_static_glyph():
    default = resolve_sticker_svg("percent_badge")
    labelled = resolve_sticker_svg("percent_badge", label="-50%")
    assert default.count("<circle") > labelled.count("<circle")
    slot = re.search(r'<g data-slot="prop-label">(.*?)</g>', labelled, re.DOTALL).group(1)
    assert "<text" in slot and "<circle" not in slot and "<line" not in slot


def test_v2_thumbnail_mirror_clean_white(cfg, matrix):
    ep_base, scene = matrix["thumbnail_mirror"]
    ep_v1 = dataclasses.replace(ep_base, visual_preset="sticky_academy")
    ep_v2 = dataclasses.replace(ep_v1, visual_preset="sticky_academy_v2")
    assert is_media_clean_white_opening(ep_v2, scene, cfg)
    assert not is_media_clean_white_opening(ep_v1, scene, cfg)
    colors = _colors(cfg, ep_v2, scene)
    navy = colors["thumb_navy"]
    assert f"linear-gradient(90deg, {navy}" not in _build_base_plate_html(ep_v2, scene, cfg, colors)
    legacy = _build_base_plate_html(ep_v1, scene, cfg, _colors(cfg, ep_v1, scene))
    assert f"linear-gradient(90deg, {navy}" in legacy


def test_hygiene_rule_size_and_registration():
    rule = REPO / ".agents" / "rules" / "02_storyboard_visuals.md"
    text = rule.read_text(encoding="utf-8")
    assert rule.stat().st_size < 16 * 1024
    assert text.startswith("---\ntrigger: model_decision\n")
    assert "Visual Routing Canon" in text and "media_cards.py" in CORE_RENDERER_MODULES
    assert load_episode_script(EP012 / "script.json").episode_id == "ep012"


def test_media_spotlight_beats_match_rendered_html_and_auditor(cfg, matrix):
    from scripts.audit_visuals import compute_rendered_beat_offsets_sec
    from scripts.render.media_cards import compute_media_spotlight_beats

    ep, scene = matrix["sticky_v2_media_aisle_sign"]
    scene_12s = dataclasses.replace(scene, duration_sec=12.0)
    plan = compute_media_spotlight_beats(scene_12s, 12.0)
    assert len(plan["step_beats"]) >= 3
    audited = compute_rendered_beat_offsets_sec(ep, scene_12s, cfg)
    assert audited == sorted(set(round(t_ms / 1000.0, 4) for t_ms in plan["all_beats_ms"]))
    doc = build_media_spotlight_html(
        ep, scene_12s, cfg, _colors(cfg, ep, scene_12s), duration_sec=12.0, layer_offsets_sec=None
    )
    for dom_id, t_ms in plan["step_beats"]:
        assert f"document.getElementById('{dom_id}')" in doc
        assert f", ms, {t_ms:.1f}," in doc


def test_pose_swap_forwards_hair_style_and_accessory(cfg):
    from scripts.render.playwright_stage import _build_overlay_html

    ep = load_episode_script(EP012 / "script.json")
    s1 = ep.scenes[0]
    overlay_html = _build_overlay_html(ep, s1, cfg, resolve_palette_colors(ep, cfg))
    assert "identity-overlay" in overlay_html
    assert "ponytail" in overlay_html or 'fill="#5C3A21"' in overlay_html

