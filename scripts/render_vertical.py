#!/usr/bin/env python3
"""
render_vertical.py — $0 3-Platform 9:16 Vertical Renderer (YT Shorts / IG Reels / FB Reels).

Reads episodes/<ep>/07_vertical_clips.json and extracts standalone 35–55s vertical clips
from a rendered 16:9 master video into watermark-free 1080x1920 MP4 files.

Enforces:
  - Watermark-free master lock (`watermark_free: true`)
  - 2026 Universal 9:16 Safe Box (`x: 65–888`, `y: 288–1248`) verified strictly
    BEFORE rendering for both clip metadata and all burned-in title banners / captions
  - All 3 framing modes: `center_crop`, `split_stack`, and `vertical_native`
  - Mute-first 0:00–0:03 visual banner (`mute_first_hook`) inside Safe Box
  - Broadcast loudness normalization (`loudnorm=I=-15:TP=-1.5:LRA=11`)
  - GPU NVENC auto-detect with seamless CPU `libx264` fallback
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import json
import shutil
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from hardware_profile import (  # noqa: E402
    detect_hardware_profile,
    encoder_args_for_worker,
)
from render_episode import (  # noqa: E402
    DEFAULT_FPS,
    DEFAULT_SAMPLE_RATE,
    detect_video_encoder,
    probe_duration,
    probe_media,
)

REPO_ROOT = SCRIPTS_DIR.parent
DEFAULT_SHORTS_SPECS_PATH = REPO_ROOT / "config" / "shorts_specs.json"


def load_shorts_specs(specs_path: Optional[Path] = None) -> dict:
    """Load config/shorts_specs.json with safe standalone defaults."""
    defaults = {
        "canvas": {"width": 1080, "height": 1920},
        "safe_zone": {
            "x_min": 65,
            "x_max": 888,
            "y_min": 288,
            "y_max": 1248,
            "unobstructed_center_x": 468,
            "hook_text_y_min": 350,
            "hook_text_y_max": 700,
            "subtitles_y_min": 900,
            "subtitles_y_max": 1248,
        },
        "audio": {
            "silence_trim_threshold_s": 0.45,
            "silence_noise_floor_db": -45,
            "min_trimmed_duration_s": 0.2,
        },
    }
    target = specs_path or DEFAULT_SHORTS_SPECS_PATH
    if target.is_file():
        try:
            with target.open("r", encoding="utf-8") as fh:
                loaded = json.load(fh)
            if isinstance(loaded, dict):
                for section in ("canvas", "safe_zone", "audio"):
                    if isinstance(loaded.get(section), dict):
                        defaults[section].update(loaded[section])
        except (OSError, json.JSONDecodeError):
            pass
    return defaults


SHORTS_SPECS = load_shorts_specs()

VERT_W = int(SHORTS_SPECS["canvas"]["width"])
VERT_H = int(SHORTS_SPECS["canvas"]["height"])

# 2026 Universal 9:16 Safe Box hard bounds (YT Shorts + TikTok + IG Reels + FB Unified Reels)
SAFE_X_MIN = int(SHORTS_SPECS["safe_zone"]["x_min"])
SAFE_X_MAX = int(SHORTS_SPECS["safe_zone"]["x_max"])
SAFE_Y_MIN = int(SHORTS_SPECS["safe_zone"]["y_min"])
SAFE_Y_MAX = int(SHORTS_SPECS["safe_zone"]["y_max"])
SAFE_CENTER_X = int(SHORTS_SPECS["safe_zone"]["unobstructed_center_x"])
HOOK_Y_MIN = int(SHORTS_SPECS["safe_zone"]["hook_text_y_min"])
HOOK_Y_MAX = int(SHORTS_SPECS["safe_zone"]["hook_text_y_max"])
SUBTITLE_Y_MIN = int(SHORTS_SPECS["safe_zone"]["subtitles_y_min"])
SUBTITLE_Y_MAX = int(SHORTS_SPECS["safe_zone"]["subtitles_y_max"])

SILENCE_THRESHOLD_S = float(SHORTS_SPECS["audio"]["silence_trim_threshold_s"])
SILENCE_NOISE_DB = float(SHORTS_SPECS["audio"]["silence_noise_floor_db"])
MIN_TRIMMED_DURATION_S = float(SHORTS_SPECS["audio"]["min_trimmed_duration_s"])

VALID_FRAMING_MODES = ("center_crop", "split_stack", "vertical_native")

FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    "/usr/share/fonts/truetype/ubuntu/Ubuntu-B.ttf",
    "/usr/share/fonts/opentype/noto/NotoSans-Bold.ttf",
)


def find_bold_font(override: Optional[Path] = None) -> Path:
    """Locate a crisp bold sans-serif TTF/OTF font for FFmpeg drawtext."""
    if override is not None:
        if not override.is_file():
            raise FileNotFoundError(f"Requested font not found: {override}")
        return override
    for cand in FONT_CANDIDATES:
        p = Path(cand)
        if p.is_file():
            return p
    # Fallback via fc-match if available
    if shutil.which("fc-match"):
        proc = subprocess.run(
            ["fc-match", "-f", "%{file}\n", "sans:bold"],
            capture_output=True,
            text=True,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            p = Path(proc.stdout.strip().splitlines()[0])
            if p.is_file():
                return p
    raise RuntimeError(
        "No bold sans-serif system font found for drawtext; pass --font /path/to/font.ttf."
    )


def validate_safe_box(safe_box: dict, clip_id: str) -> Dict[str, int]:
    """Strictly verify clip safe_box lies inside 2026 Universal Safe Box (x: 65–888, y: 288–1248)."""
    if not isinstance(safe_box, dict):
        raise ValueError(f"{clip_id}: missing or invalid safe_box object")
    required = ("x_min", "x_max", "y_min", "y_max")
    vals: Dict[str, int] = {}
    for key in required:
        if key not in safe_box or not isinstance(safe_box[key], (int, float)):
            raise ValueError(f"{clip_id}: safe_box missing numeric key '{key}'")
        vals[key] = int(round(safe_box[key]))

    if vals["x_min"] < SAFE_X_MIN:
        raise ValueError(f"{clip_id}: safe_box.x_min={vals['x_min']} breaches left margin (< {SAFE_X_MIN})")
    if vals["x_max"] > SAFE_X_MAX:
        raise ValueError(f"{clip_id}: safe_box.x_max={vals['x_max']} breaches right action rail (> {SAFE_X_MAX})")
    if vals["y_min"] < SAFE_Y_MIN:
        raise ValueError(f"{clip_id}: safe_box.y_min={vals['y_min']} breaches top chrome (< {SAFE_Y_MIN})")
    if vals["y_max"] > SAFE_Y_MAX:
        raise ValueError(f"{clip_id}: safe_box.y_max={vals['y_max']} breaches bottom UI bar (> {SAFE_Y_MAX})")
    if vals["x_min"] >= vals["x_max"] or vals["y_min"] >= vals["y_max"]:
        raise ValueError(f"{clip_id}: degenerate safe_box bounds {vals}")
    return vals


def compute_banner_geometry(
    text: str,
    safe_box: Dict[str, int],
    clip_id: str,
    y_min_override: Optional[int] = None,
) -> Tuple[str, int, int, int, Dict[str, int]]:
    """
    Wrap mute-first hook banner and compute exact drawtext coordinates guaranteed to sit
    strictly inside safe_box (x: 65–888, y: 288–1248). Raises ValueError on overflow.
    """
    clean = " ".join(text.strip().split())
    if not clean:
        return "", 48, safe_box["x_min"] + 16, safe_box["y_min"] + 16, {
            "x_min": safe_box["x_min"] + 16,
            "x_max": safe_box["x_min"] + 16,
            "y_min": safe_box["y_min"] + 16,
            "y_max": safe_box["y_min"] + 16,
        }

    box_pad = 14
    margin_x = 16
    margin_y = 18
    max_content_w = (safe_box["x_max"] - safe_box["x_min"]) - 2 * (margin_x + box_pad)
    if max_content_w < 120:
        raise ValueError(f"{clip_id}: safe_box width too narrow for banner ({max_content_w}px)")

    # Pick largest clean font size in [52..36] that wraps within <= 2 lines inside safe_box width
    chosen_size = 44
    chosen_lines: List[str] = [clean]
    for size in (52, 48, 44, 40, 36):
        # Conservative average bold uppercase glyph width ~0.64 * font_size
        chars_per_line = max(8, int(max_content_w / (size * 0.64)))
        wrapped = textwrap.wrap(clean, width=chars_per_line, break_long_words=True)
        if len(wrapped) <= 2:
            chosen_size = size
            chosen_lines = wrapped
            break
    else:
        chosen_size = 36
        chars_per_line = max(8, int(max_content_w / (chosen_size * 0.64)))
        chosen_lines = textwrap.wrap(clean, width=chars_per_line, break_long_words=True)[:3]

    longest_chars = max(len(line) for line in chosen_lines)
    est_text_w = int(round(longest_chars * chosen_size * 0.62))
    est_text_h = int(round(len(chosen_lines) * chosen_size * 1.25))

    # Center horizontally inside safe_box, anchored near top of safe_box (or y_min_override)
    safe_center_x = (safe_box["x_min"] + safe_box["x_max"]) // 2
    draw_x = max(
        safe_box["x_min"] + margin_x + box_pad,
        safe_center_x - est_text_w // 2,
    )
    draw_y = safe_box["y_min"] + margin_y + box_pad
    if y_min_override is not None:
        draw_y = max(draw_y, y_min_override + box_pad)

    bbox = {
        "x_min": draw_x - box_pad,
        "x_max": draw_x + est_text_w + box_pad,
        "y_min": draw_y - box_pad,
        "y_max": draw_y + est_text_h + box_pad,
    }

    # Hard geometry assertion against 2026 Universal Safe Box BEFORE rendering
    if (
        bbox["x_min"] < safe_box["x_min"]
        or bbox["x_max"] > safe_box["x_max"]
        or bbox["y_min"] < safe_box["y_min"]
        or bbox["y_max"] > safe_box["y_max"]
    ):
        raise ValueError(
            f"{clip_id}: banner bounding box {bbox} exceeds safe_box {safe_box}"
        )

    return "\n".join(chosen_lines), chosen_size, draw_x, draw_y, bbox


def load_clips_manifest(episode_or_json: Path) -> Tuple[Path, dict]:
    """Resolve 07_vertical_clips.json from either an episode directory or direct file path."""
    json_path = (
        episode_or_json / "07_vertical_clips.json"
        if episode_or_json.is_dir()
        else episode_or_json
    )
    if not json_path.is_file():
        raise FileNotFoundError(f"Vertical clips manifest not found: {json_path}")
    with json_path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict) or not isinstance(data.get("clips"), list):
        raise ValueError(f"Invalid 07_vertical_clips.json structure in {json_path}")
    return json_path, data


def validate_clip_contract(
    clip: dict,
    master_duration_s: float,
    test_mode: bool = False,
) -> dict:
    """Validate all 3-platform invariants for a single clip before launching FFmpeg."""
    clip_id = str(clip.get("clip_id") or "").strip()
    if not clip_id:
        raise ValueError("Clip entry missing clip_id")

    if clip.get("watermark_free") is not True:
        raise ValueError(f"{clip_id}: watermark_free must be strictly true")

    framing_mode = str(clip.get("framing_mode") or "").strip()
    if framing_mode not in VALID_FRAMING_MODES:
        raise ValueError(
            f"{clip_id}: invalid framing_mode '{framing_mode}' (expected one of {VALID_FRAMING_MODES})"
        )

    start_s = float(clip.get("start_s", -1))
    end_s = float(clip.get("end_s", -1))
    duration_s = float(clip.get("duration_s", end_s - start_s))
    if start_s < 0.0 or end_s <= start_s:
        raise ValueError(f"{clip_id}: invalid time window start_s={start_s}, end_s={end_s}")
    if abs((end_s - start_s) - duration_s) > 1.0:
        raise ValueError(
            f"{clip_id}: duration_s={duration_s} disagrees with end_s - start_s ({end_s - start_s})"
        )

    if test_mode:
        if duration_s < 1.0:
            raise ValueError(f"{clip_id}: test-mode clip duration must be >= 1.0s (got {duration_s}s)")
    else:
        if not (35.0 <= duration_s <= 55.0):
            raise ValueError(
                f"{clip_id}: duration_s={duration_s} outside strict 35–55s window "
                "(pass --test-mode for short smoke tests)"
            )

    if end_s > master_duration_s + 0.25:
        raise ValueError(
            f"{clip_id}: end_s={end_s}s exceeds master video duration ({master_duration_s:.2f}s)"
        )

    safe_box = validate_safe_box(clip.get("safe_box"), clip_id)
    hook_text = str(clip.get("mute_first_hook") or "").strip()
    wrapped_text, font_size, draw_x, draw_y, banner_bbox = compute_banner_geometry(
        hook_text, safe_box, clip_id
    )

    return {
        "clip_id": clip_id,
        "start_s": start_s,
        "end_s": min(end_s, master_duration_s),
        "duration_s": round(min(end_s, master_duration_s) - start_s, 3),
        "framing_mode": framing_mode,
        "safe_box": safe_box,
        "hook_text": hook_text,
        "wrapped_hook": wrapped_text,
        "font_size": font_size,
        "draw_x": draw_x,
        "draw_y": draw_y,
        "banner_bbox": banner_bbox,
        "watermark_free": True,
    }


def _escape_ffmpeg_path(path: Path) -> str:
    """Escape path for FFmpeg filtergraph single-quoted option value."""
    return path.as_posix().replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def render_single_clip(
    spec: dict,
    master_video: Path,
    out_mp4: Path,
    font_path: Path,
    encoder_args: List[str],
    native_dir: Optional[Path] = None,
    fps: int = DEFAULT_FPS,
    banner_hold_s: float = 3.0,
) -> dict:
    """Extract and render a single 1080x1920 clip with Safe Box framing & mute-first banner."""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    clip_id = spec["clip_id"]
    start_s = spec["start_s"]
    dur_s = spec["duration_s"]
    mode = spec["framing_mode"]
    safe_box = spec["safe_box"]

    native_file: Optional[Path] = None
    if mode == "vertical_native" and native_dir is not None:
        for ext in (".mp4", ".mov"):
            cand = native_dir / f"{clip_id}{ext}"
            if cand.is_file():
                native_file = cand
                break

    with tempfile.TemporaryDirectory(prefix=f"vert_{clip_id}_") as tmp_str:
        tmp_dir = Path(tmp_str)
        banner_file = tmp_dir / "banner.txt"
        banner_file.write_text(spec["wrapped_hook"], encoding="utf-8")

        cmd: List[str] = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
        cmd += ["-ss", f"{start_s:.3f}", "-t", f"{dur_s:.3f}", "-i", str(master_video)]
        if native_file is not None:
            cmd += ["-t", f"{dur_s:.3f}", "-i", str(native_file)]

        fg: List[str] = []

        if mode == "center_crop":
            fg.append(
                f"[0:v]scale=-2:{VERT_H}:force_original_aspect_ratio=increase,"
                f"crop={VERT_W}:{VERT_H}:(iw-{VERT_W})/2:0,fps={fps},setsar=1[v_framed]"
            )
        elif mode == "split_stack":
            # Two crisp panels stacked strictly inside 2026 Safe Box (x: 65–888, y: 288–1248)
            safe_w = safe_box["x_max"] - safe_box["x_min"]
            safe_h = safe_box["y_max"] - safe_box["y_min"]
            panel_w = int((safe_w - 6) // 2) * 2
            gap_y = 14
            panel_h = int(((safe_h - gap_y - 12) // 2) // 2) * 2
            panel_x = safe_box["x_min"] + (safe_w - panel_w) // 2
            top_y = safe_box["y_min"] + 6
            bot_y = top_y + panel_h + gap_y

            # Hard Safe Box check on stacked panels
            assert panel_x >= safe_box["x_min"] and (panel_x + panel_w) <= safe_box["x_max"]
            assert top_y >= safe_box["y_min"] and (bot_y + panel_h) <= safe_box["y_max"]

            fg.append("[0:v]split=3[bg_src][top_src][bot_src]")
            fg.append(
                f"[bg_src]scale={VERT_W}:{VERT_H}:force_original_aspect_ratio=increase,"
                f"crop={VERT_W}:{VERT_H},boxblur=24:4,eq=brightness=-0.32:saturation=0.55[bg]"
            )
            fg.append(
                f"[top_src]crop=iw*0.58:ih:0:0,"
                f"scale={panel_w}:{panel_h}:force_original_aspect_ratio=increase,"
                f"crop={panel_w}:{panel_h}[p_top]"
            )
            fg.append(
                f"[bot_src]crop=iw*0.58:ih:iw*0.42:0,"
                f"scale={panel_w}:{panel_h}:force_original_aspect_ratio=increase,"
                f"crop={panel_w}:{panel_h}[p_bot]"
            )
            fg.append(f"[bg][p_top]overlay={panel_x}:{top_y}[st1]")
            fg.append(f"[st1][p_bot]overlay={panel_x}:{bot_y},fps={fps},setsar=1[v_framed]")
        else:
            # vertical_native: use native 9:16 asset if supplied, else full uncropped 16:9 inside Safe Box
            if native_file is not None:
                fg.append(
                    f"[1:v]scale={VERT_W}:{VERT_H}:force_original_aspect_ratio=decrease,"
                    f"pad={VERT_W}:{VERT_H}:(ow-iw)/2:(oh-ih)/2:color=#12161F,fps={fps},setsar=1[v_framed]"
                )
            else:
                safe_w = safe_box["x_max"] - safe_box["x_min"]
                safe_h = safe_box["y_max"] - safe_box["y_min"]
                box_w = int((safe_w - 6) // 2) * 2
                box_h = int(round(box_w * 9.0 / 16.0) // 2) * 2
                box_x = safe_box["x_min"] + (safe_w - box_w) // 2
                box_y = safe_box["y_min"] + (safe_h - box_h) // 2
                fg.append("[0:v]split=2[bg_src][fg_src]")
                fg.append(
                    f"[bg_src]scale={VERT_W}:{VERT_H}:force_original_aspect_ratio=increase,"
                    f"crop={VERT_W}:{VERT_H},boxblur=24:4,eq=brightness=-0.32:saturation=0.55[bg]"
                )
                fg.append(
                    f"[fg_src]scale={box_w}:{box_h}:force_original_aspect_ratio=decrease,"
                    f"pad={box_w}:{box_h}:(ow-iw)/2:(oh-ih)/2:color=#12161F[fg_box]"
                )
                fg.append(f"[bg][fg_box]overlay={box_x}:{box_y},fps={fps},setsar=1[v_framed]")

        # Mute-first visual banner (0:00–0:03) burned strictly inside 2026 Safe Box
        if spec["wrapped_hook"]:
            hold_end = min(banner_hold_s, max(0.5, dur_s))
            font_esc = _escape_ffmpeg_path(font_path)
            text_esc = _escape_ffmpeg_path(banner_file)
            fg.append(
                f"[v_framed]drawtext="
                f"fontfile='{font_esc}':"
                f"textfile='{text_esc}':"
                f"expansion=none:"
                f"fontcolor=white:"
                f"fontsize={spec['font_size']}:"
                f"borderw=5:bordercolor=black:"
                f"box=1:boxcolor=black@0.72:boxborderw=14:"
                f"x={spec['draw_x']}:y={spec['draw_y']}:"
                f"enable='lte(t,{hold_end:.2f})'[v_out]"
            )
            v_map = "[v_out]"
        else:
            v_map = "[v_framed]"

        # Clean stereo audio mastering with tiny click-free boundary fades + loudnorm
        fade_out_st = max(0.0, dur_s - 0.04)
        fg.append(
            f"[0:a]aresample={DEFAULT_SAMPLE_RATE},aformat=sample_fmts=fltp:channel_layouts=stereo,"
            f"afade=t=in:st=0:d=0.02,afade=t=out:st={fade_out_st:.3f}:d=0.03,"
            "loudnorm=I=-15:TP=-1.5:LRA=11[a_out]"
        )

        cmd += [
            "-filter_complex",
            ";".join(fg),
            "-map",
            v_map,
            "-map",
            "[a_out]",
            "-t",
            f"{dur_s:.3f}",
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
            raise RuntimeError(f"FFmpeg vertical render failed for {clip_id}:\n{proc.stderr.strip()}")

    # Post-render ffprobe verification
    info = probe_media(out_mp4)
    v_streams = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
    a_streams = [s for s in info.get("streams", []) if s.get("codec_type") == "audio"]
    if not v_streams or not a_streams:
        raise RuntimeError(f"{clip_id}: rendered output missing video or audio stream")
    w = int(v_streams[0].get("width", 0))
    h = int(v_streams[0].get("height", 0))
    if (w, h) != (VERT_W, VERT_H):
        raise RuntimeError(f"{clip_id}: expected {VERT_W}x{VERT_H}, got {w}x{h}")

    return {
        "clip_id": clip_id,
        "out": str(out_mp4),
        "framing_mode": mode,
        "resolution": f"{w}x{h}",
        "duration_s": round(probe_duration(out_mp4), 3),
        "safe_box": safe_box,
        "banner_bbox": spec["banner_bbox"],
        "watermark_free": True,
    }


def trim_scene_silence(
    input_audio: Path,
    output_audio: Path,
    threshold_s: float = SILENCE_THRESHOLD_S,
    noise_db: float = SILENCE_NOISE_DB,
    min_duration_s: float = MIN_TRIMMED_DURATION_S,
) -> Tuple[Path, float, bool]:
    """
    TTS-agnostic (Kokoro-82M / edge-tts) per-scene silence trimming (> 0.45s at -45dB)
    executed strictly BEFORE ffprobe duration measurement.
    Falls back to untrimmed input_audio if FFmpeg fails or trimmed duration < 0.2s.
    Returns (effective_audio_path, ffprobe_duration_s, was_trimmed).
    """
    if not input_audio.is_file():
        raise FileNotFoundError(f"Scene audio not found: {input_audio}")

    output_audio.parent.mkdir(parents=True, exist_ok=True)
    af_filter = (
        f"silenceremove=start_periods=1:start_duration=0.1:start_threshold={noise_db}dB:"
        f"stop_periods=-1:stop_duration={threshold_s}:stop_threshold={noise_db}dB"
    )
    cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(input_audio),
        "-af",
        af_filter,
        "-ar",
        str(DEFAULT_SAMPLE_RATE),
        str(output_audio),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode == 0 and output_audio.is_file():
        try:
            trimmed_dur = probe_duration(output_audio)
            if trimmed_dur >= min_duration_s:
                return output_audio, trimmed_dur, True
        except Exception:
            pass

    fallback_dur = probe_duration(input_audio)
    return input_audio, fallback_dur, False


def _find_scene_asset(directory: Optional[Path], scene_num: str, exts: Tuple[str, ...]) -> Optional[Path]:
    if directory is None or not directory.is_dir():
        return None
    candidates = [f"scene_{scene_num}"]
    if scene_num.isdigit():
        candidates.insert(0, f"scene_{int(scene_num):02d}")
    for stem in candidates:
        for ext in exts:
            cand = directory / f"{stem}{ext}"
            if cand.is_file():
                return cand
    return None


def render_native_short(
    short_dir: Path,
    out_dir: Path,
    font_path: Path,
    encoder_args: List[str],
    fps: int = DEFAULT_FPS,
    audio_dir: Optional[Path] = None,
    scenes_dir: Optional[Path] = None,
) -> dict:
    """
    Assemble a native 1080x1920 Short from shorts/shXX_<slug>/ (short_meta.json + 04_scenes.csv),
    trimming per-scene TTS silences (> 0.45s) strictly BEFORE ffprobe duration measurement,
    placing Frame-1 hook text at y >= 350 (350-700) and subtitles inside y: 900-1248.
    """
    meta_path = short_dir / "short_meta.json"
    scenes_csv = short_dir / "04_scenes.csv"
    if not meta_path.is_file():
        raise FileNotFoundError(f"Missing short_meta.json in {short_dir}")
    if not scenes_csv.is_file():
        raise FileNotFoundError(f"Missing 04_scenes.csv in {short_dir}")

    with meta_path.open("r", encoding="utf-8") as fh:
        meta = json.load(fh)

    safe_box = validate_safe_box(
        meta.get("safe_box")
        or {
            "x_min": SAFE_X_MIN,
            "x_max": SAFE_X_MAX,
            "y_min": SAFE_Y_MIN,
            "y_max": SAFE_Y_MAX,
        },
        short_dir.name,
    )

    hook_text = str(meta.get("frame1_hook_text") or "").strip()
    wrapped_hook, hook_size, hook_x, hook_y, hook_bbox = compute_banner_geometry(
        hook_text,
        safe_box,
        short_dir.name,
        y_min_override=HOOK_Y_MIN,
    )

    eff_audio_dir = audio_dir or (short_dir / "audio")
    eff_scenes_dir = scenes_dir or (short_dir / "scenes")

    with scenes_csv.open("r", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        raise ValueError(f"04_scenes.csv in {short_dir} has 0 rows")

    out_dir.mkdir(parents=True, exist_ok=True)
    out_mp4 = out_dir / f"{short_dir.name}_vertical.mp4"
    font_esc = _escape_ffmpeg_path(font_path)

    with tempfile.TemporaryDirectory(prefix=f"short_{short_dir.name}_") as tmp_str:
        tmp_dir = Path(tmp_str)
        scene_mp4s: List[Path] = []
        scene_reports: List[dict] = []

        for idx, row in enumerate(rows, start=1):
            sc_num = (row.get("global_scene_number") or str(idx)).strip()
            aud_src = _find_scene_asset(eff_audio_dir, sc_num, (".wav", ".mp3", ".m4a", ".aac"))
            if aud_src is None:
                raise FileNotFoundError(
                    f"Scene {sc_num}: missing audio in {eff_audio_dir} (expected scene_{sc_num}.wav/mp3/m4a)"
                )

            trimmed_path = tmp_dir / f"trimmed_{idx:03d}.wav"
            eff_audio, dur_s, was_trimmed = trim_scene_silence(aud_src, trimmed_path)

            vis_src = _find_scene_asset(eff_scenes_dir, sc_num, (".mp4", ".mov", ".png", ".jpg", ".jpeg"))
            sc_out = tmp_dir / f"scene_{idx:03d}.mp4"

            cmd: List[str] = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
            if vis_src is not None and vis_src.suffix.lower() in (".mp4", ".mov"):
                cmd += ["-stream_loop", "-1", "-t", f"{dur_s:.3f}", "-i", str(vis_src)]
            elif vis_src is not None:
                cmd += ["-loop", "1", "-t", f"{dur_s:.3f}", "-i", str(vis_src)]
            else:
                cmd += ["-f", "lavfi", "-t", f"{dur_s:.3f}", "-i", f"color=c=#12161F:s={VERT_W}x{VERT_H}:r={fps}"]

            cmd += ["-i", str(eff_audio)]

            vf_parts = [
                f"scale={VERT_W}:{VERT_H}:force_original_aspect_ratio=decrease,"
                f"pad={VERT_W}:{VERT_H}:(ow-iw)/2:(oh-ih)/2:color=#12161F,fps={fps},setsar=1"
            ]

            if idx == 1 and wrapped_hook:
                hook_file = tmp_dir / "hook.txt"
                hook_file.write_text(wrapped_hook, encoding="utf-8")
                hook_esc = _escape_ffmpeg_path(hook_file)
                vf_parts.append(
                    f"drawtext=fontfile='{font_esc}':textfile='{hook_esc}':expansion=none:"
                    f"fontcolor=white:fontsize={hook_size}:borderw=5:bordercolor=black:"
                    f"box=1:boxcolor=black@0.72:boxborderw=14:x={hook_x}:y={hook_y}"
                )

            sub_text = (row.get("subtitle_text") or row.get("narration_part") or "").strip()
            if sub_text:
                sub_wrapped = "\n".join(textwrap.wrap(" ".join(sub_text.split()), width=22)[:2])
                sub_file = tmp_dir / f"sub_{idx:03d}.txt"
                sub_file.write_text(sub_wrapped, encoding="utf-8")
                sub_esc = _escape_ffmpeg_path(sub_file)
                sub_y = max(SUBTITLE_Y_MIN, min(SUBTITLE_Y_MAX - 120, 1020))
                vf_parts.append(
                    f"drawtext=fontfile='{font_esc}':textfile='{sub_esc}':expansion=none:"
                    f"fontcolor=white:fontsize=42:borderw=4:bordercolor=black:"
                    f"box=1:boxcolor=black@0.65:boxborderw=10:x={SAFE_CENTER_X}-(text_w/2):y={sub_y}"
                )

            cmd += [
                "-vf",
                ",".join(vf_parts),
                "-t",
                f"{dur_s:.3f}",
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
                str(sc_out),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode != 0:
                raise RuntimeError(f"FFmpeg scene {sc_num} failed:\n{proc.stderr.strip()}")
            scene_mp4s.append(sc_out)
            scene_reports.append(
                {
                    "scene": sc_num,
                    "duration_s": round(dur_s, 3),
                    "silence_trimmed": was_trimmed,
                }
            )

        concat_list = tmp_dir / "concat.txt"
        concat_list.write_text(
            "\n".join(f"file '{p.as_posix()}'" for p in scene_mp4s),
            encoding="utf-8",
        )
        concat_cmd = [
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
            "-movflags",
            "+faststart",
            str(out_mp4),
        ]
        proc = subprocess.run(concat_cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"FFmpeg concat failed for {short_dir.name}:\n{proc.stderr.strip()}")

    return {
        "short_id": short_dir.name,
        "out": str(out_mp4),
        "resolution": f"{VERT_W}x{VERT_H}",
        "duration_s": round(probe_duration(out_mp4), 3),
        "safe_box": safe_box,
        "hook_bbox": hook_bbox,
        "scenes": scene_reports,
        "watermark_free": True,
    }


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="render_vertical.py",
        description=(
            "Render watermark-free 1080x1920 (9:16) vertical videos: either extract clips "
            "from a 16:9 master video (--episode + --master-video) or assemble a native Short "
            "(--short shorts/shXX_<slug>) with pre-ffprobe per-scene silence trimming. "
            "Enforces the 2026 Universal Safe Box (x: 65–888, y: 288–1248)."
        ),
    )
    parser.add_argument(
        "--episode",
        type=Path,
        default=None,
        help="Path to episode directory containing 07_vertical_clips.json, or direct path to the JSON file.",
    )
    parser.add_argument(
        "--master-video",
        type=Path,
        default=None,
        help="Path to rendered 16:9 master .mp4 video (required with --episode).",
    )
    parser.add_argument(
        "--short",
        type=Path,
        default=None,
        help="Path to standalone native Short directory (e.g. shorts/sh01_example).",
    )
    parser.add_argument(
        "--audio-dir",
        type=Path,
        default=None,
        help="Optional per-scene audio directory for --short mode (defaults to <short>/audio).",
    )
    parser.add_argument(
        "--scenes-dir",
        type=Path,
        default=None,
        help="Optional per-scene visual directory for --short mode (defaults to <short>/scenes).",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        required=True,
        help="Output directory where 1080x1920 .mp4 vertical videos will be written.",
    )
    parser.add_argument(
        "--clip-id",
        type=str,
        default=None,
        help="Optional specific clip_id to render (defaults to all clips in 07_vertical_clips.json).",
    )
    parser.add_argument(
        "--native-dir",
        type=Path,
        default=None,
        help="Optional directory with native 9:16 assets (<clip_id>.mp4) for vertical_native clips.",
    )
    parser.add_argument(
        "--encoder",
        choices=("auto", "nvenc", "cpu"),
        default="auto",
        help="Video encoder: auto probes h264_nvenc and falls back to libx264 CPU (default: auto).",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=0,
        help="Parallel vertical clip workers (0 = auto from hardware profile).",
    )
    parser.add_argument(
        "--font",
        type=Path,
        default=None,
        help="Optional path to bold sans-serif TTF/OTF font for mute-first banners.",
    )
    parser.add_argument(
        "--fps",
        type=int,
        default=DEFAULT_FPS,
        help=f"Output frame rate (default: {DEFAULT_FPS}).",
    )
    parser.add_argument(
        "--test-mode",
        action="store_true",
        help="Allow synthetic test clips shorter than 35s while keeping Safe Box & watermark checks strict.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON summary to stdout.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    try:
        profile = detect_hardware_profile(preference=args.encoder, workers_override=args.workers)
        encoder_name = profile.encoder
        font_path = find_bold_font(args.font)

        if args.short is not None:
            worker_args = encoder_args_for_worker(profile, 0)
            result = render_native_short(
                short_dir=args.short,
                out_dir=args.out_dir,
                font_path=font_path,
                encoder_args=worker_args,
                fps=args.fps,
                audio_dir=args.audio_dir,
                scenes_dir=args.scenes_dir,
            )
            if args.json:
                print(json.dumps(result, indent=2))
            else:
                print(
                    f"OK: Rendered native Short {result['short_id']} {result['resolution']} "
                    f"{result['duration_s']}s -> {result['out']}"
                )
            return 0

        if args.episode is None or args.master_video is None:
            raise ValueError("Provide either --short <short_dir> OR both --episode and --master-video")

        if not args.master_video.is_file():
            raise FileNotFoundError(f"Master video not found: {args.master_video}")

        json_path, manifest = load_clips_manifest(args.episode)
        canvas = str(manifest.get("canvas") or "").strip()
        if canvas != f"{VERT_W}x{VERT_H}":
            raise ValueError(f"{json_path}: canvas must be '{VERT_W}x{VERT_H}' (got '{canvas}')")

        master_dur = probe_duration(args.master_video)

        clips = manifest["clips"]
        if args.clip_id:
            clips = [c for c in clips if c.get("clip_id") == args.clip_id]
            if not clips:
                raise ValueError(f"clip_id '{args.clip_id}' not found in {json_path}")

        # Validate ALL selected clips before rendering any clip (fail fast)
        validated_specs = [
            validate_clip_contract(clip, master_dur, test_mode=args.test_mode)
            for clip in clips
        ]

        episode_id = str(manifest.get("episode_id") or json_path.parent.name).strip()
        worker_count = min(max(1, profile.max_workers), max(1, len(validated_specs)))

        def _render_job(job: Tuple[int, dict]) -> dict:
            slot, spec = job
            out_file = args.out_dir / f"{episode_id}_{spec['clip_id']}_{spec['framing_mode']}.mp4"
            worker_args = encoder_args_for_worker(profile, slot)
            return render_single_clip(
                spec=spec,
                master_video=args.master_video,
                out_mp4=out_file,
                font_path=font_path,
                encoder_args=worker_args,
                native_dir=args.native_dir,
                fps=args.fps,
            )

        if worker_count > 1:
            with ThreadPoolExecutor(max_workers=worker_count) as pool:
                results = list(pool.map(_render_job, enumerate(validated_specs)))
        else:
            results = [_render_job(job) for job in enumerate(validated_specs)]

        summary = {
            "manifest": str(json_path),
            "master_video": str(args.master_video),
            "encoder": encoder_name,
            "gpu_count": profile.gpu_count,
            "workers": worker_count,
            "font": str(font_path),
            "clips_rendered": len(results),
            "clips": results,
        }

        if args.json:
            print(json.dumps(summary, indent=2))
        else:
            print(
                f"OK: Rendered {len(results)} watermark-free 1080x1920 clip(s) "
                f"(encoder={encoder_name}, gpus={profile.gpu_count}, workers={worker_count})"
            )
            for r in results:
                print(
                    f"  - {r['clip_id']} [{r['framing_mode']}] {r['resolution']} "
                    f"{r['duration_s']}s | safe_box={r['safe_box']} -> {r['out']}"
                )
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
