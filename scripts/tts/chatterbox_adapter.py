"""Chatterbox 500M / Multilingual production adapter and deterministic CI smoke TTS stub."""

from __future__ import annotations

import array
import math
import os
import wave
from pathlib import Path
from typing import Any

from scripts.core.contracts import ChannelConfig, EpisodeScript, WordTimestamp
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
        output_dir.mkdir(parents=True, exist_ok=True)
        sample_rate = self.config.voice_profile.mastering.sample_rate_hz
        spoken_density = self.config.pacing_rules.narration.breathing_space_spoken_density

        wav_path = output_dir / f"{episode.episode_id}_{language}_raw.wav"
        word_timestamps: list[WordTimestamp] = []
        samples = array.array("h")

        t_cursor = 0.0
        for scene in episode.scenes:
            if max_duration_sec is not None and t_cursor >= max_duration_sec:
                break

            remaining = None if max_duration_sec is None else max(0.0, max_duration_sec - t_cursor)
            scene_dur = (
                scene.duration_sec if remaining is None else min(scene.duration_sec, remaining)
            )
            total_scene_samples = int(round(scene_dur * sample_rate))
            scene_buf = [0.0] * total_scene_samples

            words = [w for w in scene.narration.strip().split() if w]
            if words and total_scene_samples > 0:
                lead_sec = min(0.12, scene_dur * 0.08)
                spoken_span = max(0.2, scene_dur * spoken_density - lead_sec)
                slot = spoken_span / len(words)
                word_dur = max(0.08, slot * 0.78)
                for idx, word in enumerate(words):
                    w_start = t_cursor + lead_sec + idx * slot
                    w_end = min(t_cursor + scene_dur, w_start + word_dur)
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

            t_cursor += scene_dur

            if scene.silent_pause_after_sec > 0:
                pause_sec = scene.silent_pause_after_sec
                if max_duration_sec is not None:
                    pause_sec = min(pause_sec, max(0.0, max_duration_sec - t_cursor))
                pause_samples = int(round(pause_sec * sample_rate))
                if pause_samples > 0:
                    samples.extend([0] * pause_samples)
                    t_cursor += pause_sec

        with wave.open(str(wav_path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(samples.tobytes())

        return wav_path, word_timestamps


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
        output_dir.mkdir(parents=True, exist_ok=True)
        wav_path = output_dir / f"{episode.episode_id}_{language}_raw.wav"

        chunks: list[Any] = []
        word_timestamps: list[WordTimestamp] = []
        t_cursor = 0.0

        for scene in episode.scenes:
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

            clip_dur = wav_cpu.shape[1] / float(target_sr)
            if max_duration_sec is not None and t_cursor + clip_dur > max_duration_sec:
                keep_samples = max(1, int(round((max_duration_sec - t_cursor) * target_sr)))
                wav_cpu = wav_cpu[:, :keep_samples]
                clip_dur = wav_cpu.shape[1] / float(target_sr)

            words = [w for w in text.split() if w]
            if words and clip_dur > 0:
                slot = clip_dur / len(words)
                for idx, word in enumerate(words):
                    ws = t_cursor + idx * slot
                    we = min(t_cursor + clip_dur, ws + slot * 0.85)
                    word_timestamps.append(
                        WordTimestamp(
                            word=word,
                            start_sec=round(ws, 4),
                            end_sec=round(we, 4),
                            scene_number=scene.scene_number,
                        )
                    )

            chunks.append(wav_cpu)
            t_cursor += clip_dur

            if scene.silent_pause_after_sec > 0:
                pause_sec = scene.silent_pause_after_sec
                if max_duration_sec is not None:
                    pause_sec = min(pause_sec, max(0.0, max_duration_sec - t_cursor))
                pause_samples = int(round(pause_sec * target_sr))
                if pause_samples > 0:
                    chunks.append(torch.zeros((1, pause_samples)))
                    t_cursor += pause_sec

        full_audio = torch.cat(chunks, dim=1) if chunks else torch.zeros((1, target_sr))
        torchaudio.save(str(wav_path), full_audio, target_sr)
        return wav_path, word_timestamps


def create_tts_adapter(engine: str, config: ChannelConfig) -> TTSAdapter:
    """Factory returning the requested TTSAdapter without eager GPU library imports."""
    normalized = engine.strip().lower()
    if normalized in {"smoke", "deterministic_tts_stub"}:
        return SmokeTTSAdapter(config)
    if normalized in {"chatterbox", "chatterbox_500m", "chatterbox_multilingual"}:
        return ChatterboxTTSAdapter(config)
    raise ValueError(f"Unsupported TTS engine {engine!r}; expected 'smoke' or 'chatterbox'.")
