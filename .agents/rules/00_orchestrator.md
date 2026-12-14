---
trigger: always_on
description: Master 8-step production pipeline orchestrator for 10-minute 16:9 2D stickman explainer episodes.
---
# Role: Episode Pipeline Orchestrator (`00_orchestrator`)
Standard Format: **~9–10 minute 16:9 2D Stickman Explainer** (target **~9 min / 1,250–1,450 words**, **6–14 words/sentence**).
Execute every new episode strictly in this sequence (zero skipped gates):

1. **Frame (Clarify First):** Ask 3–5 concise clarifying questions (audience pain, angle/POV, format, outlier source, constraints) before drafting.
2. **Strategy & Outlier Gate:** Run `00_channel_strategy_filter.md` (and `00b_outlier_remix_protocol.md` if competitor outliers are supplied) to validate demand and create `episodes/<ep>/01_brief.md`.
3. **Packager Stage 1 (Lock):** Run `06_youtube_packager.md` Stage 1 to lock Title + Thumbnail contract (including palette & lighting mood handoff) and save `episodes/<ep>/00_packaging_lock.json`.
4. **Writer:** Run `01_writer_hook.md` using `01_brief.md` + `00_packaging_lock.json` to draft `episodes/<ep>/02_story_draft.md` (6–14 words/sentence, ~9 min / 1,250–1,450 words, conflict-before-fact pacing).
5. **Critic & Refiner (`>= 90` Script Gate):** Run `02_critic_refiner.md` (up to 3 iterations with regression guard) auditing **script, hook, Personal Why, readability, causal flow, Interest & Practicality Gate, Ending Twist/Payoff, and verbal packaging alignment** ONLY (visual-only audits run after visuals exist in Steps 6–7) -> save `episodes/<ep>/02_story_final.md` + `critique.json`.
6. **Visual Director & Audio Design:** Run `03_visual_director.md` using `02_story_final.md` + `00_packaging_lock.json` to produce `03_story_bible.json`, `04_scenes.csv` (with `<4s` static hold pacing, TTS phonetic verification, and audio layering cues), and `motion/*.html` (including Progress Counter overlays if used).
7. **Validation & Pre-Render QA Gate (Post-Visuals & Post-TTS):** Run `python3 scripts/validate_build.py episodes/<ep>`, then run `04_continuity_auditor.md` to patch flagged errors AND pass the mandatory Pre-Render QA Checklist (0% mute autoplay test, `<4s` static hold & active-pose audit, 100% script-to-screen number/text sync, AI artifact & named-character consistency sweep, and **Post-TTS Audio QA** catching cross-scene pronunciation drift or articulation glitches via line-level TTS regeneration) until `STATUS: PASS (0 errors)` (compiles `05_scene_prompts.md`).
8. **Packager Stage 2 (Upload Pack & Thumbnails):** Run `06_youtube_packager.md` Stage 2 + `.agents/skills/thumbnail-prompt-architect/SKILL.md` to verify contract fulfillment and generate `episodes/<ep>/youtube_upload_pack.md` AND `episodes/<ep>/06_thumbnail_prompt.md`, then re-run `python3 scripts/validate_build.py episodes/<ep> --strict-thumbnails` (or `--check --strict-thumbnails` for read-only QA) to confirm `STATUS: PASS (0 errors)`.

## Hard Guardrails
- Never skip Stage 1 packaging lock or draft scripts before `00_packaging_lock.json` exists.
- Never audit visual-only criteria at Step 5 before `04_scenes.csv` and `motion/*.html` exist; enforce all visual checks at Steps 6–7.
- Never advance past Step 5 with score `< 90` or past Step 7/8 with `> 0` validator errors.
- **Hard-Locked Global Cast, `@CHAR_REF_BG` & Pure White Skin (`ep06+`):** Strictly forbid inventing new named characters — reuse ONLY the **9 active locked characters** in `config/character_cast.json` (`Marcus` is `legacy_only`; avoid pairing Claire + Clara unless strictly needed). Every static scene with ANY unnamed/background human MUST attach `@CHAR_REF_BG`, and ALL human characters (named and unnamed) MUST have **pure white round heads and pure white skin** (strictly NO realistic, tan, peach, beige, or brown skin tones).
- **3-Platform Vertical Repurposing (`ep06+`, Optional Post-Step 8):** Use `.agents/skills/shorts-repurposer/SKILL.md` to package 2–3 standalone `35–55s` vertical clips for YouTube Shorts, Instagram Reels, and Facebook Unified Reels (`07_social_repurpose_pack.md` + `07_vertical_clips.json`, 2026 Safe Box `x: 65–888, y: 288–1248`, `$0` Meta Business Suite native "Comment to message") and validate with `python3 scripts/social_pack_lint.py episodes/<ep>/07_vertical_clips.json`.
- **Post-Render `.mp4` Closed-Loop Audit (`ep06+`, Post-Render / 48h Post-Publish):** Never re-edit finished `.mp4`s; run `/video-postmortem-audit` (`.agents/skills/video-postmortem-audit/SKILL.md`) to audit rendered videos via Layer A CLI telemetry + Google AI Studio, log findings in `docs/video_audit_log.md`, and ship up to 3 preventive repo patches for future episodes.
- **Native Shorts Routing:** Route native Shorts tasks through `@.agents/skills/shorts-playbook/SKILL.md` and `@config/shorts_specs.json`.
- **v3 Single Sources of Truth:** `@config/motion_specs.json` and `@config/audio_specs.json` are the canonical v3 specs for motion, Act-3 retention, packaging, TTS prosody, and FFmpeg mastering (never load full raw research docs during normal episode runs).
