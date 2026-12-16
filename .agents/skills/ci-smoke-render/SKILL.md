---
name: ci-smoke-render
description: Executes deterministic pre-render validation (scripts/validate_build.py), 10-second Ubuntu CI smoke renders on episodes/_fixtures/smoke_ep000, and Kaggle 30-second Preview Mute Autoplay checks without wasting GPU quota. Don't use for full 12-16 min Kaggle episode rendering (use scene-compiler) or production Chatterbox TTS mastering (use tts-adapter instead).
license: MIT
compatibility: Python 3.12+, Ubuntu 24.04 Linux (GitHub Actions / Antigravity Remote Agents / Kaggle)
metadata:
  owner: story_factory
  stage: validation_smoke
allowed-tools: Bash Read
---

# CI Smoke Render & Pre-Flight Validation Skill (`ci-smoke-render`)

Verify every PR, config edit, and episode timeline deterministically before committing or dispatching heavy Kaggle T4 GPU renders.

## Step-by-Step Verification Procedure

### Step 1: Pure-Python Syntax, Lint & Unified Build Validation (0 GPU Cost)
Run the consolidated verification command and require exit code `0`:
```bash
python3 -m py_compile scripts/*.py \
  && ruff check scripts/ tests/ \
  && python3 scripts/validate_build.py episodes/ --check \
  && pytest tests/unit/ -q
```
Confirm `scripts/validate_build.py` checks:
- All `config/*.json`, `config/study_bank/*.json`, and `config/topic_roadmap/*.json` validate cleanly against Draft 2020-12 schemas in `config/schemas/`.
- Zero hardcoded magic numbers in `scripts/` bypassing `ChannelConfig`.
- Episode JSON obeys lowercase `epNNN_slug` naming, includes `brief.md`, valid `study_id` links, non-advisory firewall, zero banned clichés, zero `0:00–0:30` logos/stings, Scene 1 Thumbnail Mirror lock (`thumb_color_palette` + `thumb_key_prop`), `1.5–3.0s` opening / `3.0–6.0s` body incremental visual micro-updates, `>= 40%` visual activity, 3 thumbnail variants (A/B/C) with `<= 3 words`, zero title duplication, explicit zones, and Act-3 structure with zero banned closing cues.

### Step 2: Deterministic 10-Second Linux Smoke Render (`smoke_ep000`)
Execute inside Ubuntu Linux CI or Antigravity Remote Agent VM (never on 4 GB Windows):
```bash
python3 -m scripts.cli --smoke --episode episodes/_fixtures/smoke_ep000 --output-dir /tmp/smoke_out
```
Verify:
- Uses `channel="chromium"` with `args=["--no-sandbox", "--disable-dev-shm-usage"]`, `with sync_playwright() as p:`, and `finally:` context cleanup.
- Uses the deterministic `TTSAdapter` CI smoke audio stub (zero Kokoro/Piper production coupling, zero heavy GPU weights required).
- Output `/tmp/smoke_out/smoke_ep000.mp4` matches `ChannelConfig` (`1920x1080`, `30 fps`, `yuv420p`) and passes `pytest tests/integration/test_smoke_pipeline.py`.
- All GitHub Actions diagnostic artifacts (`smoke_ep000.mp4`, Playwright traces) enforce `retention-days: 1`.

### Step 3: Kaggle 30-Second Preview Gate (Pre-Full-Render)
Before launching a full `12:00–16:00` render via `kaggle kernels push`:
1. Dispatch `--preview-sec 30` headless on Kaggle for `episodes/epNNN_slug`.
2. Inspect `0:00–0:20` at **`0%` volume (Mute Autoplay Test)** and confirm Frame 1 Thumbnail Mirror + `1.5–3.0s` incremental visual momentum + zero `CUT_OR_UPGRADE` dead seconds.

### Step 4: Clean Working Tree Check
```bash
git status -s
```
Confirm zero `.mp4`, `.wav`, `.png`, or temporary `/tmp` artifacts leaked into the Git repository.
