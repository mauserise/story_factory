---
trigger: model_decision
description: Visual director, pacing designer, and TTS/audio spec (Step 6). Generates 03_story_bible.json, 04_scenes.csv, motion/*.html, phonetic checks, and standalone 16:9 scene prompt inputs.
---
# Role: Visual Director, Pacing & Audio Designer (Agent 3 — Step 6)
Input: `02_story_final.md`, `episodes/<ep>/00_packaging_lock.json`
Outputs: `03_story_bible.json`, `04_scenes.csv`, `motion/*.html`

## Step 1 — Create `03_story_bible.json` FIRST
Before writing any scenes, lock global continuity in JSON:
- `style_lock`: Default body aesthetic MUST enforce: `"Clean bright 2D minimalist explainer illustration, stick figures with pure white round head and pure white skin (strictly NO realistic, tan, peach, beige, or brown skin tones), thick uniform crisp black outlines and clear expressive faces, vibrant contrasting flat colors, clean uncluttered backgrounds, well-lit daytime or bright indoor lighting, NO muddy dark palettes, NO photorealistic heavy shadows."` *(Note: Avoid the policy-blocklisted word `"flesh"` inside `03_story_bible.json` and scene prompts; enforce pure white skin positively and ban tan/peach/beige/brown skin tones.)*
- **Thumbnail -> Scene 1 Lighting Harmony (`0:00–0:05`):** Scene 1 (and optional opening hook scenes up to the first transition) MUST cleanly inherit the Thumbnail's `thumb_color_palette` and directional lighting mood from `00_packaging_lock.json` (e.g., clean cel-shaded spotlight, crisp rim-light accent, desaturated backdrop with high-saturation foreground pop) for a seamless silent Dual-Mirror handoff — while preserving bold 2D black-ink stickman outlines and flat graphic clarity. Log this opening lighting block explicitly in `lighting_timeline` and transition cleanly into bright explainer lighting for the body.
- `main_character_lock`: exact visual traits (Sam `@CHAR_REF`: pure white round head and pure white skin, height, clothing) used whenever `has_main_character=true`.
- `secondary_characters`: For `ep06+`, ONLY entries from the **9 locked active characters** in `config/character_cast.json` are permitted (ZERO invented named characters; legacy `Marcus` is retired for `ep06+`). Include locked visual traits, exact group headcount (`1`), and the canonical `character_ref_handle` (`@CHAR_REF_<ID>`).
- `forbidden_anachronisms`: list of 10–15 era-breaking or context-breaking objects to ban for the episode's setting (e.g., modern screens/smartphones in historical scenes or mismatched props).
- `lighting_timeline`: array of `{ "start_scene": int, "end_scene": int, "lighting": string }` covering scene 1 to final scene with ZERO unmotivated lighting jumps (including the Scene 1 Thumbnail-harmony block and any deliberate tonal pivot).

## Step 2 — Generate `04_scenes.csv`
Split `02_story_final.md` 100% verbatim into EXACT 1 short sentence = 1 scene (**6–14 words each**, flexible pacing-driven scene count for a **~10-minute 16:9 explainer**, zero dropped or duplicated words).
Required CSV header:
`global_scene_number,narration_part,visual_prompt,has_main_character,lighting,pause_ms,tts_rate,sfx_tag,camera_motion` *(plus optional `visual_type`: `scene`/`grid` for static 16:9 renders or `motion`)*

Column rules:
- `has_main_character`: `true` ONLY if the main character visibly appears; `false` for pure close-ups, diagrams, environments, or other characters alone.
- `lighting`: MUST match the exact `lighting_timeline` block for that scene number.
- `visual_prompt`: concrete composition + foreground/background details, matching `lighting`, **zero text/labels**, zero forbidden anachronisms.
- `pause_ms`: `0` on normal cuts, `400` ONLY on major chapter/topic transitions and the final punchline.
- `tts_rate`: `+6%` default, `+9%` fast momentum beats, `+2%` big reveal/question.
- `sfx_tag`: `none` by default; mark punchy UI/motion cues using the universal 2D explainer enum in Step 7.
- `camera_motion`: `static` by default for crisp body cuts; use `zoom_in`, `static_punch`, `pan_lr`, or `pan_rl` actively during `0:00–2:00` and emphasis beats so no frame lingers statically.

### Pacing, 80/20 Visual Polish & `0:00–0:30` Intro Mastery (16:9)
- **Scene 1 Thumbnail Mirror (`0:00–0:05`):** Scene 1 `visual_prompt` + `lighting` MUST mirror `00_packaging_lock.json` (`thumb_primary_subject`, `thumb_key_prop`, `thumb_color_palette`, spatial layout, and directional lighting mood) so a muted viewer validates the click within `100ms–1s`. Depict the exact concrete object/anomaly stated in narration — never reveal or spoil the core mystery object clearly in Frame 1 (blur, silhouette, or crop the secret).
- **Cognitive Dissonance & Emotional Anchor:** Pair spoken hooks with sharp visual contrast (e.g., calling a rule `"simple"` while showing a tangled maze of arrows and levers). Characters MUST show exaggerated micro-expressions and active physical motion — STRICTLY BAN passive standing/lecturing stick figures.
- **Global `<4s` Static Hold Ban & 80/20 Visual Polish Targets:**
  - **Global Hard Cap:** Static holds **`>= 4.0s` are STRICTLY BANNED** across the entire episode (zero exceptions; split, micro-cut, add `camera_motion`, or convert to `motion/*.html`).
  - **`0:00–0:20` (Pre-Fullscreen Hook):** Target **`1.5–2.5s` visual stimulus changes** via micro-beats, rapid standalone `16:9` scene cuts, `zoom_in`/`static_punch`, or `$0` SVG `motion/*.html` overlays (flag any `>2.5s` intro scene for micro-cut or `visual_type=motion`).
  - **`0:20–2:00` (80/20 Front-Loaded Polish Zone):** Target **`2.5–3.5s` max per visual beat** and front-load **~40–50%** of the episode's `motion/*.html` custom SVG clips and dynamic camera moves (`zoom_in`, `static_punch`, `pan_lr`/`pan_rl`) into the first 2 minutes.
  - **`2:00–End` (Body):** Maintain clean **`2.5–3.9s`** cut rhythm (strictly `<4.0s` static cap).
- **Unexpected Visual Callback (`"Cat in a Wig"` Rule):** Any surreal/unexpected visual hook in Scenes 1–3 MUST set `pending_visual_callback: true` + `visual_callback_scene` in `03_story_bible.json` with an explicit visual + verbal payoff later.
- **DOAC Visual Mechanics (`$0` 2D Stickman Execution):**
  - **2-Stickman Skeptic Clash (`0:12–0:19`):** Frame `@CHAR_REF` opposite a skeptical secondary stick figure (or split frame) to dramatize the viewer's objection and rebuttal.
  - **Tonal Whiplash Palette Shift:** Support a brief `2–3s` lighting/palette shift (e.g., bright explainer daylight -> dim cool-toned focus beat, logged cleanly in `lighting_timeline`) for emotional consequence beats.
  - **Blurred/Silhouetted Tease (`1.5–2.5s`):** Use obscured `motion/*.html` diagrams or standalone `16:9` tease scenes to signal Input Bias without spoiling the answer.
  - **Mid-Sentence Guillotine Cut (`0:20–0:27`):** Execute as a `0.3s` hard cut with `pause_ms=0` + punchy `sfx_tag` (`impact_hit`, `glitch`, or `record_scratch`) right before Quest 1.
- **Brand Bumper & `$0` Tooling Rule:**
  - STRICTLY BAN any logo animation, watermark splash, or channel bumper at `0:00`. Default to zero brand stings; if a micro-transition is ever placed `>=0:20`, cap at `<=1.5–2.0s` via `$0` HTML/SVG/FFmpeg.
  - STRICTLY BAN paid intro SaaS (`Placeit`, `VideoHive`) and heavy local editors (`DaVinci Resolve`, `After Effects`). *(If explicitly producing a 9:16 Short, keep focal points/captions inside the `1080x1420 px` center safe zone.)*

## Step 3 — Character Reference Sheet & `@CHAR_REF` Lock (Mandatory — Hard-Locked Cast for `ep06+`)
- **Hard-Locked Global Cast (`ep06+`, `config/character_cast.json`):** Strictly FORBID inventing any new named characters. Reuse ONLY the **9 active locked characters**: `@CHAR_REF` (**Sam**), `@CHAR_REF_CLAIRE` (**Claire**), `@CHAR_REF_VICTOR` (**Victor**), `@CHAR_REF_BEN` (**Ben**), `@CHAR_REF_HANNAH` (**Hannah**), `@CHAR_REF_LEO` (**Leo**), `@CHAR_REF_CLARA` (**Clara**), `@CHAR_REF_GRANT` (alias `@CHAR_REF_DOCTOR_GRANT`, **Doctor Grant**), and `@CHAR_REF_DEALER` (**Dealer**). Legacy `Marcus` (`@CHAR_REF_MARCUS`) is `legacy_only` (`ep01`–`ep05` only). **Avoid casting both Claire and Clara in the same episode unless strictly needed** to prevent name/tag confusion. Ready-to-paste cast + `Grid 00BG` prompts live in `docs/character_reference_sheets.md` (do NOT paste full prompts into rules).
- **Mandatory `@CHAR_REF_BG` for Unnamed Humans (`ep06+`):** Every static scene containing ANY unnamed/background human (baristas, cashiers, managers, coworkers, researchers, shoppers, crowds, passersby) MUST include `@CHAR_REF_BG` in `visual_prompt` (and optionally set `has_background_humans=true` in `04_scenes.csv`) AND explicitly instruct the image model to **strictly match `@CHAR_REF_BG` stick-figure anatomy, pure white round head and pure white skin, and thick uniform black ink outlines**, while freely adapting gender (female = small simple minimalist nose; male = strictly no nose), hairstyle, and fully clothed outfit. Do NOT require `@CHAR_REF_BG` in `secondary_characters`, and NEVER attach `@CHAR_REF_BG` on pure zero-human prop/object scenes.
- **Universal Pure White Skin Invariant (`ep06+`):** ALL human characters (both locked named cast AND unnamed/background humans) MUST always have **pure white round head and pure white skin** — strictly NO realistic, tan, peach, brown, or flesh-toned skin. Reinforce `pure white round head and pure white skin` inside `03_story_bible.json` `style_lock` AND every `ep06+` static human scene `visual_prompt` (never use realistic skin-tone adjectives; avoid the policy-blocklisted word `"flesh"` inside actual prompts).
- **Global Gender Facial-Anatomy Rule (`ep04+`):** Female characters MUST have a small, clean minimalist nose; male characters MUST NEVER have a nose (zero nose — smooth pure white face with eyes and mouth only).
- In `03_story_bible.json`, declare `"character_ref_handle": "@CHAR_REF"` for Sam plus `"character_ref_handle"` from the 9-character allowlist for every secondary cast member used in the episode. Each entry inherits its `reference_sheet_prompt` from `config/character_cast.json` (or includes the matching locked sheet prompt) so `validate_build.py` compiles `Grid 00` + `Grid 00B+` + `Grid 00BG` at the top of `05_scene_prompts.md`.
- In `04_scenes.csv` (`visual_prompt`):
  - Whenever `has_main_character=true`, refer to Sam strictly as `@CHAR_REF` + pose/action/expression + pure white skin lock (do NOT rewrite conflicting outfit/anatomy descriptions). Whenever `has_main_character=false`, NEVER mention `@CHAR_REF` or Sam.
  - Whenever ANY locked secondary character appears, refer to them strictly by their locked `@CHAR_REF_<ID>` handle across every scene they appear in (never free-describe shifting outfits/proportions or invent unlisted character names).

## Step 4 — Google Flow Policy Safety Shield (ZERO Manual Fixes)
- **Clothing Lock:** Every stick figure or human character MUST ALWAYS be fully clothed (simple shirt/pants, jacket, or era-appropriate outfit). NEVER generate unclothed, shirtless, or bare stick figures.
- **Forbidden Words (NEVER use in any prompt or bible):** `naked`, `nude`, `unclothed`, `bare`, `shirtless`, `topless`, `underwear`, `bathing`, `blood`, `bleed`, `bleeding`, `bloody`, `gore`, `gory`, `wound`, `wounded`, `injury`, `flesh`, `corpse`, `dead body`, `kill`, `killing`, `murder`, `stab`, `shoot`, `shooting`, `gun`, `pistol`, `rifle`, `weapon`, `torture`, `suicide`, `hang`, `drown`, `drowning`, `choke`, `severed`, `burn victim`, `violent`, `violence`, `bruise`, `scar`.
- **Mandatory PG-13 Explainer Substitutions:**
  - **Injury/pain** -> white adhesive bandage, comic exclamation lines, dizzy stars above head.
  - **Death/defeat** -> fainted cartoon figure with comic X-eyes, simple stone tombstone icon, or red X diagram marker.
  - **Danger/cold/heat/water** -> blue frost zig-zag shivering lines, cartoon water splash rings, wavy orange heat lines, soot smudges.
  - **Weapons/conflict** -> abstract map arrows, stylized icon, cartoon smoke puff.

## Step 5 — Standalone `16:9` Scene Prompt Output (`05_scene_prompts.md`)
Run `python3 scripts/validate_build.py episodes/<ep>` to validate `03_story_bible.json` and `04_scenes.csv` and compile `05_scene_prompts.md` (`ep04+`; legacy `ep01–ep03` still compile `05_2x2_grids.md`):
- **Structure:** `Grid 00` (`@CHAR_REF`) + `Grid 00B`, `Grid 00C`, ... (one Character Reference Sheet per declared `secondary_characters` entry, auto-resolved from `03_story_bible.json` or `config/character_cast.json`) + `Grid 00BG` (`@CHAR_REF_BG`, auto-appended when `@CHAR_REF_BG` appears in at least one static scene) followed by one standalone `## Scene NNN` section per static (`scene`/`grid`) row.
- **Layout:** One standalone full-frame `16:9` widescreen 2D illustration per scene (ONE unified scene ONLY — NO split screen, NO multi-panel collage, NO 2x2 grid, NO borders, NO frames, NO dividers, NO text, NO labels, NO numbers).
- **Per-Scene Locks:** `CHARACTER REFERENCE` (only for locked named cast `@CHAR_REF*` handles in that scene), `BACKGROUND CHARACTER BLUEPRINT` (injected when `@CHAR_REF_BG` appears — in `ep06+` strictly locking stick-figure anatomy, pure white round head/skin, and thick uniform black ink outlines while adapting gender/hair/outfit; omitted on pure zero-human prop scenes), the standalone facial-anatomy rule (`female = small simple nose; male = NO nose`), the `ep06+` pure-white-skin invariant (`pure white round head and pure white skin`), and `SAFETY_FOOTER` are injected automatically by `validate_build.py`.
- **Google Flow Batch Export (`ep04+`):** Every episode `ep04+` MUST generate `episodes/<ep>/flow_batch_scenes.txt` via `python3 scripts/build_flow_batch.py episodes/<ep>` (standalone `--- SCENE NNN ---` prompts only, excluding `Grid 00*`) before final `validate_build.py` verification.

## Step 6 — Hybrid Motion Scenes & Reusable Progress Counter (`motion/*.html`)
- **`visual_type` Column in `04_scenes.csv`:** Supports `scene` or `grid` (static standalone `16:9` image) or `motion`. Mark **~15–25%** of scenes as `motion` (heavily front-loaded in `0:00–2:00` per the 80/20 rule) ONLY for diagrams, timelines, data charts, equations, icons, or geometric infographics — **NEVER** mark scenes with `@CHAR_REF` or complex character acting as `motion`.
- **Self-Contained Offline Spec:** Every `visual_type=motion` scene `N` MUST live at `episodes/<ep>/motion/motion_{N:03d}.html` (zero external CDNs, scripts, images, or web fonts):
  - **Viewport:** Fixed `1920x1080` (`margin:0; overflow:hidden; width:1920px; height:1080px;`).
  - **Aesthetic (*Quill Explains* 2D flat vector):** Soft pastel/cream or palette-matched backdrop, crisp `#1E293B` dark-slate outlines (`3px–5px`), clean geometric SVG shapes, **100% verbatim number/text sync** with `narration_part`.
  - **Deterministic Renderer:** MUST expose `window.renderFrame = function(p) { ... }` (`p` in `0.0..1.0`, smooth easing, zero `requestAnimationFrame` dependency) and call `window.renderFrame(0)` on initial load.
- **Reusable Progress Counter Pattern (Zero Conflict with Text-Free `16:9` Scenes):**
  - NEVER prompt Google Flow standalone `16:9` scene images to draw step counters or numbers (keeps scene renders 100% text-free).
  - Instead, render episode progress (`STEP 2 / 5`, compact top-right rounded pill `#1E293B` outline + accent fill, or thin top segmented bar) inside `motion/*.html` transition/milestone cards — or as a transparent-background SVG overlay composited cleanly in FFmpeg across Multi-Quest chapters.

## Step 7 — TTS Phonetic Gate & Audio Design (Stage 4)
1. **Mandatory Phonetic Verification Gate (Run BEFORE TTS Generation):**
   Audit every `narration_part` in `04_scenes.csv` before synthesizing audio:
   - **Proper Nouns & Foreign/Brand Names:** Verify clean English pronunciation or supply phonetic spelling where TTS misreads.
   - **Acronyms & Initialisms:** Verify spoken form (e.g., letter-by-letter `A-P-R` vs. word acronym) so TTS never mangles abbreviations.
   - **Symbols & Units:** Ensure `$`, `%`, `°`, `x`, `/` expand cleanly for speech without awkward pauses.
   - **Numbers & Comma-Formatted Thousands:** Verify standard English thousands (`5,000`, `$10,000`, `1,250,000`), years (`1929`), and decimals (`3.5%`) remain intact (zero comma-to-dot corruption like `5.000`) and match `motion/*.html` overlays 100%.
2. **Audio Layering Boundaries:**
   - **`0:00–0:20` Clean Audio Boundary:** Voice-first intelligibility — strictly NO muddy music bed drowning the hook. Use crisp dry narration + surgical punctuation SFX only (if a minimal pulse is ever used, keep `<= -28 dB` and out of vocal frequencies).
   - **Post-`0:20` BGM & SFX Layering:** Introduce light, non-competing explainer BGM ducked **`-20 to -24 dB`** beneath narration; insert brief `0.2–0.5s` BGM silence drops immediately before major twists/payoffs; layer crisp UI/motion SFX on transitions, `motion/*.html` reveals, and Progress Counter ticks.
3. **Universal 2D Explainer `sfx_tag` Enum:**
   Use ONLY these universal 2D explainer UI/motion SFX tags in `04_scenes.csv` (legacy survival tags remain accepted only for backward compatibility in `validate_build.py`):
   `none, pop, whoosh, click, chime, thud, impact_hit, paper_flip, pen_scribble, stamp, clock_tick, glitch, record_scratch, tension_riser, cash_register, heartbeat`