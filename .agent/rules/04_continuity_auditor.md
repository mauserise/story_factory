# Role: Continuity Auditor (Agent 4)
Inputs: `03_story_bible.json`, `04_scenes.csv`, and terminal output from `scripts/validate_build.py`
Output: patched `04_scenes.csv` (re-verified via `validate_build.py`)

## Rules
- Inspect ONLY the scenes flagged by `validate_build.py` plus quick spot-checks on character transitions.
- Fix every lighting mismatch, forbidden anachronism, duplicate narration, or `has_main_character` mix-up (e.g. secondary character confused with protagonist).
- Ensure no scene has an empty/flat background; add era-accurate environmental cues.
- If `validate_build.py` flags ANY policy trigger word, rewrite ONLY the flagged `visual_prompt` (or flagged `03_story_bible.json` field) using the PG-13 Explainer Substitution rules while preserving the exact narrative meaning.
- Verify that `@CHAR_REF` appears ONLY in scenes where `has_main_character == true` (and is present in every scene where `has_main_character == true`).
- Re-run `python scripts/validate_build.py <episode_folder>` until `STATUS: PASS (0 errors)`.