"""OpenCV subpixel Type B Ken Burns compositor, thumbnail post-polish, and activity telemetry."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from scripts.core.contracts import ChannelConfig


def _require_cv2() -> Any:
    """Lazy-import OpenCV so pure-Python helpers load without cv2 installed."""
    import cv2

    return cv2


def _require_np() -> Any:
    """Lazy-import NumPy so pure-Python helpers load without numpy installed."""
    import numpy as np

    return np


def compute_camera_motion_params(
    direction: str = "push_in",
    progress: float = 0.0,
    width: int | None = None,
    height: int | None = None,
    *,
    cfg: ChannelConfig | None = None,
    static_camera_lock: bool = False,
    shake_amp: float = 0.0,
    jitter_amp: float = 0.0,
) -> dict[str, float]:
    """Compute subpixel camera motion params, clamped to zero under static_camera_lock."""
    if static_camera_lock:
        return {
            "scale": 1.0,
            "tx": 0.0,
            "ty": 0.0,
            "shake_amp": 0.0,
            "jitter_amp": 0.0,
        }
    if width is None or height is None:
        from scripts.core.config_loader import load_channel_config

        resolved_cfg = cfg if cfg is not None else load_channel_config()
        width = resolved_cfg.width if width is None else width
        height = resolved_cfg.height if height is None else height
    p = max(0.0, min(1.0, float(progress)))
    ease = 3.0 * p * p - 2.0 * p * p * p
    if direction == "pull_out":
        scale = 1.08 - 0.08 * ease
        tx = (-0.012 * width) * (1.0 - ease)
        ty = (-0.008 * height) * (1.0 - ease)
    else:
        scale = 1.0 + 0.08 * ease
        tx = (-0.012 * width) * ease
        ty = (-0.008 * height) * ease
    return {
        "scale": scale,
        "tx": tx,
        "ty": ty,
        "shake_amp": float(shake_amp),
        "jitter_amp": float(jitter_amp),
    }


def render_ken_burns_clip(
    base_image_path: Path,
    duration_sec: float,
    output_mp4: Path,
    cfg: ChannelConfig,
    encoder_args: list[str],
    *,
    direction: str = "push_in",
    num_frames: int | None = None,
    static_camera_lock: bool = False,
) -> Path:
    """Render zero-wobble Type B subpixel Ken Burns via float32 cv2.warpAffine piped to FFmpeg."""
    cv2 = _require_cv2()
    np = _require_np()
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    w = cfg.width
    h = cfg.height
    fps = cfg.fps
    interp_name = cfg.visual_style.motion_tiers.type_B_interpolation
    interp_flag = getattr(cv2, interp_name, cv2.INTER_LANCZOS4)

    img = cv2.imread(str(base_image_path), cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(f"Failed to load Type B base image: {base_image_path}")
    if img.shape[1] != w or img.shape[0] != h:
        img = cv2.resize(img, (w, h), interpolation=interp_flag)

    frame_total = num_frames if num_frames is not None else max(1, int(round(duration_sec * fps)))
    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{w}x{h}",
        "-framerate",
        str(fps),
        "-i",
        "pipe:0",
        "-r",
        str(fps),
        "-video_track_timescale",
        "90000",
        *encoder_args,
        str(output_mp4),
    ]
    proc = subprocess.Popen(
        cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE
    )
    assert proc.stdin is not None

    cx = w * 0.5
    cy = h * 0.5
    try:
        for frame_idx in range(frame_total):
            progress = frame_idx / float(max(1, frame_total - 1))
            motion = compute_camera_motion_params(
                direction,
                progress,
                w,
                h,
                static_camera_lock=static_camera_lock,
            )
            scale = motion["scale"]
            tx = motion["tx"]
            ty = motion["ty"]

            matrix = np.array(
                [
                    [scale, 0.0, (1.0 - scale) * cx + tx],
                    [0.0, scale, (1.0 - scale) * cy + ty],
                ],
                dtype=np.float32,
            )
            warped = cv2.warpAffine(
                img,
                matrix,
                (w, h),
                flags=interp_flag,
                borderMode=cv2.BORDER_REFLECT_101,
            )
            proc.stdin.write(warped.tobytes())
        proc.stdin.close()
        stderr_bytes = proc.stderr.read() if proc.stderr is not None else b""
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(
                f"FFmpeg rawvideo Ken Burns encode failed (exit {ret}):\n"
                f"{stderr_bytes.decode('utf-8', errors='replace')}"
            )
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()

    return output_mp4


def polish_thumbnail(image_path: Path, cfg: ChannelConfig) -> dict[str, Any]:
    """Run automated Pillow + OpenCV S-curve contrast, saturation lift, and Unsharp Mask polish."""
    cv2 = _require_cv2()
    np = _require_np()
    from PIL import Image, ImageEnhance, ImageFilter

    th_cfg = cfg.visual_style.thumbnails
    with Image.open(image_path) as raw_im:
        rgb_im = raw_im.convert("RGB")
        if rgb_im.size != (th_cfg.width, th_cfg.height):
            rgb_im = rgb_im.resize((th_cfg.width, th_cfg.height), Image.Resampling.LANCZOS)

        # Mild focal saturation lift
        rgb_im = ImageEnhance.Color(rgb_im).enhance(1.12)

        # Subtle S-curve tone LUT in OpenCV
        arr = np.asarray(rgb_im, dtype=np.float32) / 255.0
        s_curve = arr - 0.045 * np.sin(2.0 * np.pi * arr)
        s_curve_u8 = np.clip(s_curve * 255.0, 0.0, 255.0).astype(np.uint8)
        polished = Image.fromarray(s_curve_u8, mode="RGB")

        # Unsharp Mask sharpening for mobile clarity
        polished = polished.filter(ImageFilter.UnsharpMask(radius=1.5, percent=115, threshold=3))
        polished.save(image_path, format="PNG", optimize=True)

        # Mobile legibility check at configured thumbnail preview resolution
        chk_w, chk_h = th_cfg.min_legibility_check_px
        small = polished.resize((chk_w, chk_h), Image.Resampling.LANCZOS)
        gray = cv2.cvtColor(np.asarray(small), cv2.COLOR_RGB2GRAY)
        contrast_stddev = float(np.std(gray))

    return {
        "path": str(image_path),
        "dimensions": [th_cfg.width, th_cfg.height],
        "legibility_check_px": [chk_w, chk_h],
        "mobile_contrast_stddev": round(contrast_stddev, 2),
    }


def measure_visual_activity_pct(frame_paths: list[Path], threshold: float = 2.0) -> float:
    """Measure percentage of sampled frame transitions showing meaningful visual delta."""
    if len(frame_paths) < 2:
        return 0.0
    cv2 = _require_cv2()
    np = _require_np()
    active_steps = 0
    prev_img = cv2.imread(str(frame_paths[0]), cv2.IMREAD_GRAYSCALE)
    if prev_img is None:
        return 0.0
    total_steps = 0
    for frame_path in frame_paths[1:]:
        curr_img = cv2.imread(str(frame_path), cv2.IMREAD_GRAYSCALE)
        if curr_img is None:
            continue
        diff = cv2.absdiff(curr_img, prev_img)
        mean_diff = float(np.mean(diff))
        total_steps += 1
        if mean_diff >= threshold:
            active_steps += 1
        prev_img = curr_img
    return (active_steps / float(total_steps) * 100.0) if total_steps > 0 else 0.0
