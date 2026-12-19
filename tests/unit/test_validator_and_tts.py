"""Unit tests for canonical validate_build.py PASS/FAIL gates and TTS adapters."""

from __future__ import annotations

import copy
import json
import wave
from pathlib import Path

import pytest

from scripts.core.config_loader import find_repo_root, load_channel_config, load_episode_script
from scripts.tts.base import export_srt, export_vtt
from scripts.tts.chatterbox_adapter import ChatterboxTTSAdapter, SmokeTTSAdapter
from scripts.validate_build import validate_repository_and_episodes


def _build_valid_longform_script() -> dict:
    """Build a valid synthetic 12-minute (720s) Money Psychology episode dict."""
    scenes = []
    # Scene 1-3: Hook (24s)
    scenes.append(
        {
            "scene_number": 1,
            "block_role": "hook",
            "duration_sec": 10.0,
            "narration": "That tiny minimum box quietly doubles what a card actually costs you.",
            "stage_spec": (
                "Deep navy and crisp white split card with bright yellow arrow and iron anchor."
            ),
            "characters_in_scene": ["sam"],
            "motion_tier": "type_A",
            "incremental_layers": [
                {"offset_sec": 0.0, "layer_type": "prop_add", "description": "Iron anchor drops"},
                {"offset_sec": 2.5, "layer_type": "kinetic_callout", "description": "Show 25% FCA"},
                {"offset_sec": 5.0, "layer_type": "arrow_rough", "description": "Point to balance"},
                {"offset_sec": 7.5, "layer_type": "icon", "description": "Show card icon"},
            ],
            "kinetic_callouts": ["MINIMUM ANCHOR"],
            "silent_pause_after_sec": 0.0,
        }
    )
    scenes.append(
        {
            "scene_number": 2,
            "block_role": "hook",
            "duration_sec": 8.0,
            "narration": (
                "Data from UK and US field experiments reveals why smart shoppers get anchored."
            ),
            "stage_spec": (
                "Sam inspects statement numbers while subtle zoom focuses on balance box."
            ),
            "characters_in_scene": ["sam"],
            "motion_tier": "type_B",
            "incremental_layers": [
                {"offset_sec": 2.0, "layer_type": "kinetic_callout", "description": "48% misled"},
                {
                    "offset_sec": 4.5,
                    "layer_type": "prop_add",
                    "description": "Add comparison scale",
                },
                {
                    "offset_sec": 6.5,
                    "layer_type": "pose_expression_change",
                    "description": "Sam leans in",
                },
            ],
            "kinetic_callouts": ["48% MISLED"],
            "silent_pause_after_sec": 0.0,
        }
    )
    scenes.append(
        {
            "scene_number": 3,
            "block_role": "hook",
            "duration_sec": 6.0,
            "narration": (
                "Even disclosure boxes barely moved the needle—and the hidden trap starts here."
            ),
            "stage_spec": "Progressive line chart reveals tiny disclosure drop.",
            "characters_in_scene": ["sam"],
            "motion_tier": "type_C",
            "incremental_layers": [
                {
                    "offset_sec": 1.5,
                    "layer_type": "diagram_step",
                    "description": "Draw 1% adoption line",
                },
                {"offset_sec": 3.5, "layer_type": "kinetic_callout", "description": "Less than 1%"},
            ],
            "kinetic_callouts": ["UNDER 1%"],
            "silent_pause_after_sec": 0.0,
        }
    )

    # Body scenes (56 x 12s = 672s -> cumulative 696s)
    roles_cycle = [
        "opening_dilemma",
        "value_beat_1",
        "value_beat_2",
        "value_beat_3",
    ]
    for i in range(4, 60):
        role = roles_cycle[(i - 4) % len(roles_cycle)]
        if i == 25:
            tier = "type_D"
            callouts = ["INTUITION", "MECHANISM"]
        elif i == 52:
            tier = "type_D"
            callouts = ["BEFORE", "AFTER"]
        elif i % 10 == 0:
            tier = "type_A"
            callouts = ["STUDY PROOF"]
        else:
            tier = "static_layered"
            callouts = ["REAL COST"]

        pause = 1.0 if i == 20 else 0.0
        dur = 11.0 if pause > 0 else 12.0
        scenes.append(
            {
                "scene_number": i,
                "block_role": role,
                "duration_sec": dur,
                "narration": (
                    "Therefore compounding interest accelerates silently when payments stay "
                    "anchored."
                ),
                "stage_spec": "Clean paper canvas updating statement balances step by step.",
                "characters_in_scene": ["sam"],
                "motion_tier": tier,
                "incremental_layers": [
                    {"offset_sec": 2.0, "layer_type": "prop_add", "description": "Update bar"},
                    (
                        {
                            "offset_sec": 5.5,
                            "layer_type": "arrow_rough",
                            "description": "Highlight gap",
                        }
                        if i % 6 == 0
                        else {
                            "offset_sec": 5.5,
                            "layer_type": "icon",
                            "description": "Highlight metric",
                        }
                    ),
                    {
                        "offset_sec": 8.5,
                        "layer_type": "kinetic_callout",
                        "description": "Show ratio",
                    },
                ],
                "kinetic_callouts": callouts,
                "silent_pause_after_sec": pause,
            }
        )

    # Act-3 scenes (3 x 4s = 12s -> 708s) + End-screen bridge (12s -> 720s)
    act3_specs = [
        (
            "act3_hidden_layer_twist",
            "Willpower fails because the anchor acts before logic wakes up.",
        ),
        (
            "act3_opening_character_callback",
            "Sam faces the same monthly statement with a new rule.",
        ),
        (
            "act3_practical_shift",
            "Before paying, ask what you would pay if that minimum box did not exist.",
        ),
        (
            "end_screen_bridge",
            "Next, see how paying off small debts first creates the opposite trap.",
        ),
    ]
    for offset, (role, nar) in enumerate(act3_specs):
        s_num = 60 + offset
        dur = 12.0 if role == "end_screen_bridge" else 4.0
        layers = (
            [
                {"offset_sec": 3.0, "layer_type": "prop_add", "description": "End card left"},
                {
                    "offset_sec": 7.0,
                    "layer_type": "arrow_rough",
                    "description": "Next episode card",
                },
            ]
            if role == "end_screen_bridge"
            else [{"offset_sec": 2.0, "layer_type": "kinetic_callout", "description": "Key shift"}]
        )
        scenes.append(
            {
                "scene_number": s_num,
                "block_role": role,
                "duration_sec": dur,
                "narration": nar,
                "stage_spec": "Clean paper stage with uncluttered right zone.",
                "characters_in_scene": ["sam"],
                "motion_tier": "static_layered",
                "incremental_layers": layers,
                "kinetic_callouts": ["ONE FILTER"],
                "silent_pause_after_sec": 0.0,
            }
        )

    return {
        "schema_version": "1.0.0",
        "episode_id": "ep001",
        "slug": "minimum_payment_anchor",
        "is_smoke_fixture": False,
        "status": "ready_to_render",
        "title": "Why the Minimum Payment Box Multiplies Credit Card Debt",
        "central_question": "Why does a tiny minimum due number anchor repayments downward?",
        "primary_hook_archetype": "1_curiosity_cliffhanger",
        "doac_levers": ["self_diagnosis_mirror"],
        "cited_study_ids": ["SAV-01", "SAV-02"],
        "characters": {
            "core_recurring": [{"character_id": "sam", "distinct_visual_trait": "blue tie"}],
            "supporting": [],
        },
        "packaging": {
            "expectation_contract": (
                "Shows within 5s why the Minimum Due box anchors payments downward."
            ),
            "exceed_mechanism": "Cites UK FCA and US 2009 CARD Act data within 25s.",
            "engagement_prediction": "Variant A split contrast wins CTR with Variant C second.",
            "variants": [
                {
                    "variant_type": "A_visual_conflict_split_contrast",
                    "title_candidate": "Why the Minimum Payment Box Quietly Raises Interest",
                    "thumbnail_text": "TINY BOX TRAP",
                    "style_lock_ref": "palette_pair1",
                    "foreground_left": "Sam holding card bill",
                    "conflict_right": "Iron anchor chained to minimum due box",
                    "text_zone": "top_left",
                    "bottom_right_empty": True,
                    "visual_element_count": 3,
                    "active_interaction": "Sam pulls back against the iron anchor",
                },
                {
                    "variant_type": "B_extreme_emotion_mystery_object",
                    "title_candidate": "The Hidden Anchor Inside Every Card Statement",
                    "thumbnail_text": "HIDDEN ANCHOR",
                    "style_lock_ref": "palette_pair2",
                    "foreground_left": "Sam shocked leaning forward",
                    "conflict_right": "Glowing iron anchor box",
                    "text_zone": "top_left",
                    "bottom_right_empty": True,
                    "visual_element_count": 2,
                    "active_interaction": "Sam points at the glowing anchor box",
                },
                {
                    "variant_type": "C_contrarian_scale_shock",
                    "title_candidate": "Why Lower Monthly Minimums Extend Debt Years",
                    "thumbnail_text": "PAY LESS LONGER",
                    "style_lock_ref": "palette_pair3",
                    "foreground_left": "Sam next to growing bar",
                    "conflict_right": "Giant iron anchor on tiny bill",
                    "text_zone": "top_left",
                    "bottom_right_empty": True,
                    "visual_element_count": 3,
                    "active_interaction": "Sam strains under the giant anchor",
                },
            ],
        },
        "visual_lock": {
            "thumb_primary_subject": "Sam fighting an iron anchor on a credit card statement",
            "thumb_color_palette": ["deep navy", "bright yellow", "crisp white"],
            "thumb_key_prop": "iron anchor",
        },
        "continuity_state": {
            "pending_visual_callback": False,
            "visual_callback_resolved_scene": None,
            "has_mid_sentence_guillotine": False,
            "guillotine_resolved_scene": None,
        },
        "scenes": scenes,
        "act3_verification": {
            "has_hidden_layer_twist": True,
            "has_opening_character_callback": True,
            "has_compressed_45s_practical_shift": True,
            "has_selective_recap": False,
        },
        "end_screen_bridge": {
            "duration_sec": 12.0,
            "link_line": "Now that minimum anchoring makes sense, one question remains.",
            "curiosity_line": "What happens when people tackle their smallest balance first?",
            "promise_line": "Click here to see why that feel-good strategy costs extra.",
            "target_next_episode_id": "ep002",
        },
        "compliance_attestation": {
            "educational_non_advisory_only": True,
            "zero_photorealistic_ai_and_voice_clones": True,
            "studio_ai_use_setting": "No",
            "not_made_for_kids": True,
        },
    }


def _write_temp_episode(
    base_dir: Path, dir_name: str, payload: dict, with_brief: bool = True
) -> Path:
    ep_dir = base_dir / dir_name
    ep_dir.mkdir(parents=True, exist_ok=True)
    (ep_dir / "script.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    if with_brief:
        (ep_dir / "brief.md").write_text(
            "# Episode Brief\nValidated test brief.\n", encoding="utf-8"
        )
    return ep_dir


def test_validator_passes_smoke_fixture_and_synthetic_longform(tmp_path: Path) -> None:
    repo_root = find_repo_root()
    smoke_violations = validate_repository_and_episodes(
        repo_root / "episodes" / "_fixtures" / "smoke_ep000",
        repo_root=repo_root,
    )
    assert not smoke_violations, [v.format() for v in smoke_violations]

    ep_dir = _write_temp_episode(
        tmp_path, "ep001_minimum_payment_anchor", _build_valid_longform_script()
    )
    long_violations = validate_repository_and_episodes(ep_dir, repo_root=repo_root)
    assert not long_violations, [v.format() for v in long_violations]


@pytest.mark.parametrize(
    ("mutator", "dir_name", "expected_code"),
    [
        (
            lambda d: d["scenes"][0].__setitem__(
                "stage_spec", "Deep navy crisp white bright yellow plain desk."
            ),
            "ep001_minimum_payment_anchor",
            "SB-SCENE1-THUMB-PROP",
        ),
        (
            lambda d: d["scenes"][0].__setitem__(
                "stage_spec", "Deep navy crisp white bright yellow logo sting iron anchor."
            ),
            "ep001_minimum_payment_anchor",
            "SB-INTRO-STING-FORBIDDEN",
        ),
        (
            lambda d: d["scenes"][0].__setitem__("duration_sec", 48.0),
            "ep001_minimum_payment_anchor",
            "SB-INTRO-TOO-LONG",
        ),
        (
            lambda d: d["scenes"][0].__setitem__("incremental_layers", []),
            "ep001_minimum_payment_anchor",
            "SB-INTRO-STATIC-GAP",
        ),
        (
            lambda d: d["packaging"]["variants"][0].__setitem__(
                "thumbnail_text", "TOO MANY WORDS ON THUMB"
            ),
            "ep001_minimum_payment_anchor",
            "PKG-THUMB-WORD-CAP",
        ),
        (
            lambda d: (
                d.__setitem__("title", "Tiny Box Trap For Cards"),
                d["packaging"]["variants"][0].__setitem__(
                    "thumbnail_text", "Tiny Box Trap For Cards"
                ),
            ),
            "ep001_minimum_payment_anchor",
            "PKG-THUMB-TITLE-DUP",
        ),
        (
            lambda d: d["packaging"]["variants"].pop(),
            "ep001_minimum_payment_anchor",
            "EP-SCHEMA-INVALID",
        ),
        (
            lambda d: d["scenes"][-1].__setitem__("narration", "To recap what we learned today."),
            "ep001_minimum_payment_anchor",
            "EP-BANNED-CLOSING-CUE",
        ),
        (
            lambda d: d["continuity_state"].__setitem__("pending_visual_callback", True),
            "ep001_minimum_payment_anchor",
            "SB-UNCLOSED-CALLBACK",
        ),
        (
            lambda d: d["scenes"][1].__setitem__(
                "narration", "I am your financial advisor and recommend buying ETF shares."
            ),
            "ep001_minimum_payment_anchor",
            "EP-ADVISOR-PERSONA",
        ),
        (
            lambda d: None,
            "EP-001",
            "EP-BAD-DIR-NAME",
        ),
        (
            lambda d: d["scenes"][3].__setitem__("silent_pause_after_sec", 1.0),
            "ep001_minimum_payment_anchor",
            "EP-PAUSE-OUTSIDE-ZONE",
        ),
        (
            lambda d: d["continuity_state"].__setitem__("has_mid_sentence_guillotine", True),
            "ep001_minimum_payment_anchor",
            "SB-UNCLOSED-GUILLOTINE",
        ),
        (
            lambda d: d["scenes"][29].__setitem__("motion_tier", "type_D"),
            "ep001_minimum_payment_anchor",
            "SB-TYPE-D-GAP",
        ),
        (
            lambda d: d.__setitem__("scenes", d["scenes"][:3] + d["scenes"][-4:]),
            "ep001_minimum_payment_anchor",
            "EP-RUNTIME-FLOOR",
        ),
    ],
)
def test_validator_catches_negative_cases(
    tmp_path: Path, mutator, dir_name: str, expected_code: str
) -> None:
    repo_root = find_repo_root()
    payload = copy.deepcopy(_build_valid_longform_script())
    mutator(payload)
    ep_dir = _write_temp_episode(tmp_path, dir_name, payload)
    violations = validate_repository_and_episodes(ep_dir, repo_root=repo_root)
    codes = {v.code for v in violations}
    assert expected_code in codes, (
        f"Expected {expected_code}, got {codes} ({[v.format() for v in violations]})"
    )


def test_validator_rejects_consecutive_duplicate_hook_structures(tmp_path: Path) -> None:
    repo_root = find_repo_root()
    p1 = copy.deepcopy(_build_valid_longform_script())
    p2 = copy.deepcopy(_build_valid_longform_script())
    p2["episode_id"] = "ep002"
    p2["slug"] = "smallest_debt_cost"
    _write_temp_episode(tmp_path, "ep001_minimum_payment_anchor", p1)
    _write_temp_episode(tmp_path, "ep002_smallest_debt_cost", p2)

    violations = validate_repository_and_episodes(tmp_path, repo_root=repo_root)
    codes = {v.code for v in violations}
    assert "EP-DUPLICATE-HOOK-CONSECUTIVE" in codes


def test_smoke_tts_adapter_and_chatterbox_lazy_error(tmp_path: Path) -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    ep = load_episode_script(
        repo_root / "episodes" / "_fixtures" / "smoke_ep000" / "script.json",
        repo_root=repo_root,
    )
    adapter = SmokeTTSAdapter(cfg)
    wav_path, timestamps = adapter.synthesize(ep, tmp_path / "audio")
    assert wav_path.is_file()
    assert len(timestamps) > 10

    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate()
        dur = wf.getnframes() / float(sr)
    assert sr == cfg.voice_profile.mastering.sample_rate_hz
    assert 9.5 <= dur <= 10.5

    srt_path = export_srt(timestamps, tmp_path / "smoke.srt")
    vtt_path = export_vtt(timestamps, tmp_path / "smoke.vtt")
    assert "-->" in srt_path.read_text(encoding="utf-8")
    assert vtt_path.read_text(encoding="utf-8").startswith("WEBVTT")

    chatterbox = ChatterboxTTSAdapter(cfg)
    with pytest.raises(RuntimeError, match="ChatterboxTTSAdapter"):
        chatterbox.synthesize(ep, tmp_path / "gpu_audio")
