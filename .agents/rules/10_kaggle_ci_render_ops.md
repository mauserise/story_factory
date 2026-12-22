---
trigger: glob
globs: "scripts/render/**, .github/workflows/**, requirements-render.txt, apt-packages.txt"
description: Kaggle T4 x2 render worker rules, zero-wobble/zero-alpha-bug Playwright & FFmpeg compositing specs, NVENC preflight with CPU fallback, and GitHub Actions private-repo cost-guard rules.
---

# Kaggle Render Worker & GitHub Actions CI Operations

Read resolution (`1920x1080`), frame rate (`30 fps`, strictly `> 25 fps`), pixel format (`yuv420p`), and encoding targets dynamically from `@config/visual_style.json` via `ChannelConfig`. NEVER hardcode geometry or FPS literals in render scripts.

---

## 1. GitHub Actions CI Cost-Guard Rules (Private-Repo Safe)

- **Verified Quota Baseline:** Public repos get free unlimited standard minutes. Private repos on GitHub Free include **$12/month** compute (`2,000` `ubuntu-latest` min @ `$0.006/min` OR `6,000` `ubuntu-slim` min @ `$0.002/min`) + **500 MB** shared artifact/Packages storage (`$0.25/GB-month` above 500 MB) + **10 GB** cache.
- **Mandatory Concurrency Cancellation:** Failed runs, reruns, and superseded pushes all draw from the `$12/month` budget. EVERY workflow MUST declare:
  ```yaml
  concurrency:
    group: "${{ github.workflow }}-${{ github.ref }}"
    cancel-in-progress: true
  ```
- **Single-Job Consolidation:** Every GitHub Actions job rounds up to the next whole minute. Consolidate `ruff check`, `scripts/validate_build.py`, and pure-Python `tests/unit/` as sequential steps inside **one job** (1 billed minute instead of 3 separate 15s jobs = 3 billed minutes). Run pure-Python validation jobs on `ubuntu-slim`.
- **10-Second Integration Smoke Gate:** Run `python3 -m scripts.cli --smoke --episode episodes/_fixtures/smoke_ep000` on `ubuntu-latest` after installing `apt-packages.txt` (`ffmpeg`), `requirements-render.txt` (`playwright==1.58.0`, `opencv-python`, `Pillow`), and `playwright install chromium`. Use `channel="chromium"` and the deterministic `TTSAdapter` CI smoke audio stub.
- **Artifact Storage Cap (`retention-days: 1`):** Artifact storage accrues hourly in GB-hours and deleting an artifact later does **not** erase already-accrued GB-hours. All diagnostic smoke MP4s and Playwright traces MUST specify `retention-days: 1`.
- **Ubuntu-Only Visual Baselines:** Generate and diff all Playwright visual regression baselines strictly on Ubuntu Linux CI or Kaggle — never Windows.
- **Template Rot Prevention:** `.github/workflows/template-verify.yml` MUST execute `scripts/bootstrap/init_project.py` inside `/tmp/test_clone` on every engine PR and run `scripts/validate_build.py` + `pytest tests/unit/` against the generated skeleton.

---

## 2. Kaggle Notebooks T4 x2 Render Worker Rules

- **Verified Limits:** T4 x2 (`2× T4 GPU`, 4 vCPU, 29 GB RAM) or CPU (4 vCPU, 30 GB RAM), `$0/month`, 12-hour max session, 30+ weekly GPU hours, **20 GB `/kaggle/working` disk cap**, **200 GB private Datasets** (max **50 top-level files** per dataset).
- **Headless Batch Dispatch ONLY:** Launch full renders via `kaggle kernels push` or `Save & Run All` — NEVER idle inside interactive GPU editor sessions (idle timeout is 20 min while editing, 60 min interactive, wasting weekly GPU quota). Switch accelerator to `None` during non-GPU scripting.
- **Zero-Binary Repo Pull + Zipped Datasets:** Kaggle notebooks pull the latest `scripts/` and `config/` from the GitHub repository URL. Mount heavy binaries (Chatterbox 500M / Multilingual weights, font packs) from private Kaggle Datasets bundled inside ZIP archives so every dataset stays strictly under the 50 top-level file limit. Record dataset slugs and SHA-256 hashes in `episodes/epNNN_slug/render_manifest.json`.
- **Kaggle 30-Second Preview Gate:** Before dispatching a full `12:00–16:00` episode render, run a 30-second preview render and verify the `0:00–0:20` **Mute Autoplay Test** (0% volume) confirms visual mirror + incremental visual momentum.
- **20 GB Disk Hygiene:** Purge temporary RGBA PNG frame sequences immediately after each scene encodes to MP4.

---

## 3. Zero-Wobble, Zero-Alpha-Bug Playwright & FFmpeg Specs

### A. Container-Safe Chromium & Deterministic Virtual Clock (Type A / C / D)
1. Launch Chromium with `channel="chromium"` and `args=["--no-sandbox", "--disable-dev-shm-usage"]` inside `with sync_playwright() as p:` (prevents root-container sandbox errors and 64 MB `/dev/shm` crashes). Close contexts in `finally:` and recycle browsers per scene batch.
2. **Never real-time screen-record** (causes frame drops and judder). Inject a virtual JS clock via `page.add_init_script()` overriding `performance.now` and `requestAnimationFrame`. Pause all Web/CSS animations via `document.getAnimations()` and step `a.currentTime` deterministically by exact `1000 / fps` ms (e.g., `1000 / 30` ms from `ChannelConfig`) before capturing each frame.
3. **Prevent White-Box Transparency Bug:** Pass `page.screenshot(type="png", omit_background=True)` AND explicitly inject `html, body { background: transparent !important; }`. NEVER pass `animations="disabled"` during sequence capture.
4. **Zero Wobble & Crisp Strokes:** Lock a single fixed numeric seed (from `config/visual_style.json`) in `Rough.js` / `Rough Notation` and disable multi-frame "boil" alternation. Release finished CSS transform animations (`fill: backwards` or snap to static SVG paths) to prevent Chromium stroke-edge softening.

### B. FFmpeg Alpha Compositing (Zero Alpha Stripping)
- **NEVER** export transparent overlays as H.264/MP4 (H.264 strips the alpha channel).
- Composite numbered RGBA PNG sequences directly, placing `-framerate <fps>` (e.g., `-framerate 30`) **BEFORE `-i`** so FFmpeg does not silently default to `25 fps`.
- For reusable transparent overlays, encode as VP9 alpha WebM (`-c:v libvpx-vp9 -pix_fmt yuva420p`) and pass `-c:v libvpx-vp9` **BEFORE `-i`** on decode.
- Always enforce explicit alpha format conversion in `-filter_complex`:
  ```text
  [1:v]format=yuva420p[ov];[0:v][ov]overlay=format=auto:eof_action=pass
  ```

### C. Zero-Wobble Subpixel Ken Burns (Type B)
- **BAN stock FFmpeg `zoompan`** (integer-only cropping causes alternating `0, 0, 1 px` shudder; upscaling via `scale=8000:-2` wastes ~144 MB/frame RAM).
- Compute cubic-eased `float32` affine transforms in OpenCV (`cv2.warpAffine` with `cv2.INTER_CUBIC` or `cv2.INTER_LANCZOS4`) for `0.00 px` quantization jitter and pipe raw frames directly to FFmpeg. Avoid fast pans at `<= 25 fps` (strobes).

### D. NVENC Preflight, Fallback & Stream-Copy Concat
1. **NVENC Preflight (Mandatory before assuming GPU encoding):**
   ```bash
   ffmpeg -f lavfi -i testsrc2=duration=1 -c:v h264_nvenc -f null -
   ```
   - If exit code `0` (GPU encode available):
     `-c:v h264_nvenc -preset p4 -rc vbr -cq 21 -pix_fmt yuv420p -movflags +faststart`
   - If non-zero (CPU fallback):
     `-c:v libx264 -crf 19 -preset medium -pix_fmt yuv420p -movflags +faststart`
2. **Per-Scene Export + Zero-Re-Encode Concat:** Export every scene with identical `ChannelConfig` resolution (`1920x1080`), frame rate (`30 fps`), pixel format (`yuv420p`), and codec, then concatenate losslessly:
   ```bash
   ffmpeg -f concat -safe 0 -i list.txt -c copy final.mp4
   ```

### E. Headless Runtime & TTS Hygiene
- **Prevent Binary Drift:** ALWAYS pass `channel="chromium"` in `scripts/render/playwright_stage.py` so headless CI and Kaggle match full Chromium font/canvas rasterization instead of `chrome-headless-shell`. Set explicit action timeouts and recycle browser instances per scene batch to prevent zombie Chromium leaks.
- **TTS Abstraction & Thread Pinning:** Abstract all speech synthesis behind `scripts/tts/base.py` (`TTSAdapter -> (wav_path, word_timestamps)`). Pin `num_threads=1` per TTS/ONNX CPU worker process where applicable (~45% contention loss on 2-core CPUs otherwise).
- **Dry-Run & Smoke Modes:** Maintain `python3 -m scripts.cli --dry-run` (schema + timeline math) and `python3 -m scripts.cli --smoke --episode episodes/_fixtures/smoke_ep000` (10s CI render).
