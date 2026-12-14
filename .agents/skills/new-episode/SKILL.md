---
name: new-episode
description: Executes the end-to-end 8-step production pipeline for creating a new 10-13 min 16:9 programmatic 2D sprite explainer episode (ep12+ beats_v2.json + render_sprite_v2.py) with cast lock and deterministic QA gates. Use whenever starting a new episode or running /new-episode. Do not use for auditing existing episodes, fixing bugs, editing pipeline rules, standalone thumbnail-only prompt revisions (use thumbnail-prompt-architect instead), or cutting vertical clips from an existing episode (use shorts-repurposer instead).
---

# Skill: `/new-episode` — 4-Phase `beats_v2` Episode Production Pipeline

Execute every new `ep12+` episode strictly in the 4 phases below. Pointer-reference `@.agents/rules/00_orchestrator.md`, `@config/beats_v2_schema.json`, `@config/locked_preferences.json`, and `@config/character_cast.json` directly instead of duplicating rule logic.

> **Black-Box CLI Policy:** Treat `scripts/*.py` as black-box CLIs (`python3 scripts/<tool>.py --help` to inspect flags; do not load script source into context).

## Phase 1: Clean Branch & Pre-Flight
1. Branch off latest `origin/main`:
   ```bash
   git fetch origin && git checkout -b feat/epXX_<slug> origin/main
   ```
2. Confirm the episode folder (`episodes/epXX_<slug>/`) and verify protected episodes (`episodes/ep01_*`–`episodes/ep11_*`), `.agents/rules/*.md`, and `config/*.json` remain untouched (except optional `config/facts_bank.json` `used_in` tracking).
3. Read the canonical contracts before drafting:
   - `@.agents/rules/00_orchestrator.md` (8-step gate sequence)
   - `@config/beats_v2_schema.json` (`beats_v2.json` contract)
   - `@config/locked_preferences.json` (`RL-1`–`RL-5` Red Lines + `QG-1`–`QG-7` Quality Gates)
   - `@config/character_cast.json` (9 active locked characters + `sprite_v2` metadata)

## Phase 2: 8-Step Orchestrator Pipeline Generation
Execute Steps 1–8 from `@.agents/rules/00_orchestrator.md` strictly in sequence with zero skipped gates:

1. **Step 1 — Frame (Clarify First):** Ask 3–5 concise clarifying questions (audience pain, angle/POV, stepping-stone trunk, outlier source, constraints).
2. **Step 2 — Strategy & Outlier Gate:** Apply `@.agents/rules/00_channel_strategy_filter.md` (and `@.agents/rules/00b_outlier_remix_protocol.md` when competitor outliers are supplied). Use `@.agents/skills/money-facts-bank/SKILL.md` to pick 1 unused trap (`used_in: null`) from `@config/facts_bank.json`. Save `episodes/<ep>/01_brief.md`.
3. **Step 3 — Packager Stage 1 (Lock First):** Apply `@.agents/rules/06_youtube_packager.md` Stage 1 before drafting any script. Save `episodes/<ep>/00_packaging_lock.json` (optional CLI check: `python3 scripts/title_lint.py --help`).
4. **Step 4 — Writer:** Apply `@.agents/rules/01_writer_hook.md` using `01_brief.md` + `00_packaging_lock.json`, targeting **10–13 min (`1,400–1,800` words)** with 6-beat Case-Study / 7-block Value-Escalation arc, 60–90s resets, 50% midpoint refresh, 3 explicit `1.0s` silent chapter breaks (`~2:30`, `~5:30`, `~8:30`), YouTube 2026 educational non-advisory framing, and Title-Swap originality. Save `episodes/<ep>/02_story_draft.md`.
5. **Step 5 — Critic & Refiner (`>= 90` Gate):** Apply `@.agents/rules/02_critic_refiner.md` (up to 3 iterations with regression guard, including `QG-5` logic/math clarity and 2026 compliance/originality). Save `episodes/<ep>/critique.json` (`score >= 90`) and `episodes/<ep>/02_story_final.md`. Do NOT advance if `score < 90`.
6. **Step 6 — Visual Director & `beats_v2.json` Authoring:** Apply `@.agents/rules/03_visual_director.md` using `02_story_final.md` + `00_packaging_lock.json` + `@config/beats_v2_schema.json` + `@config/character_cast.json`:
   - Write `episodes/<ep>/beats_v2.json` with 100% verbatim spoken `text` (`QG-1`), `sprite_v2` cast metadata, micro-sync `cues` every 2–4s, macro layout switches every 30–60s across all 5 layouts (no 3+ consecutive identical layouts), restrained 1–3 word `callout` punch accents, `camera` reactions, `"bgm": "stop"` on negative twists, and 3 `midroll_pause: true` chapter breaks.
7. **Step 7 — Continuity & Pre-Render QA:** Apply `@.agents/rules/04_continuity_auditor.md` and run `render_sprite_v2.py` validation and dry-run preview (Phase 3 below).
8. **Step 8 — Packager Stage 2 & Thumbnails:** Apply `@.agents/rules/06_youtube_packager.md` Stage 2 (including mandatory non-advisory disclaimer in upload description) and `@.agents/skills/thumbnail-prompt-architect/SKILL.md` to generate `episodes/<ep>/youtube_upload_pack.md` and `episodes/<ep>/06_thumbnail_prompt.md`.

## Phase 3: Self-Healing Validation & Compatibility Loop
Run the deterministic `beats_v2` QA gates and full test suite, applying `@.agents/rules/04_continuity_auditor.md` (layout alternation, `midroll_pause` placement, Mute Test, 100% numeric sync, and Kokoro/Whisper audio QA) until 100% green:

```bash
python3 scripts/render_sprite_v2.py episodes/<ep>/beats_v2.json --validate-only
python3 scripts/render_sprite_v2.py episodes/<ep>/beats_v2.json --dry-run --preview 30
python3 -m unittest discover -s tests -v
```

- Required exit criteria: `0` validation errors from `render_sprite_v2.py --validate-only` and `--dry-run --preview 30`, plus all unit tests passing.
- Optional post-Step 8 hooks (only if requested): `@.agents/skills/shorts-repurposer/SKILL.md` (`scripts/social_pack_lint.py`) or `@.agents/skills/video-postmortem-audit/SKILL.md` (post-render `.mp4` audit).

## Phase 4: Clean Diff Audit & Pull Request
1. Verify protected episodes and pipeline contracts are untouched (`git status --short` and `git diff --name-only`).
2. Confirm changes are scoped cleanly to `episodes/<ep>/` (plus optional `@config/facts_bank.json` `used_in` update or `docs/` log).
3. Commit, push `feat/epXX_<slug>`, and open a Pull Request against `main` via `gh pr create`.
