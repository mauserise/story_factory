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
from concurrent.futures import ThreadPoolExecutor
import csv
import importlib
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
from hardware_profile import (  # noqa: E402
    HardwareProfile,
    SHM_MIN_FREE_BYTES,
    detect_hardware_profile,
    encoder_args_for_worker,
    select_work_dir_root,
)
from scene_schema import normalize_scene_row  # noqa: E402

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

LOCKED_PREFERENCES_PATH = SCRIPTS_DIR.parent / "config" / "locked_preferences.json"
EPISODE_NUM_RE = re.compile(r"(?:^|[_\-/])ep0*(\d+)(?:[_\-]|$)", re.IGNORECASE)
DEFAULT_LOCKED_PREFERENCES: Dict[str, object] = {
    "schema_version": "v1",
    "applies_from_episode": "ep08",
    "allow_screen_shake": False,
    "allow_transition_audio": False,
    "allow_stray_opening_text": False,
    "allow_arbitrary_dollar_figures": False,
    "target_english_level": "B1",
    "red_lines": {
        "RL-1_screen_shake": {
            "allow_screen_shake": False,
            "allow_ken_burns": False,
            "allow_pacing_guard": False,
            "allowed_camera_motions": ["static"],
        },
        "RL-2_transition_audio": {
            "allow_transition_audio": False,
            "allow_sfx": False,
            "allowed_sfx_tags": ["", "none", "off"],
        },
    },
}


def load_locked_preferences(path: Optional[Path] = None) -> dict:
    """Load canonical Red-Line locks from config/locked_preferences.json."""
    target = path if path is not None else LOCKED_PREFERENCES_PATH
    if not target.is_file():
        return json.loads(json.dumps(DEFAULT_LOCKED_PREFERENCES))
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Failed to parse locked preferences at {target}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"Invalid locked preferences at {target}: expected JSON object")
    return data


def _parse_episode_num_from_text(text: str) -> Optional[int]:
    if not text:
        return None
    m = EPISODE_NUM_RE.search(text.strip())
    return int(m.group(1)) if m else None


def detect_episode_number(
    episode_dir: Optional[Path] = None,
    master_video: Optional[Path] = None,
) -> Optional[int]:
    """Detect numeric episode index (e.g. ep08 -> 8) from directory name, story bible, or master filename."""
    if episode_dir is not None:
        num = _parse_episode_num_from_text(episode_dir.name)
        if num is not None:
            return num
        bible_path = episode_dir / "03_story_bible.json"
        if bible_path.is_file():
            try:
                bible = json.loads(bible_path.read_text(encoding="utf-8"))
                if isinstance(bible, dict):
                    num = _parse_episode_num_from_text(str(bible.get("episode_id") or ""))
                    if num is not None:
                        return num
            except (OSError, json.JSONDecodeError):
                pass
    if master_video is not None:
        return _parse_episode_num_from_text(master_video.name)
    return None


def _collect_episode_render_configs(
    episode_dir: Optional[Path],
    extra_config: Optional[dict] = None,
) -> List[Tuple[str, dict]]:
    configs: List[Tuple[str, dict]] = []
    if isinstance(extra_config, dict):
        configs.append(("render_config", extra_config))
    if episode_dir is None:
        return configs
    for fname in ("render_config.json", "03_story_bible.json"):
        fpath = episode_dir / fname
        if not fpath.is_file():
            continue
        try:
            obj = json.loads(fpath.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(obj, dict):
            configs.append((fname, obj))
            for sub_key in ("render_config", "preferences", "locked_preferences"):
                sub = obj.get(sub_key)
                if isinstance(sub, dict):
                    configs.append((f"{fname}:{sub_key}", sub))
    return configs


def enforce_locked_preferences(
    episode_dir: Optional[Path] = None,
    master_video: Optional[Path] = None,
    enable_ken_burns: bool = False,
    enable_pacing_guard: bool = False,
    enable_sfx: bool = False,
    sfx_events_raw: str = "",
    plans: Optional[List["ScenePlan"]] = None,
    prefs: Optional[dict] = None,
    render_config: Optional[dict] = None,
) -> bool:
    """
    Deterministically block screen shake (RL-1) and transition audio (RL-2) on ep08+
    whenever locked false in config/locked_preferences.json.
    Returns True if locked preferences apply to this episode, False for legacy ep01-ep07.
    """
    cfg = prefs if prefs is not None else load_locked_preferences()
    min_ep = _parse_episode_num_from_text(str(cfg.get("applies_from_episode", "ep08"))) or 8
    ep_num = detect_episode_number(episode_dir=episode_dir, master_video=master_video)
    if ep_num is None or ep_num < min_ep:
        return False

    red_lines = cfg.get("red_lines") if isinstance(cfg.get("red_lines"), dict) else {}
    rl1 = red_lines.get("RL-1_screen_shake") if isinstance(red_lines.get("RL-1_screen_shake"), dict) else {}
    rl2 = red_lines.get("RL-2_transition_audio") if isinstance(red_lines.get("RL-2_transition_audio"), dict) else {}

    allow_shake = bool(cfg.get("allow_screen_shake", rl1.get("allow_screen_shake", False)))
    allow_kb = bool(rl1.get("allow_ken_burns", allow_shake))
    allow_pg = bool(rl1.get("allow_pacing_guard", allow_shake))
    allowed_cams = {
        str(c).strip().lower() for c in (rl1.get("allowed_camera_motions") or ["static"])
    }

    allow_trans_audio = bool(cfg.get("allow_transition_audio", rl2.get("allow_transition_audio", False)))
    allow_sfx = bool(rl2.get("allow_sfx", allow_trans_audio))
    allowed_sfx = {
        str(s).strip().lower() for s in (rl2.get("allowed_sfx_tags") or ["", "none", "off"])
    }

    violations: List[str] = []
    ep_tag = f"ep{ep_num:02d}"

    if not allow_shake or not allow_kb:
        if enable_ken_burns:
            violations.append(
                f"RL-1 ({ep_tag}): --enable-ken-burns / screen_shake is locked false in config/locked_preferences.json"
            )
    if not allow_shake or not allow_pg:
        if enable_pacing_guard:
            violations.append(
                f"RL-1 ({ep_tag}): --enable-pacing-guard / scale-punch wobble is locked false in config/locked_preferences.json"
            )
    if not allow_trans_audio or not allow_sfx:
        if enable_sfx:
            violations.append(
                f"RL-2 ({ep_tag}): --enable-sfx / transition_audio is locked false in config/locked_preferences.json"
            )
        if sfx_events_raw and sfx_events_raw.strip():
            violations.append(
                f"RL-2 ({ep_tag}): --sfx-events is disallowed while transition_audio is locked false in config/locked_preferences.json"
            )

    for src_label, ep_cfg in _collect_episode_render_configs(episode_dir, render_config):
        if not allow_shake:
            for key in (
                "allow_screen_shake",
                "screen_shake",
                "enable_ken_burns",
                "ken_burns",
                "enable_pacing_guard",
                "pacing_guard",
            ):
                if ep_cfg.get(key) is True:
                    violations.append(
                        f"RL-1 ({ep_tag}, {src_label}): '{key}=true' violates allow_screen_shake=false in config/locked_preferences.json"
                    )
        if not allow_trans_audio:
            for key in (
                "allow_transition_audio",
                "transition_audio",
                "enable_sfx",
                "transition_sfx",
            ):
                if ep_cfg.get(key) is True:
                    violations.append(
                        f"RL-2 ({ep_tag}, {src_label}): '{key}=true' violates allow_transition_audio=false in config/locked_preferences.json"
                    )
            raw_ev = ep_cfg.get("sfx_events")
            if isinstance(raw_ev, (list, str)) and len(raw_ev) > 0:
                violations.append(
                    f"RL-2 ({ep_tag}, {src_label}): non-empty 'sfx_events' violates allow_transition_audio=false in config/locked_preferences.json"
                )

    if plans:
        if not allow_shake:
            bad_cams = [
                f"S{p.scene_num:03d}({p.camera_motion})"
                for p in plans
                if (p.camera_motion or "static").strip().lower() not in allowed_cams
            ]
            if bad_cams:
                preview = ", ".join(bad_cams[:5])
                more = f" (+{len(bad_cams) - 5} more)" if len(bad_cams) > 5 else ""
                violations.append(
                    f"RL-1 ({ep_tag}): disallowed camera_motion {preview}{more} "
                    f"(only {sorted(allowed_cams)} permitted by config/locked_preferences.json)"
                )
        if not allow_trans_audio:
            bad_sfx = [
                f"S{p.scene_num:03d}({p.sfx_tag})"
                for p in plans
                if (p.sfx_tag or "").strip().lower() not in allowed_sfx
            ]
            if bad_sfx:
                preview = ", ".join(bad_sfx[:5])
                more = f" (+{len(bad_sfx) - 5} more)" if len(bad_sfx) > 5 else ""
                violations.append(
                    f"RL-2 ({ep_tag}): disallowed transition sfx_tag {preview}{more} "
                    f"(only {sorted(allowed_sfx)} permitted by config/locked_preferences.json)"
                )

    if violations:
        raise ValueError(
            "Locked preferences guard FAILED (config/locked_preferences.json): "
            + "; ".join(violations)
        )
    return True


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
    schema_version: str = "v1"
    motion_spec: Optional[Dict[str, str]] = None


def _require_binary(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise RuntimeError(f"Required binary '{name}' not found on PATH.")
    return path


def detect_video_encoder(preference: str = "auto") -> Tuple[str, List[str]]:
    """
    Backward-compatible wrapper over hardware_profile.detect_hardware_profile():
    probes working NVIDIA h264_nvenc on GPU hosts and falls back to fast CPU libx264.
    """
    profile = detect_hardware_profile(preference=preference)
    return profile.encoder, list(profile.base_encoder_args)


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

    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            raw_num = (row.get("global_scene_number") or "").strip()
            if not raw_num.isdigit():
                continue
            norm = normalize_scene_row(row, default_visual_type="scene", strict=True)
            scene_num = int(raw_num)
            narration = norm["narration_part"]
            tts_rate = norm["tts_rate"]
            visual_type = norm["visual_type"]
            camera_motion = norm["camera_motion"]
            sfx_tag = norm["sfx_tag"]
            audio_cue = norm["audio_cue"]
            pause_ms = int(norm["pause_ms"])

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
                    schema_version=norm["schema_version"],
                    motion_spec=norm["motion_spec"],
                )
            )
            cursor_s += dur_s + gap_after_s

    enforce_locked_preferences(
        episode_dir=episode_dir,
        enable_ken_burns=enable_ken_burns,
        enable_sfx=enable_sfx,
        plans=plans,
    )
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


def _append_endscreen_safe_filter(
    base_label: str,
    duration_s: float,
    fps: int,
    endscreen_local_start: Optional[float],
    endscreen_scale: float = 0.68,
) -> Tuple[List[str], str]:
    """
    Append per-scene YouTube End-Screen safe-frame filter matching mix_and_master_video()
    pixel-for-pixel so Pass 1 segments stay 100% lossless `-c:v copy` eligible in Pass 2.
    """
    if endscreen_local_start is None:
        return [], base_label

    es_w = int(round(CANVAS_W * endscreen_scale / 2.0)) * 2
    es_h = int(round(CANVAS_H * endscreen_scale / 2.0)) * 2
    es_x = (CANVAS_W - (es_w + 4)) // 2
    es_y = 48

    parts: List[str] = [
        f"color=c=#141923:s={CANVAS_W}x{CANVAS_H}:r={fps}:d={duration_s:.3f}[es_mat]",
    ]
    if endscreen_local_start <= 0.001:
        parts.append(
            f"{base_label}scale={es_w}:{es_h},pad={es_w + 4}:{es_h + 4}:2:2:color=#2D3748[es_box]"
        )
        parts.append(f"[es_mat][es_box]overlay={es_x}:{es_y}:shortest=1,setsar=1[v_es_out]")
        return parts, "[v_es_out]"

    parts.append(f"{base_label}split=2[v_pre_es][v_es_src]")
    parts.append(
        f"[v_es_src]scale={es_w}:{es_h},pad={es_w + 4}:{es_h + 4}:2:2:color=#2D3748[es_box]"
    )
    parts.append(f"[es_mat][es_box]overlay={es_x}:{es_y}:shortest=1[v_es_comp]")
    parts.append(
        f"[v_pre_es][v_es_comp]overlay=0:0:enable='gte(t,{endscreen_local_start:.3f})':shortest=1,setsar=1[v_es_out]"
    )
    return parts, "[v_es_out]"


def _build_static_scene_cmd(
    image_path: Path,
    out_clip: Path,
    duration_s: float,
    beats: int,
    camera_motion: str,
    fps: int,
    encoder_args: List[str],
    enable_ken_burns: bool = False,
    endscreen_local_start: Optional[float] = None,
    endscreen_scale: float = 0.68,
) -> List[str]:
    """
    Build the FFmpeg command for a static illustration clip (NEVER routed through Playwright).
    - Locks `-framerate <fps>` before `-i` to prevent default 25->30fps frame duplication.
    - Harmonizes `-video_track_timescale <fps*1000>`, `setsar=1`, and `yuv420p` for lossless `-c copy` concat.
    - Default (enable_ken_burns=False): rock-steady crisp 1920x1080 frame with ZERO zoompan wobble.
    - Opt-in (enable_ken_burns=True): legacy Ken Burns micro-zoom + mid-scene punch-in.
    """
    timescale = str(fps * 1000)

    if not enable_ken_burns:
        base_scale = (
            f"scale={CANVAS_W}:{CANVAS_H}:force_original_aspect_ratio=decrease,"
            f"pad={CANVAS_W}:{CANVAS_H}:(ow-iw)/2:(oh-ih)/2:color=#141923,setsar=1"
        )
        if endscreen_local_start is None:
            return [
                "ffmpeg",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-loop",
                "1",
                "-framerate",
                str(fps),
                "-i",
                str(image_path),
                "-vf",
                base_scale,
                "-t",
                f"{duration_s:.3f}",
                "-r",
                str(fps),
                "-video_track_timescale",
                timescale,
                "-an",
                *encoder_args,
                str(out_clip),
            ]
        fg = [f"[0:v]{base_scale}[v_base]"]
        es_parts, v_out = _append_endscreen_safe_filter(
            "[v_base]", duration_s, fps, endscreen_local_start, endscreen_scale
        )
        fg.extend(es_parts)
        return [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-loop",
            "1",
            "-framerate",
            str(fps),
            "-i",
            str(image_path),
            "-filter_complex",
            ";".join(fg),
            "-map",
            v_out,
            "-t",
            f"{duration_s:.3f}",
            "-r",
            str(fps),
            "-video_track_timescale",
            timescale,
            "-an",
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
    else:
        filter_parts.append("".join(concat_labels) + f"concat=n={beats}:v=1:a=0[vout]")
        v_out = "[vout]"

    if endscreen_local_start is not None:
        es_parts, v_out = _append_endscreen_safe_filter(
            v_out, duration_s, fps, endscreen_local_start, endscreen_scale
        )
        filter_parts.extend(es_parts)

    return [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-loop",
        "1",
        "-framerate",
        str(fps),
        "-i",
        str(image_path),
        "-filter_complex",
        ";".join(filter_parts),
        "-map",
        v_out,
        "-t",
        f"{duration_s:.3f}",
        "-r",
        str(fps),
        "-video_track_timescale",
        timescale,
        "-an",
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
    endscreen_local_start: Optional[float] = None,
    endscreen_scale: float = 0.68,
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
        endscreen_local_start=endscreen_local_start,
        endscreen_scale=endscreen_scale,
    )
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"Static scene render failed for {image_path.name}: {proc.stderr.strip()}")


def _build_motion_conform_cmd(
    visual_path: Path,
    out_clip: Path,
    duration_s: float,
    fps: int,
    encoder_args: List[str],
    endscreen_local_start: Optional[float] = None,
    endscreen_scale: float = 0.68,
) -> List[str]:
    """Conform a pre-rendered motion clip (.mp4/.mov) to harmonized 1920x1080 @ fps."""
    timescale = str(fps * 1000)
    base_scale = (
        f"scale={CANVAS_W}:{CANVAS_H}:force_original_aspect_ratio=decrease,"
        f"pad={CANVAS_W}:{CANVAS_H}:(ow-iw)/2:(oh-ih)/2:color=#141923,fps={fps},setsar=1"
    )
    if endscreen_local_start is None:
        return [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-stream_loop",
            "-1",
            "-i",
            str(visual_path),
            "-t",
            f"{duration_s:.3f}",
            "-vf",
            base_scale,
            "-r",
            str(fps),
            "-video_track_timescale",
            timescale,
            "-an",
            *encoder_args,
            str(out_clip),
        ]

    fg = [f"[0:v]{base_scale}[v_base]"]
    es_parts, v_out = _append_endscreen_safe_filter(
        "[v_base]", duration_s, fps, endscreen_local_start, endscreen_scale
    )
    fg.extend(es_parts)
    return [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-stream_loop",
        "-1",
        "-i",
        str(visual_path),
        "-filter_complex",
        ";".join(fg),
        "-map",
        v_out,
        "-t",
        f"{duration_s:.3f}",
        "-r",
        str(fps),
        "-video_track_timescale",
        timescale,
        "-an",
        *encoder_args,
        str(out_clip),
    ]


def _render_motion_html_to_clip(
    html_path: Path,
    out_clip: Path,
    duration_s: float,
    fps: int,
    encoder_args: List[str],
    endscreen_local_start: Optional[float] = None,
    endscreen_scale: float = 0.68,
) -> None:
    """
    Render a motion/*.html scene directly into FFmpeg via stdin `image2pipe` (ZERO disk PNG writes).
    Only invoked for `visual_type == "motion"` when `--render-motion-html` is enabled and no
    pre-rendered `.mp4`/`.mov` exists. Uses optional lazy Playwright import (stdlib-safe).
    """
    try:
        pw_mod = importlib.import_module("playwright.sync_api")
    except ImportError as exc:
        raise RuntimeError(
            f"Motion HTML capture requested for {html_path.name}, but optional 'playwright' "
            "is not installed. Pre-render motion/*.mp4 or install Playwright."
        ) from exc

    total_frames = max(1, int(round(duration_s * fps)))
    timescale = str(fps * 1000)
    cmd: List[str] = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "image2pipe",
        "-vcodec",
        "png",
        "-framerate",
        str(fps),
        "-i",
        "pipe:0",
    ]
    if endscreen_local_start is None:
        cmd += ["-vf", "setsar=1"]
    else:
        fg = ["[0:v]setsar=1[v_base]"]
        es_parts, v_out = _append_endscreen_safe_filter(
            "[v_base]", duration_s, fps, endscreen_local_start, endscreen_scale
        )
        fg.extend(es_parts)
        cmd += ["-filter_complex", ";".join(fg), "-map", v_out]

    cmd += [
        "-t",
        f"{duration_s:.3f}",
        "-r",
        str(fps),
        "-video_track_timescale",
        timescale,
        "-an",
        *encoder_args,
        str(out_clip),
    ]

    ff_proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert ff_proc.stdin is not None
    try:
        with pw_mod.sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": CANVAS_W, "height": CANVAS_H})
            page.goto(html_path.resolve().as_uri(), wait_until="load")
            denom = float(max(1, total_frames - 1))
            for frame_idx in range(total_frames):
                progress = frame_idx / denom if total_frames > 1 else 1.0
                page.evaluate("p => window.renderFrame && window.renderFrame(p)", progress)
                png_bytes = page.screenshot(type="png")
                ff_proc.stdin.write(png_bytes)
            browser.close()
    finally:
        try:
            ff_proc.stdin.close()
        except OSError:
            pass

    stderr_bytes = ff_proc.stderr.read() if ff_proc.stderr else b""
    rc = ff_proc.wait()
    if rc != 0:
        raise RuntimeError(
            f"Motion HTML pipe render failed for {html_path.name}: {stderr_bytes.decode('utf-8', 'replace').strip()}"
        )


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


def _resolve_scene_visual_asset(
    plan: ScenePlan,
    assets_dir: Path,
    episode_dir: Optional[Path],
    render_motion_html: bool,
) -> Tuple[Path, str]:
    """
    Resolve visual asset & route cleanly:
      - Static scenes (`visual_type != "motion"`): NEVER routed to Playwright; static image/video only.
      - Motion scenes (`visual_type == "motion"`): prefer pre-rendered `.mp4`/`.mov` in `assets_dir`,
        else `.html` in `episode_dir/motion/` (only when `render_motion_html=True`), else image fallback.
    """
    if plan.visual_type == "motion":
        video_asset = _find_scene_asset(assets_dir, plan.scene_num, (".mp4", ".mov"))
        if video_asset is not None:
            return video_asset, "motion_video"
        if render_motion_html and episode_dir is not None:
            html_cand = episode_dir / "motion" / f"motion_{plan.scene_num:03d}.html"
            if html_cand.is_file():
                return html_cand, "motion_html"
        img_fallback = _find_scene_asset(assets_dir, plan.scene_num, (".png", ".jpg", ".jpeg", ".webp"))
        if img_fallback is not None:
            return img_fallback, "static_image"
        raise FileNotFoundError(
            f"Missing visual asset for motion scene {plan.scene_num} in {assets_dir}"
        )

    # Non-motion scenes strictly bypass Playwright
    static_img = _find_scene_asset(assets_dir, plan.scene_num, (".png", ".jpg", ".jpeg", ".webp"))
    if static_img is not None:
        return static_img, "static_image"
    video_fallback = _find_scene_asset(assets_dir, plan.scene_num, (".mp4", ".mov"))
    if video_fallback is not None:
        return video_fallback, "motion_video"
    raise FileNotFoundError(f"Missing visual asset for scene {plan.scene_num} in {assets_dir}")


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
    profile: Optional[HardwareProfile] = None,
    endscreen_safe: bool = True,
    endscreen_sec: float = 15.0,
    endscreen_scale: float = 0.68,
    episode_dir: Optional[Path] = None,
    render_motion_html: bool = False,
) -> Tuple[Path, Path, List[Tuple[float, str]], List[float], bool, Optional[float]]:
    """
    Parallel multi-GPU / multi-core scene assembly with zero per-scene mux overhead:
      1. Resolve all scene visual + audio assets upfront (fail-fast).
      2. Trim all scene voice WAVs in parallel and compute exact deterministic timeline offsets.
      3. Encode all harmonized video-only segments in parallel (round-robin `-gpu 0`/`-gpu 1`
         when NVENC multi-GPU is active, or parallel CPU workers), baking End-Screen safe-frame
         ONLY on tail scenes overlapping `[total_dur - endscreen_sec, total_dur]`.
      4. Lossless `-c copy` video concat + lossless PCM voice concat, enabling zero-re-encode
         `-c:v copy` video muxing inside `mix_and_master_video()`.
    """
    resolved: List[Tuple[ScenePlan, Path, str, Path]] = []
    for plan in plans:
        visual, visual_kind = _resolve_scene_visual_asset(
            plan=plan,
            assets_dir=assets_dir,
            episode_dir=episode_dir,
            render_motion_html=render_motion_html,
        )
        audio = _find_scene_asset(audio_dir, plan.scene_num, (".wav", ".mp3", ".m4a", ".flac"))
        if audio is None:
            raise FileNotFoundError(f"Missing audio asset for scene {plan.scene_num} in {audio_dir}")
        resolved.append((plan, visual, visual_kind, audio))

    worker_count = max(1, profile.max_workers if profile is not None else 1)

    # Stage 1: Parallel audio dead-air trim -> exact per-scene durations
    def _trim_job(item: Tuple[ScenePlan, Path, str, Path]) -> Tuple[Path, float]:
        plan, _vis, _kind, audio = item
        trimmed_wav = work_dir / f"a_{plan.scene_num:03d}.wav"
        actual_dur = _trim_scene_voice_audio(audio, trimmed_wav, plan.gap_after_s, max_dead_air)
        return trimmed_wav, actual_dur

    if worker_count > 1 and len(resolved) > 1:
        with ThreadPoolExecutor(max_workers=min(worker_count, len(resolved))) as pool:
            audio_results = list(pool.map(_trim_job, resolved))
    else:
        audio_results = [_trim_job(item) for item in resolved]

    # Compute exact deterministic timeline & End-Screen window before video encoding
    scene_timings: List[Tuple[int, ScenePlan, Path, str, Path, float, float]] = []
    sfx_events: List[Tuple[float, str]] = []
    twist_drops: List[float] = []
    timeline_s = 0.0
    for idx, ((plan, visual, visual_kind, _audio), (trimmed_wav, actual_dur)) in enumerate(
        zip(resolved, audio_results)
    ):
        scene_timings.append((idx, plan, visual, visual_kind, trimmed_wav, timeline_s, actual_dur))
        if plan.bgm_silence_drop:
            twist_drops.append(round(timeline_s, 3))
        if enable_sfx:
            if plan.is_guillotine:
                sfx_events.append(
                    (round(timeline_s + max(0.0, actual_dur - plan.gap_after_s), 3), "smash_cut.wav")
                )
            elif plan.sfx_file:
                sfx_events.append((round(timeline_s, 3), plan.sfx_file))
        timeline_s += actual_dur

    total_dur = timeline_s
    endscreen_applied = bool(endscreen_safe and total_dur > endscreen_sec + 0.5)
    endscreen_start_s: Optional[float] = (
        round(total_dur - endscreen_sec, 3) if endscreen_applied else None
    )

    # Stage 2: Parallel harmonized video segment encode (round-robin across GPUs when enabled)
    def _encode_video_job(
        item: Tuple[int, ScenePlan, Path, str, Path, float, float]
    ) -> Path:
        slot, plan, visual, visual_kind, _wav, scene_start_s, actual_dur = item
        v_clip = work_dir / f"v_{plan.scene_num:03d}.mp4"
        worker_enc_args = (
            encoder_args_for_worker(profile, slot) if profile is not None else list(encoder_args)
        )
        scene_end_s = scene_start_s + actual_dur
        es_local_start: Optional[float] = None
        if endscreen_start_s is not None and scene_end_s > endscreen_start_s + 0.001:
            es_local_start = max(0.0, round(endscreen_start_s - scene_start_s, 3))

        if visual_kind == "static_image":
            beats = compute_anti_freeze_beats(
                duration_s=actual_dur,
                start_s=scene_start_s,
                visual_type=plan.visual_type,
                enable_ken_burns=enable_ken_burns,
            )
            _render_static_scene_clip(
                image_path=visual,
                out_clip=v_clip,
                duration_s=actual_dur,
                beats=beats,
                camera_motion=plan.camera_motion,
                fps=fps,
                encoder_args=worker_enc_args,
                enable_ken_burns=enable_ken_burns,
                endscreen_local_start=es_local_start,
                endscreen_scale=endscreen_scale,
            )
        elif visual_kind == "motion_html":
            _render_motion_html_to_clip(
                html_path=visual,
                out_clip=v_clip,
                duration_s=actual_dur,
                fps=fps,
                encoder_args=worker_enc_args,
                endscreen_local_start=es_local_start,
                endscreen_scale=endscreen_scale,
            )
        else:
            cmd = _build_motion_conform_cmd(
                visual_path=visual,
                out_clip=v_clip,
                duration_s=actual_dur,
                fps=fps,
                encoder_args=worker_enc_args,
                endscreen_local_start=es_local_start,
                endscreen_scale=endscreen_scale,
            )
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode != 0:
                raise RuntimeError(f"Motion clip conform failed for {visual.name}: {proc.stderr.strip()}")
        return v_clip

    if worker_count > 1 and len(scene_timings) > 1:
        with ThreadPoolExecutor(max_workers=min(worker_count, len(scene_timings))) as pool:
            v_clips = list(pool.map(_encode_video_job, scene_timings))
    else:
        v_clips = [_encode_video_job(item) for item in scene_timings]

    # Stage 3: Lossless `-c copy` video concat + lossless PCM voice concat
    v_concat_list = work_dir / "v_concat_list.txt"
    v_concat_list.write_text(
        "\n".join(f"file '{p.as_posix()}'" for p in v_clips) + "\n",
        encoding="utf-8",
    )
    assembled_video = work_dir / "assembled_video.mp4"
    v_cat_cmd = [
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
        str(v_concat_list),
        "-c",
        "copy",
        str(assembled_video),
    ]
    proc = subprocess.run(v_cat_cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"Lossless video concat failed: {proc.stderr.strip()}")

    a_concat_list = work_dir / "a_concat_list.txt"
    a_concat_list.write_text(
        "\n".join(f"file '{item[4].as_posix()}'" for item in scene_timings) + "\n",
        encoding="utf-8",
    )
    assembled_voice = work_dir / "assembled_voice.wav"
    a_cat_cmd = [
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
        str(a_concat_list),
        "-c",
        "copy",
        str(assembled_voice),
    ]
    proc = subprocess.run(a_cat_cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"Lossless voice concat failed: {proc.stderr.strip()}")

    return (
        assembled_video,
        assembled_voice,
        sfx_events,
        twist_drops,
        endscreen_applied,
        endscreen_start_s,
    )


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
    video_already_harmonized: bool = False,
    endscreen_already_applied: bool = False,
    endscreen_start_s_override: Optional[float] = None,
) -> dict:
    """
    Single-pass FFmpeg video+audio mastering graph:
      - Safe Stream Copy Guard: uses lossless `-c:v copy` (audio-only mastering) ONLY when
        `video_already_harmonized=True`, `apply_pacing_guard=False`, and no global video filter
        (including final-15s End-Screen safe-frame) would be dropped. Otherwise executes the
        full video filtergraph so zero visual features ever regress.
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

    # ---- VIDEO FILTERGRAPH vs SAFE LOSSLESS STREAM COPY ----
    needs_endscreen_filter = bool(
        endscreen_safe and (not endscreen_already_applied) and total_dur > endscreen_sec + 0.5
    )
    can_stream_copy_video = bool(
        video_already_harmonized and (not apply_pacing_guard) and (not needs_endscreen_filter)
    )

    endscreen_applied = bool(endscreen_already_applied)
    endscreen_start_s: Optional[float] = endscreen_start_s_override

    if can_stream_copy_video:
        current_v = "0:v:0"
    else:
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
        if needs_endscreen_filter:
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
    ]
    if can_stream_copy_video:
        cmd += ["-c:v", "copy"]
    else:
        cmd += ["-r", str(fps), *encoder_args]

    cmd += [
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
        "video_stream_copied": can_stream_copy_video,
        "loudnorm": f"I={loudnorm_i}:TP={loudnorm_tp}:LRA={loudnorm_lra}",
    }


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="render_episode.py",
        description=(
            "$0 Kaggle/local FFmpeg episode renderer & audio mastering engine. "
            "Auto-detects dual GPU (NVENC) vs CPU (libx264) profiles, uses RAM-backed /dev/shm "
            "when >= 2 GB free, defaults to rock-steady 1920x1080 @ 30fps static framing and "
            "transition SFX OFF, and avoids double video re-encoding via lossless stream copy."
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
        help="Video encoder: auto probes h264_nvenc (multi-GPU aware) and falls back to libx264 CPU (default: auto).",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=0,
        help="Parallel scene worker count (0 = auto from hardware_profile.py).",
    )
    parser.add_argument(
        "--work-dir",
        type=Path,
        default=None,
        help="Optional temp work directory root (default: /dev/shm when >= 2 GB free, else /tmp).",
    )
    parser.add_argument(
        "--render-motion-html",
        action="store_true",
        help="Opt-in piped Playwright capture for visual_type=motion HTML scenes lacking pre-rendered .mp4 (static scenes never use Playwright).",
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
        help="Inspect 04_scenes.csv render plan (beats, dead-air caps, guillotine cuts, SFX, hardware profile) without encoding.",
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
        locked_enforced = enforce_locked_preferences(
            episode_dir=args.episode,
            master_video=args.master_video,
            enable_ken_burns=args.enable_ken_burns,
            enable_pacing_guard=bool(args.enable_pacing_guard and not args.no_pacing_guard),
            enable_sfx=args.enable_sfx,
            sfx_events_raw=args.sfx_events,
        )

        profile = detect_hardware_profile(
            preference=args.encoder,
            workers_override=args.workers,
            min_shm_free_bytes=SHM_MIN_FREE_BYTES,
        )
        encoder_name = profile.encoder
        encoder_args = list(profile.base_encoder_args)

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
            effective_schema = "v2" if any(p.schema_version == "v2" for p in plans) else "v1"
            report = {
                "mode": "dry_run",
                "episode": str(args.episode),
                "schema_version": effective_schema,
                "locked_preferences_enforced": locked_enforced,
                "encoder_detected": encoder_name,
                "hardware_profile": asdict(profile),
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
                lock_state = "on" if locked_enforced else "legacy"
                print(
                    f"DRY-RUN OK | episode={args.episode} | schema={effective_schema} | "
                    f"locked_prefs={lock_state} | "
                    f"encoder={encoder_name} (gpus={profile.gpu_count}, workers={profile.max_workers}, "
                    f"work_dir={profile.work_dir_root}) | scenes={len(plans)} | est={est_total}s | "
                    f"ken_burns={kb_state} | anti_freeze_splits={report['static_scenes_split_by_antifreeze']} | "
                    f"guillotine={report['guillotine_cuts']} | sfx={sfx_state} | sfx_hits={report['sfx_hits_scheduled']}"
                )
            return 0

        if args.out is None:
            raise ValueError("--out is required unless --dry-run is set.")

        if args.work_dir is not None:
            work_root = args.work_dir
            work_root.mkdir(parents=True, exist_ok=True)
            work_is_ram = str(work_root.resolve()).startswith("/dev/shm")
        else:
            work_root, work_is_ram = select_work_dir_root(min_free_bytes=SHM_MIN_FREE_BYTES)

        with tempfile.TemporaryDirectory(prefix="render_ep_", dir=str(work_root)) as tmp_str:
            work_dir = Path(tmp_str)
            dead_air_cuts = 0
            video_already_harmonized = False
            endscreen_already_applied = False
            endscreen_start_override: Optional[float] = None
            voice_track: Optional[Path] = args.voice_audio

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
                (
                    src_video,
                    assembled_voice,
                    sfx_events,
                    twist_drops,
                    endscreen_already_applied,
                    endscreen_start_override,
                ) = _assemble_episode_timeline(
                    plans=plans,
                    assets_dir=args.assets_dir,
                    audio_dir=args.audio_dir,
                    work_dir=work_dir,
                    max_dead_air=args.max_dead_air,
                    fps=args.fps,
                    encoder_args=encoder_args,
                    enable_ken_burns=args.enable_ken_burns,
                    enable_sfx=args.enable_sfx,
                    profile=profile,
                    endscreen_safe=not args.no_endscreen_safe,
                    endscreen_sec=args.endscreen_sec,
                    endscreen_scale=args.endscreen_scale,
                    episode_dir=args.episode,
                    render_motion_html=args.render_motion_html,
                )
                voice_track = assembled_voice
                video_already_harmonized = True
                apply_pacing = False

            result = mix_and_master_video(
                video_in=src_video,
                out_mp4=args.out,
                sfx_dir=args.sfx_dir,
                encoder_args=encoder_args,
                voice_audio=voice_track,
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
                video_already_harmonized=video_already_harmonized,
                endscreen_already_applied=endscreen_already_applied,
                endscreen_start_s_override=endscreen_start_override,
            )
            result["encoder"] = encoder_name
            result["gpu_count"] = profile.gpu_count
            result["workers"] = profile.max_workers
            result["work_dir_root"] = str(work_root)
            result["work_dir_is_ram"] = work_is_ram
            result["dead_air_gaps_trimmed"] = dead_air_cuts
            result["ken_burns_enabled"] = bool(args.enable_ken_burns)
            result["sfx_enabled"] = bool(args.enable_sfx)

        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(
                f"OK: Rendered {result['out']} ({result['duration_s']}s, encoder={result['encoder']}, "
                f"gpus={result['gpu_count']}, workers={result['workers']}, "
                f"video_copy={result['video_stream_copied']}, ken_burns={result['ken_burns_enabled']}, "
                f"bgm={result['bgm_db']}dB@{result['bgm_start_s']}s, sfx={result['sfx_events_mixed']}, "
                f"endscreen_safe={result['endscreen_safe_applied']}, loudnorm={result['loudnorm']})"
            )
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
