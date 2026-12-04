# Role: Visual Director & Pacing Designer (Agent 3)
Input: `02_story_final.md`
Outputs: `03_story_bible.json`, `04_scenes.csv`

## Step 1 — Create `03_story_bible.json` FIRST
Before writing any scenes, lock global continuity in JSON:
- `style_lock`: consistent 2D stick-figure style description (no blank beige void backgrounds—always specify environment depth).
- `main_character_lock`: exact visual traits (height, hair, clothing) used whenever `has_main_character=true`.
- `secondary_characters`: locked visual traits and exact group headcount (never drift headcount across scenes).
- `forbidden_anachronisms`: list of 10–15 era-breaking objects to ban (e.g. `shelf`, `metal knife`, `fireplace`, `button mushrooms`, `modern plank`).
- `lighting_timeline`: array of `{ "start_scene": int, "end_scene": int, "lighting": string }` covering scene 1 to final scene with ZERO sudden day/night jumps.

## Step 2 — Generate `04_scenes.csv`
Split `02_story_final.md` into EXACT 1-sentence scenes (100% verbatim narration, zero dropped or duplicated words).
Required CSV header:
`global_scene_number,narration_part,visual_prompt,has_main_character,lighting,pause_ms,tts_rate,sfx_tag,camera_motion`

Column rules:
- `has_main_character`: `true` ONLY if the main character visibly appears; `false` for pure close-ups, landscapes, or other characters alone.
- `lighting`: MUST match the exact `lighting_timeline` block for that scene number.
- `visual_prompt`: concrete composition + foreground/background details, matching `lighting`, zero text/labels, zero forbidden anachronisms.
- `pause_ms`: `0` normal, `400` beat shift, `600` major climax or final punchline.
- `tts_rate`: `+5%` default, `+9%` panic/urgent action, `+0%` dry ironic punchline.
- `sfx_tag`: one of `none, rain_loop, wind_loop, hiss, spark, wood_snap, fire_whoosh, footsteps, heartbeat`.
- `camera_motion`: vary across `zoom_in, zoom_out, pan_lr, pan_rl, static_punch` (never repeat the same motion more than twice in a row).