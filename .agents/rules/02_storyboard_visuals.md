---
trigger: model_decision
description: Programmatic 2D storyboard direction for Money Psychology explainers, covering Scene 1 Thumbnail Mirror, Sticky Academy visual preset and 7 structured layouts, bobble character kit, overlays/stamps/speech_note, colored flat-vector props, 4-tier motion, visual QA, and offline contact_sheet.html preview.
---

# Storyboard & Programmatic 2D Visual Direction

Read canvas geometry, FPS, pixel format, palette tokens, typography, and motion settings strictly from `@config/visual_style.json` via `ChannelConfig`, numeric audit caps from `@config/visual_invariants.json`, and scene/layout contracts from `@config/schemas/episode_script.schema.json`. Store all timelines and visual beats in unified JSON (`episodes/epNNN_slug/script.json`) — never create `scenes.csv`.

---

## 1. Opening Rules (`0:00–0:30`) & Zero-Sting Mandate

1. **Scene 1 Thumbnail Mirror (`0:00–0:05`):** Scene 1 MUST replicate the locked Thumbnail's `thumb_primary_subject`, core spatial layout, `thumb_color_palette`, and `thumb_key_prop` on Frame 1 so viewers validate the click muted.
2. **Zero Brand Sting / Logo in `0:00–0:30`:** Never place any channel logo animation, intro bumper, or generic micro-title card in `0:00–0:30`.
3. **Show-Don't-Tell & Mute Test:** Pair every intro line with concrete visual action or incremental reveals. The `0:00–0:20` opening must tell a clear story at 0% volume.
4. **Unexpected Visual Callback:** If Scenes 1–3 use an absurd/unexpected visual hook, set `pending_visual_callback: true` in `continuity_state` and resolve it before Act-3 ends.

---

## 2. Sticky Academy Preset, Pacing & Layout-Rhythm Guard

- **Visual Preset (`visual_preset: "sticky_academy"` / `"sticky_academy_v2"`):** Auto-inherits clean white canvas surfaces (`canvas_style: "clean_white"`), rounded typography (`font_style: "rounded"`), and `character_style: "bobble"` via `@scripts/render/theme_and_assets.py` whenever scene-level fields are omitted (explicit scene overrides still win). Enforces `max_consecutive_same_layout` from `@config/visual_invariants.json`; `"sticky_academy_v2"` additionally promotes the 4 retention invariants (`VIS-RAPID-FLASH-DURATION`, `VIS-RENDERED-HOLD`, `VIS-DUP-CALLOUT-TEXT`, `VIS-SPEECH-NOTE-ECHO`) to hard errors. Default `"classic_stick"` remains supported for backward compatibility.
- **Static Backgrounds + Incremental Micro-Updates:** Calm static canvases may remain on screen for `6–15+s`, updated incrementally with callouts, icons, Rough.js marks, stamps, notes, prop additions, or pose swaps:
  - Opening `0:00–0:20`: micro-update every **`1.5–3.0s`** (see `@config/visual_style.json`).
  - Body (`0:20` to outro): micro-update every **`3.0–6.0s`**.
  - Combined activity must clear `min_visual_activity_pct` (`GATE-03`) and pass the human Mute Test.

---

## 3. Character Kits, Overlays, Stamps, Notes & Rapid Flash

- **Dual Character Styles:** Keep `1–2` recurring core characters with **1 unmistakable visual trait** each; up to `4` characters per scene via `character_cast` (`multi_character` layout uses non-overlapping ground-aligned slots).
  - `classic_stick`: minimalist stick rig with 7 poses and 6 expressions.
  - `bobble` (`character_style: "bobble"`): modular `round_base` head, 7 bodies, shirt palette tokens from `@config/visual_style.json`, and 5 `character_micro_emotions` (`brows_furrowed`, `brows_raised`, `sweat_drop`, `tear`, `shock_lines`; base expression brows are automatically suppressed when brow micro-emotions are active to prevent 4-brow stacking).
  - **Deterministic Bobble Micro-Life:** Automatic staggered eye-blink + speech-bounded 2-frame mouth (stops during trailing silent pauses; active across stage, structured, and `type_C` scenes; `classic_stick` untouched; disabled on contact-sheet freeze frames).
- **Anthropomorphic Prop Overlays (`prop_face_overlays` / `face_overlay`):** Compose 5 expressive moods (`smirk`, `crying`, `shocked`, `happy`, `determined`) onto props using tuned anchors in `scripts/render/playwright_stage.py`.
- **Semantic Stamps (6):** `check`, `cross`, `prohibition`, `double_question`, `sweat_drop`, `tear` (used via `layer_type: "stamp"` with `stamp_id` or inside `layout_payload`).
- **Speech Notes (`speech_notes` / `layer_type: "speech_note"`):** Compact callout annotations placed inside non-overlapping named slots (`character`, `prop_primary`, `prop_secondary`, `top_left`, `top_right`, `center`) with tones (`ink`, `warning`, `positive`, `primary`). Keep notes reactive/contrasting — do not echo narration or `word_by_word_title`.
- **Word-by-Word Titles (`word_by_word_title`):** Optional top title (string or typed spec) progressively revealed in bundled `Fredoka` inside subtitle-safe bounds; caps inter-word gaps cleanly and routes into the open left/right margin lane on `multi_character` layouts so overlap with props, `speech_note`, callouts, and characters is `0 px^2`.
- **Typography Cards:** `section_card`, `impact_text`, and `rapid_word_flash` (Beat 0 starts at `opacity: 1`; keep rapid flashes concise per `max_rapid_word_flash_sec` in `@config/visual_invariants.json`). Cap total typography-card ratio per `@config/visual_invariants.json`.
- **DOAC Visual Adapters (Script-Triggered Only):** Secondary skeptic objection shot, tonal whiplash frame (`0:12–0:20`), blurred/silhouetted diagram tease (`0:15–0:24`), and visual-only guillotine hard-cut (`0.3s`, zero SFX sting).

---

## 4. Structured Sticky Academy Layouts (7) & Data Cards

Use `layout_template` + `layout_payload` (exact schema in `@config/schemas/episode_script.schema.json`) to vary visual structure and prevent monotonous talking-head repetition:

| Layout Template | Best Use | Key Payload Features |
| :--- | :--- | :--- |
| `chalkboard_stage` | Core principles, rules, mental models | Framed dark chalkboard surface, chalk title/items, optional character |
| `numbered_list_stage` | Sequential mechanisms, traps, rules | Up to 6 numbered items with optional `prop_id`, `stamp_id`, `subtext` |
| `split_divider_stage` | Direct A vs. B contrasts | `left`/`right` columns, `divider_label`, optional **`quantity_grid`** (1–24 repeated props) |
| `flow_diagram_stage` | Cause -> effect & feedback loops | 2–4 `nodes` + directed `edges` (`solid_black`, `dashed_red`, etc.) |
| `hub_spoke_stage` | Central concept with drivers | `center` (prop or character) + 2–6 `spokes` |
| `equation_stage` | Behavioral formulas & mental math | `lhs` (1–2 terms) + `operator` + `rhs` with optional props/stamps |
| `evidence_card` | Peer-reviewed studies & metrics | `mode`: `quote`, `chart` (`line`/`bar`), or `combined` + `source`/`date_badge`/`highlight_phrase` |

---

## 4A. Visual Routing Canon (4 Rules) & `media_spotlight`

`media_spotlight` (`scripts/render/media_cards.py`, `sticky_academy_v2`) pairs one dominant clean-white focal card (`layout_payload.media_cards[0]`) with a reacting `pill_bobble` and an optional side card; cards pop in `<= 120ms`, no loops.
- **Rule A — Stickers & Characters:** stickers/poses for generic objects & emotions; named characters MUST differ via `shirt_color` + `hair_style` (`bob_hair`/`ponytail`/`short_spiky`) or `accessory` (`glasses`/`cap`). Same sticker `<= 2` times per 30s unless it is the central motif (`VIS-PROP-OVERUSE`); add clean CC0/original SVGs instead of recycling unrelated clipart.
- **Rule B — Programmatic Drawing:** every stat, number, study result, percentage, or comparison uses `mini_stat_chart`, `evidence_card`, `split_divider_stage`, `flow_diagram_stage`, or `equation_stage` — NEVER clipart chart icons.
- **Rule C — Real CC0 Photos & UI Mockups:** real places/documents use `photo_card` (local `.jpg/.png/.webp` in `episodes/<ep>/media/` or `assets/media_bank/` + `attribution.json` entry with `license` in CC0/Unsplash/Pexels/Wikimedia-CC0/Public-Domain and `is_ai_generated: false`; embedded as `data:` URI, 0% AI, 0% memes, 0 remote URLs) or HTML/CSS mockups (`retail_aisle_sign`, `receipt_card`).
- **Rule D — Composition & Anti-Dead-Slides:** no 5–7s empty `impact_text` during story narration; `impact_text`/`rapid_word_flash` are `<= 2.5–3.2s` punchlines (`VIS-RAPID-FLASH-DURATION`, `VIS-TYPO-CARD-OVERUSE`); alternate `media_spotlight`, diagrams, comparisons, and sticker boards rather than repeating 3-slot shelves (`VIS-LAYOUT-RHYTHM`).

## 5. Flat-Vector Colored Props Library (`assets/svg/props/`)

- All **24 reusable props** share the Sticky Academy bold-outlined flat-vector style (`viewBox="0 0 240 240"`, crisp dark outline, `stroke-width: 5–6`, saturated 2-tone flat fills + subtle highlight ribbons).
- **Zero `<text>` nodes** inside standard icon props (including core Money Psychology props: `banknote`, `wallet`, `gold_coin`, `credit_card`, `brain_icon`, `smartphone`, `receipt`, `storefront`, `megaphone`, `hourglass`).
- Dynamic label slots (`data-slot="prop-label"`) are supported exclusively on `sign_board` and `price_tag` for concise numeric/short labels (`<= 12` chars; falls back to clean bars when omitted or longer).
- Canonical allowlist lives in `@config/schemas/episode_script.schema.json` (`$defs.prop_id_enum`) and `VALID_PROPS` in `scripts/render/playwright_stage.py`.

---

## 6. Audio-First Sync & Four-Tier $0 Motion System

- **Audio-First Sync:** Lock Chatterbox voiceover + word timestamps first; land visual beats just before narration explains them. Ban burned-in full subtitles on 16:9 long-form (flash only `1–3 word` kinetic callouts, metrics, dates, and sources; ship `.srt`/`.vtt` externally).
- **Approved Stack & Banned Tools:** Follow the canonical stack and banned-tools list in `@.agents/rules/00_repo_engineering_guardrails.md` (zero transition/pop SFX, camera wobble, or AI-generated photos).

| Tier | Share | Implementation | Guardrail |
| :--- | :--- | :--- | :--- |
| **Type A** | ~45% | Playwright RGBA overlays + incremental layers | Highlight `<=30%`; zero line-boil wobble |
| **Type B** | ~25% | OpenCV `cv2.warpAffine` subpixel Ken Burns | Alternate push/pull; gap per `@config/visual_style.json` |
| **Type C** | ~20% | Progressive SVG `stroke-dashoffset` diagrams | Hold completed state `>= 2s` |
| **Type D** | ~10% | Selective 2-column comparison cards | Cap/spacing per `@config/visual_style.json`; zero clustering |

- **End-Screen Safe Zone (Final `10–15s`):** Reserve clean space for at most 2 clickable YouTube elements (1 matched video + 1 subscribe button).
- **Optional Vertical Shorts (`scripts/render_vertical.py`):** Recompose natively for `9:16` (`30–45s` self-contained paradox/stat) — never blind-crop `16:9`.

---

## 7. Automated Pre-Render Visual QA, DOM Audit & Contact Sheet Preview

1. **Layer-1 Zero-Chromium Invariant Audit:** Run before dispatching renders (also invoked by `scripts/validate_build.py`; add `--strict-v2` to enforce retention invariants on legacy presets):
   ```bash
   python3 scripts/audit_visuals.py --episode <path> [--strict-v2]
   ```
   See `@.agents/skills/visual-qa/SKILL.md` for all `VIS-*` codes and repair rules.
2. **Layer-2 Headless Chromium DOM Audit:** Run on Ubuntu CI / Cloud VM / Kaggle via `@scripts/audit_dom.py` to assert font loading, zero overflow/overlap, safe zones, clean white surfaces, WCAG contrast, halo centering, frame-0 rapid flash opacity, bobble mouth toggle, and `<= 2` brows/head:
   ```bash
   python3 scripts/audit_dom.py --matrix
   python3 scripts/audit_dom.py --episode <path> [--scenes 1,2,4,5,6,47]
   ```
   Route any engine-level regression through `@.agents/skills/bug-to-invariant/SKILL.md` (`/bug-to-invariant`).
3. **Offline Visual Contact Sheet (Zero TTS / GPU / FFmpeg):** Generate a single self-contained `contact_sheet.html` showing 1 representative peak-beat thumbnail per scene:
   ```bash
   python3 -m scripts.cli contact-sheet --episode <path> --out /tmp/contact_sheet.html
   # Fast Chromium-free structure check (or slice with --scenes 1-3 / --max-scenes 6):
   python3 -m scripts.cli contact-sheet --episode <path> --out /tmp/contact_sheet.html --dry-run
   ```
