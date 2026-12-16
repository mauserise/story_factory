---
trigger: always_on
description: Standing repository-wide engineering invariants, ChannelConfig single-source-of-truth enforcement, zero-binary boundaries, Playwright/TTS hygiene, Antigravity rule/skill budgets, and deterministic verification/PR workflow.
---

# Repository Engineering Guardrails (Always-On)

## 1. Deterministic Compiler & Separation of Concerns

- **Engine vs. Data Boundary:** Modules under `scripts/` MUST remain immutable relative to individual episodes. Engine updates must never require editing `episodes/ep*`, and launching a new channel/style must require editing only declarative `config/*.json` files.
- **Zero Hardcoded Magic Numbers:** NEVER bake canvas geometry (e.g., `1920x1080`), frame rates (e.g., `30 fps` or `24 fps`), colors, stroke widths, margin offsets, URLs, voice IDs, or pacing thresholds into `scripts/`. Reject any PR where `scripts/` bypasses `ChannelConfig` (`scripts/core/config_loader.py`).
- **Single Source of Truth:** NEVER duplicate runtime constants in Markdown prose. Direct agents to read `@config/channel_profile.json`, `@config/visual_style.json`, `@config/voice_profile.json`, and `@config/pacing_rules.json` programmatically.
- **Mechanical Enforcement Over LLM Memory:** Convert every recurring review finding (e.g., mismatched scene IDs, non-duplicated hook structures, missing thumbnail locks, hardcoded ratios, banned closing cues) into a deterministic check inside `scripts/validate_build.py` executed automatically by GitHub Actions.
- **Unified JSON Format & Naming:**
  - Use unified JSON (`episodes/epNNN_slug/script.json`) for script, storyboard timeline, incremental visual layers, and packaging manifest. Do **not** introduce parallel `scenes.csv` files.
  - Enforce lowercase underscore identifiers everywhere: `episodes/ep001_slug/`, `episodes/_fixtures/smoke_ep000/`, purge glob `episodes/ep*`, and lowercase `ep001` IDs inside JSON files.

## 2. Zero Binaries in Git & Approved Tool Stack

- **Zero Media Binaries:** Block `.mp4`, `.wav`, `.png` frame dumps, font packs, and TTS model weights in `.gitignore` and enforce clean-tree checks in CI. The only permitted fixture directory in Git is the frozen JSON fixture `episodes/_fixtures/smoke_ep000/script.json`.
- **Kaggle Asset Provenance:** Store heavy binary assets (Chatterbox 500M/Multilingual weights, font packs, rendered archive media) in private Kaggle Datasets (up to 200 GB/dataset, bundled in ZIP archives under the 50 top-level file cap) and track ONLY dataset slugs + SHA-256 checksums inside `episodes/epNNN_slug/render_manifest.json`.
- **Approved Self-Contained Stack:** Headless Python + Playwright (`channel="chromium"`) + FFmpeg + OpenCV (`cv2.warpAffine`) + Pillow + lightweight JS/HTML libs (`Rough.js`, `Rough Notation`, `Vivus`) inside Playwright HTML templates + Chatterbox 500M / Chatterbox Multilingual behind `TTSAdapter`.
- **Strictly Banned Tools & License Traps:** Node/React Remotion, Manim Community Edition (Cairo/Pango), manual browser editors (Pixlr.com), paid stock templates (Placeit, VideoHive), local GUI desktop editors (DaVinci Resolve, After Effects, Premiere, CapCut), Jitter (720p watermark), Lottielab (watermark/HD cap), Rive (free splash screen), `excalidraw-animate` (unreliable WebM export), and stock FFmpeg `zoompan` without subpixel warp.

## 3. Playwright, TTS & Cross-OS Runtime Hygiene

- **Prevent Headless/Headed Binary Drift:** ALWAYS pass `channel="chromium"` (new headless mode) in `scripts/render/playwright_stage.py` so headless CI and Kaggle renders match full Chromium font/canvas rasterization instead of `chrome-headless-shell`.
- **Browser Lifecycle & Container Safety:** ALWAYS launch Playwright inside `with sync_playwright() as p:` with `args=["--no-sandbox", "--disable-dev-shm-usage"]`, set explicit action timeouts, close browser contexts inside `finally:` blocks, and recycle browser instances per scene batch to prevent zombie Chromium memory leaks.
- **Linux-Only Visual Baselines:** Generate and compare ALL Playwright visual regression snapshots strictly inside Ubuntu Linux CI or Kaggle containers — NEVER on Windows (OS-level font/spacing rasterization differs and breaks pixel diffs).
- **TTS Abstraction & Thread Pinning:** Abstract all speech synthesis behind `scripts/tts/base.py` (`TTSAdapter -> (wav_path, word_timestamps)`). Pin `num_threads=1` per TTS/ONNX CPU worker process where applicable (multi-threaded ONNX TTS on 2-core CPUs causes ~45% throughput drop from contention).
- **Dry-Run & Smoke Modes:** Maintain `python3 -m scripts.cli --dry-run` (schema + timeline math only) and `python3 -m scripts.cli --smoke --episode episodes/_fixtures/smoke_ep000` (deterministic 10-second CI render) so every PR is verified without wasting GPU quota.

## 4. Antigravity Rule, Skill & Cloud Subagent Hygiene

- **Flat `.agents/rules/` Directory & Layered Discovery:** Antigravity scans ONLY immediate `*.md` children of `.agents/rules/`. NEVER place rule files inside nested subfolders under `.agents/rules/` (they are silently ignored unless explicitly registered in `.agents/rules.json`). Discovery walks **upward only** from CWD to `.git`, supporting global user defaults (`~/.gemini/AGENTS.md` and portable `~/.agents/AGENTS.md`), root `AGENTS.md`, `.agents/rules/*.md`, and optional directory overrides (e.g., `scripts/AGENTS.md`).
- **Exact YAML Frontmatter Triggers:** Every `.agents/rules/*.md` file MUST start with valid YAML frontmatter using exact `snake_case` trigger values (`always_on`, `model_decision`, `glob`, `manual`). Missing frontmatter or `camelCase` (`alwaysOn`, `modelDecision`) causes silent discard.
  - Always include a `description:` even on `trigger: always_on` rules (used if demoted under budget pressure).
  - For `trigger: glob`, ALWAYS wrap patterns beginning with `*` in double quotes (e.g., `globs: "*.py, scripts/**/*.py"`), or YAML parses `*` as an alias anchor.
- **Two `@` Include Syntaxes:**
  - `@[label](relative/or/~/path.md)` inlines target Markdown body (stripping frontmatter) BEFORE size-limit checks.
  - `@path/to/file.py` does NOT inline; rewrites to canonical workspace path with zero token bloat. Prefer `@path` for configs and code.
- **Hard Size & Token Budgets:**
  - Keep every `.agents/rules/*.md` file strictly **`< 16 KB`** (ideal `2–10 KB`; hard truncation occurs at `24 KB` / `24,000 bytes` after expanding `@[label](path)`).
  - Keep aggregate active global + `always_on` rules well inside Antigravity's `20,000`-token `defaultRulesBudget`.
  - Keep `.agents/skills/<name>/SKILL.md` **`<= 500 lines`** and **`< 5,000 tokens`** (`name <= 64 chars`, `description <= 1,024 chars` — ~100 tokens startup metadata per skill — in third-person action + mandatory negative trigger `"Don't use for ... (use <other> instead)."`). Single-read cap is `800 lines / 45 KiB`; preloaded cap is `24 KB`; shared customization index (skills, custom subagents, workflows, MCP tools) is `20,000 tokens`.
  - Use the 6 portable skill frontmatter fields (`name`, `description`, `license`, `compatibility`, `metadata`, `allowed-tools`), invoke bundled scripts as black boxes (`python3 scripts/tool.py --help`), and keep `references/` 1 level deep with 1-line load triggers.
  - Never duplicate the same invariant across multiple rules; use `/learn` to update existing rules instead of creating duplicates.
- **Cloud Subagent & Anti-Hallucination Guardrails:**
  - In Remote Agents, ONLY `workspace: "inherit"` is supported for `invoke_subagent` (isolated branch/share worktrees are unsupported in the cloud VM).
  - Verify exact tool names in custom `.agents/agents/<name>.md` YAML `tools:` (misspelled tool names hang subagents).
  - Mandate Inspect-Before-Edit (quote exact file paths and line numbers before modifying code), `--help` grounding for CLI flags, hard iteration caps + numeric regression guards, and separate author vs. verifier contexts for audits.

## 5. Deterministic Verification & Clean Git/PR Loop

1. **Always Verify Before Commit/PR:** Run the full local/cloud verification loop and require exit code `0`:
   ```bash
   python3 -m py_compile scripts/*.py && ruff check scripts/ tests/ && python3 scripts/validate_build.py episodes/ --check && git status -s
   ```
2. **Scratch Isolation:** Place all synthetic test fixtures, temporary render checks, and PR descriptions inside `/tmp` (persists across cloud VM pause/resume, never pollutes `git status`, vanishes in new conversations).
3. **Clean Branch & PR Discipline:**
   - Always branch cleanly off `origin/main` (e.g., `feat/<slug>`).
   - Inspect `git status -s && git diff --stat` and stage explicit file paths only (`git add <file1> <file2>` — avoid blind `git add -A`).
   - Open PRs non-interactively via:
     ```bash
     gh pr create --base main --head feat/<slug> --title "..." --body-file /tmp/pr_body.md
     ```
