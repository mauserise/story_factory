#!/usr/bin/env python3
"""
hardware_profile.py — $0 Automatic Dual GPU/CPU Hardware Profiler for FFmpeg Rendering.

Probes available NVIDIA GPUs (0, 1, 2+), runs a 0.1s FFmpeg `h264_nvenc` smoke test,
inspects CPU core count, and checks RAM-backed `/dev/shm` free capacity (>= 2 GB) with
automatic fallback to `/tmp`.

Profiles:
  - GPU Enabled (NVENC):
      h264_nvenc -preset p4 -tune hq -rc vbr -cq 19 -b:v 0 -profile:v high -pix_fmt yuv420p
      + round-robin `-gpu 0` / `-gpu 1` distribution across parallel scene workers.
  - GPU Disabled (CPU Fallback):
      libx264 -preset fast -crf 18 -threads 0 -profile:v high -pix_fmt yuv420p
      + parallel scene workers sized for host CPU cores.

Zero external dependencies (Python 3.12 standard library only).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List, Optional, Tuple

SHM_DEFAULT_PATH = Path("/dev/shm")
SHM_MIN_FREE_BYTES = 2 * 1024 * 1024 * 1024  # Require >= 2 GB free in /dev/shm

NVENC_BASE_ARGS: Tuple[str, ...] = (
    "-c:v",
    "h264_nvenc",
    "-preset",
    "p4",
    "-tune",
    "hq",
    "-rc",
    "vbr",
    "-cq",
    "19",
    "-b:v",
    "0",
    "-profile:v",
    "high",
    "-pix_fmt",
    "yuv420p",
)

CPU_BASE_ARGS: Tuple[str, ...] = (
    "-c:v",
    "libx264",
    "-preset",
    "fast",
    "-crf",
    "18",
    "-threads",
    "0",
    "-profile:v",
    "high",
    "-pix_fmt",
    "yuv420p",
)


@dataclass
class HardwareProfile:
    mode: str  # "nvenc" | "cpu"
    encoder: str  # "h264_nvenc" | "libx264"
    gpu_count: int
    gpu_indices: List[int]
    gpu_names: List[str]
    cpu_count: int
    max_workers: int
    base_encoder_args: List[str]
    work_dir_root: str
    work_dir_is_ram: bool
    probe_note: str


def _require_binary(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise RuntimeError(f"Required binary '{name}' not found on PATH.")
    return path


def select_work_dir_root(
    min_free_bytes: int = SHM_MIN_FREE_BYTES,
    shm_path: Path = SHM_DEFAULT_PATH,
) -> Tuple[Path, bool]:
    """
    Prefer RAM-backed `/dev/shm` when present, writable, and >= min_free_bytes free
    (default 2 GB) to slash temporary clip disk I/O; otherwise fall back safely to `/tmp`.
    """
    try:
        if shm_path.is_dir() and os.access(shm_path, os.W_OK | os.X_OK):
            usage = shutil.disk_usage(shm_path)
            if usage.free >= min_free_bytes:
                return shm_path, True
    except OSError:
        pass
    return Path(tempfile.gettempdir()), False


def probe_nvidia_gpus() -> List[Tuple[int, str]]:
    """Query NVIDIA GPU indices and names via `nvidia-smi` when installed."""
    nvidia_smi = shutil.which("nvidia-smi")
    if not nvidia_smi:
        return []
    try:
        proc = subprocess.run(
            [nvidia_smi, "--query-gpu=index,name", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if proc.returncode != 0:
        return []

    gpus: List[Tuple[int, str]] = []
    for raw_line in proc.stdout.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        parts = [p.strip() for p in line.split(",", 1)]
        if parts and parts[0].isdigit():
            idx = int(parts[0])
            name = parts[1] if len(parts) > 1 and parts[1] else f"NVIDIA GPU {idx}"
            gpus.append((idx, name))
    return gpus


def probe_nvenc_device(
    gpu_index: Optional[int] = None,
    ffmpeg_bin: Optional[str] = None,
) -> Tuple[bool, str]:
    """Run a 0.1s FFmpeg `h264_nvenc` smoke test (optionally pinned to a specific GPU index)."""
    bin_path = ffmpeg_bin or _require_binary("ffmpeg")
    cmd: List[str] = [
        bin_path,
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        "color=c=black:s=256x256:d=0.1:r=30",
        "-c:v",
        "h264_nvenc",
    ]
    if gpu_index is not None:
        cmd += ["-gpu", str(gpu_index)]
    cmd += ["-f", "null", "-"]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError) as exc:
        return False, str(exc)
    return proc.returncode == 0, proc.stderr.strip()


def _compute_cpu_workers(cpu_count: int, workers_override: int = 0) -> int:
    if workers_override > 0:
        return workers_override
    return max(1, min(4, cpu_count))


def _compute_gpu_workers(gpu_count: int, workers_override: int = 0) -> int:
    if workers_override > 0:
        return workers_override
    # 2 concurrent NVENC sessions per GPU saturates Kaggle T4/T4x2 without hitting session limits
    return max(1, gpu_count * 2)


def detect_hardware_profile(
    preference: str = "auto",
    workers_override: int = 0,
    min_shm_free_bytes: int = SHM_MIN_FREE_BYTES,
    shm_path: Path = SHM_DEFAULT_PATH,
) -> HardwareProfile:
    """
    Auto-detect optimal FFmpeg render profile:
      - `preference="auto"`: probe GPUs + 0.1s NVENC smoke test; fallback cleanly to fast CPU libx264.
      - `preference="nvenc"`: require working NVENC (raise RuntimeError if unavailable).
      - `preference="cpu"`: skip NVENC probe and return peak CPU libx264 profile.
    """
    if preference not in ("auto", "nvenc", "cpu"):
        raise ValueError(f"Unsupported encoder preference '{preference}' (expected auto|nvenc|cpu)")

    cpu_count = max(1, os.cpu_count() or 1)
    work_root, is_ram = select_work_dir_root(min_free_bytes=min_shm_free_bytes, shm_path=shm_path)

    if preference == "cpu":
        return HardwareProfile(
            mode="cpu",
            encoder="libx264",
            gpu_count=0,
            gpu_indices=[],
            gpu_names=[],
            cpu_count=cpu_count,
            max_workers=_compute_cpu_workers(cpu_count, workers_override),
            base_encoder_args=list(CPU_BASE_ARGS),
            work_dir_root=str(work_root),
            work_dir_is_ram=is_ram,
            probe_note="CPU mode explicitly selected (--encoder cpu).",
        )

    ffmpeg_bin = _require_binary("ffmpeg")
    discovered = probe_nvidia_gpus()
    working_gpus: List[Tuple[int, str]] = []
    last_err = ""

    if discovered:
        for gpu_idx, gpu_name in discovered:
            ok, err = probe_nvenc_device(gpu_index=gpu_idx, ffmpeg_bin=ffmpeg_bin)
            if ok:
                working_gpus.append((gpu_idx, gpu_name))
            elif err:
                last_err = err
    else:
        ok, err = probe_nvenc_device(gpu_index=None, ffmpeg_bin=ffmpeg_bin)
        if ok:
            working_gpus.append((0, "NVIDIA NVENC GPU 0"))
        elif err:
            last_err = err

    if working_gpus:
        gpu_indices = [idx for idx, _ in working_gpus]
        gpu_names = [name for _, name in working_gpus]
        gpu_count = len(working_gpus)
        return HardwareProfile(
            mode="nvenc",
            encoder="h264_nvenc",
            gpu_count=gpu_count,
            gpu_indices=gpu_indices,
            gpu_names=gpu_names,
            cpu_count=cpu_count,
            max_workers=_compute_gpu_workers(gpu_count, workers_override),
            base_encoder_args=list(NVENC_BASE_ARGS),
            work_dir_root=str(work_root),
            work_dir_is_ram=is_ram,
            probe_note=f"NVENC smoke test passed on {gpu_count} GPU(s): {', '.join(gpu_names)}.",
        )

    if preference == "nvenc":
        raise RuntimeError(
            "Requested --encoder nvenc, but h264_nvenc probe failed on this machine: "
            f"{last_err or 'no working NVENC device detected'}"
        )

    return HardwareProfile(
        mode="cpu",
        encoder="libx264",
        gpu_count=0,
        gpu_indices=[],
        gpu_names=[],
        cpu_count=cpu_count,
        max_workers=_compute_cpu_workers(cpu_count, workers_override),
        base_encoder_args=list(CPU_BASE_ARGS),
        work_dir_root=str(work_root),
        work_dir_is_ram=is_ram,
        probe_note=(
            "NVENC unavailable; auto-selected peak CPU libx264 fallback"
            + (f" ({last_err.splitlines()[0]})" if last_err else ".")
        ),
    )


def encoder_args_for_worker(profile: HardwareProfile, worker_slot: int = 0) -> List[str]:
    """
    Build per-worker FFmpeg video encoder args.
    On GPU hosts, distributes parallel jobs round-robin across working GPU indices via `-gpu <idx>`.
    """
    args = list(profile.base_encoder_args)
    if profile.mode == "nvenc" and profile.gpu_indices:
        gpu_idx = profile.gpu_indices[worker_slot % len(profile.gpu_indices)]
        # Insert `-gpu <idx>` right after `-c:v h264_nvenc`
        insert_at = 2 if len(args) >= 2 and args[0] == "-c:v" else len(args)
        args[insert_at:insert_at] = ["-gpu", str(gpu_idx)]
    return args


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="hardware_profile.py",
        description=(
            "Auto-detect GPU (NVENC) vs CPU (libx264) FFmpeg render profile, GPU count, "
            "worker concurrency, and RAM-backed /dev/shm temp directory eligibility."
        ),
    )
    parser.add_argument(
        "--encoder",
        choices=("auto", "nvenc", "cpu"),
        default="auto",
        help="Encoder preference: auto probes h264_nvenc with CPU fallback (default: auto).",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=0,
        help="Optional parallel worker override (0 = auto based on GPU/CPU count).",
    )
    parser.add_argument(
        "--min-shm-gb",
        type=float,
        default=2.0,
        help="Minimum free GB required in /dev/shm before falling back to /tmp (default: 2.0).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON profile to stdout.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    try:
        min_bytes = max(0, int(round(args.min_shm_gb * 1024 * 1024 * 1024)))
        profile = detect_hardware_profile(
            preference=args.encoder,
            workers_override=args.workers,
            min_shm_free_bytes=min_bytes,
        )
        if args.json:
            print(json.dumps(asdict(profile), indent=2))
        else:
            shm_tag = "RAM (/dev/shm)" if profile.work_dir_is_ram else "disk fallback"
            print(
                f"HARDWARE PROFILE | mode={profile.mode} | encoder={profile.encoder} | "
                f"gpus={profile.gpu_count} ({profile.gpu_indices}) | cpus={profile.cpu_count} | "
                f"workers={profile.max_workers} | work_dir={profile.work_dir_root} [{shm_tag}]"
            )
            print(f"  args: {' '.join(profile.base_encoder_args)}")
            print(f"  note: {profile.probe_note}")
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
