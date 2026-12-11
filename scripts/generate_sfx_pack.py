#!/usr/bin/env python3
"""
generate_sfx_pack.py — Deterministic $0 procedural SFX & warm ambient BGM generator.

Synthesizes copyright-free, broadcast-clean audio assets on demand using Python 3.12
stdlib (`wave`, `math`, `struct`, `random`) plus FFmpeg mastering/filtering so zero
binary `.wav`/`.mp3` files ever need to be committed to git.

Generated files inside `--out-dir`:
  - pop.wav        Crisp UI bubble pop for visual callouts / icons
  - whoosh.wav     Airy filtered transition swoosh for cuts & sweeps
  - chime.wav      Warm muted harmonic chime for reveals & positive beats
  - tick.wav       Tight mechanical woodblock/clock tick for counters & math
  - smash_cut.wav  Punchy sub-drop + transient slap for FLAW-11 guillotine hooks
  - bgm_bed.wav    Warm, low-pass ambient pulse loop for calm Money Psychology voiceover
"""

from __future__ import annotations

import argparse
import json
import math
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Callable, List, Tuple

SAMPLE_RATE_DEFAULT = 48000
MAX_INT16 = 32767


def _write_stereo_wav(path: Path, samples: List[Tuple[float, float]], sample_rate: int) -> None:
    """Write normalized float stereo samples [-1.0, 1.0] to 16-bit PCM WAV."""
    path.parent.mkdir(parents=True, exist_ok=True)
    peak = 0.0
    for left, right in samples:
        a = abs(left)
        b = abs(right)
        if a > peak:
            peak = a
        if b > peak:
            peak = b
    scale = 1.0 if peak <= 0.98 or peak == 0.0 else 0.98 / peak

    frames = bytearray(len(samples) * 4)
    pack_into = struct.pack_into
    idx = 0
    for left, right in samples:
        li = max(-MAX_INT16, min(MAX_INT16, int(round(left * scale * MAX_INT16))))
        ri = max(-MAX_INT16, min(MAX_INT16, int(round(right * scale * MAX_INT16))))
        pack_into("<hh", frames, idx, li, ri)
        idx += 4

    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(frames)


def _apply_ffmpeg_polish(
    raw_wav: Path,
    final_wav: Path,
    af_chain: str,
    sample_rate: int,
    use_ffmpeg: bool,
) -> bool:
    """Optionally polish a raw WAV with FFmpeg filters; falls back cleanly if unavailable."""
    if not use_ffmpeg or shutil.which("ffmpeg") is None:
        if raw_wav != final_wav:
            shutil.copyfile(raw_wav, final_wav)
        return False

    cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(raw_wav),
        "-af",
        af_chain,
        "-ar",
        str(sample_rate),
        "-ac",
        "2",
        "-c:a",
        "pcm_s16le",
        str(final_wav),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg polish failed for {final_wav.name}: {proc.stderr.strip()}")
    return True


def _synth_pop(sample_rate: int, _rng: random.Random) -> List[Tuple[float, float]]:
    """Warm, crisp UI pop (0.14s) with fast upward pitch bend and zero edge clicks."""
    dur = 0.14
    n = int(sample_rate * dur)
    out: List[Tuple[float, float]] = []
    phase1 = 0.0
    phase2 = 0.0
    for i in range(n):
        t = i / sample_rate
        # Fast attack (3ms), smooth exponential decay
        attack = min(1.0, t / 0.003)
        decay = math.exp(-t * 34.0)
        tail_fade = min(1.0, (dur - t) / 0.012)
        env = attack * decay * tail_fade

        # Bubble pitch sweep: 210 Hz -> 560 Hz quickly, then settle
        freq = 210.0 + 350.0 * (1.0 - math.exp(-t * 48.0))
        phase1 += 2.0 * math.pi * freq / sample_rate
        phase2 += 2.0 * math.pi * (freq * 2.01) / sample_rate
        sig = (0.82 * math.sin(phase1) + 0.18 * math.sin(phase2)) * env * 0.85
        out.append((sig, sig))
    return out


def _synth_whoosh(sample_rate: int, rng: random.Random) -> List[Tuple[float, float]]:
    """Airy filtered swoosh (0.32s) built from deterministic smoothed noise + sub air."""
    dur = 0.32
    n = int(sample_rate * dur)
    out: List[Tuple[float, float]] = []
    lp_l = 0.0
    lp_r = 0.0
    phase = 0.0
    for i in range(n):
        t = i / sample_rate
        u = t / dur
        # Asymmetric swell peaking around 38% through the swoosh
        env = math.sin(math.pi * (u ** 0.75)) ** 1.6
        # Dynamic single-pole low-pass cutoff sweeping up then down
        alpha = 0.04 + 0.24 * math.sin(math.pi * u)
        nl = rng.uniform(-1.0, 1.0)
        nr = rng.uniform(-1.0, 1.0)
        lp_l += alpha * (nl - lp_l)
        lp_r += alpha * (nr - lp_r)
        # Subtle airy resonant core
        freq = 160.0 + 220.0 * math.sin(math.pi * u)
        phase += 2.0 * math.pi * freq / sample_rate
        core = 0.16 * math.sin(phase)
        left = (lp_l * 0.9 + core) * env * 0.88
        right = (lp_r * 0.9 + core) * env * 0.88
        out.append((left, right))
    return out


def _synth_chime(sample_rate: int, _rng: random.Random) -> List[Tuple[float, float]]:
    """Muted warm two-note harmonic chime (0.58s, C5 -> G5) with soft bell overtone."""
    dur = 0.58
    n = int(sample_rate * dur)
    out: List[Tuple[float, float]] = []
    notes = [
        (0.00, 523.25, 0.52, -0.10),  # C5
        (0.09, 783.99, 0.48, 0.10),   # G5
    ]
    for i in range(n):
        t = i / sample_rate
        tail = min(1.0, (dur - t) / 0.04)
        l_acc = 0.0
        r_acc = 0.0
        for onset, freq, gain, pan in notes:
            dt = t - onset
            if dt < 0.0:
                continue
            atk = min(1.0, dt / 0.006)
            dec = math.exp(-dt * 6.2)
            overtone = 0.22 * math.sin(2.0 * math.pi * (freq * 2.0) * dt) * math.exp(-dt * 12.0)
            body = math.sin(2.0 * math.pi * freq * dt) + overtone
            val = body * atk * dec * gain
            l_acc += val * (0.5 - pan * 0.5) * 1.4
            r_acc += val * (0.5 + pan * 0.5) * 1.4
        out.append((l_acc * tail * 0.85, r_acc * tail * 0.85))
    return out


def _synth_tick(sample_rate: int, rng: random.Random) -> List[Tuple[float, float]]:
    """Crisp mechanical woodblock/clock tick (0.065s) for math steps & counters."""
    dur = 0.065
    n = int(sample_rate * dur)
    out: List[Tuple[float, float]] = []
    for i in range(n):
        t = i / sample_rate
        atk = min(1.0, t / 0.0012)
        dec = math.exp(-t * 95.0)
        tail = min(1.0, (dur - t) / 0.008)
        tone = (
            0.70 * math.sin(2.0 * math.pi * 1380.0 * t)
            + 0.24 * math.sin(2.0 * math.pi * 2760.0 * t)
            + 0.14 * rng.uniform(-1.0, 1.0) * math.exp(-t * 220.0)
        )
        sig = tone * atk * dec * tail * 0.90
        out.append((sig, sig))
    return out


def _synth_smash_cut(sample_rate: int, rng: random.Random) -> List[Tuple[float, float]]:
    """Punchy guillotine impact hit (0.38s) for FLAW-11 hook drops: sub-drop + tight slap."""
    dur = 0.38
    n = int(sample_rate * dur)
    out: List[Tuple[float, float]] = []
    phase_sub = 0.0
    lp_noise = 0.0
    for i in range(n):
        t = i / sample_rate
        tail = min(1.0, (dur - t) / 0.03)
        # Sub-bass pitch drop 135 Hz -> 38 Hz
        sub_freq = 38.0 + 97.0 * math.exp(-t * 24.0)
        phase_sub += 2.0 * math.pi * sub_freq / sample_rate
        sub_env = min(1.0, t / 0.002) * math.exp(-t * 7.8)
        sub = math.sin(phase_sub) * sub_env * 0.85

        # Tight mid-punch transient slap in first 45ms
        raw_n = rng.uniform(-1.0, 1.0)
        lp_noise += 0.32 * (raw_n - lp_noise)
        slap_env = min(1.0, t / 0.001) * math.exp(-t * 48.0)
        slap = (lp_noise * 0.7 + 0.3 * math.sin(2.0 * math.pi * 240.0 * t)) * slap_env * 0.65

        # Gentle soft-clip warmth
        combined = math.tanh((sub + slap) * 1.25) * tail * 0.92
        out.append((combined, combined))
    return out


def _synth_bgm_bed(
    sample_rate: int,
    rng: random.Random,
    duration_s: float = 32.0,
) -> List[Tuple[float, float]]:
    """
    Warm, low-pass ambient pulse loop for calm Money Psychology narration.
    Strictly zero harsh high-frequency synths; seamless loop boundary crossfade.
    """
    # Force an integer number of 4-bar chord cycles (each chord = 4.0s, 4 chords = 16.0s)
    cycle_s = 16.0
    cycles = max(1, int(round(duration_s / cycle_s)))
    dur = cycles * cycle_s
    n = int(sample_rate * dur)

    # Warm Fmaj9 -> Dm9 -> Bbmaj7 -> C6 low-register pad voicings (Hz)
    chords = [
        (87.31, 174.61, 220.00, 261.63, 329.63),   # Fmaj7
        (73.42, 146.83, 174.61, 220.00, 261.63),   # Dm7
        (116.54, 174.61, 220.00, 293.66, 349.23),  # Bbmaj7
        (65.41, 130.81, 196.00, 220.00, 261.63),   # C6
    ]
    chord_dur = 4.0
    pulse_hz = 1.25  # 75 BPM subtle warm breathing pulse (exact integer cycles per 4s!)

    # Pre-build seamless loop via circular phase alignment
    raw: List[Tuple[float, float]] = []
    lp_air = 0.0
    for i in range(n):
        t = i / sample_rate
        cycle_t = t % cycle_s
        chord_idx = int(cycle_t // chord_dur) % len(chords)
        next_idx = (chord_idx + 1) % len(chords)
        local_t = cycle_t - chord_idx * chord_dur

        # Smooth 0.6s cosine crossfade between chords so transitions never click
        xfade = 0.0
        if local_t > chord_dur - 0.6:
            u = (local_t - (chord_dur - 0.6)) / 0.6
            xfade = 0.5 - 0.5 * math.cos(math.pi * u)

        # Gentle breathing pulse (never pumps aggressively)
        pulse = 0.84 + 0.16 * math.sin(2.0 * math.pi * pulse_hz * t - math.pi / 2.0)

        # Soft muted bass thump every 2.0s (half-bar heartbeat, very warm)
        beat_t = t % 2.0
        bass_env = min(1.0, beat_t / 0.025) * math.exp(-beat_t * 3.4)

        def eval_chord(freqs: Tuple[float, ...]) -> Tuple[float, float]:
            root = freqs[0]
            bass = (
                0.42 * math.sin(2.0 * math.pi * root * t) * (0.45 + 0.55 * bass_env)
            )
            pad_l = 0.0
            pad_r = 0.0
            for idx_f, f in enumerate(freqs[1:]):
                # Subtle stereo detune (+/- 0.35 Hz) for warm organic width
                s_l = math.sin(2.0 * math.pi * (f - 0.18) * t + idx_f * 0.7)
                s_r = math.sin(2.0 * math.pi * (f + 0.18) * t + idx_f * 1.1)
                # Tiny warm 2nd harmonic only (no sawtooth/square buzz)
                h2 = 0.08 * math.sin(2.0 * math.pi * (f * 2.0) * t)
                weight = 0.16 / (1.0 + 0.15 * idx_f)
                pad_l += (s_l + h2) * weight
                pad_r += (s_r + h2) * weight
            return (bass + pad_l * pulse, bass + pad_r * pulse)

        cl, cr = eval_chord(chords[chord_idx])
        if xfade > 0.0:
            nl, nr = eval_chord(chords[next_idx])
            cl = cl * (1.0 - xfade) + nl * xfade
            cr = cr * (1.0 - xfade) + nr * xfade

        # Minuscule warm vinyl-room air bed (heavily smoothed)
        lp_air += 0.015 * (rng.uniform(-1.0, 1.0) - lp_air)
        air = lp_air * 0.015

        raw.append((math.tanh((cl + air) * 0.85) * 0.75, math.tanh((cr + air) * 0.85) * 0.75))

    # Seamless loop overlap crossfade (last 0.15s blended into first 0.15s)
    fade_samples = min(int(sample_rate * 0.15), n // 8)
    for i in range(fade_samples):
        w = 0.5 - 0.5 * math.cos(math.pi * i / fade_samples)
        sl, sr = raw[i]
        el, er = raw[n - fade_samples + i]
        raw[i] = (sl * w + el * (1.0 - w), sr * w + er * (1.0 - w))
    return raw


def generate_sfx_pack(
    out_dir: Path,
    sample_rate: int = SAMPLE_RATE_DEFAULT,
    bgm_duration: float = 32.0,
    seed: int = 42,
    use_ffmpeg: bool = True,
) -> dict:
    """Deterministically generate all required SFX + warm BGM WAV files into out_dir."""
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)

    specs: List[Tuple[str, Callable[[], List[Tuple[float, float]]], str]] = [
        (
            "pop.wav",
            lambda: _synth_pop(sample_rate, rng),
            "highpass=f=70,lowpass=f=5500,alimiter=limit=0.92",
        ),
        (
            "whoosh.wav",
            lambda: _synth_whoosh(sample_rate, rng),
            "highpass=f=140,lowpass=f=2800,alimiter=limit=0.90",
        ),
        (
            "chime.wav",
            lambda: _synth_chime(sample_rate, rng),
            "highpass=f=120,lowpass=f=4800,alimiter=limit=0.90",
        ),
        (
            "tick.wav",
            lambda: _synth_tick(sample_rate, rng),
            "highpass=f=220,lowpass=f=6000,alimiter=limit=0.92",
        ),
        (
            "smash_cut.wav",
            lambda: _synth_smash_cut(sample_rate, rng),
            "highpass=f=28,lowpass=f=4200,alimiter=limit=0.94",
        ),
        (
            "bgm_bed.wav",
            lambda: _synth_bgm_bed(sample_rate, rng, duration_s=bgm_duration),
            "highpass=f=45,lowpass=f=650,alimiter=limit=0.80",
        ),
    ]

    manifest = {
        "out_dir": str(out_dir),
        "sample_rate": sample_rate,
        "seed": seed,
        "ffmpeg_polished": False,
        "files": {},
    }

    with tempfile.TemporaryDirectory(prefix="sfx_raw_") as tmp_str:
        tmp_dir = Path(tmp_str)
        polished_any = False
        for filename, synth_fn, af_chain in specs:
            samples = synth_fn()
            raw_path = tmp_dir / filename
            final_path = out_dir / filename
            _write_stereo_wav(raw_path, samples, sample_rate)
            did_polish = _apply_ffmpeg_polish(
                raw_path, final_path, af_chain, sample_rate, use_ffmpeg=use_ffmpeg
            )
            polished_any = polished_any or did_polish
            with wave.open(str(final_path), "rb") as wf:
                dur_s = round(wf.getnframes() / float(wf.getframerate()), 3)
                channels = wf.getnchannels()
                rate = wf.getframerate()
            manifest["files"][filename] = {
                "path": str(final_path),
                "duration_s": dur_s,
                "channels": channels,
                "sample_rate": rate,
                "bytes": final_path.stat().st_size,
            }
        manifest["ffmpeg_polished"] = polished_any

    return manifest


def parse_args(argv: List[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="generate_sfx_pack.py",
        description=(
            "Deterministically synthesize a $0 copyright-free SFX + warm low-pass BGM pack "
            "(pop.wav, whoosh.wav, chime.wav, tick.wav, smash_cut.wav, bgm_bed.wav) "
            "using Python stdlib wave/math/struct + FFmpeg mastering."
        ),
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("/tmp/sfx_pack"),
        help="Target directory for synthesized .wav files (default: /tmp/sfx_pack).",
    )
    parser.add_argument(
        "--sample-rate",
        type=int,
        default=SAMPLE_RATE_DEFAULT,
        help=f"Output PCM sample rate in Hz (default: {SAMPLE_RATE_DEFAULT}).",
    )
    parser.add_argument(
        "--bgm-duration",
        type=float,
        default=32.0,
        help="Target duration in seconds for bgm_bed.wav seamless loop (rounded to 16s cycles, default: 32.0).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Deterministic PRNG seed for noise/air synthesis (default: 42).",
    )
    parser.add_argument(
        "--no-ffmpeg",
        action="store_true",
        help="Skip optional FFmpeg low-pass/limiter polish and output pure Python PCM WAVs.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON manifest to stdout.",
    )
    return parser.parse_args(argv)


def main(argv: List[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        manifest = generate_sfx_pack(
            out_dir=args.out_dir,
            sample_rate=args.sample_rate,
            bgm_duration=args.bgm_duration,
            seed=args.seed,
            use_ffmpeg=not args.no_ffmpeg,
        )
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(manifest, indent=2))
    else:
        print(
            f"OK: Generated {len(manifest['files'])} procedural WAVs in {manifest['out_dir']} "
            f"(sr={manifest['sample_rate']}Hz, ffmpeg_polished={manifest['ffmpeg_polished']})"
        )
        for name, info in manifest["files"].items():
            print(
                f"  - {name:<14} {info['duration_s']:6.3f}s | {info['channels']}ch "
                f"| {info['bytes']:,} bytes"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
