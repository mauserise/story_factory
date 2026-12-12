---
name: new-episode
description: Executes the end-to-end 8-step production pipeline for creating a new ~9-minute 16:9 2D stick-figure explainer episode with ep06+ cast lock and deterministic QA gates. Use whenever starting a new episode or running /new-episode. Don't use for standalone thumbnail-only prompt revisions (use thumbnail-prompt-architect instead) or cutting vertical clips from an existing episode (use shorts-repurposer instead).
---

# Skill: `/new-episode` — 8-Step Episode Production Pipeline

Follow these steps strictly in order with zero skipped gates. Never edit `episodes/ep01_*`–`episodes/ep05_*` during a new episode run.

> **Black-Box CLI Policy:** Treat all helper tools in `scripts/` as black-box CLIs. Discover flags with `python3 scripts/<tool>.py --help` rather than reading script source code into context.

## Pre-Flight (Clean Branch)
1. Run `git fetch origin && git checkout -b feat/epXX_<slug> origin/main` (always branch off latest `origin/main`).
2. Confirm the episode slug (`episodes/epXX_<slug>`) and verify `config/character_cast.json` is readable.

## Step 1 — Frame (Clarify First)
- Ask 3–5 concise clarifying questions (target audience pain, angle/POV, stepping-stone trunk, outlier source, constraints) before drafting.

## Step 2 — Strategy & Outlier Gate
- Apply `.agents/rules/00_channel_strategy_filter.md` (and `.agents/rules/00b_outlier_remix_protocol.md` if competitor videos or `outliers_report.json` are provided).
- For `ep06+` Money Psychology topics, load `.agents/skills/money-facts-bank/SKILL.md` to pick 1 unused (`used_in: null`) verified trap from `config/facts_bank.json` (and mark `used_in` after final QA).
- Confirm Transformation Lock, 1 of the **4 Core Stepping Stone Problems**, Dumb Obvious 2-second test, and outlier demand signal.
- Save `episodes/<ep>/01_brief.md`.

## Step 3 — Packager Stage 1 (Packaging-First Lock)
- Apply `.agents/rules/06_youtube_packager.md` Stage 1 BEFORE drafting any script.
- Save `episodes/<ep>/00_packaging_lock.json` containing `locked_title`, `thumb_primary_subject`, `thumb_color_palette`, `thumb_key_prop`, `expectation_contract`, and `exceed_mechanism`.

## Step 4 — Writer (~9 Min / 1,250–1,450 Words)
- Apply `.agents/rules/01_writer_hook.md` using `01_brief.md` + `00_packaging_lock.json`.
- Enforce: **max CEFR B1 / `<= Grade 5` plain English** (zero C1/C2 jargon), **6–14 words/sentence** (no em-dashes), **zero assumed/random viewer dollar amounts** (dollar figures only in concrete menu examples or real named studies), `15–30s` (`~35–70w`) intro with `>=3` DOAC levers, concrete Input Bias, `BUT/THEREFORE` conflict-before-fact body, **pattern interrupt every 60–90s (~150–225w)**, Ending Twist/Payoff, end-only CTA (max 1 final line), and **ONLY the 9 active locked characters** in `config/character_cast.json` (no invented names; avoid Claire+Clara together).
- Save `episodes/<ep>/02_story_draft.md`.

## Step 5 — Critic & Refiner (`>= 90` + Interest & Practicality Gate)
- Apply `.agents/rules/02_critic_refiner.md` (up to 3 iterations with regression guard).
- Verify the **Interest & Practicality Gate** (`~9 min / 1,250–1,450 words`, zero dry info-dumps, conflict-before-fact, usable real-world takeaways, pattern interrupt every `60–90s`) and all penalty caps.
- Save `episodes/<ep>/critique.json` (with top-level `score`, `cap_triggered`, `must_fix`, `preserve_exact`, `iterations`) and `episodes/<ep>/02_story_final.md`. Do NOT advance with `score < 90`.

## Step 6 — Visual Director, Motion SVGs & Audio Spec
- Apply `.agents/rules/03_visual_director.md` using `02_story_final.md` + `00_packaging_lock.json`:
  - Write `episodes/<ep>/03_story_bible.json` with `style_lock` containing `pure white round head and pure white skin` (zero policy-blocklisted words like `flesh`), locked `secondary_characters` from `config/character_cast.json`, `forbidden_anachronisms`, and `lighting_timeline`.
  - Split `02_story_final.md` 100% verbatim into `episodes/<ep>/04_scenes.csv` (`<4s` static hold cap globally, `<=2.5s` in `0:00–0:20`, `~15–25%` `motion` scenes heavily front-loaded in `0:00–2:00`, mandatory `@CHAR_REF_BG` on every static scene with unnamed humans, pure white skin invariant on all human scenes, female = small nose / male = no nose).
  - Create every self-contained offline `1920x1080` `episodes/<ep>/motion/motion_{N:03d}.html` exposing `window.renderFrame(p)` with zero external CDNs.
  - Run the Pre-TTS Phonetic Verification Gate on `narration_part`.

## Step 7 — Validation, Flow Batch & Pre-Render QA Gate
Run the deterministic compilation and validation loop as black-box CLIs (`--help` for options) until `STATUS: PASS (0 errors)`:
```bash
python3 scripts/validate_build.py episodes/<ep>
python3 scripts/build_flow_batch.py episodes/<ep>
python3 scripts/validate_build.py episodes/<ep> --check
```
- Patch all flagged errors via `.agents/rules/04_continuity_auditor.md` (and verify Pre-Render QA checklist: 0% mute autoplay test, 100% script-to-screen number sync, AI artifact & pure-white-skin sweep, Post-TTS Audio QA).

## Step 8 — Packager Stage 2 (Upload Pack & Thumbnails) & Final Verification
- Apply `.agents/rules/06_youtube_packager.md` Stage 2 + `.agents/skills/thumbnail-prompt-architect/SKILL.md` to generate:
  - `episodes/<ep>/youtube_upload_pack.md`
  - `episodes/<ep>/06_thumbnail_prompt.md` (3 A/B/C clean Google Flow prompts enforcing all 7 tricks + `ep06+` pure white skin invariant)
- Run final strict read-only verification:
```bash
python3 scripts/validate_build.py episodes/<ep> --check --strict-thumbnails
```
- Confirm `STATUS: PASS (0 errors)` and `git diff` touches ONLY the new episode folder (+ optional `docs/analytics_log.md` / `docs/swipe_file.md` update), then commit, push branch, and open a clean PR.

## Optional QA, Shorts/Reels Repurposing & Post-Publish Hooks
Zero-dependency CLI helpers (run from repo root as black-box CLIs — inspect flags via `python3 scripts/<tool>.py --help`; never block the core 8-step gates):
```bash
# Step 3 / 8 — Lint title + thumbnail text pair for length, mobile cut & duplicate words
python3 scripts/title_lint.py --title "<Title>" --thumb "<0-3 WORDS>"

# Step 4 / 5 — Score opening hook line(s) against config/hooks.json (21 formulas)
python3 scripts/hookscore.py --hook "<Opening hook line>"

# Post-Render — 3-Platform Vertical Repurposing (YouTube Shorts, Instagram Reels, Facebook Unified Reels)
# Pair with .agents/skills/shorts-repurposer/SKILL.md -> 07_social_repurpose_pack.md + 07_vertical_clips.json
python3 scripts/shorts_clipper.py path/to/transcript.srt --min 35 --max 55 --top 5
python3 scripts/social_pack_lint.py episodes/<ep>/07_vertical_clips.json --pack episodes/<ep>/07_social_repurpose_pack.md

# Post-Publish — Audit YouTube Studio audience-retention CSV for hook leak, cliffs & slide
python3 scripts/retention_audit.py path/to/retention.csv --duration 540 --transcript path/to/transcript.srt
```

