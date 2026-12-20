"""Chatterbox 500M / Multilingual production adapter and deterministic CI smoke TTS stub."""

from __future__ import annotations

import array
import math
import os
import wave
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from scripts.core.config_loader import load_audio_mastering_config
from scripts.core.contracts import (
    ChannelConfig,
    EpisodeScript,
    Scene,
    SceneAudioTiming,
    TTSResult,
    WordTimestamp,
)
from scripts.tts.base import TTSAdapter


def trim_edge_silence_samples(
    samples: Sequence[float],
    sample_rate: int,
    *,
    threshold_db: float,
    pad_sec: float,
) -> tuple[list[float], float, float]:
    """Trim leading/trailing silence below threshold_db while retaining pad_sec."""
    total = len(samples)
    if total == 0:
        return [], 0.0, 0.0

    threshold_amp = 10.0 ** (threshold_db / 20.0)
    pad_samples = max(0, int(round(pad_sec * sample_rate)))

    first_idx: int | None = None
    last_idx: int | None = None
    for idx, val in enumerate(samples):
        if abs(val) >= threshold_amp:
            if first_idx is None:
                first_idx = idx
            last_idx = idx

    if first_idx is None or last_idx is None:
        return list(samples), 0.0, 0.0

    start = max(0, first_idx - pad_samples)
    end = min(total, last_idx + 1 + pad_samples)
    inv_sr = 1.0 / float(sample_rate)
    return list(samples[start:end]), start * inv_sr, (total - end) * inv_sr


def trim_edge_silence_wav(
    input_wav: Path,
    output_wav: Path,
    *,
    threshold_db: float,
    pad_sec: float,
) -> dict[str, float]:
    """Trim leading/trailing dead silence below threshold_db on a 16-bit PCM WAV."""
    with wave.open(str(input_wav), "rb") as wf:
        nchannels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        framerate = wf.getframerate()
        nframes = wf.getnframes()
        raw_bytes = wf.readframes(nframes)

    if sampwidth != 2:
        raise ValueError(f"Expected 16-bit PCM WAV (sampwidth=2), got sampwidth={sampwidth}")

    samples = array.array("h")
    samples.frombytes(raw_bytes)
    if nchannels == 1:
        env = [abs(s) / 32768.0 for s in samples]
    else:
        env = [
            max(abs(samples[f * nchannels + ch]) for ch in range(nchannels)) / 32768.0
            for f in range(nframes)
        ]

    threshold_amp = 10.0 ** (threshold_db / 20.0)
    pad_frames = max(0, int(round(pad_sec * framerate)))
    first_idx: int | None = None
    last_idx: int | None = None
    for idx, amp in enumerate(env):
        if amp >= threshold_amp:
            if first_idx is None:
                first_idx = idx
            last_idx = idx

    if first_idx is None or last_idx is None:
        start_frame = 0
        end_frame = nframes
    else:
        start_frame = max(0, first_idx - pad_frames)
        end_frame = min(nframes, last_idx + 1 + pad_frames)

    trimmed = samples[start_frame * nchannels : end_frame * nchannels]
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(output_wav), "wb") as wf:
        wf.setnchannels(nchannels)
        wf.setsampwidth(sampwidth)
        wf.setframerate(framerate)
        wf.writeframes(trimmed.tobytes())

    inv_sr = 1.0 / float(framerate)
    return {
        "original_duration_sec": round(nframes * inv_sr, 6),
        "trimmed_duration_sec": round((end_frame - start_frame) * inv_sr, 6),
        "leading_trimmed_sec": round(start_frame * inv_sr, 6),
        "trailing_trimmed_sec": round((nframes - end_frame) * inv_sr, 6),
    }


def trim_edge_silence_tensor(
    wav_tensor: Any,
    sample_rate: int,
    *,
    threshold_db: float,
    pad_sec: float,
) -> tuple[Any, float, float]:
    """Trim leading/trailing silence below threshold_db on a (C, N) float torch tensor."""
    total = int(wav_tensor.shape[-1])
    if total == 0:
        return wav_tensor, 0.0, 0.0

    threshold_amp = 10.0 ** (threshold_db / 20.0)
    pad_samples = max(0, int(round(pad_sec * sample_rate)))
    active_mask = wav_tensor.abs().max(dim=0).values >= threshold_amp
    active_idx = active_mask.nonzero(as_tuple=False)
    if active_idx.numel() == 0:
        return wav_tensor, 0.0, 0.0

    first_idx = int(active_idx[0].item())
    last_idx = int(active_idx[-1].item())
    start = max(0, first_idx - pad_samples)
    end = min(total, last_idx + 1 + pad_samples)
    inv_sr = 1.0 / float(sample_rate)
    return wav_tensor[:, start:end], start * inv_sr, (total - end) * inv_sr


def derive_scene_timing_from_wav(
    wav_path: Path,
    scene: Scene,
    fps: int,
    *,
    start_sec: float,
    tail_pad_sec: float,
    silent_pause_sec: float,
    trim_threshold_db: float,
    trim_pad_sec: float,
    trimmed_out_wav: Path | None = None,
) -> tuple[SceneAudioTiming, list[WordTimestamp], dict[str, float]]:
    """Trim edge silence from a scene WAV first, then derive locked timing and timestamps."""
    out_path = trimmed_out_wav if trimmed_out_wav is not None else wav_path
    trim_stats = trim_edge_silence_wav(
        wav_path,
        out_path,
        threshold_db=trim_threshold_db,
        pad_sec=trim_pad_sec,
    )
    speech_dur = trim_stats["trimmed_duration_sec"]
    raw_total = speech_dur + tail_pad_sec + silent_pause_sec
    frame_count = max(1, math.ceil(raw_total * fps))
    exact_dur = frame_count / float(fps)

    words = [w for w in scene.narration.strip().split() if w]
    timestamps: list[WordTimestamp] = []
    if words and speech_dur > 0.0:
        slot = speech_dur / len(words)
        for idx, word in enumerate(words):
            ws = start_sec + idx * slot
            we = min(start_sec + speech_dur, ws + slot * 0.85)
            timestamps.append(
                WordTimestamp(
                    word=word,
                    start_sec=round(ws, 4),
                    end_sec=round(we, 4),
                    scene_number=scene.scene_number,
                )
            )

    timing = SceneAudioTiming(
        scene_number=scene.scene_number,
        start_sec=round(start_sec, 6),
        speech_duration_sec=round(speech_dur, 6),
        tail_pad_sec=tail_pad_sec,
        silent_pause_sec=silent_pause_sec,
        total_duration_sec=round(exact_dur, 6),
        frame_count=frame_count,
    )
    return timing, timestamps, trim_stats


class SmokeTTSAdapter(TTSAdapter):
    """Pure-Python deterministic WAV + word-timestamp synthesizer for CI and CPU VM tests."""

    def synthesize(
        self,
        episode: EpisodeScript,
        output_dir: Path,
        *,
        language: str = "en",
        max_duration_sec: float | None = None,
    ) -> tuple[Path, list[WordTimestamp]]:
        res = self.synthesize_with_timings(
            episode,
            output_dir,
            language=language,
            max_duration_sec=max_duration_sec,
        )
        return res.wav_path, res.word_timestamps

    def synthesize_with_timings(
        self,
        episode: EpisodeScript,
        output_dir: Path,
        *,
        language: str = "en",
        max_duration_sec: float | None = None,
        pause_overrides: dict[int, float] | None = None,
    ) -> TTSResult:
        output_dir.mkdir(parents=True, exist_ok=True)
        sample_rate = self.config.voice_profile.mastering.sample_rate_hz
        tail_pad = self.config.voice_profile.mastering.scene_audio_tail_pad_sec
        spoken_density = self.config.pacing_rules.narration.breathing_space_spoken_density
        fps = self.config.fps

        wav_path = output_dir / f"{episode.episode_id}_{language}_raw.wav"
        word_timestamps: list[WordTimestamp] = []
        scene_timings: list[SceneAudioTiming] = []
        samples = array.array("h")

        t_cursor = 0.0
        for scene in episode.scenes:
            # Never truncate an active sentence mid-word; stop cleanly at scene boundaries.
            if max_duration_sec is not None and t_cursor >= max_duration_sec:
                break

            words = [w for w in scene.narration.strip().split() if w]
            speech_dur = (
                max(0.25, scene.duration_sec * spoken_density)
                if words
                else 0.0
            )
            if words and speech_dur + tail_pad < scene.duration_sec:
                active_base = scene.duration_sec
            else:
                active_base = max(scene.duration_sec, speech_dur + tail_pad)

            eff_pause = (
                pause_overrides[scene.scene_number]
                if (pause_overrides is not None and scene.scene_number in pause_overrides)
                else scene.silent_pause_after_sec
            )
            raw_total = active_base + eff_pause
            frame_count = max(1, math.ceil(raw_total * fps))
            exact_dur = frame_count / float(fps)
            total_scene_samples = int(round(exact_dur * sample_rate))
            scene_buf = [0.0] * total_scene_samples

            if words and total_scene_samples > 0:
                lead_sec = min(0.10, active_base * 0.06)
                spoken_span = max(0.2, min(speech_dur, active_base - tail_pad) - lead_sec)
                slot = spoken_span / len(words)
                word_dur = max(0.08, slot * 0.78)
                for idx, word in enumerate(words):
                    w_start = t_cursor + lead_sec + idx * slot
                    w_end = min(t_cursor + lead_sec + spoken_span, w_start + word_dur)
                    if w_end <= w_start:
                        continue
                    word_timestamps.append(
                        WordTimestamp(
                            word=word,
                            start_sec=round(w_start, 4),
                            end_sec=round(w_end, 4),
                            scene_number=scene.scene_number,
                        )
                    )
                    rel_start = int(round((w_start - t_cursor) * sample_rate))
                    rel_end = min(total_scene_samples, int(round((w_end - t_cursor) * sample_rate)))
                    span = max(1, rel_end - rel_start)
                    base_freq = 185.0 + ((idx + scene.scene_number) % 5) * 18.0
                    for s_idx in range(rel_start, rel_end):
                        pos = (s_idx - rel_start) / float(span)
                        env = math.sin(math.pi * pos) ** 0.65
                        t_val = s_idx / float(sample_rate)
                        tone = 0.72 * math.sin(2.0 * math.pi * base_freq * t_val) + 0.28 * math.sin(
                            2.0 * math.pi * (base_freq * 2.0) * t_val
                        )
                        scene_buf[s_idx] = 0.16 * env * tone

            for val in scene_buf:
                clamped = max(-0.99, min(0.99, val))
                samples.append(int(clamped * 32767.0))

            scene_timings.append(
                SceneAudioTiming(
                    scene_number=scene.scene_number,
                    start_sec=round(t_cursor, 6),
                    speech_duration_sec=round(speech_dur, 6),
                    tail_pad_sec=round(max(tail_pad, active_base - speech_dur), 6),
                    silent_pause_sec=eff_pause,
                    total_duration_sec=round(exact_dur, 6),
                    frame_count=frame_count,
                )
            )
            t_cursor += exact_dur

        with wave.open(str(wav_path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(samples.tobytes())

        return TTSResult(
            wav_path=wav_path,
            word_timestamps=word_timestamps,
            scene_timings=scene_timings,
            total_duration_sec=round(t_cursor, 6),
        )


class ChatterboxTTSAdapter(TTSAdapter):
    """Production MIT Chatterbox 500M / Chatterbox Multilingual adapter for Kaggle T4 x2 GPU."""

    PROSODY_BY_BLOCK_ROLE: dict[str, tuple[float, float]] = {
        "hook": (0.62, 0.45),
        "opening_dilemma": (0.52, 0.50),
        "value_beat_1": (0.48, 0.52),
        "midroll_cta_optional": (0.50, 0.50),
        "value_beat_2": (0.54, 0.50),
        "value_beat_3": (0.56, 0.48),
        "act3_hidden_layer_twist": (0.64, 0.44),
        "act3_opening_character_callback": (0.58, 0.48),
        "act3_practical_shift": (0.50, 0.54),
        "end_screen_bridge": (0.52, 0.50),
    }

    def __init__(self, config: ChannelConfig) -> None:
        super().__init__(config)
        vp = config.voice_profile
        if vp.allow_real_person_voice_cloning:
            raise ValueError("GATE-07 violation: allow_real_person_voice_cloning must be false")
        if (
            not vp.watermark_policy.preserve_perth_watermark
            or vp.watermark_policy.allow_watermark_stripping
        ):
            raise ValueError("GATE-09 violation: Resemble PerTh watermark must be preserved")

    def synthesize(
        self,
        episode: EpisodeScript,
        output_dir: Path,
        *,
        language: str = "en",
        max_duration_sec: float | None = None,
    ) -> tuple[Path, list[WordTimestamp]]:
        res = self.synthesize_with_timings(
            episode,
            output_dir,
            language=language,
            max_duration_sec=max_duration_sec,
        )
        return res.wav_path, res.word_timestamps

    def synthesize_with_timings(
        self,
        episode: EpisodeScript,
        output_dir: Path,
        *,
        language: str = "en",
        max_duration_sec: float | None = None,
        pause_overrides: dict[int, float] | None = None,
    ) -> TTSResult:
        vp = self.config.voice_profile
        audio_cfg = self.config.audio_mastering or load_audio_mastering_config(
            repo_root=self.config.repo_root
        )
        os.environ.setdefault("OMP_NUM_THREADS", str(vp.worker_num_threads))
        os.environ.setdefault("OPENBLAS_NUM_THREADS", str(vp.worker_num_threads))
        os.environ.setdefault("MKL_NUM_THREADS", str(vp.worker_num_threads))

        # Lazy imports so CPU CI / Dev VM never imports or allocates torch/chatterbox
        try:
            import torch
            import torchaudio

            if language == "en":
                from chatterbox.tts import ChatterboxTTS as ModelCls
            else:
                from chatterbox.mtl_tts import ChatterboxMultilingualTTS as ModelCls
        except ImportError as exc:
            raise RuntimeError(
                "ChatterboxTTSAdapter requires torch, torchaudio, and chatterbox-tts "
                "(install requirements-kaggle.txt on Kaggle T4 x2 GPU). "
                "Use '--tts smoke' in CPU CI/VM environments."
            ) from exc

        if not torch.cuda.is_available():
            raise RuntimeError(
                "ChatterboxTTSAdapter requires a CUDA GPU (Kaggle T4 x2). "
                "Use '--tts smoke' for deterministic CPU smoke renders."
            )

        torch.set_num_threads(vp.worker_num_threads)
        device = "cuda"
        model: Any = ModelCls.from_pretrained(device=device)
        target_sr = vp.mastering.sample_rate_hz
        tail_pad = vp.mastering.scene_audio_tail_pad_sec
        fps = self.config.fps
        output_dir.mkdir(parents=True, exist_ok=True)
        wav_path = output_dir / f"{episode.episode_id}_{language}_raw.wav"

        chunks: list[Any] = []
        word_timestamps: list[WordTimestamp] = []
        scene_timings: list[SceneAudioTiming] = []
        t_cursor = 0.0

        for scene in episode.scenes:
            # Never slice a sentence mid-word; stop only between whole scenes.
            if max_duration_sec is not None and t_cursor >= max_duration_sec:
                break

            text = scene.narration.strip()
            exaggeration, cfg_weight = (
                self.PROSODY_BY_BLOCK_ROLE.get(scene.block_role, (0.50, 0.50))
                if vp.modulate_emotional_prosody
                else (0.50, 0.50)
            )
            if text:
                gen_kwargs: dict[str, Any] = {
                    "exaggeration": exaggeration,
                    "cfg_weight": cfg_weight,
                }
                if language != "en":
                    gen_kwargs["language_id"] = language
                # Generic non-cloned voice synthesis; Resemble PerTh watermark left intact
                wav_tensor = model.generate(text, **gen_kwargs)
                if wav_tensor.dim() == 1:
                    wav_tensor = wav_tensor.unsqueeze(0)
                if model.sr != target_sr:
                    wav_tensor = torchaudio.functional.resample(wav_tensor, model.sr, target_sr)
                wav_cpu = wav_tensor[:1, :].detach().cpu()
                # Trim dead leading/trailing silence BEFORE computing duration & timestamps.
                wav_cpu, _, _ = trim_edge_silence_tensor(
                    wav_cpu,
                    target_sr,
                    threshold_db=audio_cfg.trim_tts_edge_silence_db,
                    pad_sec=audio_cfg.trim_tts_edge_pad_sec,
                )
            else:
                wav_cpu = torch.zeros((1, int(round(scene.duration_sec * target_sr))))

            speech_dur = wav_cpu.shape[1] / float(target_sr)
            eff_pause = (
                pause_overrides[scene.scene_number]
                if (pause_overrides is not None and scene.scene_number in pause_overrides)
                else scene.silent_pause_after_sec
            )
            raw_total = speech_dur + tail_pad + eff_pause
            frame_count = max(1, math.ceil(raw_total * fps))
            exact_dur = frame_count / float(fps)

            words = [w for w in text.split() if w]
            if words and speech_dur > 0:
                slot = speech_dur / len(words)
                for idx, word in enumerate(words):
                    ws = t_cursor + idx * slot
                    we = min(t_cursor + speech_dur, ws + slot * 0.85)
                    word_timestamps.append(
                        WordTimestamp(
                            word=word,
                            start_sec=round(ws, 4),
                            end_sec=round(we, 4),
                            scene_number=scene.scene_number,
                        )
                    )

            chunks.append(wav_cpu)
            target_samples = int(round(exact_dur * target_sr))
            pad_samples = max(0, target_samples - wav_cpu.shape[1])
            if pad_samples > 0:
                chunks.append(torch.zeros((1, pad_samples)))

            scene_timings.append(
                SceneAudioTiming(
                    scene_number=scene.scene_number,
                    start_sec=round(t_cursor, 6),
                    speech_duration_sec=round(speech_dur, 6),
                    tail_pad_sec=tail_pad,
                    silent_pause_sec=eff_pause,
                    total_duration_sec=round(exact_dur, 6),
                    frame_count=frame_count,
                )
            )
            t_cursor += exact_dur

        full_audio = torch.cat(chunks, dim=1) if chunks else torch.zeros((1, target_sr))
        torchaudio.save(str(wav_path), full_audio, target_sr)
        return TTSResult(
            wav_path=wav_path,
            word_timestamps=word_timestamps,
            scene_timings=scene_timings,
            total_duration_sec=round(t_cursor, 6),
        )



def create_tts_adapter(engine: str, config: ChannelConfig) -> TTSAdapter:
    """Factory returning the requested TTSAdapter without eager GPU library imports."""
    normalized = engine.strip().lower()
    if normalized in {"smoke", "deterministic_tts_stub"}:
        return SmokeTTSAdapter(config)
    if normalized in {"chatterbox", "chatterbox_500m", "chatterbox_multilingual"}:
        return ChatterboxTTSAdapter(config)
    raise ValueError(f"Unsupported TTS engine {engine!r}; expected 'smoke' or 'chatterbox'.")
