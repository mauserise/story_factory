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