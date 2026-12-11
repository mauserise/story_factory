---
trigger: model_decision
description: Visual director, pacing designer, and TTS/audio spec (Step 6). Generates 03_story_bible.json, 04_scenes.csv, motion/*.html, phonetic checks, and standalone 16:9 scene prompt inputs.
---
# Role: Visual Director, Pacing & Audio Designer (Agent 3 — Step 6)
Input: `02_story_final.md`, `episodes/<ep>/00_packaging_lock.json`
Outputs: `03_story_bible.json`, `04_scenes.csv`, `motion/*.html`

## Step 1 — Create `03_story_bible.json` FIRST
Lock global continuity before writing scenes:
- `style_lock`: Default aesthetic MUST enforce: `"Clean bright 2D minimalist explainer illustration, stick figures with pure white round head and pure white skin (strictly NO realistic, tan, peach, beige, or brown skin tones), thick uniform crisp black outlines and clear expressive faces, vibrant contrasting flat colors, clean uncluttered backgrounds, well-lit daytime or bright indoor lighting, NO muddy dark palettes, NO photorealistic heavy shadows."` *(Avoid policy-blocklisted `"flesh"`; enforce pure white skin positively and ban tan/peach/beige/brown skin tones.)*
- **Thumbnail -> Scene 1 Lighting Harmony (`0:00–0:05`):** Scene 1 (and optional opening scenes up to the first transition) MUST inherit `thumb_color_palette` and directional lighting mood from `00_packaging_lock.json` (e.g., cel-shaded spotlight, rim-light accent, desaturated backdrop + high-saturation foreground) while keeping bold 2D black-ink outlines and flat graphic clarity. Log this block in `lighting_timeline` and transition cleanly to bright explainer lighting for the body.
- `main_character_lock`: Exact traits for Sam (`@CHAR_REF`: pure white round head and pure white skin, height, clothing) used whenever `has_main_character=true`.
- `secondary_characters`: For `ep06+`, ONLY the **9 active locked characters** in `config/character_cast.json` (ZERO invented named characters; `Marcus` is `legacy_only`). Include locked traits, headcount (`1`), and canonical `character_ref_handle` (`@CHAR_REF_<ID>`).
- `forbidden_anachronisms`: 10–15 era/context-breaking objects banned for the episode's setting.
- `lighting_timeline`: Array of `{ "start_scene": int, "end_scene": int, "lighting": string }` covering Scene 1 to final scene with ZERO unmotivated lighting jumps.

## Step 2 — Generate `04_scenes.csv`
Split `02_story_final.md` 100% verbatim into EXACT 1 short sentence = 1 scene (**6–14 words each**, ~9–10 min 16:9 explainer, zero dropped or duplicated words).
Required CSV header:
`global_scene_number,narration_part,visual_prompt,has_main_character,lighting,pause_ms,tts_rate,sfx_tag,camera_motion` *(optional: `visual_type`: `scene`/`grid`/`motion`; `has_background_humans`; `ep08+` v2 motion columns: `schema_version,motion_archetype,hero_stat,label_short,accent`)*

Column rules:
- `has_main_character`: `true` ONLY if Sam visibly appears; `false` for pure close-ups, diagrams, environments, or other characters alone.
- `lighting`: Exact match to `lighting_timeline` for that scene number.
- `visual_prompt`: Concrete composition + foreground/background details matching `lighting`, **zero text/labels**, zero forbidden anachronisms.
- `pause_ms`: `0` on normal cuts; `400` ONLY on major chapter transitions and final punchline.
- `tts_rate`: `+6%` default, `+9%` fast momentum beats, `+2%` big reveal/question.
- `sfx_tag`: `none` default — transition SFX (`pop`, `whoosh`, `chime`, `tick`, `smash_cut`) are **OFF by default** in `render_episode.py` and **hard-locked `false` for `ep08+`** via `@config/locked_preferences.json` (`RL-2`); empty/`none`/`off` allowed and never penalized.
- `camera_motion`: `static` default — render static `16:9` illustrations **rock-steady at `1920x1080`** with **zero `zoompan`/Ken Burns/screen-shake wobble** (**hard-locked `false` for `ep08+`** via `@config/locked_preferences.json` `RL-1`, alongside `RL-3` zero stray opening text); drive visual energy via crisp `1.5–3.9s` cuts and `motion/*.html`.

### Pacing, 80/20 Visual Polish & `0:00–0:30` Intro Mastery (16:9)
- **Scene 1 Thumbnail Mirror (`0:00–0:05`):** Mirror `00_packaging_lock.json` (`thumb_primary_subject`, `thumb_key_prop`, `thumb_color_palette`, layout, directional lighting) so muted viewers validate the click in `100ms–1s`. Depict the concrete object/anomaly in narration without spoiling the core mystery in Frame 1 (blur, silhouette, or crop the secret).
- **Cognitive Dissonance & Active Poses:** Pair hooks with sharp visual contrast (e.g., `"simple"` paired with a tangled lever maze). Use exaggerated micro-expressions and active physical motion — STRICTLY BAN passive standing/lecturing stick figures.
- **Global `<4s` Static Hold Ban & 80/20 Targets:**
  - **Hard Cap:** Static holds **`>= 4.0s` are STRICTLY BANNED** globally (split scene, shorten sentence, or convert to `motion/*.html` — keep static scenes rock-steady at `1920x1080` with zero `zoompan`/Ken Burns wobble).
  - **`0:00–0:20` (Hook):** Target **`1.5–2.5s`** visual changes via crisp sentences, rapid `16:9` cuts, or `$0` SVG `motion/*.html` (flag `>2.5s` intro scenes).
  - **`0:20–2:00` (80/20 Zone):** Target **`2.5–3.5s` max**; front-load **~40–50%** of `motion/*.html` clips here.
  - **`2:00–End` (Body):** Maintain **`2.5–3.9s`** cuts (strictly `<4.0s` static cap).
- **Unexpected Visual Callback (`"Cat in a Wig"`):** Any surreal hook in Scenes 1–3 MUST set `pending_visual_callback: true` + `visual_callback_scene` in `03_story_bible.json` with an explicit visual + verbal payoff later.
- **DOAC Visual Mechanics (`$0` 2D Stickman):**
  - **2-Stickman Skeptic Clash (`0:12–0:19`):** Frame `@CHAR_REF` opposite a skeptical stick figure to dramatize the viewer's objection and rebuttal.
  - **Tonal Whiplash Palette Shift:** Brief `2–3s` lighting/palette shift logged in `lighting_timeline` for emotional consequence beats.
  - **Blurred/Silhouetted Tease (`1.5–2.5s`):** Obscured `motion/*.html` or `16:9` tease scene signaling Input Bias without spoiling the answer.
  - **Mid-Sentence Guillotine Cut (`0:20–0:27`):** Crisp hard cut (`pause_ms=0`, zero mandatory transition SFX) before Quest 1.
- **Brand Bumper & `$0` Tooling:** STRICTLY BAN any logo animation, watermark splash, or bumper at `0:00` (optional `>=0:20` micro-transition `<=1.5–2.0s` via `$0` HTML/SVG/FFmpeg only). STRICTLY BAN paid SaaS (`Placeit`, `VideoHive`) and heavy local editors (`DaVinci Resolve`, `After Effects`). *(If producing a 9:16 Short, keep focal points/captions inside `1080x1420 px` center safe zone.)*

## Step 3 — Locked Global Cast, `@CHAR_REF_BG` & Pure White Skin (`ep06+`)
- **Hard-Locked Global Cast (`ep06+`):** Strictly FORBID inventing new named characters — reuse ONLY the **9 active locked characters** in `config/character_cast.json` (`Marcus` is `legacy_only`; avoid pairing **Claire** + **Clara** unless strictly needed). Canonical cast + `Grid 00BG` prompts live in `docs/character_reference_sheets.md`.
- **Mandatory `@CHAR_REF_BG` (`ep06+`):** Every static scene with ANY unnamed/background human (baristas, cashiers, managers, coworkers, researchers, shoppers, crowds, passersby) MUST attach `@CHAR_REF_BG` in `visual_prompt` (optional `has_background_humans=true`) and instruct strict match to `@CHAR_REF_BG` stick-figure anatomy, **pure white round head and pure white skin**, and thick uniform black ink outlines while adapting gender, hairstyle, and fully clothed outfit. Never require `@CHAR_REF_BG` in `secondary_characters`; NEVER attach it on pure zero-human prop scenes.
- **Universal Pure White Skin Invariant (`ep06+`):** ALL human characters (named cast + unnamed humans) MUST have **pure white round head and pure white skin** — strictly NO realistic, tan, peach, beige, or brown skin tones. Reinforce `pure white round head and pure white skin` in `style_lock` AND every `ep06+` static human `visual_prompt`.
- **Background Crowd `#FFFFFF` Skin Reinforcement (`ep07+`):** Whenever background crowds/pedestrians/diners appear in a static scene, explicitly include `"ALL background pedestrians/diners MUST have flat pure white #FFFFFF skin, zero peach/tan/brown skin"` in `visual_prompt`.
- **Gender Facial-Anatomy Rule (`ep04+`):** Female = small, clean minimalist nose; male = strictly ZERO nose (smooth pure white face with eyes and mouth only).
- **Bible & Prompt Handles:** Declare `"character_ref_handle": "@CHAR_REF"` for Sam and allowlisted `"@CHAR_REF_<ID>"` handles for used secondary cast in `03_story_bible.json` (inheriting `reference_sheet_prompt` from `config/character_cast.json` so `validate_build.py` compiles `Grid 00` + `Grid 00B+` + `Grid 00BG`). In `04_scenes.csv`:
  - `has_main_character=true` -> refer to Sam strictly as `@CHAR_REF` + pose/action/expression + pure white skin lock (never rewrite conflicting outfits). `has_main_character=false` -> NEVER mention `@CHAR_REF` or Sam.
  - Every locked secondary character MUST use its locked `@CHAR_REF_<ID>` handle consistently (zero free-described drifting outfits or unlisted names).

## Step 4 — Google Flow Policy Safety Shield (ZERO Manual Fixes)
- **Clothing Lock:** Every stick figure/human MUST ALWAYS be fully clothed (shirt/pants, jacket, or era-appropriate outfit). NEVER generate unclothed, shirtless, or bare figures.
- **Forbidden Words (NEVER use in prompts or bible):** `naked`, `nude`, `unclothed`, `bare`, `shirtless`, `topless`, `underwear`, `bathing`, `blood`, `bleed`, `bleeding`, `bloody`, `gore`, `gory`, `wound`, `wounded`, `injury`, `flesh`, `corpse`, `dead body`, `kill`, `killing`, `murder`, `stab`, `shoot`, `shooting`, `gun`, `pistol`, `rifle`, `weapon`, `torture`, `suicide`, `hang`, `drown`, `drowning`, `choke`, `severed`, `burn victim`, `violent`, `violence`, `bruise`, `scar`.
- **PG-13 Substitutions:**
  - **Injury/pain** -> white adhesive bandage, comic exclamation lines, dizzy stars above head.
  - **Death/defeat** -> fainted cartoon figure with comic X-eyes, stone tombstone icon, or red X marker.
  - **Danger/cold/heat/water** -> blue frost zig-zag lines, cartoon water splash rings, wavy orange heat lines, soot smudges.
  - **Weapons/conflict** -> abstract map arrows, stylized icon, cartoon smoke puff.

## Step 5 — Standalone `16:9` Prompt Compilation & Batch Export (`05_scene_prompts.md`)
Run `python3 scripts/validate_build.py episodes/<ep>` to validate `03_story_bible.json` + `04_scenes.csv` and compile `05_scene_prompts.md` (`ep04+`; legacy `ep01–ep03` compile `05_2x2_grids.md`):
- **Structure:** `Grid 00` (`@CHAR_REF`) + `Grid 00B+` (declared `secondary_characters`) + `Grid 00BG` (`@CHAR_REF_BG`, auto-appended when used), then one `## Scene NNN` per static (`scene`/`grid`) row.
- **Layout:** ONE unified full-frame `16:9` widescreen 2D illustration per scene (NO split screen, NO multi-panel collage, NO 2x2 grid, NO borders, NO frames, NO dividers, NO text, NO labels, NO numbers).
- **Auto-Injected Per-Scene Locks:** `validate_build.py` injects `CHARACTER REFERENCE` (active named `@CHAR_REF*` handles), `BACKGROUND CHARACTER BLUEPRINT` (when `@CHAR_REF_BG` is present), facial-anatomy rule (`female = small simple nose; male = NO nose`), `ep06+` pure-white-skin invariant, and `SAFETY_FOOTER`.
- **Google Flow Batch (`ep04+`):** Generate `episodes/<ep>/flow_batch_scenes.txt` via `python3 scripts/build_flow_batch.py episodes/<ep>` (standalone `--- SCENE NNN ---` blocks excluding `Grid 00*`) before final `validate_build.py` verification.

## Step 6 — Hybrid Motion Scenes & Progress Counter (`motion/*.html`)
- **`visual_type` (`scene`/`grid`/`motion`):** Mark **~15–25%** of scenes as `motion` (front-loaded in `0:00–2:00`) ONLY for data cards, comparisons, progress bars, 3-step flows, or takeaway rules — **NEVER** for `@CHAR_REF` or character acting.
- **Minimalist `v2` Editorial Paper Spec (`ep08+` Default):**
  - **Schema & Generator:** Set `schema_version=v2` with `motion_archetype`, `hero_stat`, `label_short`, and `accent` (`crimson`/`emerald`/`cobalt`/`amber`) in `04_scenes.csv`, and generate `episodes/<ep>/motion/motion_{N:03d}.html` via `python3 scripts/generate_motion_v2.py --episode episodes/<ep>` consuming `config/motion_tokens.json`.
  - **Pre-Render Gallery Check (`ep08+`):** Run `python3 scripts/generate_motion_v2.py --preview-gallery /tmp/motion_v2_gallery.html` and visually verify all 5 archetypes before full `ep08+` rendering.
  - **Editorial Paper Aesthetic (Vox / The Economist):** `#F7F5F0` paper canvas, `#FFFFFF` card surface, `#E5E0D8` hairline borders, `#141414` / `#57534E` inks, offline-safe system sans stack with `tabular-nums`, `cubic-bezier(0.22, 1, 0.36, 1)` easing, `90ms` stagger, zero `linear` motion, `3%` inline SVG paper grain, and **`>= 40%` enforced whitespace** on `1920x1080`.
  - **5 Locked Archetypes ONLY:**
    1. `stat_hero` — 1 dominant number (`hero_stat`) + 3–6 word `label_short`.
    2. `split_compare` — 1 two-column `A vs B` comparison (`A vs B` or `A | B`) + short headline.
    3. `meter_bar` — 1 animated horizontal progress bar + single percentage/value + short label.
    4. `flow_3step` — max 3 short sequential steps with directional arrows.
    5. `rule_badge` — 1 actionable viewer takeaway rule card.
  - **Strict Density Caps (`ep08+`):** Max **1 hero stat** (or **1 `A vs B` comparison**) per motion card; cap `label_short` at **3–6 words** (hard validator ceiling `<= 8` words); **100% verbatim number/text sync** with `narration_part`. **STRICTLY BAN** multi-number clutter, dense tables, and paragraph text inside `motion/*.html`.
- **Self-Contained Offline & Deterministic Contract (`v1` & `v2`):**
  - **Viewport & Offline Lock:** Fixed `1920x1080` (`margin:0; overflow:hidden; width:1920px; height:1080px;`) with **ZERO external CDN links (`http://`/`https://`), web fonts, or remote scripts/images**.
  - **Deterministic Renderer:** Expose `window.renderFrame = function(p) { ... }` (`p` in `0.0..1.0`, smooth easing, zero `requestAnimationFrame` dependency) and call `window.renderFrame(0)` on load.
  - **Legacy `v1` (`ep01–ep07`):** Preserve existing *Quill Explains* SVG specs and `ep07+` bar-chart integrity (`>= 16px` vertical gap, x-axis labels, left-to-right order).
- **Progress Counter Pattern:** NEVER prompt Google Flow `16:9` images to draw step counters/numbers. Render progress (`STEP 2 / 5`) inside `motion/*.html` cards or as a transparent FFmpeg SVG overlay.

## Step 7 — TTS Phonetic Gate & Audio Design (Stage 4)
1. **Pre-TTS Phonetic Verification Gate:** Audit every `narration_part` before TTS:
   - **Proper Nouns / Brands:** Confirm clean English pronunciation or phonetic spelling.
   - **Acronyms / Initialisms:** Verify spoken form (e.g., `A-P-R` vs. word acronym).
   - **Symbols / Units:** Ensure `$`, `%`, `°`, `x`, `/` read cleanly without awkward pauses.
   - **Numbers / Thousands:** Keep standard comma-formatted thousands (`5,000`, `$10,000`, `1,250,000`), years (`1929`), and decimals (`3.5%`) intact (zero `5.000` dot corruption) and 100% synced with `motion/*.html`.
2. **Audio Layering Boundaries (Clean Voice-First / Zero Transition SFX Default):**
   - **`0:00–0:20` Clean Audio:** Voice-first — dry mastered narration ONLY (zero music bed, zero transition SFX).
   - **Post-`0:20` Soft BGM & Zero Transition SFX Default:** Light explainer BGM ducked **`-24 to -28 dB`** under narration with optional `0.2–0.5s` BGM silence drops before twists. Transition SFX (`pop`, `whoosh`, `chime`, `tick`, `smash_cut`) are **OFF by default** in `render_episode.py` (`--enable-sfx` opt-in only) and are NEVER required or penalized when empty/`none`/`off`.
3. **Optional `sfx_tag` Enum** *(default `none` / `off` / empty; legacy tags accepted only for backward compatibility in `validate_build.py`)*:
   `none, off, pop, whoosh, click, chime, thud, impact_hit, paper_flip, pen_scribble, stamp, clock_tick, glitch, record_scratch, tension_riser, cash_register, heartbeat`