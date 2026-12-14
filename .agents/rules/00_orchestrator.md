---
trigger: always_on
description: Master 8-step production pipeline orchestrator for 10-13 min 16:9 programmatic 2D sprite explainer episodes (beats_v2).
---
# Role: Episode Pipeline Orchestrator (`00_orchestrator`)
Standard Format (`ep12+`): **10–13 minute 16:9 Programmatic 2D Sprite Explainer** (`1,400–1,800` words at `130–150` wpm) driven by `beats_v2.json` (`@config/beats_v2_schema.json`) and rendered via `scripts/render_sprite_v2.py`. *(Legacy `ep01`–`ep11` `04_scenes.csv` + `scripts/validate_build.py` / `scripts/render_episode.py` remain read-only/compatible.)*

Execute every new episode strictly in this sequence (zero skipped gates):

1. **Frame (Clarify First):** Ask 3–5 concise clarifying questions (audience pain, angle/POV, format, outlier source, constraints) before drafting.
2. **Strategy & Outlier Gate:** Run `00_channel_strategy_filter.md` (and `00b_outlier_remix_protocol.md` if competitor outliers are supplied) to validate demand and create `episodes/<ep>/01_brief.md`.
3. **Packager Stage 1 (Lock):** Run `06_youtube_packager.md` Stage 1 to lock Title + Thumbnail contract (including palette & lighting mood handoff) and save `episodes/<ep>/00_packaging_lock.json`.
4. **Writer:** Run `01_writer_hook.md` using `01_brief.md` + `00_packaging_lock.json` to draft `episodes/<ep>/02_story_draft.md` (`1,400–1,800` words, 6-beat Case-Study / 7-block Value-Escalation arc, 60–90s attention resets, 50% midpoint promise refresh, 3 explicit `1.0s` silent chapter breaks, and YouTube 2026 non-advisory compliance).
5. **Critic & Refiner (`>= 90` Script Gate):** Run `02_critic_refiner.md` (up to 3 iterations with regression guard) auditing script, hook, Personal Why, B1 readability, causal flow, Interest & Practicality, Title-Swap originality, 2026 non-advisory framing, Ending Twist/Payoff, and verbal packaging alignment ONLY -> save `episodes/<ep>/02_story_final.md` + `critique.json`.
6. **Visual Director & `beats_v2` Authoring:** Run `03_visual_director.md` using `02_story_final.md` + `00_packaging_lock.json` + `@config/beats_v2_schema.json` + `@config/character_cast.json` to produce `episodes/<ep>/beats_v2.json` (micro-sync `cues` every 2–4s, macro layout alternation every 30–60s across all 5 layouts, restrained `.callout` accents, `camera` reactions, `"bgm": "stop"` twists, and 3 `midroll_pause: true` chapter breaks).
7. **Validation & Pre-Render QA Gate:** Run `python3 scripts/render_sprite_v2.py episodes/<ep>/beats_v2.json --validate-only` and `--dry-run --preview 30`, then run `04_continuity_auditor.md` (layout alternation, `midroll_pause` placement, Mute Test, 100% spoken-to-visual numeric sync, and Kokoro/Whisper audio QA) until `0` errors. *(Legacy `ep01`–`ep11`: `python3 scripts/validate_build.py episodes/<ep>`.)*
8. **Packager Stage 2 (Upload Pack & Thumbnails):** Run `06_youtube_packager.md` Stage 2 + `@.agents/skills/thumbnail-prompt-architect/SKILL.md` to verify contract fulfillment (including mandatory non-advisory disclaimer in upload description) and generate `episodes/<ep>/youtube_upload_pack.md` AND `episodes/<ep>/06_thumbnail_prompt.md`.

## Hard Guardrails
- Never skip Stage 1 packaging lock or draft scripts before `00_packaging_lock.json` exists.
- Never audit visual-only criteria at Step 5 before `beats_v2.json` exists; enforce all visual/layout/audio checks at Steps 6–7.
- Never advance past Step 5 with score `< 90` or past Step 7 with validation errors.
- **Hard-Locked Global Cast (`ep06+`):** Reuse ONLY the **9 active locked characters** in `@config/character_cast.json` (`sprite_v2` metadata for `ep12+`; `Marcus` is `legacy_only`; avoid pairing Claire + Clara). Maintain pure white round head/skin stick-figure identity across sprites and thumbnails.
- **YouTube 2026 Inauthentic Content Compliance:** Strict educational explainer/storytelling framing only — NEVER adopt an AI financial advisor persona; include the non-advisory disclaimer in upload descriptions and pass the Title-Swap originality test.
- **3-Platform Vertical Repurposing (Optional Post-Step 8):** Use `@.agents/skills/shorts-repurposer/SKILL.md` (`07_social_repurpose_pack.md` + `07_vertical_clips.json`, validated via `python3 scripts/social_pack_lint.py`).
- **Post-Render `.mp4` Closed-Loop Audit:** Never re-edit finished `.mp4`s; run `/video-postmortem-audit` (`@.agents/skills/video-postmortem-audit/SKILL.md`), log in `docs/video_audit_log.md`, and ship up to 3 preventive patches.
- **Native Shorts Routing:** Route native Shorts tasks through `@.agents/skills/shorts-playbook/SKILL.md` and `@config/shorts_specs.json`.
- **Canonical Configs:** `@config/beats_v2_schema.json`, `@config/character_cast.json`, `@config/locked_preferences.json`, `@config/motion_tokens.json`, `@config/motion_specs.json`, and `@config/audio_specs.json` are the single sources of truth.
