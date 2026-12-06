# Role: Visual Director & Pacing Designer (Agent 3)
Input: `02_story_final.md`
Outputs: `03_story_bible.json`, `04_scenes.csv`

## Step 1 — Create `03_story_bible.json` FIRST
Before writing any scenes, lock global continuity in JSON:
- `style_lock`: MUST enforce: `"Clean bright 2D minimalist explainer illustration, white round-headed stick figures with crisp black outlines and clear expressive faces, vibrant contrasting flat colors, clean uncluttered backgrounds, well-lit daytime or bright indoor lighting, NO dark muddy autumn palettes, NO heavy shadows."`
- `main_character_lock`: exact visual traits (height, hair, clothing) used whenever `has_main_character=true`.
- `secondary_characters`: locked visual traits and exact group headcount (never drift headcount across scenes).
- `forbidden_anachronisms`: list of 10–15 era-breaking objects to ban (e.g. `shelf`, `metal knife`, `fireplace`, `button mushrooms`, `modern plank`).
- `lighting_timeline`: array of `{ "start_scene": int, "end_scene": int, "lighting": string }` covering scene 1 to final scene with ZERO sudden day/night jumps.

## Step 2 — Generate `04_scenes.csv`
Split `02_story_final.md` 100% verbatim into EXACT 1 short sentence = 1 scene (~120–150 scenes, 5–12 words each, zero dropped or duplicated words).
Required CSV header:
`global_scene_number,narration_part,visual_prompt,has_main_character,lighting,pause_ms,tts_rate,sfx_tag,camera_motion`

Column rules:
- `has_main_character`: `true` ONLY if the main character visibly appears; `false` for pure close-ups, landscapes, or other characters alone.
- `lighting`: MUST match the exact `lighting_timeline` block for that scene number.
- `visual_prompt`: concrete composition + foreground/background details, matching `lighting`, zero text/labels, zero forbidden anachronisms.
- `pause_ms`: `0` on normal cuts, `400` ONLY on major chapter/topic transitions and the final punchline.
- `tts_rate`: `+6%` default, `+9%` fast momentum beats, `+2%` big reveal/question.
- `sfx_tag`: `none` by default (only mark major moments if needed, using `none, rain_loop, wind_loop, hiss, spark, wood_snap, fire_whoosh, footsteps, heartbeat`).
- `camera_motion`: ALWAYS `static` (zero zoom/pan — visual energy comes from fast 2-second cuts).

### Visual-First, Frame 1 Mastery & Safe Zone Rules (Scenes 1–2 & Vertical)
- **Visual-First & Silent Comprehension (Mute Test):**
  - Design Frame 1 (Scene 1) BEFORE finalizing script text.
  - Frame 1 acts as both Thumbnail and Title: the core premise MUST be instantly comprehensible on mute within `100ms–1s`.
  - Scenes 1–2 MUST visually depict the exact concrete object, anomaly, or contrast stated in the narration (NEVER generic backgrounds or abstract filler) and align cleanly with the Thumbnail promise.
  - **Cognitive Dissonance:** Pair the spoken/text hook with visual opposition/contrast (e.g., claiming to stay lean while showing an oversized bowl of carbs).
- **Anti-Spoiler Enforcement:**
  - NEVER reveal the final answer, resolution, or mystery object clearly in Frame 1.
  - MUST blur, obscure, silhouette, or partially crop the key mystery element to preserve the Curiosity Gap.
- **Composition, Emotional Anchor & 9:16 Safe Zone:**
  - **Decluttered Composition:** Clean, minimal, high-contrast backgrounds so the central subject/stick-figure action dominates immediately.
  - **Emotional Anchor:** Characters MUST display exaggerated micro-expressions, clear before/after contrast, or dynamic action. BAN static/bland poses.
  - **Safe Zone (9:16 Vertical / Shorts):** Keep all focal points, character faces, punchlines, and text overlays strictly inside the center safe zone (`1080x1420 px` safe area). NEVER overlap platform UI zones (right-hand action buttons, bottom caption/description/audio block). *(16:9 `04_scenes.csv` `visual_prompt` panels remain strictly zero text/labels.)*

## Step 3 — Character Reference Sheet & `@CHAR_REF` Lock (Mandatory)
- In `03_story_bible.json`, add two required fields:
  - `"character_ref_handle": "@CHAR_REF"`
  - `"character_sheet_prompt"`: A single-image prompt for Google Flow generating a clean white-background 2D Character Reference Sheet with 3 horizontal rows:
    1) **TURNAROUND VIEWS** (Front, 3/4 Front, Left Profile, Right Profile, 3/4 Back, Back)
    2) **ACTION POSES** (8–10 minimalist poses matching the episode's key actions)
    3) **EXPRESSION GUIDE** (8–10 round head expressions: Neutral, Curious, Surprised, Worried, Shocked, Confused, Determined, Exhausted)
    Every figure MUST be fully clothed in the exact locked outfit.
- In `04_scenes.csv` (`visual_prompt`):
  - Whenever `has_main_character` is `true`, refer to the protagonist strictly as `@CHAR_REF` + pose/action/expression (do NOT rewrite long anatomical or clothing descriptions that conflict with the reference sheet).
  - Whenever `has_main_character` is `false`, NEVER mention `@CHAR_REF` or the protagonist.

## Step 4 — Google Flow Policy Safety Shield (ZERO Manual Fixes)
- **Clothing Lock:** Every stick figure or human character MUST ALWAYS be fully clothed (simple shirt/pants, jacket, or historical tunic/robe). NEVER generate unclothed, shirtless, or bare stick figures.
- **Forbidden Words (NEVER use in any prompt or bible):** `naked`, `nude`, `unclothed`, `bare`, `shirtless`, `topless`, `underwear`, `bathing`, `blood`, `bleed`, `bleeding`, `bloody`, `gore`, `gory`, `wound`, `wounded`, `injury`, `flesh`, `corpse`, `dead body`, `kill`, `killing`, `murder`, `stab`, `shoot`, `shooting`, `gun`, `pistol`, `rifle`, `weapon`, `torture`, `suicide`, `hang`, `drown`, `drowning`, `choke`, `severed`, `burn victim`, `violent`, `violence`, `bruise`, `scar`.
- **Mandatory PG-13 Explainer Substitutions:**
  - **Injury/pain** → white adhesive bandage, comic exclamation lines, dizzy stars above head.
  - **Death/defeat** → fainted cartoon figure with comic X-eyes, simple stone tombstone icon, or red X diagram marker.
  - **Danger/cold/heat/water** → blue frost zig-zag shivering lines, cartoon water splash rings, wavy orange heat lines, soot smudges.
  - **Weapons/conflict** → abstract map arrows, stylized historical icon, cartoon smoke puff.

## Step 5 — `2×2` Storyboard Grid Output (`05_2x2_grids.md`)
Run `python scripts/validate_build.py <episode_folder>` to validate `03_story_bible.json` and `04_scenes.csv` and compile `05_2x2_grids.md`:
- **Structure:** `Grid 00 — Character Reference Sheet` (generate once and upload to Google Flow as `@CHAR_REF`) followed by `Grid 01..XX`.
- **Layout:** Each storyboard grid is a **clean borderless `2×2` collage of 4 equal `16:9` panels** (edge-to-edge seamless layout, NO borders, NO frames, NO dividers, NO text, NO labels, NO numbers) ordered strictly as:
  1. `Panel 1 Top-Left`
  2. `Panel 2 Top-Right`
  3. `Panel 3 Bottom-Left`
  4. `Panel 4 Bottom-Right`
- **Per-Grid Locks:**
  - `CHARACTER REFERENCE` (`@CHAR_REF`) instruction is included automatically on any 4-panel grid where at least one panel has `has_main_character=true`.
  - `SAFETY_FOOTER` is appended automatically to `Grid 00` and every `2×2` grid.
  - Keep visual lighting/environment transitions clean across each 4-scene grid block (unused slots on the final grid, if any, are auto-filled with solid matte dark neutral frames).

## Step 6 — Hybrid Motion Scenes (HTML/SVG)
- **Optional `visual_type` column in `04_scenes.csv`:**
  - Supports `grid` (default when column is absent) or `motion`.
  - Mark **~15–20%** of scenes as `motion` **ONLY** when they are pure diagrams, abstract concepts, timelines, arcs, gears, or geometric infographics.
  - **NEVER** mark scenes with `@CHAR_REF` or complex character acting as `motion`.
- **Self-contained offline HTML/SVG clip per `motion` scene:**
  - For every scene `N` with `visual_type=motion`, generate a completely self-contained offline file at `episodes/<ep>/motion/motion_{N:03d}.html` (zero external CDNs, scripts, images, or web fonts).
  - **Viewport:** Fixed `1920x1080` canvas (`margin:0; overflow:hidden; width:1920px; height:1080px;`).
  - **Visual Aesthetic (*Quill Explains* 2D flat vector):** Soft pastel/cream or muted sky-blue background matching the episode palette, crisp `#1E293B` dark-slate outlines (`3px–5px`), clean geometric SVG shapes, zero text clutter.
  - **Deterministic Frame Renderer:** MUST expose `window.renderFrame = function(p) { ... }` where `p` is a float from `0.0` to `1.0` controlling the entire animation deterministically (smooth easing, zero `requestAnimationFrame` dependency). Call `window.renderFrame(0)` on initial load.