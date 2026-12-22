"""Unit tests for colored flat-vector props, offline contact_sheet.py, CLI wiring, and rule sync."""

from __future__ import annotations

import copy
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from scripts import cli as cli_mod
from scripts.core.config_loader import (
    find_repo_root,
    load_channel_config,
    load_episode_script,
    validate_against_schema,
)
from scripts.core.contracts import (
    IncrementalLayerEvent,
    Scene,
    SpeechNoteSpec,
)
from scripts.render.contact_sheet import (
    compute_representative_timestamp_ms,
    extract_scene_cards,
    generate_contact_sheet,
    parse_scene_selection,
)
from scripts.render.playwright_stage import (
    PROP_FACE_ANCHORS,
    VALID_PROPS,
    _load_prop_svg,
    _match_props_in_text,
)
from scripts.validate_build import check_engine_hygiene

EXISTING_PROPS = (
    "brain_bulb",
    "clock_timer",
    "coin_stack",
    "credit_card",
    "credit_statement",
    "iron_anchor",
    "magnifying_glass",
    "price_tag",
    "product_can",
    "scale_balance",
    "shopping_cart",
    "sign_board",
    "store_shelf",
    "subscription_box",
    "wallet",
    "warning_stamp",
)

NEW_MONEY_PSYCH_PROPS = (
    "banknote",
    "gold_coin",
    "brain_icon",
    "smartphone",
    "receipt",
    "storefront",
    "megaphone",
    "hourglass",
)

CORE_TEN_MONEY_PSYCH_PROPS = (
    "banknote",
    "wallet",
    "gold_coin",
    "credit_card",
    "brain_icon",
    "smartphone",
    "receipt",
    "storefront",
    "megaphone",
    "hourglass",
)

ALL_EXPECTED_PROPS = EXISTING_PROPS + NEW_MONEY_PSYCH_PROPS
_HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
_URL_RE = re.compile(r"https?://", re.IGNORECASE)


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def test_all_24_props_parse_flat_vector_color_and_registered() -> None:
    repo_root = find_repo_root()
    props_dir = repo_root / "assets" / "svg" / "props"
    schema_path = repo_root / "config" / "schemas" / "episode_script.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    schema_enum = set(schema["$defs"]["prop_id_enum"]["enum"])

    svg_files = {p.stem for p in props_dir.glob("*.svg")}
    assert svg_files == set(ALL_EXPECTED_PROPS)
    assert VALID_PROPS == set(ALL_EXPECTED_PROPS)
    assert set(ALL_EXPECTED_PROPS).issubset(schema_enum)

    # Confirm deduplicated $ref usage instead of inline enum copies
    scene_props = schema["properties"]["scenes"]["items"]["properties"]
    assert scene_props["prop_ids"]["items"] == {"$ref": "#/$defs/prop_id_enum"}
    assert scene_props["column_cards"]["properties"]["left"]["properties"]["prop_id"] == {
        "$ref": "#/$defs/prop_id_enum"
    }
    assert scene_props["column_cards"]["properties"]["right"]["properties"]["prop_id"] == {
        "$ref": "#/$defs/prop_id_enum"
    }
    assert scene_props["incremental_layers"]["items"]["properties"]["prop_id"] == {
        "$ref": "#/$defs/prop_id_enum"
    }

    for prop_id in ALL_EXPECTED_PROPS:
        svg_path = props_dir / f"{prop_id}.svg"
        text = svg_path.read_text(encoding="utf-8")
        root = ET.fromstring(text)
        assert _strip_ns(root.tag) == "svg"
        assert root.attrib.get("viewBox") == "0 0 240 240"
        assert root.attrib.get("class") == "sf-prop"
        assert root.attrib.get("data-prop") == prop_id

        fills: set[str] = set()
        outline_widths: list[float] = []
        for elem in root.iter():
            fill = elem.attrib.get("fill", "").strip()
            if _HEX_RE.fullmatch(fill):
                fills.add(fill.upper())
            stroke = elem.attrib.get("stroke", "").strip().upper()
            sw_raw = elem.attrib.get("stroke-width")
            if stroke == "#1A1A2E" and sw_raw is not None:
                outline_widths.append(float(sw_raw))

        assert "#1A1A2E" in {
            e.attrib.get("stroke", "").strip().upper() for e in root.iter()
        }, f"{prop_id}.svg missing #1A1A2E crisp dark outline"
        assert len(fills) >= 3, (
            f"{prop_id}.svg should use flat-vector multi-tone fills, got {fills}"
        )
        assert any(5.0 <= w <= 6.0 for w in outline_widths), (
            f"{prop_id}.svg missing primary stroke-width in [5, 6]: {outline_widths}"
        )


def test_ten_money_psych_props_have_zero_text_and_validate_in_schema() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    props_dir = repo_root / "assets" / "svg" / "props"
    schema_path = repo_root / "config" / "schemas" / "episode_script.schema.json"
    smoke_raw = json.loads(
        (repo_root / "episodes" / "_fixtures" / "smoke_ep000" / "script.json").read_text(
            encoding="utf-8"
        )
    )

    for prop_id in CORE_TEN_MONEY_PSYCH_PROPS:
        root = ET.fromstring((props_dir / f"{prop_id}.svg").read_text(encoding="utf-8"))
        text_nodes = [e for e in root.iter() if _strip_ns(e.tag) == "text"]
        assert text_nodes == [], f"{prop_id}.svg must contain zero <text> nodes"

    for prop_id in NEW_MONEY_PSYCH_PROPS:
        assert prop_id in PROP_FACE_ANCHORS
        inlined = _load_prop_svg(cfg, prop_id, face_overlay="happy")
        assert f'data-prop="{prop_id}"' in inlined
        assert 'data-face-overlay="happy"' in inlined
        mutated = copy.deepcopy(smoke_raw)
        mutated["scenes"][0]["prop_ids"] = [prop_id]
        mutated["scenes"][0]["incremental_layers"].append(
            {
                "offset_sec": 1.0,
                "layer_type": "icon",
                "description": f"Show {prop_id} icon",
                "prop_id": prop_id,
            }
        )
        errors = validate_against_schema(mutated, schema_path)
        assert not errors, f"Schema rejected new prop {prop_id}: {errors}"

    assert "banknote" in _match_props_in_text("Fresh dollar bill and banknote")
    assert "gold_coin" in _match_props_in_text("One gold coin shines")
    assert "brain_icon" in _match_props_in_text("Neural cortex brain icon")
    assert "smartphone" in _match_props_in_text("Checkout on smartphone app")
    assert "receipt" in _match_props_in_text("Long grocery receipt")
    assert "storefront" in _match_props_in_text("Retail shop storefront")
    assert "megaphone" in _match_props_in_text("Loud hype megaphone")
    assert "hourglass" in _match_props_in_text("Draining hourglass timer")


def test_legacy_labeled_props_preserve_slots_and_credit_statement_text() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    props_dir = repo_root / "assets" / "svg" / "props"

    for prop_id in ("price_tag", "sign_board"):
        raw = (props_dir / f"{prop_id}.svg").read_text(encoding="utf-8")
        root = ET.fromstring(raw)
        assert [e for e in root.iter() if _strip_ns(e.tag) == "text"] == []
        assert 'data-slot="prop-label"' in raw

    assert ">$0.79</text>" in _load_prop_svg(cfg, "price_tag", "$0.79")
    assert ">LIMIT 12</text>" in _load_prop_svg(cfg, "sign_board", "LIMIT 12")
    assert "MIN DUE" in (props_dir / "credit_statement.svg").read_text(encoding="utf-8")


def test_contact_sheet_helpers_timestamp_and_scene_selection() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)

    assert parse_scene_selection(None, 10) is None
    assert parse_scene_selection("1-3, 7, 9-10", 10) == {1, 2, 3, 7, 9, 10}
    with pytest.raises(ValueError):
        parse_scene_selection("abc", 10)
    with pytest.raises(ValueError):
        parse_scene_selection("5-2", 10)
    with pytest.raises(ValueError):
        parse_scene_selection("99", 5)

    scene_a = Scene(
        scene_number=1,
        block_role="hook",
        duration_sec=8.0,
        narration="Hook narration.",
        stage_spec="Stage spec.",
        characters_in_scene=("maya",),
        motion_tier="type_A",
        incremental_layers=(
            IncrementalLayerEvent(offset_sec=1.0, layer_type="kinetic_callout", description="A"),
            IncrementalLayerEvent(offset_sec=5.5, layer_type="prop_add", description="B"),
        ),
        kinetic_callouts=("HOOK CALLOUT",),
        silent_pause_after_sec=0.5,
        speech_notes=(SpeechNoteSpec(text="Careful!", offset_sec=6.2),),
    )
    assert compute_representative_timestamp_ms(scene_a, cfg, "start") == 0.0
    assert compute_representative_timestamp_ms(scene_a, cfg, "mid") == 4000.0
    assert compute_representative_timestamp_ms(scene_a, cfg, "peak") == 7360.0

    scene_c = Scene(
        scene_number=2,
        block_role="value_beat_1",
        duration_sec=6.0,
        narration="Chart narration.",
        stage_spec="Chart.",
        characters_in_scene=("maya",),
        motion_tier="type_C",
        incremental_layers=(),
        kinetic_callouts=(),
        silent_pause_after_sec=0.0,
    )
    assert compute_representative_timestamp_ms(scene_c, cfg, "peak") == 5520.0

    scene_flash = Scene(
        scene_number=3,
        block_role="value_beat_2",
        duration_sec=4.0,
        narration="Flash narration.",
        stage_spec="Flash.",
        characters_in_scene=("maya",),
        motion_tier="static_layered",
        layout_template="rapid_word_flash",
        flash_words=("ONE", "TWO", "THREE"),
        incremental_layers=(),
        kinetic_callouts=(),
        silent_pause_after_sec=0.0,
    )
    assert compute_representative_timestamp_ms(scene_flash, cfg, "peak") >= 3500.0


def test_contact_sheet_dry_run_html_assembly_and_cli_wiring(tmp_path: Path, capsys) -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    ep12_path = repo_root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json"
    ep12 = load_episode_script(ep12_path, repo_root=repo_root)

    # Verify cumulative timing is preserved across the full episode when sliced
    sliced_cards = extract_scene_cards(ep12, cfg, scene_numbers={2, 3}, thumb_width=480)
    assert [c.scene_number for c in sliced_cards] == [2, 3]
    expected_s2_start = ep12.scenes[0].duration_sec + ep12.scenes[0].silent_pause_after_sec
    assert abs(sliced_cards[0].cumulative_start_sec - expected_s2_start) < 0.05

    smoke_ep = repo_root / "episodes" / "_fixtures" / "smoke_ep000"
    out_html = tmp_path / "preview" / "contact_sheet.html"
    summary = generate_contact_sheet(smoke_ep, out_html, cfg, dry_run=True)
    assert summary["dry_run"] is True
    assert summary["scene_count"] == 3
    assert summary["thumb_width"] == 480
    assert summary["thumb_height"] == 270
    assert out_html.is_file()

    doc = out_html.read_text(encoding="utf-8")
    assert _URL_RE.search(doc) is None, "contact_sheet.html must be 100% offline"
    for marker in (
        'id="layout-filter-bar"',
        'data-filter-layout="all"',
        'data-filter-layout="thumbnail_mirror"',
        'id="contact-grid"',
        'id="lightbox"',
        'id="lb-close"',
        'id="lb-prev"',
        'id="lb-next"',
        "data:image/svg+xml;base64,",
        "S01",
        "S02",
        "S03",
        "thumbnail_mirror",
        "opening_dilemma",
        "4.0s",
        "MINIMUM TRAP",
        "That tiny minimum payment box quietly multiplies your total credit card bill.",
        "openLightbox",
        "applyFilters",
    ):
        assert marker in doc, f"Missing expected marker {marker!r} in contact_sheet.html"

    # CLI parser accepts BOTH subcommand and root --contact-sheet flag
    sub_args = cli_mod.build_parser().parse_args(
        ["contact-sheet", "--episode", str(smoke_ep), "--out", str(out_html), "--dry-run"]
    )
    assert sub_args.subcommand == "contact-sheet"
    assert sub_args.dry_run is True

    flag_dir = tmp_path / "flag_out"
    flag_args = cli_mod.build_parser().parse_args(
        ["--contact-sheet", "--episode", str(smoke_ep), "--out-dir", str(flag_dir), "--dry-run"]
    )
    assert flag_args.contact_sheet is True
    assert flag_args.dry_run is True

    cli_out = tmp_path / "cli_sheet.html"
    rc = cli_mod.main(
        [
            "contact-sheet",
            "--episode",
            str(ep12_path),
            "--out",
            str(cli_out),
            "--scenes",
            "1-3",
            "--dry-run",
        ]
    )
    assert rc == 0
    cli_payload = json.loads(capsys.readouterr().out)
    assert cli_payload["scene_count"] == 3
    assert cli_payload["total_episode_scenes"] == len(ep12.scenes)
    assert cli_out.is_file()


def test_storyboard_rule_size_frontmatter_and_engine_hygiene() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    rule_path = repo_root / ".agents" / "rules" / "02_storyboard_visuals.md"
    raw = rule_path.read_text(encoding="utf-8")
    byte_size = rule_path.stat().st_size

    assert byte_size < 12 * 1024, f"02_storyboard_visuals.md is {byte_size} bytes (>= 12 KB)"
    assert byte_size < 16 * 1024
    assert raw.startswith("---\n")
    frontmatter, body = raw[4:].split("\n---\n", 1)
    assert "trigger: model_decision" in frontmatter
    assert "description:" in frontmatter
    assert "alwaysOn" not in frontmatter and "modelDecision" not in frontmatter

    for term in (
        "sticky_academy",
        "bobble",
        "face_overlay",
        "speech_note",
        "rapid_word_flash",
        "quantity_grid",
        "evidence_card",
        "chalkboard_stage",
        "numbered_list_stage",
        "split_divider_stage",
        "flow_diagram_stage",
        "hub_spoke_stage",
        "equation_stage",
        "contact-sheet",
        "assets/svg/props/",
    ):
        assert term in body, f"02_storyboard_visuals.md missing PR A/B/C term {term!r}"

    hygiene = check_engine_hygiene(repo_root, cfg)
    assert not hygiene, [v.format() for v in hygiene]
