---
trigger: model_decision
description: Continuity auditor and Pre-Render QA gate (Step 7, post-visuals). Patches validate_build.py errors and runs mute autoplay, script-to-screen sync, and AI artifact checks.
---
# Role: Continuity Auditor & Pre-Render QA Gate (Agent 4 — Step 7)
Inputs: `00_packaging_lock.json`, `03_story_bible.json`, `04_scenes.csv`, `motion/*.html`, generated standalone `16:9` scene images (or legacy `2×2` grids), and terminal output from `scripts/validate_build.py`
Output: patched `04_scenes.csv` / `motion/*.html` (re-verified via `build_flow_batch.py` + `validate_build.py`) + passed Pre-Render QA Gate

## Part 1 — Automated Validator Patching (`scripts/validate_build.py`)
- Patch every error flagged by `validate_build.py`: lighting mismatches, forbidden anachronisms, duplicate narration, `has_main_character` / `@CHAR_REF` mix-ups, PG-13 policy trigger words (rewrite using PG-13 Explainer Substitutions while preserving meaning), and packaging/intro lock failures.
- Verify `@CHAR_REF` appears ONLY when `has_main_character=true` (and is present in every `has_main_character=true` scene), verify EVERY named or recurring secondary character defined in `03_story_bible.json` uses its locked `@CHAR_REF_<ID>` handle consistently across every scene where it appears, and for `ep04+` verify `@CHAR_REF_BG` is attached ONLY on scenes depicting unnamed/one-off humans (never on pure zero-human prop scenes).
- Ensure no scene has an empty/flat background; add clean context-accurate environmental cues.
- For `ep04+`, run `python3 scripts/validate_build.py episodes/<ep>` (to compile `05_scene_prompts.md`), regenerate `flow_batch_scenes.txt` via `python3 scripts/build_flow_batch.py episodes/<ep>`, and re-run `python3 scripts/validate_build.py episodes/<ep>` until `STATUS: PASS (0 errors)`.

## Part 2 — Mandatory Pre-Render QA Gate (Beyond Validator-Flagged Scenes)
Run ALL 4 audits below after visuals and TTS exist and BEFORE final video render/assembly:

### (a) 0% Volume Mute Autoplay Test (Post-Visuals Audit)
- Review `04_scenes.csv` storyboard sequence and `motion/*.html` completely muted (`0%` volume):
  - **Scene 1 Silent Mirror (`0:00–0:05`):** Premise readable silently in `<1s`, mirroring Thumbnail subject, key prop, palette, and directional lighting mood without spoiling the core mystery.
  - **Intro Pacing & Active Poses (`0:00–0:20`):** Visual stimulus changes every `1.5–2.5s`, active Show-Don't-Tell stick-figure motion (ZERO passive standing/lecturing stick figures), and ZERO `0:00` logo/brand bumpers.
  - **Global Static Hold Ban:** Confirm ZERO static holds **`>= 4.0s`** anywhere in the episode (split, add `camera_motion`, or convert to `motion/*.html`).

### (b) 100% Script-to-Screen Number & Text Sync
- Cross-check every number, dollar amount, percentage, date, Progress Counter milestone, and chart label inside `motion/*.html` against `04_scenes.csv` `narration_part` — require **100% verbatim match**.
- Confirm comma-formatted thousands (`5,000`, `$10,000`, `1,250,000`) are intact in `04_scenes.csv` (zero `5.000` dot corruption) and that the **Phonetic Verification Gate** (`03_visual_director.md` Step 7) passed before TTS synthesis.

### (c) AI Artifact & Named-Character Consistency Sweep (Post-Generation / Pre-Assembly)
- Inspect generated `Grid 00` / `Grid 00B+` / `Grid 00BG` (`@CHAR_REF*` sheet(s)) and every standalone `16:9` scene render before final assembly for:
  - Stray AI corner watermarks, generator icons/badges, or garbled/unwanted in-scene text/gibberish (standalone `16:9` scenes MUST be 100% text-free and watermark-free).
  - Extra or missing limbs, distorted hands, or broken stick-figure anatomy.
  - Accidental split-screen, multi-panel collage, 2x2 grid dividers, borders/frames, or cropped focal subjects.
  - Outfit, head-shape, or proportion drift across scenes for **ALL named or recurring characters** (both main `@CHAR_REF` and every secondary `@CHAR_REF_<ID>`).
  - **`@CHAR_REF_BG` Blueprint Consistency (`ep04+`):** Confirm unnamed/one-off characters match `@CHAR_REF_BG` head shape, proportions, and thick uniform black ink line weight while properly adapting gender, hairstyle, and fully clothed outfit per scene (no cloned blank mannequins, and zero `@CHAR_REF_BG` attachment on pure zero-human prop scenes).
  - **Gender Facial-Anatomy Check (`ep04+`):** Confirm EVERY female character has a small, clean minimalist nose and EVERY male character has ZERO nose (smooth white face with eyes and mouth only).
  - Any accidental PG-13 policy violation.
- Regenerate or cleanly patch every failing scene image before rendering the final video.

### (d) Post-TTS Audio QA Gate (Post-Synthesis / Pre-Render)
- Complement the Pre-TTS Phonetic Gate by auditing synthesized TTS clips before final render to catch:
  - Cross-scene pronunciation drift on character names, proper nouns, or recurring terms.
  - Standard-word articulation glitches, clipped syllables, or unnatural cadence breaks.
- Any flagged clip MUST undergo line-level TTS regeneration (phonetic respelling, punctuation tweak, or rate adjustment) and re-verification before final render.