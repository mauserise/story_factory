"""Chatterbox 500M / Multilingual production adapter and deterministic CI smoke TTS stub."""

from __future__ import annotations

import array
import math
import os
import wave
from pathlib import Path
from typing import Any

from scripts.core.contracts import (
    ChannelConfig,
    EpisodeScript,
    SceneAudioTiming,
    TTSResult,
    WordTimestamp,
)
from scripts.tts.base import TTSAdapter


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

            raw_total = active_base + scene.silent_pause_after_sec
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
                    silent_pause_sec=scene.silent_pause_after_sec,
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
    ) -> TTSResult:
        vp = self.config.voice_profile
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
            else:
                wav_cpu = torch.zeros((1, int(round(scene.duration_sec * target_sr))))

            speech_dur = wav_cpu.shape[1] / float(target_sr)
            raw_total = speech_dur + tail_pad + scene.silent_pause_after_sec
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
                    silent_pause_sec=scene.silent_pause_after_sec,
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
