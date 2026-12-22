"""Pure-Python unit tests for PR 3B sticker catalog, sticker_library, and static pill_bobble."""

from __future__ import annotations

import copy
import dataclasses
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from scripts.audit_dom import build_synthetic_matrix
from scripts.audit_visuals import audit_episode_visuals_with_warnings
from scripts.core.config_loader import (
    find_repo_root,
    load_channel_config,
    load_episode_script,
    load_visual_invariants,
)
from scripts.core.contracts import (
    IncrementalLayerEvent,
    SpeechNoteSpec,
    WordByWordTitleSpec,
)
from scripts.render.playwright_stage import (
    VALID_PROPS,
    _build_base_plate_html,
    _build_overlay_html,
    resolve_palette_colors,
)
from scripts.render.scene_cache import CORE_RENDERER_MODULES, collect_scene_asset_paths
from scripts.render.sticker_library import (
    list_pill_bobble_poses,
    list_sticker_ids,
    load_sticker_catalog,
    resolve_pill_bobble_pose_svg,
    resolve_sticker_svg,
)
from scripts.render.theme_and_assets import (
    ALL_VALID_POSES,
    VALID_CHARACTER_STYLES,
    VALID_PILL_BOBBLE_POSES,
    VALID_POSES,
)

_HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
_EXTERNAL_URL_RE = re.compile(r"(?:https?://|data\s*:\s*image/)", re.IGNORECASE)


def _has_external_url(text: str) -> bool:
    cleaned = (
        text.replace('xmlns="http://www.w3.org/2000/svg"', "")
        .replace('xmlns:xlink="http://www.w3.org/1999/xlink"', "")
    )
    return bool(_EXTERNAL_URL_RE.search(cleaned))

_EXPECTED_NEW_STICKERS = (
    "soup_can_stack",
    "aisle_shelf",
    "piggy_bank",
    "calendar_card",
    "bank_building",
    "scales_compare",
    "smartphone_app",
    "lightbulb_idea",
    "checklist_pad",
    "warning_triangle",
    "percent_badge",
    "house_home",
    "brain_gear",
    "grocery_basket",
    "chart_bars_up",
    "badge_limit_sign",
)
_EXPECTED_LABEL_STICKERS = (
    "sign_board",
    "price_tag",
    "calendar_card",
    "percent_badge",
    "badge_limit_sign",
)
_EXPECTED_PILL_BOBBLE_POSES = (
    "thinking",
    "happy_wave",
    "shocked",
    "crying_oops",
    "sweating_nervous",
    "facepalm",
    "shrug_confused",
    "pointing_explain",
    "teacher_board",
    "holding_cart",
    "confident_arms_crossed",
    "dizzy_overwhelmed",
)


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def test_catalog_integrity_indexes_24_legacy_and_16_new_stickers() -> None:
    root = find_repo_root()
    catalog_path = root / "assets" / "stickers" / "catalog.json"
    assert catalog_path.is_file()
    assert catalog_path.stat().st_size < 16_384

    raw = json.loads(catalog_path.read_text(encoding="utf-8"))
    assert raw["schema_version"] == "1.0.0"

    catalog = load_sticker_catalog(repo_root=root)
    assert len(catalog) == 40
    assert len(set(catalog.keys())) == 40
    paths = [entry.path for entry in catalog.values()]
    assert len(paths) == len(set(paths))

    legacy_props = {p.stem for p in (root / "assets" / "svg" / "props").glob("*.svg")}
    assert len(legacy_props) == 24
    assert VALID_PROPS == legacy_props
    for pid in legacy_props:
        assert catalog[pid].path == f"assets/svg/props/{pid}.svg"

    new_stickers = {p.stem for p in (root / "assets" / "stickers" / "svg").glob("*.svg")}
    assert new_stickers == set(_EXPECTED_NEW_STICKERS)
    for sid in _EXPECTED_NEW_STICKERS:
        assert catalog[sid].path == f"assets/stickers/svg/{sid}.svg"

    schema = json.loads(
        (root / "config" / "schemas" / "episode_script.schema.json").read_text(encoding="utf-8")
    )
    prop_enum = set(schema["$defs"]["prop_id_enum"]["enum"])
    for sid, entry in catalog.items():
        assert (root / entry.path).is_file(), f"Missing sticker file for {sid}: {entry.path}"
        assert sid in prop_enum, f"Sticker {sid} missing from prop_id_enum"
        assert entry.view_box == "0 0 240 240"
        assert entry.license == "repo-original-cc0"
        assert entry.has_label_slot == (sid in _EXPECTED_LABEL_STICKERS)


def test_new_sticker_svgs_hygiene_and_label_injection() -> None:
    root = find_repo_root()
    for sid in _EXPECTED_NEW_STICKERS:
        svg_path = root / "assets" / "stickers" / "svg" / f"{sid}.svg"
        text = svg_path.read_text(encoding="utf-8")
        assert not _has_external_url(text), f"External URL found in {sid}.svg"
        elem = ET.fromstring(text)
        assert _strip_ns(elem.tag) == "svg"
        assert elem.attrib.get("viewBox") == "0 0 240 240"
        tags = {_strip_ns(e.tag) for e in elem.iter()}
        assert "image" not in tags
        assert "script" not in tags
        assert "text" not in tags

        fills = {
            e.attrib.get("fill", "").strip().upper()
            for e in elem.iter()
            if _HEX_RE.fullmatch(e.attrib.get("fill", "").strip())
        }
        assert len(fills) >= 3, f"{sid}.svg needs >= 3 flat-vector fills, got {fills}"
        assert "#1A1A2E" in {e.attrib.get("stroke", "").strip().upper() for e in elem.iter()}

    labeled = resolve_sticker_svg("badge_limit_sign", label="limit <12>", repo_root=root)
    assert "LIMIT &lt;12&gt;" in labeled
    assert 'fill="var(--ink)"' in labeled
    ET.fromstring(labeled)


def test_pill_bobble_pose_svgs_and_brow_cap() -> None:
    root = find_repo_root()
    poses = list_pill_bobble_poses(repo_root=root)
    assert set(poses) == set(_EXPECTED_PILL_BOBBLE_POSES)
    assert VALID_PILL_BOBBLE_POSES == set(_EXPECTED_PILL_BOBBLE_POSES)
    assert len(VALID_POSES) == 7
    assert ALL_VALID_POSES == (VALID_POSES | VALID_PILL_BOBBLE_POSES)
    assert "pill_bobble" in VALID_CHARACTER_STYLES

    for pose_id in _EXPECTED_PILL_BOBBLE_POSES:
        svg_path = root / "assets" / "svg" / "characters" / "pill_bobble" / f"{pose_id}.svg"
        text = svg_path.read_text(encoding="utf-8")
        assert "data-bobble-microlife" not in text
        assert not _has_external_url(text)
        assert "var(--shirt-color" in text
        assert "var(--skin-color" in text
        elem = ET.fromstring(text)
        assert _strip_ns(elem.tag) == "svg"
        assert elem.attrib.get("viewBox") == "0 0 320 460"
        assert elem.attrib.get("data-character-style") == "pill_bobble"
        assert elem.attrib.get("data-pose") == pose_id
        tags = {_strip_ns(e.tag) for e in elem.iter()}
        assert "image" not in tags
        assert "script" not in tags
        assert "text" not in tags
        heads = [e for e in elem.iter() if e.attrib.get("data-bobble-head") == "pill_bobble"]
        assert len(heads) == 1
        brow_groups = [e for e in heads[0].iter() if e.attrib.get("class") == "bobble-brows"]
        assert len(brow_groups) == 1
        brow_paths = [e for e in brow_groups[0].iter() if _strip_ns(e.tag) == "path"]
        assert len(brow_paths) <= 2


def test_sticker_library_loader_and_css_safety() -> None:
    root = find_repo_root()
    assert len(list_sticker_ids(repo_root=root)) == 40
    with pytest.raises(KeyError):
        resolve_sticker_svg("nonexistent_sticker", repo_root=root)
    fb_sticker = resolve_sticker_svg(
        "nonexistent_sticker", fallback_id="soup_can_stack", repo_root=root
    )
    assert 'data-sticker="soup_can_stack"' in fb_sticker

    with pytest.raises(KeyError):
        resolve_pill_bobble_pose_svg("nonexistent_pose", repo_root=root)
    fb_pose = resolve_pill_bobble_pose_svg(
        "nonexistent_pose", fallback_pose="thinking", repo_root=root
    )
    assert 'data-pose="thinking"' in fb_pose

    hex_svg = resolve_pill_bobble_pose_svg("thinking", shirt_color="#10B981", repo_root=root)
    assert '--shirt-color: #10B981;' in hex_svg
    tok_svg = resolve_pill_bobble_pose_svg("thinking", shirt_color="coral", repo_root=root)
    assert "--shirt-color: var(--bobble-shirt-coral, var(--coral));" in tok_svg
    with pytest.raises(ValueError):
        resolve_pill_bobble_pose_svg(
            "thinking", shirt_color="#10B981; background:url(x)", repo_root=root
        )


def test_sticky_v2_pill_bobble_end_to_end_schema_audit_cache_and_html(tmp_path: Path) -> None:
    root = find_repo_root()
    cfg = load_channel_config(repo_root=root)
    inv = load_visual_invariants(repo_root=root)
    ep12 = load_episode_script(
        root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json",
        repo_root=root,
    )
    assert "sticker_library.py" in CORE_RENDERER_MODULES

    raw = json.loads(
        (root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json").read_text(
            encoding="utf-8"
        )
    )
    mut = copy.deepcopy(raw)
    mut["visual_preset"] = "sticky_academy_v2"
    sc_raw = mut["scenes"][3]
    sc_raw["character_style"] = "pill_bobble"
    sc_raw["character_pose"] = "thinking"
    sc_raw["prop_ids"] = ["soup_can_stack"]
    sc_raw.pop("canvas_style", None)
    sc_raw.pop("font_style", None)
    sc_raw.pop("stage_chrome", None)
    sc_raw.pop("enable_microlife", None)
    sc_raw["incremental_layers"] = [
        {
            "offset_sec": 0.8,
            "exit_offset_sec": 3.0,
            "layer_type": "prop_add",
            "description": "Show limit placard",
            "prop_id": "badge_limit_sign",
            "label": "LIMIT 12",
        },
        {
            "offset_sec": 3.2,
            "exit_offset_sec": 5.0,
            "layer_type": "pose_expression_change",
            "description": "Swap to shocked",
            "target_pose": "shocked",
            "target_expression": "shocked",
        },
    ]
    ep_file = tmp_path / "script.json"
    ep_file.write_text(json.dumps(mut), encoding="utf-8")
    loaded = load_episode_script(ep_file, repo_root=root)
    assert loaded.scenes[3].character_style == "pill_bobble"
    assert loaded.scenes[3].character_pose == "thinking"

    v2_ep = dataclasses.replace(ep12, visual_preset="sticky_academy_v2")
    sc = dataclasses.replace(
        ep12.scenes[3],
        duration_sec=6.0,
        layout_template="character_prop_stage",
        character_style="pill_bobble",
        character_pose="thinking",
        character_expression="curious",
        prop_ids=("soup_can_stack",),
        canvas_style=None,
        font_style=None,
        stage_chrome=None,
        enable_microlife=None,
        word_by_word_title=WordByWordTitleSpec(text="Limit Cue", start_offset_sec=0.2),
        speech_notes=(SpeechNoteSpec(text="Why twelve?", offset_sec=0.5, exit_offset_sec=2.8),),
        incremental_layers=(
            IncrementalLayerEvent(
                offset_sec=0.8,
                exit_offset_sec=3.0,
                layer_type="prop_add",
                description="Limit sign",
                prop_id="badge_limit_sign",
                label="LIMIT 12",
            ),
            IncrementalLayerEvent(
                offset_sec=3.2,
                exit_offset_sec=5.0,
                layer_type="pose_expression_change",
                description="Swap pose",
                target_pose="shocked",
                target_expression="shocked",
            ),
        ),
    )
    single_ep = dataclasses.replace(v2_ep, scenes=(sc,), is_smoke_fixture=True)
    violations, _ = audit_episode_visuals_with_warnings(single_ep, cfg, inv)
    assert violations == [], [v.format() for v in violations]

    missing_sc = dataclasses.replace(sc, character_pose="does_not_exist")
    miss_ep = dataclasses.replace(single_ep, scenes=(missing_sc,))
    miss_viols, _ = audit_episode_visuals_with_warnings(miss_ep, cfg, inv)
    assert any(v.code == "VIS-MISSING-SVG" for v in miss_viols)

    cached_paths = {
        p.relative_to(root).as_posix() for p in collect_scene_asset_paths(single_ep, sc, cfg)
    }
    assert "assets/stickers/catalog.json" in cached_paths
    assert "assets/stickers/svg/soup_can_stack.svg" in cached_paths
    assert "assets/stickers/svg/badge_limit_sign.svg" in cached_paths
    assert "assets/svg/characters/pill_bobble/thinking.svg" in cached_paths
    assert "assets/svg/characters/pill_bobble/shocked.svg" in cached_paths

    colors = resolve_palette_colors(single_ep, cfg)
    sc = dataclasses.replace(sc, character_cast=())
    base_html = _build_base_plate_html(single_ep, sc, cfg, colors)
    ov_html = _build_overlay_html(single_ep, sc, cfg, colors)
    assert 'data-character-style="pill_bobble"' in base_html
    assert 'data-pose="thinking"' in base_html
    assert 'data-sticker="soup_can_stack"' in base_html
    assert 'data-sticker="badge_limit_sign"' in ov_html
    assert "LIMIT 12" in ov_html
    assert 'data-pose="shocked"' in ov_html
    assert "data-bobble-microlife" not in base_html
    assert "data-bobble-microlife" not in ov_html
    for hidden_chrome in ("stage-ground", "prop-stage-card", "focal-halo", "callout-banner"):
        assert hidden_chrome not in base_html
        assert hidden_chrome not in ov_html

    matrix_labels = {label for label, _, _ in build_synthetic_matrix(cfg)}
    assert "sticky_v2_pill_bobble_stickers" in matrix_labels
