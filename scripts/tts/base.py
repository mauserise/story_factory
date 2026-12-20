"""Abstract TTSAdapter interface and timestamp/subtitle export utilities."""

from __future__ import annotations

import array
import json
import math
import wave
from abc import ABC, abstractmethod
from dataclasses import asdict
from pathlib import Path

from scripts.core.contracts import (
    ChannelConfig,
    EpisodeScript,
    SceneAudioTiming,
    TTSResult,
    WordTimestamp,
)


def _format_srt_timestamp(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000.0)))
    hours, rem = divmod(ms_total, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def _format_vtt_timestamp(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000.0)))
    hours, rem = divmod(ms_total, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}.{ms:03d}"


def group_words_into_cues(
    word_timestamps: list[WordTimestamp],
    max_words_per_cue: int = 8,
    max_gap_sec: float = 0.75,
) -> list[tuple[float, float, str]]:
    """Group word timestamps into readable external soft-subtitle cues."""
    if not word_timestamps:
        return []
    cues: list[tuple[float, float, str]] = []
    bucket: list[WordTimestamp] = [word_timestamps[0]]

    for wt in word_timestamps[1:]:
        prev = bucket[-1]
        gap = wt.start_sec - prev.end_sec
        if (
            len(bucket) >= max_words_per_cue
            or wt.scene_number != prev.scene_number
            or gap > max_gap_sec
        ):
            cues.append(
                (bucket[0].start_sec, bucket[-1].end_sec, " ".join(item.word for item in bucket))
            )
            bucket = [wt]
        else:
            bucket.append(wt)

    if bucket:
        cues.append(
            (bucket[0].start_sec, bucket[-1].end_sec, " ".join(item.word for item in bucket))
        )
    return cues


def export_srt(
    word_timestamps: list[WordTimestamp],
    output_path: Path,
    max_words_per_cue: int = 8,
) -> Path:
    """Export external .srt soft subtitles from word timestamps."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cues = group_words_into_cues(word_timestamps, max_words_per_cue=max_words_per_cue)
    lines: list[str] = []
    for idx, (start_s, end_s, text) in enumerate(cues, start=1):
        lines.append(str(idx))
        lines.append(f"{_format_srt_timestamp(start_s)} --> {_format_srt_timestamp(end_s)}")
        lines.append(text)
        lines.append("")
    output_path.write_text("\n".join(lines), encoding="utf-8")
    return output_path


def export_vtt(
    word_timestamps: list[WordTimestamp],
    output_path: Path,
    max_words_per_cue: int = 8,
) -> Path:
    """Export external .vtt soft subtitles from word timestamps."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cues = group_words_into_cues(word_timestamps, max_words_per_cue=max_words_per_cue)
    lines: list[str] = ["WEBVTT", ""]
    for start_s, end_s, text in cues:
        lines.append(f"{_format_vtt_timestamp(start_s)} --> {_format_vtt_timestamp(end_s)}")
        lines.append(text)
        lines.append("")
    output_path.write_text("\n".join(lines), encoding="utf-8")
    return output_path


def write_timestamps_json(word_timestamps: list[WordTimestamp], output_path: Path) -> Path:
    """Persist word timestamps JSON for audio-first storyboard synchronization."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = [
        {
            "word": wt.word,
            "start_sec": round(wt.start_sec, 4),
            "end_sec": round(wt.end_sec, 4),
            "scene_number": wt.scene_number,
        }
        for wt in word_timestamps
    ]
    output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return output_path


def write_audio_timings_json(scene_timings: list[SceneAudioTiming], output_path: Path) -> Path:
    """Persist per-scene audio timings JSON driving dynamic video scene durations."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = [asdict(st) for st in scene_timings]
    output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return output_path


def _pad_wav_to_duration(wav_path: Path, target_duration_sec: float) -> None:
    """Append trailing digital silence to wav_path if shorter than target_duration_sec."""
    with wave.open(str(wav_path), "rb") as wf:
        nchannels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        framerate = wf.getframerate()
        nframes = wf.getnframes()
        raw_frames = wf.readframes(nframes)
    target_frames = max(1, int(round(target_duration_sec * framerate)))
    if target_frames <= nframes:
        return
    extra_frames = target_frames - nframes
    if sampwidth == 2:
        silence = array.array("h", [0] * (extra_frames * nchannels)).tobytes()
    else:
        silence = b"\x00" * (extra_frames * nchannels * sampwidth)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(nchannels)
        wf.setsampwidth(sampwidth)
        wf.setframerate(framerate)
        wf.writeframes(raw_frames + silence)


class TTSAdapter(ABC):
    """Abstract contract returning (wav_path, word_timestamps) and TTSResult from EpisodeScript."""

    def __init__(self, config: ChannelConfig) -> None:
        self.config = config

    @abstractmethod
    def synthesize(
        self,
        episode: EpisodeScript,
        output_dir: Path,
        *,
        language: str = "en",
        max_duration_sec: float | None = None,
    ) -> tuple[Path, list[WordTimestamp]]:
        """Synthesize full episode narration WAV and aligned word timestamps."""

    def synthesize_with_timings(
        self,
        episode: EpisodeScript,
        output_dir: Path,
        *,
        language: str = "en",
        max_duration_sec: float | None = None,
        pause_overrides: dict[int, float] | None = None,
    ) -> TTSResult:
        """Synthesize narration and derive frame-aligned SceneAudioTiming boundaries."""
        wav_path, timestamps = self.synthesize(
            episode,
            output_dir,
            language=language,
            max_duration_sec=max_duration_sec,
        )
        with wave.open(str(wav_path), "rb") as wf:
            wav_dur = wf.getnframes() / float(wf.getframerate())

        tail_pad = self.config.voice_profile.mastering.scene_audio_tail_pad_sec
        fps = self.config.fps
        by_scene: dict[int, list[WordTimestamp]] = {}
        for wt in timestamps:
            by_scene.setdefault(wt.scene_number, []).append(wt)

        selected_scenes = (
            [s for s in episode.scenes if s.scene_number in by_scene]
            if by_scene
            else list(episode.scenes)
        )
        if not selected_scenes:
            selected_scenes = list(episode.scenes[:1])

        scene_timings: list[SceneAudioTiming] = []
        cursor = 0.0
        for idx, scene in enumerate(selected_scenes):
            words = by_scene.get(scene.scene_number, [])
            if words:
                scene_start = words[0].start_sec
                speech_end = words[-1].end_sec
                if len(selected_scenes) == 1:
                    speech_dur = max(speech_end - min(cursor, scene_start), wav_dur)
                else:
                    speech_dur = max(0.1, speech_end - cursor)
            else:
                speech_dur = wav_dur if len(selected_scenes) == 1 else scene.duration_sec

            if idx == len(selected_scenes) - 1 and wav_dur > cursor + speech_dur:
                speech_dur = wav_dur - cursor

            eff_pause = (
                pause_overrides[scene.scene_number]
                if (pause_overrides is not None and scene.scene_number in pause_overrides)
                else scene.silent_pause_after_sec
            )
            raw_total = speech_dur + tail_pad + eff_pause
            frame_count = max(1, math.ceil(raw_total * fps))
            exact_dur = frame_count / float(fps)
            scene_timings.append(
                SceneAudioTiming(
                    scene_number=scene.scene_number,
                    start_sec=round(cursor, 6),
                    speech_duration_sec=round(speech_dur, 6),
                    tail_pad_sec=tail_pad,
                    silent_pause_sec=eff_pause,
                    total_duration_sec=round(exact_dur, 6),
                    frame_count=frame_count,
                )
            )
            cursor += exact_dur

        _pad_wav_to_duration(wav_path, cursor)
        return TTSResult(
            wav_path=wav_path,
            word_timestamps=timestamps,
            scene_timings=scene_timings,
            total_duration_sec=round(cursor, 6),
        )

