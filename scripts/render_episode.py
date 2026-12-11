#!/usr/bin/env python3
"""
render_episode.py — $0 Kaggle / Local FFmpeg Episode Render & Audio Mastering Engine.

Canonical defaults (ep07+ stability & clean audio):
  - Zero Frame Wobble (Rock-Steady Static Framing):
      Renders static illustrations rock-steady at crisp 1920x1080 with ZERO zoompan /
      Ken Burns micro-zoom or periodic scale-punch wobble by default. (Legacy Ken Burns /
      anti-freeze punch-in remain opt-in via --enable-ken-burns / --enable-pacing-guard.)
  - Zero Transition SFX by Default:
      Transition SFX (pop, whoosh, chime, tick, smash_cut) are completely OFF by default
      (0 SFX hits mixed) unless explicitly opted in via --enable-sfx. Keeps voice mastering
      (loudnorm I=-15:TP=-1.5:LRA=11), dead-air trimming (<= 0.30s, chapter seams <= 0.45s,
      guillotine cuts <= 0.05s), voice-first 0:00-0:20 hook, and optional soft ducked BGM
      (-24 dB to -28 dB via sidechaincompress) clean.
  - Final-15s End-Screen Safe Margin:
      Applies a clean upper-center safe-frame scaling/offset on the final 15 seconds so
      narrator & key visuals clear YouTube's End-Screen card zones.

Hardware acceleration:
  Auto-detects NVIDIA GPU NVENC (h264_nvenc via 1-frame probe) and falls back cleanly
  to CPU libx264 when running on CPU-only machines.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Ensure sibling scripts/ imports work regardless of current working directory
SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from generate_sfx_pack import generate_sfx_pack  # noqa: E402

CANVAS_W = 1920
CANVAS_H = 1080
DEFAULT_FPS = 30
DEFAULT_SAMPLE_RATE = 48000

# Maps 04_scenes.csv sfx_tag values to our 5 procedural WAV assets
SFX_TAG_MAP: Dict[str, str] = {
    "pop": "pop.wav",
    "whoosh": "whoosh.wav",
    "paper_flip": "whoosh.wav",
    "tension_riser": "whoosh.wav",
    "chime": "chime.wav",
    "cash_register": "chime.wav",
    "tick": "tick.wav",
    "clock_tick": "tick.wav",
    "click": "tick.wav",
    "pen_scribble": "tick.wav",
    "heartbeat": "tick.wav",
    "smash_cut": "smash_cut.wav",
    "impact_hit": "smash_cut.wav",
    "thud": "smash_cut.wav",
    "record_scratch": "smash_cut.wav",
    "stamp": "smash_cut.wav",
    "glitch": "smash_cut.wav",
}

SFX_GAIN_DB: Dict[str, float] = {
    "pop.wav": -10.0,
    "whoosh.wav": -11.0,
    "chime.wav": -12.0,
    "tick.wav": -13.0,
    "smash_cut.wav": -6.0,
}

REQUIRED_SFX_FILES = (
    "pop.wav",
    "whoosh.wav",
    "chime.wav",
    "tick.wav",
    "smash_cut.wav",
    "bgm_bed.wav",
)


@dataclass
class ScenePlan:
    scene_num: int
    visual_type: str
    camera_motion: str
    start_s: float
    duration_s: float
    gap_after_s: float
    is_guillotine: bool
    is_chapter_seam: bool
    bgm_silence_drop: bool
    sfx_tag: str
    sfx_file: Optional[str]
    anti_freeze_beats: int
    narration_words: int


def _require_binary(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise RuntimeError(f"Required binary '{name}' not found on PATH.")
    return path


def detect_video_encoder(preference: str = "auto") -> Tuple[str, List[str]]:
    """
    Probe working NVIDIA h264_nvenc on GPU hosts (e.g. Kaggle T4/P100);
    automatically fall back to CPU libx264 when NVENC is unavailable.
    """
    _require_binary("ffmpeg")
    if preference == "cpu":
        return "libx264", ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p"]

    probe_cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        "color=c=black:s=256x256:d=0.1:r=30",
        "-c:v",
        "h264_nvenc",
        "-f",
        "null",
        "-",
    ]
    probe = subprocess.run(probe_cmd, capture_output=True, text=True)
    if probe.returncode == 0:
        return "h264_nvenc", [
            "-c:v",
            "h264_nvenc",
            "-preset",
            "p4",
            "-rc",
            "vbr",
            "-cq",
            "20",
            "-pix_fmt",
            "yuv420p",
        ]

    if preference == "nvenc":
        raise RuntimeError(
            "Requested --encoder nvenc, but h264_nvenc probe failed on this machine: "
            f"{probe.stderr.strip()}"
        )
    return "libx264", ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p"]


def probe_media(path: Path) -> dict:
    """Inspect duration and streams of a media file using ffprobe."""
    _require_binary("ffprobe")
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe failed on {path}: {proc.stderr.strip()}")
    return json.loads(proc.stdout)


def probe_duration(path: Path) -> float:
    info = probe_media(path)
    dur = info.get("format", {}).get("duration")
    if dur is not None:
        return float(dur)
    for st in info.get("streams", []):
        if st.get("duration") is not None:
            return float(st["duration"])
    raise RuntimeError(f"Could not determine media duration for {path}")


def ensure_sfx_pack(sfx_dir: Path) -> Path:
    """Ensure all required procedural WAV assets exist in sfx_dir; synthesize on demand if missing."""
    sfx_dir.mkdir(parents=True, exist_ok=True)
    missing = [name for name in REQUIRED_SFX_FILES if not (sfx_dir / name).is_file()]
    if missing:
        generate_sfx_pack(out_dir=sfx_dir, sample_rate=DEFAULT_SAMPLE_RATE, bgm_duration=32.0)
    return sfx_dir


def _estimate_scene_duration_s(narration: str, tts_rate: str) -> float:
    """Estimate spoken scene duration in seconds (~150 WPM baseline adjusted for tts_rate)."""
    words = len([w for w in narration.strip().split() if w])
    base_wpm = 152.0
    m = re.search(r"([+-]?\d+)\s*%", tts_rate or "")
    if m:
        pct = max(-30, min(40, int(m.group(1))))
        base_wpm *= 1.0 + (pct / 100.0)
    return max(1.1, round((words / base_wpm) * 60.0, 2))


def compute_anti_freeze_beats(
    duration_s: float,
    start_s: float,
    visual_type: str,
    anti_freeze_sec: float = 3.8,
    hook_window_sec: float = 20.0,
    hook_max_beat_sec: float = 2.4,
    enable_ken_burns: bool = False,
) -> int:
    """
    Static scene beat count:
    - Default (enable_ken_burns=False): always returns 1 (rock-steady 1920x1080 static frame,
      zero zoompan/Ken Burns sub-pixel wobble).
    - Opt-in (enable_ken_burns=True): legacy anti-freeze mid-scene punch-in splitting.
    """
    if not enable_ken_burns or visual_type != "scene":
        return 1
    limit = hook_max_beat_sec if start_s < hook_window_sec else anti_freeze_sec
    if duration_s < limit:
        return 1
    # Divide so every sub-beat stays strictly below limit
    return max(2, int(math.ceil(duration_s / (limit - 0.15))))


def load_episode_plan(
    episode_dir: Path,
    audio_dir: Optional[Path] = None,
    max_dead_air: float = 0.30,
    chapter_seam_cap: float = 0.45,
    guillotine_gap: float = 0.05,
    anti_freeze_sec: float = 3.8,
    hook_window_sec: float = 20.0,
    hook_max_beat_sec: float = 2.4,
    enable_ken_burns: bool = False,
    enable_sfx: bool = False,
) -> List[ScenePlan]:
    """Parse 04_scenes.csv and compute deterministic pacing, dead-air caps, and optional SFX triggers."""
    csv_path = episode_dir / "04_scenes.csv"
    if not csv_path.is_file():
        raise FileNotFoundError(f"Missing scene manifest: {csv_path}")

    plans: List[ScenePlan] = []
    cursor_s = 0.0

    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            raw_num = (row.get("global_scene_number") or "").strip()
            if not raw_num.isdigit():
                continue
            scene_num = int(raw_num)
            narration = (row.get("narration_part") or "").strip()
            tts_rate = (row.get("tts_rate") or "").strip()
            visual_type = (row.get("visual_type") or "scene").strip().lower()
            camera_motion = (row.get("camera_motion") or "static").strip().lower()
            sfx_tag = (row.get("sfx_tag") or "none").strip().lower()
            audio_cue = (row.get("audio_cue") or "").strip().lower()
            pause_ms_raw = (row.get("pause_ms") or "0").strip()
            pause_ms = int(pause_ms_raw) if pause_ms_raw.isdigit() else 0

            # Measure real audio file duration if audio_dir provided
            dur_s: Optional[float] = None
            if audio_dir is not None:
                audio_file = _find_scene_asset(audio_dir, scene_num, (".wav", ".mp3", ".m4a", ".flac"))
                if audio_file is not None:
                    dur_s = probe_duration(audio_file)
            if dur_s is None:
                dur_s = _estimate_scene_duration_s(narration, tts_rate)

            # Guillotine cut detection (retains crisp 0.05s cut gap; SFX opt-in only)
            is_guillotine = (
                "guillotine" in audio_cue
                or "hard cut" in audio_cue
                or (sfx_tag in ("smash_cut", "impact_hit") and 18.0 <= cursor_s <= 40.0)
            )
            is_chapter_seam = pause_ms >= 300 and not is_guillotine
            bgm_silence_drop = "silence drop" in audio_cue or "hard cut" in audio_cue

            # Dead-air cap logic (transition SFX completely OFF by default unless enable_sfx=True)
            if is_guillotine:
                gap_after_s = guillotine_gap
                sfx_file = "smash_cut.wav" if enable_sfx else None
            elif is_chapter_seam:
                gap_after_s = min(pause_ms / 1000.0, chapter_seam_cap)
                sfx_file = SFX_TAG_MAP.get(sfx_tag) if enable_sfx else None
            else:
                gap_after_s = min(max(0.08, pause_ms / 1000.0 if pause_ms > 0 else 0.16), max_dead_air)
                sfx_file = SFX_TAG_MAP.get(sfx_tag) if enable_sfx else None

            beats = compute_anti_freeze_beats(
                duration_s=dur_s,
                start_s=cursor_s,
                visual_type=visual_type,
                anti_freeze_sec=anti_freeze_sec,
                hook_window_sec=hook_window_sec,
                hook_max_beat_sec=hook_max_beat_sec,
                enable_ken_burns=enable_ken_burns,
            )

            plans.append(
                ScenePlan(
                    scene_num=scene_num,
                    visual_type=visual_type,
                    camera_motion=camera_motion,
                    start_s=round(cursor_s, 3),
                    duration_s=round(dur_s, 3),
                    gap_after_s=round(gap_after_s, 3),
                    is_guillotine=is_guillotine,
                    is_chapter_seam=is_chapter_seam,
                    bgm_silence_drop=bgm_silence_drop,
                    sfx_tag=sfx_tag,
                    sfx_file=sfx_file,
                    anti_freeze_beats=beats,
                    narration_words=len(narration.split()),
                )
            )
            cursor_s += dur_s + gap_after_s

    return plans


def _find_scene_asset(directory: Path, scene_num: int, exts: Tuple[str, ...]) -> Optional[Path]:
    """Locate per-scene visual or audio asset across common naming conventions."""
    stems = (
        f"S{scene_num:03d}",
        f"s{scene_num:03d}",
        f"scene_{scene_num:03d}",
        f"motion_{scene_num:03d}",
        f"{scene_num:03d}",
        f"S{scene_num}",
        f"{scene_num}",
    )
    for stem in stems:
        for ext in exts:
            candidate = directory / f"{stem}{ext}"
            if candidate.is_file():
                return candidate
    return None


def _detect_silence_spans(media_path: Path, noise_db: float = -42.0, min_dur: float = 0.30) -> List[Tuple[float, float]]:
    """Use FFmpeg silencedetect to identify silent gaps exceeding min_dur seconds."""
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-i",
        str(media_path),
        "-af",
        f"silencedetect=noise={noise_db}dB:d={min_dur:.3f}",
        "-f",
        "null",
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    spans: List[Tuple[float, float]] = []
    cur_start: Optional[float] = None
    for line in proc.stderr.splitlines():
        ms = re.search(r"silence_start:\s*([0-9.]+)", line)
        if ms:
            cur_start = float(ms.group(1))
        me = re.search(r"silence_end:\s*([0-9.]+)", line)
        if me and cur_start is not None:
            end_val = float(me.group(1))
            if end_val > cur_start:
                spans.append((cur_start, end_val))
            cur_start = None
    return spans


def _trim_master_dead_air(
    input_video: Path,
    out_video: Path,
    max_dead_air: float,
    encoder_args: List[str],
    fps: int,
) -> Tuple[Path, int]:
    """
    Trim internal dead-air runs > max_dead_air in lockstep on both video & audio
    so A/V sync remains exact while eliminating dead-air pockets > 0.30s.
    """
    total_dur = probe_duration(input_video)
    spans = _detect_silence_spans(input_video, noise_db=-42.0, min_dur=max_dead_air + 0.04)
    # Keep only internal gaps where removing excess > max_dead_air makes a real cut
    excess_cuts: List[Tuple[float, float]] = []
    for s_start, s_end in spans:
        if s_start < 0.05 or s_end > total_dur - 0.05:
            continue
        if (s_end - s_start) > max_dead_air + 0.04:
            # Retain max_dead_air of the pause, cut the surplus
            excess_cuts.append((s_start + max_dead_air, s_end))

    if not excess_cuts:
        return input_video, 0

    keep_segments: List[Tuple[float, float]] = []
    cursor = 0.0
    for c_start, c_end in excess_cuts:
        if c_start > cursor + 0.02:
            keep_segments.append((cursor, c_start))
        cursor = c_end
    if total_dur > cursor + 0.02:
        keep_segments.append((cursor, total_dur))

    if len(keep_segments) <= 1:
        return input_video, 0

    filter_parts: List[str] = []
    concat_inputs: List[str] = []
    for idx, (seg_s, seg_e) in enumerate(keep_segments):
        filter_parts.append(
            f"[0:v]trim=start={seg_s:.3f}:end={seg_e:.3f},setpts=PTS-STARTPTS[v{idx}]"
        )
        filter_parts.append(
            f"[0:a]atrim=start={seg_s:.3f}:end={seg_e:.3f},asetpts=PTS-STARTPTS[a{idx}]"
        )
        concat_inputs.append(f"[v{idx}][a{idx}]")

    filter_parts.append(
        "".join(concat_inputs) + f"concat=n={len(keep_segments)}:v=1:a=1[vcat][acat]"
    )

    cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(input_video),
        "-filter_complex",
        ";".join(filter_parts),
        "-map",
        "[vcat]",
        "-map",
        "[acat]",
        "-r",
        str(fps),
        *encoder_args,
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-ar",
        str(DEFAULT_SAMPLE_RATE),
        "-ac",
        "2",
        str(out_video),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"Dead-air trim pass failed: {proc.stderr.strip()}")
    return out_video, len(excess_cuts)


def _build_static_scene_cmd(
    image_path: Path,
    out_clip: Path,
    duration_s: float,
    beats: int,
    camera_motion: str,
    fps: int,
    encoder_args: List[str],
    enable_ken_burns: bool = False,
) -> List[str]:
    """
    Build the FFmpeg command for a static illustration clip.
    - Default (enable_ken_burns=False): rock-steady crisp 1920x1080 frame with ZERO zoompan,
      ZERO pan/scale jitter, and ZERO sub-pixel wobble.
    - Opt-in (enable_ken_burns=True): legacy Ken Burns micro-zoom + mid-scene punch-in.
    """
    if not enable_ken_burns:
        vf = (
            f"scale={CANVAS_W}:{CANVAS_H}:force_original_aspect_ratio=decrease,"
            f"pad={CANVAS_W}:{CANVAS_H}:(ow-iw)/2:(oh-ih)/2:color=#141923,setsar=1"
        )
        return [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-loop",
            "1",
            "-i",
            str(image_path),
            "-vf",
            vf,
            "-t",
            f"{duration_s:.3f}",
            "-r",
            str(fps),
            *encoder_args,
            str(out_clip),
        ]

    beat_dur = duration_s / float(max(1, beats))
    beat_frames = max(2, int(round(beat_dur * fps)))

    filter_parts: List[str] = []
    concat_labels: List[str] = []

    for b in range(beats):
        # Alternate base Ken Burns (1.00 -> 1.045) and mid-scene punch-in (1.08 -> 1.11)
        if b % 2 == 0:
            z_start = 1.00 if camera_motion != "static_punch" else 1.03
            z_step = 0.045 / float(beat_frames)
            if camera_motion == "pan_lr":
                x_expr = f"(iw-iw/zoom)*on/{beat_frames}"
                y_expr = "ih/2-(ih/zoom/2)"
            elif camera_motion == "pan_rl":
                x_expr = f"(iw-iw/zoom)*(1-on/{beat_frames})"
                y_expr = "ih/2-(ih/zoom/2)"
            else:
                x_expr = "iw/2-(iw/zoom/2)"
                y_expr = "ih/2-(ih/zoom/2)"
        else:
            # Mid-scene punch-in beat (scale 1.08x + slight horizontal shift)
            z_start = 1.08
            z_step = 0.03 / float(beat_frames)
            x_expr = f"(iw-iw/zoom)*0.54"
            y_expr = "ih/2-(ih/zoom/2)"

        zoom_expr = f"{z_start:.4f}+{z_step:.6f}*on"
        filter_parts.append(
            f"[0:v]scale=2304:1296:force_original_aspect_ratio=increase,"
            f"crop=2304:1296,"
            f"zoompan=z='{zoom_expr}':x='{x_expr}':y='{y_expr}':"
            f"d={beat_frames}:s={CANVAS_W}x{CANVAS_H}:fps={fps},"
            f"setsar=1[b{b}]"
        )
        concat_labels.append(f"[b{b}]")

    if beats == 1:
        v_out = "[b0]"
        fc = filter_parts[0]
    else:
        filter_parts.append("".join(concat_labels) + f"concat=n={beats}:v=1:a=0[vout]")
        v_out = "[vout]"
        fc = ";".join(filter_parts)

    return [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-loop",
        "1",
        "-i",
        str(image_path),
        "-filter_complex",
        fc,
        "-map",
        v_out,
        "-t",
        f"{duration_s:.3f}",
        "-r",
        str(fps),
        *encoder_args,
        str(out_clip),
    ]


def _render_static_scene_clip(
    image_path: Path,
    out_clip: Path,
    duration_s: float,
    beats: int,
    camera_motion: str,
    fps: int,
    encoder_args: List[str],
    enable_ken_burns: bool = False,
) -> None:
    """Render a static illustration clip (rock-steady 1920x1080 by default; zero zoompan wobble)."""
    cmd = _build_static_scene_cmd(
        image_path=image_path,
        out_clip=out_clip,
        duration_s=duration_s,
        beats=beats,
        camera_motion=camera_motion,
        fps=fps,
        encoder_args=encoder_args,
        enable_ken_burns=enable_ken_burns,
    )
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"Static scene render failed for {image_path.name}: {proc.stderr.strip()}")


def _trim_scene_voice_audio(
    src_audio: Path,
    out_wav: Path,
    gap_after_s: float,
    max_dead_air: float,
) -> float:
    """Trim scene voice dead air > max_dead_air and append exact seam padding."""
    af = (
        f"aresample={DEFAULT_SAMPLE_RATE},"
        "aformat=sample_fmts=fltp:channel_layouts=stereo,"
        f"silenceremove=start_periods=1:start_threshold=-42dB:"
        f"stop_periods=-1:stop_duration={max_dead_air:.3f}:stop_threshold=-42dB,"
        f"apad=pad_dur={gap_after_s:.3f}"
    )
    cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(src_audio),
        "-af",
        af,
        "-ar",
        str(DEFAULT_SAMPLE_RATE),
        "-ac",
        "2",
        "-c:a",
        "pcm_s16le",
        str(out_wav),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"Scene audio trim failed for {src_audio.name}: {proc.stderr.strip()}")
    return probe_duration(out_wav)


def _assemble_episode_timeline(
    plans: List[ScenePlan],
    assets_dir: Path,
    audio_dir: Path,
    work_dir: Path,
    max_dead_air: float,
    fps: int,
    encoder_args: List[str],
    enable_ken_burns: bool = False,
    enable_sfx: bool = False,
) -> Tuple[Path, List[Tuple[float, str]], List[float]]:
    """
    Assemble per-scene static/motion visuals + dead-air-trimmed voice WAVs into a single
    pre-mix master MP4, returning optional SFX trigger timestamps and twist BGM drop timestamps.
    """
    seg_paths: List[Path] = []
    sfx_events: List[Tuple[float, str]] = []
    twist_drops: List[float] = []
    timeline_s = 0.0

    for plan in plans:
        visual = _find_scene_asset(assets_dir, plan.scene_num, (".mp4", ".mov", ".png", ".jpg", ".jpeg", ".webp"))
        audio = _find_scene_asset(audio_dir, plan.scene_num, (".wav", ".mp3", ".m4a", ".flac"))
        if visual is None:
            raise FileNotFoundError(f"Missing visual asset for scene {plan.scene_num} in {assets_dir}")
        if audio is None:
            raise FileNotFoundError(f"Missing audio asset for scene {plan.scene_num} in {audio_dir}")

        trimmed_wav = work_dir / f"a_{plan.scene_num:03d}.wav"
        actual_dur = _trim_scene_voice_audio(audio, trimmed_wav, plan.gap_after_s, max_dead_air)

        beats = compute_anti_freeze_beats(
            duration_s=actual_dur,
            start_s=timeline_s,
            visual_type=plan.visual_type,
            enable_ken_burns=enable_ken_burns,
        )

        v_clip = work_dir / f"v_{plan.scene_num:03d}.mp4"
        if visual.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
            _render_static_scene_clip(
                image_path=visual,
                out_clip=v_clip,
                duration_s=actual_dur,
                beats=beats,
                camera_motion=plan.camera_motion,
                fps=fps,
                encoder_args=encoder_args,
                enable_ken_burns=enable_ken_burns,
            )
        else:
            # Motion HTML render (.mp4/.mov): conform to 1920x1080 @ fps and match audio duration
            cmd = [
                "ffmpeg",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-stream_loop",
                "-1",
                "-i",
                str(visual),
                "-t",
                f"{actual_dur:.3f}",
                "-vf",
                f"scale={CANVAS_W}:{CANVAS_H}:force_original_aspect_ratio=decrease,"
                f"pad={CANVAS_W}:{CANVAS_H}:(ow-iw)/2:(oh-ih)/2:color=#141923,setsar=1",
                "-r",
                str(fps),
                "-an",
                *encoder_args,
                str(v_clip),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode != 0:
                raise RuntimeError(f"Motion clip conform failed for {visual.name}: {proc.stderr.strip()}")

        # Mux segment video + trimmed voice audio
        seg_out = work_dir / f"seg_{plan.scene_num:03d}.mp4"
        mux_cmd = [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(v_clip),
            "-i",
            str(trimmed_wav),
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-shortest",
            str(seg_out),
        ]
        proc = subprocess.run(mux_cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"Segment mux failed for scene {plan.scene_num}: {proc.stderr.strip()}")
        seg_paths.append(seg_out)

        # Record exact timeline events (transition SFX only when explicitly opted in)
        if plan.bgm_silence_drop:
            twist_drops.append(round(timeline_s, 3))
        if enable_sfx:
            if plan.is_guillotine:
                sfx_events.append((round(timeline_s + max(0.0, actual_dur - plan.gap_after_s), 3), "smash_cut.wav"))
            elif plan.sfx_file:
                sfx_events.append((round(timeline_s, 3), plan.sfx_file))

        timeline_s += actual_dur

    concat_list = work_dir / "concat_list.txt"
    concat_list.write_text(
        "\n".join(f"file '{p.as_posix()}'" for p in seg_paths) + "\n",
        encoding="utf-8",
    )
    assembled = work_dir / "assembled_premix.mp4"
    cat_cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(concat_list),
        "-c",
        "copy",
        str(assembled),
    ]
    proc = subprocess.run(cat_cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"Timeline concat failed: {proc.stderr.strip()}")
    return assembled, sfx_events, twist_drops


def _parse_manual_sfx(raw: str) -> List[Tuple[float, str]]:
    """Parse --sfx-events string like '0.5:whoosh,2.0:smash_cut,4.0:chime'."""
    events: List[Tuple[float, str]] = []
    if not raw.strip():
        return events
    for item in raw.split(","):
        item = item.strip()
        if not item:
            continue
        if ":" not in item:
            raise ValueError(f"Invalid --sfx-events item '{item}'; expected '<sec>:<tag>'")
        t_str, tag = item.split(":", 1)
        t_val = float(t_str.strip())
        tag_clean = tag.strip().lower()
        sfx_file = SFX_TAG_MAP.get(tag_clean)
        if not sfx_file:
            raise ValueError(f"Unknown SFX tag '{tag_clean}' in --sfx-events")
        events.append((t_val, sfx_file))
    return events


def _parse_manual_drops(raw: str) -> List[float]:
    if not raw.strip():
        return []
    return [float(x.strip()) for x in raw.split(",") if x.strip()]


def mix_and_master_video(
    video_in: Path,
    out_mp4: Path,
    sfx_dir: Path,
    encoder_args: List[str],
    voice_audio: Optional[Path] = None,
    sfx_events: Optional[List[Tuple[float, str]]] = None,
    twist_drops: Optional[List[float]] = None,
    bgm_start_s: float = 20.0,
    bgm_db: float = -26.0,
    twist_drop_sec: float = 0.30,
    loudnorm_i: float = -15.0,
    loudnorm_tp: float = -1.5,
    loudnorm_lra: float = 11.0,
    apply_pacing_guard: bool = False,
    anti_freeze_sec: float = 3.8,
    hook_window_sec: float = 20.0,
    hook_max_beat_sec: float = 2.4,
    endscreen_safe: bool = True,
    endscreen_sec: float = 15.0,
    endscreen_scale: float = 0.68,
    fps: int = DEFAULT_FPS,
    enable_sfx: bool = False,
) -> dict:
    """
    Single-pass FFmpeg video+audio mastering graph:
      - Enforces rock-steady 1920x1080 @ fps (zero zoompan/scale wobble by default)
      - Optionally applies periodic punch-in (1.0 -> 1.08) ONLY if apply_pacing_guard=True
      - Applies final-15s End-Screen safe-frame scaling/offset if duration allows
      - Keeps 0:00..bgm_start_s voice-first (zero BGM muddying hook)
      - Layers ducked bgm_bed.wav (-24 dB to -28 dB + sidechaincompress) + 0.3s twist drops
      - Transition SFX are completely OFF by default (0 SFX mixed unless enable_sfx=True)
      - Masters stereo bus with loudnorm (I=-15:TP=-1.5:LRA=11)
    """
    ensure_sfx_pack(sfx_dir)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    # Clamp BGM volume strictly within [-28.0, -24.0] dB
    bgm_db_clamped = max(-28.0, min(-24.0, bgm_db))
    total_dur = probe_duration(video_in)
    if voice_audio is not None:
        voice_dur = probe_duration(voice_audio)
        total_dur = min(total_dur, voice_dur) if voice_dur > 0 else total_dur

    if enable_sfx:
        sfx_list = [
            (t, fname)
            for (t, fname) in (sfx_events or [])
            if 0.0 <= t < total_dur - 0.02 and (sfx_dir / fname).is_file()
        ]
    else:
        sfx_list = []
    drops_list = [t for t in (twist_drops or []) if bgm_start_s <= t <= total_dur]

    # Build FFmpeg inputs list:
    #   0: video_in
    #   1: bgm_bed.wav (looped)
    #   2 (optional): voice_audio (if separate from video_in)
    #   unique SFX wavs thereafter
    cmd: List[str] = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    cmd += ["-i", str(video_in)]
    cmd += ["-stream_loop", "-1", "-i", str(sfx_dir / "bgm_bed.wav")]

    next_input_idx = 2
    if voice_audio is not None:
        cmd += ["-i", str(voice_audio)]
        voice_stream_ref = f"[{next_input_idx}:a]"
        next_input_idx += 1
    else:
        voice_stream_ref = "[0:a]"

    # Deduplicate SFX files so FFmpeg stays well under OS file descriptor limits
    sfx_by_file: Dict[str, List[float]] = {}
    for t_s, fname in sfx_list:
        sfx_by_file.setdefault(fname, []).append(t_s)

    sfx_input_map: Dict[str, int] = {}
    for fname in sorted(sfx_by_file.keys()):
        cmd += ["-i", str(sfx_dir / fname)]
        sfx_input_map[fname] = next_input_idx
        next_input_idx += 1

    fg: List[str] = []

    # ---- VIDEO FILTERGRAPH ----
    fg.append(
        f"[0:v]scale={CANVAS_W}:{CANVAS_H}:force_original_aspect_ratio=decrease,"
        f"pad={CANVAS_W}:{CANVAS_H}:(ow-iw)/2:(oh-ih)/2:color=#141923,fps={fps},setsar=1[v_norm]"
    )
    current_v = "[v_norm]"

    # FLAW-06 Anti-Freeze Punch-In Guard (1.0 -> 1.08 alternating on hook <=2.4s & body <3.8s beats)
    if apply_pacing_guard:
        punch_w = int(round(CANVAS_W * 1.08 / 2.0)) * 2
        punch_h = int(round(CANVAS_H * 1.08 / 2.0)) * 2
        crop_x = (punch_w - CANVAS_W) // 2
        crop_y = (punch_h - CANVAS_H) // 2
        hook_period = max(1.0, hook_max_beat_sec * 2.0)
        body_beat = max(1.5, anti_freeze_sec - 0.20)
        body_period = body_beat * 2.0
        punch_enable = (
            f"lt(t,{hook_window_sec:.2f})*gte(mod(t,{hook_period:.2f}),{hook_max_beat_sec:.2f})"
            f"+gte(t,{hook_window_sec:.2f})*gte(mod(t,{body_period:.2f}),{body_beat:.2f})"
        )
        fg.append(f"{current_v}split=2[v_base][v_p_src]")
        fg.append(f"[v_p_src]scale={punch_w}:{punch_h},crop={CANVAS_W}:{CANVAS_H}:{crop_x}:{crop_y}[v_punch]")
        fg.append(f"[v_base][v_punch]overlay=0:0:enable='{punch_enable}'[v_paced]")
        current_v = "[v_paced]"

    # FLAW-10 Final-15s End-Screen Safe Margin
    endscreen_applied = False
    endscreen_start_s: Optional[float] = None
    if endscreen_safe and total_dur > endscreen_sec + 0.5:
        endscreen_applied = True
        endscreen_start_s = round(total_dur - endscreen_sec, 3)
        es_w = int(round(CANVAS_W * endscreen_scale / 2.0)) * 2
        es_h = int(round(CANVAS_H * endscreen_scale / 2.0)) * 2
        es_x = (CANVAS_W - (es_w + 4)) // 2
        es_y = 48
        fg.append(f"{current_v}split=2[v_pre_es][v_es_src]")
        fg.append(
            f"color=c=#141923:s={CANVAS_W}x{CANVAS_H}:r={fps}:d={total_dur:.3f}[es_mat]"
        )
        fg.append(
            f"[v_es_src]scale={es_w}:{es_h},pad={es_w + 4}:{es_h + 4}:2:2:color=#2D3748[v_es_box]"
        )
        fg.append(f"[es_mat][v_es_box]overlay={es_x}:{es_y}:shortest=1[v_es_comp]")
        fg.append(
            f"[v_pre_es][v_es_comp]overlay=0:0:enable='gte(t,{endscreen_start_s:.3f})':shortest=1[v_final]"
        )
        current_v = "[v_final]"

    # ---- AUDIO FILTERGRAPH ----
    # Normalize voice track & split for direct mix + BGM sidechain ducking trigger
    fg.append(
        f"{voice_stream_ref}atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,"
        f"aresample={DEFAULT_SAMPLE_RATE},aformat=sample_fmts=fltp:channel_layouts=stereo,"
        "highpass=f=75,asplit=2[v_mix][v_sc]"
    )

    # BGM bed: voice-first mute before bgm_start_s + 0.3s twist silence drops + ducking
    bgm_filters = [
        f"atrim=0:{total_dur:.3f}",
        "asetpts=PTS-STARTPTS",
        f"aresample={DEFAULT_SAMPLE_RATE}",
        "aformat=sample_fmts=fltp:channel_layouts=stereo",
    ]
    if bgm_start_s > 0.0:
        bgm_filters.append(f"volume=0:enable='lt(t,{bgm_start_s:.3f})'")
        if bgm_start_s < total_dur - 0.6:
            bgm_filters.append(f"afade=t=in:st={bgm_start_s:.3f}:d=0.5")
    for drop_t in drops_list:
        d0 = max(bgm_start_s, drop_t - twist_drop_sec)
        d1 = min(total_dur, drop_t)
        if d1 > d0 + 0.02:
            bgm_filters.append(f"volume=0:enable='between(t,{d0:.3f},{d1:.3f})'")
    if total_dur > 2.0:
        bgm_filters.append(f"afade=t=out:st={max(0.0, total_dur - 1.0):.3f}:d=0.9")
    bgm_filters.append(f"volume={bgm_db_clamped:.1f}dB")

    fg.append("[1:a]" + ",".join(bgm_filters) + "[bgm_pre]")
    # Sidechain compress BGM gently under voice so speech always cuts through cleanly
    fg.append(
        "[bgm_pre][v_sc]sidechaincompress=threshold=0.03:ratio=4:attack=25:release=220[bgm_ducked]"
    )

    mix_inputs = ["[v_mix]", "[bgm_ducked]"]

    # Synced SFX bus via deduplicated asplit + adelay
    sfx_instance_labels: List[str] = []
    inst_idx = 0
    for fname in sorted(sfx_by_file.keys()):
        times = sfx_by_file[fname]
        in_idx = sfx_input_map[fname]
        gain_db = SFX_GAIN_DB.get(fname, -10.0)
        if len(times) == 1:
            split_labels = [f"[sfx_src_{inst_idx}]"]
            fg.append(
                f"[{in_idx}:a]aresample={DEFAULT_SAMPLE_RATE},"
                f"aformat=sample_fmts=fltp:channel_layouts=stereo{split_labels[0]}"
            )
            ms = max(0, int(round(times[0] * 1000.0)))
            out_lbl = f"[sfx_ev_{inst_idx}]"
            fg.append(f"{split_labels[0]}adelay={ms}|{ms},volume={gain_db:.1f}dB{out_lbl}")
            sfx_instance_labels.append(out_lbl)
            inst_idx += 1
        else:
            split_labels = [f"[sfx_src_{inst_idx}_{k}]" for k in range(len(times))]
            fg.append(
                f"[{in_idx}:a]aresample={DEFAULT_SAMPLE_RATE},"
                f"aformat=sample_fmts=fltp:channel_layouts=stereo,"
                f"asplit={len(times)}" + "".join(split_labels)
            )
            for k, t_s in enumerate(times):
                ms = max(0, int(round(t_s * 1000.0)))
                out_lbl = f"[sfx_ev_{inst_idx}_{k}]"
                fg.append(f"{split_labels[k]}adelay={ms}|{ms},volume={gain_db:.1f}dB{out_lbl}")
                sfx_instance_labels.append(out_lbl)
            inst_idx += 1

    if len(sfx_instance_labels) == 1:
        mix_inputs.append(sfx_instance_labels[0])
    elif len(sfx_instance_labels) > 1:
        fg.append(
            "".join(sfx_instance_labels)
            + f"amix=inputs={len(sfx_instance_labels)}:duration=longest:dropout_transition=0:normalize=0[sfx_bus]"
        )
        mix_inputs.append("[sfx_bus]")

    fg.append(
        "".join(mix_inputs)
        + f"amix=inputs={len(mix_inputs)}:duration=first:dropout_transition=0:normalize=0,"
        f"loudnorm=I={loudnorm_i:.1f}:TP={loudnorm_tp:.1f}:LRA={loudnorm_lra:.1f}[a_final]"
    )

    cmd += [
        "-filter_complex",
        ";".join(fg),
        "-map",
        current_v,
        "-map",
        "[a_final]",
        "-t",
        f"{total_dur:.3f}",
        "-r",
        str(fps),
        *encoder_args,
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-ar",
        str(DEFAULT_SAMPLE_RATE),
        "-ac",
        "2",
        "-movflags",
        "+faststart",
        str(out_mp4),
    ]

    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg master render failed:\n{proc.stderr.strip()}")

    return {
        "out": str(out_mp4),
        "duration_s": round(probe_duration(out_mp4), 3),
        "bgm_start_s": bgm_start_s,
        "bgm_db": bgm_db_clamped,
        "sfx_events_mixed": len(sfx_list),
        "twist_drops_applied": len(drops_list),
        "pacing_guard_applied": apply_pacing_guard,
        "endscreen_safe_applied": endscreen_applied,
        "endscreen_start_s": endscreen_start_s,
        "loudnorm": f"I={loudnorm_i}:TP={loudnorm_tp}:LRA={loudnorm_lra}",
    }


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="render_episode.py",
        description=(
            "$0 Kaggle/local FFmpeg episode renderer & audio mastering engine. "
            "Defaults to rock-steady 1920x1080 static framing (zero zoompan/Ken Burns wobble) "
            "and transition SFX OFF (0 SFX hits; voice + optional soft ducked BGM + loudnorm). "
            "Use --enable-ken-burns, --enable-pacing-guard, or --enable-sfx only to explicitly opt in."
        ),
    )
    parser.add_argument(
        "--episode",
        type=Path,
        default=None,
        help="Path to episode directory containing 04_scenes.csv (e.g. episodes/ep07_decoy_menu_trap).",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Output master 1920x1080 .mp4 path (required unless --dry-run).",
    )
    parser.add_argument(
        "--assets-dir",
        type=Path,
        default=None,
        help="Directory containing per-scene visuals (S001.png / motion_001.mp4) for full assembly mode.",
    )
    parser.add_argument(
        "--audio-dir",
        type=Path,
        default=None,
        help="Directory containing per-scene voice audio (S001.wav / S001.mp3) for full assembly mode.",
    )
    parser.add_argument(
        "--master-video",
        type=Path,
        default=None,
        help="Optional pre-rendered 16:9 video to process through dead-air, audio mix & End-Screen guards.",
    )
    parser.add_argument(
        "--voice-audio",
        type=Path,
        default=None,
        help="Optional external voiceover track to mix with --master-video (defaults to master video's own audio).",
    )
    parser.add_argument(
        "--sfx-dir",
        type=Path,
        default=Path("/tmp/sfx_pack"),
        help="Directory containing procedural BGM / opt-in SFX WAVs (auto-synthesized if absent; default: /tmp/sfx_pack).",
    )
    parser.add_argument(
        "--encoder",
        choices=("auto", "nvenc", "cpu"),
        default="auto",
        help="Video encoder: auto probes h264_nvenc and falls back to libx264 CPU (default: auto).",
    )
    parser.add_argument("--fps", type=int, default=DEFAULT_FPS, help=f"Output frame rate (default: {DEFAULT_FPS}).")
    parser.add_argument(
        "--max-dead-air",
        type=float,
        default=0.30,
        help="Hard cap for inter-sentence dead air in seconds (default: 0.30).",
    )
    parser.add_argument(
        "--chapter-seam-cap",
        type=float,
        default=0.45,
        help="Max pause allowed at chapter seams in seconds (default: 0.45).",
    )
    parser.add_argument(
        "--guillotine-gap",
        type=float,
        default=0.05,
        help="Gap cap on guillotine hook cuts in seconds (default: 0.05).",
    )
    parser.add_argument(
        "--bgm-start",
        type=float,
        default=20.0,
        help="Timestamp in seconds where ducked BGM begins; 0..bgm-start stays voice-first (default: 20.0).",
    )
    parser.add_argument(
        "--bgm-db",
        type=float,
        default=-26.0,
        help="Base BGM bed level under voice in dB, clamped to [-28.0, -24.0] (default: -26.0).",
    )
    parser.add_argument(
        "--twist-drop-sec",
        type=float,
        default=0.30,
        help="Duration in seconds of BGM silence drop before major twists (default: 0.30).",
    )
    parser.add_argument(
        "--sfx-events",
        type=str,
        default="",
        help="Optional manual SFX list for --master-video mode (requires --enable-sfx), e.g. '0.5:whoosh,2.0:smash_cut'.",
    )
    parser.add_argument(
        "--twist-drops",
        type=str,
        default="",
        help="Optional manual comma-separated timestamps (seconds) for 0.3s BGM twist drops.",
    )
    parser.add_argument(
        "--anti-freeze-sec",
        type=float,
        default=3.8,
        help="Static scene duration threshold when --enable-ken-burns or --enable-pacing-guard is active (default: 3.8).",
    )
    parser.add_argument(
        "--hook-max-beat-sec",
        type=float,
        default=2.4,
        help="Max visual beat hold inside 0:00–0:20 hook window when --enable-ken-burns is active (default: 2.4).",
    )
    parser.add_argument(
        "--endscreen-sec",
        type=float,
        default=15.0,
        help="Duration of final YouTube End-Screen safe-frame margin in seconds (default: 15.0).",
    )
    parser.add_argument(
        "--endscreen-scale",
        type=float,
        default=0.68,
        help="Safe-frame scale factor during final End-Screen window (default: 0.68).",
    )
    parser.add_argument(
        "--enable-ken-burns",
        action="store_true",
        help="Opt-in legacy zoompan / Ken Burns motion on static scenes (OFF by default for zero frame wobble).",
    )
    parser.add_argument(
        "--enable-pacing-guard",
        action="store_true",
        help="Opt-in periodic 1.0->1.08 scale punch-in overlay on --master-video (OFF by default for steady framing).",
    )
    parser.add_argument(
        "--enable-sfx",
        action="store_true",
        help="Opt-in transition SFX mixing (pop/whoosh/chime/tick/smash_cut); OFF by default (0 SFX hits).",
    )
    parser.add_argument(
        "--no-trim-dead-air",
        action="store_true",
        help="Disable automatic dead-air silence trimming.",
    )
    parser.add_argument(
        "--no-pacing-guard",
        action="store_true",
        help="Explicitly disable periodic punch-in guard on --master-video (already OFF by default).",
    )
    parser.add_argument(
        "--no-endscreen-safe",
        action="store_true",
        help="Disable final-15s End-Screen safe-frame margin.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Inspect 04_scenes.csv render plan (beats, dead-air caps, guillotine cuts, SFX) without encoding.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit deterministic JSON report to stdout.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    try:
        encoder_name, encoder_args = detect_video_encoder(args.encoder)

        plans: List[ScenePlan] = []
        if args.episode is not None:
            plans = load_episode_plan(
                episode_dir=args.episode,
                audio_dir=args.audio_dir,
                max_dead_air=args.max_dead_air,
                chapter_seam_cap=args.chapter_seam_cap,
                guillotine_gap=args.guillotine_gap,
                anti_freeze_sec=args.anti_freeze_sec,
                hook_max_beat_sec=args.hook_max_beat_sec,
                enable_ken_burns=args.enable_ken_burns,
                enable_sfx=args.enable_sfx,
            )

        if args.dry_run:
            if not plans:
                raise ValueError("--dry-run requires --episode pointing to an episode directory with 04_scenes.csv")
            est_total = round(sum(p.duration_s + p.gap_after_s for p in plans), 2)
            report = {
                "mode": "dry_run",
                "episode": str(args.episode),
                "encoder_detected": encoder_name,
                "scene_count": len(plans),
                "estimated_duration_s": est_total,
                "ken_burns_enabled": bool(args.enable_ken_burns),
                "static_scenes_split_by_antifreeze": sum(1 for p in plans if p.anti_freeze_beats > 1),
                "guillotine_cuts": [p.scene_num for p in plans if p.is_guillotine],
                "twist_bgm_drops": [p.scene_num for p in plans if p.bgm_silence_drop],
                "sfx_enabled": bool(args.enable_sfx),
                "sfx_hits_scheduled": sum(1 for p in plans if p.sfx_file),
                "endscreen_safe_window_s": [round(max(0.0, est_total - args.endscreen_sec), 2), est_total],
                "sample_scenes": [asdict(p) for p in plans[:5]],
            }
            if args.json:
                print(json.dumps(report, indent=2))
            else:
                kb_state = "on" if args.enable_ken_burns else "off"
                sfx_state = "on" if args.enable_sfx else "off"
                print(
                    f"DRY-RUN OK | episode={args.episode} | encoder={encoder_name} | "
                    f"scenes={len(plans)} | est={est_total}s | "
                    f"ken_burns={kb_state} | anti_freeze_splits={report['static_scenes_split_by_antifreeze']} | "
                    f"guillotine={report['guillotine_cuts']} | "
                    f"sfx={sfx_state} | sfx_hits={report['sfx_hits_scheduled']}"
                )
            return 0

        if args.out is None:
            raise ValueError("--out is required unless --dry-run is set.")

        with tempfile.TemporaryDirectory(prefix="render_ep_") as tmp_str:
            work_dir = Path(tmp_str)
            dead_air_cuts = 0

            if args.master_video is not None:
                if not args.master_video.is_file():
                    raise FileNotFoundError(f"Master video not found: {args.master_video}")
                src_video = args.master_video
                if not args.no_trim_dead_air and args.voice_audio is None:
                    trimmed_vid = work_dir / "deadair_trimmed.mp4"
                    src_video, dead_air_cuts = _trim_master_dead_air(
                        input_video=args.master_video,
                        out_video=trimmed_vid,
                        max_dead_air=args.max_dead_air,
                        encoder_args=encoder_args,
                        fps=args.fps,
                    )

                sfx_events: List[Tuple[float, str]] = []
                twist_drops: List[float] = []
                if plans:
                    for p in plans:
                        if p.bgm_silence_drop:
                            twist_drops.append(p.start_s)
                        if args.enable_sfx:
                            if p.is_guillotine:
                                sfx_events.append((p.start_s + p.duration_s, "smash_cut.wav"))
                            elif p.sfx_file:
                                sfx_events.append((p.start_s, p.sfx_file))
                if args.enable_sfx:
                    sfx_events.extend(_parse_manual_sfx(args.sfx_events))
                twist_drops.extend(_parse_manual_drops(args.twist_drops))
                apply_pacing = bool(args.enable_pacing_guard and not args.no_pacing_guard)
            else:
                if not plans:
                    raise ValueError("Provide either --master-video or (--episode + --assets-dir + --audio-dir).")
                if args.assets_dir is None or args.audio_dir is None:
                    raise ValueError("Full episode assembly requires --assets-dir and --audio-dir.")
                src_video, sfx_events, twist_drops = _assemble_episode_timeline(
                    plans=plans,
                    assets_dir=args.assets_dir,
                    audio_dir=args.audio_dir,
                    work_dir=work_dir,
                    max_dead_air=args.max_dead_air,
                    fps=args.fps,
                    encoder_args=encoder_args,
                    enable_ken_burns=args.enable_ken_burns,
                    enable_sfx=args.enable_sfx,
                )
                apply_pacing = False

            result = mix_and_master_video(
                video_in=src_video,
                out_mp4=args.out,
                sfx_dir=args.sfx_dir,
                encoder_args=encoder_args,
                voice_audio=args.voice_audio,
                sfx_events=sfx_events,
                twist_drops=twist_drops,
                bgm_start_s=args.bgm_start,
                bgm_db=args.bgm_db,
                twist_drop_sec=args.twist_drop_sec,
                apply_pacing_guard=apply_pacing,
                anti_freeze_sec=args.anti_freeze_sec,
                hook_max_beat_sec=args.hook_max_beat_sec,
                endscreen_safe=not args.no_endscreen_safe,
                endscreen_sec=args.endscreen_sec,
                endscreen_scale=args.endscreen_scale,
                fps=args.fps,
                enable_sfx=args.enable_sfx,
            )
            result["encoder"] = encoder_name
            result["dead_air_gaps_trimmed"] = dead_air_cuts
            result["ken_burns_enabled"] = bool(args.enable_ken_burns)
            result["sfx_enabled"] = bool(args.enable_sfx)

        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(
                f"OK: Rendered {result['out']} ({result['duration_s']}s, encoder={result['encoder']}, "
                f"ken_burns={result['ken_burns_enabled']}, bgm={result['bgm_db']}dB@{result['bgm_start_s']}s, "
                f"sfx={result['sfx_events_mixed']}, endscreen_safe={result['endscreen_safe_applied']}, "
                f"loudnorm={result['loudnorm']})"
            )
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
