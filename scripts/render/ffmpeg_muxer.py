"""FFmpeg NVENC preflight, alpha overlay, 2-pass EBU R128 mastering, and stream-copy concat."""

from __future__ import annotations

import json
import logging
import math
import re
import shutil
import subprocess
import wave
from pathlib import Path
from typing import Any, Sequence

from scripts.core.config_loader import load_audio_mastering_config
from scripts.core.contracts import AudioMasteringConfig, ChannelConfig, SceneAudioTiming

LOGGER = logging.getLogger(__name__)


class MediaVerificationError(RuntimeError):
    """Raised when post-mux ffprobe, A-V sync, or subtitle verification fails."""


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


def measure_loudness_ebu_r128(
    audio_path: Path,
    cfg: ChannelConfig,
    *,
    audio_filter: str | None = None,
    duration_sec: float | None = None,
    stream_loop: bool = False,
) -> dict[str, Any] | None:
    """Measure EBU R128 loudness stats via FFmpeg loudnorm Pass 1."""
    m = cfg.voice_profile.mastering
    audio_cfg = cfg.audio_mastering
    target_lufs = audio_cfg.voice_target_lufs if audio_cfg is not None else m.target_lufs
    loudnorm_spec = (
        f"loudnorm=I={target_lufs}:TP={m.max_true_peak_dbtp}:LRA={m.lra}:print_format=json"
    )
    full_af = f"{audio_filter},{loudnorm_spec}" if audio_filter else loudnorm_spec
    cmd: list[str] = ["ffmpeg", "-y"]
    if stream_loop:
        cmd.extend(["-stream_loop", "-1"])
    if duration_sec is not None:
        cmd.extend(["-t", f"{duration_sec:.6f}"])
    cmd.extend(["-i", str(audio_path), "-af", full_af, "-f", "null", "-"])
    proc = run_subprocess(cmd)
    return _extract_loudnorm_json(proc.stderr)


def build_bgm_ducking_filtergraph(
    duration_sec: float,
    audio_cfg: AudioMasteringConfig,
    sample_rate_hz: int,
    *,
    bgm_gain_db: float | None = None,
) -> str:
    """Build FFmpeg filter_complex string for vocal-cleared, sidechain-ducked BGM mixing."""
    fade_in_dur = min(0.4, max(0.0, duration_sec * 0.5))
    fade_out_dur = min(audio_cfg.bgm_fade_out_sec, max(0.0, duration_sec - fade_in_dur))
    fade_out_start = max(0.0, duration_sec - fade_out_dur)
    bgm_level_stage = (
        f"volume={bgm_gain_db:.2f}dB"
        if bgm_gain_db is not None
        else f"loudnorm=I={audio_cfg.bgm_target_lufs}:TP=-2.0:LRA=11"
    )
    sr = sample_rate_hz
    parts = [
        f"[0:a]aresample={sr},aformat=sample_fmts=fltp:channel_layouts=mono,asplit=2[v_sc][v_mix]",
        (
            f"[1:a]aresample={sr},aformat=sample_fmts=fltp:channel_layouts=mono,"
            f"atrim=0:{duration_sec:.6f},asetpts=PTS-STARTPTS,"
            f"afade=t=in:st=0:d={fade_in_dur:.3f},"
            f"afade=t=out:st={fade_out_start:.3f}:d={fade_out_dur:.3f},"
            f"highpass=f=80,equalizer=f=1200:t=q:w=1.2:g=-3,"
            f"{bgm_level_stage}[bgm_bed]"
        ),
        (
            f"[bgm_bed][v_sc]sidechaincompress=threshold={audio_cfg.bgm_duck_threshold}:"
            f"ratio={audio_cfg.bgm_duck_ratio}:attack={audio_cfg.bgm_duck_attack_ms}:"
            f"release={audio_cfg.bgm_duck_release_ms}[bgm_ducked]"
        ),
        "[v_mix][bgm_ducked]amix=inputs=2:duration=first:normalize=0,"
        "alimiter=limit=0.89:level=disabled[out]",
    ]
    return ";".join(parts)


def master_audio_ebu_r128(
    raw_wav: Path,
    output_wav: Path,
    cfg: ChannelConfig,
    *,
    bgm_wav: Path | None = None,
    audio_mastering: AudioMasteringConfig | None = None,
) -> dict[str, Any]:
    """Master voice via 2-pass EBU R128 loudnorm first, then optionally mix ducked BGM."""
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    m = cfg.voice_profile.mastering
    al = cfg.voice_profile.audio_layering
    if al.allow_transition_sfx or al.allow_pop_thud_sfx:
        raise ValueError("CONFLICT-12 violation: transition/pop/thud SFX must remain disabled")

    audio_cfg = audio_mastering or cfg.audio_mastering or load_audio_mastering_config(
        repo_root=cfg.repo_root
    )
    voice_lufs = audio_cfg.voice_target_lufs
    sr = m.sample_rate_hz

    bgm_available = False
    if bgm_wav is not None:
        if bgm_wav.is_file():
            bgm_available = True
        else:
            LOGGER.warning(
                "BGM file not found at %s; falling back to voice-only mastering.", bgm_wav
            )

    voice_target_wav = (
        output_wav.with_name(f"{output_wav.stem}_voice_norm.wav") if bgm_available else output_wav
    )
    try:
        # 1. Run two-pass EBU R128 loudnorm on the voice track FIRST.
        pass1 = run_subprocess(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(raw_wav),
                "-af",
                f"loudnorm=I={voice_lufs}:TP={m.max_true_peak_dbtp}:LRA={m.lra}:print_format=json",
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
                    str(raw_wav),
                    "-ar",
                    str(sr),
                    "-ac",
                    "1",
                    "-c:a",
                    "pcm_s16le",
                    str(output_wav),
                ]
            )
            return {
                "mode": "copy_silent_fallback",
                "sample_rate_hz": sr,
                "bgm_applied": False,
            }

        loudnorm_pass2 = (
            f"loudnorm=I={voice_lufs}:TP={m.max_true_peak_dbtp}:LRA={m.lra}:"
            f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
            f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
            f"offset={stats['target_offset']}:linear=true:print_format=json"
        )
        pass2 = run_subprocess(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(raw_wav),
                "-af",
                loudnorm_pass2,
                "-ar",
                str(sr),
                "-ac",
                "1",
                "-c:a",
                "pcm_s16le",
                str(voice_target_wav),
            ]
        )
        voice_stats = _extract_loudnorm_json(pass2.stderr) or stats

        if not bgm_available or bgm_wav is None:
            return {**voice_stats, "mode": m.method, "bgm_applied": False}

        # 2. Measure vocal-cleared BGM bed loudness across exact voice duration.
        with wave.open(str(voice_target_wav), "rb") as wf:
            dur_sec = wf.getnframes() / float(wf.getframerate())

        bgm_measure_filter = (
            f"aresample={sr},aformat=sample_fmts=fltp:channel_layouts=mono,"
            f"atrim=0:{dur_sec:.6f},asetpts=PTS-STARTPTS,"
            f"highpass=f=80,equalizer=f=1200:t=q:w=1.2:g=-3"
        )
        bgm_stats = measure_loudness_ebu_r128(
            bgm_wav,
            cfg,
            audio_filter=bgm_measure_filter,
            duration_sec=dur_sec,
            stream_loop=True,
        )
        if bgm_stats is None or str(bgm_stats.get("input_i", "")).strip() == "-inf":
            LOGGER.warning("BGM track %s is silent; keeping voice-only master.", bgm_wav)
            shutil.copy2(voice_target_wav, output_wav)
            return {
                **voice_stats,
                "mode": m.method,
                "bgm_applied": False,
                "bgm_fallback_reason": "silent_bgm",
            }

        bgm_gain_db = max(
            -60.0,
            min(24.0, audio_cfg.bgm_target_lufs - float(bgm_stats["input_i"])),
        )
        # 3. Sidechain-duck BGM under normalized voice and mix without shifting voice loudness.
        fg = build_bgm_ducking_filtergraph(dur_sec, audio_cfg, sr, bgm_gain_db=bgm_gain_db)
        run_subprocess(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(voice_target_wav),
                "-stream_loop",
                "-1",
                "-i",
                str(bgm_wav),
                "-filter_complex",
                fg,
                "-map",
                "[out]",
                "-ar",
                str(sr),
                "-ac",
                "1",
                "-c:a",
                "pcm_s16le",
                str(output_wav),
            ]
        )
        final_stats = measure_loudness_ebu_r128(output_wav, cfg) or voice_stats
        return {
            **final_stats,
            "mode": f"{m.method}_with_ducked_bgm",
            "bgm_applied": True,
            "bgm_path": str(bgm_wav),
            "bgm_gain_db": round(bgm_gain_db, 3),
            "bgm_target_lufs": audio_cfg.bgm_target_lufs,
            "voice_loudness": voice_stats,
        }
    finally:
        if bgm_available and voice_target_wav != output_wav and voice_target_wav.exists():
            voice_target_wav.unlink()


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


_SRT_CUE_RANGE_RE = re.compile(
    r"(\d{1,2}):(\d{2}):(\d{2})[,\.](\d{3})\s*-->\s*(\d{1,2}):(\d{2}):(\d{2})[,\.](\d{3})"
)
_VOLUMEDETECT_MAX_RE = re.compile(r"max_volume:\s*(-?\d+(?:\.\d+)?|-inf)\s*dB", re.IGNORECASE)


def probe_audio_max_volume_db(media_path: Path) -> float | None:
    """Measure peak audio volume (dB) via ffmpeg volumedetect; returns -inf on digital silence."""
    proc = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-i",
            str(media_path),
            "-af",
            "volumedetect",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    match = _VOLUMEDETECT_MAX_RE.search(proc.stderr or "")
    if not match:
        return None
    raw = match.group(1).strip().lower()
    if raw == "-inf":
        return float("-inf")
    try:
        return float(raw)
    except ValueError:
        return None


def _parse_ffprobe_rate(rate_str: Any) -> float:
    if rate_str is None:
        return 0.0
    text = str(rate_str).strip()
    if not text or text.upper() == "N/A":
        return 0.0
    if "/" in text:
        num_s, den_s = text.split("/", 1)
        try:
            num = float(num_s)
            den = float(den_s)
        except ValueError:
            return 0.0
        return (num / den) if den > 0.0 else 0.0
    try:
        return float(text)
    except ValueError:
        return 0.0


def _parse_opt_float(val: Any) -> float | None:
    if val is None:
        return None
    text = str(val).strip()
    if not text or text.upper() == "N/A":
        return None
    try:
        parsed = float(text)
    except ValueError:
        return None
    return parsed


def _parse_srt_cues(srt_path: Path) -> list[tuple[float, float]]:
    content = srt_path.read_text(encoding="utf-8")
    cues: list[tuple[float, float]] = []
    for sh, sm, ss, sms, eh, em, es, ems in _SRT_CUE_RANGE_RE.findall(content):
        start_s = int(sh) * 3600.0 + int(sm) * 60.0 + int(ss) + int(sms) / 1000.0
        end_s = int(eh) * 3600.0 + int(em) * 60.0 + int(es) + int(ems) / 1000.0
        cues.append((start_s, end_s))
    return cues


def _parse_srt_final_end_sec(srt_path: Path) -> float | None:
    cues = _parse_srt_cues(srt_path)
    return max(end for _, end in cues) if cues else None


def verify_rendered_media(
    mp4_path: Path,
    scene_timings: Sequence[SceneAudioTiming | float],
    srt_path: Path | None,
    cfg: ChannelConfig,
    probe: dict[str, Any] | None = None,
    *,
    audio_max_volume_db: float | None = None,
) -> dict[str, Any]:
    """Verify rendered MP4 streams, codec/fps/sample rate, A-V sync, and subtitle bounds."""
    if probe is None:
        if not mp4_path.is_file() or mp4_path.stat().st_size <= 0:
            raise MediaVerificationError(
                f"Post-mux verification failed for {mp4_path}: output file missing or empty"
            )
        media_probe = probe_media(mp4_path)
    else:
        media_probe = probe

    streams = media_probe.get("streams", []) or []
    fmt_dur = _parse_opt_float((media_probe.get("format") or {}).get("duration"))
    v_streams = [s for s in streams if s.get("codec_type") == "video"]
    a_streams = [s for s in streams if s.get("codec_type") == "audio"]

    errors: list[str] = []
    video_codec: str | None = None
    width: int | None = None
    height: int | None = None
    pix_fmt: str | None = None
    fps: float | None = None
    v_dur: float | None = None

    if not v_streams:
        errors.append("missing video stream")
    else:
        vs = v_streams[0]
        video_codec = str(vs.get("codec_name") or "").strip() or None
        if not video_codec or video_codec.lower() in {"none", "unknown"}:
            errors.append(f"invalid video codec {video_codec!r}")

        try:
            width = int(vs["width"]) if vs.get("width") is not None else None
            height = int(vs["height"]) if vs.get("height") is not None else None
        except (TypeError, ValueError):
            width, height = None, None
        if width != cfg.width or height != cfg.height:
            errors.append(
                f"unexpected video resolution {width}x{height} (expected {cfg.width}x{cfg.height})"
            )

        pix_fmt = str(vs.get("pix_fmt") or "").strip() or None
        if pix_fmt != cfg.pixel_format:
            errors.append(f"unexpected pix_fmt {pix_fmt!r} (expected {cfg.pixel_format!r})")

        fps = _parse_ffprobe_rate(vs.get("avg_frame_rate")) or _parse_ffprobe_rate(
            vs.get("r_frame_rate")
        )
        min_fps_excl = cfg.visual_style.canvas.min_fps_exclusive
        if fps <= 0.0:
            errors.append(
                f"video fps must be > 0 (got avg={vs.get('avg_frame_rate')!r}, "
                f"r={vs.get('r_frame_rate')!r})"
            )
        elif fps <= float(min_fps_excl) or abs(fps - float(cfg.fps)) > 0.1:
            errors.append(
                f"unexpected video fps {fps:.4f} (expected {cfg.fps} +/- 0.1 and > {min_fps_excl})"
            )

        v_dur = _parse_opt_float(vs.get("duration"))
        if v_dur is None:
            v_dur = fmt_dur
        if v_dur is None or v_dur <= 0.0:
            errors.append(f"video duration must be > 0 (got {v_dur!r})")

    audio_codec: str | None = None
    audio_sr: int | None = None
    a_dur: float | None = None
    expected_sr = cfg.voice_profile.mastering.sample_rate_hz

    if not a_streams:
        errors.append("missing audio stream")
    else:
        aus = a_streams[0]
        audio_codec = str(aus.get("codec_name") or "").strip() or None
        if not audio_codec or audio_codec.lower() in {"none", "unknown"}:
            errors.append(f"invalid audio codec {audio_codec!r}")

        try:
            audio_sr = int(aus["sample_rate"]) if aus.get("sample_rate") is not None else None
        except (TypeError, ValueError):
            audio_sr = None
        if audio_sr != expected_sr:
            errors.append(
                f"unexpected audio sample_rate {audio_sr} (expected {expected_sr})"
            )

        a_dur = _parse_opt_float(aus.get("duration"))
        if a_dur is None:
            a_dur = fmt_dur
        if a_dur is None or a_dur <= 0.0:
            errors.append(f"audio duration must be > 0 (got {a_dur!r})")

    eff_max_vol_db = audio_max_volume_db
    if eff_max_vol_db is None and probe is None and a_streams:
        eff_max_vol_db = probe_audio_max_volume_db(mp4_path)
    if eff_max_vol_db is not None and (
        (math.isinf(eff_max_vol_db) and eff_max_vol_db < 0) or eff_max_vol_db <= -80.0
    ):
        errors.append(f"audio stream is digitally silent (max_volume={eff_max_vol_db} dB)")

    av_drift_sec: float | None = None
    if v_dur is not None and a_dur is not None:
        av_drift_sec = round(abs(v_dur - a_dur), 6)
        if av_drift_sec > 0.15:
            errors.append(
                f"A-V duration drift {av_drift_sec:.4f}s exceeds 0.15s "
                f"(video={v_dur:.4f}s, audio={a_dur:.4f}s)"
            )

    expected_total_dur = sum(
        float(st.total_duration_sec) if hasattr(st, "total_duration_sec") else float(st)
        for st in scene_timings
    )
    timeline_drift_sec: float | None = None
    if not scene_timings:
        errors.append("scene_timings must be non-empty")
    elif v_dur is not None:
        timeline_drift_sec = round(abs(v_dur - expected_total_dur), 6)
        if timeline_drift_sec > 0.25:
            errors.append(
                f"timeline duration drift {timeline_drift_sec:.4f}s exceeds 0.25s "
                f"(video={v_dur:.4f}s, expected={expected_total_dur:.4f}s)"
            )

    srt_final_end_sec: float | None = None
    if srt_path is not None:
        if not srt_path.is_file():
            errors.append(f"SRT file missing: {srt_path}")
        else:
            cues = _parse_srt_cues(srt_path)
            if not cues:
                errors.append(f"SRT file has no valid cues: {srt_path}")
            else:
                inverted = [(s, e) for s, e in cues if e < s]
                if inverted:
                    errors.append(
                        f"SRT contains {len(inverted)} inverted cue(s) (end < start) in {srt_path}"
                    )
                srt_final_end_sec = max(e for _, e in cues)
                if a_dur is not None and srt_final_end_sec > a_dur + 0.15:
                    errors.append(
                        f"SRT final cue end {srt_final_end_sec:.4f}s exceeds audio duration "
                        f"{a_dur:.4f}s + 0.15s"
                    )

    if errors:
        raise MediaVerificationError(
            f"Post-mux verification failed for {mp4_path}: " + "; ".join(errors)
        )

    return {
        "ok": True,
        "video_codec": video_codec,
        "width": width,
        "height": height,
        "pix_fmt": pix_fmt,
        "fps": round(fps, 4) if fps is not None else None,
        "video_duration_sec": round(v_dur, 6) if v_dur is not None else None,
        "audio_codec": audio_codec,
        "audio_sample_rate_hz": audio_sr,
        "audio_duration_sec": round(a_dur, 6) if a_dur is not None else None,
        "audio_max_volume_db": (
            None
            if eff_max_vol_db is None
            else (
                round(eff_max_vol_db, 3) if math.isfinite(eff_max_vol_db) else str(eff_max_vol_db)
            )
        ),
        "expected_duration_sec": round(expected_total_dur, 6),
        "av_drift_sec": av_drift_sec,
        "timeline_drift_sec": timeline_drift_sec,
        "srt_final_end_sec": round(srt_final_end_sec, 6) if srt_final_end_sec is not None else None,
    }
