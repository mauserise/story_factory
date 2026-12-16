"""End-to-end 10-second Ubuntu CI integration smoke render test."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from scripts.core.config_loader import find_repo_root, load_channel_config
from scripts.render.ffmpeg_muxer import probe_media


def test_smoke_pipeline_end_to_end(tmp_path: Path) -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    smoke_ep = repo_root / cfg.channel_profile.naming_convention.smoke_fixture_dir

    dry = subprocess.run(
        [sys.executable, "-m", "scripts.cli", "--dry-run", "--episode", str(smoke_ep)],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=False,
    )
    assert dry.returncode == 0, dry.stderr
    dry_json = json.loads(dry.stdout)
    assert dry_json["episode_id"] == "smoke_ep000"
    assert dry_json["total_duration_sec"] == 10.0

    out_dir = tmp_path / "smoke_out"
    res = subprocess.run(
        [
            sys.executable,
            "-m",
            "scripts.cli",
            "--smoke",
            "--episode",
            str(smoke_ep),
            "--out-dir",
            str(out_dir),
        ],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, f"STDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"

    mp4_path = out_dir / "smoke_ep000.mp4"
    assert mp4_path.is_file()

    probe = probe_media(mp4_path)
    streams = probe["streams"]
    v_streams = [s for s in streams if s.get("codec_type") == "video"]
    a_streams = [s for s in streams if s.get("codec_type") == "audio"]
    assert len(v_streams) == 1
    assert len(a_streams) == 1

    vs = v_streams[0]
    assert int(vs["width"]) == cfg.width
    assert int(vs["height"]) == cfg.height
    assert vs["pix_fmt"] == cfg.pixel_format
    num, den = vs["r_frame_rate"].split("/")
    fps_actual = float(num) / float(den)
    assert abs(fps_actual - float(cfg.fps)) < 0.05

    duration = float(probe["format"]["duration"])
    assert 8.0 <= duration <= 12.0

    # Verify external soft subtitles & 3 polished thumbnails were exported
    assert (out_dir / "smoke_ep000_en.srt").is_file()
    assert (out_dir / "smoke_ep000_en.vtt").is_file()
    for tag in ("A", "B", "C"):
        assert (out_dir / "thumbnails" / f"smoke_ep000_thumb_{tag}.png").is_file()
