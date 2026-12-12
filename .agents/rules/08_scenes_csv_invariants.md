---
trigger: glob
globs: "episodes/*/04_scenes.csv"
description: Per-file schema, pacing, cast-handle, and pure-white-skin invariants when editing episode 04_scenes.csv files.
---
# Guardrails: Scene Manifest (`episodes/*/04_scenes.csv`)

- **Protected Episodes:** NEVER modify `episodes/ep01_*` through `episodes/ep05_*` unless the user explicitly unlocks a specific legacy episode.
- **1 Sentence = 1 Scene & Two-Layer TTS Hygiene (`@config/locked_preferences.json`):** Split `02_story_final.md` 100% verbatim at **6–14 words per sentence** (zero em-dashes `—` or Unicode hyphens). For `ep08+` / v2, write `narration_part` 100% as natural spoken English words (zero raw digits, `$`, `%`, or `3.5x`/`2x`; respect `QG-2` currency cap, `QG-3` citation compression, and `QG-7` chapter re-hooks) while keeping crisp numeric/symbolic formatting (`3.5x`, `$144`, `50%`, `$10,000`) synced 1:1 in `motion/*.html` / `hero_stat`.
- **Global `<4.0s` Static Hold Ban:** No static scene may hold `>= 4.0s` anywhere in the episode; keep `0:00–0:20` cuts to `1.5–2.5s` and front-load `~15–25%` `motion` scenes heavily in `0:00–2:00`.
- **Hard-Locked Cast (`ep06+`):** Use ONLY the 9 active locked characters in `config/character_cast.json` (`Marcus` is `legacy_only`; avoid pairing `Claire` + `Clara`).
  - `has_main_character=true` -> refer to Sam strictly as `@CHAR_REF`; when `false`, NEVER mention `@CHAR_REF` or `Sam`.
  - **Mandatory `@CHAR_REF_BG`:** Attach `@CHAR_REF_BG` on EVERY static scene depicting ANY unnamed/background human; omit it on pure zero-human prop scenes.
  - **Universal Pure White Skin & Facial Anatomy:** ALL human characters MUST have **pure white round head and pure white skin** (NO tan, peach, beige, or brown skin tones; female = small minimalist nose, male = zero nose) and remain fully clothed under the Google Flow PG-13 safety shield.
- **Post-Edit Gate:** Recompile and validate via `python3 scripts/validate_build.py episodes/<ep>` (plus `python3 scripts/build_flow_batch.py episodes/<ep>` for `ep04+`) until `STATUS: PASS (0 errors)`.
