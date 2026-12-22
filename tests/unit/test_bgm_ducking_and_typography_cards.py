"""Unit tests for BGM sidechain ducking, sync-safe pause tightening, and typography cards."""

from __future__ import annotations

import array
import copy
import json
import logging
import math
import shutil
import subprocess
import wave
from pathlib import Path

import pytest

import scripts.cli as cli_mod
import scripts.render.ffmpeg_muxer as muxer_mod
from scripts.audit_visuals import audit_episode_visuals
from scripts.core.config_loader import (
    find_repo_root,
    load_audio_mastering_config,
    load_channel_config,
    load_episode_script,
    load_visual_invariants,
)
from scripts.core.contracts import ConfigValidationError, EpisodeScript, Scene
from scripts.render.ffmpeg_muxer import (
    build_bgm_ducking_filtergraph,
    master_audio_ebu_r128,
    measure_loudness_ebu_r128,
)
from scripts.render.playwright_stage import (
    _build_impact_text_html,
    _build_section_card_html,
    resolve_layout_variant,
    resolve_palette_colors,
)
from scripts.tts.chatterbox_adapter import (
    derive_scene_timing_from_wav,
    trim_edge_silence_samples,
    trim_edge_silence_wav,
)


def _write_tone_wav(
    path: Path,
    sample_rate: int,
    *,
    lead_silence_sec: float = 0.0,
    tone_sec: float = 2.0,
    trail_silence_sec: float = 0.0,
    amplitude: float = 0.25,
    freq_hz: float = 240.0,
) -> Path:
    lead_n = int(round(lead_silence_sec * sample_rate))
    tone_n = int(round(tone_sec * sample_rate))
    trail_n = int(round(trail_silence_sec * sample_rate))
    samples = array.array("h", [0] * lead_n)
    for i in range(tone_n):
        t = i / float(sample_rate)
        # Modulate gently to mimic speech syllable energy envelope
        env = 0.45 + 0.55 * abs(math.sin(2.0 * math.pi * 2.2 * t))
        sig = amplitude * env * math.sin(2.0 * math.pi * freq_hz * t)
        samples.append(int(max(-0.99, min(0.99, sig)) * 32767.0))
    samples.extend([0] * trail_n)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(samples.tobytes())
    return path


def _assert_no_scene_metadata_leak(html_doc: str, scene: Scene) -> None:
    forbidden = [
        scene.narration,
        scene.stage_spec,
        scene.block_role.upper(),
        *(ev.description for ev in scene.incremental_layers),
    ]
    for token in forbidden:
        assert token and token not in html_doc, f"Leaked metadata {token!r} in typography card"


def test_audio_mastering_config_loads_and_rejects_invalid_mutations(tmp_path: Path) -> None:
    repo_root = find_repo_root()
    audio_cfg = load_audio_mastering_config(repo_root=repo_root)
    assert audio_cfg.bgm_path == "assets/audio/bgm/default_bed.mp3"
    assert audio_cfg.bgm_target_lufs == pytest.approx(-24.0)
    assert audio_cfg.bgm_duck_threshold == pytest.approx(0.025)
    assert audio_cfg.bgm_duck_ratio == pytest.approx(3.5)
    assert audio_cfg.bgm_duck_attack_ms == pytest.approx(15.0)
    assert audio_cfg.bgm_duck_release_ms == pytest.approx(350.0)
    assert audio_cfg.bgm_fade_out_sec == pytest.approx(2.5)
    assert audio_cfg.voice_target_lufs == pytest.approx(-14.0)
    assert audio_cfg.max_inter_scene_pause_sec == pytest.approx(0.25)
    assert audio_cfg.section_transition_pause_sec == pytest.approx(0.40)
    assert audio_cfg.trim_tts_edge_silence_db == pytest.approx(-42.0)
    assert audio_cfg.trim_tts_edge_pad_sec == pytest.approx(0.06)

    channel_cfg = load_channel_config(repo_root=repo_root)
    assert channel_cfg.audio_mastering == audio_cfg

    raw = json.loads((repo_root / "config" / "audio_mastering.json").read_text(encoding="utf-8"))
    for key, bad_val in (
        ("bgm_duck_ratio", 0.5),
        ("bgm_duck_threshold", 0.0),
        ("trim_tts_edge_silence_db", 3.0),
        ("max_inter_scene_pause_sec", -0.1),
        ("bgm_path", ""),
        ("bgm_duck_attack_ms", True),
    ):
        mutated = copy.deepcopy(raw)
        mutated[key] = bad_val
        bad_path = tmp_path / f"bad_{key}.json"
        bad_path.write_text(json.dumps(mutated), encoding="utf-8")
        with pytest.raises(ConfigValidationError):
            load_audio_mastering_config(repo_root=repo_root, config_path=bad_path)


def test_section_card_and_impact_text_html_and_layout_resolution() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    ep = load_episode_script(
        repo_root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json",
        repo_root=repo_root,
    )
    colors = resolve_palette_colors(ep, cfg)

    section_scenes = [11, 23, 37, 50]
    for expected_idx, sn in enumerate(section_scenes, start=1):
        sc = ep.scenes[sn - 1]
        assert resolve_layout_variant(sc) == "section_card"
        sec_html = _build_section_card_html(ep, sc, cfg, colors)
        _assert_no_scene_metadata_leak(sec_html, sc)
        assert f"PART {expected_idx:02d}" in sec_html
        assert 'data-layout-variant="section_card"' in sec_html
        assert "data-underline-progress" in sec_html
        assert "scaleX(" in sec_html
        assert "const BEATS =" in sec_html
        assert sc.kinetic_callouts[0].upper() in sec_html

    impact_scenes = [20, 43, 54, 61]
    for sn in impact_scenes:
        sc = ep.scenes[sn - 1]
        assert resolve_layout_variant(sc) == "impact_text"
        imp_html = _build_impact_text_html(ep, sc, cfg, colors)
        _assert_no_scene_metadata_leak(imp_html, sc)
        assert 'data-layout-variant="impact_text"' in imp_html
        assert "180.0" in imp_html
        assert "impact-highlight" in imp_html
        assert f"--thumb-yellow: {colors['thumb_yellow']}" in imp_html
        assert colors["thumb_yellow"].lower() == "#ffd60a"
        assert "const BEATS =" in imp_html
        for ev in sc.incremental_layers:
            if ev.label:
                assert ev.label.upper() in imp_html


def test_audit_visuals_skips_props_on_typography_cards_and_caps_ratio() -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    inv = load_visual_invariants(repo_root=repo_root)
    raw = json.loads(
        (repo_root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json").read_text(
            encoding="utf-8"
        )
    )

    # Inject duplicate prop_ids + prop_add on a typography card -> must be skipped
    mutated = copy.deepcopy(raw)
    s3 = mutated["scenes"][2]
    s3["layout_template"] = "impact_text"
    s3.pop("layout_payload", None)
    s3["prop_ids"] = ["brain_bulb", "clock_timer", "price_tag"]
    s3["incremental_layers"].append(
        {
            "offset_sec": 8.0,
            "layer_type": "prop_add",
            "description": "Ignored prop add on impact_text",
            "prop_id": "brain_bulb",
        }
    )
    ep_skip = EpisodeScript.from_dict(mutated)
    skip_codes = {
        (v.code, v.location.split(":")[0]) for v in audit_episode_visuals(ep_skip, cfg, inv)
    }
    assert ("VIS-DUP-PROP-ADD", "scene_3") not in skip_codes
    assert ("VIS-DROPPED-BASE-PROP", "scene_3") not in skip_codes

    # Convert 20 scenes (> 25% of 63) to typography cards -> must trigger VIS-TYPO-CARD-OVERUSE
    over = copy.deepcopy(raw)
    for idx in range(1, 22):
        over["scenes"][idx]["layout_template"] = "impact_text"
    ep_over = EpisodeScript.from_dict(over)
    over_codes = {v.code for v in audit_episode_visuals(ep_over, cfg, inv)}
    assert "VIS-TYPO-CARD-OVERUSE" in over_codes


def test_ffmpeg_bgm_ducking_filtergraph_cli_and_mocked_fallback(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    audio_cfg = cfg.audio_mastering
    assert audio_cfg is not None

    fg = build_bgm_ducking_filtergraph(5.0, audio_cfg, 48000, bgm_gain_db=-10.0)
    assert "highpass=f=80,equalizer=f=1200:t=q:w=1.2:g=-3" in fg
    assert "afade=t=in:st=0:d=0.400" in fg
    assert "afade=t=out:st=2.500:d=2.500" in fg
    assert "sidechaincompress=threshold=0.025:ratio=3.5:attack=15.0:release=350.0" in fg
    assert "amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.89:level=disabled[out]" in fg

    fg_unmeasured = build_bgm_ducking_filtergraph(5.0, audio_cfg, 48000)
    assert "loudnorm=I=-24.0" in fg_unmeasured

    # CLI --no-bgm flag parses cleanly on root and tts subcommands and disables BGM resolution
    parsed = cli_mod.build_parser().parse_args(["--smoke", "--no-bgm"])
    assert parsed.no_bgm is True
    parsed_tts = cli_mod.build_parser().parse_args(
        ["tts", "--episode", "ep", "--out-dir", "out", "--no-bgm"]
    )
    assert parsed_tts.no_bgm is True
    assert cli_mod._resolve_bgm_path(cfg, use_bgm=False) is None

    # Mock ffmpeg subprocess calls to verify voice-first ordering and fallback without ffmpeg binary
    voice_wav = _write_tone_wav(tmp_path / "voice_5s.wav", 48000, tone_sec=5.0, amplitude=0.28)
    fake_bgm = tmp_path / "fake_bgm.mp3"
    fake_bgm.write_bytes(b"mock-mp3")
    calls: list[list[str]] = []
    mock_loudnorm_json = json.dumps(
        {
            "input_i": "-14.0",
            "input_tp": "-5.5",
            "input_lra": "3.0",
            "input_thresh": "-24.0",
            "target_offset": "0.0",
        }
    )

    def _fake_run_subprocess(
        cmd: list[str], *, check: bool = True
    ) -> subprocess.CompletedProcess[str]:
        calls.append(list(cmd))
        out_arg = cmd[-1]
        if out_arg != "-" and out_arg.endswith(".wav"):
            _write_tone_wav(Path(out_arg), 48000, tone_sec=5.0, amplitude=0.25)
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr=mock_loudnorm_json)

    monkeypatch.setattr(muxer_mod, "run_subprocess", _fake_run_subprocess)

    out_with_bgm = tmp_path / "master_with_bgm.wav"
    stats = master_audio_ebu_r128(voice_wav, out_with_bgm, cfg, bgm_wav=fake_bgm)
    assert stats["bgm_applied"] is True
    assert out_with_bgm.is_file()

    # Pass-1 & Pass-2 voice loudnorm must run BEFORE the -stream_loop -1 mix command
    assert "-af" in calls[0] and "loudnorm=" in calls[0][calls[0].index("-af") + 1]
    assert calls[0][-1] == "-"
    assert "-af" in calls[1] and "measured_I=" in calls[1][calls[1].index("-af") + 1]
    assert calls[1][-1].endswith("_voice_norm.wav")

    mix_cmds = [c for c in calls if "-filter_complex" in c and "-stream_loop" in c]
    assert len(mix_cmds) == 1
    mix_idx = calls.index(mix_cmds[0])
    assert mix_idx >= 2
    mix_fg = mix_cmds[0][mix_cmds[0].index("-filter_complex") + 1]
    assert "sidechaincompress=" in mix_fg
    assert "alimiter=limit=0.89:level=disabled" in mix_fg

    # Missing BGM file -> graceful warning + voice-only fallback
    calls.clear()
    missing_bgm = tmp_path / "does_not_exist.mp3"
    out_fallback = tmp_path / "master_fallback.wav"
    with caplog.at_level(logging.WARNING):
        fb_stats = master_audio_ebu_r128(voice_wav, out_fallback, cfg, bgm_wav=missing_bgm)
    assert fb_stats["bgm_applied"] is False
    assert out_fallback.is_file()
    assert not any("-filter_complex" in c for c in calls)
    assert any("BGM file not found" in rec.message for rec in caplog.records)


@pytest.mark.skipif(
    shutil.which("ffmpeg") is None,
    reason="ffmpeg binary not installed in pure-Python unit test environment",
)
def test_ffmpeg_bgm_ducking_end_to_end_loudness(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)

    # Build 5s synthetic voice WAV and synthetic BGM MP3
    voice_wav = _write_tone_wav(tmp_path / "voice_5s.wav", 48000, tone_sec=5.0, amplitude=0.28)
    bgm_mp3 = tmp_path / "synth_bgm.mp3"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=110:sample_rate=44100:duration=3.0",
            "-ac",
            "2",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "128k",
            str(bgm_mp3),
        ],
        check=True,
        capture_output=True,
    )

    out_with_bgm = tmp_path / "master_with_bgm.wav"
    stats = master_audio_ebu_r128(voice_wav, out_with_bgm, cfg, bgm_wav=bgm_mp3)
    assert stats["bgm_applied"] is True
    assert out_with_bgm.is_file()

    measured = measure_loudness_ebu_r128(out_with_bgm, cfg)
    assert measured is not None
    input_i = float(measured["input_i"])
    input_tp = float(measured["input_tp"])
    assert -15.5 <= input_i <= -12.5, f"Integrated loudness out of range: {input_i} LUFS"
    assert input_tp <= -1.0, f"True peak exceeds -1.0 dBTP: {input_tp}"

    # Missing BGM file -> graceful warning + voice-only fallback
    missing_bgm = tmp_path / "does_not_exist.mp3"
    out_fallback = tmp_path / "master_fallback.wav"
    with caplog.at_level(logging.WARNING):
        fb_stats = master_audio_ebu_r128(voice_wav, out_fallback, cfg, bgm_wav=missing_bgm)
    assert fb_stats["bgm_applied"] is False
    assert out_fallback.is_file()
    assert any("BGM file not found" in rec.message for rec in caplog.records)


def test_tts_edge_silence_trim_and_sync_safe_pause_capping(tmp_path: Path) -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    sr = 48000

    # Pure silence stays untouched
    silence = [0.0] * 1000
    trimmed_sil, lead_s, trail_s = trim_edge_silence_samples(
        silence, sr, threshold_db=-42.0, pad_sec=0.06
    )
    assert len(trimmed_sil) == len(silence)
    assert lead_s == 0.0 and trail_s == 0.0

    # 1.0s leading + 1.0s active + 1.2s trailing silence -> trims down to ~1.12s (0.06s pads)
    raw_wav = _write_tone_wav(
        tmp_path / "padded_scene.wav",
        sr,
        lead_silence_sec=1.0,
        tone_sec=1.0,
        trail_silence_sec=1.2,
        amplitude=0.30,
    )
    trimmed_wav = tmp_path / "trimmed_scene.wav"
    trim_stats = trim_edge_silence_wav(raw_wav, trimmed_wav, threshold_db=-42.0, pad_sec=0.06)
    assert trim_stats["original_duration_sec"] == pytest.approx(3.2, abs=0.01)
    assert trim_stats["trimmed_duration_sec"] == pytest.approx(1.12, abs=0.02)
    assert trim_stats["leading_trimmed_sec"] == pytest.approx(0.94, abs=0.02)
    assert trim_stats["trailing_trimmed_sec"] == pytest.approx(1.14, abs=0.02)

    # derive_scene_timing_from_wav derives timing + word timestamps strictly from trimmed duration
    ep = load_episode_script(
        repo_root / "episodes" / "ep012_limit_12_quantity_anchor" / "script.json",
        repo_root=repo_root,
    )
    sc = ep.scenes[0]
    timing, words, _ = derive_scene_timing_from_wav(
        raw_wav,
        sc,
        cfg.fps,
        start_sec=2.0,
        tail_pad_sec=0.35,
        silent_pause_sec=0.25,
        trim_threshold_db=-42.0,
        trim_pad_sec=0.06,
        trimmed_out_wav=tmp_path / "derived_trim.wav",
    )
    assert timing.speech_duration_sec == pytest.approx(1.12, abs=0.02)
    assert timing.frame_count == math.ceil((timing.speech_duration_sec + 0.35 + 0.25) * cfg.fps)
    assert timing.total_duration_sec == pytest.approx(timing.frame_count / float(cfg.fps), abs=1e-4)
    assert words
    assert words[0].start_sec >= timing.start_sec
    assert words[-1].end_sec <= timing.start_sec + timing.speech_duration_sec + 1e-4

    # Pause capping honors section_card transitions (0.40s) vs normal scenes (0.25s)
    orig_pauses = {s.scene_number: s.silent_pause_after_sec for s in ep.scenes}
    capped = cli_mod.compute_capped_scene_pauses(ep, cfg)
    assert capped[10] == pytest.approx(0.40)  # S10 -> S11 (section_card)
    assert capped[22] == pytest.approx(0.40)  # S22 -> S23 (section_card)
    assert capped[36] == pytest.approx(0.40)  # S36 -> S37 (section_card)
    assert capped[48] == pytest.approx(0.25)  # S48 -> S49 (character_prop_stage)
    assert capped[1] == pytest.approx(0.0)
    # EpisodeScript remains completely unmutated
    assert {s.scene_number: s.silent_pause_after_sec for s in ep.scenes} == orig_pauses
