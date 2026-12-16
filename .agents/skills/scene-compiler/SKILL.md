---
name: scene-compiler
description: Compiles validated story_factory episode JSON timelines into headless Playwright 2D incremental layers (Type A/C/D), OpenCV subpixel Ken Burns clips (Type B), and stream-copied FFmpeg MP4 renders on Ubuntu Linux or Kaggle T4. Don't use for script writing (use 01_writer_hook.md) or TTS synthesis/loudness mastering (use tts-adapter instead).
license: MIT
compatibility: Python 3.12+, Ubuntu 24.04 Linux / Kaggle T4 x2, Playwright 1.58.0 Chromium, OpenCV, Pillow, FFmpeg
metadata:
  owner: story_factory
  stage: render_compile
allowed-tools: Bash Read Write Edit
---

# Scene Compiler Skill (`scene-compiler`)

Compile unified episode timelines (`episodes/epNNN_slug/script.json`) into zero-wobble, zero-alpha-bug 16:9 programmatic 2D scenes and final concatenated MP4s strictly from `ChannelConfig`.

## Prerequisites (Inspect Before Running)

1. Run `python3 scripts/validate_build.py episodes/epNNN_slug --check` first; abort if validation fails.
2. Check CLI flags via black-box `--help` before executing:
   ```bash
   python3 -m scripts.cli --help
   ```
3. Verify all render parameters (`1920x1080`, `30 fps`, `yuv420p`, Rough.js numeric seed) load from `@config/visual_style.json` via `ChannelConfig` — never pass hardcoded magic numbers.
4. Confirm mastered audio + `word_timestamps` from `tts-adapter` are locked before compiling visual timing ("See It, Then Hear Why").

## Step-by-Step Execution Procedure

### Step 1: Dry-Run Timeline & Layer Math Verification
```bash
python3 -m scripts.cli --dry-run --episode episodes/epNNN_slug
```
Confirm:
- Total duration clears `>= 8:05` (target `12:00–16:00`), or `10s` for `smoke_ep000`.
- Incremental visual micro-updates fire every `1.5–3.0s` in `0:00–0:20` and `3.0–6.0s` in body (`>= 40%` visual activity).
- `consecutive_same_type == 0`, `type_D_count <= 3`, `type_D_gap >= 25` scenes, and zero burned-in full-sentence subtitles.

### Step 2: Programmatic 2D Scene Rendering (4-Tier Stack)
- **Playwright Launch Invariants (Type A / C / D):**
  - Launch inside `with sync_playwright() as p:` with `channel="chromium"` and `args=["--no-sandbox", "--disable-dev-shm-usage"]`.
  - Close contexts in `finally:` and recycle browser instances per scene batch.
  - Inject virtual JS clock via `page.add_init_script()` overriding `performance.now` and `requestAnimationFrame`; pause animations via `document.getAnimations()` and step `a.currentTime` by exact `1000 / fps` ms per frame.
  - Pass `page.screenshot(type="png", omit_background=True)` with injected `html, body { background: transparent !important; }`; NEVER pass `animations="disabled"`.
  - Lock fixed numeric seed in `Rough.js` / `Rough Notation` (no boil wobble); snap finished CSS transforms to static SVG paths.
- **Type B (OpenCV Subpixel Ken Burns):**
  - Render via `cv2.warpAffine` (`float32` cubic-eased matrix, `INTER_CUBIC` or `INTER_LANCZOS4`) piped raw to FFmpeg (`0.00 px` jitter; never stock FFmpeg `zoompan`).
- **Type A Alpha Compositing:**
  - Place `-framerate <fps>` BEFORE `-i` on numbered RGBA PNGs (or `-c:v libvpx-vp9` BEFORE `-i` on VP9 alpha WebM).
  - Apply `-filter_complex "[1:v]format=yuva420p[ov];[0:v][ov]overlay=format=auto:eof_action=pass"`.
  - Immediately delete temporary RGBA PNG sequences after each scene encodes to protect Kaggle's `20 GB` `/kaggle/working` cap.

### Step 3: NVENC Preflight, Per-Scene Encode & Stream-Copy Concat
1. Run NVENC preflight:
   ```bash
   ffmpeg -f lavfi -i testsrc2=duration=1 -c:v h264_nvenc -f null -
   ```
   - Exit `0`: encode scenes with `-c:v h264_nvenc -preset p4 -rc vbr -cq 21 -pix_fmt yuv420p -movflags +faststart`.
   - Non-zero: fall back to `-c:v libx264 -crf 19 -preset medium -pix_fmt yuv420p -movflags +faststart`.
2. Verify every scene MP4 shares identical resolution, `fps`, `yuv420p`, and codec, then concatenate losslessly:
   ```bash
   ffmpeg -f concat -safe 0 -i /tmp/list.txt -c copy /tmp/final_video.mp4
   ```

### Step 4: Thumbnail Render & $0 Python Post-Polish
- Render all 3 variants (A/B/C) at `1280×720` from unified packaging JSON via Playwright (`channel="chromium"`).
- Run automated `Pillow` / `OpenCV` polish (subtle S-curve contrast boost, Unsharp Mask sharpening, focal saturation lift) and verify legibility at `168×94 px`.

### Step 5: Optional Vertical Shorts Extraction (Only If Explicitly Requested)
```bash
python3 scripts/render_vertical.py --episode episodes/epNNN_slug --help
```
Recompose `30–45s` self-contained paradox natively for `9:16` — NEVER blind-crop `16:9`.

## Verification & Clean Tree Check
- Confirm zero `.mp4`, `.wav`, or `.png` outputs remain inside the Git working tree (`git status -s`).
- Record Kaggle Dataset slugs and SHA-256 hashes inside `episodes/epNNN_slug/render_manifest.json`.
