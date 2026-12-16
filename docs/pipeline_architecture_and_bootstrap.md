# Pipeline Architecture, <30-Minute Bootstrap & Anti-Patterns Reference

On-demand engineering reference documenting thin-client compute topology, template repository setup, Top 10 solo AI-agent anti-patterns, and approved `$0` commercial-use licenses.

---

## 1. Thin-Client Compute Topology (`$0–$10/Month` Stack)

A `4 GB RAM` Windows laptop cannot safely run headless Chromium, neural TTS, and video encoding locally (10 concurrent Playwright tabs consume `~1.1 GB RAM` on Linux; even a single headless Chrome instance consumes several hundred MB RAM plus CPU spikes; neural TTS weights + runtime heap exhaust 4 GB RAM).

| Execution Tier | Verified Hardware & Quotas | Cost & Quota Rules | Assigned Workload |
| :--- | :--- | :--- | :--- |
| **Local Control Plane** | 4 GB RAM Windows laptop | `$0/month` | `gh` CLI repo creation, lightweight JSON/MD edits, PR review, `kaggle kernels push` |
| **Cloud Dev & Agent VM** | Google Antigravity Remote Agents (Ubuntu 24.04, 2 vCPU, ~7.8 GiB RAM, ~85 GiB disk) | Cloud-managed via `.agents/environment.json` | Code edits, `validate_build.py`, unit tests, Git/PR automation, `/tmp` synthetic tests |
| **CI & Validation Gate** | GitHub Actions `ubuntu-slim` (1 vCPU) & `ubuntu-latest` (2-core x64) | Public: free unlimited. Private (GitHub Free): `$12/mo` compute (`2,000` `ubuntu-latest` min @ `$0.006/min` OR `6,000` `ubuntu-slim` min @ `$0.002/min`) + `500 MB` artifact storage + `10 GB` cache | Consolidated single-job lint, schema validation, unit tests, 10s smoke render on `smoke_ep000` |
| **Heavy Render Worker** | Kaggle Notebooks T4 x2 (`2× T4 GPU`, 4 vCPU, 29 GB RAM) or CPU (4 vCPU, 30 GB RAM) | `$0/month`; 12-hr max session, 30+ weekly GPU hrs, `20 GB` `/kaggle/working`, `200 GB` private Datasets (max `50` top-level files/dataset) | Headless Playwright capture, Chatterbox 500M / Multilingual TTS + timestamps, OpenCV compositing, FFmpeg EBU R128 mastering & muxing |

---

## 2. `< 30-Minute` Template Repository Pattern

Once all CI gates pass, enable **Template repository** in GitHub Settings, pairing it with idempotent `scripts/bootstrap/init_project.py`, pinned `requirements-render.txt` & `apt-packages.txt`, and frozen `episodes/_fixtures/smoke_ep000/script.json`:

1. **Instantiate Template (Minutes 0–2):** Run `gh repo create <new-channel> --template <owner>/<template-repo> --private --clone` (or attach directly to a Google Antigravity Cloud Project auto-bootstrapped via `.agents/environment.json`).
2. **Parameterize via Bootstrap Script (Minutes 2–8):** Execute `python3 scripts/bootstrap/init_project.py --channel "<Name>" --niche "<slug>" --aspect "16:9"`. Validates inputs against `config/schemas/`, writes fresh `config/*.json`, resets channel thesis in `AGENTS.md`, purges prior `episodes/ep*` while preserving `episodes/_fixtures/smoke_ep000/`, and stamps a fresh Kaggle Dataset slug into manifest templates.
3. **Verify Linux Environment in CI (Minutes 8–18):** Push initial commit to trigger `.github/workflows/ci-gate.yml` (`ubuntu-slim` pure-Python checks + `ubuntu-latest` 10s smoke test with `apt-packages.txt`, `requirements-render.txt`, `playwright install chromium`, deterministic `TTSAdapter` stub).
4. **Validate Kaggle Render Worker (Minutes 18–30):** Link new private Kaggle Dataset holding zipped font packs and Chatterbox weights (`< 50` top-level files), dispatch via `kaggle kernels push` in `--smoke` / `--preview-sec 30` mode, and verify `0:00–0:20` Mute Autoplay + `-14 LUFS` audio + `.srt` soft-subtitle alignment before authoring `ep001`.
5. **Prevent Template Rot:** `.github/workflows/template-verify.yml` runs `init_project.py` inside `/tmp/test_clone` on every engine PR and executes `scripts/validate_build.py` + `pytest tests/unit/` against the generated skeleton.

---

## 3. Top 10 Anti-Patterns in Solo AI-Agent Repositories

| # | Anti-Pattern | Failure Mode | Exact Structural Fix (`story_factory`) |
| :--- | :--- | :--- | :--- |
| 1 | **Hardcoded Magic Numbers** | Agents bake `1920x1080`, `24fps`, or margin offsets into render modules; switching formats silently crops visuals. | Store all geometry (`1920x1080`), FPS (`30`), colors, and pacing limits in `config/*.json`; reject PRs bypassing `ChannelConfig`. |
| 2 | **Unvalidated Script & Config Schemas** | Malformed `script.json` crashes a Kaggle T4 job 15 minutes into rendering. | Validate all configs, sharded banks, and episode JSONs against Draft 2020-12 `config/schemas/*.schema.json` in `scripts/validate_build.py`. |
| 3 | **Monolithic Rule Prompts** | A 1,500-line rules file bloats context, causes missed constraints, and triggers 24 KB truncation. | Enforce compact root `AGENTS.md`, flat `.agents/rules/*.md` `< 16 KB` each with YAML triggers, sharded `config/` data banks `< 16 KB`, and `SKILL.md <= 500 lines`. |
| 4 | **No `--dry-run` or Smoke Mode** | Agents cannot test changes without full renders, causing untested PRs and wasted GPU quota. | Maintain `cli.py --dry-run` (schema + timeline math), `cli.py --smoke` (10s CI render on `smoke_ep000`), and `--preview-sec 30` (Kaggle Mute Test). |
| 5 | **Dirty Trees & Committed Binaries** | Agents commit `.mp4`, `.wav`, or frame dumps; repo balloons and breaks 4 GB Windows checkouts. | Block media binaries in `.gitignore`, enforce clean tree checks in `validate_build.py`/CI, store heavy assets in zipped private Kaggle Datasets. |
| 6 | **Playwright Headless/Headed Binary Drift** | Separate `chrome-headless-shell` and full Chromium binaries cause font/canvas rendering differences. | Always pass `channel="chromium"` (new headless mode) in `scripts/render/playwright_stage.py`. |
| 7 | **Leaking Browsers & Oversubscribed TTS Threads** | `.start()` without cleanup leaks zombie Chromium processes; multi-threaded ONNX TTS on 2-core CPUs drops throughput ~45%. | Always use `with sync_playwright() as p:`, `finally:` context cleanup, browser recycling per scene batch, and `num_threads=1` on CPU sub-workers. |
| 8 | **Cross-OS Visual Regression Baselines** | Windows snapshots fail pixel diffs on Ubuntu Linux CI due to OS-level font rasterization differences. | Generate and compare ALL Playwright visual baselines strictly inside Ubuntu Linux CI or Kaggle containers. |
| 9 | **Vendor-Locked or Unlicensed TTS Voices** | Tight coupling breaks CI fallbacks; cloning real voices violates YouTube Likeness & EU AI Act rules. | Abstract behind `TTSAdapter -> (wav_path, word_timestamps)`; use MIT Chatterbox 500M (generic non-cloned voice, PerTh preserved) & Chatterbox Multilingual in production + deterministic stub in CI. |
| 10 | **Runaway Private-Repo CI Spend** | Parallel pushes, split 15s jobs, and 90-day MP4 artifacts drain GitHub's `$12/mo` compute and `500 MB` storage. | Enable `concurrency: cancel-in-progress: true`, consolidate checks into 1 job, run pure Python on `ubuntu-slim`, set `retention-days: 1`. |

---

## 4. Approved `$0` Commercial-Use Visual Stack & License Audit

| Pipeline Role | Approved `$0` Tool / Library | Verified License & Watermark Status | Banned Tools / License Traps |
| :--- | :--- | :--- | :--- |
| Type A Overlays, Incremental Layers & Type D Cards | Headless Playwright (`channel="chromium"`) + `Rough.js` + `Rough Notation` | MIT (`$0` commercial use, `0` watermark, no attribution required) | Remotion (excluded Node/React footprint), Jitter (`720p` watermark), Lottielab (free watermark/HD cap), Rive (free splash screen), `excalidraw-animate` (unreliable WebM) |
| Type B Subpixel Ken Burns | OpenCV `cv2.warpAffine` (`float32`) + FFmpeg | Open-source Python/FFmpeg (`0.00 px` wobble, `0` watermark) | Stock FFmpeg `zoompan` without upscale (integer-truncation shudder) |
| Type C Kinetic Diagrams | Headless Playwright + SVG `stroke-dashoffset` (`Rough.js` / `Vivus`) | MIT (`0` watermark, zero Cairo/Pango/LaTeX overhead) | Manim CE (excluded extra Cairo/Pango stack), GUI desktop editors (After Effects, Premiere, CapCut, DaVinci Resolve), paid stock templates (Placeit, VideoHive) |
| Thumbnail Polish | Python `Pillow` + `OpenCV` | Open-source (`$0`, automated headless polish) | Manual browser editors (`Pixlr.com`), paid desktop suites |
