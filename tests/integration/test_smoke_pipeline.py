"""End-to-end 10-second Ubuntu CI integration smoke render, DOM geometry, and activity tests."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import cv2

from scripts.core.config_loader import find_repo_root, load_channel_config, load_episode_script
from scripts.render.ffmpeg_muxer import detect_video_encoder, mux_video_and_audio, probe_media
from scripts.render.opencv_compositor import measure_visual_activity_pct
from scripts.render.playwright_stage import (
    _build_base_plate_html,
    _build_overlay_html,
    _build_thumbnail_html,
    _build_type_c_html,
    launch_stage_browser,
    resolve_palette_colors,
)

DOM_OVERFLOW_AUDIT_JS = """
({ checkThumbSafeZone }) => {
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const issues = [];

  if (document.documentElement.scrollWidth > vw + 1) {
    issues.push(`doc scrollWidth ${document.documentElement.scrollWidth} > ${vw}`);
  }
  if (document.documentElement.scrollHeight > vh + 1) {
    issues.push(`doc scrollHeight ${document.documentElement.scrollHeight} > ${vh}`);
  }

  const textSelectors = 'h1, h2, .callout-pill, .stat-label, .text-zone, .chart-sub, .col-metric';
  for (const el of document.querySelectorAll(textSelectors)) {
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || parseFloat(cs.opacity || '1') === 0) continue;
    const rect = el.getBoundingClientRect();
    if (rect.width === 0 || rect.height === 0) continue;
    if (el.scrollWidth > el.clientWidth + 2) {
      issues.push(
        `${el.className || el.tagName} horizontal overflow: ${el.scrollWidth} > ${el.clientWidth}`
      );
    }
    if (el.scrollHeight > el.clientHeight + 2) {
      issues.push(
        `${el.className || el.tagName} vertical overflow: ${el.scrollHeight} > ${el.clientHeight}`
      );
    }
    if (rect.left < -1 || rect.top < -1 || rect.right > vw + 1 || rect.bottom > vh + 1) {
      issues.push(`${el.className || el.tagName} outside viewport: ${JSON.stringify(rect)}`);
    }
  }

  if (checkThumbSafeZone) {
    const safeX = vw * 0.78;
    const safeY = vh * 0.80;
    for (const sel of ['.text-zone', '.foreground-left', '.conflict-right']) {
      const el = document.querySelector(sel);
      if (!el) {
        issues.push(`missing ${sel}`);
        continue;
      }
      const r = el.getBoundingClientRect();
      if (r.left < -1 || r.top < -1 || r.right > vw + 1 || r.bottom > vh + 1) {
        issues.push(`${sel} clipped outside thumbnail: ${JSON.stringify(r)}`);
      }
      if (r.right > safeX && r.bottom > safeY) {
        issues.push(
          `${sel} enters bottom-right badge safe zone (${safeX}, ${safeY}): ${JSON.stringify(r)}`
        );
      }
    }
    const tz = document.querySelector('.text-zone').getBoundingClientRect();
    const fl = document.querySelector('.foreground-left').getBoundingClientRect();
    const overlapX = Math.max(0, Math.min(tz.right, fl.right) - Math.max(tz.left, fl.left));
    const overlapY = Math.max(0, Math.min(tz.bottom, fl.bottom) - Math.max(tz.top, fl.top));
    if (overlapX > 0 && overlapY > 0) {
      issues.push(`thumbnail .text-zone overlaps .foreground-left by ${overlapX}x${overlapY}`);
    }
  }
  return issues;
}
"""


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
    aus = a_streams[0]
    assert int(vs["width"]) == cfg.width
    assert int(vs["height"]) == cfg.height
    assert vs["pix_fmt"] == cfg.pixel_format
    num, den = vs["r_frame_rate"].split("/")
    fps_actual = float(num) / float(den)
    assert abs(fps_actual - float(cfg.fps)) < 0.05
    assert int(aus["sample_rate"]) == cfg.voice_profile.mastering.sample_rate_hz

    duration = float(probe["format"]["duration"])
    assert 8.0 <= duration <= 12.0
    v_dur = float(vs["duration"])
    a_dur = float(aus["duration"])
    assert v_dur >= a_dur - 0.05

    # Verify external soft subtitles, scene timings JSON & 3 polished thumbnails were exported
    assert (out_dir / "smoke_ep000_en.srt").is_file()
    assert (out_dir / "smoke_ep000_en.vtt").is_file()
    assert (out_dir / "audio" / "smoke_ep000_en_scene_timings.json").is_file()
    for tag in ("A", "B", "C"):
        assert (out_dir / "thumbnails" / f"smoke_ep000_thumb_{tag}.png").is_file()

    # Verify GATE-03 visual activity floor (>= 40%) across sampled frames
    act_dir = tmp_path / "activity_frames"
    act_dir.mkdir(parents=True, exist_ok=True)
    cap = cv2.VideoCapture(str(mp4_path))
    sampled: list[Path] = []
    frame_idx = 0
    step_frames = max(1, cfg.fps // 2)  # 0.5s intervals
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if frame_idx % step_frames == 0:
                fpath = act_dir / f"s_{frame_idx:05d}.png"
                cv2.imwrite(str(fpath), frame)
                sampled.append(fpath)
            frame_idx += 1
    finally:
        cap.release()
    activity_pct = measure_visual_activity_pct(sampled, threshold=2.0)
    assert activity_pct >= cfg.visual_style.sticky_academy_layering.min_visual_activity_pct


def test_playwright_dom_geometry_and_zero_overflow(tmp_path: Path) -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    ep = load_episode_script(
        repo_root / "episodes" / "_fixtures" / "smoke_ep000" / "script.json",
        repo_root=repo_root,
    )
    colors = resolve_palette_colors(ep, cfg)

    html_dir = tmp_path / "dom_audit"
    html_dir.mkdir(parents=True, exist_ok=True)

    with launch_stage_browser(cfg) as browser:
        # Audit scenes 1, 2, 3
        for scene in ep.scenes:
            checks: list[tuple[str, str, float]] = []
            if scene.motion_tier in {"type_A", "type_B"}:
                checks.append(
                    (
                        f"s{scene.scene_number}_base.html",
                        _build_base_plate_html(ep, scene, cfg, colors),
                        0.0,
                    )
                )
                checks.append(
                    (
                        f"s{scene.scene_number}_ov.html",
                        _build_overlay_html(ep, scene, cfg, colors),
                        2500.0,
                    )
                )
            elif scene.motion_tier == "type_C":
                checks.append(
                    (
                        f"s{scene.scene_number}_c.html",
                        _build_type_c_html(scene, cfg, colors, episode=ep),
                        2500.0,
                    )
                )
            for fname, html_doc, tick_ms in checks:
                ctx = browser.new_context(
                    viewport={"width": cfg.width, "height": cfg.height},
                    device_scale_factor=1,
                )
                try:
                    page = ctx.new_page()
                    html_file = html_dir / fname
                    html_file.write_text(html_doc, encoding="utf-8")
                    page.goto(html_file.resolve().as_uri(), wait_until="load")
                    page.evaluate(f"if (window.__SF_ON_TICK) window.__SF_ON_TICK({tick_ms});")
                    issues = page.evaluate(DOM_OVERFLOW_AUDIT_JS, {"checkThumbSafeZone": False})
                    assert not issues, f"{fname} DOM geometry issues: {issues}"
                finally:
                    ctx.close()

        # Audit all 3 thumbnails
        th = cfg.visual_style.thumbnails
        for idx, variant in enumerate(ep.packaging.variants):
            ctx = browser.new_context(
                viewport={"width": th.width, "height": th.height},
                device_scale_factor=1,
            )
            try:
                page = ctx.new_page()
                html_file = html_dir / f"thumb_{idx}.html"
                thumb_html = _build_thumbnail_html(ep, variant, cfg, colors)
                html_file.write_text(thumb_html, encoding="utf-8")
                page.goto(html_file.resolve().as_uri(), wait_until="load")
                issues = page.evaluate(DOM_OVERFLOW_AUDIT_JS, {"checkThumbSafeZone": True})
                assert not issues, f"Thumbnail {variant.variant_type} DOM issues: {issues}"
            finally:
                ctx.close()


def test_mux_video_and_audio_extends_short_video_instead_of_cutting_audio(tmp_path: Path) -> None:
    repo_root = find_repo_root()
    cfg = load_channel_config(repo_root=repo_root)
    enc = detect_video_encoder(cfg)

    short_mp4 = tmp_path / "short.mp4"
    long_wav = tmp_path / "long.wav"
    out_mp4 = tmp_path / "muxed.mp4"

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"color=c=white:s={cfg.width}x{cfg.height}:r={cfg.fps}:d=1.5",
            *enc,
            str(short_mp4),
        ],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            (
                f"sine=frequency=440:"
                f"sample_rate={cfg.voice_profile.mastering.sample_rate_hz}:duration=3.2"
            ),
            str(long_wav),
        ],
        check=True,
        capture_output=True,
    )

    mux_video_and_audio(short_mp4, long_wav, out_mp4, cfg, encoder_args=enc)
    probe = probe_media(out_mp4)
    v_streams = [s for s in probe["streams"] if s["codec_type"] == "video"]
    a_streams = [s for s in probe["streams"] if s["codec_type"] == "audio"]
    assert float(v_streams[0]["duration"]) >= 3.15
    assert float(a_streams[0]["duration"]) >= 3.15
