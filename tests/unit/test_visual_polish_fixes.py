"""Unit tests for the 6 Sticky Academy visual polish fixes (fonts, flash, stage, notes, bobble)."""

from __future__ import annotations

import copy
import dataclasses
import json
import re

from scripts.audit_visuals import audit_episode_visuals
from scripts.core.config_loader import (
    find_repo_root,
    load_channel_config,
    load_episode_script,
    load_visual_invariants,
)
from scripts.core.contracts import EpisodeScript, IncrementalLayerEvent, Scene, SpeechNoteSpec
from scripts.render.contact_sheet import build_contact_sheet_html, extract_scene_cards
from scripts.render.playwright_stage import (
    VALID_POSES,
    _build_base_plate_html,
    _build_impact_text_html,
    _build_overlay_html,
    _build_rapid_word_flash_html,
    _build_section_card_html,
    _build_thumbnail_html,
    _build_type_c_html,
    _build_type_d_html,
    _resolve_rapid_word_flash_beats,
    _resolve_speech_note_color,
    compute_speech_note_rect,
    compute_stage_slots,
    resolve_palette_colors,
)
from scripts.render.sticky_layouts import build_sticky_layout_html
from scripts.validate_build import check_engine_hygiene

_STROKE_WIDTH_RE = re.compile(r'stroke-width="([0-9.]+)"')


def _load_ep12_and_cfg():
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    ep = load_episode_script(
        repo_root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json",
        repo_root=repo_root,
    )
    colors = resolve_palette_colors(ep, cfg)
    return repo_root, cfg, ep, colors


def test_bundled_fredoka_fonts_and_zero_html_escape_or_serif_fallback() -> None:
    repo_root, cfg, ep, colors = _load_ep12_and_cfg()
    fonts_dir = repo_root / "assets" / "fonts"
    for fname in ("Fredoka-SemiBold.woff2", "Fredoka-Bold.woff2"):
        fp = fonts_dir / fname
        assert fp.is_file(), f"Missing bundled font {fp}"
        raw = fp.read_bytes()
        assert raw[:4] == b"wOF2"
        assert len(raw) > 10_000
    assert (fonts_dir / "OFL.txt").is_file()

    assert cfg.visual_style.typography.rounded_font.endswith(
        '"Inter", "DejaVu Sans", "Liberation Sans", sans-serif'
    )
    assert cfg.visual_style.typography.primary_font.endswith("sans-serif")

    s1 = ep.scenes[0]
    s3 = ep.scenes[2]  # impact_text
    s5 = ep.scenes[4]  # rapid_word_flash
    s10 = ep.scenes[9]  # equation_stage (sticky layout)
    s11 = ep.scenes[10]  # section_card
    s15 = next(s for s in ep.scenes if s.motion_tier == "type_C")
    type_d_scene = next(
        (s for s in ep.scenes if s.motion_tier == "type_D"),
        Scene(
            scene_number=99,
            block_role="value_beat_2",
            duration_sec=5.0,
            narration="Type D narration.",
            stage_spec="Type D stage.",
            characters_in_scene=("maya",),
            motion_tier="type_D",
            incremental_layers=(),
            kinetic_callouts=("INTUITION", "MECHANISM"),
            silent_pause_after_sec=0.0,
        ),
    )

    cards = extract_scene_cards(ep, cfg, scene_numbers={1, 2, 5})
    docs = {
        "base_plate": _build_base_plate_html(ep, s1, cfg, colors),
        "overlay": _build_overlay_html(ep, s1, cfg, colors),
        "impact_text": _build_impact_text_html(ep, s3, cfg, colors),
        "rapid_word_flash": _build_rapid_word_flash_html(ep, s5, cfg, colors, duration_sec=7.0),
        "section_card": _build_section_card_html(ep, s11, cfg, colors),
        "sticky_layout": build_sticky_layout_html(ep, s10, cfg, colors),
        "type_c": _build_type_c_html(s15, cfg, colors, episode=ep),
        "type_d": _build_type_d_html(type_d_scene, cfg, colors),
        "thumbnail": _build_thumbnail_html(ep, ep.packaging.variants[0], cfg, colors),
        "contact_sheet": build_contact_sheet_html(ep, cards, cfg, dry_run=True),
    }

    for name, doc in docs.items():
        assert "@font-face" in doc, f"{name} missing @font-face"
        assert 'font-family: "Fredoka";' in doc, f"{name} missing Fredoka @font-face"
        assert "data:font/woff2;base64," in doc, f"{name} missing offline woff2 URI"
        style_blocks = re.findall(r"<style[^>]*>(.*?)</style>", doc, re.DOTALL | re.IGNORECASE)
        assert style_blocks, f"{name} missing <style> block"
        for css in style_blocks:
            assert "&#x27;" not in css, f"{name} contains HTML-escaped quote in CSS"
            for match in re.finditer(r"font-family:\s*([^;}\n]+)", css):
                fam = match.group(1).strip()
                if fam == "inherit" or fam == '"Fredoka"':
                    continue
                assert "sans-serif" in fam.lower(), (
                    f"{name} font-family lacks sans-serif: {fam!r}"
                )
                assert not re.search(r"\bserif\b", re.sub(r"sans-serif", "", fam.lower())), (
                    f"{name} font-family allows serif fallback: {fam!r}"
                )


def test_rapid_word_flash_scales_to_actual_7s_duration_with_focal_highlight() -> None:
    _, cfg, ep, colors = _load_ep12_and_cfg()
    s5 = dataclasses.replace(
        ep.scenes[4],
        layout_template="rapid_word_flash",
        duration_sec=12.0,
        flash_words=("SOUP AISLE", "BRIGHT SIGN", "LIMIT 12", "PER CUSTOMER"),
    )
    assert s5.layout_template == "rapid_word_flash"
    assert s5.duration_sec == 12.0
    assert list(s5.flash_words) == ["SOUP AISLE", "BRIGHT SIGN", "LIMIT 12", "PER CUSTOMER"]

    beats_7s = _resolve_rapid_word_flash_beats(s5, duration_sec=7.0)
    assert len(beats_7s) == 4
    assert [b["text"] for b in beats_7s] == [
        "SOUP AISLE",
        "BRIGHT SIGN",
        "LIMIT 12",
        "PER CUSTOMER",
    ]
    assert [b["offset_ms"] for b in beats_7s] == [0.0, 1750.0, 3500.0, 5250.0]
    assert all(b["offset_ms"] < 7000.0 for b in beats_7s)
    assert [b["is_focal"] for b in beats_7s] == [False, False, True, False]

    flash_html = _build_rapid_word_flash_html(ep, s5, cfg, colors, duration_sec=7.0)
    assert "font-size: 124px;" in flash_html
    assert "opacity: 1;" in flash_html
    assert "0.94 + 0.06 * ease" in flash_html
    assert ".rapid-flash-word.is-focal" in flash_html
    assert "background: var(--thumb-yellow);" in flash_html
    assert 'data-focal="false"' in flash_html
    assert '"offset_ms": 5250.0' in flash_html
    assert '"is_focal": true' in flash_html

    # Equal-length incremental_layers also scale cleanly to shorter duration
    equal_scene = Scene(
        scene_number=9,
        block_role="value_beat_1",
        duration_sec=12.0,
        narration="Test.",
        stage_spec="Test.",
        characters_in_scene=("maya",),
        motion_tier="static_layered",
        layout_template="rapid_word_flash",
        flash_words=("FIRST", "SECOND", "THIRD"),
        incremental_layers=(
            IncrementalLayerEvent(offset_sec=0.0, layer_type="kinetic_callout", description="A"),
            IncrementalLayerEvent(offset_sec=5.0, layer_type="kinetic_callout", description="B"),
            IncrementalLayerEvent(offset_sec=10.0, layer_type="kinetic_callout", description="C"),
        ),
        kinetic_callouts=("FIRST",),
        silent_pause_after_sec=0.0,
    )
    scaled_beats = _resolve_rapid_word_flash_beats(equal_scene, duration_sec=6.0)
    assert all(b["offset_ms"] <= 5650.0 for b in scaled_beats)
    assert any(b["is_focal"] for b in scaled_beats)


def test_clean_white_suppresses_legacy_type_b_prop_border_box() -> None:
    _, cfg, ep, colors = _load_ep12_and_cfg()
    legacy_ep = dataclasses.replace(ep, visual_preset="sticky_academy")
    s2 = dataclasses.replace(ep.scenes[1], layout_template="spotlight_card")
    assert s2.motion_tier == "type_B"
    assert s2.canvas_style == "clean_white"

    s2_html = _build_base_plate_html(legacy_ep, s2, cfg, colors)
    card_block = re.search(r"\.prop-stage-card\s*\{([^}]+)\}", s2_html)
    assert card_block is not None
    card_css = card_block.group(1)
    assert "background: transparent;" in card_css
    assert "border: none;" in card_css
    assert "box-shadow: none;" in card_css
    assert 'class="focal-halo"' in s2_html

    # Classic paper spotlight_card keeps its framed border box
    paper_s2 = copy.deepcopy(s2)
    object.__setattr__(paper_s2, "canvas_style", "paper")
    paper_html = _build_base_plate_html(legacy_ep, paper_s2, cfg, colors)
    paper_card = re.search(r"\.prop-stage-card\s*\{([^}]+)\}", paper_html)
    assert paper_card is not None
    assert "border:" in paper_card.group(1)
    assert "border: none;" not in paper_card.group(1)


def test_duplicate_micro_emotion_stamp_guard_and_ep12_s02_fix() -> None:
    repo_root, cfg, ep, _ = _load_ep12_and_cfg()
    inv = load_visual_invariants(repo_root=repo_root)

    # ep012 S02 has no sweat_drop stamp and passes audit cleanly
    s2 = ep.scenes[1]
    assert not any(
        ev.layer_type == "stamp" and ev.stamp_id == "sweat_drop" for ev in s2.incremental_layers
    )
    assert audit_episode_visuals(ep, cfg, inv) == []

    ep12_raw = json.loads(
        (repo_root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json").read_text(
            encoding="utf-8"
        )
    )
    for token in ("sweat_drop", "tear"):
        bad = copy.deepcopy(ep12_raw)
        bad["scenes"][1]["character_micro_emotions"] = [token]
        bad["scenes"][1]["incremental_layers"].append(
            {
                "offset_sec": 3.0,
                "layer_type": "stamp",
                "description": f"Redundant {token} stamp",
                "stamp_id": token,
                "target_slot": "character",
            }
        )
        violations = audit_episode_visuals(EpisodeScript.from_dict(bad), cfg, inv)
        dup_hits = [v for v in violations if v.code == "VIS-DUP-MICRO-STAMP"]
        assert dup_hits and token in dup_hits[0].message


def test_speech_note_typography_colors_and_tighter_placement() -> None:
    _, cfg, ep, colors = _load_ep12_and_cfg()
    tokens = cfg.visual_style.palette_tokens
    assert colors["speech_note_ink"] == tokens["speech_note_ink"] == "#111827"
    assert colors["speech_note_warning"] == tokens["speech_note_warning"] == "#DC2626"
    assert colors["speech_note_positive"] == tokens["speech_note_positive"] == "#047857"

    s1 = ep.scenes[0]
    s2 = ep.scenes[1]
    s4 = ep.scenes[3]
    ov_s1 = _build_overlay_html(ep, s1, cfg, colors)
    ov_s2 = _build_overlay_html(ep, s2, cfg, colors)
    ov_s4 = _build_overlay_html(ep, s4, cfg, colors)

    for ov in (ov_s1, ov_s2, ov_s4):
        assert "font-size: 34px;" in ov
        assert "font-weight: 700;" in ov
        assert "rotate(-2.5deg)" in ov
        assert "refitOverlayText();" in ov
        assert "document.fonts.ready.then(refitOverlayText);" in ov

    assert f"color: {colors['speech_note_ink']};" in ov_s1
    ep_v1 = dataclasses.replace(ep, visual_preset="sticky_academy")
    ov_s1_v1 = _build_overlay_html(ep_v1, s1, cfg, colors)
    assert f"color: {colors['thumb_white']};" in ov_s1_v1
    assert f"color: {colors['speech_note_warning']};" in ov_s2
    assert f"color: {colors['speech_note_positive']};" in ov_s4

    # Color resolver helper checks light vs dark
    light_rect = {"x": 1200, "y": 100, "w": 300, "h": 100}
    dark_rect = {"x": 100, "y": 100, "w": 300, "h": 100}
    assert _resolve_speech_note_color("ink", False, False, light_rect, cfg.width, colors) == (
        "#111827"
    )
    assert _resolve_speech_note_color("ink", False, True, dark_rect, cfg.width, colors) == (
        colors["thumb_white"]
    )

    slots = compute_stage_slots(cfg.width, cfg.height, "standard")
    sl = cfg.visual_style.stage_layout
    safe_x = int(round(cfg.width * sl.safe_margin_pct / 100.0))
    safe_y = int(round(cfg.height * sl.safe_margin_pct / 100.0))
    n_rect = compute_speech_note_rect(cfg.width, cfg.height, slots, "character", safe_x, safe_y)
    char = slots["character"]
    head_top_y = char["y"] + int(round(char["h"] * 0.08))
    assert n_rect["y"] + n_rect["h"] <= head_top_y
    assert head_top_y - (n_rect["y"] + n_rect["h"]) <= 12

    # Ensure SpeechNoteSpec remains constructible and rendered cleanly
    _ = SpeechNoteSpec(text="Test note", target_slot="character", offset_sec=0.5, tone="warning")


def test_bobble_hands_standardized_and_dark_panel_contrast() -> None:
    repo_root, cfg, ep, colors = _load_ep12_and_cfg()
    bobble_dir = repo_root / "assets" / "svg" / "characters" / "bobble"

    head_svg = (bobble_dir / "heads" / "round_base.svg").read_text(encoding="utf-8")
    assert 'class="bobble-head-rim"' in head_svg
    assert 'class="bobble-head-shell"' in head_svg
    assert "var(--bobble-dark-rim, transparent)" in head_svg
    assert "var(--bobble-head-stroke" in head_svg
    head_widths = [float(w) for w in _STROKE_WIDTH_RE.findall(head_svg)]
    assert head_widths and all(7.0 <= w <= 8.0 for w in head_widths)

    for pose in sorted(VALID_POSES):
        body_svg = (bobble_dir / "bodies" / f"{pose}.svg").read_text(encoding="utf-8")
        assert 'fill="var(--white)"' not in body_svg, f"{pose}.svg still has hollow white hand"
        assert 'r="9.5" fill="var(--figure-line, var(--ink))"' in body_svg
        widths = [float(w) for w in _STROKE_WIDTH_RE.findall(body_svg)]
        assert widths and all(7.0 <= w <= 8.0 for w in widths)

    # head_scratch left arm is drawn after head slot
    hs_svg = (bobble_dir / "bodies" / "head_scratch.svg").read_text(encoding="utf-8")
    assert hs_svg.index('data-slot="head"') < hs_svg.index('cx="104" cy="98"')

    # Legacy bobble thumbnail_mirror left navy panel enables dark-panel head/neck contrast
    legacy_ep = dataclasses.replace(ep, visual_preset="sticky_academy")
    s1_bobble = dataclasses.replace(
        ep.scenes[0], character_style="bobble", character_pose="bracing_pull", character_cast=()
    )
    s1_base = _build_base_plate_html(legacy_ep, s1_bobble, cfg, colors)
    assert re.search(r'<div class="char-stage[^"]*"[^>]*data-on-dark="true"', s1_base) is not None
    assert "--bobble-dark-rim: var(--white);" in s1_base
    assert "--bobble-head-stroke: var(--ink);" in s1_base
    assert 'fill="var(--figure-line)"' in s1_base

    # Light-panel S04 must not enable data-on-dark on its char-stage element
    s4_bobble = dataclasses.replace(
        ep.scenes[3],
        layout_template="character_prop_stage",
        layout_payload=None,
        character_style="bobble",
        character_cast=(),
    )
    s4_base = _build_base_plate_html(legacy_ep, s4_bobble, cfg, colors)
    assert re.search(r'<div class="char-stage[^"]*"[^>]*data-on-dark="true"', s4_base) is None

    # Engine hygiene check confirms zero hardcoded hexes / resolutions / fps in scripts/
    hygiene = check_engine_hygiene(repo_root, cfg)
    assert not hygiene, [v.format() for v in hygiene]
