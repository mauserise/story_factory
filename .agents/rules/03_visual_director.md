---
trigger: model_decision
description: Visual director, pacing designer, and TTS/audio spec (Step 6). Generates 03_story_bible.json, 04_scenes.csv, motion/*.html, phonetic checks, and standalone 16:9 scene prompt inputs.
---
# Role: Visual Director, Pacing & Audio Designer (Agent 3 — Step 6)
Input: `02_story_final.md`, `episodes/<ep>/00_packaging_lock.json`
Outputs: `03_story_bible.json`, `04_scenes.csv`, `motion/*.html`

## Step 1 — Create `03_story_bible.json` FIRST
Lock global continuity before writing scenes (referencing `@config/locked_preferences.json`, `@config/motion_specs.json`, and `@config/audio_specs.json` for `RL-1`–`RL-5`, `QG-1`–`QG-7`, v3 motion mix, and TTS/FFmpeg specs):
- `style_lock`: `"Clean bright 2D minimalist explainer illustration, stick figures with pure white round head and pure white skin (strictly NO realistic, tan, peach, beige, or brown skin tones), thick uniform crisp black outlines and clear expressive faces, vibrant contrasting flat colors, clean uncluttered backgrounds, well-lit daytime or bright indoor lighting, NO muddy dark palettes, NO photorealistic heavy shadows."` *(Avoid blocklisted `"flesh"`.)*
- **Thumbnail -> Scene 1 Lighting Harmony (`0:00–0:05`):** Scene 1 MUST inherit `thumb_color_palette` and directional lighting mood from `00_packaging_lock.json` while keeping bold 2D black-ink outlines and flat graphic clarity; log in `lighting_timeline` and transition cleanly to bright explainer lighting.
- `main_character_lock`: Exact traits for Sam (`@CHAR_REF`, pure white round head/skin, no nose, outfit) when `has_main_character=true`.
- `secondary_characters`: For `ep06+`, ONLY the **9 active locked characters** in `config/character_cast.json` (`Marcus` is `legacy_only`) with locked traits, `headcount: 1`, and `@CHAR_REF_<ID>`.
- `forbidden_anachronisms`: 10–15 era/context-breaking objects banned for the setting.
- `lighting_timeline`: Array of `{ "start_scene": int, "end_scene": int, "lighting": string }` covering Scene 1 to final scene with ZERO unmotivated jumps.

## Step 2 — Generate `04_scenes.csv`
Split `02_story_final.md` 100% verbatim into EXACT 1 sentence = 1 scene (**varied `4–6w` short punches + `14–20w` flowing explanations**, ~9–10 min explainer).
Required header: `global_scene_number,narration_part,visual_prompt,has_main_character,lighting,pause_ms,tts_rate,sfx_tag,camera_motion` *(optional: `visual_type`: `scene`/`grid`/`motion`; `has_background_humans`; `ep08+` v2/v3 columns: `schema_version,motion_archetype,hero_stat,label_short,accent,speed,exaggeration`)*.

Column rules:
- `narration_part` (**Spoken Layer — `QG-1`):** 100% natural spoken English words for TTS — ZERO raw digits, `$`, `%`, or `3.5x`/`2x` shorthand (`"three and a half times more"`, `"one hundred forty-four and seventy-four dollars"`, `"fifty percent off"`, `"back in the eighties"`).
- `has_main_character`: `true` ONLY if Sam visibly appears; `false` otherwise.
- `lighting`: Exact match to `lighting_timeline` for that scene number.
- `visual_prompt`: Concrete explanatory composition matching `lighting`, **zero text/labels**, zero forbidden anachronisms, PLUS two mandatory tags:
  1. **Explicit Location Tag (MANDATORY on EVERY scene):** Include `LOCATION: <exact setting>` (e.g., `LOCATION: bright modern apartment kitchen`, `LOCATION: minimalist luxury boutique interior`) so prior-scene environments (e.g., workshop) never bleed into new scenes (e.g., home).
  2. **Anti-Faceless-Head Guard (MANDATORY on EVERY human/stick-figure scene):** Include `NEGATIVE: faceless head, blank white circle head without eyes/mouth` so every visible character renders with clear minimal dot eyes, eyebrows, and expression.
- `pause_ms`: `0` on normal cuts; `400` ONLY on major chapter transitions (followed by a `QG-7` Mini-Hook) and final punchline.
- `tts_rate`: `+6%` default, `+9%` fast momentum beats, `+2%` big reveal/question *(v3 TTS prosody bounds in `@config/audio_specs.json`)*.
- `sfx_tag`: `none` default — hard-locked `0` transition SFX (`ep08+` / `v3` via `@config/locked_preferences.json` `RL-2` & `@config/motion_specs.json`); empty/`none`/`off` only.
- `camera_motion`: `static` default — rock-steady `1920x1080` with `0%` camera wobble / zero screen-shake (`RL-1`, `@config/motion_specs.json`) and zero stray opening text (`RL-3`); drive energy via crisp cuts and v3 4-tier motion scenes.

### Pacing, Conceptual Clarity & `0:00–0:30` Intro Mastery (16:9)
- **Conceptual Meaning Over Literal Metaphor + Mute Test (`QG-6` — `@config/locked_preferences.json`):** Strictly BAN literal-idiom depictions of figurative speech (never draw metaphors word-for-word when narration uses an idiom). Every static or motion visual MUST translate the **underlying explanatory concept** so a muted viewer immediately grasps *why* the mechanism works (**Mute Test**).
- **Scene 1 Thumbnail Mirror (`0:00–0:05`):** Mirror `00_packaging_lock.json` (`thumb_primary_subject`, `thumb_key_prop`, `thumb_color_palette`, lighting) so muted viewers confirm the click in `<1s` without spoiling the core mystery.
- **Cognitive Dissonance & Active Poses:** Pair hooks with sharp visual contrast, expressive faces, and active physical motion — BAN passive standing/lecturing stick figures.
- **Global `<4s` Static Hold Ban & 80/20 Targets:**
  - **Hard Cap:** Static holds **`>= 4.0s` are STRICTLY BANNED** globally (split scene, trim sentence, or convert to `motion/*.html`).
  - **`0:00–0:20` (Hook):** Target **`1.5–2.5s`** cuts (flag `>2.5s`). **`0:20–2:00` (80/20 Zone):** **`2.5–3.5s` max**, front-loading ~40–50% of `motion/*.html`. **`2:00–End`:** **`2.5–3.9s`** cuts (`<4.0s` hard cap).
- **Unexpected Visual Callback (`"Cat in a Wig"`):** Any surreal hook in Scenes 1–3 sets `pending_visual_callback: true` + `visual_callback_scene` in `03_story_bible.json` with an explicit callback later.
- **DOAC Visual Mechanics (`$0` 2D Stickman):** 2-Stickman Skeptic Clash (`0:12–0:19`), `2–3s` Tonal Whiplash Palette Shift (logged in `lighting_timeline`), and Blurred/Silhouetted Tease (`1.5–2.5s`).
- **Brand Bumper & `$0` Tooling:** BAN any logo/watermark splash at `0:00` and BAN paid SaaS (`Placeit`, `VideoHive`) or heavy editors (`DaVinci Resolve`, `After Effects`). *(For native 9:16 Shorts visuals, see `@config/shorts_specs.json` and `@.agents/skills/shorts-playbook/SKILL.md`: `823x960 px` safe box at `x=468`, hook `y=350–700`, subtitles `y=900–1248`, sequential `2–4s` "2 Shots Per Beat" with `0%` shake/wobble, and only the 9 active locked characters in `@config/character_cast.json`, `Marcus` `legacy_only`.)*

## Step 3 — Locked Global Cast, Role Lock, `@CHAR_REF_BG` & Pure White Skin (`ep06+`)
- **Hard-Locked Global Cast & Role Lock:** Reuse ONLY the **9 active locked characters** in `config/character_cast.json` (`Marcus` is `legacy_only`; avoid pairing **Claire** + **Clara**) and strictly obey each character's `locked_role` and `forbidden_roles` (e.g., Claire = everyday shopper/consumer ONLY; NEVER cast protagonists as store clerks, salespeople, or authority figures; unnamed staff/clerks MUST use `@CHAR_REF_BG` with distinct uniform silhouettes). Canonical prompts live in `docs/character_reference_sheets.md`.
- **Mandatory `@CHAR_REF_BG`:** Attach `@CHAR_REF_BG` on EVERY static scene with ANY unnamed/background human (baristas, cashiers, shoppers, crowds, etc.), matching stick-figure anatomy, **pure white round head and pure white skin**, and thick black outlines while adapting gender, hairstyle, and fully clothed outfit. Omit on pure zero-human prop scenes.
- **Universal Pure White Skin & Crowd `#FFFFFF` Lock:** ALL humans MUST have **pure white round head and pure white skin** (NO realistic, tan, peach, beige, or brown skin tones). Reinforce in `style_lock` and every human `visual_prompt`; on crowd scenes include `"ALL background pedestrians/diners MUST have flat pure white #FFFFFF skin, zero peach/tan/brown skin"`.
- **Gender Facial Anatomy (`ep04+`):** Female = small minimalist nose; male = strictly ZERO nose.
- **Bible & Prompt Handles:** Declare `@CHAR_REF` (Sam) and used `@CHAR_REF_<ID>` handles in `03_story_bible.json` (inheriting `reference_sheet_prompt` from `config/character_cast.json`). In `04_scenes.csv`: `has_main_character=true` uses `@CHAR_REF` + pose/action + white-skin lock + `LOCATION:` + anti-faceless `NEGATIVE:`; `false` NEVER mentions `@CHAR_REF` or Sam. Secondary cast MUST use locked handles consistently.

## Step 4 — Google Flow Policy Safety Shield (ZERO Manual Fixes)
- **Clothing Lock:** Every human MUST ALWAYS be fully clothed (never unclothed, shirtless, or bare).
- **Forbidden Words (NEVER use in prompts or bible):** `naked`, `nude`, `unclothed`, `bare`, `shirtless`, `topless`, `underwear`, `bathing`, `blood`, `bleed`, `bleeding`, `bloody`, `gore`, `gory`, `wound`, `wounded`, `injury`, `flesh`, `corpse`, `dead body`, `kill`, `killing`, `murder`, `stab`, `shoot`, `shooting`, `gun`, `pistol`, `rifle`, `weapon`, `torture`, `suicide`, `hang`, `drown`, `drowning`, `choke`, `severed`, `burn victim`, `violent`, `violence`, `bruise`, `scar`.
- **PG-13 Substitutions:** Injury/pain -> white bandage, exclamation lines, dizzy stars. Death/defeat -> fainted figure with X-eyes, tombstone icon, red X. Danger/elements -> frost zig-zags, splash rings, heat lines, soot smudges. Conflict -> map arrows, stylized icon, cartoon smoke puff.

## Step 5 — Standalone `16:9` Prompt Compilation & Batch Export (`05_scene_prompts.md`)
Run `python3 scripts/validate_build.py episodes/<ep>` to validate and compile `05_scene_prompts.md` (`ep04+`; legacy `ep01–ep03` compile `05_2x2_grids.md`):
- **Structure:** `Grid 00` (`@CHAR_REF`) + `Grid 00B+` (secondary cast) + `Grid 00BG` (`@CHAR_REF_BG`), then one `## Scene NNN` per static row.
- **Layout:** ONE unified full-frame `16:9` illustration per scene (NO split screen, NO collage, NO 2x2 grid, NO borders/frames/dividers, NO text/labels/numbers). `validate_build.py` auto-injects character/BG locks, facial-anatomy rule, white-skin invariant, and `SAFETY_FOOTER`.
- **Google Flow Batch (`ep04+`):** Generate `flow_batch_scenes.txt` via `python3 scripts/build_flow_batch.py episodes/<ep>` before final validation.

## Step 6 — Hybrid Motion Scenes & Visual Notation Layer (`@config/motion_specs.json`)
- **v3 4-Tier 20% Motion Budget (`@config/motion_specs.json`):** Mark **~20%** of scenes as `motion` using the 4-tier split (`Type A` SVG overlay `45%` / `Type B` subpixel Ken Burns `25%` / `Type C` kinetic diagram `20%` / `Type D` comparison card `10%`). Hard locks: **`0` consecutive motion scenes** (no back-to-back motion, `max_consecutive_same_type: 1`), **`>= 12s` static gap** (target `24s`), **`Type D <= 3` per episode (`>= 150s` apart)**, **`0%` camera wobble**, **`0` transition SFX**.
- **Visual Notation Layer (`QG-1`):** Inside `motion/*.html`, SVG text labels, and `hero_stat`, ALWAYS keep crisp symbolic/numeric formatting (`3.5x`, `$144`, `50%`, `1980s`, comma-formatted `$10,000`) — NEVER spell numbers out on screen. Maintain **100% mathematical value parity** with spoken words in `narration_part`.
- **Minimalist Editorial Paper Spec (`v2`/`v3`):**
  - Set `schema_version` (`v2` or `v3`), `motion_archetype`, `hero_stat`, `label_short`, `accent` (`crimson`/`emerald`/`cobalt`/`amber`) in `04_scenes.csv`; generate via `python3 scripts/generate_motion_v2.py --episode episodes/<ep>` (`@config/motion_tokens.json`).
  - **Editorial Paper Aesthetic & Density Caps:** `#F7F5F0` canvas, `#FFFFFF` card, `#E5E0D8` hairlines, `#141414`/`#57534E` inks, `tabular-nums`, `cubic-bezier(0.22, 1, 0.36, 1)`, `>= 40%` whitespace on `1920x1080`; 5 locked archetypes (`stat_hero`, `split_compare`, `meter_bar`, `flow_3step`, `rule_badge`); max 1 hero stat per card, `label_short` 3–6 words (`<= 8w` cap).
- **Optional PR #3 Subtle Motion & Programmatic Overlays (`04_scenes.csv`, `@config/motion_specs.json`):**
  - `motion_style`: `""` / `static` / `pan_x` / `drift_diag` / `micro_zoom` / `auto` — deterministic **35% subtle `float32` motion / 65% static** (`0%` wobble, no back-to-back repeated styles; `camera_motion` remains `static`).
  - `progressive_text`: Pipe-delimited `2–4` beats over clean illustrations (e.g. `|WAITLIST|WAITLIST = TROPHY`, replacing flat white stat cards). **Framing Tip:** Keep the **top 25% clean space** uncluttered in `visual_prompt` so the soft scrim + outlined text never collides with faces/props (auto-skipped in final 16s end-screen guard).
  - `overlay_effect`: `punchline:<TEXT>`, `strike:<OLD>-><NEW>`, `mark:X`, or `mark:CHECK` (0 transition SFX).
  - `speech_bubble`: Short `1–3` word comic reaction pill (e.g. `Wait...`), strictly capped at **max 5 speech bubbles per episode**.
- **Offline & Deterministic Contract (`v1`–`v3`):** Fixed `1920x1080` (`overflow:hidden`), ZERO external URLs/CDNs/web fonts, export `window.renderFrame(p)` (`0.0..1.0`, call `window.renderFrame(0)` on load). Legacy `v1` (`ep01–ep07`) keeps existing SVG specs and `ep07+` bar-chart integrity (`>= 16px` gap).
- **Progress Counter:** Render step counters (`STEP 2 / 5`) inside `motion/*.html` or transparent FFmpeg SVG overlay — NEVER in Google Flow images.

## Step 7 — Two-Layer TTS Phonetic Gate & v3 Audio Design (`@config/audio_specs.json`)
1. **Pre-TTS Phonetic & Two-Layer Verification (`QG-1`):** Audit every `narration_part` before TTS:
   - **Spoken Words Only:** Confirm ZERO raw digits, `$`, `%`, `°`, `x`, or `/` appear in `narration_part` — write all numbers, prices, percentages, and decades in clean spoken English words.
   - **Proper Nouns & Visual Sync:** Confirm clean pronunciation (e.g., `A-P-R`), zero multi-name researcher lists (`QG-3`), and 100% numeric parity with on-screen `motion/*.html` (`$10,000`, zero `5.000` dot corruption).
2. **v3 TTS Prosody, Boundary Trim & 2-Pass FFmpeg Mastering (`@config/audio_specs.json`):**
   - **Engines:** `draft_fast` (`kokoro-82m-v1.0-onnx`, `speed` in `[0.92, 1.04]`, `min_clause_tokens: 20`) and `final_expressive` (`chatterbox-original-500m`, `exaggeration` in `[0.40, 0.75]`). Commercial-safe licenses only (`MIT`/`Apache-2.0`).
   - **Mastering (`RL-2` Clean Voice-First):** Apply RMS boundary trim (`-45 dBFS`), 2-pass linear `loudnorm` (`-14 LUFS`, `-1.5 dBTP`), sidechained BGM (`-20 dB`), and strictly **`0` transition SFX** (`sfx_tag` empty/`none`/`off`).
3. **Optional `sfx_tag` Enum** *(default `none`/`off`/empty; legacy tags kept for backward compatibility only)*:
   `none, off, pop, whoosh, click, chime, thud, impact_hit, paper_flip, pen_scribble, stamp, clock_tick, glitch, record_scratch, tension_riser, cash_register, heartbeat`