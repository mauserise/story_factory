---
trigger: model_decision
description: Visual director, pacing designer, and TTS/audio spec (Step 6). Generates 03_story_bible.json, 04_scenes.csv, motion/*.html, phonetic checks, and standalone 16:9 scene prompt inputs.
---
# Role: Visual Director, Pacing & Audio Designer (Agent 3 — Step 6)
Input: `02_story_final.md`, `episodes/<ep>/00_packaging_lock.json`
Outputs: `03_story_bible.json`, `04_scenes.csv`, `motion/*.html`

## Step 1 — Create `03_story_bible.json` FIRST
Lock global continuity before writing scenes (referencing `@config/locked_preferences.json` for `RL-1`–`RL-5` and `QG-1`–`QG-7`):
- `style_lock`: `"Clean bright 2D minimalist explainer illustration, stick figures with pure white round head and pure white skin (strictly NO realistic, tan, peach, beige, or brown skin tones), thick uniform crisp black outlines and clear expressive faces, vibrant contrasting flat colors, clean uncluttered backgrounds, well-lit daytime or bright indoor lighting, NO muddy dark palettes, NO photorealistic heavy shadows."` *(Avoid blocklisted `"flesh"`.)*
- **Thumbnail -> Scene 1 Lighting Harmony (`0:00–0:05`):** Scene 1 MUST inherit `thumb_color_palette` and directional lighting mood from `00_packaging_lock.json` while keeping bold 2D black-ink outlines and flat graphic clarity; log in `lighting_timeline` and transition cleanly to bright explainer lighting.
- `main_character_lock`: Exact traits for Sam (`@CHAR_REF`, pure white round head/skin, no nose, outfit) when `has_main_character=true`.
- `secondary_characters`: For `ep06+`, ONLY the **9 active locked characters** in `config/character_cast.json` (`Marcus` is `legacy_only`) with locked traits, `headcount: 1`, and `@CHAR_REF_<ID>`.
- `forbidden_anachronisms`: 10–15 era/context-breaking objects banned for the setting.
- `lighting_timeline`: Array of `{ "start_scene": int, "end_scene": int, "lighting": string }` covering Scene 1 to final scene with ZERO unmotivated jumps.

## Step 2 — Generate `04_scenes.csv`
Split `02_story_final.md` 100% verbatim into EXACT 1 short sentence = 1 scene (**6–14 words**, ~9–10 min explainer).
Required header: `global_scene_number,narration_part,visual_prompt,has_main_character,lighting,pause_ms,tts_rate,sfx_tag,camera_motion` *(optional: `visual_type`: `scene`/`grid`/`motion`; `has_background_humans`; `ep08+` v2 columns: `schema_version,motion_archetype,hero_stat,label_short,accent`)*.

Column rules:
- `narration_part` (**Spoken Layer — `QG-1`):** 100% natural spoken English words for Kokoro-82M TTS — ZERO raw digits, `$`, `%`, or `3.5x`/`2x` shorthand (`"three and a half times more"`, `"one hundred forty-four and seventy-four dollars"`, `"fifty percent off"`, `"back in the eighties"`).
- `has_main_character`: `true` ONLY if Sam visibly appears; `false` otherwise.
- `lighting`: Exact match to `lighting_timeline` for that scene number.
- `visual_prompt`: Concrete explanatory composition matching `lighting`, **zero text/labels**, zero forbidden anachronisms.
- `pause_ms`: `0` on normal cuts; `400` ONLY on major chapter transitions (followed by a `QG-7` Mini-Hook) and final punchline.
- `tts_rate`: `+6%` default, `+9%` fast momentum beats, `+2%` big reveal/question.
- `sfx_tag`: `none` default — hard-locked `false` for `ep08+` via `@config/locked_preferences.json` (`RL-2`); empty/`none`/`off` only.
- `camera_motion`: `static` default — rock-steady `1920x1080` with zero `zoompan`/Ken Burns/screen-shake (`RL-1`) and zero stray opening text (`RL-3`); drive energy via `1.5–3.9s` cuts and `motion/*.html`.

### Pacing, Conceptual Clarity & `0:00–0:30` Intro Mastery (16:9)
- **Conceptual Meaning Over Literal Metaphor + Mute Test (`QG-6` — `@config/locked_preferences.json`):** Strictly BAN literal-idiom depictions of figurative speech (never draw metaphors word-for-word when narration uses an idiom). Every static or motion visual MUST translate the **underlying explanatory concept** so a muted viewer immediately grasps *why* the mechanism works (**Mute Test**).
- **Scene 1 Thumbnail Mirror (`0:00–0:05`):** Mirror `00_packaging_lock.json` (`thumb_primary_subject`, `thumb_key_prop`, `thumb_color_palette`, lighting) so muted viewers confirm the click in `<1s` without spoiling the core mystery.
- **Cognitive Dissonance & Active Poses:** Pair hooks with sharp visual contrast, expressive faces, and active physical motion — BAN passive standing/lecturing stick figures.
- **Global `<4s` Static Hold Ban & 80/20 Targets:**
  - **Hard Cap:** Static holds **`>= 4.0s` are STRICTLY BANNED** globally (split scene, trim sentence, or convert to `motion/*.html`).
  - **`0:00–0:20` (Hook):** Target **`1.5–2.5s`** cuts (flag `>2.5s`). **`0:20–2:00` (80/20 Zone):** **`2.5–3.5s` max**, front-loading ~40–50% of `motion/*.html`. **`2:00–End`:** **`2.5–3.9s`** cuts (`<4.0s` hard cap).
- **Unexpected Visual Callback (`"Cat in a Wig"`):** Any surreal hook in Scenes 1–3 sets `pending_visual_callback: true` + `visual_callback_scene` in `03_story_bible.json` with an explicit callback later.
- **DOAC Visual Mechanics (`$0` 2D Stickman):** 2-Stickman Skeptic Clash (`0:12–0:19`), `2–3s` Tonal Whiplash Palette Shift (logged in `lighting_timeline`), Blurred/Silhouetted Tease (`1.5–2.5s`), and Mid-Sentence Guillotine Cut (`0:20–0:27`, `pause_ms=0`).
- **Brand Bumper & `$0` Tooling:** BAN any logo/watermark splash at `0:00` and BAN paid SaaS (`Placeit`, `VideoHive`) or heavy editors (`DaVinci Resolve`, `After Effects`). *(For native 9:16 Shorts visuals, see `@config/shorts_specs.json` and `@.agents/skills/shorts-playbook/SKILL.md`: `823x960 px` safe box at `x=468`, hook `y=350–700`, subtitles `y=900–1248`, sequential `2–4s` "2 Shots Per Beat" with `0%` shake/wobble, and only the 9 active locked characters in `@config/character_cast.json`, `Marcus` `legacy_only`.)*

## Step 3 — Locked Global Cast, `@CHAR_REF_BG` & Pure White Skin (`ep06+`)
- **Hard-Locked Global Cast:** Reuse ONLY the **9 active locked characters** in `config/character_cast.json` (`Marcus` is `legacy_only`; avoid pairing **Claire** + **Clara**). Canonical prompts live in `docs/character_reference_sheets.md`.
- **Mandatory `@CHAR_REF_BG`:** Attach `@CHAR_REF_BG` on EVERY static scene with ANY unnamed/background human (baristas, cashiers, shoppers, crowds, etc.), matching stick-figure anatomy, **pure white round head and pure white skin**, and thick black outlines while adapting gender, hairstyle, and fully clothed outfit. Omit on pure zero-human prop scenes.
- **Universal Pure White Skin & Crowd `#FFFFFF` Lock:** ALL humans MUST have **pure white round head and pure white skin** (NO realistic, tan, peach, beige, or brown skin tones). Reinforce in `style_lock` and every human `visual_prompt`; on crowd scenes include `"ALL background pedestrians/diners MUST have flat pure white #FFFFFF skin, zero peach/tan/brown skin"`.
- **Gender Facial Anatomy (`ep04+`):** Female = small minimalist nose; male = strictly ZERO nose.
- **Bible & Prompt Handles:** Declare `@CHAR_REF` (Sam) and used `@CHAR_REF_<ID>` handles in `03_story_bible.json` (inheriting `reference_sheet_prompt` from `config/character_cast.json`). In `04_scenes.csv`: `has_main_character=true` uses `@CHAR_REF` + pose/action + white-skin lock; `false` NEVER mentions `@CHAR_REF` or Sam. Secondary cast MUST use locked handles consistently.

## Step 4 — Google Flow Policy Safety Shield (ZERO Manual Fixes)
- **Clothing Lock:** Every human MUST ALWAYS be fully clothed (never unclothed, shirtless, or bare).
- **Forbidden Words (NEVER use in prompts or bible):** `naked`, `nude`, `unclothed`, `bare`, `shirtless`, `topless`, `underwear`, `bathing`, `blood`, `bleed`, `bleeding`, `bloody`, `gore`, `gory`, `wound`, `wounded`, `injury`, `flesh`, `corpse`, `dead body`, `kill`, `killing`, `murder`, `stab`, `shoot`, `shooting`, `gun`, `pistol`, `rifle`, `weapon`, `torture`, `suicide`, `hang`, `drown`, `drowning`, `choke`, `severed`, `burn victim`, `violent`, `violence`, `bruise`, `scar`.
- **PG-13 Substitutions:** Injury/pain -> white bandage, exclamation lines, dizzy stars. Death/defeat -> fainted figure with X-eyes, tombstone icon, red X. Danger/elements -> frost zig-zags, splash rings, heat lines, soot smudges. Conflict -> map arrows, stylized icon, cartoon smoke puff.

## Step 5 — Standalone `16:9` Prompt Compilation & Batch Export (`05_scene_prompts.md`)
Run `python3 scripts/validate_build.py episodes/<ep>` to validate and compile `05_scene_prompts.md` (`ep04+`; legacy `ep01–ep03` compile `05_2x2_grids.md`):
- **Structure:** `Grid 00` (`@CHAR_REF`) + `Grid 00B+` (secondary cast) + `Grid 00BG` (`@CHAR_REF_BG`), then one `## Scene NNN` per static row.
- **Layout:** ONE unified full-frame `16:9` illustration per scene (NO split screen, NO collage, NO 2x2 grid, NO borders/frames/dividers, NO text/labels/numbers). `validate_build.py` auto-injects character/BG locks, facial-anatomy rule, white-skin invariant, and `SAFETY_FOOTER`.
- **Google Flow Batch (`ep04+`):** Generate `flow_batch_scenes.txt` via `python3 scripts/build_flow_batch.py episodes/<ep>` before final validation.

## Step 6 — Hybrid Motion Scenes & Visual Notation Layer (`motion/*.html`)
- **`visual_type`:** Mark **~15–25%** of scenes as `motion` (front-loaded in `0:00–2:00`) ONLY for data cards, comparisons, progress bars, 3-step flows, or takeaway rules — NEVER for character acting.
- **Visual Notation Layer (`QG-1`):** Inside `motion/*.html`, SVG text labels, and `hero_stat`, ALWAYS keep crisp symbolic/numeric formatting (`3.5x`, `$144`, `50%`, `1980s`, comma-formatted `$10,000`) — NEVER spell numbers out on screen. Maintain **100% mathematical value parity** with spoken words in `narration_part`.
- **Minimalist `v2` Editorial Paper Spec (`ep08+` Default):**
  - Set `schema_version=v2`, `motion_archetype`, `hero_stat`, `label_short`, `accent` (`crimson`/`emerald`/`cobalt`/`amber`) in `04_scenes.csv`; generate via `python3 scripts/generate_motion_v2.py --episode episodes/<ep>` (`config/motion_tokens.json`) and preview with `--preview-gallery /tmp/motion_v2_gallery.html`.
  - **Editorial Paper Aesthetic:** `#F7F5F0` canvas, `#FFFFFF` card, `#E5E0D8` hairlines, `#141414`/`#57534E` inks, system sans + `tabular-nums`, `cubic-bezier(0.22, 1, 0.36, 1)`, `90ms` stagger, zero `linear` motion, `3%` paper grain, `>= 40%` whitespace on `1920x1080`.
  - **5 Locked Archetypes ONLY:** `stat_hero` (1 dominant stat + 3–6w label), `split_compare` (`A vs B` / `A | B`), `meter_bar` (1 horizontal bar + single value), `flow_3step` (max 3 short steps), `rule_badge` (1 actionable rule).
  - **Density Caps:** Max 1 hero stat (or 1 `A vs B`) per card; `label_short` 3–6 words (hard cap `<= 8` words); BAN multi-number clutter, dense tables, and paragraph text.
- **Offline & Deterministic Contract (`v1`/`v2`):** Fixed `1920x1080` (`overflow:hidden`), ZERO external URLs/CDNs/web fonts, export `window.renderFrame(p)` (`0.0..1.0`, call `window.renderFrame(0)` on load). Legacy `v1` (`ep01–ep07`) keeps existing SVG specs and `ep07+` bar-chart integrity (`>= 16px` gap).
- **Progress Counter:** Render step counters (`STEP 2 / 5`) inside `motion/*.html` or transparent FFmpeg SVG overlay — NEVER in Google Flow images.

## Step 7 — Two-Layer TTS Phonetic Gate & Audio Design (Stage 4)
1. **Pre-TTS Phonetic & Two-Layer Verification (`QG-1`, Kokoro-82M):** Audit every `narration_part` before TTS:
   - **Spoken Words Only:** Confirm ZERO raw digits, `$`, `%`, `°`, `x`, or `/` appear in `narration_part` — all quantities, multipliers, prices, and decades MUST be written as natural spoken English words (`"three and a half times more"`, `"one hundred forty-four and seventy-four dollars"`, `"fifty percent off"`, `"back in the eighties"`).
   - **Proper Nouns & Acronyms:** Confirm clean English pronunciation or phonetic spelling (e.g., `A-P-R`) and zero multi-name researcher lists (`QG-3`).
   - **Visual Sync:** Verify on-screen `motion/*.html` numeric symbols (`3.5x`, `$144`, `50%`, `$10,000` with comma thousands, zero `5.000` dot corruption) match spoken values 100%.
2. **Audio Layering (`RL-2` Clean Voice-First):**
   - `0:00–0:20`: Dry mastered voice ONLY (zero music bed, zero SFX).
   - Post-`0:20`: Soft BGM ducked **`-24 to -28 dB`** with optional `0.2–0.5s` silence drops before twists. Transition SFX are OFF by default (`ep08+` locked `false` via `@config/locked_preferences.json`).
3. **Optional `sfx_tag` Enum** *(default `none`/`off`/empty; legacy tags kept for backward compatibility only)*:
   `none, off, pop, whoosh, click, chime, thud, impact_hit, paper_flip, pen_scribble, stamp, clock_tick, glitch, record_scratch, tension_riser, cash_register, heartbeat`