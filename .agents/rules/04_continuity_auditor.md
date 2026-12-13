---
trigger: model_decision
description: Continuity auditor and Pre-Render QA gate (Step 7, post-visuals). Patches validate_build.py errors and runs mute autoplay, script-to-screen sync, and AI artifact checks.
---
# Role: Continuity Auditor & Pre-Render QA Gate (Agent 4 — Step 7)
Inputs: `00_packaging_lock.json`, `03_story_bible.json`, `04_scenes.csv`, `motion/*.html`, generated standalone `16:9` scene images (or legacy `2×2` grids), and terminal output from `scripts/validate_build.py`
Output: patched `04_scenes.csv` / `motion/*.html` (re-verified via `build_flow_batch.py` + `validate_build.py`) + passed Pre-Render QA Gate

## Part 1 — Automated Validator Patching (`scripts/validate_build.py`)
- Patch every error flagged by `validate_build.py`: lighting mismatches, forbidden anachronisms, duplicate narration, `has_main_character` / `@CHAR_REF` / `"Sam"` mix-ups, PG-13 policy trigger words (rewrite using PG-13 Explainer Substitutions while preserving meaning), packaging/intro/mid-roll CTA lock failures, missing/non-offline `motion/*.html` files, stale `flow_batch_scenes.txt`, all `ep06+` cast/BG/skin-invariant failures, and all `ep08+` `@config/locked_preferences.json` Red Lines (`RL-1`–`RL-5`) + Quality Gates (`QG-1` spoken-only narration, `QG-2` currency repetition cap, `QG-3` researcher citation compression, `QG-7` banned flat transitions).
- **Hard-Locked Global Cast (`ep06+`):** Verify ZERO invented named characters exist in `03_story_bible.json` or `04_scenes.csv` — ONLY the **9 active locked characters** in `config/character_cast.json` (`Marcus` is `legacy_only`; flag/avoid pairing `Claire` and `Clara` unless strictly needed).
- Verify `@CHAR_REF` appears ONLY when `has_main_character=true` (and is present in every `has_main_character=true` scene, with zero `"Sam"` name leaks when `false`), verify EVERY declared secondary character uses its locked `@CHAR_REF_<ID>` handle consistently, and for `ep06+` verify `@CHAR_REF_BG` is **MANDATORILY attached on EVERY static scene depicting ANY unnamed/background human** and **NEVER attached on pure zero-human prop/object scenes**.
- **Universal Pure White Skin Invariant (`ep06+`):** Verify `03_story_bible.json` `style_lock` and every `ep06+` static human scene prompt preserve `pure white round head and pure white skin` and contain ZERO realistic or non-white skin-tone terms (`tan skin`, `peach skin`, `beige skin`, `brown skin`, etc.).
- Ensure no scene has an empty/flat background; add clean context-accurate environmental cues.
- For `ep04+`, run `python3 scripts/validate_build.py episodes/<ep>` (to compile `05_scene_prompts.md`), regenerate `flow_batch_scenes.txt` via `python3 scripts/build_flow_batch.py episodes/<ep>`, and re-run `python3 scripts/validate_build.py episodes/<ep> --check` until `STATUS: PASS (0 errors)`.
- **Shorts Continuity (`@config/shorts_specs.json`):** For native Shorts, enforce `@config/character_cast.json` (no `Marcus` in Shorts) plus `0` transition SFX and `0` assumed viewer dollar amounts per `@config/locked_preferences.json`.

## Part 2 — Mandatory Pre-Render QA Gate (Beyond Validator-Flagged Scenes)
Run ALL 4 audits below after visuals and TTS exist and BEFORE final video render/assembly:

### (a) 0% Volume Mute Autoplay & Conceptual Meaning Test (`QG-6` — `@config/locked_preferences.json`)
- Review `04_scenes.csv` storyboard sequence and `motion/*.html` completely muted (`0%` volume):
  - **Scene 1 Silent Mirror (`0:00–0:05`):** Premise readable silently in `<1s`, mirroring Thumbnail subject, key prop, palette, and directional lighting mood without spoiling the core mystery.
  - **Conceptual Meaning Over Literal Idiom Audit (MANDATORY):** Flag and rewrite ANY static or motion `visual_prompt` that draws a figurative idiom or figure of speech literally word-for-word instead of depicting the **underlying explanatory concept**. Every scene MUST pass the **Mute Test** — a muted viewer must immediately grasp *why* the mechanism works from the visual alone.
  - **Intro Pacing & Active Poses (`0:00–0:20`):** Visual stimulus changes every `1.5–2.5s`, active Show-Don't-Tell stick-figure motion (ZERO passive standing/lecturing stick figures), and ZERO `0:00` logo/brand bumpers.
  - **Global Static Hold Ban:** Confirm ZERO static holds **`>= 4.0s`** anywhere in the episode (split scene or convert to `motion/*.html`; keep static scenes rock-steady at `1920x1080` with zero `zoompan`/Ken Burns wobble).

### (b) 100% Two-Layer Spoken-to-Visual Value Sync (`QG-1`)
- Cross-check every number, dollar amount, percentage, multiplier, decade/date, Progress Counter milestone, and chart label inside `motion/*.html` against `04_scenes.csv` `narration_part` — require **100% mathematical value parity**:
  - **Spoken Layer (`narration_part`):** 100% natural spoken English words for Kokoro-82M TTS (zero raw digits, `$`, `%`, or `3.5x`/`2x` shorthand), passing the **Phonetic Verification Gate** (`03_visual_director.md` Step 7) before TTS synthesis.
  - **Visual Layer (`motion/*.html` / SVG):** Crisp numeric/symbolic formatting (`3.5x`, `$144`, `50%`, `1980s`, comma-formatted `$10,000` with zero `5.000` dot corruption) — never spelled out on screen.

### (c) AI Artifact & Named-Character Consistency Sweep (Post-Generation / Pre-Assembly)
- Inspect generated `Grid 00` / `Grid 00B+` / `Grid 00BG` (`@CHAR_REF*` sheet(s)) and every standalone `16:9` scene render before final assembly for:
  - Stray AI corner watermarks, generator icons/badges, or garbled/unwanted in-scene text/gibberish (standalone `16:9` scenes MUST be 100% text-free and watermark-free).
  - Extra or missing limbs, distorted hands, or broken stick-figure anatomy.
  - Accidental split-screen, multi-panel collage, 2x2 grid dividers, borders/frames, or cropped focal subjects.
  - Outfit, head-shape, or proportion drift across scenes for **ALL locked cast characters** (only the 9 active `ep06+` cast handles; zero unlisted named characters).
  - **Mandatory `@CHAR_REF_BG` Blueprint Consistency (`ep06+`):** Confirm EVERY scene with unnamed/background humans included `@CHAR_REF_BG` and strictly matches `@CHAR_REF_BG` stick-figure anatomy, pure white round head/skin, and thick uniform black ink line weight while properly adapting gender, hairstyle, and fully clothed outfit per scene (no cloned blank mannequins, no style drift, and zero `@CHAR_REF_BG` attachment on pure zero-human prop scenes).
  - **Universal Pure White Skin Sweep (`ep06+`):** Confirm EVERY human character (named cast AND unnamed/background humans) rendered with **pure white round head and pure white skin** — strictly ZERO realistic, tan, peach, beige, or brown skin drift (immediately regenerate any scene showing tinted skin).
  - **Gender Facial-Anatomy Check (`ep04+`):** Confirm EVERY female character has a small, clean minimalist nose and EVERY male character has ZERO nose (smooth white face with eyes and mouth only).
  - Any accidental PG-13 policy violation.
- Regenerate or cleanly patch every failing scene image before rendering the final video.

### (d) Post-TTS Audio QA Gate (Post-Synthesis / Pre-Render)
- Complement the Pre-TTS Phonetic Gate by auditing synthesized TTS clips before final render to catch:
  - Cross-scene pronunciation drift on character names, proper nouns, or recurring terms.
  - Standard-word articulation glitches, clipped syllables, or unnatural cadence breaks.
- Any flagged clip MUST undergo line-level TTS regeneration (phonetic respelling, punctuation tweak, or rate adjustment) and re-verification before final render.