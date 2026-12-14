#!/usr/bin/env python3
"""
render_sprite_v2.py — $0 Programmatic 2D Sprite/Vector Explainer Engine (beats_v2).

Kaggle-ready (30 GB RAM) deterministic 1920x1080 video renderer with 6 core capabilities:
  1. Word-Level Micro-Sync (faster_whisper word timestamps + fallback_pct fallback)
  2. Virtual Camera Rig (translate3d/scale moves + beat entry transitions via window.renderAt(t))
  3. 5 Layout Templates (split_explain, center_focus, vs_table, dialogue_bubble, full_cutaway)
  4. Transparent 2D Sprite Loader + Idle Motion (PNG/SVG data URIs + blinking fallback SVG rig)
  5. Hybrid Cutaway Layer (cutaway_img with Ken Burns zoom + dry-run placeholder frame)
  6. Audio Mastering v2 (Kokoro ONNX TTS, 0.25s/1.0s pauses, procedural SFX, BGM stop/resume, -14 LUFS)

Stdlib-Safe Lazy Imports:
  Kaggle runtime packages (`kokoro_onnx`, `faster_whisper`, `playwright`, `soundfile`, `numpy`)
  are lazily imported ONLY during full MP4 rendering so `--help`, `--validate-only`, `--dry-run`,
  and `--export-html` run with pure Python 3.12 stdlib in CI/VM.
"""

from __future__ import annotations

import argparse
import base64
import json
import math
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import tempfile
import wave
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import generate_sfx_pack  # noqa: E402
import hardware_profile  # noqa: E402

# ---------------------------------------------------------------------------
# Canonical Schema Constants (mirrored from config/beats_v2_schema.json)
# ---------------------------------------------------------------------------

VALID_POSES = (
    "neutral",
    "explaining",
    "shocked",
    "confused",
    "broke_sad",
    "pointing",
    "happy",
)
VALID_ACCESSORIES = ("none", "glasses", "cap", "tie")
VALID_LAYOUTS = (
    "split_explain",
    "center_focus",
    "vs_table",
    "dialogue_bubble",
    "full_cutaway",
)
VALID_CAMERAS = (
    "static",
    "zoom_in",
    "zoom_out",
    "pan_left",
    "pan_right",
    "screen_shake",
)
VALID_TRANSITIONS = ("cut", "slide_left", "slide_up", "pop")
VALID_VISUAL_TYPES = (
    "counter",
    "pie_chart",
    "bar_race",
    "stamp",
    "whiteboard_rule",
    "vs_columns",
    "icon_card",
    "none",
)
VALID_CUE_ACTIONS = ("reveal_visual", "highlight", "stamp", "pose_change")
VALID_BGM_MODES = ("continue", "stop", "resume")

NORMAL_PAUSE_S = 0.25
MIDROLL_PAUSE_S = 1.00

DEFAULT_MOTION_TOKENS: Dict[str, Any] = {
    "palette": {
        "canvas": "#F7F5F0",
        "surface": "#FFFFFF",
        "border": "#E5E0D8",
        "ink_primary": "#141414",
        "ink_muted": "#57534E",
        "accents": {
            "crimson": "#DC2626",
            "emerald": "#15803D",
            "cobalt": "#1D4ED8",
            "amber": "#D97706",
        },
        "accent_tints": {
            "crimson": "#FEF2F2",
            "emerald": "#F0FDF4",
            "cobalt": "#EFF6FF",
            "amber": "#FFFBEB",
        },
        "default_accent": "cobalt",
    },
    "typography": {
        "font_family": '"Inter", "DejaVu Sans", "Liberation Sans", system-ui, sans-serif',
        "font_variant_numeric": "tabular-nums",
    },
    "layout": {
        "canvas_width": 1920,
        "canvas_height": 1080,
        "card_radius_px": 16,
    },
}

DEFAULT_AUDIO_SPECS: Dict[str, Any] = {
    "ffmpeg_mastering": {
        "sample_rate_hz": 48000,
        "channels": "stereo",
        "loudnorm_passes": 2,
        "loudnorm_linear_required": True,
        "target_lufs": -14,
        "target_tp_dbtp": -1.5,
        "target_lra": 11,
        "voice_chain": (
            "highpass=f=80,"
            "equalizer=f=180:t=q:w=1.2:g=2.0,"
            "equalizer=f=3200:t=q:w=1.5:g=1.5,"
            "deesser=i=0.35:m=0.5:f=0.5:s=o,"
            "acompressor=threshold=0.1:ratio=2.5:attack=15:release=180:knee=4:makeup=1.25"
        ),
        "default_bgm_path": "assets/bgm/default_ambient.mp3",
        "default_bgm_db": -24.0,
        "output_codec": "aac",
        "output_bitrate": "192k",
    }
}


@dataclass
class ValidationResult:
    ok: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Config Loading & Schema Validation
# ---------------------------------------------------------------------------


def load_json_with_fallback(path: Path, fallback: Dict[str, Any]) -> Dict[str, Any]:
    if path.is_file():
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            return data
    return fallback


def validate_beats_v2(
    data: Any,
    base_dir: Optional[Path] = None,
) -> ValidationResult:
    errors: List[str] = []
    warnings: List[str] = []

    if not isinstance(data, dict):
        return ValidationResult(ok=False, errors=["Top-level JSON must be an object."])

    for req_key in ("episode_id", "title", "beats"):
        if req_key not in data:
            errors.append(f"Missing required top-level field '{req_key}'.")

    if "episode_id" in data and (not isinstance(data["episode_id"], str) or not data["episode_id"].strip()):
        errors.append("Top-level 'episode_id' must be a non-empty string.")
    if "title" in data and (not isinstance(data["title"], str) or not data["title"].strip()):
        errors.append("Top-level 'title' must be a non-empty string.")

    voice = data.get("voice", "am_michael")
    if not isinstance(voice, str) or not voice.strip():
        errors.append("Top-level 'voice' must be a non-empty string.")

    speed = data.get("speed", 1.05)
    if not isinstance(speed, (int, float)) or isinstance(speed, bool) or not (0.5 <= float(speed) <= 2.0):
        errors.append("Top-level 'speed' must be a number in [0.5, 2.0].")

    fps = data.get("fps", 30)
    if not isinstance(fps, int) or isinstance(fps, bool) or not (15 <= fps <= 60):
        errors.append("Top-level 'fps' must be an integer in [15, 60].")

    bgm_path = data.get("bgm_path", "assets/bgm/default_ambient.mp3")
    if bgm_path is not None and not isinstance(bgm_path, str):
        errors.append("Top-level 'bgm_path' must be a string or null.")

    bgm_db = data.get("bgm_db", -24)
    if not isinstance(bgm_db, (int, float)) or isinstance(bgm_db, bool) or not (-60.0 <= float(bgm_db) <= 0.0):
        errors.append("Top-level 'bgm_db' must be a number in [-60, 0].")

    beats = data.get("beats")
    if not isinstance(beats, list) or len(beats) == 0:
        errors.append("Top-level 'beats' must be a non-empty array.")
        return ValidationResult(ok=False, errors=errors, warnings=warnings)

    seen_ids = set()
    for idx, beat in enumerate(beats):
        prefix = f"beats[{idx}]"
        if not isinstance(beat, dict):
            errors.append(f"{prefix}: beat must be an object.")
            continue

        beat_id = beat.get("id")
        if not isinstance(beat_id, str) or not beat_id.strip():
            errors.append(f"{prefix}: 'id' must be a non-empty string.")
        elif beat_id in seen_ids:
            errors.append(f"{prefix}: duplicate beat id '{beat_id}'.")
        else:
            seen_ids.add(beat_id)
            prefix = f"beats[{idx}] ({beat_id})"

        text = beat.get("text")
        if not isinstance(text, str) or not text.strip():
            errors.append(f"{prefix}: 'text' must be a non-empty string.")

        character = beat.get("character", "narrator")
        if not isinstance(character, str) or not character.strip():
            errors.append(f"{prefix}: 'character' must be a non-empty string.")

        pose = beat.get("pose", "neutral")
        if pose not in VALID_POSES:
            errors.append(f"{prefix}: invalid pose '{pose}' (expected one of {VALID_POSES}).")

        accessory = beat.get("accessory", "none")
        if accessory not in VALID_ACCESSORIES:
            errors.append(f"{prefix}: invalid accessory '{accessory}' (expected one of {VALID_ACCESSORIES}).")

        layout = beat.get("layout", "split_explain")
        if layout not in VALID_LAYOUTS:
            errors.append(f"{prefix}: invalid layout '{layout}' (expected one of {VALID_LAYOUTS}).")

        camera = beat.get("camera", "static")
        if camera not in VALID_CAMERAS:
            errors.append(f"{prefix}: invalid camera '{camera}' (expected one of {VALID_CAMERAS}).")

        transition = beat.get("transition", "cut")
        if transition not in VALID_TRANSITIONS:
            errors.append(f"{prefix}: invalid transition '{transition}' (expected one of {VALID_TRANSITIONS}).")

        callout = beat.get("callout")
        if callout is not None:
            if not isinstance(callout, str):
                errors.append(f"{prefix}: 'callout' must be a string or null.")
            elif len(callout.strip().split()) > 3:
                warnings.append(f"{prefix}: callout '{callout}' has >3 words (recommended 1-3 words).")

        speech_bubble = beat.get("speech_bubble")
        if speech_bubble is not None and not isinstance(speech_bubble, str):
            errors.append(f"{prefix}: 'speech_bubble' must be a string or null.")

        visual = beat.get("visual")
        if visual is not None:
            if not isinstance(visual, dict):
                errors.append(f"{prefix}: 'visual' must be an object or null.")
            else:
                vtype = visual.get("type", "none")
                if vtype not in VALID_VISUAL_TYPES:
                    errors.append(
                        f"{prefix}: invalid visual.type '{vtype}' (expected one of {VALID_VISUAL_TYPES})."
                    )
                props = visual.get("props", {})
                if props is not None and not isinstance(props, dict):
                    errors.append(f"{prefix}: 'visual.props' must be an object.")

        cutaway_img = beat.get("cutaway_img")
        if cutaway_img is not None:
            if not isinstance(cutaway_img, str):
                errors.append(f"{prefix}: 'cutaway_img' must be a string or null.")
            elif cutaway_img.strip() and base_dir is not None:
                resolved = _resolve_asset_path(cutaway_img, base_dir)
                if resolved is None:
                    warnings.append(
                        f"{prefix}: cutaway_img '{cutaway_img}' not found on disk (will use placeholder frame)."
                    )

        cues = beat.get("cues", [])
        if not isinstance(cues, list):
            errors.append(f"{prefix}: 'cues' must be an array.")
        else:
            for c_idx, cue in enumerate(cues):
                cprefix = f"{prefix}.cues[{c_idx}]"
                if not isinstance(cue, dict):
                    errors.append(f"{cprefix}: cue must be an object.")
                    continue
                if not isinstance(cue.get("word"), str) or not cue["word"].strip():
                    errors.append(f"{cprefix}: 'word' must be a non-empty string.")
                action = cue.get("action")
                if action not in VALID_CUE_ACTIONS:
                    errors.append(
                        f"{cprefix}: invalid action '{action}' (expected one of {VALID_CUE_ACTIONS})."
                    )
                fb = cue.get("fallback_pct", 0.45)
                if not isinstance(fb, (int, float)) or isinstance(fb, bool) or not (0.0 <= float(fb) <= 1.0):
                    errors.append(f"{cprefix}: 'fallback_pct' must be a number in [0.0, 1.0].")
                if action == "pose_change" and cue.get("value") not in VALID_POSES:
                    errors.append(
                        f"{cprefix}: pose_change value '{cue.get('value')}' must be one of {VALID_POSES}."
                    )

        sfx = beat.get("sfx")
        if sfx is not None and not isinstance(sfx, str):
            errors.append(f"{prefix}: 'sfx' must be a string or null.")

        bgm_mode = beat.get("bgm", "continue")
        if bgm_mode not in VALID_BGM_MODES:
            errors.append(f"{prefix}: invalid bgm mode '{bgm_mode}' (expected one of {VALID_BGM_MODES}).")

        midroll_pause = beat.get("midroll_pause", False)
        if not isinstance(midroll_pause, bool):
            errors.append(f"{prefix}: 'midroll_pause' must be a boolean.")

        dur_override = beat.get("duration")
        if dur_override is not None:
            if not isinstance(dur_override, (int, float)) or isinstance(dur_override, bool) or float(dur_override) < 0.2:
                errors.append(f"{prefix}: 'duration' must be a number >= 0.2 or null.")

    return ValidationResult(ok=len(errors) == 0, errors=errors, warnings=warnings)


def normalize_episode(data: Dict[str, Any]) -> Dict[str, Any]:
    """Return a clean normalized copy of beats_v2 data with all defaults populated."""
    norm_beats: List[Dict[str, Any]] = []
    for beat in data["beats"]:
        visual = beat.get("visual")
        if visual is None:
            norm_visual = {"type": "none", "props": {}}
        else:
            norm_visual = {
                "type": visual.get("type", "none"),
                "props": dict(visual.get("props") or {}),
            }

        norm_cues = []
        for cue in beat.get("cues") or []:
            norm_cues.append(
                {
                    "word": cue["word"].strip(),
                    "fallback_pct": float(cue.get("fallback_pct", 0.45)),
                    "action": cue["action"],
                    "value": cue.get("value"),
                }
            )

        callout = beat.get("callout")
        callout_clean = callout.strip() if isinstance(callout, str) and callout.strip() else None

        speech_bubble = beat.get("speech_bubble")
        bubble_clean = (
            speech_bubble.strip() if isinstance(speech_bubble, str) and speech_bubble.strip() else None
        )

        norm_beats.append(
            {
                "id": beat["id"].strip(),
                "text": beat["text"].strip(),
                "character": (beat.get("character") or "narrator").strip(),
                "pose": beat.get("pose", "neutral"),
                "shirt_color": beat.get("shirt_color") or "#1D4ED8",
                "accessory": beat.get("accessory", "none"),
                "layout": beat.get("layout", "split_explain"),
                "camera": beat.get("camera", "static"),
                "transition": beat.get("transition", "cut"),
                "callout": callout_clean,
                "speech_bubble": bubble_clean,
                "visual": norm_visual,
                "cutaway_img": beat.get("cutaway_img") or None,
                "cues": norm_cues,
                "sfx": (beat.get("sfx") or "").strip() or None,
                "bgm": beat.get("bgm", "continue"),
                "midroll_pause": bool(beat.get("midroll_pause", False)),
                "duration": float(beat["duration"]) if beat.get("duration") is not None else None,
            }
        )

    return {
        "episode_id": data["episode_id"].strip(),
        "title": data["title"].strip(),
        "voice": data.get("voice", "am_michael"),
        "speed": float(data.get("speed", 1.05)),
        "fps": int(data.get("fps", 30)),
        "bgm_path": data.get("bgm_path", "assets/bgm/default_ambient.mp3"),
        "bgm_db": float(data.get("bgm_db", -24)),
        "beats": norm_beats,
    }


# ---------------------------------------------------------------------------
# Asset & Sprite Resolution (Capabilities 4 & 5)
# ---------------------------------------------------------------------------


def _resolve_asset_path(rel_or_abs: str, base_dir: Path) -> Optional[Path]:
    candidate = Path(rel_or_abs)
    if candidate.is_absolute() and candidate.is_file():
        return candidate
    for root in (base_dir, REPO_ROOT):
        p = (root / candidate).resolve()
        if p.is_file():
            return p
    return None


def _file_to_data_uri(path: Path) -> str:
    mime, _ = mimetypes.guess_type(str(path))
    if not mime:
        ext = path.suffix.lower()
        mime = {
            ".png": "image/png",
            ".svg": "image/svg+xml",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".webp": "image/webp",
        }.get(ext, "application/octet-stream")
    raw = path.read_bytes()
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:{mime};base64,{b64}"


def collect_sprite_bank(episode: Dict[str, Any], sprites_dir: Path) -> Dict[str, str]:
    """
    Look up assets/sprites/<character>/<pose>.png (or .svg) for every referenced
    character+pose (including cue pose_change targets) and embed as base64 data URIs.
    Missing sprites are omitted so the HTML renderer automatically falls back to the
    built-in 2D vector SVG character rig.
    """
    needed: set[Tuple[str, str]] = set()
    for beat in episode["beats"]:
        char = beat["character"]
        needed.add((char, beat["pose"]))
        for cue in beat["cues"]:
            if cue["action"] == "pose_change" and cue.get("value"):
                needed.add((char, str(cue["value"])))

    bank: Dict[str, str] = {}
    for char, pose in sorted(needed):
        key = f"{char}/{pose}"
        for ext in (".png", ".svg"):
            p = sprites_dir / char / f"{pose}{ext}"
            if p.is_file():
                bank[key] = _file_to_data_uri(p)
                break
    return bank


def collect_cutaway_bank(episode: Dict[str, Any], base_dir: Path) -> Dict[str, str]:
    """Embed existing cutaway_img files as base64 data URIs for offline Playwright rendering."""
    bank: Dict[str, str] = {}
    for beat in episode["beats"]:
        img = beat.get("cutaway_img")
        if img and img not in bank:
            resolved = _resolve_asset_path(img, base_dir)
            if resolved is not None:
                bank[img] = _file_to_data_uri(resolved)
    return bank


# ---------------------------------------------------------------------------
# Capability 1: Word-Level Micro-Sync & Timeline Planning
# ---------------------------------------------------------------------------


def _norm_token(word: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", word.lower())


def estimate_speech_duration(text: str, speed: float = 1.05) -> float:
    """Deterministic speech duration estimate for dry-run / HTML export."""
    words = [w for w in re.split(r"\s+", text.strip()) if w]
    wps = 2.55 * max(0.5, speed)
    return round(max(1.5, len(words) / wps + 0.25), 3)


def resolve_beat_cues(
    cues: List[Dict[str, Any]],
    speech_dur: float,
    word_timings: Optional[List[Tuple[str, float, float]]] = None,
) -> List[Dict[str, Any]]:
    """
    Resolve each cue's target word to a beat-local timestamp in seconds.
    Uses faster_whisper word timings when available; falls back cleanly to
    `fallback_pct * speech_dur`.
    """
    resolved: List[Dict[str, Any]] = []
    search_cursor = 0
    norm_timings = [(_norm_token(w), s, e) for (w, s, e) in (word_timings or []) if _norm_token(w)]

    for cue in cues:
        target = _norm_token(cue["word"])
        matched_t: Optional[float] = None
        if target and norm_timings:
            # First scan forward from last matched word so repeated words stay ordered
            for idx in range(search_cursor, len(norm_timings)):
                tok, start_s, _end_s = norm_timings[idx]
                if tok == target or (len(target) >= 4 and tok.startswith(target)):
                    matched_t = round(max(0.0, min(speech_dur, start_s)), 3)
                    search_cursor = idx + 1
                    break
            # Secondary full-beat scan in case cues are authored out of order
            if matched_t is None:
                for tok, start_s, _end_s in norm_timings:
                    if tok == target or (len(target) >= 4 and tok.startswith(target)):
                        matched_t = round(max(0.0, min(speech_dur, start_s)), 3)
                        break

        if matched_t is not None:
            trigger_s = matched_t
            source = "whisper"
        else:
            trigger_s = round(max(0.0, min(speech_dur, cue["fallback_pct"] * speech_dur)), 3)
            source = "fallback"

        resolved.append(
            {
                "word": cue["word"],
                "fallback_pct": cue["fallback_pct"],
                "action": cue["action"],
                "value": cue.get("value"),
                "trigger_s": trigger_s,
                "source": source,
            }
        )
    return resolved


def align_wav_with_whisper(
    wav_path: Path,
    whisper_model: Any,
) -> List[Tuple[str, float, float]]:
    """Extract (word, start_s, end_s) tuples from a beat WAV via faster_whisper."""
    if whisper_model is None or not wav_path.is_file():
        return []
    segments, _info = whisper_model.transcribe(
        str(wav_path),
        word_timestamps=True,
        vad_filter=False,
    )
    out: List[Tuple[str, float, float]] = []
    for seg in segments:
        for w in getattr(seg, "words", None) or []:
            token = (getattr(w, "word", "") or "").strip()
            if token:
                out.append((token, float(w.start), float(w.end)))
    return out


def build_timeline(
    episode: Dict[str, Any],
    beat_durations: Optional[Dict[str, float]] = None,
    beat_word_timings: Optional[Dict[str, List[Tuple[str, float, float]]]] = None,
    preview_sec: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Build the deterministic master timeline across all beats, including:
      - beat start/end timestamps
      - 0.25s normal pause or 1.0s midroll_pause
      - resolved cue timestamps
      - BGM active/muted intervals from bgm: stop/resume
      - optional --preview <sec> clean truncation (never mutates input JSON)
    """
    timeline_beats: List[Dict[str, Any]] = []
    bgm_mute_segments: List[Tuple[float, float]] = []
    sfx_events: List[Dict[str, Any]] = []

    cursor = 0.0
    bgm_muted = False
    mute_start: Optional[float] = None

    for beat in episode["beats"]:
        bid = beat["id"]
        if beat_durations and bid in beat_durations:
            speech_dur = float(beat_durations[bid])
        elif beat.get("duration") is not None:
            speech_dur = float(beat["duration"])
        else:
            speech_dur = estimate_speech_duration(beat["text"], speed=episode["speed"])

        pause_s = MIDROLL_PAUSE_S if beat["midroll_pause"] else NORMAL_PAUSE_S
        beat_dur = round(speech_dur + pause_s, 3)

        start_s = round(cursor, 3)
        end_s = round(cursor + beat_dur, 3)

        # Handle --preview truncation cleanly
        truncated = False
        if preview_sec is not None:
            if start_s >= preview_sec:
                break
            if end_s > preview_sec:
                end_s = round(float(preview_sec), 3)
                beat_dur = round(max(0.05, end_s - start_s), 3)
                speech_dur = round(min(speech_dur, beat_dur), 3)
                pause_s = round(max(0.0, beat_dur - speech_dur), 3)
                truncated = True

        # Track BGM stop/resume state
        bgm_cmd = beat["bgm"]
        if bgm_cmd == "stop" and not bgm_muted:
            bgm_muted = True
            mute_start = start_s
        elif bgm_cmd == "resume" and bgm_muted:
            bgm_muted = False
            if mute_start is not None:
                bgm_mute_segments.append((round(mute_start, 3), start_s))
                mute_start = None

        word_timings = (beat_word_timings or {}).get(bid)
        resolved_cues = resolve_beat_cues(beat["cues"], speech_dur, word_timings)
        # Filter cues past preview cutoff
        resolved_cues = [c for c in resolved_cues if c["trigger_s"] <= beat_dur]

        if beat["sfx"]:
            # If the beat has a cue, trigger SFX on the first cue unless it's a transition whoosh
            if beat["sfx"] == "whoosh" or not resolved_cues:
                sfx_t = start_s
            else:
                sfx_t = round(start_s + resolved_cues[0]["trigger_s"], 3)
            if preview_sec is None or sfx_t < preview_sec:
                sfx_events.append(
                    {
                        "beat_id": bid,
                        "sfx": beat["sfx"],
                        "time_s": sfx_t,
                    }
                )

        tb = dict(beat)
        tb["start_s"] = start_s
        tb["end_s"] = end_s
        tb["speech_dur_s"] = round(speech_dur, 3)
        tb["pause_s"] = round(pause_s, 3)
        tb["duration_s"] = beat_dur
        tb["resolved_cues"] = resolved_cues
        tb["truncated"] = truncated
        timeline_beats.append(tb)

        cursor = end_s
        if truncated:
            break

    total_duration_s = round(cursor, 3)
    if bgm_muted and mute_start is not None:
        bgm_mute_segments.append((round(mute_start, 3), total_duration_s))

    return {
        "episode_id": episode["episode_id"],
        "title": episode["title"],
        "fps": episode["fps"],
        "voice": episode["voice"],
        "speed": episode["speed"],
        "bgm_path": episode["bgm_path"],
        "bgm_db": episode["bgm_db"],
        "preview_sec": preview_sec,
        "total_duration_s": total_duration_s,
        "total_frames": max(1, int(math.ceil(total_duration_s * episode["fps"]))),
        "beats": timeline_beats,
        "bgm_mute_segments": bgm_mute_segments,
        "sfx_events": sfx_events,
    }


# ---------------------------------------------------------------------------
# Capabilities 2, 3, 4, 5: Deterministic 1920x1080 HTML5/SVG Renderer
# ---------------------------------------------------------------------------


def build_html_renderer(
    timeline: Dict[str, Any],
    tokens: Dict[str, Any],
    sprite_bank: Dict[str, str],
    cutaway_bank: Dict[str, str],
) -> str:
    """
    Generate a self-contained, offline 1920x1080 HTML5/SVG document exposing
    `window.renderAt(t)` for frame-accurate Playwright rendering and browser preview.
    """
    palette = tokens.get("palette", DEFAULT_MOTION_TOKENS["palette"])
    typography = tokens.get("typography", DEFAULT_MOTION_TOKENS["typography"])
    layout_cfg = tokens.get("layout", DEFAULT_MOTION_TOKENS["layout"])

    canvas_bg = palette.get("canvas", "#F7F5F0")
    surface_bg = palette.get("surface", "#FFFFFF")
    border_col = palette.get("border", "#E5E0D8")
    ink_primary = palette.get("ink_primary", "#141414")
    ink_muted = palette.get("ink_muted", "#57534E")
    accents = palette.get("accents", DEFAULT_MOTION_TOKENS["palette"]["accents"])
    accent_tints = palette.get("accent_tints", DEFAULT_MOTION_TOKENS["palette"]["accent_tints"])
    font_family = typography.get("font_family", DEFAULT_MOTION_TOKENS["typography"]["font_family"])
    card_radius = int(layout_cfg.get("card_radius_px", 16))

    payload = {
        "timeline": timeline,
        "palette": {
            "canvas": canvas_bg,
            "surface": surface_bg,
            "border": border_col,
            "ink_primary": ink_primary,
            "ink_muted": ink_muted,
            "accents": accents,
            "accent_tints": accent_tints,
        },
        "sprites": sprite_bank,
        "cutaways": cutaway_bank,
    }
    payload_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=1920, initial-scale=1" />
<title>{_html_escape(timeline['title'])} — beats_v2</title>
<style>
  :root {{
    --canvas: {canvas_bg};
    --surface: {surface_bg};
    --border: {border_col};
    --ink: {ink_primary};
    --ink-muted: {ink_muted};
    --crimson: {accents.get('crimson', '#DC2626')};
    --emerald: {accents.get('emerald', '#15803D')};
    --cobalt: {accents.get('cobalt', '#1D4ED8')};
    --amber: {accents.get('amber', '#D97706')};
    --radius: {card_radius}px;
    --font: {font_family};
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1920px;
    height: 1080px;
    overflow: hidden;
    background: var(--canvas);
    color: var(--ink);
    font-family: var(--font);
    font-variant-numeric: tabular-nums;
    -webkit-font-smoothing: antialiased;
  }}
  #viewport {{
    position: relative;
    width: 1920px;
    height: 1080px;
    overflow: hidden;
    background: var(--canvas);
  }}
  /* Subtle offline editorial paper grid + grain */
  #paper-bg {{
    position: absolute;
    inset: 0;
    pointer-events: none;
    background-image:
      linear-gradient(to right, rgba(20,20,20,0.03) 1px, transparent 1px),
      linear-gradient(to bottom, rgba(20,20,20,0.03) 1px, transparent 1px);
    background-size: 64px 64px;
  }}
  #camera-rig {{
    position: absolute;
    inset: 0;
    width: 1920px;
    height: 1080px;
    transform-origin: 50% 50%;
    will-change: transform;
  }}
  #stage {{
    position: absolute;
    inset: 0;
    width: 1920px;
    height: 1080px;
    padding: 76px 110px;
    display: flex;
    align-items: center;
    justify-content: center;
    will-change: transform, opacity;
  }}
  /* Callout banner — rendered ONLY when beat.callout is non-empty */
  .callout {{
    position: absolute;
    top: 44px;
    left: 50%;
    transform: translateX(-50%);
    z-index: 40;
    background: var(--ink);
    color: #FFFFFF;
    padding: 14px 36px;
    border-radius: 999px;
    font-size: 34px;
    font-weight: 800;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    box-shadow: 0 10px 26px rgba(20,20,20,0.16);
    white-space: nowrap;
  }}
  /* Layout 1: split_explain */
  .layout-split_explain {{
    display: grid;
    grid-template-columns: 38% 62%;
    gap: 48px;
    width: 100%;
    height: 100%;
    align-items: center;
  }}
  /* Layout 2: center_focus */
  .layout-center_focus {{
    position: relative;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    width: 100%;
    height: 100%;
    gap: 28px;
  }}
  /* Layout 3: vs_table */
  .layout-vs_table {{
    position: relative;
    display: flex;
    flex-direction: column;
    justify-content: center;
    width: 100%;
    height: 100%;
  }}
  /* Layout 4: dialogue_bubble */
  .layout-dialogue_bubble {{
    display: grid;
    grid-template-columns: 36% 64%;
    gap: 40px;
    width: 100%;
    height: 100%;
    align-items: center;
  }}
  /* Layout 5: full_cutaway */
  .layout-full_cutaway {{
    position: absolute;
    inset: 0;
    width: 1920px;
    height: 1080px;
    overflow: hidden;
    background: #141414;
  }}
  .char-slot {{
    display: flex;
    align-items: flex-end;
    justify-content: center;
    height: 100%;
    max-height: 760px;
    position: relative;
  }}
  .char-wrapper {{
    transform-origin: 50% 92%;
    will-change: transform;
    display: flex;
    align-items: flex-end;
    justify-content: center;
  }}
  .char-sprite {{
    max-height: 680px;
    max-width: 560px;
    object-fit: contain;
    filter: drop-shadow(0 16px 24px rgba(20,20,20,0.12));
  }}
  .char-corner {{
    position: absolute;
    bottom: 24px;
    left: 44px;
    z-index: 25;
    transform-origin: 50% 95%;
  }}
  .visual-slot {{
    display: flex;
    align-items: center;
    justify-content: center;
    width: 100%;
    height: 100%;
    transition: none;
  }}
  .card {{
    background: var(--surface);
    border: 2.5px solid var(--border);
    border-radius: var(--radius);
    padding: 48px 54px;
    box-shadow: 0 18px 42px rgba(20,20,20,0.07);
    width: 100%;
  }}
  .card.highlighted {{
    border-color: var(--cobalt);
    box-shadow: 0 0 0 6px rgba(29,78,216,0.16), 0 18px 42px rgba(20,20,20,0.10);
  }}
  .eyebrow {{
    font-size: 22px;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--ink-muted);
    margin-bottom: 14px;
  }}
  .hero-num {{
    font-size: 144px;
    font-weight: 800;
    line-height: 1.02;
    letter-spacing: -0.03em;
  }}
  .subtitle {{
    font-size: 34px;
    font-weight: 600;
    color: var(--ink-muted);
    margin-top: 16px;
    line-height: 1.3;
  }}
  /* Speech Bubble */
  .bubble-box {{
    position: relative;
    background: var(--surface);
    border: 4px solid var(--ink);
    border-radius: 28px;
    padding: 52px 58px;
    box-shadow: 12px 12px 0 rgba(20,20,20,0.12);
    font-size: 48px;
    font-weight: 700;
    line-height: 1.32;
    color: var(--ink);
  }}
  .bubble-box::before {{
    content: "";
    position: absolute;
    left: -34px;
    top: 52%;
    width: 0;
    height: 0;
    border-top: 20px solid transparent;
    border-bottom: 20px solid transparent;
    border-right: 34px solid var(--ink);
  }}
  .bubble-box::after {{
    content: "";
    position: absolute;
    left: -26px;
    top: calc(52% + 4px);
    width: 0;
    height: 0;
    border-top: 16px solid transparent;
    border-bottom: 16px solid transparent;
    border-right: 28px solid var(--surface);
  }}
  /* VS Columns */
  .vs-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 36px;
    width: 100%;
  }}
  .vs-col {{
    background: var(--surface);
    border: 2.5px solid var(--border);
    border-radius: var(--radius);
    padding: 40px 44px;
    box-shadow: 0 14px 32px rgba(20,20,20,0.06);
  }}
  .vs-col.highlighted {{
    border-color: var(--emerald);
    box-shadow: 0 0 0 6px rgba(21,128,61,0.16);
  }}
  .vs-pill {{
    display: inline-block;
    padding: 10px 24px;
    border-radius: 999px;
    color: #FFFFFF;
    font-size: 26px;
    font-weight: 800;
    margin-bottom: 24px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
  }}
  .vs-item {{
    font-size: 34px;
    font-weight: 600;
    padding: 16px 0;
    border-bottom: 1.5px solid var(--border);
    line-height: 1.3;
  }}
  .vs-item:last-child {{ border-bottom: none; }}
  /* Whiteboard rule */
  .wb-board {{
    background: #FFFFFF;
    border: 4px solid var(--ink);
    border-radius: 18px;
    padding: 44px 52px;
    box-shadow: 10px 10px 0 rgba(20,20,20,0.10);
    width: 100%;
  }}
  .wb-title {{
    font-size: 46px;
    font-weight: 800;
    margin-bottom: 24px;
    border-bottom: 3px solid var(--border);
    padding-bottom: 16px;
  }}
  .wb-formula {{
    font-size: 56px;
    font-weight: 800;
    color: var(--cobalt);
    padding: 20px 28px;
    background: #EFF6FF;
    border-radius: 12px;
    margin-bottom: 20px;
    text-align: center;
  }}
  .wb-step {{
    font-size: 34px;
    font-weight: 600;
    padding: 14px 18px;
    border-radius: 10px;
    margin-bottom: 10px;
    display: flex;
    align-items: center;
    gap: 18px;
  }}
  .wb-step.active {{
    background: #FFFBEB;
    border-left: 6px solid var(--amber);
  }}
  .wb-num {{
    width: 44px;
    height: 44px;
    border-radius: 50%;
    background: var(--ink);
    color: #FFFFFF;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-size: 24px;
    font-weight: 800;
    flex-shrink: 0;
  }}
  /* Bar race */
  .bar-row {{
    margin-bottom: 24px;
  }}
  .bar-meta {{
    display: flex;
    justify-content: space-between;
    font-size: 30px;
    font-weight: 700;
    margin-bottom: 10px;
  }}
  .bar-track {{
    width: 100%;
    height: 42px;
    background: #EFECE6;
    border-radius: 10px;
    overflow: hidden;
  }}
  .bar-fill {{
    height: 100%;
    border-radius: 10px;
  }}
  /* Stamp */
  .stamp-badge {{
    display: inline-block;
    border: 10px solid var(--crimson);
    color: var(--crimson);
    padding: 22px 48px;
    border-radius: 16px;
    font-size: 84px;
    font-weight: 900;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    background: rgba(254, 242, 242, 0.92);
    box-shadow: 0 16px 36px rgba(220,38,38,0.22);
  }}
  .cue-stamp-overlay {{
    position: absolute;
    top: 50%;
    left: 50%;
    z-index: 60;
    pointer-events: none;
  }}
  /* Cutaway */
  .cutaway-frame {{
    position: relative;
    width: 100%;
    height: 100%;
    overflow: hidden;
    border-radius: 18px;
    border: 4px solid var(--ink);
    background: #1C1917;
    display: flex;
    align-items: center;
    justify-content: center;
  }}
  .layout-full_cutaway .cutaway-frame {{
    border: none;
    border-radius: 0;
  }}
  .cutaway-img {{
    width: 100%;
    height: 100%;
    object-fit: cover;
    will-change: transform;
  }}
  .cutaway-placeholder {{
    width: 100%;
    height: 100%;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    background: linear-gradient(135deg, #292524 0%, #1C1917 100%);
    color: #F5F5F4;
    gap: 18px;
    padding: 40px;
    text-align: center;
  }}
  .cutaway-badge {{
    padding: 8px 20px;
    border-radius: 999px;
    background: var(--amber);
    color: #141414;
    font-size: 22px;
    font-weight: 800;
    letter-spacing: 0.08em;
  }}
</style>
</head>
<body>
<div id="viewport">
  <div id="paper-bg"></div>
  <div id="camera-rig">
    <div id="stage"></div>
  </div>
</div>

<script>
const DATA = {payload_json};
const TIMELINE = DATA.timeline;
const PALETTE = DATA.palette;
const SPRITES = DATA.sprites;
const CUTAWAYS = DATA.cutaways;

window.TIMELINE_META = {{
  episode_id: TIMELINE.episode_id,
  title: TIMELINE.title,
  fps: TIMELINE.fps,
  total_duration_s: TIMELINE.total_duration_s,
  total_frames: TIMELINE.total_frames,
  beat_count: TIMELINE.beats.length
}};

function clamp(v, lo, hi) {{ return Math.max(lo, Math.min(hi, v)); }}
function easeOutCubic(x) {{ const t = clamp(x, 0, 1); return 1 - Math.pow(1 - t, 3); }}
function easeInOutSine(x) {{ const t = clamp(x, 0, 1); return -(Math.cos(Math.PI * t) - 1) / 2; }}
function easeOutBack(x) {{
  const t = clamp(x, 0, 1);
  const c1 = 1.70158;
  const c3 = c1 + 1;
  return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
}}

function escapeHtml(str) {{
  return String(str == null ? "" : str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}}

function resolveAccent(nameOrHex) {{
  if (!nameOrHex) return PALETTE.accents.cobalt || "#1D4ED8";
  if (PALETTE.accents[nameOrHex]) return PALETTE.accents[nameOrHex];
  return nameOrHex;
}}

function findBeatAt(t) {{
  const beats = TIMELINE.beats;
  if (!beats.length) return null;
  for (let i = 0; i < beats.length; i++) {{
    if (t >= beats[i].start_s && t < beats[i].end_s) return beats[i];
  }}
  return beats[beats.length - 1];
}}

/* Capability 4: Built-in 2D vector stick-figure SVG rig (pure white skin + blinking eyes) */
function renderFallbackSvgCharacter(beat, pose, globalT, scale) {{
  const shirt = escapeHtml(beat.shirt_color || "#1D4ED8");
  const acc = beat.accessory || "none";
  // Deterministic periodic blink every 3.4s for 0.14s
  const blinkPhase = globalT % 3.4;
  const isBlinking = blinkPhase > 3.22 && blinkPhase < 3.36 && pose !== "shocked";

  // Head tilt & expression by pose
  let headTilt = 0;
  let mouthSvg = '<path d="M 136 118 Q 150 126 164 118" fill="none" stroke="#141414" stroke-width="5" stroke-linecap="round"/>';
  let browSvg = "";
  let leftArm = '<path d="M 118 205 Q 84 252 94 316" fill="none" stroke="#141414" stroke-width="11" stroke-linecap="round"/>';
  let rightArm = '<path d="M 182 205 Q 216 252 206 316" fill="none" stroke="#141414" stroke-width="11" stroke-linecap="round"/>';
  let propSvg = "";

  if (pose === "explaining") {{
    leftArm = '<path d="M 118 205 Q 68 232 52 192" fill="none" stroke="#141414" stroke-width="11" stroke-linecap="round"/>';
    rightArm = '<path d="M 182 205 Q 236 226 256 184" fill="none" stroke="#141414" stroke-width="11" stroke-linecap="round"/>';
    mouthSvg = '<ellipse cx="150" cy="120" rx="11" ry="8" fill="#141414"/>';
  }} else if (pose === "shocked") {{
    leftArm = '<path d="M 118 205 Q 66 174 82 118" fill="none" stroke="#141414" stroke-width="11" stroke-linecap="round"/>';
    rightArm = '<path d="M 182 205 Q 234 174 218 118" fill="none" stroke="#141414" stroke-width="11" stroke-linecap="round"/>';
    mouthSvg = '<ellipse cx="150" cy="124" rx="13" ry="17" fill="#141414"/>';
    browSvg = '<path d="M 122 76 Q 134 66 144 74" fill="none" stroke="#141414" stroke-width="4.5" stroke-linecap="round"/><path d="M 156 74 Q 166 66 178 76" fill="none" stroke="#141414" stroke-width="4.5" stroke-linecap="round"/>';
  }} else if (pose === "confused") {{
    headTilt = -8;
    leftArm = '<path d="M 118 205 Q 78 242 92 296" fill="none" stroke="#141414" stroke-width="11" stroke-linecap="round"/>';
    rightArm = '<path d="M 182 205 Q 228 186 200 132" fill="none" stroke="#141414" stroke-width="11" stroke-linecap="round"/>';
    mouthSvg = '<path d="M 136 122 Q 150 116 164 124" fill="none" stroke="#141414" stroke-width="5" stroke-linecap="round"/>';
    propSvg = '<text x="228" y="84" font-size="56" font-weight="900" fill="#D97706">?</text>';
  }} else if (pose === "broke_sad") {{
    headTilt = 7;
    leftArm = '<path d="M 118 212 Q 94 270 108 334" fill="none" stroke="#141414" stroke-width="11" stroke-linecap="round"/>';
    rightArm = '<path d="M 182 212 Q 206 270 192 334" fill="none" stroke="#141414" stroke-width="11" stroke-linecap="round"/>';
    mouthSvg = '<path d="M 134 128 Q 150 112 166 128" fill="none" stroke="#141414" stroke-width="5" stroke-linecap="round"/>';
    browSvg = '<path d="M 122 82 L 142 75" stroke="#141414" stroke-width="4.5" stroke-linecap="round"/><path d="M 178 82 L 158 75" stroke="#141414" stroke-width="4.5" stroke-linecap="round"/>';
  }} else if (pose === "pointing") {{
    leftArm = '<path d="M 118 205 Q 84 252 94 316" fill="none" stroke="#141414" stroke-width="11" stroke-linecap="round"/>';
    rightArm = '<path d="M 182 205 L 278 176" fill="none" stroke="#141414" stroke-width="11" stroke-linecap="round"/><circle cx="282" cy="175" r="7" fill="#FFFFFF" stroke="#141414" stroke-width="4"/>';
    mouthSvg = '<path d="M 136 116 Q 150 128 164 116" fill="none" stroke="#141414" stroke-width="5" stroke-linecap="round"/>';
  }} else if (pose === "happy") {{
    leftArm = '<path d="M 118 205 Q 64 176 58 122" fill="none" stroke="#141414" stroke-width="11" stroke-linecap="round"/>';
    rightArm = '<path d="M 182 205 Q 236 176 242 122" fill="none" stroke="#141414" stroke-width="11" stroke-linecap="round"/>';
    mouthSvg = '<path d="M 130 112 Q 150 138 170 112 Z" fill="#141414"/>';
  }}

  const eyesSvg = isBlinking
    ? '<line x1="126" y1="94" x2="142" y2="94" stroke="#141414" stroke-width="5" stroke-linecap="round"/><line x1="158" y1="94" x2="174" y2="94" stroke="#141414" stroke-width="5" stroke-linecap="round"/>'
    : (pose === "shocked"
        ? '<circle cx="134" cy="94" r="9" fill="#FFFFFF" stroke="#141414" stroke-width="4"/><circle cx="134" cy="94" r="3.5" fill="#141414"/><circle cx="166" cy="94" r="9" fill="#FFFFFF" stroke="#141414" stroke-width="4"/><circle cx="166" cy="94" r="3.5" fill="#141414"/>'
        : '<circle cx="134" cy="94" r="5.5" fill="#141414"/><circle cx="166" cy="94" r="5.5" fill="#141414"/>');

  let accHeadSvg = "";
  let accBodySvg = "";
  if (acc === "glasses") {{
    accHeadSvg = '<rect x="118" y="82" width="28" height="22" rx="6" fill="none" stroke="#141414" stroke-width="4"/><rect x="154" y="82" width="28" height="22" rx="6" fill="none" stroke="#141414" stroke-width="4"/><line x1="146" y1="93" x2="154" y2="93" stroke="#141414" stroke-width="4"/>';
  }} else if (acc === "cap") {{
    accHeadSvg = '<path d="M 96 64 Q 150 18 204 64 Z" fill="' + shirt + '" stroke="#141414" stroke-width="5"/><path d="M 92 64 L 222 64" stroke="#141414" stroke-width="7" stroke-linecap="round"/>';
  }} else if (acc === "tie") {{
    accBodySvg = '<polygon points="150,186 141,204 150,272 159,204" fill="#DC2626" stroke="#141414" stroke-width="3.5"/>';
  }}

  const swayDeg = Math.sin(globalT * 1.35) * 1.6 + headTilt;
  const w = Math.round(300 * (scale || 1));
  const h = Math.round(460 * (scale || 1));

  return `
    <svg width="${{w}}" height="${{h}}" viewBox="0 0 300 460" xmlns="http://www.w3.org/2000/svg">
      <!-- Shadow -->
      <ellipse cx="150" cy="438" rx="76" ry="14" fill="rgba(20,20,20,0.10)"/>
      <!-- Legs -->
      <path d="M 132 332 L 122 428" stroke="#141414" stroke-width="12" stroke-linecap="round"/>
      <path d="M 168 332 L 178 428" stroke="#141414" stroke-width="12" stroke-linecap="round"/>
      <!-- Arms -->
      ${{leftArm}}
      ${{rightArm}}
      <!-- Shirt Torso -->
      <path d="M 112 184 Q 150 172 188 184 L 196 336 Q 150 344 104 336 Z" fill="${{shirt}}" stroke="#141414" stroke-width="6" stroke-linejoin="round"/>
      ${{accBodySvg}}
      <!-- Head (Pure White Skin) -->
      <g transform="rotate(${{swayDeg.toFixed(2)}} 150 150)">
        <circle cx="150" cy="100" r="56" fill="#FFFFFF" stroke="#141414" stroke-width="6"/>
        ${{browSvg}}
        ${{eyesSvg}}
        ${{mouthSvg}}
        ${{accHeadSvg}}
      </g>
      ${{propSvg}}
    </svg>
  `;
}}

function renderCharacterHtml(beat, activePose, globalT, localT, scale) {{
  // Continuous 3px breathing + squash-and-stretch on beat entry
  const breathY = Math.sin(globalT * 2.4) * 3.0;
  const entryP = clamp(localT / 0.26, 0, 1);
  const squashAmp = Math.exp(-entryP * 5.2) * Math.sin(entryP * Math.PI * 2.2) * 0.08;
  const sx = 1.0 + squashAmp;
  const sy = 1.0 - squashAmp;
  const spriteKey = beat.character + "/" + activePose;
  const uri = SPRITES[spriteKey];
  const sway = uri ? (Math.sin(globalT * 1.35) * 1.6) : 0;

  const inner = uri
    ? `<img class="char-sprite" src="${{uri}}" style="transform: rotate(${{sway.toFixed(2)}}deg) scale(${{scale || 1}});" />`
    : renderFallbackSvgCharacter(beat, activePose, globalT, scale || 1.25);

  return `
    <div class="char-wrapper" style="transform: translate3d(0, ${{breathY.toFixed(2)}}px, 0) scale(${{sx.toFixed(4)}}, ${{sy.toFixed(4)}});">
      ${{inner}}
    </div>
  `;
}}

/* Capability 5: Cutaway Renderer with Ken Burns zoom */
function renderCutawayHtml(beat, localT) {{
  const imgKey = beat.cutaway_img || "";
  const uri = CUTAWAYS[imgKey];
  const dur = Math.max(0.5, beat.duration_s || 2.5);
  const p = clamp(localT / dur, 0, 1);
  const kbScale = 1.0 + 0.08 * easeInOutSine(p);
  const kbX = -14 * easeInOutSine(p);

  if (uri) {{
    return `
      <div class="cutaway-frame">
        <img class="cutaway-img" src="${{uri}}" style="transform: translate3d(${{kbX.toFixed(1)}}px, 0, 0) scale(${{kbScale.toFixed(4)}});" />
      </div>
    `;
  }}
  return `
    <div class="cutaway-frame">
      <div class="cutaway-placeholder" style="transform: scale(${{kbScale.toFixed(4)}});">
        <div class="cutaway-badge">CUTAWAY FRAME</div>
        <div style="font-size: 42px; font-weight: 800;">${{escapeHtml(imgKey || beat.callout || beat.id)}}</div>
        <div style="font-size: 26px; color: #A8A29E;">Drop image at ${{escapeHtml(imgKey || 'assets/cutaways/<file>.jpg')}}</div>
      </div>
    </div>
  `;
}}

/* Capability 3: Programmatic Visual Widgets */
function renderVisualHtml(beat, localT, visProgress, isHighlighted) {{
  const vis = beat.visual || {{ type: "none", props: {{}} }};
  const vtype = vis.type || "none";
  const props = vis.props || {{}};
  if (vtype === "none") return "";

  const hlClass = isHighlighted ? " highlighted" : "";
  const animP = easeOutCubic(clamp(visProgress / 0.85, 0, 1));

  if (vtype === "counter") {{
    const fromVal = Number(props.from != null ? props.from : 0);
    const toVal = Number(props.to != null ? props.to : 100);
    const curVal = fromVal + (toVal - fromVal) * animP;
    const decimals = Number(props.decimals || 0);
    const formatted = curVal.toLocaleString("en-US", {{
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals
    }});
    const prefix = escapeHtml(props.prefix || "");
    const suffix = escapeHtml(props.suffix || "");
    const accent = resolveAccent(props.accent || "crimson");
    return `
      <div class="card${{hlClass}}" style="text-align:center;">
        <div class="eyebrow">${{escapeHtml(props.eyebrow || "KEY METRIC")}}</div>
        <div class="hero-num" style="color:${{accent}};">${{prefix}}${{formatted}}${{suffix}}</div>
        <div class="subtitle">${{escapeHtml(props.label || "")}}</div>
      </div>
    `;
  }}

  if (vtype === "pie_chart") {{
    const slices = Array.isArray(props.slices) && props.slices.length
      ? props.slices
      : [{{ label: "A", value: 65, color: "#DC2626" }}, {{ label: "B", value: 35, color: "#1D4ED8" }}];
    const total = slices.reduce((a, s) => a + Math.max(0, Number(s.value || 0)), 0) || 1;
    const r = 138;
    const circ = 2 * Math.PI * r;
    let offset = 0;
    const arcs = slices.map((s) => {{
      const frac = Math.max(0, Number(s.value || 0)) / total;
      const len = circ * frac * animP;
      const col = resolveAccent(s.color || "cobalt");
      const arc = `<circle cx="180" cy="180" r="${{r}}" fill="none" stroke="${{col}}" stroke-width="52" stroke-dasharray="${{len.toFixed(2)}} ${{circ.toFixed(2)}}" stroke-dashoffset="${{(-offset).toFixed(2)}}" transform="rotate(-90 180 180)"/>`;
      offset += circ * frac;
      return arc;
    }}).join("");

    const legend = slices.map((s) => `
      <div style="display:flex;align-items:center;gap:14px;margin-bottom:16px;font-size:30px;font-weight:700;">
        <span style="width:24px;height:24px;border-radius:6px;background:${{resolveAccent(s.color)}};display:inline-block;"></span>
        <span>${{escapeHtml(s.label)}}: ${{escapeHtml(s.display || (s.value + '%'))}}</span>
      </div>
    `).join("");

    return `
      <div class="card${{hlClass}}">
        <div class="eyebrow">${{escapeHtml(props.title || "BREAKDOWN")}}</div>
        <div style="display:flex;align-items:center;gap:48px;margin-top:16px;">
          <svg width="360" height="360" viewBox="0 0 360 360">
            <circle cx="180" cy="180" r="${{r}}" fill="none" stroke="#EFECE6" stroke-width="52"/>
            ${{arcs}}
            <text x="180" y="192" text-anchor="middle" font-size="44" font-weight="800" fill="#141414">${{escapeHtml(props.center_label || "")}}</text>
          </svg>
          <div>${{legend}}</div>
        </div>
      </div>
    `;
  }}

  if (vtype === "bar_race") {{
    const bars = Array.isArray(props.bars) ? props.bars : [];
    const maxVal = Math.max(1, ...bars.map((b) => Number(b.value || 0)));
    const rows = bars.map((b, i) => {{
      const pct = clamp((Number(b.value || 0) / maxVal) * 100 * easeOutCubic(clamp((visProgress - i * 0.08) / 0.7, 0, 1)), 0, 100);
      const col = resolveAccent(b.color || (i === 0 ? "crimson" : "cobalt"));
      return `
        <div class="bar-row">
          <div class="bar-meta">
            <span>${{escapeHtml(b.label || "")}}</span>
            <span style="color:${{col}};">${{escapeHtml(b.display || b.value)}}</span>
          </div>
          <div class="bar-track">
            <div class="bar-fill" style="width:${{pct.toFixed(1)}}%;background:${{col}};"></div>
          </div>
        </div>
      `;
    }}).join("");
    return `
      <div class="card${{hlClass}}">
        <div class="eyebrow">${{escapeHtml(props.title || "COMPARISON")}}</div>
        <div style="margin-top:18px;">${{rows}}</div>
      </div>
    `;
  }}

  if (vtype === "stamp") {{
    const sScale = 0.6 + 0.4 * easeOutBack(clamp(visProgress / 0.35, 0, 1));
    const angle = Number(props.angle != null ? props.angle : -7);
    const col = resolveAccent(props.color || "crimson");
    return `
      <div style="text-align:center;transform:scale(${{sScale.toFixed(4)}}) rotate(${{angle}}deg);">
        <div class="stamp-badge" style="border-color:${{col}};color:${{col}};">${{escapeHtml(props.text || "VERIFIED")}}</div>
        ${{props.subtext ? `<div class="subtitle" style="margin-top:24px;">${{escapeHtml(props.subtext)}}</div>` : ""}}
      </div>
    `;
  }}

  if (vtype === "whiteboard_rule") {{
    const items = Array.isArray(props.items) ? props.items : [];
    const hlIdx = props.highlight_index != null ? Number(props.highlight_index) : -1;
    const stepsHtml = items.map((it, idx) => `
      <div class="wb-step${{(isHighlighted && (hlIdx < 0 || hlIdx === idx)) ? ' active' : ''}}">
        <span class="wb-num">${{idx + 1}}</span>
        <span>${{escapeHtml(it)}}</span>
      </div>
    `).join("");
    return `
      <div class="wb-board${{hlClass}}">
        <div class="wb-title">${{escapeHtml(props.title || "THE RULE")}}</div>
        ${{props.formula ? `<div class="wb-formula">${{escapeHtml(props.formula)}}</div>` : ""}}
        ${{stepsHtml}}
      </div>
    `;
  }}

  if (vtype === "vs_columns") {{
    const leftItems = (props.left_items || []).map((x) => `<div class="vs-item">${{escapeHtml(x)}}</div>`).join("");
    const rightItems = (props.right_items || []).map((x) => `<div class="vs-item">${{escapeHtml(x)}}</div>`).join("");
    return `
      <div class="vs-grid">
        <div class="vs-col">
          <div class="vs-pill" style="background:${{resolveAccent(props.left_accent || 'crimson')}};">${{escapeHtml(props.left_title || 'OPTION A')}}</div>
          ${{leftItems}}
        </div>
        <div class="vs-col${{isHighlighted ? ' highlighted' : ''}}">
          <div class="vs-pill" style="background:${{resolveAccent(props.right_accent || 'emerald')}};">${{escapeHtml(props.right_title || 'OPTION B')}}</div>
          ${{rightItems}}
        </div>
      </div>
    `;
  }}

  if (vtype === "icon_card") {{
    const accent = resolveAccent(props.accent || "cobalt");
    const iconMap = {{
      dollar: "$",
      clock: "⏱",
      warning: "!",
      chart: "↗",
      shield: "✓",
      brain: "★",
      card: "▭",
      check: "✓"
    }};
    const sym = iconMap[props.icon] || "★";
    return `
      <div class="card${{hlClass}}" style="display:flex;align-items:center;gap:40px;">
        <div style="width:140px;height:140px;border-radius:28px;background:${{accent}};color:#FFFFFF;display:flex;align-items:center;justify-content:center;font-size:74px;font-weight:900;flex-shrink:0;">
          ${{sym}}
        </div>
        <div>
          ${{props.badge ? `<div class="eyebrow" style="color:${{accent}};">${{escapeHtml(props.badge)}}</div>` : ""}}
          <div style="font-size:54px;font-weight:800;line-height:1.15;">${{escapeHtml(props.title || "")}}</div>
          ${{props.subtitle ? `<div class="subtitle">${{escapeHtml(props.subtitle)}}</div>` : ""}}
        </div>
      </div>
    `;
  }}

  return "";
}}

/* Capability 2: Camera Rig + Entry Transitions + Micro-Sync Cues */
function computeCameraTransform(camera, localT, beatDur) {{
  const p = clamp(localT / Math.max(0.25, beatDur), 0, 1);
  const e = easeInOutSine(p);
  if (camera === "zoom_in") {{
    const s = 1.0 + 0.09 * e;
    return `translate3d(0, 0, 0) scale(${{s.toFixed(4)}})`;
  }}
  if (camera === "zoom_out") {{
    const s = 1.09 - 0.09 * e;
    return `translate3d(0, 0, 0) scale(${{s.toFixed(4)}})`;
  }}
  if (camera === "pan_left") {{
    const tx = 42 - 84 * e;
    return `translate3d(${{tx.toFixed(2)}}px, 0, 0) scale(1.06)`;
  }}
  if (camera === "pan_right") {{
    const tx = -42 + 84 * e;
    return `translate3d(${{tx.toFixed(2)}}px, 0, 0) scale(1.06)`;
  }}
  if (camera === "screen_shake") {{
    if (localT < 0.45) {{
      const amp = Math.exp(-localT * 8.5) * 16.0;
      const dx = Math.sin(localT * 58.0) * amp;
      const dy = Math.cos(localT * 47.0) * (amp * 0.65);
      return `translate3d(${{dx.toFixed(2)}}px, ${{dy.toFixed(2)}}px, 0) scale(1.03)`;
    }}
    return "translate3d(0, 0, 0) scale(1.0)";
  }}
  return "translate3d(0, 0, 0) scale(1.0)";
}}

function computeTransitionStyle(transition, localT) {{
  if (transition === "cut" || localT >= 0.28) {{
    return {{ transform: "translate3d(0, 0, 0) scale(1)", opacity: 1 }};
  }}
  const p = easeOutCubic(clamp(localT / 0.28, 0, 1));
  if (transition === "slide_left") {{
    return {{ transform: `translate3d(${{((1 - p) * 140).toFixed(1)}}px, 0, 0)`, opacity: p }};
  }}
  if (transition === "slide_up") {{
    return {{ transform: `translate3d(0, ${{((1 - p) * 100).toFixed(1)}}px, 0)`, opacity: p }};
  }}
  if (transition === "pop") {{
    const s = 0.86 + 0.14 * easeOutBack(clamp(localT / 0.28, 0, 1));
    return {{ transform: `scale(${{s.toFixed(4)}})`, opacity: p }};
  }}
  return {{ transform: "translate3d(0, 0, 0) scale(1)", opacity: 1 }};
}}

window.renderAt = function(globalT) {{
  const t = Math.max(0, Number(globalT || 0));
  const beat = findBeatAt(t);
  if (!beat) return;

  const localT = Math.max(0, t - beat.start_s);
  const cues = beat.resolved_cues || [];

  // Resolve cue states at localT
  let activePose = beat.pose;
  let revealCue = null;
  let isHighlighted = false;
  let activeStampCue = null;

  for (const cue of cues) {{
    if (cue.action === "reveal_visual") {{
      revealCue = cue;
    }}
    if (localT >= cue.trigger_s) {{
      if (cue.action === "pose_change" && cue.value) activePose = String(cue.value);
      if (cue.action === "highlight") isHighlighted = true;
      if (cue.action === "stamp") activeStampCue = cue;
    }}
  }}

  // Visual reveal opacity/scale
  let visOpacity = 1;
  let visScale = 1;
  let visElapsed = localT;
  if (revealCue) {{
    if (localT < revealCue.trigger_s) {{
      visOpacity = 0;
      visScale = 0.94;
      visElapsed = 0;
    }} else {{
      const rp = easeOutCubic(clamp((localT - revealCue.trigger_s) / 0.24, 0, 1));
      visOpacity = rp;
      visScale = 0.94 + 0.06 * rp;
      visElapsed = localT - revealCue.trigger_s;
    }}
  }}

  const rig = document.getElementById("camera-rig");
  const stage = document.getElementById("stage");
  rig.style.transform = computeCameraTransform(beat.camera, localT, beat.duration_s);

  const tr = computeTransitionStyle(beat.transition, localT);
  stage.style.transform = tr.transform;
  stage.style.opacity = String(tr.opacity.toFixed(3));

  const calloutHtml = beat.callout
    ? `<div class="callout">${{escapeHtml(beat.callout)}}</div>`
    : "";

  const visualInner = (beat.cutaway_img && beat.layout !== "full_cutaway")
    ? renderCutawayHtml(beat, localT)
    : renderVisualHtml(beat, localT, visElapsed, isHighlighted);

  const visualWrapped = visualInner
    ? `<div class="visual-slot" style="opacity:${{visOpacity.toFixed(3)}};transform:scale(${{visScale.toFixed(4)}});">${{visualInner}}</div>`
    : "";

  let stampOverlayHtml = "";
  if (activeStampCue) {{
    const sp = easeOutBack(clamp((localT - activeStampCue.trigger_s) / 0.26, 0, 1));
    const stText = activeStampCue.value || "EXPOSED";
    stampOverlayHtml = `
      <div class="cue-stamp-overlay" style="transform:translate(-50%, -50%) scale(${{(0.55 + 0.45 * sp).toFixed(4)}}) rotate(-8deg);">
        <div class="stamp-badge">${{escapeHtml(stText)}}</div>
      </div>
    `;
  }}

  let bodyHtml = "";
  if (beat.layout === "split_explain") {{
    bodyHtml = `
      <div class="layout-split_explain">
        <div class="char-slot">${{renderCharacterHtml(beat, activePose, t, localT, 1.32)}}</div>
        ${{visualWrapped}}
      </div>
    `;
  }} else if (beat.layout === "center_focus") {{
    if (visualInner) {{
      bodyHtml = `
        <div class="layout-center_focus">
          <div style="width:78%;">${{visualWrapped}}</div>
          <div class="char-corner">${{renderCharacterHtml(beat, activePose, t, localT, 0.72)}}</div>
        </div>
      `;
    }} else {{
      bodyHtml = `
        <div class="layout-center_focus">
          <div class="char-slot">${{renderCharacterHtml(beat, activePose, t, localT, 1.50)}}</div>
        </div>
      `;
    }}
  }} else if (beat.layout === "vs_table") {{
    bodyHtml = `
      <div class="layout-vs_table">
        ${{visualWrapped}}
        <div class="char-corner">${{renderCharacterHtml(beat, activePose, t, localT, 0.65)}}</div>
      </div>
    `;
  }} else if (beat.layout === "dialogue_bubble") {{
    const bubbleText = beat.speech_bubble || beat.text;
    bodyHtml = `
      <div class="layout-dialogue_bubble">
        <div class="char-slot">${{renderCharacterHtml(beat, activePose, t, localT, 1.32)}}</div>
        <div style="display:flex;flex-direction:column;gap:24px;">
          <div class="bubble-box">${{escapeHtml(bubbleText)}}</div>
          ${{visualInner ? `<div style="transform:scale(0.86);transform-origin:left top;">${{visualWrapped}}</div>` : ""}}
        </div>
      </div>
    `;
  }} else if (beat.layout === "full_cutaway") {{
    bodyHtml = `
      <div class="layout-full_cutaway">
        ${{renderCutawayHtml(beat, localT)}}
      </div>
    `;
  }}

  stage.innerHTML = calloutHtml + bodyHtml + stampOverlayHtml;
}};

// Deterministic initial paint at t=0
window.renderAt(0);
</script>
</body>
</html>
"""


def _html_escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


# ---------------------------------------------------------------------------
# Capability 6: Audio Synthesis (Kokoro ONNX), SFX, BGM & -14 LUFS Mastering
# ---------------------------------------------------------------------------


def _run_ffmpeg(cmd: List[str], label: str) -> subprocess.CompletedProcess:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg failed ({label}): {proc.stderr.strip()}")
    return proc


def _wav_duration_s(wav_path: Path) -> float:
    with wave.open(str(wav_path), "rb") as wf:
        return wf.getnframes() / float(wf.getframerate())


def _write_silence_wav(path: Path, duration_s: float, sample_rate: int = 48000) -> None:
    n_frames = max(1, int(round(duration_s * sample_rate)))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00" * (n_frames * 4))


def _synthesize_beats_kokoro(
    episode: Dict[str, Any],
    work_dir: Path,
    sample_rate: int,
    kokoro_model: Optional[str],
    kokoro_voices: Optional[str],
) -> Tuple[Dict[str, Path], Dict[str, float]]:
    """
    Lazy-import kokoro_onnx + soundfile + numpy and synthesize every beat to 48kHz stereo WAV.
    """
    try:
        import numpy as np  # type: ignore
        import soundfile as sf  # type: ignore
        from kokoro_onnx import Kokoro  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "Full render requires Kaggle TTS dependencies (`kokoro_onnx`, `soundfile`, `numpy`). "
            "Use `--validate-only`, `--dry-run`, or `--export-html` in stdlib-only environments."
        ) from exc

    model_path = kokoro_model or os.environ.get("KOKORO_MODEL_PATH", "kokoro-v1.0.onnx")
    voices_path = kokoro_voices or os.environ.get("KOKORO_VOICES_PATH", "voices-v1.0.bin")
    kokoro = Kokoro(model_path, voices_path)

    wav_map: Dict[str, Path] = {}
    dur_map: Dict[str, float] = {}
    tts_dir = work_dir / "tts"
    tts_dir.mkdir(parents=True, exist_ok=True)

    for beat in episode["beats"]:
        bid = beat["id"]
        samples, sr = kokoro.create(
            beat["text"],
            voice=episode["voice"],
            speed=episode["speed"],
            lang="en-us",
        )
        raw_wav = tts_dir / f"{bid}_raw.wav"
        norm_wav = tts_dir / f"{bid}.wav"
        sf.write(str(raw_wav), np.asarray(samples, dtype=np.float32), sr)
        _run_ffmpeg(
            [
                "ffmpeg",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                str(raw_wav),
                "-ar",
                str(sample_rate),
                "-ac",
                "2",
                "-c:a",
                "pcm_s16le",
                str(norm_wav),
            ],
            f"resample {bid}",
        )
        wav_map[bid] = norm_wav
        dur_map[bid] = round(_wav_duration_s(norm_wav), 3)

    return wav_map, dur_map


def build_bgm_mute_expr(mute_segments: List[Tuple[float, float]]) -> str:
    """Build an FFmpeg volume expression that hard-mutes BGM during stop..resume windows."""
    if not mute_segments:
        return "1"
    terms = [f"between(t,{s:.3f},{e:.3f})" for (s, e) in mute_segments if e > s]
    if not terms:
        return "1"
    cond = "+".join(terms)
    return f"if(gt({cond},0),0,1)"


def master_audio_v2(
    timeline: Dict[str, Any],
    beat_wavs: Dict[str, Path],
    work_dir: Path,
    audio_specs: Dict[str, Any],
    base_dir: Path,
) -> Path:
    """
    Assemble voice track with 0.25s/1.0s pauses, mix procedural SFX at exact timestamps,
    mix ducked BGM with stop/resume hard-mute segments, and master to -14 LUFS (2-pass loudnorm).
    """
    master_cfg = audio_specs.get("ffmpeg_mastering", DEFAULT_AUDIO_SPECS["ffmpeg_mastering"])
    sr = int(master_cfg.get("sample_rate_hz", 48000))
    voice_chain = str(master_cfg.get("voice_chain", DEFAULT_AUDIO_SPECS["ffmpeg_mastering"]["voice_chain"]))
    target_lufs = float(master_cfg.get("target_lufs", -14))
    target_tp = float(master_cfg.get("target_tp_dbtp", -1.5))
    target_lra = float(master_cfg.get("target_lra", 11))

    # 1. Concatenate voice beats + silence pauses
    concat_list = work_dir / "voice_concat.txt"
    sil_normal = work_dir / "sil_normal.wav"
    sil_midroll = work_dir / "sil_midroll.wav"
    _write_silence_wav(sil_normal, NORMAL_PAUSE_S, sr)
    _write_silence_wav(sil_midroll, MIDROLL_PAUSE_S, sr)

    lines: List[str] = []
    for beat in timeline["beats"]:
        bid = beat["id"]
        lines.append(f"file '{beat_wavs[bid].resolve()}'")
        if beat["pause_s"] >= 0.02:
            if abs(beat["pause_s"] - MIDROLL_PAUSE_S) < 0.01:
                lines.append(f"file '{sil_midroll.resolve()}'")
            elif abs(beat["pause_s"] - NORMAL_PAUSE_S) < 0.01:
                lines.append(f"file '{sil_normal.resolve()}'")
            else:
                custom_sil = work_dir / f"sil_{bid}.wav"
                _write_silence_wav(custom_sil, beat["pause_s"], sr)
                lines.append(f"file '{custom_sil.resolve()}'")
    concat_list.write_text("\n".join(lines) + "\n", encoding="utf-8")

    total_dur = timeline["total_duration_s"]
    voice_raw = work_dir / "voice_raw.wav"
    _run_ffmpeg(
        [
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
            "-t",
            f"{total_dur:.3f}",
            "-af",
            voice_chain,
            "-ar",
            str(sr),
            "-ac",
            "2",
            "-c:a",
            "pcm_s16le",
            str(voice_raw),
        ],
        "voice concat & polish",
    )

    # 2. Generate procedural SFX + fallback BGM pack
    sfx_dir = work_dir / "sfx_pack"
    sfx_manifest = generate_sfx_pack.generate_sfx_pack(
        out_dir=sfx_dir,
        sample_rate=sr,
        bgm_duration=32.0,
        seed=42,
        use_ffmpeg=True,
    )
    sfx_files = sfx_manifest["files"]

    # 3. Resolve BGM track (user bgm_path -> procedural bgm_bed.wav fallback)
    bgm_src: Optional[Path] = None
    if timeline.get("bgm_path"):
        bgm_src = _resolve_asset_path(str(timeline["bgm_path"]), base_dir)
    if bgm_src is None and "bgm_bed.wav" in sfx_files:
        bgm_src = Path(sfx_files["bgm_bed.wav"]["path"])

    # 4. Build FFmpeg filter_complex for Voice + BGM (ducked + hard mute segments) + SFX
    inputs: List[str] = ["-i", str(voice_raw)]
    filter_parts: List[str] = ["[0:a]anull[v0]"]
    mix_labels: List[str] = ["[v0]"]
    next_idx = 1

    if bgm_src is not None and bgm_src.is_file():
        inputs += ["-stream_loop", "-1", "-i", str(bgm_src)]
        bgm_db = float(timeline.get("bgm_db", -24.0))
        mute_expr = build_bgm_mute_expr(timeline.get("bgm_mute_segments") or [])
        filter_parts.append(
            f"[{next_idx}:a]atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,"
            f"volume={bgm_db:.1f}dB,volume='{mute_expr}':eval=frame[bgm]"
        )
        mix_labels.append("[bgm]")
        next_idx += 1

    for ev_i, ev in enumerate(timeline.get("sfx_events") or []):
        sfx_name = ev["sfx"]
        fname = sfx_name if sfx_name.endswith(".wav") else f"{sfx_name}.wav"
        sfx_path = Path(sfx_files[fname]["path"]) if fname in sfx_files else Path(sfx_files["pop.wav"]["path"])
        delay_ms = max(0, int(round(float(ev["time_s"]) * 1000)))
        inputs += ["-i", str(sfx_path)]
        label = f"[sfx{ev_i}]"
        filter_parts.append(
            f"[{next_idx}:a]volume=-6dB,adelay={delay_ms}|{delay_ms},apad=whole_dur={total_dur:.3f}{label}"
        )
        mix_labels.append(label)
        next_idx += 1

    filter_parts.append(
        f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:dropout_transition=0:normalize=0[premix]"
    )

    premix_wav = work_dir / "premix.wav"
    _run_ffmpeg(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            *inputs,
            "-filter_complex",
            ";".join(filter_parts),
            "-map",
            "[premix]",
            "-t",
            f"{total_dur:.3f}",
            "-ar",
            str(sr),
            "-ac",
            "2",
            "-c:a",
            "pcm_s16le",
            str(premix_wav),
        ],
        "mix voice + bgm + sfx",
    )

    # 5. Two-pass linear loudnorm to -14 LUFS
    pass1 = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-i",
            str(premix_wav),
            "-af",
            f"loudnorm=I={target_lufs}:TP={target_tp}:LRA={target_lra}:print_format=json",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
    )
    measured = _parse_loudnorm_json(pass1.stderr)
    master_wav = work_dir / "master_audio.wav"
    if measured:
        ln_filter = (
            f"loudnorm=I={target_lufs}:TP={target_tp}:LRA={target_lra}:linear=true:"
            f"measured_I={measured['input_i']}:measured_TP={measured['input_tp']}:"
            f"measured_LRA={measured['input_lra']}:measured_thresh={measured['input_thresh']}:"
            f"offset={measured['target_offset']}"
        )
    else:
        ln_filter = f"loudnorm=I={target_lufs}:TP={target_tp}:LRA={target_lra}"

    _run_ffmpeg(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(premix_wav),
            "-af",
            ln_filter,
            "-ar",
            str(sr),
            "-ac",
            "2",
            "-c:a",
            "pcm_s16le",
            str(master_wav),
        ],
        "loudnorm pass 2 (-14 LUFS)",
    )
    return master_wav


def _parse_loudnorm_json(stderr_text: str) -> Optional[Dict[str, str]]:
    match = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", stderr_text, re.DOTALL)
    if not match:
        return None
    try:
        obj = json.loads(match.group(0))
        required = ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")
        if all(k in obj for k in required):
            return {k: str(obj[k]) for k in required}
    except json.JSONDecodeError:
        return None
    return None


# ---------------------------------------------------------------------------
# Full Video Render via Playwright + FFmpeg Pipe
# ---------------------------------------------------------------------------


def render_full_mp4(
    episode: Dict[str, Any],
    beats_path: Path,
    out_mp4: Path,
    sprites_dir: Path,
    tokens: Dict[str, Any],
    audio_specs: Dict[str, Any],
    preview_sec: Optional[float],
    encoder_pref: str,
    kokoro_model: Optional[str],
    kokoro_voices: Optional[str],
    whisper_model_name: str,
) -> Dict[str, Any]:
    """Execute the full Kaggle-ready render pipeline to MP4."""
    try:
        from playwright.sync_api import sync_playwright  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "Full render requires `playwright` (`pip install playwright && playwright install chromium`). "
            "Use `--validate-only`, `--dry-run`, or `--export-html` in stdlib-only environments."
        ) from exc

    hw = hardware_profile.detect_hardware_profile(preference=encoder_pref)
    encoder_args = hardware_profile.encoder_args_for_worker(hw, worker_slot=0)
    master_cfg = audio_specs.get("ffmpeg_mastering", DEFAULT_AUDIO_SPECS["ffmpeg_mastering"])
    sr = int(master_cfg.get("sample_rate_hz", 48000))
    audio_codec = str(master_cfg.get("output_codec", "aac"))
    audio_bitrate = str(master_cfg.get("output_bitrate", "192k"))

    base_dir = beats_path.parent
    with tempfile.TemporaryDirectory(prefix="sprite_v2_", dir=hw.work_dir_root) as tmp_str:
        work_dir = Path(tmp_str)

        # 1. Synthesize beats via Kokoro ONNX
        beat_wavs, beat_durs = _synthesize_beats_kokoro(
            episode, work_dir, sr, kokoro_model, kokoro_voices
        )

        # 2. Optional word-level alignment via faster_whisper
        beat_word_timings: Dict[str, List[Tuple[str, float, float]]] = {}
        needs_whisper = any(beat["cues"] for beat in episode["beats"])
        if needs_whisper:
            try:
                from faster_whisper import WhisperModel  # type: ignore

                device = "cuda" if hw.mode == "nvenc" else "cpu"
                compute_type = "float16" if device == "cuda" else "int8"
                wmodel = WhisperModel(whisper_model_name, device=device, compute_type=compute_type)
                for beat in episode["beats"]:
                    if beat["cues"]:
                        bid = beat["id"]
                        beat_word_timings[bid] = align_wav_with_whisper(beat_wavs[bid], wmodel)
            except ImportError:
                pass  # Graceful fallback to fallback_pct

        # 3. Build deterministic timeline (with --preview truncation if set)
        timeline = build_timeline(
            episode,
            beat_durations=beat_durs,
            beat_word_timings=beat_word_timings,
            preview_sec=preview_sec,
        )

        # 4. Master audio (-14 LUFS)
        master_wav = master_audio_v2(timeline, beat_wavs, work_dir, audio_specs, base_dir)

        # 5. Build self-contained HTML renderer
        sprite_bank = collect_sprite_bank(episode, sprites_dir)
        cutaway_bank = collect_cutaway_bank(episode, base_dir)
        html_doc = build_html_renderer(timeline, tokens, sprite_bank, cutaway_bank)
        html_path = work_dir / "stage.html"
        html_path.write_text(html_doc, encoding="utf-8")

        # 6. Capture frames via Playwright and pipe directly to FFmpeg
        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        fps = int(timeline["fps"])
        total_frames = int(timeline["total_frames"])

        ffmpeg_cmd = [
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
            "-",
            "-i",
            str(master_wav),
            *encoder_args,
            "-r",
            str(fps),
            "-c:a",
            audio_codec,
            "-b:a",
            audio_bitrate,
            "-movflags",
            "+faststart",
            "-shortest",
            str(out_mp4),
        ]

        ff_proc = subprocess.Popen(
            ffmpeg_cmd,
            stdin=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        assert ff_proc.stdin is not None

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1920, "height": 1080})
            page.goto(html_path.resolve().as_uri(), wait_until="load")
            for frame_idx in range(total_frames):
                t = frame_idx / float(fps)
                page.evaluate("window.renderAt", t)
                png_bytes = page.screenshot(type="png")
                ff_proc.stdin.write(png_bytes)
            browser.close()

        ff_proc.stdin.close()
        stderr_out = ff_proc.stderr.read().decode("utf-8", errors="replace") if ff_proc.stderr else ""
        rc = ff_proc.wait()
        if rc != 0:
            raise RuntimeError(f"FFmpeg video mux failed (rc={rc}): {stderr_out.strip()}")

        return {
            "status": "RENDERED",
            "out_mp4": str(out_mp4),
            "hardware": asdict(hw),
            "timeline": {
                "episode_id": timeline["episode_id"],
                "fps": fps,
                "total_duration_s": timeline["total_duration_s"],
                "total_frames": total_frames,
                "beats_rendered": len(timeline["beats"]),
                "sprites_embedded": len(sprite_bank),
                "cutaways_embedded": len(cutaway_bank),
            },
        }


# ---------------------------------------------------------------------------
# CLI Entry Point
# ---------------------------------------------------------------------------


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="render_sprite_v2.py",
        description=(
            "$0 Programmatic 2D Sprite/Vector Explainer Engine (beats_v2). "
            "Supports stdlib-only --validate-only, --dry-run, and --export-html modes, "
            "plus full Kaggle MP4 rendering with Kokoro ONNX, faster_whisper, Playwright, and FFmpeg."
        ),
    )
    parser.add_argument("beats_json", type=Path, help="Path to input beats_v2.json episode file.")
    parser.add_argument("--out", type=Path, default=None, help="Output MP4 path (required for full render).")
    parser.add_argument(
        "--preview",
        type=float,
        default=None,
        help="Truncate rendered timeline cleanly at N seconds (e.g. 30) without modifying input JSON.",
    )
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Validate beats_v2.json against schema/rules and exit without rendering.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate and compute deterministic timeline, cues, BGM mute intervals, and hardware profile without rendering.",
    )
    parser.add_argument(
        "--export-html",
        type=Path,
        default=None,
        help="Export standalone 1920x1080 HTML5/SVG renderer (with window.renderAt(t)) to this path.",
    )
    parser.add_argument(
        "--encoder",
        choices=("auto", "nvenc", "cpu"),
        default="auto",
        help="FFmpeg encoder preference passed to hardware_profile.py (default: auto).",
    )
    parser.add_argument(
        "--sprites-dir",
        type=Path,
        default=REPO_ROOT / "assets" / "sprites",
        help="Root directory for transparent 2D sprites (<character>/<pose>.png|.svg).",
    )
    parser.add_argument(
        "--tokens",
        type=Path,
        default=REPO_ROOT / "config" / "motion_tokens.json",
        help="Path to motion_tokens.json palette/typography config.",
    )
    parser.add_argument(
        "--audio-specs",
        type=Path,
        default=REPO_ROOT / "config" / "audio_specs.json",
        help="Path to audio_specs.json mastering defaults.",
    )
    parser.add_argument(
        "--kokoro-model",
        type=str,
        default=None,
        help="Optional path to kokoro-v1.0.onnx (defaults to KOKORO_MODEL_PATH env or kokoro-v1.0.onnx).",
    )
    parser.add_argument(
        "--kokoro-voices",
        type=str,
        default=None,
        help="Optional path to voices-v1.0.bin (defaults to KOKORO_VOICES_PATH env or voices-v1.0.bin).",
    )
    parser.add_argument(
        "--whisper-model",
        type=str,
        default="base.en",
        help="faster_whisper model size for word-level micro-sync (default: base.en).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON output.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)

    if args.preview is not None and args.preview <= 0:
        print("ERROR: --preview must be a positive number of seconds.", file=sys.stderr)
        return 2

    if not args.beats_json.is_file():
        print(f"ERROR: Input file not found: {args.beats_json}", file=sys.stderr)
        return 1

    try:
        raw_data = json.loads(args.beats_json.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"ERROR: Invalid JSON in {args.beats_json}: {exc}", file=sys.stderr)
        return 1

    base_dir = args.beats_json.resolve().parent
    vres = validate_beats_v2(raw_data, base_dir=base_dir)
    if not vres.ok:
        if args.json:
            print(json.dumps({"status": "FAIL", "errors": vres.errors, "warnings": vres.warnings}, indent=2))
        else:
            print(f"STATUS: FAIL ({len(vres.errors)} error(s))", file=sys.stderr)
            for err in vres.errors:
                print(f"  - ERROR: {err}", file=sys.stderr)
            for warn in vres.warnings:
                print(f"  - WARN: {warn}", file=sys.stderr)
        return 1

    episode = normalize_episode(raw_data)
    tokens = load_json_with_fallback(args.tokens, DEFAULT_MOTION_TOKENS)
    audio_specs = load_json_with_fallback(args.audio_specs, DEFAULT_AUDIO_SPECS)

    if args.validate_only:
        summary = {
            "status": "PASS",
            "episode_id": episode["episode_id"],
            "title": episode["title"],
            "beat_count": len(episode["beats"]),
            "errors": [],
            "warnings": vres.warnings,
        }
        if args.json:
            print(json.dumps(summary, indent=2))
        else:
            print(
                f"STATUS: PASS (0 errors, {len(vres.warnings)} warning(s)) | "
                f"episode={episode['episode_id']} | beats={len(episode['beats'])}"
            )
            for warn in vres.warnings:
                print(f"  - WARN: {warn}")
        return 0

    timeline = build_timeline(episode, preview_sec=args.preview)
    sprite_bank = collect_sprite_bank(episode, args.sprites_dir)
    cutaway_bank = collect_cutaway_bank(episode, base_dir)

    if args.export_html is not None:
        html_doc = build_html_renderer(timeline, tokens, sprite_bank, cutaway_bank)
        args.export_html.parent.mkdir(parents=True, exist_ok=True)
        args.export_html.write_text(html_doc, encoding="utf-8")
        if not args.dry_run and args.out is None:
            result = {
                "status": "EXPORTED_HTML",
                "html_path": str(args.export_html),
                "episode_id": timeline["episode_id"],
                "total_duration_s": timeline["total_duration_s"],
                "total_frames": timeline["total_frames"],
                "beats": len(timeline["beats"]),
                "sprites_embedded": len(sprite_bank),
                "cutaways_embedded": len(cutaway_bank),
            }
            if args.json:
                print(json.dumps(result, indent=2))
            else:
                print(
                    f"OK: Exported deterministic HTML renderer to {args.export_html} "
                    f"({timeline['total_duration_s']}s, {timeline['total_frames']} frames, "
                    f"{len(timeline['beats'])} beats, {len(sprite_bank)} sprite(s))"
                )
            return 0

    if args.dry_run:
        hw_info: Dict[str, Any]
        try:
            hw_info = asdict(hardware_profile.detect_hardware_profile(preference=args.encoder))
        except Exception as exc:
            hw_info = {"mode": "unavailable", "note": str(exc)}

        report = {
            "status": "DRY_RUN_PASS",
            "episode_id": timeline["episode_id"],
            "title": timeline["title"],
            "fps": timeline["fps"],
            "preview_sec": args.preview,
            "total_duration_s": timeline["total_duration_s"],
            "total_frames": timeline["total_frames"],
            "beats_count": len(timeline["beats"]),
            "sprites_embedded": sorted(sprite_bank.keys()),
            "cutaways_embedded": sorted(cutaway_bank.keys()),
            "bgm_mute_segments": timeline["bgm_mute_segments"],
            "sfx_events": timeline["sfx_events"],
            "hardware_profile": hw_info,
            "warnings": vres.warnings,
            "html_exported": str(args.export_html) if args.export_html else None,
        }
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            print(
                f"DRY-RUN PASS | episode={timeline['episode_id']} | "
                f"beats={len(timeline['beats'])} | dur={timeline['total_duration_s']}s "
                f"({timeline['total_frames']} frames @ {timeline['fps']}fps)"
            )
            print(
                f"  sprites={len(sprite_bank)} | cutaways={len(cutaway_bank)} | "
                f"sfx_events={len(timeline['sfx_events'])} | bgm_mute_segments={timeline['bgm_mute_segments']}"
            )
            print(f"  encoder={hw_info.get('encoder', 'n/a')} ({hw_info.get('mode', 'n/a')})")
            if args.export_html:
                print(f"  html_exported={args.export_html}")
        return 0

    if args.out is None:
        print(
            "ERROR: --out <out.mp4> is required for full rendering "
            "(or pass --validate-only / --dry-run / --export-html).",
            file=sys.stderr,
        )
        return 2

    try:
        render_summary = render_full_mp4(
            episode=episode,
            beats_path=args.beats_json,
            out_mp4=args.out,
            sprites_dir=args.sprites_dir,
            tokens=tokens,
            audio_specs=audio_specs,
            preview_sec=args.preview,
            encoder_pref=args.encoder,
            kokoro_model=args.kokoro_model,
            kokoro_voices=args.kokoro_voices,
            whisper_model_name=args.whisper_model,
        )
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(render_summary, indent=2))
    else:
        tmeta = render_summary["timeline"]
        print(
            f"OK: Rendered {render_summary['out_mp4']} "
            f"({tmeta['total_duration_s']}s, {tmeta['total_frames']} frames @ {tmeta['fps']}fps)"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
