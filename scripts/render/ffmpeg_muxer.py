"""FFmpeg NVENC preflight, alpha overlay, 2-pass EBU R128 mastering, and stream-copy concat."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from scripts.core.contracts import ChannelConfig


def run_subprocess(cmd: list[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    """Run subprocess capturing stdout/stderr with clear diagnostics on failure."""
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if check and proc.returncode != 0:
        raise RuntimeError(
            f"Command failed (exit {proc.returncode}): {' '.join(cmd)}\n"
            f"STDERR:\n{proc.stderr.strip()}"
        )
    return proc


def detect_video_encoder(cfg: ChannelConfig) -> list[str]:
    """Run mandatory NVENC preflight and fall back to CPU libx264 cleanly."""
    enc = cfg.visual_style.encoding
    preflight = subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=duration=1",
            "-c:v",
            enc.nvenc_codec,
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if preflight.returncode == 0:
        return [
            "-c:v",
            enc.nvenc_codec,
            "-preset",
            enc.nvenc_preset,
            "-rc",
            enc.nvenc_rc,
            "-cq",
            str(enc.nvenc_cq),
            "-pix_fmt",
            cfg.pixel_format,
            "-movflags",
            enc.movflags,
        ]
    return [
        "-c:v",
        enc.cpu_fallback_codec,
        "-crf",
        str(enc.cpu_fallback_crf),
        "-preset",
        enc.cpu_fallback_preset,
        "-pix_fmt",
        cfg.pixel_format,
        "-movflags",
        enc.movflags,
    ]


def encode_png_sequence_to_mp4(
    frames_dir: Path,
    output_mp4: Path,
    cfg: ChannelConfig,
    encoder_args: list[str],
    *,
    frame_pattern: str = "frame_%06d.png",
) -> Path:
    """Encode numbered PNG frames to MP4 placing -framerate strictly before -i."""
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-framerate",
        str(cfg.fps),
        "-start_number",
        "0",
        "-i",
        str(frames_dir / frame_pattern),
        "-s",
        f"{cfg.width}x{cfg.height}",
        "-r",
        str(cfg.fps),
        "-video_track_timescale",
        "90000",
        *encoder_args,
        str(output_mp4),
    ]
    run_subprocess(cmd)
    return output_mp4


def composite_alpha_overlay_to_mp4(
    base_image: Path,
    overlay_dir: Path,
    duration_sec: float,
    output_mp4: Path,
    cfg: ChannelConfig,
    encoder_args: list[str],
    *,
    frame_pattern: str = "frame_%06d.png",
    num_frames: int | None = None,
) -> Path:
    """Composite numbered RGBA PNG overlay onto base plate via explicit yuva420p alpha format."""
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    alpha_fmt = cfg.visual_style.encoding.alpha_overlay_format
    frame_total = (
        num_frames if num_frames is not None else max(1, int(round(duration_sec * cfg.fps)))
    )
    cmd = [
        "ffmpeg",
        "-y",
        "-loop",
        "1",
        "-framerate",
        str(cfg.fps),
        "-t",
        f"{duration_sec:.6f}",
        "-i",
        str(base_image),
        "-framerate",
        str(cfg.fps),
        "-start_number",
        "0",
        "-i",
        str(overlay_dir / frame_pattern),
        "-filter_complex",
        f"[1:v]format={alpha_fmt}[ov];[0:v][ov]overlay=format=auto:eof_action=pass:shortest=1",
        "-frames:v",
        str(frame_total),
        "-s",
        f"{cfg.width}x{cfg.height}",
        "-r",
        str(cfg.fps),
        "-video_track_timescale",
        "90000",
        *encoder_args,
        str(output_mp4),
    ]
    run_subprocess(cmd)
    return output_mp4


def composite_alpha_overlay_on_video(
    base_video: Path,
    overlay_dir: Path,
    num_frames: int,
    output_mp4: Path,
    cfg: ChannelConfig,
    encoder_args: list[str],
    *,
    frame_pattern: str = "frame_%06d.png",
) -> Path:
    """Composite numbered RGBA PNG overlay onto an existing MP4 (used for Type B scenes)."""
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    alpha_fmt = cfg.visual_style.encoding.alpha_overlay_format
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(base_video),
        "-framerate",
        str(cfg.fps),
        "-start_number",
        "0",
        "-i",
        str(overlay_dir / frame_pattern),
        "-filter_complex",
        f"[1:v]format={alpha_fmt}[ov];[0:v][ov]overlay=format=auto:eof_action=pass",
        "-frames:v",
        str(num_frames),
        "-s",
        f"{cfg.width}x{cfg.height}",
        "-r",
        str(cfg.fps),
        "-video_track_timescale",
        "90000",
        *encoder_args,
        str(output_mp4),
    ]
    run_subprocess(cmd)
    return output_mp4


def _extract_loudnorm_json(stderr_text: str) -> dict[str, Any] | None:
    matches = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", stderr_text, flags=re.DOTALL)
    if not matches:
        return None
    try:
        return json.loads(matches[-1])
    except json.JSONDecodeError:
        return None


def master_audio_ebu_r128(
    raw_wav: Path,
    output_wav: Path,
    cfg: ChannelConfig,
    *,
    bgm_wav: Path | None = None,
) -> dict[str, Any]:
    """Run 2-pass FFmpeg EBU R128 loudnorm mastering (-14 LUFS, TP <= -1.5 dBTP)."""
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    m = cfg.voice_profile.mastering
    al = cfg.voice_profile.audio_layering

    source_for_norm = raw_wav
    mixed_tmp: Path | None = None
    if bgm_wav is not None and bgm_wav.is_file():
        if al.allow_transition_sfx or al.allow_pop_thud_sfx:
            raise ValueError("CONFLICT-12 violation: transition/pop/thud SFX must remain disabled")
        mixed_tmp = output_wav.with_name(f"{output_wav.stem}_bgm_ducked.wav")
        run_subprocess(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(raw_wav),
                "-stream_loop",
                "-1",
                "-i",
                str(bgm_wav),
                "-filter_complex",
                "[1:a]volume=0.06[bgm];"
                "[bgm][0:a]sidechaincompress=threshold=0.02:ratio=8:attack=20:release=350[ducked];"
                "[0:a][ducked]amix=inputs=2:duration=first:normalize=0",
                "-ar",
                str(m.sample_rate_hz),
                "-ac",
                "1",
                str(mixed_tmp),
            ]
        )
        source_for_norm = mixed_tmp

    try:
        pass1 = run_subprocess(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(source_for_norm),
                "-af",
                f"loudnorm=I={m.target_lufs}:TP={m.max_true_peak_dbtp}:LRA={m.lra}:print_format=json",
                "-f",
                "null",
                "-",
            ]
        )
        stats = _extract_loudnorm_json(pass1.stderr)
        if stats is None or str(stats.get("input_i", "")).strip() == "-inf":
            # Fallback if track contains pure digital silence
            run_subprocess(
                [
                    "ffmpeg",
                    "-y",
                    "-i",
                    str(source_for_norm),
                    "-ar",
                    str(m.sample_rate_hz),
                    "-ac",
                    "1",
                    "-c:a",
                    "pcm_s16le",
                    str(output_wav),
                ]
            )
            return {"mode": "copy_silent_fallback", "sample_rate_hz": m.sample_rate_hz}

        loudnorm_pass2 = (
            f"loudnorm=I={m.target_lufs}:TP={m.max_true_peak_dbtp}:LRA={m.lra}:"
            f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
            f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
            f"offset={stats['target_offset']}:linear=true:print_format=json"
        )
        pass2 = run_subprocess(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(source_for_norm),
                "-af",
                loudnorm_pass2,
                "-ar",
                str(m.sample_rate_hz),
                "-ac",
                "1",
                "-c:a",
                "pcm_s16le",
                str(output_wav),
            ]
        )
        out_stats = _extract_loudnorm_json(pass2.stderr) or stats
        out_stats["mode"] = m.method
        return out_stats
    finally:
        if mixed_tmp is not None and mixed_tmp.exists():
            mixed_tmp.unlink()


def concat_scene_mp4s(scene_mp4s: list[Path], output_mp4: Path) -> Path:
    """Losslessly concatenate identical-stream scene MP4s via FFmpeg stream copy."""
    if not scene_mp4s:
        raise ValueError("Cannot concatenate empty scene_mp4s list")
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    if len(scene_mp4s) == 1:
        shutil.copy2(scene_mp4s[0], output_mp4)
        return output_mp4

    concat_list = output_mp4.with_name(f"{output_mp4.stem}_concat.txt")
    try:
        lines = []
        for path in scene_mp4s:
            escaped = path.resolve().as_posix().replace("'", "'\\''")
            lines.append(f"file '{escaped}'")
        concat_list.write_text("\n".join(lines) + "\n", encoding="utf-8")
        run_subprocess(
            [
                "ffmpeg",
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_list),
                "-c",
                "copy",
                str(output_mp4),
            ]
        )
        return output_mp4
    finally:
        if concat_list.exists():
            concat_list.unlink()


def mux_video_and_audio(
    video_mp4: Path,
    mastered_wav: Path,
    output_mp4: Path,
    cfg: ChannelConfig,
    *,
    encoder_args: list[str] | None = None,
) -> Path:
    """Mux H.264 video with mastered AAC audio without ever cutting audio mid-word."""
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    v_probe = probe_media(video_mp4)
    a_probe = probe_media(mastered_wav)
    v_dur = float(v_probe.get("format", {}).get("duration") or 0.0)
    a_dur = float(a_probe.get("format", {}).get("duration") or 0.0)
    sr = str(cfg.voice_profile.mastering.sample_rate_hz)

    if a_dur > v_dur + 0.02:
        pad_sec = (a_dur - v_dur) + 0.05
        enc = encoder_args or detect_video_encoder(cfg)
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(video_mp4),
            "-i",
            str(mastered_wav),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-vf",
            f"tpad=stop_mode=clone:stop_duration={pad_sec:.4f}",
            "-r",
            str(cfg.fps),
            "-video_track_timescale",
            "90000",
            *enc,
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            sr,
            str(output_mp4),
        ]
    else:
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(video_mp4),
            "-i",
            str(mastered_wav),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            sr,
            "-movflags",
            cfg.visual_style.encoding.movflags,
            str(output_mp4),
        ]
    run_subprocess(cmd)
    return output_mp4


def probe_media(media_path: Path) -> dict[str, Any]:
    """Inspect media streams and container format via ffprobe."""
    proc = run_subprocess(
        [
            "ffprobe",
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(media_path),
        ]
    )
    return json.loads(proc.stdout)
