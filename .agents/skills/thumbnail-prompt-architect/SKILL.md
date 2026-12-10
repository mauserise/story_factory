---
name: thumbnail-prompt-architect
description: Generates, audits, and revises high-CTR 16:9 YouTube thumbnail prompts for Google Flow in bold 2D hand-drawn stick-figure explainer style, enforcing all 7 Mandatory Tricks and a synchronized 3-variant A/B/C package. Use whenever creating, auditing, or revising YouTube thumbnail prompts, 06_thumbnail_prompt.md, or Stage 2 packaging deliverables. Don't use for producing a full 9-minute episode from scratch (use new-episode instead) or cutting vertical Shorts/Reels clips (use shorts-repurposer instead).
---

# Thumbnail Prompt Architect (Google Flow — 2D Stick-Figure Explainer)

## Scope & Strict Operating Constraints
- **Target Generator:** Google Flow ONLY (natural-language 2D stick-figure prompts).
- **Black-Box CLI Validation:** Run `scripts/validate_build.py` and `scripts/title_lint.py` as black-box CLIs (discover flags via `python3 scripts/<tool>.py --help` rather than reading script source into context).
- **Strictly Forbidden:**
  - Never reference external design SaaS, marketplaces, or editing tools.
  - Never include CLI flags (`--ar`, `--no`, `--chaos`, `--weird`, `--v`, `--stylize`, `--repeat`) anywhere inside output prompts.
  - Never name living artists.
- **Google Flow Safety & `ep06+` Pure White Skin Compliance:** Every stick-figure character MUST be fully clothed (simple shirt, sweater, cardigan, pants) with a **pure white round head and pure white skin** (strictly NO realistic, tan, peach, beige, or brown skin tones; female = small minimalist nose, male = no nose). Zero nudity, blood, gore, or weapons.
- **Required Input Context:** Read `episodes/<ep>/00_packaging_lock.json` (if present), `01_brief.md` / `02_story_final.md`, and `youtube_upload_pack.md`. Variant A MUST mirror `thumb_primary_subject`, `thumb_color_palette`, `thumb_key_prop`, and lighting mood for seamless silent Scene 1 (`0:00–0:05`) Dual-Mirror handoff.

---

## The 7 Mandatory Tricks (Enforce ALL 7 in Every Prompt)

### Trick 1 — Story-First Single Conflict + Active Interaction (Never Passively Standing)
- Extract the episode's **core tension/irony** from `00_packaging_lock.json` or the script.
- Depict **1 clear visual conflict** + **1 dominant viewer emotion** that complements (NEVER repeats) the video title.
- The 2D stick-figure character MUST **actively interact** with the focal object or scene (`pointing`, `gripping`, `recoiling`, `tearing`, `shielding`, `pulling`, `reacting`) — NEVER passively standing or posing neutrally.

### Trick 2 — Strict Spatial Split (Anti-Attribute-Bleeding)
- Explicitly assign non-overlapping screen zones in every prompt so colors, props, and character traits never bleed together:
  - Example: `On the left foreground, [character + active pose]... Separated clearly on the right side, [focal conflict object]... Clean negative space in the upper-right for text...`
- Keep **max 3 visual elements** (`Focal Character + Conflict Object + Optional Text`) for instant silhouette clarity at `320px` and `160px` mobile width.

### Trick 3 — Background Desaturation + High-Saturation Foreground Hierarchy (Scene 1 Lighting Harmony)
- Keep the background **simplified and desaturated/muted** with at most **1 instantly recognizable contextual symbol**.
- Render the foreground stick-figure and focal conflict object in **high-saturation accent colors** (`2–3` colors max) lit by **clean 2D graphic dramatic lighting** (`rim lighting`, `spotlight`, crisp graphic shadows) that preserves bold black-ink flat-vector stickman clarity (NO muddy dark palettes or photorealistic shading) so Scene 1 (`0:00–0:05`) in `03_visual_director.md` can inherit the exact palette and lighting mood seamlessly.

### Trick 4 — Psychological Camera Angle & Framing
- Every prompt MUST explicitly declare a power-framing camera angle + shot type matched to the dominant emotion:
  - `low-angle` — dominance, shock, massive scale, or imposing threat.
  - `high-angle` — vulnerability, pressure, entrapment, or defeat.
  - `eye-level close-up` — raw relatable emotion, panic, or disbelief.

### Trick 5 — Opposite-Words Negative Block (`Avoid:`)
- End EVERY prompt with an `Avoid:` clause built from the **direct opposites** of the desired mood, lighting, saturation, and simplicity so Google Flow amplifies positive traits:
  - Example: `Avoid: dull flat lighting, gray washed-out focal subject, cluttered busy background, tiny unreadable details, extra text, watermarks, 3D rendering, photorealism, black borders.`

### Trick 6 — Zero Meta-Noise Copy-Paste Hygiene (60–115 Words, Zero Adjective Soup)
- Start EVERY prompt with this exact Style Lock:
  `16:9 widescreen YouTube thumbnail in bold 2D hand-drawn stick-figure explainer style matching the attached channel style reference.`
- **Text Slot:** `0–3 words MAX` rendered as bold massive white sans-serif text with thick black outline in an explicit negative-space zone. Zero prominent word overlap with the paired video title (`Rule_2_Non_Redundancy`). Prefer zero text if the visual tells the conflict alone.
- **Word Budget:** **60–115 words** (validator tolerance: `50–135` words). Use concrete nouns and active verbs; zero adjective soup.
- **100% Clean Copy-Paste Block:** Place each prompt inside a fenced ` ```text ` block with ZERO meta-labels (`Dimensions: 1280x720`, `Background guidelines:`, CTR notes, or `--` CLI flags).
- Place `Target Title`, `Thumbnail Text`, `Title Synergy`, and `Engagement Prediction` **strictly outside** the copy-paste block.

### Trick 7 — Single-Variable Revision Protocol (Targeted Fix Loop)
- When the user requests an adjustment to an almost-good thumbnail (e.g., swap 1 text word, move the text zone, change object color, tweak expression):
  1. Keep **Style Lock, Spatial Split, Camera Angle, and Lighting 100% identical**.
  2. Modify **ONLY** the single requested variable.
  3. Print `Single Variable Changed: <before> -> <after>` outside the code block, followed by the updated clean copy-paste prompt block.

---

## Mandatory 3-Variant A/B/C Output Format (`episodes/<ep>/06_thumbnail_prompt.md`)

Generate all 3 synchronized variants below tied to the Top 3 titles in `youtube_upload_pack.md`. Replace `[bracketed]` parameters with concrete episode specifics while preserving every structural cue and the `60–115` word budget.

### Variant A — Split Contrast / Visual Conflict (Illusion vs. Reality)
*Best for Rank #1 title & Scene 1 visual handoff (`00_packaging_lock.json`).*

````markdown
## Variant A — Split Contrast / Visual Conflict

- **Target Title:** `<Rank #1 Exact Title>`
- **Thumbnail Text:** `<0–3 WORDS>` *(or `None` — zero prominent word overlap with Target Title)*
- **Title Synergy:** `<1 sentence explaining how the visual contrast adds new context without repeating the title>`
- **Engagement Prediction:** `<1 sentence on mobile 320px scroll-stop trigger + dominant viewer emotion>`

```text
16:9 widescreen YouTube thumbnail in bold 2D hand-drawn stick-figure explainer style matching the attached channel style reference. Low-angle medium shot with a stark split contrast. On the left foreground, a clothed stick figure in [accent outfit] actively [gripping/pointing/shielding] [bright illusion prop] under spotlight rim lighting. Separated on the right side, [vivid reality/consequence object] casts crisp shadows. Desaturated muted [environment] background with one [contextual symbol]. Upper-left negative space holds massive bold white sans-serif text with thick black outline: "[0-3 WORDS]". Avoid: flat dull lighting, washed-out foreground, cluttered background, extra text, watermarks, 3D rendering, photorealism, black borders.
```
````

### Variant B — Extreme Emotion + Single Mystery Object
*Best for Rank #2 title — visceral close-up reaction + single high-contrast intrigue prop.*

````markdown
## Variant B — Extreme Emotion + Single Mystery Object

- **Target Title:** `<Rank #2 Exact Title>`
- **Thumbnail Text:** `<0–3 WORDS>` *(or `None` — zero prominent word overlap with Target Title)*
- **Title Synergy:** `<1 sentence explaining how the reaction + mystery object sharpens the title's curiosity gap>`
- **Engagement Prediction:** `<1 sentence on facial-emotion hook + curiosity click driver>`

```text
16:9 widescreen YouTube thumbnail in bold 2D hand-drawn stick-figure explainer style matching the attached channel style reference. Tight eye-level close-up of raw [panic/shock/disbelief]. On the left foreground, a clothed stick figure in [accent outfit] recoils wide-eyed while actively [gripping/tearing/holding] a glowing [high-saturation mystery object] separated on the right foreground under sharp rim lighting and crisp shadows. Simplified desaturated muted [backdrop] with one faint [contextual symbol]. Upper-right negative space holds massive bold white sans-serif text with thick black outline: "[0-3 WORDS]". Avoid: flat dull lighting, calm neutral pose, washed-out focal subject, cluttered background, extra text, watermarks, 3D rendering, photorealism, black borders.
```
````

### Variant C — Contrarian / Scale Shock
*Best for Rank #3 title — unexpected physical action or overwhelming scale/number contrast.*

````markdown
## Variant C — Contrarian / Scale Shock

- **Target Title:** `<Rank #3 Exact Title>`
- **Thumbnail Text:** `<0–3 WORDS>` *(or `None` — zero prominent word overlap with Target Title)*
- **Title Synergy:** `<1 sentence explaining how the scale shock or contrarian action flips a common assumption>`
- **Engagement Prediction:** `<1 sentence on pattern-interrupt scale shock + DM-share hook>`

```text
16:9 widescreen YouTube thumbnail in bold 2D hand-drawn stick-figure explainer style matching the attached channel style reference. Dramatic high-angle wide shot emphasizing overwhelming scale. On the lower-left foreground, a clothed stick figure in [accent outfit] leans back actively [bracing/pushing/shielding] against a towering [vivid oversized object] dominating the right side under spotlight rim lighting and crisp shadows. Desaturated muted [environment] background with one subtle [contextual symbol]. Upper-left negative space holds massive bold white sans-serif text with thick black outline: "[0-3 WORDS]". Avoid: flat dull lighting, tiny flat scale, washed-out foreground, cluttered background, extra text, watermarks, 3D rendering, photorealism, black borders.
```
````

---

## Pre-Delivery QA Self-Audit (Run Before Outputting)
1. **3 Variants Present:** Variant A, Variant B, and Variant C all included and synced to the Top 3 titles.
2. **Active Interaction:** Every stick figure actively interacts with the focal conflict (zero passive standing).
3. **Spatial Split + Background Hierarchy:** Explicit `left`/`right`/`foreground` zones + `desaturated`/`muted` background + high-saturation foreground + `rim lighting`/`spotlight`.
4. **Camera Angle:** Explicit `low-angle`, `high-angle`, or `eye-level close-up` in every prompt.
5. **Opposite-Words `Avoid:` Block:** Every prompt ends with `Avoid:` listing direct opposites of desired traits.
6. **Zero Meta-Noise & Hygiene:** Exact Style Lock opener, `0–3` words max (zero title keyword overlap), `60–115` words per prompt block, zero `--` CLI flags, zero meta-labels inside code blocks.
7. **Deterministic Gate:** Run `python3 scripts/validate_build.py episodes/<ep>` to confirm `STATUS: PASS (0 errors)`.
