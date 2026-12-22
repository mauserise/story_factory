---
trigger: always_on
description: Standing engineering guardrails for story_factory covering engine/data separation, zero hardcoded constants, zero binaries in Git, approved stack, deterministic verification, and clean PR discipline.
---

# Repository Engineering Guardrails (Always-On)

## 1. Deterministic Compiler & Separation of Concerns

- **Engine vs. Data Boundary:** Modules under `scripts/` MUST stay immutable relative to individual episodes. Engine updates must never require editing `episodes/ep*`; new channels/styles change only `config/*.json`.
- **Zero Hardcoded Magic Numbers:** NEVER bake geometry, FPS, colors, stroke widths, margins, URLs, voice IDs, or pacing thresholds into `scripts/`. Access all runtime config via `ChannelConfig` (`scripts/core/config_loader.py`).
- **Single Source of Truth:** NEVER duplicate runtime constants in Markdown prose. Point agents to `@config/*.json` programmatically.
- **Mechanical Enforcement:** Convert recurring review findings into deterministic checks in `scripts/validate_build.py` (or `audit_visuals.py` / `audit_dom.py`) enforced by CI.
- **Unified JSON & Naming:** Keep script, timeline, layers, and packaging in `episodes/epNNN_slug/script.json` (no parallel `scenes.csv`). Use lowercase underscore IDs everywhere (`episodes/ep001_slug/`, `episodes/_fixtures/smoke_ep000/`, glob `episodes/ep*`).

## 2. Zero Binaries in Git & Approved Stack

- **Zero Media Binaries:** Block `.mp4`, `.wav`, `.png` dumps, font packs, and TTS weights in `.gitignore` and CI. The only permitted fixture in Git is `episodes/_fixtures/smoke_ep000/script.json`.
- **Kaggle Asset Provenance:** Store heavy binaries in private Kaggle Datasets (ZIP archives under the 50 top-level file cap) and track slugs + SHA-256 hashes in `episodes/epNNN_slug/render_manifest.json`.
- **Approved Stack:** Headless Python + Playwright (`channel="chromium"`) + FFmpeg + OpenCV (`cv2.warpAffine`) + Pillow + `Rough.js`/`Rough Notation`/`Vivus` inside HTML templates + Chatterbox behind `TTSAdapter`.
- **Banned Tools:** Remotion, Manim CE, Pixlr.com, Placeit/VideoHive, GUI desktop editors (DaVinci/AE/Premiere/CapCut), Jitter, Lottielab, Rive free, `excalidraw-animate`, and stock FFmpeg `zoompan`.

## 3. Runtime & Customization Pointers

- **Playwright, FFmpeg, CI & TTS Runtime Hygiene** (`channel="chromium"`, `num_threads=1`, `--dry-run`/`--smoke`, Linux-only baselines): see `@.agents/rules/10_kaggle_ci_render_ops.md`.
- **Antigravity Rules, Skills & Subagent Hygiene** (flat `.agents/rules/`, `snake_case` triggers, byte/token budgets, `workspace: "inherit"`): see `@.agents/rules/11_agent_customization_hygiene.md`.

## 4. Deterministic Verification & Clean Git/PR Loop

1. **Verify Before Commit/PR** (prefer `--summary` for routine audits; require exit code `0`):
   ```bash
   python3 -m py_compile scripts/*.py && ruff check scripts/ tests/ && python3 scripts/validate_build.py episodes/ --check && python3 scripts/audit_visuals.py --episode episodes/ep012_limit_12_quantity_anchor --summary && pytest tests/unit/ && git status -s
   ```
2. **Scratch Isolation:** Keep synthetic test fixtures, temporary render checks, and PR bodies inside `/tmp`; clean them up when done.
3. **Clean Branch & PR Discipline:** Branch off `origin/main` (`feat/<slug>` or `chore/<slug>`), inspect `git status -s && git diff --stat`, stage explicit file paths only (never `git add -A`), and open PRs via:
   ```bash
   gh pr create --base main --head <branch> --title "..." --body-file /tmp/pr_body.md
   ```
