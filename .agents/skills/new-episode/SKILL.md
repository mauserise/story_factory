---
name: new-episode
description: Executes the end-to-end 8-step production pipeline for creating a new ~9-minute 16:9 2D stick-figure explainer episode with ep06+ cast lock, ep08+ Editorial Paper Motion v2, and deterministic QA gates. Use whenever starting a new episode or running /new-episode. Do not use for auditing existing episodes, fixing bugs, editing pipeline rules, standalone thumbnail-only prompt revisions (use thumbnail-prompt-architect instead), or cutting vertical clips from an existing episode (use shorts-repurposer instead).
---

# Skill: `/new-episode` — 4-Phase Episode Production Pipeline

Execute every new episode strictly in the 4 phases below. Pointer-reference `@.agents/rules/00_orchestrator.md`, `@config/locked_preferences.json`, and `@config/character_cast.json` directly instead of duplicating rule logic.

> **Black-Box CLI Policy:** Treat `scripts/*.py` as black-box CLIs (`python3 scripts/<tool>.py --help` to inspect flags; do not load script source into context).

## Phase 1: Clean Branch & Pre-Flight
1. Branch off latest `origin/main`:
   ```bash
   git fetch origin && git checkout -b feat/epXX_<slug> origin/main
   ```
2. Confirm the episode folder (`episodes/epXX_<slug>/`) and verify protected legacy/completed episodes (`episodes/ep01_*`–`episodes/ep07_*`), `.agents/rules/*.md`, `@config/locked_preferences.json`, and `@config/character_cast.json` remain untouched.
3. Read the canonical contracts before drafting:
   - `@.agents/rules/00_orchestrator.md` (8-step gate sequence)
   - `@config/locked_preferences.json` (`RL-1`–`RL-5` Red Lines + `QG-1`–`QG-7` Quality Gates)
   - `@config/character_cast.json` (9 active locked characters, `@CHAR_REF_BG`, pure white skin lock)

## Phase 2: 8-Step Orchestrator Pipeline Generation
Execute Steps 1–8 from `@.agents/rules/00_orchestrator.md` strictly in sequence with zero skipped gates:

1. **Step 1 — Frame (Clarify First):** Ask 3–5 concise clarifying questions (audience pain, angle/POV, stepping-stone trunk, outlier source, constraints).
2. **Step 2 — Strategy & Outlier Gate:** Apply `@.agents/rules/00_channel_strategy_filter.md` (and `@.agents/rules/00b_outlier_remix_protocol.md` when competitor outliers are supplied). Use `@.agents/skills/money-facts-bank/SKILL.md` to pick 1 unused trap (`used_in: null`) from `@config/facts_bank.json`. Save `episodes/<ep>/01_brief.md`.
3. **Step 3 — Packager Stage 1 (Lock First):** Apply `@.agents/rules/06_youtube_packager.md` Stage 1 before drafting any script. Save `episodes/<ep>/00_packaging_lock.json` (optional CLI check: `python3 scripts/title_lint.py --help`).
4. **Step 4 — Writer:** Apply `@.agents/rules/01_writer_hook.md` using `01_brief.md` + `00_packaging_lock.json`, enforcing `@config/locked_preferences.json` (`RL-4`, `RL-5` B1 English, `QG-1`–`QG-5`, `QG-7`) and `@config/character_cast.json`. Save `episodes/<ep>/02_story_draft.md` (optional CLI check: `python3 scripts/hookscore.py --help`).
5. **Step 5 — Critic & Refiner (`>= 90` Gate):** Apply `@.agents/rules/02_critic_refiner.md` (up to 3 iterations with regression guard, including `QG-5` human logic/math clarity gate). Save `episodes/<ep>/critique.json` (`score >= 90`) and `episodes/<ep>/02_story_final.md`. Do NOT advance if `score < 90`.
6. **Step 6 — Visual Director & Motion v2:** Apply `@.agents/rules/03_visual_director.md` using `02_story_final.md` + `00_packaging_lock.json` + `@config/motion_tokens.json` + `@config/character_cast.json`:
   - Write `episodes/<ep>/03_story_bible.json` (pure white skin lock, zero blocklisted words).
   - Write `episodes/<ep>/04_scenes.csv` (`v2` schema, `100%` verbatim spoken `narration_part` per `QG-1`, `<4s` static hold cap, `@CHAR_REF_BG` on scenes with unnamed humans, `RL-1`–`RL-3` compliance).
   - Generate offline `1920x1080` SVGs in `episodes/<ep>/motion/motion_{N:03d}.html` via `python3 scripts/generate_motion_v2.py` (inspect flags with `--help`).
7. **Step 7 — Compile Prompts & Flow Batch:** Run `python3 scripts/validate_build.py episodes/<ep>` and `python3 scripts/build_flow_batch.py episodes/<ep>` to compile `05_scene_prompts.md` and `flow_batch_scenes.txt`.
8. **Step 8 — Packager Stage 2 & Thumbnails:** Apply `@.agents/rules/06_youtube_packager.md` Stage 2 and `@.agents/skills/thumbnail-prompt-architect/SKILL.md` to generate `episodes/<ep>/youtube_upload_pack.md` and `episodes/<ep>/06_thumbnail_prompt.md`.

## Phase 3: Self-Healing Validation & Compatibility Loop
Run the deterministic QA and test suite, applying `@.agents/rules/04_continuity_auditor.md` (Pre-Render QA Checklist, mute concept check, script-to-screen sync, and Post-TTS Audio QA) to patch all errors until 100% green:

```bash
python3 scripts/validate_build.py episodes/<ep>
python3 scripts/build_flow_batch.py episodes/<ep>
python3 scripts/validate_build.py episodes/<ep> --check --strict-thumbnails
python3 -m unittest tests/test_pipeline_compatibility.py
```

- Required exit criteria: `STATUS: PASS (0 errors)` from `validate_build.py` and passing `tests/test_pipeline_compatibility.py`.
- Optional post-Step 8 hooks (only if requested): `@.agents/skills/shorts-repurposer/SKILL.md` (`scripts/social_pack_lint.py`) or `@.agents/skills/video-postmortem-audit/SKILL.md` (post-render `.mp4` audit).

## Phase 4: Clean Diff Audit & Pull Request
1. Verify protected legacy/completed episodes and pipeline contracts are untouched (`git status --short` and `git diff --name-only`).
2. Confirm changes are scoped cleanly to `episodes/<ep>/` (plus optional `@config/facts_bank.json` `used_in` update or `docs/` log).
3. Commit, push `feat/epXX_<slug>`, and open a Pull Request against `main` via `gh pr create`.
