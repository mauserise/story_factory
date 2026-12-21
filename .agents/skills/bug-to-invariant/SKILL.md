---
name: bug-to-invariant
description: Converts any visual, layout, contrast, micro-life, timing, or audio regression into a permanent machine-enforced invariant and global engine fix before closing the issue. Don't use for routine new episode drafting, script brainstorming, or one-off episode rewrites (use visual-qa or scene-compiler instead).
license: MIT
compatibility: Python 3.12+, Ubuntu 24.04 Linux (Antigravity Remote Agents / GitHub Actions / Kaggle)
metadata:
  owner: story_factory
  stage: systemic_qa_hardening
allowed-tools: Bash Read Edit
---

# Bug-to-Invariant Systemic Fix Skill (`bug-to-invariant`)

Every discovered rendering, geometry, contrast, font, micro-life, or retention bug must become a permanent automated check so the same defect class can never ship twice.

## Hard Guardrails

- **Zero Per-Episode Band-Aids:** Never hide an engine, layout, CSS, contrast, or SVG bug by hand-patching a single `episodes/epNNN_slug/script.json`.
- **Zero Hardcoded Constants in Engine:** Place numeric caps in `@config/visual_invariants.json`, `@config/visual_style.json`, or `@config/pacing_rules.json` and read strictly via `ChannelConfig`.
- **Backward Compatibility:** Protect frozen fixtures (`episodes/_fixtures/smoke_ep000/`) and legacy episodes (`visual_preset: "sticky_academy"`). Gate stricter retention rules behind `sticky_academy_v2` / `--strict-v2` while emitting advisory warnings on legacy presets.
- **Keep Rules Concise:** Never paste long prose invariants into `.agents/rules/*.md`. Enforce mechanically in code and add at most a single `@path` pointer.

## Mandatory 4-Step Workflow

### Step 1: Reproduce Root Cause Globally
1. Classify the defect class (DOM/layout/font/contrast/overlap, static visual invariant, timeline remap, caching, or media verification).
2. Inspect every sibling archetype that shares the same builder or helper (e.g., all 7 structured layouts in `@scripts/render/sticky_layouts.py`, all 3 typography cards, `standard` + `mirrored` + `spotlight_card` + `thumbnail_mirror` + `multi_character` + `end_screen_safe`, `type_C`, `type_D`).
3. Confirm the failure mode with exact file paths, line numbers, and reproducible CLI output before editing engine code.

### Step 2: Add a Failing Invariant or Test FIRST
Choose the narrowest permanent gate that detects the entire defect class:
- **DOM / Font / Contrast / Overflow / Micro-Life / Halo / Overlap:** Add an assertion to `@scripts/audit_dom.py` (covered by `--matrix` and `--episode`).
- **Pre-Render Visual / Retention / Asset Invariant:** Add a threshold to `@config/visual_invariants.json` (typed in `@scripts/core/contracts.py`) and a `VIS-*` check in `@scripts/audit_visuals.py`.
- **Pure-Python Engine / Cache / Remap / Mux Contract:** Add a targeted unit test under `tests/unit/`.

Run the new check BEFORE fixing the engine and confirm it fails loudly with the expected diagnostic code.

### Step 3: Fix the Root Engine, Token, or Layout Globally
1. Apply the minimal global fix in the canonical owner module (`@scripts/render/theme_and_assets.py`, `@scripts/render/playwright_stage.py`, `@scripts/render/sticky_layouts.py`, `@scripts/render/scene_cache.py`, `@scripts/render/ffmpeg_muxer.py`, or `config/*.json`).
2. Avoid duplicating helpers across modules; reuse existing single-source utilities (e.g., `resolve_tone_foreground`, `resolve_scene_theme`, `build_post_font_refit_js`).

### Step 4: Verify All Gates & Sync Pointers
Run the complete verification loop and require exit code `0`:
```bash
python3 -m py_compile $(find scripts tests -name '*.py')
ruff check scripts/ tests/
python3 scripts/validate_build.py episodes/ --check
python3 scripts/audit_visuals.py --episode episodes/ep012_limit_12_quantity_anchor
pytest tests/unit/ -v
pytest tests/integration/test_smoke_pipeline.py -v
python3 scripts/audit_dom.py --matrix
python3 scripts/audit_dom.py --episode episodes/_fixtures/smoke_ep000
```
If a new `VIS-*` code was added, document it in `@.agents/skills/visual-qa/SKILL.md` (enforced automatically by `tests/unit/test_qa_pr2b_invariants_and_hygiene.py`). Add only a concise `@path` pointer to `.agents/rules/` if agents need discoverability.
