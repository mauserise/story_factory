"""Unit tests for bobble character kit, face overlays, stamps, speech_note, and rapid flash."""

from __future__ import annotations

import copy
import dataclasses
import json
import re

from scripts.audit_visuals import audit_episode_visuals, rects_overlap_area
from scripts.core.config_loader import (
    find_repo_root,
    load_channel_config,
    load_episode_script,
    load_visual_invariants,
    validate_against_schema,
)
from scripts.core.contracts import (
    CharacterCastMember,
    EpisodeScript,
    IncrementalLayerEvent,
    Scene,
    SpeechNoteSpec,
)
from scripts.render.playwright_stage import (
    STAGE_LAYOUT_VARIANTS,
    VALID_FACE_OVERLAYS,
    VALID_MICRO_EMOTIONS,
    VALID_NOTE_SLOTS,
    VALID_POSES,
    VALID_STAMPS,
    _build_base_plate_html,
    _build_bobble_character_svg,
    _build_overlay_html,
    _build_rapid_word_flash_html,
    _is_multi_character_scene,
    _load_face_overlay_svg,
    _load_prop_svg,
    _load_stamp_svg,
    compute_multi_character_slots,
    compute_speech_note_rect,
    compute_stage_slots,
    resolve_layout_variant,
    resolve_palette_colors,
)
from scripts.validate_build import check_engine_hygiene

_STROKE_WIDTH_RE = re.compile(r'stroke-width="([0-9.]+)"')


def _make_sample_scene(
    *,
    scene_number: int = 2,
    layout_template: str | None = "character_prop_stage",
    canvas_style: str | None = None,
    font_style: str | None = None,
    character_style: str | None = None,
    character_micro_emotions: tuple[str, ...] = (),
    character_cast: tuple[CharacterCastMember, ...] = (),
    characters_in_scene: tuple[str, ...] = ("maya",),
    prop_ids: tuple[str, ...] = ("product_can",),
    prop_face_overlays: dict[str, str] | None = None,
    speech_notes: tuple[SpeechNoteSpec, ...] = (),
    flash_words: tuple[str, ...] = (),
    incremental_layers: tuple[IncrementalLayerEvent, ...] = (),
    kinetic_callouts: tuple[str, ...] = ("LIMIT TRAP",),
    duration_sec: float = 6.0,
    motion_tier: str = "type_A",
) -> Scene:
    return Scene(
        scene_number=scene_number,
        block_role="value_beat_1",
        duration_sec=duration_sec,
        narration="Internal secret narration that must never leak to rendered HTML.",
        stage_spec="Internal secret stage spec that must never leak to rendered HTML.",
        characters_in_scene=characters_in_scene,
        motion_tier=motion_tier,
        incremental_layers=incremental_layers,
        kinetic_callouts=kinetic_callouts,
        silent_pause_after_sec=0.0,
        layout_template=layout_template,
        character_pose="standing_explain",
        character_expression="curious",
        prop_ids=prop_ids,
        canvas_style=canvas_style,
        font_style=font_style,
        character_style=character_style,
        character_micro_emotions=character_micro_emotions,
        character_cast=character_cast,
        prop_face_overlays=dict(prop_face_overlays or {}),
        speech_notes=speech_notes,
        flash_words=flash_words,
    )


def _assert_no_metadata_leak(html_doc: str, scene: Scene) -> None:
    for token in (
        scene.narration,
        scene.stage_spec,
        *(ev.description for ev in scene.incremental_layers),
    ):
        assert token and token not in html_doc, f"Leaked metadata {token!r}"


def test_bobble_kit_svgs_exist_thick_stroke_and_compose() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    bobble_dir = repo_root / "assets" / "svg" / "characters" / "bobble"

    head_path = bobble_dir / "heads" / "round_base.svg"
    assert head_path.is_file()
    head_text = head_path.read_text(encoding="utf-8")
    assert 'data-bobble-head="round_base"' in head_text
    assert 'data-slot="expression"' in head_text
    assert 'data-slot="micro-emotion"' in head_text
    assert 'data-slot="trait-head"' in head_text
    head_widths = [float(w) for w in _STROKE_WIDTH_RE.findall(head_text)]
    assert head_widths and all(7.0 <= w <= 8.0 for w in head_widths)

    for pose in sorted(VALID_POSES):
        body_path = bobble_dir / "bodies" / f"{pose}.svg"
        assert body_path.is_file(), f"Missing bobble body {pose}"
        body_text = body_path.read_text(encoding="utf-8")
        assert 'data-character-style="bobble"' in body_text
        assert f'data-pose="{pose}"' in body_text
        assert "var(--shirt-color" in body_text
        assert 'data-slot="head"' in body_text
        widths = [float(w) for w in _STROKE_WIDTH_RE.findall(body_text)]
        assert widths and any(7.0 <= w <= 8.0 for w in widths)
        assert all(7.0 <= w <= 8.0 for w in widths)

    bracing_text = (bobble_dir / "bodies" / "bracing_pull.svg").read_text(encoding="utf-8")
    assert 'cx="222" cy="234"' in bracing_text
    assert 'cx="246" cy="238"' in bracing_text

    for me in sorted(VALID_MICRO_EMOTIONS):
        me_path = bobble_dir / "micro_emotions" / f"{me}.svg"
        assert me_path.is_file(), f"Missing bobble micro-emotion {me}"
        me_text = me_path.read_text(encoding="utf-8")
        assert f'data-micro-emotion="{me}"' in me_text

    shirt_hex = cfg.visual_style.palette_tokens["bobble_shirt_coral"]
    composed = _build_bobble_character_svg(
        cfg,
        "standing_explain",
        "shocked",
        "glasses",
        cfg.visual_style.palette_tokens["accent_primary"],
        shirt_color=shirt_hex,
        micro_emotions=("brows_raised", "sweat_drop", "shock_lines"),
    )
    assert 'data-bobble-head="round_base"' in composed
    assert 'data-expression="shocked"' in composed
    assert 'data-micro-emotion="brows_raised"' in composed
    assert 'data-micro-emotion="sweat_drop"' in composed
    assert 'data-micro-emotion="shock_lines"' in composed
    assert 'data-trait="glasses"' in composed
    assert f"--shirt-color: {shirt_hex};" in composed


def test_multi_character_slots_zero_overlap_and_ep12_preserved() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    ep = load_episode_script(
        repo_root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json",
        repo_root=repo_root,
    )
    colors = resolve_palette_colors(ep, cfg)
    w, h = cfg.width, cfg.height
    sl = cfg.visual_style.stage_layout
    safe_x = int(round(w * sl.safe_margin_pct / 100.0))
    safe_y = int(round(h * sl.safe_margin_pct / 100.0))

    for variant in STAGE_LAYOUT_VARIANTS:
        slots = compute_stage_slots(w, h, variant)
        for count in (2, 3, 4):
            mc_slots = compute_multi_character_slots(w, h, count, variant)
            assert len(mc_slots) == count
            for idx, r in enumerate(mc_slots):
                assert r["w"] > 0 and r["h"] > 0
                assert r["x"] >= 0 and r["y"] >= 0
                assert r["x"] + r["w"] <= w and r["y"] + r["h"] <= h
                assert rects_overlap_area(r, slots["prop_primary"]) == 0
                assert rects_overlap_area(r, slots["prop_secondary"]) == 0
                for j in range(idx + 1, count):
                    assert rects_overlap_area(r, mc_slots[j]) == 0
        for note_slot in VALID_NOTE_SLOTS:
            nr = compute_speech_note_rect(w, h, slots, note_slot, safe_x, safe_y)
            assert nr["x"] >= 0 and nr["y"] >= 0
            assert nr["x"] + nr["w"] <= w and nr["y"] + nr["h"] <= h

    # Classic stick scenes with 2 character IDs must stay single-lead
    classic_two_char = _make_sample_scene(
        layout_template="character_prop_stage",
        character_style="stick",
        characters_in_scene=("leo", "maya"),
    )
    assert _is_multi_character_scene(classic_two_char, cfg) is False

    # Sticky Academy ep012 renders multi_character scenes with bobble cast
    multi_scenes = [sc for sc in ep.scenes if _is_multi_character_scene(sc, cfg)]
    assert len(multi_scenes) >= 5

    # Render a 4-character bobble multi_character scene cleanly
    four_cast = (
        CharacterCastMember(
            character_id="maya",
            style="bobble",
            pose="standing_explain",
            expression="curious",
            shirt_color="coral",
            micro_emotions=("brows_raised",),
        ),
        CharacterCastMember(
            character_id="leo",
            style="bobble",
            pose="arms_crossed_skeptic",
            expression="worried",
            shirt_color="default",
            micro_emotions=("sweat_drop",),
        ),
        CharacterCastMember(
            character_id="sam",
            style="bobble",
            pose="head_scratch",
            expression="shocked",
            shirt_color="emerald",
            micro_emotions=("shock_lines",),
        ),
        CharacterCastMember(
            character_id="ava",
            style="bobble",
            pose="pointing_callout",
            expression="confident",
            shirt_color="amber",
            micro_emotions=("tear",),
        ),
    )
    multi_scene = _make_sample_scene(
        layout_template="multi_character",
        canvas_style="clean_white",
        font_style="rounded",
        character_style="bobble",
        character_cast=four_cast,
        characters_in_scene=("maya", "leo", "sam", "ava"),
        prop_ids=("product_can", "price_tag"),
        prop_face_overlays={"product_can": "smirk", "price_tag": "crying"},
    )
    assert resolve_layout_variant(multi_scene) == "multi_character"
    base_html = _build_base_plate_html(ep, multi_scene, cfg, colors)
    _assert_no_metadata_leak(base_html, multi_scene)
    assert base_html.count('class="char-stage') == 4
    assert 'data-canvas-style="clean_white"' in base_html
    assert 'class="paper-grain"' not in base_html
    assert "Fredoka" in base_html
    assert "Nunito" in base_html
    assert 'data-face-overlay="smirk"' in base_html
    assert 'data-face-overlay="crying"' in base_html


def test_stamps_and_face_overlays_load_and_render() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    ep = load_episode_script(
        repo_root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json",
        repo_root=repo_root,
    )
    colors = resolve_palette_colors(ep, cfg)

    expected_stamps = {"check", "cross", "prohibition", "double_question", "sweat_drop", "tear"}
    assert VALID_STAMPS == expected_stamps
    for sid in sorted(expected_stamps):
        svg_path = repo_root / "assets" / "svg" / "stamps" / f"{sid}.svg"
        assert svg_path.is_file()
        raw = svg_path.read_text(encoding="utf-8")
        assert "<text" not in raw.lower()
        loaded = _load_stamp_svg(cfg, sid)
        assert f'data-stamp="{sid}"' in loaded
        assert 'width="100%" height="100%"' in loaded

    expected_moods = {"smirk", "crying", "shocked", "happy", "determined"}
    assert VALID_FACE_OVERLAYS == expected_moods
    assert (repo_root / "assets" / "svg" / "overlays" / "face_overlay.svg").is_file()
    for mood in sorted(expected_moods):
        assert (repo_root / "assets" / "svg" / "overlays" / f"face_{mood}.svg").is_file()
        ov_svg = _load_face_overlay_svg(cfg, mood)
        assert f'data-face-overlay="{mood}"' in ov_svg
        prop_svg = _load_prop_svg(cfg, "product_can", face_overlay=mood)
        assert 'class="sf-prop-face-overlay"' in prop_svg
        assert f'data-face-overlay="{mood}"' in prop_svg

    # Verify all 6 stamps + prop_add face_overlay render cleanly inside overlay HTML
    stamp_events = tuple(
        IncrementalLayerEvent(
            offset_sec=idx * 0.5,
            layer_type="stamp",
            description=f"Internal stamp note {sid} must not leak",
            stamp_id=sid,
            target_slot=tuple(sorted(VALID_NOTE_SLOTS))[idx % len(VALID_NOTE_SLOTS)],
        )
        for idx, sid in enumerate(sorted(expected_stamps))
    ) + (
        IncrementalLayerEvent(
            offset_sec=3.5,
            layer_type="prop_add",
            description="Internal prop_add note must not leak",
            prop_id="wallet",
            face_overlay="shocked",
        ),
    )
    scene = _make_sample_scene(
        canvas_style="clean_white",
        font_style="rounded",
        prop_ids=("product_can",),
        incremental_layers=stamp_events,
    )
    ov_html = _build_overlay_html(ep, scene, cfg, colors)
    _assert_no_metadata_leak(ov_html, scene)
    for sid in expected_stamps:
        assert f'data-stamp-id="{sid}"' in ov_html
    assert 'data-face-overlay="shocked"' in ov_html


def test_speech_note_borderless_and_rapid_word_flash_modes() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    ep = load_episode_script(
        repo_root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json",
        repo_root=repo_root,
    )
    colors = resolve_palette_colors(ep, cfg)

    note_scene = _make_sample_scene(
        scene_number=1,
        layout_template="thumbnail_mirror",
        canvas_style="clean_white",
        font_style="rounded",
        speech_notes=(
            SpeechNoteSpec(text="Wait... really?", target_slot="character", offset_sec=0.0),
            SpeechNoteSpec(
                text="Still anchored here!", target_slot="character", offset_sec=2.0, tone="warning"
            ),
            SpeechNoteSpec(text="High price", target_slot="prop_primary", offset_sec=1.0),
        ),
        incremental_layers=(
            IncrementalLayerEvent(
                offset_sec=2.5,
                layer_type="speech_note",
                description="Internal layer speech note desc must not leak",
                label="Buy 12 cans?",
                target_slot="prop_secondary",
            ),
        ),
    )
    ov_html = _build_overlay_html(ep, note_scene, cfg, colors)
    _assert_no_metadata_leak(ov_html, note_scene)
    assert "background: transparent;" in ov_html
    assert "border: none;" in ov_html
    assert "box-shadow: none;" in ov_html
    assert "Wait... really?" in ov_html
    assert "Still anchored here!" in ov_html
    assert "Buy 12 cans?" in ov_html
    assert "activeNoteBySlot" in ov_html
    # Character note sits over dark navy panel in legacy thumbnail_mirror -> white text for contrast
    ep_v1 = dataclasses.replace(ep, visual_preset="sticky_academy")
    ov_html_v1 = _build_overlay_html(ep_v1, note_scene, cfg, colors)
    assert f"color: {colors['thumb_white']};" in ov_html_v1
    # Under sticky_academy_v2, thumbnail_mirror uses clean white canvas -> dark ink text
    assert f"color: {colors['speech_note_ink']};" in ov_html

    flash_scene = _make_sample_scene(
        scene_number=4,
        layout_template="rapid_word_flash",
        flash_words=("LIMIT", "TWELVE", "ANCHORS", "YOUR", "BRAIN"),
        duration_sec=5.0,
        motion_tier="static_layered",
    )
    assert resolve_layout_variant(flash_scene) == "rapid_word_flash"
    flash_html = _build_rapid_word_flash_html(ep, flash_scene, cfg, colors)
    _assert_no_metadata_leak(flash_html, flash_scene)
    assert 'data-layout-variant="rapid_word_flash"' in flash_html
    assert 'data-canvas-style="clean_white"' in flash_html
    assert 'class="paper-grain"' not in flash_html
    assert f"background: {colors['clean_white']};" in flash_html
    assert "Fredoka" in flash_html
    assert "fitFlashWord()" in flash_html
    for word in ("LIMIT", "TWELVE", "ANCHORS", "YOUR", "BRAIN"):
        assert word in flash_html


def test_schemas_auditor_and_engine_hygiene_for_pr_a() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    inv = load_visual_invariants(repo_root=repo_root)
    ep_schema = repo_root / "config" / "schemas" / "episode_script.schema.json"
    vs_schema = repo_root / "config" / "schemas" / "visual_style.schema.json"

    # Zero hardcoded hexes / resolutions / fps in scripts/
    hygiene = check_engine_hygiene(repo_root, cfg)
    assert not hygiene, [v.format() for v in hygiene]

    # visual_style schema allows new optional keys and rejects invalid ones
    vs_raw = json.loads((repo_root / "config" / "visual_style.json").read_text(encoding="utf-8"))
    assert validate_against_schema(vs_raw, vs_schema) == []
    bad_vs = copy.deepcopy(vs_raw)
    bad_vs["characters"]["style"] = "pixel_art"
    assert validate_against_schema(bad_vs, vs_schema)

    # episode_script schema accepts full PR A payload
    base_ep = json.loads(
        (repo_root / "episodes" / "_fixtures" / "smoke_ep000" / "script.json").read_text(
            encoding="utf-8"
        )
    )
    ok_ep = copy.deepcopy(base_ep)
    ok_ep["scenes"][0].update(
        {
            "canvas_style": "clean_white",
            "font_style": "rounded",
            "character_style": "bobble",
            "character_micro_emotions": ["brows_raised", "sweat_drop"],
            "character_cast": [
                {
                    "character_id": "sam",
                    "style": "bobble",
                    "pose": "standing_explain",
                    "expression": "curious",
                    "shirt_color": "coral",
                    "micro_emotions": ["shock_lines"],
                    "flip_x": False,
                },
                {
                    "character_id": "maya",
                    "style": "bobble",
                    "pose": "arms_crossed_skeptic",
                    "expression": "worried",
                    "shirt_color": "emerald",
                },
            ],
            "prop_face_overlays": {"iron_anchor": "smirk"},
            "speech_notes": [
                {
                    "text": "Too heavy?",
                    "target_slot": "character",
                    "offset_sec": 0.5,
                    "tone": "warning",
                }
            ],
        }
    )
    ok_ep["scenes"][0]["incremental_layers"].append(
        {
            "offset_sec": 1.0,
            "layer_type": "stamp",
            "description": "Add prohibition stamp",
            "stamp_id": "prohibition",
            "target_slot": "prop_primary",
        }
    )
    ok_ep["scenes"][1].update(
        {
            "layout_template": "rapid_word_flash",
            "flash_words": ["STOP", "ANCHORING"],
        }
    )
    assert validate_against_schema(ok_ep, ep_schema) == []
    assert audit_episode_visuals(EpisodeScript.from_dict(ok_ep), cfg, inv) == []

    # Negative audit checks on ep012 copy (non-smoke so ratio checks apply)
    ep12_raw = json.loads(
        (repo_root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json").read_text(
            encoding="utf-8"
        )
    )
    bad = copy.deepcopy(ep12_raw)
    bad["scenes"][1]["layout_template"] = "character_prop_stage"
    bad["scenes"][1].pop("layout_payload", None)
    bad["scenes"][1]["incremental_layers"].append(
        {
            "offset_sec": 1.0,
            "layer_type": "stamp",
            "description": "Stamp missing stamp_id",
        }
    )
    bad["scenes"][1]["prop_face_overlays"] = {"nonexistent_prop": "smirk"}
    bad["scenes"][1]["speech_notes"] = [
        {"text": "Late note", "target_slot": "character", "offset_sec": 999.0}
    ]
    for idx in range(2, 22):
        bad["scenes"][idx]["layout_template"] = "rapid_word_flash"

    codes = {v.code for v in audit_episode_visuals(EpisodeScript.from_dict(bad), cfg, inv)}
    assert "VIS-MISSING-STAMP-ID" in codes
    assert "VIS-INVALID-FACE-TARGET" in codes
    assert "VIS-SPEECH-NOTE-OFFSET" in codes
    assert "VIS-TYPO-CARD-OVERUSE" in codes
