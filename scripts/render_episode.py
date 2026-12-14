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
import hashlib
import importlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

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
from scene_schema import (  # noqa: E402
    normalize_scene_row,
    parse_overlay_effect,
    parse_progressive_text,
)

CANVAS_W = 1920
CANVAS_H = 1080
DEFAULT_FPS = 30
DEFAULT_SAMPLE_RATE = 48000
DEFAULT_ENDSCREEN_SCALE = 1.0
ENDSCREEN_OVERLAY_GUARD_SEC = 16.0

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


AUDIO_SPECS_PATH = SCRIPTS_DIR.parent / "config" / "audio_specs.json"
MOTION_SPECS_PATH = SCRIPTS_DIR.parent / "config" / "motion_specs.json"

DEFAULT_AUDIO_SPECS: Dict[str, Any] = {
    "schema_version": 3,
    "tts_engines": {
        "draft_fast": {
            "model": "kokoro-82m-v1.0-onnx",
            "voice_blend_default": "0.75 * am_michael + 0.25 * am_fenrir",
            "speed_bounds": [0.92, 1.04],
            "speed_presets": {"takeaway": 0.93, "baseline": 0.98, "setup": 1.03},
            "trim": False,
        },
        "final_expressive": {
            "model": "chatterbox-original-500m",
            "fixed_seed_default": 42,
            "cache_conditionals_per_exaggeration": True,
            "subprocess_chunk_scenes": [25, 30],
            "prosody_presets": {
                "calm_exposition": {
                    "exaggeration": 0.48,
                    "cfg_weight": 0.50,
                    "temperature": 0.60,
                    "repetition_penalty": 1.2,
                },
                "punchline_emphasis": {
                    "exaggeration": 0.68,
                    "cfg_weight": 0.32,
                    "temperature": 0.60,
                    "repetition_penalty": 1.2,
                },
            },
            "exaggeration_bounds": [0.40, 0.75],
        },
    },
    "clip_boundary_trim": {
        "rms_gate_dbfs": -45.0,
        "frame_ms": 10.0,
        "hop_ms": 2.0,
        "lead_in_pad_ms": 15.0,
        "tail_pad_ms": 70.0,
        "fade_in_ms": 10.0,
        "fade_out_ms": 20.0,
    },
    "ffmpeg_mastering": {
        "sample_rate_hz": 48000,
        "channels": "stereo",
        "loudnorm_passes": 2,
        "loudnorm_linear_required": True,
        "target_lufs": -14.0,
        "target_tp_dbtp": -1.5,
        "target_lra": 11.0,
        "pre_limiter_linear": 0.84,
        "voice_chain": (
            "highpass=f=80,"
            "equalizer=f=180:t=q:w=1.2:g=2.0,"
            "equalizer=f=3200:t=q:w=1.5:g=1.5,"
            "deesser=i=0.35:m=0.5:f=0.5:s=o,"
            "acompressor=threshold=0.1:ratio=2.5:attack=15:release=180:knee=4:makeup=1.25"
        ),
        "default_bgm_path": "assets/bgm/default_ambient.mp3",
        "default_bgm_db": -22.0,
        "bgm_volume_db": -22.0,
        "bgm_sidechain": "sidechaincompress=threshold=0.03:ratio=4:attack=15:release=750:knee=4:level_sc=1",
        "amix_normalize": 0,
        "output_codec": "aac",
        "output_bitrate": "192k",
    },
}

DEFAULT_MOTION_SPECS: Dict[str, Any] = {
    "schema_version": 3,
    "hard_constraints": {"camera_wobble_pct": 0, "transition_sfx_count": 0},
    "motion_budget": {
        "tiers": {
            "type_a_svg_overlay": {"v1_engine": "playwright_roughjs_rgba_png"},
            "type_b_subpixel_ken_burns": {"v1_engine": "opencv_warpaffine_float32"},
            "type_c_kinetic_diagram": {"v1_engine": "playwright_svg_stroke_dashoffset"},
            "type_d_comparison_card": {"v1_engine": "playwright_html_2col_card"},
        }
    },
    "subtle_motion": {
        "target_ratio": 0.35,
        "static_ratio": 0.65,
        "max_consecutive_motion": 1,
        "no_repeat_style": True,
        "precision": "float32",
        "interpolation": "INTER_LINEAR",
        "styles": {
            "pan_x": {"weight": 0.40, "px": 18},
            "drift_diag": {"weight": 0.30, "px_x": 10, "px_y": 8},
            "micro_zoom": {"weight": 0.30, "start_scale": 1.0, "end_scale": 1.035},
        },
    },
    "progressive_text": {
        "beats_min": 2,
        "beats_max": 4,
        "top_safe_band_pct": 25,
        "backdrop_gradient_opacity": 0.45,
        "replace_white_stat_cards": True,
    },
    "speech_bubbles": {
        "max_per_episode": 5,
        "max_words": 3,
    },
    "kinetic_overlays": {
        "enabled": True,
        "types": ["kinetic_punchline", "strikethrough", "check_x"],
    },
}

MOTION_TIER_ALIASES: Dict[str, str] = {
    "type_a": "type_a",
    "type_a_svg_overlay": "type_a",
    "type_b": "type_b",
    "type_b_subpixel_ken_burns": "type_b",
    "type_c": "type_c",
    "type_c_kinetic_diagram": "type_c",
    "type_d": "type_d",
    "type_d_comparison_card": "type_d",
}


def _deep_merge_dict(base: dict, override: dict) -> dict:
    merged = json.loads(json.dumps(base))
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k] = _deep_merge_dict(merged[k], v)
        else:
            merged[k] = v
    return merged


def load_audio_specs(path: Optional[Path] = None) -> dict:
    """Load canonical v3 audio specs from config/audio_specs.json with safe defaults."""
    target = path if path is not None else AUDIO_SPECS_PATH
    if not target.is_file():
        return json.loads(json.dumps(DEFAULT_AUDIO_SPECS))
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Failed to parse audio specs at {target}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"Invalid audio specs at {target}: expected JSON object")
    return _deep_merge_dict(DEFAULT_AUDIO_SPECS, data)


def _default_bgm_db_from_specs(audio_specs: dict) -> float:
    """Resolve canonical default BGM level (dB) from config/audio_specs.json."""
    m_cfg = audio_specs.get("ffmpeg_mastering", {}) if isinstance(audio_specs, dict) else {}
    for val in (
        m_cfg.get("default_bgm_db"),
        audio_specs.get("default_bgm_db") if isinstance(audio_specs, dict) else None,
        m_cfg.get("bgm_volume_db"),
    ):
        if val is not None:
            return float(val)
    return -22.0


def resolve_bgm_source(
    explicit_bgm: Optional[Path] = None,
    episode_dir: Optional[Path] = None,
    sfx_dir: Optional[Path] = None,
    audio_specs: Optional[dict] = None,
    ensure_fallback: bool = True,
) -> Tuple[Optional[Path], str]:
    """
    Resolve BGM audio file in strict priority order:
      1. Explicit `--bgm` CLI path
      2. Episode-local BGM file (`bgm.{mp3,wav,m4a,flac}` or `bgm_bed.{mp3,wav}`)
      3. Repo default ambient BGM from `config/audio_specs.json` (`assets/bgm/default_ambient.mp3`)
      4. Procedural `sfx_dir/bgm_bed.wav` fallback
    """
    if explicit_bgm is not None:
        if not explicit_bgm.is_file():
            raise FileNotFoundError(f"Explicit --bgm file not found: {explicit_bgm}")
        return explicit_bgm, "explicit"

    if episode_dir is not None:
        search_dirs = [episode_dir]
        if (episode_dir / "audio").is_dir():
            search_dirs.append(episode_dir / "audio")
        for sdir in search_dirs:
            for fname in ("bgm.mp3", "bgm.wav", "bgm.m4a", "bgm.flac", "bgm_bed.mp3", "bgm_bed.wav"):
                cand = sdir / fname
                if cand.is_file():
                    return cand, "episode"

    specs = audio_specs if audio_specs is not None else load_audio_specs()
    m_cfg = specs.get("ffmpeg_mastering", {}) if isinstance(specs, dict) else {}
    raw_default = (
        m_cfg.get("default_bgm_path")
        or (specs.get("default_bgm_path") if isinstance(specs, dict) else None)
        or "assets/bgm/default_ambient.mp3"
    )
    default_path = Path(str(raw_default))
    if not default_path.is_absolute():
        default_path = SCRIPTS_DIR.parent / default_path
    if default_path.is_file():
        return default_path, "default_ambient"

    if sfx_dir is not None:
        if ensure_fallback:
            ensure_sfx_pack(sfx_dir)
        return sfx_dir / "bgm_bed.wav", "procedural_fallback"
    return None, "none"


def _is_in_final_overlay_guard(
    scene_start_s: float,
    scene_end_s: float,
    total_dur: float,
    guard_sec: float = ENDSCREEN_OVERLAY_GUARD_SEC,
) -> bool:
    """Return True when a scene's start or active window overlaps the final `guard_sec` seconds."""
    if total_dur <= 0.0 or guard_sec <= 0.0:
        return False
    guard_start_s = max(0.0, total_dur - guard_sec)
    return scene_start_s >= guard_start_s - 0.001 or scene_end_s > guard_start_s + 0.001


def load_motion_specs(path: Optional[Path] = None) -> dict:
    """Load canonical v3 motion specs from config/motion_specs.json with safe defaults."""
    target = path if path is not None else MOTION_SPECS_PATH
    if not target.is_file():
        return json.loads(json.dumps(DEFAULT_MOTION_SPECS))
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Failed to parse motion specs at {target}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"Invalid motion specs at {target}: expected JSON object")
    return _deep_merge_dict(DEFAULT_MOTION_SPECS, data)


def _normalize_motion_tier(raw: str) -> str:
    return MOTION_TIER_ALIASES.get((raw or "").strip().lower(), "")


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
    motion_tier: str = ""
    narration_part: str = ""
    tts_rate: str = ""
    pause_ms: int = 0
    prosody_preset: str = "calm_exposition"
    exaggeration: Optional[float] = None
    motion_style: str = ""
    progressive_text: str = ""
    overlay_effect: str = ""
    speech_bubble: str = ""
    resolved_motion_style: str = "static"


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


def enforce_speech_bubble_cap(
    plans: List[ScenePlan],
    motion_specs: Optional[dict] = None,
) -> List[int]:
    """
    Enforce config/motion_specs.json speech_bubbles.max_per_episode cap (default 5)
    and max_words cap (default 3). Clears speech_bubble on scenes exceeding the episode
    cap and returns the list of suppressed scene numbers.
    """
    specs = motion_specs if motion_specs is not None else load_motion_specs()
    sb_cfg = specs.get("speech_bubbles") if isinstance(specs.get("speech_bubbles"), dict) else {}
    max_per_ep = int(sb_cfg.get("max_per_episode", 5))
    max_words = int(sb_cfg.get("max_words", 3))

    kept = 0
    suppressed: List[int] = []
    for plan in plans:
        raw = (plan.speech_bubble or "").strip()
        if not raw:
            plan.speech_bubble = ""
            continue
        words = [w for w in raw.split() if w]
        if len(words) > max_words:
            raw = " ".join(words[:max_words])
        if kept < max_per_ep:
            plan.speech_bubble = raw
            kept += 1
        else:
            plan.speech_bubble = ""
            suppressed.append(plan.scene_num)
    return suppressed


def assign_subtle_motion_styles(
    plans: List[ScenePlan],
    motion_specs: Optional[dict] = None,
    enable_auto: bool = False,
) -> Dict[int, str]:
    """
    Deterministic 35% subtle float32 camera-motion / 65% static selector.
    - Reads target_ratio, max_consecutive_motion, no_repeat_style, and style weights
      from config/motion_specs.json (`subtle_motion`).
    - Respects explicit per-scene `motion_style` ('static', 'pan_x', 'drift_diag', 'micro_zoom').
    - Activates auto-selection on static scenes when `motion_style == 'auto'` OR
      (`enable_auto=True` and `motion_style == ''`).
    - Never exceeds `max_consecutive_motion` (default 1) and never repeats the same
      motion style back-to-back across auto-assigned motion scenes (`no_repeat_style=True`).
    """
    specs = motion_specs if motion_specs is not None else load_motion_specs()
    sm_cfg = specs.get("subtle_motion") if isinstance(specs.get("subtle_motion"), dict) else {}
    target_ratio = max(0.0, min(1.0, float(sm_cfg.get("target_ratio", 0.35))))
    max_consec = max(1, int(sm_cfg.get("max_consecutive_motion", 1)))
    no_repeat = bool(sm_cfg.get("no_repeat_style", True))

    styles_cfg = sm_cfg.get("styles") if isinstance(sm_cfg.get("styles"), dict) else {}
    ordered_styles: List[Tuple[str, float]] = []
    for style_name in ("pan_x", "drift_diag", "micro_zoom"):
        entry = styles_cfg.get(style_name) if isinstance(styles_cfg.get(style_name), dict) else {}
        weight = float(entry.get("weight", 0.0))
        if weight > 0.0:
            ordered_styles.append((style_name, weight))
    if not ordered_styles:
        ordered_styles = [("pan_x", 0.40), ("drift_diag", 0.30), ("micro_zoom", 0.30)]

    total_w = sum(w for _, w in ordered_styles)
    norm_styles = [(name, w / total_w) for name, w in ordered_styles]
    explicit_motion_names = {name for name, _ in norm_styles}

    style_counts: Dict[str, int] = {name: 0 for name, _ in norm_styles}
    total_motion_assigned = 0
    consecutive_motion = 0
    last_motion_style = ""
    budget = 0.0
    assignments: Dict[int, str] = {}

    def _pick_next_style() -> str:
        candidates = [
            (name, w)
            for name, w in norm_styles
            if not (no_repeat and len(norm_styles) > 1 and name == last_motion_style)
        ]
        if not candidates:
            candidates = list(norm_styles)
        # Deterministic weighted deficit selection (matches target weights without back-to-back repeats)
        best_name, _ = max(
            candidates,
            key=lambda item: (
                round(item[1] * (total_motion_assigned + 1) - style_counts[item[0]], 9),
                item[1],
                item[0],
            ),
        )
        return best_name

    for plan in plans:
        if plan.visual_type != "scene":
            assignments[plan.scene_num] = "static"
            plan.resolved_motion_style = "static"
            consecutive_motion = 0
            continue

        raw_style = (plan.motion_style or "").strip().lower()
        if raw_style in explicit_motion_names:
            chosen = raw_style
            style_counts[chosen] = style_counts.get(chosen, 0) + 1
            total_motion_assigned += 1
            consecutive_motion += 1
            last_motion_style = chosen
        elif raw_style == "static":
            chosen = "static"
            consecutive_motion = 0
        elif raw_style == "auto" or (raw_style == "" and enable_auto):
            budget += target_ratio
            if budget >= 1.0 - 1e-9 and consecutive_motion < max_consec:
                chosen = _pick_next_style()
                budget -= 1.0
                style_counts[chosen] += 1
                total_motion_assigned += 1
                consecutive_motion += 1
                last_motion_style = chosen
            else:
                chosen = "static"
                consecutive_motion = 0
        else:
            chosen = "static"
            consecutive_motion = 0

        assignments[plan.scene_num] = chosen
        plan.resolved_motion_style = chosen

    return assignments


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
    enable_subtle_motion: bool = False,
    motion_specs: Optional[dict] = None,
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

            motion_tier = _normalize_motion_tier(row.get("motion_tier") or "")
            raw_preset = (row.get("prosody_preset") or "").strip().lower()
            if raw_preset in ("calm_exposition", "punchline_emphasis"):
                prosody_preset = raw_preset
            elif "punch" in audio_cue or "reveal" in audio_cue or "emphasis" in audio_cue or is_guillotine:
                prosody_preset = "punchline_emphasis"
            else:
                prosody_preset = "calm_exposition"
            raw_exag = (row.get("exaggeration") or "").strip()
            exaggeration: Optional[float] = None
            if raw_exag:
                try:
                    exaggeration = float(raw_exag)
                except ValueError:
                    exaggeration = None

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
                    motion_tier=motion_tier,
                    narration_part=narration,
                    tts_rate=tts_rate,
                    pause_ms=pause_ms,
                    prosody_preset=prosody_preset,
                    exaggeration=exaggeration,
                    motion_style=norm.get("motion_style", ""),
                    progressive_text=norm.get("progressive_text", ""),
                    overlay_effect=norm.get("overlay_effect", ""),
                    speech_bubble=norm.get("speech_bubble", ""),
                )
            )
            cursor_s += dur_s + gap_after_s

    specs = motion_specs if motion_specs is not None else load_motion_specs()
    suppressed_bubbles = enforce_speech_bubble_cap(plans, motion_specs=specs)
    if suppressed_bubbles:
        print(
            f"INFO: Capped speech_bubble to max_per_episode; suppressed on scenes {suppressed_bubbles}.",
            file=sys.stderr,
        )
    assign_subtle_motion_styles(plans, motion_specs=specs, enable_auto=enable_subtle_motion)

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
    endscreen_scale: float = DEFAULT_ENDSCREEN_SCALE,
) -> Tuple[List[str], str]:
    """
    Append per-scene YouTube End-Screen safe-frame filter matching mix_and_master_video()
    pixel-for-pixel so Pass 1 segments stay 100% lossless `-c:v copy` eligible in Pass 2.
    When `endscreen_scale >= 0.999` (default 1.0), preserves strict 1920x1080 full-frame lock
    with zero border scaling or shrinking.
    """
    if endscreen_local_start is None or endscreen_scale >= 0.999:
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
    endscreen_scale: float = DEFAULT_ENDSCREEN_SCALE,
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
    endscreen_scale: float = DEFAULT_ENDSCREEN_SCALE,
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
    endscreen_scale: float = DEFAULT_ENDSCREEN_SCALE,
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
    endscreen_scale: float = DEFAULT_ENDSCREEN_SCALE,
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


# =============================================================================
# v1 4-Tier Motion Renderers (Type A RGBA SVG Overlay, Type B OpenCV Ken Burns)
# =============================================================================


def _render_type_a_overlay_png(html_path: Path, out_png: Path) -> Path:
    """Render a transparent 1920x1080 RGBA PNG overlay from motion/*.html via lazy Playwright."""
    try:
        pw_mod = importlib.import_module("playwright.sync_api")
    except ImportError as exc:
        raise RuntimeError(
            f"Type A RGBA overlay capture requested for {html_path.name}, but optional 'playwright' "
            "is not installed. Install playwright (`playwright install chromium && playwright install-deps chromium`)."
        ) from exc

    out_png.parent.mkdir(parents=True, exist_ok=True)
    with pw_mod.sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": CANVAS_W, "height": CANVAS_H})
        page.goto(html_path.resolve().as_uri(), wait_until="load")
        page.evaluate("() => window.renderFrame && window.renderFrame(1.0)")
        page.screenshot(path=str(out_png), type="png", omit_background=True)
        browser.close()
    return out_png


def _build_type_a_composite_cmd(
    base_image: Optional[Path],
    overlay_png: Path,
    out_clip: Path,
    duration_s: float,
    fps: int,
    encoder_args: List[str],
    endscreen_local_start: Optional[float] = None,
    endscreen_scale: float = DEFAULT_ENDSCREEN_SCALE,
) -> List[str]:
    """
    Composite a Type A transparent RGBA PNG overlay onto the scene's static base PNG using
    `format=rgba,fade=t=in:st=0.3:d=0.2:alpha=1`. Falls back cleanly with a logged error
    to an Editorial Paper (#FAF8F5) matte if base_image is missing.
    """
    timescale = str(fps * 1000)
    cmd: List[str] = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    fg: List[str] = []

    if base_image is not None and base_image.is_file():
        cmd += ["-loop", "1", "-framerate", str(fps), "-i", str(base_image)]
        cmd += ["-loop", "1", "-framerate", str(fps), "-i", str(overlay_png)]
        fg.append(
            f"[0:v]scale={CANVAS_W}:{CANVAS_H}:force_original_aspect_ratio=decrease,"
            f"pad={CANVAS_W}:{CANVAS_H}:(ow-iw)/2:(oh-ih)/2:color=#141923,setsar=1[v_bg]"
        )
        fg.append(
            f"[1:v]scale={CANVAS_W}:{CANVAS_H}:force_original_aspect_ratio=decrease,"
            f"pad={CANVAS_W}:{CANVAS_H}:(ow-iw)/2:(oh-ih)/2:color=0x00000000,"
            "format=rgba,fade=t=in:st=0.3:d=0.2:alpha=1[v_ov]"
        )
    else:
        print(
            f"ERROR/FALLBACK (type_a): Static base PNG missing for {overlay_png.name}; "
            "falling back to solid #FAF8F5 editorial paper matte.",
            file=sys.stderr,
        )
        cmd += ["-loop", "1", "-framerate", str(fps), "-i", str(overlay_png)]
        fg.append(f"color=c=#FAF8F5:s={CANVAS_W}x{CANVAS_H}:r={fps}:d={duration_s:.3f}[v_bg]")
        fg.append(
            f"[0:v]scale={CANVAS_W}:{CANVAS_H}:force_original_aspect_ratio=decrease,"
            f"pad={CANVAS_W}:{CANVAS_H}:(ow-iw)/2:(oh-ih)/2:color=0x00000000,"
            "format=rgba,fade=t=in:st=0.3:d=0.2:alpha=1[v_ov]"
        )

    fg.append("[v_bg][v_ov]overlay=0:0:shortest=1,format=yuv420p,setsar=1[v_comp]")
    v_out = "[v_comp]"
    if endscreen_local_start is not None:
        es_parts, v_out = _append_endscreen_safe_filter(
            v_out, duration_s, fps, endscreen_local_start, endscreen_scale
        )
        fg.extend(es_parts)

    cmd += [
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
    return cmd


def _render_solid_matte_clip(
    out_clip: Path,
    duration_s: float,
    fps: int,
    encoder_args: List[str],
    color: str = "#FAF8F5",
    endscreen_local_start: Optional[float] = None,
    endscreen_scale: float = DEFAULT_ENDSCREEN_SCALE,
) -> None:
    """Render a clean solid Editorial Paper matte clip when a suppressed type_a overlay has no base PNG."""
    timescale = str(fps * 1000)
    fg = [f"color=c={color}:s={CANVAS_W}x{CANVAS_H}:r={fps}:d={duration_s:.3f},setsar=1[v_base]"]
    v_out = "[v_base]"
    if endscreen_local_start is not None:
        es_parts, v_out = _append_endscreen_safe_filter(
            v_out, duration_s, fps, endscreen_local_start, endscreen_scale
        )
        fg.extend(es_parts)
    cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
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
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"Solid matte clip render failed: {proc.stderr.strip()}")


def _render_type_a_overlay_clip(
    html_or_png_path: Path,
    base_image: Optional[Path],
    out_clip: Path,
    work_dir: Path,
    scene_num: int,
    duration_s: float,
    fps: int,
    encoder_args: List[str],
    endscreen_local_start: Optional[float] = None,
    endscreen_scale: float = DEFAULT_ENDSCREEN_SCALE,
) -> None:
    """Render Type A RGBA SVG overlay and composite over static base PNG."""
    if html_or_png_path.suffix.lower() == ".html":
        overlay_png = work_dir / f"type_a_ov_{scene_num:03d}.png"
        _render_type_a_overlay_png(html_or_png_path, overlay_png)
    else:
        overlay_png = html_or_png_path

    cmd = _build_type_a_composite_cmd(
        base_image=base_image,
        overlay_png=overlay_png,
        out_clip=out_clip,
        duration_s=duration_s,
        fps=fps,
        encoder_args=encoder_args,
        endscreen_local_start=endscreen_local_start,
        endscreen_scale=endscreen_scale,
    )
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            f"Type A RGBA composite failed for scene {scene_num:03d}: {proc.stderr.strip()}"
        )


def generate_ken_burns_frame(
    base_img: Any,
    progress: float,
    zoom_start: float = 1.00,
    zoom_end: float = 1.06,
    out_size: Tuple[int, int] = (CANVAS_W, CANVAS_H),
) -> Any:
    """
    Generate one Type B sub-pixel Ken Burns frame using OpenCV `cv2.warpAffine` with a
    `float32` affine matrix, `INTER_CUBIC`, `BORDER_REPLICATE`, cubic ease-out
    (`1.00 -> 1.06`), and strictly 0.0 rotation / 0.0 jitter (0% wobble).
    """
    try:
        np = importlib.import_module("numpy")
        cv2 = importlib.import_module("cv2")
    except ImportError as exc:
        raise RuntimeError(
            "Type B sub-pixel Ken Burns requires optional 'opencv-python-headless' and 'numpy'."
        ) from exc

    out_w, out_h = int(out_size[0]), int(out_size[1])
    src_h, src_w = base_img.shape[:2]
    if (src_w, src_h) != (out_w, out_h):
        src = cv2.resize(base_img, (out_w, out_h), interpolation=cv2.INTER_CUBIC)
    else:
        src = base_img

    t = max(0.0, min(1.0, float(progress)))
    eased = 1.0 - (1.0 - t) ** 3  # cubic ease-out
    scale = float(zoom_start + (zoom_end - zoom_start) * eased)

    cx = out_w * 0.5
    cy = out_h * 0.5
    # Pure center-locked uniform scale: 0.0 rotation, 0.0 jitter
    mat = np.array(
        [
            [scale, 0.0, cx * (1.0 - scale)],
            [0.0, scale, cy * (1.0 - scale)],
        ],
        dtype=np.float32,
    )
    return cv2.warpAffine(
        src,
        mat,
        (out_w, out_h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE,
    )


def _render_type_b_ken_burns_clip(
    image_path: Path,
    out_clip: Path,
    duration_s: float,
    fps: int,
    encoder_args: List[str],
    endscreen_local_start: Optional[float] = None,
    endscreen_scale: float = DEFAULT_ENDSCREEN_SCALE,
    zoom_start: float = 1.00,
    zoom_end: float = 1.06,
) -> None:
    """Render Type B sub-pixel Ken Burns clip from static base PNG via OpenCV float32 warpAffine."""
    try:
        cv2 = importlib.import_module("cv2")
    except ImportError as exc:
        raise RuntimeError(
            f"Type B Ken Burns requested for {image_path.name}, but optional 'cv2' is not installed."
        ) from exc

    base_img = cv2.imread(str(image_path), cv2.IMREAD_COLOR)
    if base_img is None:
        raise RuntimeError(f"Type B Ken Burns failed to read base image: {image_path}")

    total_frames = max(1, int(round(duration_s * fps)))
    timescale = str(fps * 1000)
    cmd: List[str] = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{CANVAS_W}x{CANVAS_H}",
        "-r",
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
        denom = float(max(1, total_frames - 1))
        for frame_idx in range(total_frames):
            progress = frame_idx / denom if total_frames > 1 else 1.0
            frame = generate_ken_burns_frame(
                base_img=base_img,
                progress=progress,
                zoom_start=zoom_start,
                zoom_end=zoom_end,
                out_size=(CANVAS_W, CANVAS_H),
            )
            ff_proc.stdin.write(frame.tobytes())
    finally:
        try:
            ff_proc.stdin.close()
        except OSError:
            pass

    stderr_bytes = ff_proc.stderr.read() if ff_proc.stderr else b""
    rc = ff_proc.wait()
    if rc != 0:
        raise RuntimeError(
            f"Type B Ken Burns pipe render failed for {image_path.name}: "
            f"{stderr_bytes.decode('utf-8', 'replace').strip()}"
        )


# =============================================================================
# PR #3 Visual Engine: 35% Subtle float32 Motion, Progressive Text & Overlays
# =============================================================================


def compute_progressive_beat_timestamps(
    beats: List[str],
    duration_s: float,
    word_timestamps: Optional[List[Dict[str, Any]]] = None,
) -> List[float]:
    """
    Compute per-beat reveal timestamps (seconds from scene start) for progressive_text.
    - When `word_timestamps` (e.g. faster-whisper alignment dicts with 'word'/'start')
      is available, aligns each non-empty beat to its matching word onset.
    - Falls back cleanly to evenly spaced narration-duration intervals when absent.
    """
    n = len(beats)
    if n == 0:
        return []
    safe_dur = max(0.2, float(duration_s))
    even_times = [round((idx * safe_dur) / float(n), 3) for idx in range(n)]
    if not word_timestamps:
        return even_times

    norm_words: List[Tuple[str, float]] = []
    for entry in word_timestamps:
        if not isinstance(entry, dict):
            continue
        w = re.sub(r"[^a-z0-9]+", "", str(entry.get("word", "")).lower())
        if not w:
            continue
        try:
            start_t = float(entry.get("start", 0.0))
        except (TypeError, ValueError):
            continue
        norm_words.append((w, max(0.0, min(safe_dur, start_t))))
    if not norm_words:
        return even_times

    result: List[float] = []
    search_idx = 0
    prev_t = 0.0
    for idx, beat in enumerate(beats):
        if idx == 0:
            result.append(0.0)
            continue
        tokens = [
            re.sub(r"[^a-z0-9]+", "", tok.lower())
            for tok in beat.split()
            if re.sub(r"[^a-z0-9]+", "", tok.lower())
        ]
        matched_t: Optional[float] = None
        if tokens:
            target_tok = tokens[-1]
            for j in range(search_idx, len(norm_words)):
                w_txt, w_start = norm_words[j]
                if w_txt == target_tok or (len(target_tok) >= 4 and target_tok in w_txt):
                    matched_t = w_start
                    search_idx = j + 1
                    break
        if matched_t is None:
            matched_t = even_times[idx]
        clamped = round(max(prev_t + 0.05, min(safe_dur - 0.10, matched_t)), 3)
        result.append(clamped)
        prev_t = clamped
    return result


def _load_optional_word_timestamps(
    episode_dir: Optional[Path],
    audio_dir: Optional[Path],
    scene_num: int,
) -> Optional[List[Dict[str, Any]]]:
    """Load optional faster-whisper word-timestamp sidecar JSON if present, else None."""
    search_dirs: List[Path] = []
    if audio_dir is not None and audio_dir.is_dir():
        search_dirs.append(audio_dir)
    if episode_dir is not None:
        for rel in ("build/tts_cache", "build/alignment", "audio"):
            cand = episode_dir / rel
            if cand.is_dir():
                search_dirs.append(cand)
    names = (
        f"S{scene_num:03d}.words.json",
        f"S{scene_num:03d}.timestamps.json",
        f"scene_{scene_num:03d}.words.json",
    )
    for d in search_dirs:
        for fname in names:
            fpath = d / fname
            if fpath.is_file():
                try:
                    data = json.loads(fpath.read_text(encoding="utf-8"))
                    if isinstance(data, list):
                        return data
                    if isinstance(data, dict) and isinstance(data.get("words"), list):
                        return data["words"]
                except (OSError, json.JSONDecodeError):
                    continue
    return None


def _compute_subtle_motion_affine_params(
    progress: float,
    motion_style: str,
    motion_specs: Optional[dict] = None,
    out_size: Tuple[int, int] = (CANVAS_W, CANVAS_H),
    direction_sign: float = 1.0,
) -> Tuple[float, float, float]:
    """
    Compute (scale, tx, ty) in float32 precision for subtle 0%-wobble motion:
      - pan_x: subtle horizontal pan (default 18px) with clean overscan
      - drift_diag: subtle diagonal drift (default 10px x, 8px y) with clean overscan
      - micro_zoom: cubic ease-out uniform scale (default 1.00 -> 1.035), 0.0 rotation
    """
    out_w, out_h = float(out_size[0]), float(out_size[1])
    specs = motion_specs if motion_specs is not None else load_motion_specs()
    sm_cfg = specs.get("subtle_motion") if isinstance(specs.get("subtle_motion"), dict) else {}
    styles_cfg = sm_cfg.get("styles") if isinstance(sm_cfg.get("styles"), dict) else {}

    t = max(0.0, min(1.0, float(progress)))
    # Smooth cubic ease-in-out for pan/drift, cubic ease-out for micro_zoom
    smooth = t * t * (3.0 - 2.0 * t)
    style = (motion_style or "static").strip().lower()
    sign = 1.0 if direction_sign >= 0.0 else -1.0

    if style == "pan_x":
        cfg = styles_cfg.get("pan_x") if isinstance(styles_cfg.get("pan_x"), dict) else {}
        px = float(cfg.get("px", 18.0))
        scale = (out_w + abs(px) + 4.0) / out_w
        shift_x = sign * ((smooth - 0.5) * px)
        tx = (out_w * 0.5) * (1.0 - scale) + shift_x
        ty = (out_h * 0.5) * (1.0 - scale)
        return scale, tx, ty

    if style == "drift_diag":
        cfg = styles_cfg.get("drift_diag") if isinstance(styles_cfg.get("drift_diag"), dict) else {}
        px_x = float(cfg.get("px_x", 10.0))
        px_y = float(cfg.get("px_y", 8.0))
        scale = max(
            (out_w + abs(px_x) + 4.0) / out_w,
            (out_h + abs(px_y) + 4.0) / out_h,
        )
        shift_x = sign * ((smooth - 0.5) * px_x)
        shift_y = sign * ((smooth - 0.5) * px_y)
        tx = (out_w * 0.5) * (1.0 - scale) + shift_x
        ty = (out_h * 0.5) * (1.0 - scale) + shift_y
        return scale, tx, ty

    if style == "micro_zoom":
        cfg = styles_cfg.get("micro_zoom") if isinstance(styles_cfg.get("micro_zoom"), dict) else {}
        z_start = float(cfg.get("start_scale", 1.0))
        z_end = float(cfg.get("end_scale", 1.035))
        eased = 1.0 - (1.0 - t) ** 3
        scale = z_start + (z_end - z_start) * eased
        tx = (out_w * 0.5) * (1.0 - scale)
        ty = (out_h * 0.5) * (1.0 - scale)
        return scale, tx, ty

    return 1.0, 0.0, 0.0


def generate_subtle_motion_frame(
    base_img: Any,
    progress: float,
    motion_style: str,
    motion_specs: Optional[dict] = None,
    out_size: Tuple[int, int] = (CANVAS_W, CANVAS_H),
    direction_sign: float = 1.0,
) -> Any:
    """
    Generate one subtle float32 sub-pixel camera-motion frame (0% wobble, 0.0 rotation).
    - Primary engine: OpenCV `cv2.warpAffine` with `np.float32` affine matrix,
      `cv2.INTER_LINEAR`, and `cv2.BORDER_REPLICATE`.
    - Fallback engine: Pillow `Image.transform(AFFINE, resample=BILINEAR)` when
      `base_img` is a PIL.Image or `cv2` is unavailable.
    """
    out_w, out_h = int(out_size[0]), int(out_size[1])
    style = (motion_style or "static").strip().lower()
    scale, tx, ty = _compute_subtle_motion_affine_params(
        progress=progress,
        motion_style=style,
        motion_specs=motion_specs,
        out_size=(out_w, out_h),
        direction_sign=direction_sign,
    )

    # PIL.Image path (used directly or as fallback when OpenCV is not installed)
    is_pil = hasattr(base_img, "transform") and hasattr(base_img, "size")
    if is_pil:
        PIL_Image = importlib.import_module("PIL.Image")
        src_pil = base_img
        if src_pil.size != (out_w, out_h):
            src_pil = src_pil.resize((out_w, out_h), PIL_Image.Resampling.LANCZOS)
        if style in ("", "static") or (abs(scale - 1.0) < 1e-7 and abs(tx) < 1e-7 and abs(ty) < 1e-7):
            return src_pil
        inv_s = 1.0 / max(1e-6, scale)
        inv_coeffs = (inv_s, 0.0, -tx * inv_s, 0.0, inv_s, -ty * inv_s)
        return src_pil.transform(
            (out_w, out_h),
            PIL_Image.Transform.AFFINE,
            inv_coeffs,
            resample=PIL_Image.Resampling.BILINEAR,
        )

    # Primary OpenCV float32 warpAffine path
    np = importlib.import_module("numpy")
    cv2 = importlib.import_module("cv2")
    src_h, src_w = base_img.shape[:2]
    if (src_w, src_h) != (out_w, out_h):
        src = cv2.resize(base_img, (out_w, out_h), interpolation=cv2.INTER_LINEAR)
    else:
        src = base_img
    if style in ("", "static") or (abs(scale - 1.0) < 1e-7 and abs(tx) < 1e-7 and abs(ty) < 1e-7):
        return src
    mat = np.array(
        [
            [scale, 0.0, tx],
            [0.0, scale, ty],
        ],
        dtype=np.float32,
    )
    return cv2.warpAffine(
        src,
        mat,
        (out_w, out_h),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE,
    )


def _load_bold_font(size: int) -> Any:
    """Load a crisp system bold sans-serif TrueType font, falling back safely to PIL default."""
    PIL_ImageFont = importlib.import_module("PIL.ImageFont")
    candidates = (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    )
    for fpath in candidates:
        if Path(fpath).is_file():
            try:
                return PIL_ImageFont.truetype(fpath, size=size)
            except OSError:
                continue
    try:
        return PIL_ImageFont.load_default(size=size)
    except TypeError:
        return PIL_ImageFont.load_default()


def _fit_font_for_width(draw: Any, text: str, max_width: int, start_size: int, min_size: int = 28) -> Any:
    size = start_size
    while size >= min_size:
        font = _load_bold_font(size)
        bbox = draw.textbbox((0, 0), text, font=font, stroke_width=max(2, size // 14))
        if (bbox[2] - bbox[0]) <= max_width:
            return font
        size -= 4
    return _load_bold_font(min_size)


def render_scene_overlay_rgba(
    progressive_beat_text: str = "",
    overlay_effect: Optional[Dict[str, str]] = None,
    speech_bubble: str = "",
    motion_specs: Optional[dict] = None,
    out_size: Tuple[int, int] = (CANVAS_W, CANVAS_H),
    effect_progress: float = 1.0,
) -> Any:
    """
    Render a transparent 1920x1080 RGBA Pillow overlay combining:
      1. `progressive_beat_text`: top 25% band soft scrim + high-contrast outlined text
      2. `overlay_effect`: kinetic_punchline, red diagonal strikethrough, or X/✓ badge
      3. `speech_bubble`: clean comic rounded pill with pointer tail (<= 3 words)
    """
    PIL_Image = importlib.import_module("PIL.Image")
    PIL_ImageDraw = importlib.import_module("PIL.ImageDraw")

    specs = motion_specs if motion_specs is not None else load_motion_specs()
    pt_cfg = specs.get("progressive_text") if isinstance(specs.get("progressive_text"), dict) else {}
    ko_cfg = specs.get("kinetic_overlays") if isinstance(specs.get("kinetic_overlays"), dict) else {}
    ko_enabled = bool(ko_cfg.get("enabled", True))

    out_w, out_h = int(out_size[0]), int(out_size[1])
    overlay = PIL_Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))
    draw = PIL_ImageDraw.Draw(overlay)
    eff_p = max(0.0, min(1.0, float(effect_progress)))

    # 1. Progressive Text in Top 25% Safe Band with Soft Scrim
    clean_beat = (progressive_beat_text or "").strip()
    if clean_beat:
        band_pct = float(pt_cfg.get("top_safe_band_pct", 25))
        scrim_opacity = max(0.0, min(1.0, float(pt_cfg.get("backdrop_gradient_opacity", 0.45))))
        band_h = max(120, int(round(out_h * (band_pct / 100.0))))
        max_alpha = int(round(255.0 * scrim_opacity))
        for y in range(band_h):
            ratio = 1.0 - (y / float(max(1, band_h - 1)))
            alpha = int(round(max_alpha * (ratio ** 1.35)))
            if alpha > 0:
                draw.line([(0, y), (out_w, y)], fill=(20, 18, 16, alpha))

        font = _fit_font_for_width(draw, clean_beat, max_width=int(out_w * 0.86), start_size=76, min_size=34)
        stroke_w = max(4, getattr(font, "size", 64) // 12)
        bbox = draw.textbbox((0, 0), clean_beat, font=font, stroke_width=stroke_w)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        tx = (out_w - tw) // 2 - bbox[0]
        ty = max(28, (band_h - th) // 2 - bbox[1] - 8)
        draw.text(
            (tx, ty),
            clean_beat,
            font=font,
            fill=(255, 255, 255, 255),
            stroke_width=stroke_w,
            stroke_fill=(20, 20, 20, 245),
        )

    # 2. Kinetic Punchline / Strikethrough / Check-X Badge
    if ko_enabled and isinstance(overlay_effect, dict) and overlay_effect.get("type"):
        etype = overlay_effect["type"]
        if etype == "kinetic_punchline":
            ptext = (overlay_effect.get("text") or "").strip()
            if ptext:
                font = _fit_font_for_width(draw, ptext, max_width=int(out_w * 0.80), start_size=72, min_size=34)
                stroke_w = max(4, getattr(font, "size", 64) // 14)
                bbox = draw.textbbox((0, 0), ptext, font=font, stroke_width=stroke_w)
                tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
                pad_x, pad_y = 44, 24
                box_w, box_h = tw + pad_x * 2, th + pad_y * 2
                bx0 = (out_w - box_w) // 2
                by0 = int(out_h * 0.78) - box_h // 2
                draw.rounded_rectangle(
                    [bx0, by0, bx0 + box_w, by0 + box_h],
                    radius=22,
                    fill=(20, 20, 20, 225),
                    outline=(245, 158, 11, 255),
                    width=5,
                )
                draw.text(
                    (bx0 + pad_x - bbox[0], by0 + pad_y - bbox[1]),
                    ptext,
                    font=font,
                    fill=(255, 255, 255, 255),
                    stroke_width=stroke_w,
                    stroke_fill=(20, 20, 20, 255),
                )

        elif etype == "strikethrough":
            old_txt = (overlay_effect.get("old") or "").strip()
            new_txt = (overlay_effect.get("new") or "").strip()
            if old_txt:
                font_old = _fit_font_for_width(draw, old_txt, max_width=int(out_w * 0.72), start_size=68, min_size=32)
                sw = max(3, getattr(font_old, "size", 60) // 14)
                bbox_old = draw.textbbox((0, 0), old_txt, font=font_old, stroke_width=sw)
                ow, oh = bbox_old[2] - bbox_old[0], bbox_old[3] - bbox_old[1]
                pad_x, pad_y = 36, 20
                box_w, box_h = ow + pad_x * 2, oh + pad_y * 2
                bx0 = (out_w - box_w) // 2
                by0 = int(out_h * 0.72) if not new_txt else int(out_h * 0.68)
                draw.rounded_rectangle(
                    [bx0, by0, bx0 + box_w, by0 + box_h],
                    radius=18,
                    fill=(247, 245, 240, 235),
                    outline=(20, 20, 20, 255),
                    width=4,
                )
                tx = bx0 + pad_x - bbox_old[0]
                ty = by0 + pad_y - bbox_old[1]
                draw.text((tx, ty), old_txt, font=font_old, fill=(87, 83, 78, 255))
                # Bold crimson diagonal strikethrough animated by eff_p
                x1, y1 = bx0 + 18, by0 + box_h - 14
                x2_full, y2_full = bx0 + box_w - 18, by0 + 14
                x2 = int(round(x1 + (x2_full - x1) * eff_p))
                y2 = int(round(y1 + (y2_full - y1) * eff_p))
                draw.line([(x1, y1), (x2, y2)], fill=(220, 38, 38, 255), width=10)

                if new_txt:
                    font_new = _fit_font_for_width(draw, new_txt, max_width=int(out_w * 0.78), start_size=70, min_size=34)
                    bbox_new = draw.textbbox((0, 0), new_txt, font=font_new, stroke_width=sw)
                    nw, nh = bbox_new[2] - bbox_new[0], bbox_new[3] - bbox_new[1]
                    nbw, nbh = nw + pad_x * 2, nh + pad_y * 2
                    nbx0 = (out_w - nbw) // 2
                    nby0 = by0 + box_h + 18
                    draw.rounded_rectangle(
                        [nbx0, nby0, nbx0 + nbw, nby0 + nbh],
                        radius=18,
                        fill=(22, 163, 74, 240),
                        outline=(20, 20, 20, 255),
                        width=4,
                    )
                    draw.text(
                        (nbx0 + pad_x - bbox_new[0], nby0 + pad_y - bbox_new[1]),
                        new_txt,
                        font=font_new,
                        fill=(255, 255, 255, 255),
                        stroke_width=sw,
                        stroke_fill=(20, 20, 20, 255),
                    )

        elif etype == "check_x":
            mark = (overlay_effect.get("mark") or "").upper()
            r = 66
            cx, cy = out_w - 140, 150
            if mark == "X":
                draw.ellipse(
                    [cx - r, cy - r, cx + r, cy + r],
                    fill=(220, 38, 38, 245),
                    outline=(20, 20, 20, 255),
                    width=5,
                )
                d = 30
                draw.line([(cx - d, cy - d), (cx + d, cy + d)], fill=(255, 255, 255, 255), width=12)
                draw.line([(cx + d, cy - d), (cx - d, cy + d)], fill=(255, 255, 255, 255), width=12)
            elif mark == "CHECK":
                draw.ellipse(
                    [cx - r, cy - r, cx + r, cy + r],
                    fill=(22, 163, 74, 245),
                    outline=(20, 20, 20, 255),
                    width=5,
                )
                draw.line(
                    [(cx - 32, cy + 2), (cx - 8, cy + 26), (cx + 34, cy - 24)],
                    fill=(255, 255, 255, 255),
                    width=12,
                    joint="curve",
                )

    # 3. Clean Comic Speech Bubble (max 3 words, capped <= 5/episode)
    clean_bubble = (speech_bubble or "").strip()
    if clean_bubble:
        font_sb = _fit_font_for_width(draw, clean_bubble, max_width=460, start_size=48, min_size=28)
        bbox_sb = draw.textbbox((0, 0), clean_bubble, font=font_sb)
        sw, sh = bbox_sb[2] - bbox_sb[0], bbox_sb[3] - bbox_sb[1]
        pad_x, pad_y = 36, 22
        bw, bh = max(180, sw + pad_x * 2), max(84, sh + pad_y * 2)
        bx0 = 120
        by0 = 290 if clean_beat else 130
        bx1, by1 = bx0 + bw, by0 + bh
        # Pointer tail downward toward character zone
        tail = [(bx0 + 64, by1 - 4), (bx0 + 106, by1 - 4), (bx0 + 52, by1 + 38)]
        draw.polygon(tail, fill=(255, 255, 255, 250), outline=(20, 20, 20, 255))
        draw.rounded_rectangle(
            [bx0, by0, bx1, by1],
            radius=36,
            fill=(255, 255, 255, 250),
            outline=(20, 20, 20, 255),
            width=5,
        )
        # Cover internal seam line where tail meets bubble
        draw.line([(bx0 + 68, by1 - 4), (bx0 + 102, by1 - 4)], fill=(255, 255, 255, 255), width=7)
        draw.text(
            (bx0 + (bw - sw) // 2 - bbox_sb[0], by0 + (bh - sh) // 2 - bbox_sb[1]),
            clean_bubble,
            font=font_sb,
            fill=(20, 20, 20, 255),
        )

    return overlay


def _render_static_scene_with_motion_and_overlays(
    image_path: Path,
    out_clip: Path,
    duration_s: float,
    fps: int,
    encoder_args: List[str],
    motion_style: str = "static",
    progressive_text: str = "",
    overlay_effect_raw: str = "",
    speech_bubble: str = "",
    motion_specs: Optional[dict] = None,
    word_timestamps: Optional[List[Dict[str, Any]]] = None,
    direction_sign: float = 1.0,
    endscreen_local_start: Optional[float] = None,
    endscreen_scale: float = DEFAULT_ENDSCREEN_SCALE,
) -> None:
    """
    Render a static illustration clip with optional PR #3 subtle float32 camera motion
    (`pan_x`, `drift_diag`, `micro_zoom`) and/or Pillow RGBA overlays (`progressive_text`,
    `kinetic_punchline`, `strikethrough`, `check_x`, `speech_bubble`) at strict 1920x1080.
    """
    PIL_Image = importlib.import_module("PIL.Image")
    specs = motion_specs if motion_specs is not None else load_motion_specs()

    # Prefer OpenCV + numpy when installed for native float32 cv2.warpAffine; else Pillow
    use_cv2 = False
    np_mod = None
    cv2_mod = None
    try:
        np_mod = importlib.import_module("numpy")
        cv2_mod = importlib.import_module("cv2")
        use_cv2 = True
    except ImportError:
        use_cv2 = False

    if use_cv2:
        base_cv = cv2_mod.imread(str(image_path), cv2_mod.IMREAD_COLOR)
        if base_cv is None:
            raise RuntimeError(f"Failed to read base image via OpenCV: {image_path}")
        if (base_cv.shape[1], base_cv.shape[0]) != (CANVAS_W, CANVAS_H):
            base_cv = cv2_mod.resize(base_cv, (CANVAS_W, CANVAS_H), interpolation=cv2_mod.INTER_LINEAR)
        base_img: Any = base_cv
        pix_fmt = "bgr24"
    else:
        with PIL_Image.open(image_path) as im:
            base_pil = im.convert("RGB")
        if base_pil.size != (CANVAS_W, CANVAS_H):
            base_pil = base_pil.resize((CANVAS_W, CANVAS_H), PIL_Image.Resampling.LANCZOS)
        base_img = base_pil
        pix_fmt = "rgb24"

    beats = parse_progressive_text(progressive_text)
    beat_times = compute_progressive_beat_timestamps(beats, duration_s, word_timestamps=word_timestamps)
    parsed_effect = parse_overlay_effect(overlay_effect_raw)
    clean_bubble = (speech_bubble or "").strip()
    has_any_overlay = bool(beats or parsed_effect or clean_bubble)

    # Pre-render static overlay layer per beat so frame loop stays fast
    overlay_cache: Dict[int, Any] = {}
    if has_any_overlay:
        beat_indices = list(range(len(beats))) if beats else [-1]
        for b_idx in beat_indices:
            b_text = beats[b_idx] if b_idx >= 0 else ""
            rgba_pil = render_scene_overlay_rgba(
                progressive_beat_text=b_text,
                overlay_effect=parsed_effect,
                speech_bubble=clean_bubble,
                motion_specs=specs,
                out_size=(CANVAS_W, CANVAS_H),
                effect_progress=1.0,
            )
            if use_cv2:
                arr = np_mod.asarray(rgba_pil, dtype=np_mod.uint8)
                bgr_ov = arr[:, :, [2, 1, 0]].astype(np_mod.float32)
                alpha_ov = (arr[:, :, 3:4].astype(np_mod.float32)) / 255.0
                overlay_cache[b_idx] = (bgr_ov, alpha_ov)
            else:
                overlay_cache[b_idx] = rgba_pil

    total_frames = max(1, int(round(duration_s * fps)))
    timescale = str(fps * 1000)
    cmd: List[str] = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        pix_fmt,
        "-s",
        f"{CANVAS_W}x{CANVAS_H}",
        "-r",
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
        denom = float(max(1, total_frames - 1))
        for frame_idx in range(total_frames):
            progress = frame_idx / denom if total_frames > 1 else 1.0
            t_sec = frame_idx / float(fps)
            frame = generate_subtle_motion_frame(
                base_img=base_img,
                progress=progress,
                motion_style=motion_style,
                motion_specs=specs,
                out_size=(CANVAS_W, CANVAS_H),
                direction_sign=direction_sign,
            )

            if has_any_overlay:
                active_idx = -1
                if beats:
                    active_idx = 0
                    for i, bt in enumerate(beat_times):
                        if t_sec >= bt - 1e-6:
                            active_idx = i
                ov = overlay_cache[active_idx]
                if use_cv2:
                    bgr_ov, alpha_ov = ov
                    blended = (
                        frame.astype(np_mod.float32) * (1.0 - alpha_ov) + bgr_ov * alpha_ov
                    ).clip(0, 255).astype(np_mod.uint8)
                    ff_proc.stdin.write(blended.tobytes())
                else:
                    comp = PIL_Image.alpha_composite(frame.convert("RGBA"), ov).convert("RGB")
                    ff_proc.stdin.write(comp.tobytes())
            else:
                ff_proc.stdin.write(frame.tobytes())
    finally:
        try:
            ff_proc.stdin.close()
        except OSError:
            pass

    stderr_bytes = ff_proc.stderr.read() if ff_proc.stderr else b""
    rc = ff_proc.wait()
    if rc != 0:
        raise RuntimeError(
            f"Subtle motion/overlay render failed for {image_path.name}: "
            f"{stderr_bytes.decode('utf-8', 'replace').strip()}"
        )


# =============================================================================
# v3 Audio: Breath-Safe RMS Trim, WAV Cache, Kokoro-82M & Chatterbox 500M TTS
# =============================================================================


def trim_clip_boundaries_rms(
    samples: Any,
    sample_rate: int,
    rms_gate_dbfs: float = -45.0,
    frame_ms: float = 10.0,
    hop_ms: float = 2.0,
    lead_in_pad_ms: float = 15.0,
    tail_pad_ms: float = 70.0,
    fade_in_ms: float = 10.0,
    fade_out_ms: float = 20.0,
) -> Any:
    """
    Breath-safe RMS clip-boundary trimmer driven by config/audio_specs.json (`clip_boundary_trim`):
      - `-45 dBFS` RMS gate (`10ms` frame, `2ms` hop)
      - `15ms` lead-in pad, `70ms` tail pad
      - `10ms` fade-in, `20ms` fade-out
    Preserves soft plosives, inhalations, and natural decay before appending `pause_ms`.
    """
    np = importlib.import_module("numpy")
    arr = np.asarray(samples, dtype=np.float32)
    if arr.size == 0:
        return arr

    mono = arr.mean(axis=1) if arr.ndim > 1 else arr
    n_samples = int(mono.shape[0])
    frame_len = max(1, int(round(sample_rate * (frame_ms / 1000.0))))
    hop_len = max(1, int(round(sample_rate * (hop_ms / 1000.0))))
    threshold = float(10.0 ** (rms_gate_dbfs / 20.0))

    if n_samples <= frame_len:
        rms_vals = np.array([float(np.sqrt(np.mean(mono * mono)))], dtype=np.float32)
    else:
        starts = range(0, n_samples - frame_len + 1, hop_len)
        rms_vals = np.array(
            [float(np.sqrt(np.mean(mono[s : s + frame_len] ** 2))) for s in starts],
            dtype=np.float32,
        )

    active = np.where(rms_vals >= threshold)[0]
    if active.size == 0:
        return arr.copy()

    first_idx = int(active[0]) * hop_len
    last_idx = int(active[-1]) * hop_len + frame_len

    lead_pad = int(round(sample_rate * (lead_in_pad_ms / 1000.0)))
    tail_pad = int(round(sample_rate * (tail_pad_ms / 1000.0)))
    start = max(0, first_idx - lead_pad)
    end = min(n_samples, last_idx + tail_pad)
    trimmed = arr[start:end].copy()

    out_len = int(trimmed.shape[0])
    if out_len <= 1:
        return trimmed

    fade_in_n = min(out_len, int(round(sample_rate * (fade_in_ms / 1000.0))))
    fade_out_n = min(out_len, int(round(sample_rate * (fade_out_ms / 1000.0))))

    if fade_in_n > 1:
        ramp_in = np.linspace(0.0, 1.0, fade_in_n, dtype=np.float32)
        if trimmed.ndim > 1:
            trimmed[:fade_in_n] *= ramp_in[:, None]
        else:
            trimmed[:fade_in_n] *= ramp_in

    if fade_out_n > 1:
        ramp_out = np.linspace(1.0, 0.0, fade_out_n, dtype=np.float32)
        if trimmed.ndim > 1:
            trimmed[-fade_out_n:] *= ramp_out[:, None]
        else:
            trimmed[-fade_out_n:] *= ramp_out

    return trimmed


def _write_wav_float32(path: Path, samples: Any, sample_rate: int) -> Path:
    """Write float32 numpy audio array to 16-bit PCM WAV using Python stdlib `wave`."""
    np = importlib.import_module("numpy")
    path.parent.mkdir(parents=True, exist_ok=True)
    arr = np.asarray(samples, dtype=np.float32)
    channels = 1 if arr.ndim == 1 else int(arr.shape[1])
    clipped = np.clip(arr, -1.0, 1.0)
    pcm16 = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(int(sample_rate))
        wf.writeframes(pcm16.tobytes())
    return path


def tts_cache_path(
    cache_dir: Path,
    scene_num: int,
    engine: str,
    text: str,
    prosody: Dict[str, Any],
) -> Path:
    """Compute deterministic per-scene WAV cache path (`tts_cache/scene_NNN_<hash>.wav`)."""
    payload = json.dumps(
        {"engine": engine, "text": text.strip(), "prosody": prosody},
        sort_keys=True,
        ensure_ascii=False,
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]
    return cache_dir / f"scene_{scene_num:03d}_{digest}.wav"


def _resolve_kokoro_model_files() -> Optional[Tuple[Path, Path]]:
    """Locate kokoro-v1.0.onnx and voices-v1.0.bin if present on disk."""
    env_model = os.environ.get("KOKORO_MODEL_PATH", "").strip()
    env_voices = os.environ.get("KOKORO_VOICES_PATH", "").strip()
    if env_model and env_voices:
        mp, vp = Path(env_model), Path(env_voices)
        if mp.is_file() and vp.is_file():
            return mp, vp

    search_dirs = [
        SCRIPTS_DIR.parent / "models",
        Path.cwd(),
        Path("/kaggle/working"),
        Path("/kaggle/input/kokoro-82m-onnx"),
        Path("/kaggle/input/kokoro-onnx"),
        Path.home() / ".cache" / "kokoro",
    ]
    for base in search_dirs:
        mp = base / "kokoro-v1.0.onnx"
        vp = base / "voices-v1.0.bin"
        if mp.is_file() and vp.is_file():
            return mp, vp
    return None


def _compute_kokoro_speed(plan: ScenePlan, audio_specs: dict) -> float:
    draft_cfg = audio_specs.get("tts_engines", {}).get("draft_fast", {})
    bounds = draft_cfg.get("speed_bounds", [0.92, 1.04])
    lo, hi = float(bounds[0]), float(bounds[1])
    presets = draft_cfg.get("speed_presets", {"takeaway": 0.93, "baseline": 0.98, "setup": 1.03})
    base_speed = float(presets.get("baseline", 0.98))
    if plan.tts_rate:
        m = re.search(r"([+-]?\d+)\s*%", plan.tts_rate)
        if m:
            pct = int(m.group(1))
            base_speed = 0.98 * (1.0 + pct / 100.0)
    elif plan.prosody_preset == "punchline_emphasis":
        base_speed = float(presets.get("takeaway", 0.93))
    return round(max(lo, min(hi, base_speed)), 3)


def _compute_chatterbox_prosody(plan: ScenePlan, audio_specs: dict) -> Dict[str, Any]:
    cb_cfg = audio_specs.get("tts_engines", {}).get("final_expressive", {})
    presets = cb_cfg.get("prosody_presets", {})
    preset = presets.get(plan.prosody_preset) or presets.get("calm_exposition") or {}
    bounds = cb_cfg.get("exaggeration_bounds", [0.40, 0.75])
    lo, hi = float(bounds[0]), float(bounds[1])
    exag = float(plan.exaggeration if plan.exaggeration is not None else preset.get("exaggeration", 0.48))
    exag = round(max(lo, min(hi, exag)), 3)
    cfg_weight = 0.32 if exag >= 0.65 else 0.50
    return {
        "exaggeration": exag,
        "cfg_weight": cfg_weight,
        "temperature": float(preset.get("temperature", 0.60)),
        "repetition_penalty": float(preset.get("repetition_penalty", 1.2)),
        "seed": int(cb_cfg.get("fixed_seed_default", 42)),
    }


def _synthesize_kokoro_scenes(
    items: List[Dict[str, Any]],
    audio_specs: dict,
) -> None:
    """Synthesize uncached scenes with Kokoro-82M ONNX (0.75*am_michael + 0.25*am_fenrir, trim=False)."""
    if not items:
        return
    try:
        np = importlib.import_module("numpy")
        kokoro_mod = importlib.import_module("kokoro_onnx")
    except ImportError as exc:
        raise RuntimeError(
            "Kokoro TTS requested, but optional 'kokoro-onnx' or 'numpy' is not installed."
        ) from exc

    model_files = _resolve_kokoro_model_files()
    if model_files is None:
        raise FileNotFoundError(
            "Kokoro model files (kokoro-v1.0.onnx, voices-v1.0.bin) not found. "
            "Set KOKORO_MODEL_PATH & KOKORO_VOICES_PATH or place them in models/ or /kaggle/working."
        )

    kokoro = kokoro_mod.Kokoro(str(model_files[0]), str(model_files[1]))
    v_michael = np.asarray(kokoro.get_voice_style("am_michael"), dtype=np.float32)
    v_fenrir = np.asarray(kokoro.get_voice_style("am_fenrir"), dtype=np.float32)
    blended_voice = (0.75 * v_michael + 0.25 * v_fenrir).astype(np.float32)

    trim_cfg = audio_specs.get("clip_boundary_trim", {})
    for item in items:
        samples, sr = kokoro.create(
            item["text"],
            voice=blended_voice,
            speed=float(item["speed"]),
            lang="en-us",
            trim=False,
        )
        trimmed = trim_clip_boundaries_rms(
            samples=samples,
            sample_rate=int(sr),
            rms_gate_dbfs=float(trim_cfg.get("rms_gate_dbfs", -45.0)),
            frame_ms=float(trim_cfg.get("frame_ms", 10.0)),
            hop_ms=float(trim_cfg.get("hop_ms", 2.0)),
            lead_in_pad_ms=float(trim_cfg.get("lead_in_pad_ms", 15.0)),
            tail_pad_ms=float(trim_cfg.get("tail_pad_ms", 70.0)),
            fade_in_ms=float(trim_cfg.get("fade_in_ms", 10.0)),
            fade_out_ms=float(trim_cfg.get("fade_out_ms", 20.0)),
        )
        _write_wav_float32(Path(item["out_wav"]), trimmed, int(sr))


def resolve_chatterbox_ref_wav(
    ref_wav: Optional[Path],
    cache_dir: Path,
    audio_specs: dict,
) -> Optional[Path]:
    """
    Safe `--ref-wav` fallback chain for Chatterbox 500M:
      (a) explicit `--ref-wav` if provided
      (b) auto-generate an ~8s dry mono 24kHz ref WAV via Kokoro if Kokoro model files exist
      (c) None -> Chatterbox built-in default voice (never crash if Kokoro files are absent)
    """
    if ref_wav is not None:
        if not ref_wav.is_file():
            raise FileNotFoundError(f"Explicit --ref-wav not found: {ref_wav}")
        return ref_wav

    auto_ref = cache_dir / "_chatterbox_auto_ref.wav"
    if auto_ref.is_file():
        return auto_ref

    model_files = _resolve_kokoro_model_files()
    if model_files is None:
        print(
            "INFO: No --ref-wav provided and Kokoro model files absent; "
            "using Chatterbox built-in default voice.",
            file=sys.stderr,
        )
        return None

    try:
        ref_text = (
            "Every single day, small pricing tricks quietly reshape what feels like a fair deal. "
            "When you pause and look closely at the numbers, the hidden pattern becomes clear."
        )
        _synthesize_kokoro_scenes(
            items=[{"text": ref_text, "speed": 0.98, "out_wav": str(auto_ref)}],
            audio_specs=audio_specs,
        )
        if auto_ref.is_file():
            return auto_ref
    except Exception as exc:
        print(
            f"INFO: Auto-generating Kokoro ref WAV skipped ({exc}); "
            "falling back to Chatterbox built-in default voice.",
            file=sys.stderr,
        )
    return None


def _run_chatterbox_worker(job_json_path: Path) -> int:
    """
    Isolated subprocess worker for Chatterbox 500M (processes 25-30 scenes then exits so host RAM
    and CUDA VRAM are fully reclaimed). Strictly lazy-imports `torch` and `chatterbox.tts`.
    """
    job = json.loads(job_json_path.read_text(encoding="utf-8"))
    items: List[Dict[str, Any]] = job.get("items", [])
    if not items:
        return 0

    try:
        np = importlib.import_module("numpy")
        torch = importlib.import_module("torch")
        cb_mod = importlib.import_module("chatterbox.tts")
    except ImportError as exc:
        raise RuntimeError(
            "Chatterbox TTS worker requires 'torch' and 'chatterbox-tts' installed in this environment."
        ) from exc

    seed = int(job.get("seed", 42))
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = cb_mod.ChatterboxTTS.from_pretrained(device=device)
    ref_wav_str: Optional[str] = job.get("ref_wav")
    trim_cfg: Dict[str, Any] = job.get("clip_boundary_trim", {})

    cond_cache: Dict[float, Any] = {}
    for item in items:
        exag = float(item["exaggeration"])
        cfg_weight = 0.32 if exag >= 0.65 else 0.50
        temperature = float(item.get("temperature", 0.60))
        repetition_penalty = float(item.get("repetition_penalty", 1.2))

        if ref_wav_str:
            if exag not in cond_cache:
                model.prepare_conditionals(ref_wav_str, exaggeration=exag)
                cond_cache[exag] = getattr(model, "conds", None)
            elif cond_cache[exag] is not None:
                model.conds = cond_cache[exag]

        wav_tensor = model.generate(
            item["text"],
            exaggeration=exag,
            cfg_weight=cfg_weight,
            temperature=temperature,
            repetition_penalty=repetition_penalty,
        )
        samples = wav_tensor.detach().cpu().numpy().squeeze().astype(np.float32)
        sr = int(getattr(model, "sr", 24000))
        trimmed = trim_clip_boundaries_rms(
            samples=samples,
            sample_rate=sr,
            rms_gate_dbfs=float(trim_cfg.get("rms_gate_dbfs", -45.0)),
            frame_ms=float(trim_cfg.get("frame_ms", 10.0)),
            hop_ms=float(trim_cfg.get("hop_ms", 2.0)),
            lead_in_pad_ms=float(trim_cfg.get("lead_in_pad_ms", 15.0)),
            tail_pad_ms=float(trim_cfg.get("tail_pad_ms", 70.0)),
            fade_in_ms=float(trim_cfg.get("fade_in_ms", 10.0)),
            fade_out_ms=float(trim_cfg.get("fade_out_ms", 20.0)),
        )
        _write_wav_float32(Path(item["out_wav"]), trimmed, sr)
    return 0


def synthesize_episode_tts(
    plans: List[ScenePlan],
    cache_dir: Path,
    tts_engine: str = "kokoro",
    ref_wav: Optional[Path] = None,
    force_tts: bool = False,
    audio_specs: Optional[dict] = None,
) -> Dict[int, Path]:
    """
    Synthesize (or resume from `tts_cache/`) per-scene WAV files for all ScenePlans.
    Chatterbox 500M executes uncached scenes in isolated 25-30 scene subprocess chunks.
    """
    specs = audio_specs if audio_specs is not None else load_audio_specs()
    cache_dir.mkdir(parents=True, exist_ok=True)

    resolved_wavs: Dict[int, Path] = {}
    uncached: List[Dict[str, Any]] = []

    cb_ref: Optional[Path] = None
    if tts_engine == "chatterbox":
        cb_ref = resolve_chatterbox_ref_wav(ref_wav=ref_wav, cache_dir=cache_dir, audio_specs=specs)

    for plan in plans:
        text = plan.narration_part.strip()
        if tts_engine == "chatterbox":
            prosody = _compute_chatterbox_prosody(plan, specs)
            prosody["ref_wav"] = str(cb_ref.resolve()) if cb_ref is not None else "default"
        else:
            prosody = {
                "voice_blend": specs.get("tts_engines", {})
                .get("draft_fast", {})
                .get("voice_blend_default", "0.75 * am_michael + 0.25 * am_fenrir"),
                "speed": _compute_kokoro_speed(plan, specs),
                "trim": False,
            }
        wav_path = tts_cache_path(
            cache_dir=cache_dir,
            scene_num=plan.scene_num,
            engine=tts_engine,
            text=text,
            prosody=prosody,
        )
        resolved_wavs[plan.scene_num] = wav_path
        if force_tts or not wav_path.is_file() or wav_path.stat().st_size == 0:
            item: Dict[str, Any] = {
                "scene_num": plan.scene_num,
                "text": text,
                "out_wav": str(wav_path),
            }
            item.update(prosody)
            uncached.append(item)

    if not uncached:
        return resolved_wavs

    if tts_engine == "kokoro":
        _synthesize_kokoro_scenes(uncached, specs)
    elif tts_engine == "chatterbox":
        cb_cfg = specs.get("tts_engines", {}).get("final_expressive", {})
        chunk_bounds = cb_cfg.get("subprocess_chunk_scenes", [25, 30])
        chunk_size = max(1, int(chunk_bounds[0]))
        seed = int(cb_cfg.get("fixed_seed_default", 42))
        trim_cfg = specs.get("clip_boundary_trim", {})
        for start in range(0, len(uncached), chunk_size):
            chunk = uncached[start : start + chunk_size]
            with tempfile.NamedTemporaryFile(
                mode="w",
                suffix=".json",
                prefix="cb_chunk_",
                dir=str(cache_dir),
                delete=False,
                encoding="utf-8",
            ) as jf:
                job_path = Path(jf.name)
                json.dump(
                    {
                        "items": chunk,
                        "ref_wav": str(cb_ref) if cb_ref is not None else None,
                        "seed": seed,
                        "clip_boundary_trim": trim_cfg,
                    },
                    jf,
                )
            try:
                proc = subprocess.run(
                    [sys.executable, str(Path(__file__).resolve()), "--_chatterbox-worker", str(job_path)],
                    capture_output=True,
                    text=True,
                )
                if proc.returncode != 0:
                    raise RuntimeError(
                        f"Chatterbox worker chunk failed (scenes {start + 1}-{start + len(chunk)}):\n"
                        f"{proc.stderr.strip() or proc.stdout.strip()}"
                    )
            finally:
                try:
                    job_path.unlink(missing_ok=True)
                except OSError:
                    pass
    else:
        raise ValueError(f"Unsupported TTS engine: {tts_engine}")

    return resolved_wavs


def _trim_scene_voice_audio(
    src_audio: Path,
    out_wav: Path,
    gap_after_s: float,
    max_dead_air: float,
    already_rms_trimmed: bool = False,
) -> float:
    """Trim scene voice dead air > max_dead_air (or preserve breath-safe RMS trim) and append exact seam padding."""
    if already_rms_trimmed:
        af = (
            f"aresample={DEFAULT_SAMPLE_RATE},"
            "aformat=sample_fmts=fltp:channel_layouts=stereo,"
            f"apad=pad_dur={gap_after_s:.3f}"
        )
    else:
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
    Resolve visual asset & route cleanly across legacy v1/v2 and v1 4-Tier Motion (`motion_tier`):
      - `type_a`: transparent RGBA SVG overlay (`.html` or overlay `.png`) composited over static base PNG.
      - `type_b`: sub-pixel OpenCV `float32` Ken Burns from static base PNG (0% wobble).
      - `type_c` / `type_d`: Playwright HTML/SVG motion renderer (or pre-rendered `.mp4`/`.mov`).
      - Static scenes (`visual_type != "motion"` and no `motion_tier`): NEVER routed to Playwright.
    """
    tier = _normalize_motion_tier(plan.motion_tier)

    if tier == "type_a":
        if episode_dir is not None:
            html_cand = episode_dir / "motion" / f"motion_{plan.scene_num:03d}.html"
            if html_cand.is_file():
                return html_cand, "type_a_overlay"
        ov_png = _find_scene_asset(assets_dir, plan.scene_num, (".png",))
        if ov_png is not None:
            return ov_png, "type_a_overlay"
        raise FileNotFoundError(
            f"Missing Type A overlay HTML/PNG for scene {plan.scene_num} in {assets_dir}"
        )

    if tier == "type_b":
        static_img = _find_scene_asset(assets_dir, plan.scene_num, (".png", ".jpg", ".jpeg", ".webp"))
        if static_img is not None:
            return static_img, "type_b_ken_burns"
        raise FileNotFoundError(
            f"Missing static base image for Type B Ken Burns scene {plan.scene_num} in {assets_dir}"
        )

    if tier in ("type_c", "type_d") or plan.visual_type == "motion":
        video_asset = _find_scene_asset(assets_dir, plan.scene_num, (".mp4", ".mov"))
        if video_asset is not None:
            return video_asset, "motion_video"
        if (render_motion_html or tier in ("type_c", "type_d")) and episode_dir is not None:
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
    audio_dir: Optional[Path],
    work_dir: Path,
    max_dead_air: float,
    fps: int,
    encoder_args: List[str],
    enable_ken_burns: bool = False,
    enable_sfx: bool = False,
    profile: Optional[HardwareProfile] = None,
    endscreen_safe: bool = True,
    endscreen_sec: float = 15.0,
    endscreen_scale: float = DEFAULT_ENDSCREEN_SCALE,
    episode_dir: Optional[Path] = None,
    render_motion_html: bool = False,
    scene_audio_map: Optional[Dict[int, Path]] = None,
    motion_specs: Optional[dict] = None,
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
    specs = motion_specs if motion_specs is not None else load_motion_specs()
    resolved: List[Tuple[ScenePlan, Path, str, Path, bool]] = []
    for plan in plans:
        visual, visual_kind = _resolve_scene_visual_asset(
            plan=plan,
            assets_dir=assets_dir,
            episode_dir=episode_dir,
            render_motion_html=render_motion_html,
        )
        from_tts_cache = False
        audio: Optional[Path] = None
        if scene_audio_map and plan.scene_num in scene_audio_map:
            audio = scene_audio_map[plan.scene_num]
            from_tts_cache = True
        elif audio_dir is not None:
            audio = _find_scene_asset(audio_dir, plan.scene_num, (".wav", ".mp3", ".m4a", ".flac"))
        if audio is None or not audio.is_file():
            raise FileNotFoundError(
                f"Missing audio asset for scene {plan.scene_num} "
                f"(audio_dir={audio_dir}, tts_cache={bool(scene_audio_map)})"
            )
        resolved.append((plan, visual, visual_kind, audio, from_tts_cache))

    worker_count = max(1, profile.max_workers if profile is not None else 1)

    # Stage 1: Parallel audio dead-air trim -> exact per-scene durations
    def _trim_job(item: Tuple[ScenePlan, Path, str, Path, bool]) -> Tuple[Path, float]:
        plan, _vis, _kind, audio, from_tts_cache = item
        trimmed_wav = work_dir / f"a_{plan.scene_num:03d}.wav"
        actual_dur = _trim_scene_voice_audio(
            audio,
            trimmed_wav,
            plan.gap_after_s,
            max_dead_air,
            already_rms_trimmed=from_tts_cache,
        )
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
    for idx, ((plan, visual, visual_kind, _audio, _cached), (trimmed_wav, actual_dur)) in enumerate(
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
    endscreen_applied = bool(
        endscreen_safe and (endscreen_scale < 0.999) and total_dur > endscreen_sec + 0.5
    )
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
            in_final_guard = bool(
                endscreen_safe
                and total_dur > ENDSCREEN_OVERLAY_GUARD_SEC + 0.5
                and _is_in_final_overlay_guard(scene_start_s, scene_end_s, total_dur)
            )
            eff_prog_text = "" if in_final_guard else plan.progressive_text
            eff_overlay = "" if in_final_guard else plan.overlay_effect
            eff_bubble = "" if in_final_guard else plan.speech_bubble
            eff_motion = (plan.resolved_motion_style or "static").strip().lower()
            needs_visual_engine = (
                eff_motion in ("pan_x", "drift_diag", "micro_zoom")
                or bool(eff_prog_text)
                or bool(eff_overlay)
                or bool(eff_bubble)
            )
            if in_final_guard and (plan.progressive_text or plan.overlay_effect or plan.speech_bubble):
                guard_start_s = max(0.0, total_dur - ENDSCREEN_OVERLAY_GUARD_SEC)
                print(
                    f"INFO: Skipping PR#3 overlays for scene S{plan.scene_num:03d} "
                    f"(active window {scene_start_s:.2f}s-{scene_end_s:.2f}s overlaps final "
                    f"{ENDSCREEN_OVERLAY_GUARD_SEC:.1f}s guard [{guard_start_s:.2f}s-{total_dur:.2f}s]).",
                    file=sys.stderr,
                )

            if needs_visual_engine and not enable_ken_burns:
                word_ts = (
                    _load_optional_word_timestamps(episode_dir, audio_dir, plan.scene_num)
                    if eff_prog_text
                    else None
                )
                dir_sign = 1.0 if (plan.scene_num % 2 == 1) else -1.0
                _render_static_scene_with_motion_and_overlays(
                    image_path=visual,
                    out_clip=v_clip,
                    duration_s=actual_dur,
                    fps=fps,
                    encoder_args=worker_enc_args,
                    motion_style=eff_motion,
                    progressive_text=eff_prog_text,
                    overlay_effect_raw=eff_overlay,
                    speech_bubble=eff_bubble,
                    motion_specs=specs,
                    word_timestamps=word_ts,
                    direction_sign=dir_sign,
                    endscreen_local_start=es_local_start,
                    endscreen_scale=endscreen_scale,
                )
            else:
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
        elif visual_kind == "type_a_overlay":
            base_img = _find_scene_asset(assets_dir, plan.scene_num, (".png", ".jpg", ".jpeg", ".webp"))
            if base_img is not None and base_img.resolve() == visual.resolve():
                base_img = None
            if _is_in_final_overlay_guard(scene_start_s, scene_end_s, total_dur):
                guard_start_s = max(0.0, total_dur - ENDSCREEN_OVERLAY_GUARD_SEC)
                print(
                    f"INFO: Skipping type_a overlay for scene S{plan.scene_num:03d} "
                    f"(active window {scene_start_s:.2f}s-{scene_end_s:.2f}s overlaps final "
                    f"{ENDSCREEN_OVERLAY_GUARD_SEC:.1f}s guard [{guard_start_s:.2f}s-{total_dur:.2f}s]).",
                    file=sys.stderr,
                )
                if base_img is not None:
                    _render_static_scene_clip(
                        image_path=base_img,
                        out_clip=v_clip,
                        duration_s=actual_dur,
                        beats=1,
                        camera_motion=plan.camera_motion,
                        fps=fps,
                        encoder_args=worker_enc_args,
                        enable_ken_burns=False,
                        endscreen_local_start=es_local_start,
                        endscreen_scale=endscreen_scale,
                    )
                else:
                    _render_solid_matte_clip(
                        out_clip=v_clip,
                        duration_s=actual_dur,
                        fps=fps,
                        encoder_args=worker_enc_args,
                        endscreen_local_start=es_local_start,
                        endscreen_scale=endscreen_scale,
                    )
            else:
                _render_type_a_overlay_clip(
                    html_or_png_path=visual,
                    base_image=base_img,
                    out_clip=v_clip,
                    work_dir=work_dir,
                    scene_num=plan.scene_num,
                    duration_s=actual_dur,
                    fps=fps,
                    encoder_args=worker_enc_args,
                    endscreen_local_start=es_local_start,
                    endscreen_scale=endscreen_scale,
                )
        elif visual_kind == "type_b_ken_burns":
            _render_type_b_ken_burns_clip(
                image_path=visual,
                out_clip=v_clip,
                duration_s=actual_dur,
                fps=fps,
                encoder_args=worker_enc_args,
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


def _parse_loudnorm_stats(stderr_text: str) -> Optional[Dict[str, str]]:
    """Parse Pass 1 FFmpeg `loudnorm=print_format=json` JSON block from stderr."""
    if not stderr_text:
        return None
    matches = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", stderr_text, flags=re.DOTALL)
    if not matches:
        return None
    try:
        data = json.loads(matches[-1])
    except json.JSONDecodeError:
        return None
    required = ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")
    if not all(k in data for k in required):
        return None
    return {k: str(data[k]) for k in required}


def build_mastering_audio_filtergraph(
    voice_stream_ref: str,
    total_dur: float,
    has_bgm: bool = True,
    bgm_stream_ref: str = "[1:a]",
    bgm_start_s: float = 20.0,
    bgm_db: Optional[float] = None,
    twist_drops: Optional[List[float]] = None,
    twist_drop_sec: float = 0.30,
    sfx_by_file: Optional[Dict[str, List[float]]] = None,
    sfx_input_map: Optional[Dict[str, int]] = None,
    audio_specs: Optional[dict] = None,
    loudnorm_pass: int = 1,
    measured_stats: Optional[Dict[str, str]] = None,
    loudnorm_i: Optional[float] = None,
    loudnorm_tp: Optional[float] = None,
    loudnorm_lra: Optional[float] = None,
) -> Tuple[List[str], str]:
    """
    Build the v3 48 kHz stereo FFmpeg broadcast mastering audio filtergraph for BOTH:
      - With BGM (`has_bgm=True`): voice chain + BGM `-20dB` with `sidechaincompress` ->
        `amix=normalize=0` -> `alimiter=limit=0.84` -> Pass 1/Pass 2 `loudnorm`.
      - Voice-Only (`has_bgm=False` / `--no-bgm`): voice chain -> `alimiter=limit=0.84` ->
        Pass 1/Pass 2 `loudnorm` without any `[1:a]` BGM branch.
    """
    specs = audio_specs if audio_specs is not None else load_audio_specs()
    m_cfg = specs.get("ffmpeg_mastering", {})

    sr = int(m_cfg.get("sample_rate_hz", DEFAULT_SAMPLE_RATE))
    voice_chain = str(
        m_cfg.get(
            "voice_chain",
            "highpass=f=80,"
            "equalizer=f=180:t=q:w=1.2:g=2.0,"
            "equalizer=f=3200:t=q:w=1.5:g=1.5,"
            "deesser=i=0.35:m=0.5:f=0.5:s=o,"
            "acompressor=threshold=0.1:ratio=2.5:attack=15:release=180:knee=4:makeup=1.25",
        )
    )
    limiter = float(m_cfg.get("pre_limiter_linear", 0.84))
    bgm_sidechain = str(
        m_cfg.get(
            "bgm_sidechain",
            "sidechaincompress=threshold=0.03:ratio=4:attack=15:release=750:knee=4:level_sc=1",
        )
    )
    amix_norm = int(m_cfg.get("amix_normalize", 0))
    target_i = float(loudnorm_i if loudnorm_i is not None else m_cfg.get("target_lufs", -14.0))
    target_tp = float(loudnorm_tp if loudnorm_tp is not None else m_cfg.get("target_tp_dbtp", -1.5))
    target_lra = float(loudnorm_lra if loudnorm_lra is not None else m_cfg.get("target_lra", 11.0))
    eff_bgm_db = float(bgm_db if bgm_db is not None else _default_bgm_db_from_specs(specs))

    fg: List[str] = []
    sfx_map = sfx_by_file or {}
    sfx_in = sfx_input_map or {}
    drops_list = [t for t in (twist_drops or []) if bgm_start_s <= t <= total_dur]

    voice_base = (
        f"{voice_stream_ref}atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,"
        f"aresample={sr},aformat=sample_fmts=fltp:channel_layouts=stereo,{voice_chain}"
    )

    if has_bgm:
        fg.append(f"{voice_base},asplit=2[v_mix][v_sc]")
        bgm_filters = [
            f"atrim=0:{total_dur:.3f}",
            "asetpts=PTS-STARTPTS",
            f"aresample={sr}",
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
        bgm_filters.append(f"volume={eff_bgm_db:.1f}dB")

        fg.append(f"{bgm_stream_ref}" + ",".join(bgm_filters) + "[bgm_pre]")
        fg.append(f"[bgm_pre][v_sc]{bgm_sidechain}[bgm_ducked]")
        mix_inputs = ["[v_mix]", "[bgm_ducked]"]
    else:
        fg.append(f"{voice_base}[v_mix]")
        mix_inputs = ["[v_mix]"]

    # Optional opt-in SFX bus (0 SFX by default)
    sfx_instance_labels: List[str] = []
    inst_idx = 0
    for fname in sorted(sfx_map.keys()):
        times = sfx_map[fname]
        in_idx = sfx_in[fname]
        gain_db = SFX_GAIN_DB.get(fname, -10.0)
        if len(times) == 1:
            split_labels = [f"[sfx_src_{inst_idx}]"]
            fg.append(
                f"[{in_idx}:a]aresample={sr},"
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
                f"[{in_idx}:a]aresample={sr},"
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
            + f"amix=inputs={len(sfx_instance_labels)}:duration=longest:dropout_transition=0:normalize={amix_norm}[sfx_bus]"
        )
        mix_inputs.append("[sfx_bus]")

    if len(mix_inputs) > 1:
        fg.append(
            "".join(mix_inputs)
            + f"amix=inputs={len(mix_inputs)}:duration=first:dropout_transition=0:normalize={amix_norm},"
            f"alimiter=limit={limiter:.2f}[a_pre_norm]"
        )
    else:
        fg.append(f"{mix_inputs[0]}alimiter=limit={limiter:.2f}[a_pre_norm]")

    if loudnorm_pass == 1:
        fg.append(
            f"[a_pre_norm]loudnorm=I={target_i:.1f}:TP={target_tp:.1f}:LRA={target_lra:.1f}:print_format=json[a_final]"
        )
    elif measured_stats:
        fg.append(
            f"[a_pre_norm]loudnorm=I={target_i:.1f}:TP={target_tp:.1f}:LRA={target_lra:.1f}:"
            f"measured_I={measured_stats['input_i']}:measured_TP={measured_stats['input_tp']}:"
            f"measured_LRA={measured_stats['input_lra']}:measured_thresh={measured_stats['input_thresh']}:"
            f"offset={measured_stats['target_offset']}:linear=true:print_format=summary[a_final]"
        )
    else:
        fg.append(
            f"[a_pre_norm]loudnorm=I={target_i:.1f}:TP={target_tp:.1f}:LRA={target_lra:.1f}[a_final]"
        )

    return fg, "[a_final]"


def mix_and_master_video(
    video_in: Path,
    out_mp4: Path,
    sfx_dir: Path,
    encoder_args: List[str],
    voice_audio: Optional[Path] = None,
    sfx_events: Optional[List[Tuple[float, str]]] = None,
    twist_drops: Optional[List[float]] = None,
    bgm_start_s: float = 20.0,
    bgm_db: Optional[float] = None,
    twist_drop_sec: float = 0.30,
    loudnorm_i: Optional[float] = None,
    loudnorm_tp: Optional[float] = None,
    loudnorm_lra: Optional[float] = None,
    apply_pacing_guard: bool = False,
    anti_freeze_sec: float = 3.8,
    hook_window_sec: float = 20.0,
    hook_max_beat_sec: float = 2.4,
    endscreen_safe: bool = True,
    endscreen_sec: float = 15.0,
    endscreen_scale: float = DEFAULT_ENDSCREEN_SCALE,
    fps: int = DEFAULT_FPS,
    enable_sfx: bool = False,
    video_already_harmonized: bool = False,
    endscreen_already_applied: bool = False,
    endscreen_start_s_override: Optional[float] = None,
    enable_bgm: bool = True,
    audio_specs: Optional[dict] = None,
    bgm_path: Optional[Path] = None,
    episode_dir: Optional[Path] = None,
) -> dict:
    """
    2-Pass `-14 LUFS` FFmpeg broadcast video+audio mastering graph (0 SFX default, BGM-optional):
      - Safe Stream Copy Guard: uses lossless `-c:v copy` (audio-only mastering) ONLY when
        `video_already_harmonized=True`, `apply_pacing_guard=False`, and no global video filter
        (including explicit non-1.0 End-Screen safe-frame scaling) would be dropped.
      - Supports BOTH with-BGM (`enable_bgm=True`, default `assets/bgm/default_ambient.mp3` at
        `-22.0 dB` + sidechaincompress) and Voice-Only (`enable_bgm=False` / `--no-bgm`).
      - Pass 1 measures loudness (`loudnorm:print_format=json`), Pass 2 applies linear broadcast
        loudnorm (`linear=true`, `-ar 48000 -c:a aac -b:a 192k`) and warns on Dynamic fallback.
    """
    specs = audio_specs if audio_specs is not None else load_audio_specs()
    m_cfg = specs.get("ffmpeg_mastering", {})

    eff_loudnorm_i = float(loudnorm_i if loudnorm_i is not None else m_cfg.get("target_lufs", -14.0))
    eff_loudnorm_tp = float(loudnorm_tp if loudnorm_tp is not None else m_cfg.get("target_tp_dbtp", -1.5))
    eff_loudnorm_lra = float(loudnorm_lra if loudnorm_lra is not None else m_cfg.get("target_lra", 11.0))
    raw_bgm_db = float(bgm_db if bgm_db is not None else _default_bgm_db_from_specs(specs))
    bgm_db_clamped = max(-28.0, min(-14.0, raw_bgm_db))
    sample_rate_hz = int(m_cfg.get("sample_rate_hz", DEFAULT_SAMPLE_RATE))
    output_codec = str(m_cfg.get("output_codec", "aac"))
    output_bitrate = str(m_cfg.get("output_bitrate", "192k"))

    resolved_bgm: Optional[Path] = None
    bgm_source = "off"
    if enable_bgm:
        resolved_bgm, bgm_source = resolve_bgm_source(
            explicit_bgm=bgm_path,
            episode_dir=episode_dir,
            sfx_dir=sfx_dir,
            audio_specs=specs,
            ensure_fallback=True,
        )
    if enable_sfx:
        ensure_sfx_pack(sfx_dir)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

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
    drops_list = [t for t in (twist_drops or []) if bgm_start_s <= t <= total_dur] if enable_bgm else []

    # Build shared FFmpeg audio+video input arguments:
    #   0: video_in
    #   (optional 1): resolved BGM file (looped) when enable_bgm=True
    #   (optional next): voice_audio (if separate from video_in)
    #   unique SFX wavs thereafter
    input_args: List[str] = ["-i", str(video_in)]
    next_input_idx = 1
    bgm_stream_ref = "[1:a]"
    if enable_bgm and resolved_bgm is not None:
        input_args += ["-stream_loop", "-1", "-i", str(resolved_bgm)]
        bgm_stream_ref = f"[{next_input_idx}:a]"
        next_input_idx += 1

    if voice_audio is not None:
        input_args += ["-i", str(voice_audio)]
        voice_stream_ref = f"[{next_input_idx}:a]"
        next_input_idx += 1
    else:
        voice_stream_ref = "[0:a]"

    sfx_by_file: Dict[str, List[float]] = {}
    for t_s, fname in sfx_list:
        sfx_by_file.setdefault(fname, []).append(t_s)

    sfx_input_map: Dict[str, int] = {}
    for fname in sorted(sfx_by_file.keys()):
        input_args += ["-i", str(sfx_dir / fname)]
        sfx_input_map[fname] = next_input_idx
        next_input_idx += 1

    # ---- PASS 1: Loudness measurement (`loudnorm:print_format=json`) ----
    audio_fg_p1, audio_out_label = build_mastering_audio_filtergraph(
        voice_stream_ref=voice_stream_ref,
        total_dur=total_dur,
        has_bgm=enable_bgm,
        bgm_stream_ref=bgm_stream_ref,
        bgm_start_s=bgm_start_s,
        bgm_db=bgm_db_clamped,
        twist_drops=drops_list,
        twist_drop_sec=twist_drop_sec,
        sfx_by_file=sfx_by_file,
        sfx_input_map=sfx_input_map,
        audio_specs=specs,
        loudnorm_pass=1,
        loudnorm_i=eff_loudnorm_i,
        loudnorm_tp=eff_loudnorm_tp,
        loudnorm_lra=eff_loudnorm_lra,
    )
    pass1_cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "info",
        *input_args,
        "-filter_complex",
        ";".join(audio_fg_p1),
        "-map",
        audio_out_label,
        "-t",
        f"{total_dur:.3f}",
        "-f",
        "null",
        "-",
    ]
    p1_proc = subprocess.run(pass1_cmd, capture_output=True, text=True)
    if p1_proc.returncode != 0:
        raise RuntimeError(f"FFmpeg loudnorm Pass 1 failed:\n{p1_proc.stderr.strip()}")
    measured_stats = _parse_loudnorm_stats(p1_proc.stderr)

    # ---- VIDEO FILTERGRAPH vs SAFE LOSSLESS STREAM COPY ----
    fg: List[str] = []
    needs_endscreen_filter = bool(
        endscreen_safe
        and (endscreen_scale < 0.999)
        and (not endscreen_already_applied)
        and total_dur > endscreen_sec + 0.5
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

    # ---- PASS 2: Linear Loudnorm + Video/Audio Mux ----
    audio_fg_p2, audio_out_label = build_mastering_audio_filtergraph(
        voice_stream_ref=voice_stream_ref,
        total_dur=total_dur,
        has_bgm=enable_bgm,
        bgm_stream_ref=bgm_stream_ref,
        bgm_start_s=bgm_start_s,
        bgm_db=bgm_db_clamped,
        twist_drops=drops_list,
        twist_drop_sec=twist_drop_sec,
        sfx_by_file=sfx_by_file,
        sfx_input_map=sfx_input_map,
        audio_specs=specs,
        loudnorm_pass=2,
        measured_stats=measured_stats,
        loudnorm_i=eff_loudnorm_i,
        loudnorm_tp=eff_loudnorm_tp,
        loudnorm_lra=eff_loudnorm_lra,
    )
    fg.extend(audio_fg_p2)

    cmd: List[str] = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "info", *input_args]
    cmd += [
        "-filter_complex",
        ";".join(fg),
        "-map",
        current_v,
        "-map",
        audio_out_label,
        "-t",
        f"{total_dur:.3f}",
    ]
    if can_stream_copy_video:
        cmd += ["-c:v", "copy"]
    else:
        cmd += ["-r", str(fps), *encoder_args]

    cmd += [
        "-c:a",
        output_codec,
        "-b:a",
        output_bitrate,
        "-ar",
        str(sample_rate_hz),
        "-ac",
        "2",
        "-movflags",
        "+faststart",
        str(out_mp4),
    ]

    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg master render failed:\n{proc.stderr.strip()}")

    loudnorm_mode = "linear" if measured_stats else "single_pass_fallback"
    if re.search(r"Normalization Type:\s*Dynamic", proc.stderr or "", flags=re.IGNORECASE):
        loudnorm_mode = "dynamic"
        print(
            "WARNING: FFmpeg loudnorm Pass 2 fell back from Linear to Dynamic normalization.",
            file=sys.stderr,
        )

    return {
        "out": str(out_mp4),
        "duration_s": round(probe_duration(out_mp4), 3),
        "bgm_enabled": enable_bgm,
        "bgm_path": str(resolved_bgm) if (enable_bgm and resolved_bgm is not None) else None,
        "bgm_source": bgm_source,
        "bgm_start_s": bgm_start_s if enable_bgm else None,
        "bgm_db": bgm_db_clamped if enable_bgm else None,
        "sfx_events_mixed": len(sfx_list),
        "twist_drops_applied": len(drops_list),
        "pacing_guard_applied": apply_pacing_guard,
        "endscreen_safe_applied": endscreen_applied,
        "endscreen_scale": endscreen_scale,
        "endscreen_start_s": endscreen_start_s,
        "video_stream_copied": can_stream_copy_video,
        "loudnorm": f"I={eff_loudnorm_i}:TP={eff_loudnorm_tp}:LRA={eff_loudnorm_lra}",
        "loudnorm_mode": loudnorm_mode,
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
        "--bgm",
        type=Path,
        default=None,
        help="Optional explicit background music audio file (.mp3/.wav/.m4a/.flac); defaults to episode BGM or config/audio_specs.json default_bgm_path (assets/bgm/default_ambient.mp3).",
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
        default=None,
        help="Base BGM bed level under voice in dB, clamped to [-28.0, -14.0] (default: from config/audio_specs.json, -22.0).",
    )
    parser.add_argument(
        "--no-bgm",
        action="store_true",
        help="Disable background music bed and master voice-only (no [1:a] BGM branch).",
    )
    parser.add_argument(
        "--tts",
        choices=("kokoro", "chatterbox"),
        default="kokoro",
        help="TTS engine for per-scene voice synthesis when --audio-dir is omitted or --force-tts is set (default: kokoro).",
    )
    parser.add_argument(
        "--ref-wav",
        type=Path,
        default=None,
        help="Optional 6-10s clean dry mono 24kHz reference WAV for Chatterbox 500M voice cloning.",
    )
    parser.add_argument(
        "--force-tts",
        action="store_true",
        help="Bypass tts_cache/ and regenerate all per-scene TTS WAV files.",
    )
    parser.add_argument(
        "--_chatterbox-worker",
        dest="_chatterbox_worker",
        type=Path,
        default=None,
        help=argparse.SUPPRESS,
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
        default=DEFAULT_ENDSCREEN_SCALE,
        help="Safe-frame scale factor during final End-Screen window (default: 1.0 = strict 1920x1080 full-frame lock).",
    )
    parser.add_argument(
        "--enable-subtle-motion",
        action="store_true",
        help="Enable automatic 35% mixed float32 subtle camera motion (pan_x/drift_diag/micro_zoom, 0% wobble) on static scenes.",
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
        if args._chatterbox_worker is not None:
            return _run_chatterbox_worker(args._chatterbox_worker)

        audio_specs = load_audio_specs()
        motion_specs = load_motion_specs()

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
                enable_subtle_motion=args.enable_subtle_motion,
                motion_specs=motion_specs,
            )

        if args.dry_run:
            if not plans:
                raise ValueError("--dry-run requires --episode pointing to an episode directory with 04_scenes.csv")
            est_total = round(sum(p.duration_s + p.gap_after_s for p in plans), 2)
            if any(p.schema_version == "v3" for p in plans):
                effective_schema = "v3"
            elif any(p.schema_version == "v2" for p in plans):
                effective_schema = "v2"
            else:
                effective_schema = "v1"
            tier_counts: Dict[str, int] = {}
            type_a_skipped_final_16s: List[int] = []
            subtle_motion_counts: Dict[str, int] = {}
            for p in plans:
                if p.motion_tier:
                    tier_counts[p.motion_tier] = tier_counts.get(p.motion_tier, 0) + 1
                if _normalize_motion_tier(p.motion_tier) == "type_a":
                    if _is_in_final_overlay_guard(p.start_s, p.start_s + p.duration_s, est_total):
                        type_a_skipped_final_16s.append(p.scene_num)
                if p.resolved_motion_style and p.resolved_motion_style != "static":
                    subtle_motion_counts[p.resolved_motion_style] = (
                        subtle_motion_counts.get(p.resolved_motion_style, 0) + 1
                    )

            bgm_enabled = not args.no_bgm
            bgm_display_path: Optional[str] = None
            bgm_source = "off"
            eff_bgm_db: Optional[float] = None
            if bgm_enabled:
                resolved_bgm, bgm_source = resolve_bgm_source(
                    explicit_bgm=args.bgm,
                    episode_dir=args.episode,
                    sfx_dir=args.sfx_dir,
                    audio_specs=audio_specs,
                    ensure_fallback=False,
                )
                if resolved_bgm is not None:
                    try:
                        bgm_display_path = resolved_bgm.resolve().relative_to(SCRIPTS_DIR.parent.resolve()).as_posix()
                    except ValueError:
                        bgm_display_path = str(resolved_bgm)
                raw_bgm_db = float(args.bgm_db if args.bgm_db is not None else _default_bgm_db_from_specs(audio_specs))
                eff_bgm_db = max(-28.0, min(-14.0, raw_bgm_db))

            report = {
                "mode": "dry_run",
                "episode": str(args.episode),
                "schema_version": effective_schema,
                "tts_engine": args.tts,
                "bgm_enabled": bgm_enabled,
                "bgm_path": bgm_display_path,
                "bgm_source": bgm_source,
                "bgm_db": eff_bgm_db,
                "locked_preferences_enforced": locked_enforced,
                "encoder_detected": encoder_name,
                "hardware_profile": asdict(profile),
                "scene_count": len(plans),
                "motion_tiers": tier_counts,
                "subtle_motion_counts": subtle_motion_counts,
                "progressive_text_scenes": sum(1 for p in plans if p.progressive_text),
                "overlay_effect_scenes": sum(1 for p in plans if p.overlay_effect),
                "speech_bubble_scenes": sum(1 for p in plans if p.speech_bubble),
                "type_a_overlays_skipped_final_16s": type_a_skipped_final_16s,
                "estimated_duration_s": est_total,
                "ken_burns_enabled": bool(args.enable_ken_burns),
                "static_scenes_split_by_antifreeze": sum(1 for p in plans if p.anti_freeze_beats > 1),
                "guillotine_cuts": [p.scene_num for p in plans if p.is_guillotine],
                "twist_bgm_drops": [p.scene_num for p in plans if p.bgm_silence_drop],
                "sfx_enabled": bool(args.enable_sfx),
                "sfx_hits_scheduled": sum(1 for p in plans if p.sfx_file),
                "endscreen_scale": args.endscreen_scale,
                "endscreen_safe_window_s": [round(max(0.0, est_total - args.endscreen_sec), 2), est_total],
                "sample_scenes": [asdict(p) for p in plans[:5]],
            }
            if args.json:
                print(json.dumps(report, indent=2))
            else:
                kb_state = "on" if args.enable_ken_burns else "off"
                sfx_state = "on" if args.enable_sfx else "off"
                lock_state = "on" if locked_enforced else "legacy"
                bgm_log = (
                    f"{bgm_display_path} ({bgm_source}, {eff_bgm_db:.1f} dB)"
                    if bgm_enabled and bgm_display_path is not None and eff_bgm_db is not None
                    else "off"
                )
                print(
                    f"DRY-RUN OK | episode={args.episode} | schema={effective_schema} | "
                    f"tts={args.tts} | locked_prefs={lock_state} | "
                    f"encoder={encoder_name} (gpus={profile.gpu_count}, workers={profile.max_workers}, "
                    f"work_dir={profile.work_dir_root}) | scenes={len(plans)} | est={est_total}s | "
                    f"ken_burns={kb_state} | endscreen_scale={args.endscreen_scale} | "
                    f"bgm={bgm_log} | anti_freeze_splits={report['static_scenes_split_by_antifreeze']} | "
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
                    raise ValueError("Provide either --master-video or (--episode + --assets-dir).")
                if args.assets_dir is None:
                    raise ValueError("Full episode assembly requires --assets-dir.")

                scene_audio_map: Optional[Dict[int, Path]] = None
                if args.audio_dir is None or args.force_tts:
                    tts_cache_dir = (
                        args.episode / "build" / "tts_cache"
                        if args.episode is not None
                        else work_root / "tts_cache"
                    )
                    scene_audio_map = synthesize_episode_tts(
                        plans=plans,
                        cache_dir=tts_cache_dir,
                        tts_engine=args.tts,
                        ref_wav=args.ref_wav,
                        force_tts=args.force_tts,
                        audio_specs=audio_specs,
                    )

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
                    scene_audio_map=scene_audio_map,
                    motion_specs=motion_specs,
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
                enable_bgm=not args.no_bgm,
                audio_specs=audio_specs,
                bgm_path=args.bgm,
                episode_dir=args.episode,
            )
            result["encoder"] = encoder_name
            result["gpu_count"] = profile.gpu_count
            result["workers"] = profile.max_workers
            result["work_dir_root"] = str(work_root)
            result["work_dir_is_ram"] = work_is_ram
            result["dead_air_gaps_trimmed"] = dead_air_cuts
            result["ken_burns_enabled"] = bool(args.enable_ken_burns)
            result["sfx_enabled"] = bool(args.enable_sfx)
            result["tts_engine"] = args.tts

        if args.json:
            print(json.dumps(result, indent=2))
        else:
            bgm_label = (
                f"{result['bgm_db']}dB@{result['bgm_start_s']}s" if result.get("bgm_enabled") else "off"
            )
            print(
                f"OK: Rendered {result['out']} ({result['duration_s']}s, encoder={result['encoder']}, "
                f"gpus={result['gpu_count']}, workers={result['workers']}, tts={result['tts_engine']}, "
                f"video_copy={result['video_stream_copied']}, ken_burns={result['ken_burns_enabled']}, "
                f"bgm={bgm_label}, sfx={result['sfx_events_mixed']}, "
                f"endscreen_safe={result['endscreen_safe_applied']}, loudnorm={result['loudnorm']}[{result.get('loudnorm_mode')}])"
            )
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
