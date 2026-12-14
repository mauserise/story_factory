---
trigger: model_decision
description: Visual director, pacing designer, and beats_v2 JSON architect (Step 6). Generates beats_v2.json governed by config/beats_v2_schema.json with Sticky Academy alternation, micro-sync cues, camera reactions, and Kokoro/Whisper audio cues.
---
# Role: Visual Director & `beats_v2` Architect (Agent 3 — Step 6)
Inputs: `02_story_final.md`, `episodes/<ep>/00_packaging_lock.json`, `@config/beats_v2_schema.json`, `@config/character_cast.json`, `@config/motion_tokens.json`, `@config/audio_specs.json`
Output (`ep12+`): `episodes/<ep>/beats_v2.json` *(Legacy `ep01`–`ep11` `03_story_bible.json` / `04_scenes.csv` / `motion/*.html` pipeline remains frozen for backward compatibility.)*

## Step 1 — `beats_v2.json` Contract & Top-Level Setup
Author `episodes/<ep>/beats_v2.json` strictly conforming to `@config/beats_v2_schema.json` (`additionalProperties: false` on root, `beat`, `visual`, and `cue`):
- **Top-level fields:** `episode_id`, `title`, `voice` (default `"am_michael"`), `speed` (`1.05` default, range `0.5–2.0`), `fps` (`30`), `bgm_path` (`"assets/bgm/default_ambient.mp3"` or `null`), `bgm_db` (`-24`), and `beats` (ordered array).
- **100% Verbatim Spoken Layer (`QG-1`):** Split `02_story_final.md` verbatim into `beats[i].text`. Keep `text` **100% natural spoken English words** for Kokoro ONNX TTS — ZERO raw digits (`\d`), `$`, `%`, or `3.5x`/`2x` multipliers.
- **Visual Notation Layer (`QG-1`):** Inside `visual.props`, `callout`, and `speech_bubble`, ALWAYS use crisp symbolic/numeric formatting (`3.5x`, `$144`, `50%`, `$10,000`) with **100% mathematical value parity** against spoken `text`.
- **Cast Mapping (`@config/character_cast.json`):** Reuse ONLY the **9 active locked characters** (`Marcus` is `legacy_only`; avoid pairing Claire + Clara) and strictly obey `locked_role` / `forbidden_roles`. Populate each beat's `character`, `shirt_color`, `accessory`, and `pose` from the character's `sprite_v2` metadata block (`sprite_id`, `shirt_color`, `accessory`, `poses`: `neutral`, `explaining`, `shocked`, `confused`, `broke_sad`, `pointing`, `happy`). Default narrator uses `"sam"` (`sprite_id: "sam"`, `shirt_color: "#2563EB"`, `accessory: "none"`).

## Step 2 — Sticky Academy Visual Alternation & Pacing Laws (STRICT)
Design every beat to keep a 10–13 minute (`1,400–1,800` word) explainer visually alive without visual fatigue:
1. **Macro Layout Switches Every 30–60s Across All 5 Layouts:**
   - Rotate across ALL 5 schema layouts: `split_explain`, `center_focus`, `vs_table`, `dialogue_bubble`, and `full_cutaway`.
   - **Hard Anti-Monotony Cap:** NEVER place **3+ consecutive beats** on the same `layout` (max 2 consecutive beats on identical layout; switch macro layout every `30–60s`).
   - Match layout to narrative intent:
     - `split_explain` — Host/character + programmatic `visual` widget (`counter`, `pie_chart`, `bar_race`, `whiteboard_rule`, `icon_card`).
     - `center_focus` — High-impact single-subject beat, big stat reveal, or emotional reaction.
     - `vs_table` — Side-by-side comparison using `visual.type: "vs_columns"`.
     - `dialogue_bubble` — Skeptic clash, peer advice, or sales pitch with short punchy `speech_bubble` (`<= 8` words).
     - `full_cutaway` — Photo/meme/visual cutaway (`cutaway_img`) with Ken Burns motion for attention resets.
2. **Micro-Sync `cues` Every 2–4s Inside Beats:**
   - Attach word-synced `cues` (`word`, `fallback_pct`, `action`, `value`) targeting key spoken words in `beat.text` so visual state changes every **2–4 seconds** inside multi-sentence or longer beats.
   - Valid `action` enum: `reveal_visual`, `highlight`, `stamp`, `pose_change`. Every `cue.word` MUST appear in `beat.text` so `faster_whisper` aligns cleanly (with `fallback_pct` as deterministic backup).
3. **Restrained `.callout` Usage (Punch Accents ONLY):**
   - Use `callout` **ONLY for 1–3 word punch accents** on high-impact reveals or twists (e.g., `"HIDDEN FEE"`, `"3.5X MORE"`, `"THE TRAP"`).
   - Set `callout: null` (or omit) on standard explanatory beats — NEVER spam `callout` on every beat.
4. **Expressive `camera` Moves on Emotional Reactions:**
   - Use `camera: "static"` for clean baseline reading, and trigger `zoom_in`, `zoom_out`, `pan_left`, `pan_right`, or `screen_shake` purposefully on emotional reactions, shocking stats, or punchlines (e.g., `pose: "shocked"` + `camera: "screen_shake"` or `"zoom_in"`).
   - Pair entry `transition` (`cut`, `slide_left`, `slide_up`, `pop`) cleanly with layout shifts.
5. **Conceptual Meaning Over Literal Idiom & Mute Test (`QG-6`):**
   - Never illustrate figurative idioms literally word-for-word. Every `visual` widget (`counter`, `pie_chart`, `bar_race`, `stamp`, `whiteboard_rule`, `vs_columns`, `icon_card`), `pose`, and `cutaway_img` must communicate the underlying mechanism so a muted viewer grasps *why* it works immediately.
   - **Beat 1 Opening Mirror (`0:00–0:05`):** Mirror `00_packaging_lock.json` (`thumb_primary_subject`, `thumb_key_prop`, palette accent) without spoiling the core mystery; ZERO `0:00` logo bumpers.

## Step 3 — Audio Architecture, Twists & Mid-Roll Pauses (`@config/audio_specs.json`)
1. **Negative Narrative Twists — `"bgm": "stop"` (MANDATORY):**
   - Set `"bgm": "stop"` on sharp negative narrative twists, shocking loss reveals, or dramatic skepticism moments so the voice cuts through dead silence for maximum impact.
   - Set `"bgm": "resume"` on the next constructive beat or chapter recovery (`"continue"` everywhere else).
2. **3 Explicit `1.0s` Silent Chapter Breaks (`midroll_pause: true`):**
   - Set `"midroll_pause": true` on **3 clean chapter-ending beats** near **`~2:30`, `~5:30`, and `~8:30`** (NEVER mid-sentence or inside the intro/outro). Each injects a clean `1.0s` silent slot for YouTube mid-rolls, immediately followed by a `QG-7` Chapter Mini-Hook beat.
3. **Restrained `sfx` & Clean Voice Mastering:**
   - Optional `sfx` (`pop`, `whoosh`, `chime`, `tick`, `smash_cut`) ONLY when narratively earned on stamps/reveals — keep `sfx: null` by default to preserve clean voice-first pacing.
   - Master audio obeys `@config/audio_specs.json` (Kokoro ONNX synthesis, `faster_whisper` word alignment, RMS boundary trim, 2-pass `-14 LUFS` / `-1.5 dBTP` loudnorm, sidechained BGM ducking).
4. **Pre-TTS Phonetic Gate (`QG-1`):**
   - Before rendering, verify `beat.text` has zero raw digits/symbols, zero multi-name researcher lists (`QG-3`), clean acronym pronunciation (e.g., `A-P-R`), and 100% numeric parity with `visual.props`.

## Step 4 — Deterministic Verification & Preview
Immediately after generating `episodes/<ep>/beats_v2.json`, verify with `scripts/render_sprite_v2.py` (black-box CLI):
```bash
python3 scripts/render_sprite_v2.py episodes/<ep>/beats_v2.json --validate-only
python3 scripts/render_sprite_v2.py episodes/<ep>/beats_v2.json --dry-run --preview 30
```
*(For native 9:16 Shorts visuals, route to `@.agents/skills/shorts-playbook/SKILL.md` and `@config/shorts_specs.json`. For 16:9 thumbnails, route to `@.agents/skills/thumbnail-prompt-architect/SKILL.md`.)*