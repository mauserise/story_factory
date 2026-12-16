"""Abstract TTSAdapter interface and timestamp/subtitle export utilities."""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from pathlib import Path

from scripts.core.contracts import ChannelConfig, EpisodeScript, WordTimestamp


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


class TTSAdapter(ABC):
    """Abstract contract returning (wav_path, word_timestamps) from EpisodeScript."""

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
