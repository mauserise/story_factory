"""Unit tests for Sticky Academy zero-metadata renderer, schema updates, and audio-first sync."""

from __future__ import annotations

import array
import copy
import json
import math
import shutil
import wave
from pathlib import Path

import pytest

import scripts.cli as cli_mod
from scripts.core.config_loader import (
    find_repo_root,
    load_channel_config,
    load_episode_script,
    validate_against_schema,
)
from scripts.core.contracts import (
    ChannelConfig,
    ColumnCardSide,
    ColumnCardsSpec,
    EpisodeScript,
    IncrementalLayerEvent,
    Scene,
    SceneAudioTiming,
    WordTimestamp,
)
from scripts.render.playwright_stage import (
    _build_base_plate_html,
    _build_overlay_html,
    _build_thumbnail_html,
    _build_type_c_html,
    _build_type_d_html,
    resolve_palette_colors,
)
from scripts.tts.base import TTSAdapter


class _LongAudioMockTTS(TTSAdapter):
    """Mock TTS emitting a 6.20s WAV for a scene whose JSON estimate is shorter (3.0s)."""

    def synthesize(
        self,
        episode: EpisodeScript,
        output_dir: Path,
        *,
        language: str = "en",
        max_duration_sec: float | None = None,
    ) -> tuple[Path, list[WordTimestamp]]:
        output_dir.mkdir(parents=True, exist_ok=True)
        sr = self.config.voice_profile.mastering.sample_rate_hz
        wav_path = output_dir / f"{episode.episode_id}_{language}_raw.wav"
        speech_sec = 6.20
        nframes = int(round(speech_sec * sr))
        buf = array.array(
            "h",
            (
                int(0.15 * 32767.0 * math.sin(2.0 * math.pi * 220.0 * (i / float(sr))))
                for i in range(nframes)
            ),
        )
        with wave.open(str(wav_path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(buf.tobytes())

        scene = episode.scenes[0]
        words = scene.narration.strip().split()
        slot = speech_sec / max(1, len(words))
        timestamps = [
            WordTimestamp(
                word=w,
                start_sec=round(i * slot, 4),
                end_sec=round((i + 0.85) * slot, 4),
                scene_number=scene.scene_number,
            )
            for i, w in enumerate(words)
        ]
        return wav_path, timestamps


def _assert_no_leaked_metadata(
    html_doc: str,
    episode: EpisodeScript,
    scene: Scene | None = None,
) -> None:
    forbidden = [
        "SCENE 01",
        "SCENE 02",
        "SCENE 03",
        "OPENING DILEMMA",
        "VALUE BEAT",
        "prop-card",
        episode.visual_lock.thumb_primary_subject,
    ]
    if scene is not None:
        forbidden.extend(
            [
                scene.stage_spec,
                scene.narration,
                scene.block_role.upper(),
                *(ev.description for ev in scene.incremental_layers),
            ]
        )
    for token in forbidden:
        assert token and token not in html_doc, f"Leaked internal metadata {token!r} in HTML"


def test_zero_metadata_leak_across_all_render_modes() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    ep = load_episode_script(
        repo_root / "episodes" / "_fixtures" / "smoke_ep000" / "script.json",
        repo_root=repo_root,
    )
    colors = resolve_palette_colors(ep, cfg)
    assert colors["cobalt"] != colors["thumb_navy"]

    # Scene 1 (Type A), Scene 2 (Type B), Scene 3 (Type C)
    for scene in ep.scenes:
        if scene.motion_tier in {"type_A", "type_B"}:
            base_html = _build_base_plate_html(ep, scene, cfg, colors)
            ov_html = _build_overlay_html(ep, scene, cfg, colors)
            _assert_no_leaked_metadata(base_html, ep, scene)
            _assert_no_leaked_metadata(ov_html, ep, scene)
            assert "data-pose=" in base_html
            assert 'data-trait="tie"' in base_html
            assert f"--trait-color: {colors['cobalt']}" in base_html
            assert "StoryRough" in ov_html
        elif scene.motion_tier == "type_C":
            c_html = _build_type_c_html(scene, cfg, colors, episode=ep)
            _assert_no_leaked_metadata(c_html, ep, scene)
            assert "Months" in c_html
            assert "Total Paid" in c_html
            assert "Minimum Payment" in c_html
            assert "Full Payment" in c_html

    # Type D synthetic comparison scene
    type_d_scene = Scene(
        scene_number=4,
        block_role="value_beat_2",
        duration_sec=5.0,
        narration="Internal narration text that must never be burned onto Type D cards.",
        stage_spec="Internal director stage spec that must never appear on screen.",
        characters_in_scene=("sam",),
        motion_tier="type_D",
        incremental_layers=(
            IncrementalLayerEvent(
                offset_sec=0.0,
                layer_type="kinetic_callout",
                description="Internal layer note that must never render.",
                label="INTUITION",
            ),
        ),
        kinetic_callouts=("INTUITION", "MECHANISM"),
        silent_pause_after_sec=0.0,
        column_cards=ColumnCardsSpec(
            left=ColumnCardSide(
                title="INTUITION",
                metric="25% MINIMUM",
                prop_id="credit_statement",
                points=("Feels manageable",),
            ),
            right=ColumnCardSide(
                title="MECHANISM",
                metric="3X INTEREST",
                prop_id="iron_anchor",
                points=("Pulls payment down",),
            ),
        ),
    )
    d_html = _build_type_d_html(type_d_scene, cfg, colors)
    _assert_no_leaked_metadata(d_html, ep, type_d_scene)
    assert "INTUITION" in d_html
    assert "MECHANISM" in d_html

    # All 3 Thumbnails
    for variant in ep.packaging.variants:
        th_html = _build_thumbnail_html(ep, variant, cfg, colors)
        _assert_no_leaked_metadata(th_html, ep, None)
        assert "data-pose=" in th_html
        assert 'data-trait="tie"' in th_html
        assert 'data-prop="iron_anchor"' in th_html


def test_schema_allows_supplemental_studies_and_caps_title_at_70() -> None:
    repo_root = find_repo_root()
    schema_path = repo_root / "config" / "schemas" / "episode_script.schema.json"
    base_data = json.loads(
        (repo_root / "episodes" / "_fixtures" / "smoke_ep000" / "script.json").read_text(
            encoding="utf-8"
        )
    )

    sup_ok = copy.deepcopy(base_data)
    sup_ok["cited_study_ids"] = ["SUP-STS-01", "SUP-INV-01"]
    assert validate_against_schema(sup_ok, schema_path) == []

    long_title = copy.deepcopy(base_data)
    long_title["title"] = "X" * 75
    assert validate_against_schema(long_title, schema_path)

    long_variant_title = copy.deepcopy(base_data)
    long_variant_title["packaging"]["variants"][0]["title_candidate"] = "Y" * 75
    assert validate_against_schema(long_variant_title, schema_path)


def test_dynamic_audio_first_timing_never_truncates_and_pads_035s(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    base_data = json.loads(
        (repo_root / "episodes" / "_fixtures" / "smoke_ep000" / "script.json").read_text(
            encoding="utf-8"
        )
    )
    # Single scene marked 3.0s in script.json, while mock TTS speaks 6.20s
    base_data["scenes"] = [copy.deepcopy(base_data["scenes"][1])]
    base_data["scenes"][0]["scene_number"] = 1
    base_data["scenes"][0]["duration_sec"] = 3.0
    ep = EpisodeScript.from_dict(base_data)

    monkeypatch.setattr(cli_mod, "create_tts_adapter", lambda _e, c: _LongAudioMockTTS(c))

    def _mock_master(raw_wav: Path, output_wav: Path, _cfg: ChannelConfig, **_kw: object) -> dict:
        shutil.copy2(raw_wav, output_wav)
        return {"mode": "mock_pass"}

    monkeypatch.setattr(cli_mod, "master_audio_ebu_r128", _mock_master)

    audio_info = cli_mod.run_tts_pipeline(ep, cfg, tmp_path / "out", tts_engine="mock")
    timings = audio_info["scene_timings"]
    assert len(timings) == 1
    st = timings[0]

    expected_pad = cfg.voice_profile.mastering.scene_audio_tail_pad_sec
    expected_frames = math.ceil((6.20 + expected_pad) * cfg.fps)
    assert expected_pad == pytest.approx(0.35)
    assert st.speech_duration_sec == pytest.approx(6.20, abs=0.02)
    assert st.tail_pad_sec == pytest.approx(0.35, abs=1e-4)
    assert st.frame_count == expected_frames
    assert st.total_duration_sec == pytest.approx(expected_frames / float(cfg.fps), abs=1e-4)

    with wave.open(audio_info["mastered_wav"], "rb") as wf:
        master_dur = wf.getnframes() / float(wf.getframerate())
    assert master_dur >= 6.50


def test_remap_layer_offsets_anchor_word_and_proportional_scaling() -> None:
    scene = Scene(
        scene_number=1,
        block_role="hook",
        duration_sec=4.0,
        narration="Minimum box doubles card cost",
        stage_spec="Split stage",
        characters_in_scene=("sam",),
        motion_tier="type_A",
        incremental_layers=(
            IncrementalLayerEvent(
                offset_sec=2.0,
                layer_type="kinetic_callout",
                description="Show anchor",
                label="DOUBLE COST",
                anchor_word="doubles",
            ),
            IncrementalLayerEvent(
                offset_sec=3.0,
                layer_type="arrow_rough",
                description="Point arrow",
            ),
        ),
        kinetic_callouts=("DOUBLE COST",),
        silent_pause_after_sec=0.0,
    )
    timing = SceneAudioTiming(
        scene_number=1,
        start_sec=10.0,
        speech_duration_sec=6.0,
        tail_pad_sec=0.35,
        silent_pause_sec=0.0,
        total_duration_sec=6.366667,
        frame_count=191,
    )
    words = [
        WordTimestamp(word="Minimum", start_sec=10.1, end_sec=10.6, scene_number=1),
        WordTimestamp(word="box", start_sec=10.7, end_sec=11.1, scene_number=1),
        WordTimestamp(word="doubles", start_sec=12.4, end_sec=13.0, scene_number=1),
    ]
    offsets = cli_mod._remap_layer_offsets(scene, timing, words)
    # anchor_word "doubles" is at rel 2.4s -> visual lead -0.15s = 2.25s
    assert offsets[0] == pytest.approx(2.25, abs=1e-4)
    # proportional: 3.0 * (6.35 / 4.0) = 4.7625s
    assert offsets[1] == pytest.approx(4.7625, abs=1e-4)
