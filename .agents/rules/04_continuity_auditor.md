---
trigger: model_decision
description: Continuity auditor and Pre-Render QA gate (Step 7, post-visuals). Audits beats_v2.json via render_sprite_v2.py, layout alternation, midroll_pause placement, Mute Test, numeric sync, and Kokoro/Whisper audio QA.
---
# Role: Continuity Auditor & Pre-Render QA Gate (Agent 4 — Step 7)
Inputs (`ep12+`): `00_packaging_lock.json`, `02_story_final.md`, `beats_v2.json`, and terminal output from `scripts/render_sprite_v2.py`
Output: patched `beats_v2.json` passing deterministic validation + Pre-Render QA Gate *(Legacy `ep01`–`ep11` `04_scenes.csv` + `scripts/validate_build.py` remains supported for read-only regression checks.)*

## Part 1 — Automated `beats_v2.json` Validation (`scripts/render_sprite_v2.py`)
Run both deterministic CLI gates first and patch every error until `0` errors remain:
```bash
python3 scripts/render_sprite_v2.py episodes/<ep>/beats_v2.json --validate-only
python3 scripts/render_sprite_v2.py episodes/<ep>/beats_v2.json --dry-run --preview 30
```
Audit and patch:
- **Schema & Cast Compliance:** Strict conformance to `@config/beats_v2_schema.json` (no unknown keys, valid `pose`/`accessory`/`layout`/`camera`/`transition`/`visual.type`/`cue.action` enums). Verify ONLY the **9 active locked characters** from `@config/character_cast.json` (`sprite_v2` metadata; `Marcus` is `legacy_only`; avoid pairing Claire + Clara) and zero `locked_role`/`forbidden_roles` violations.
- **No 3+ Consecutive Identical Layouts (STRICT):** Scan `beats[*].layout` sequentially — flag and diversify ANY run of **3 or more consecutive beats** sharing the same `layout`. Confirm all 5 layouts (`split_explain`, `center_focus`, `vs_table`, `dialogue_bubble`, `full_cutaway`) alternate at macro intervals (`30–60s`).
- **Valid `midroll_pause` Placement (STRICT):** Confirm **3 explicit `midroll_pause: true`** beats placed near **`~2:30`, `~5:30`, and `~8:30`** on complete narrative thoughts (NEVER mid-sentence, never in `0:00–1:30` intro or final 60s outro), each followed immediately by a `QG-7` Chapter Mini-Hook.
- **Micro-Sync `cues`, `.callout` Restraint, `camera` & `"bgm": "stop"`:**
  - Verify `cues` trigger every **2–4s** inside beats and every `cue.word` exists verbatim in its `beat.text` (with sane `fallback_pct` in `[0.0, 1.0]`).
  - Verify `callout` is used **ONLY for 1–3 word punch accents** on key reveals (NOT on every beat; `null`/omitted on standard beats).
  - Verify `camera` (`zoom_in`, `zoom_out`, `pan_left`, `pan_right`, `screen_shake`) fires on emotional reactions and `"bgm": "stop"` fires on negative narrative twists (with `"bgm": "resume"` afterward).
- **Cutaway & Asset Integrity:** Confirm every non-null `cutaway_img` and `bgm_path` resolves cleanly (or relies on documented procedural fallback) with PG-13 safe, watermark-free visuals.

## Part 2 — Mandatory Pre-Render QA Gate (Visual, Numeric & Kokoro/Whisper Audio)
Run ALL 4 audits before final Kaggle MP4 render:

### (a) 0% Volume Mute Autoplay & Conceptual Meaning Test (`QG-6`)
- Export an HTML preview (`--export-html`) or inspect `--dry-run --preview 30` completely muted (`0%` volume):
  - **Beat 1 Silent Mirror (`0:00–0:05`):** Premise readable silently in `<1s`, mirroring `00_packaging_lock.json` subject, key prop, and palette without spoiling the core mystery; ZERO `0:00` logo bumpers.
  - **Conceptual Meaning Over Literal Idiom:** Flag and rewrite any visual widget or cutaway that depicts a figurative idiom literally instead of showing the underlying mechanism.
  - **Visual Rhythm:** Confirm active pose/cue shifts every `2–4s` and zero dead static stretches.

### (b) 100% Two-Layer Spoken-to-Visual Numeric Sync (`QG-1`)
- Cross-check every number, dollar amount, percentage, multiplier, and decade inside `visual.props`, `callout`, and `speech_bubble` against `beat.text`:
  - **Spoken Layer (`beat.text`):** 100% natural spoken English words for Kokoro ONNX (zero raw digits, `$`, `%`, or `3.5x`/`2x` shorthand), obeying `QG-2` (currency cap), `QG-3` (citation compression), `QG-4` (decade rule), and `RL-4` (zero assumed viewer dollar totals).
  - **Visual Layer (`visual.props` / `callout`):** Crisp numeric/symbolic formatting (`3.5x`, `$144`, `50%`, `$10,000`) with **100% mathematical value parity** against spoken words.

### (c) Kokoro ONNX & `faster_whisper` Audio QA Gate (Pre-TTS & Post-TTS)
- **Pre-TTS Phonetic Check:** Verify clean spoken pronunciation for acronyms (`A-P-R`), proper nouns, and currency/number phrasing across `beats[*].text`; confirm `speed` stays within natural bounds (`0.95–1.10`) and zero em-dashes/semicolons/Unicode hyphens break Kokoro prosody.
- **Post-TTS & Whisper Alignment QA:** Audit synthesized Kokoro clips and `faster_whisper` word timestamps before final assembly to catch:
  - Cross-beat pronunciation drift on character names or recurring terms.
  - Articulation glitches, clipped syllables, unnatural cadence breaks, or unmatched `cue.word` timestamps falling back unexpectedly.
  - Clean `1.0s` silence at all 3 `midroll_pause: true` markers and crisp `"bgm": "stop"` / `"resume"` ducking transitions.
- Patch any flagged beat text/cue and regenerate at the beat level before full render.

### (d) Legacy `ep01`–`ep11` Compatibility & Native Shorts
- For legacy `ep01`–`ep11` audits ONLY, run `python3 scripts/validate_build.py episodes/<ep> --check` (and `--strict-thumbnails` for Stage 2) and preserve `04_scenes.csv` / `@CHAR_REF_BG` / pure white skin invariants without modifying protected episodes.
- For native Shorts (`@config/shorts_specs.json`), enforce `@config/character_cast.json` (no `Marcus`), `0` transition SFX, and `0` assumed viewer dollar totals.