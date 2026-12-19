---
trigger: model_decision
description: Programmatic 2D storyboard direction, Scene 1 Thumbnail Mirror, Sticky Academy incremental layering on static scenes, character/prop limits, 4-tier $0 motion system, Audio-First sync, kinetic callouts, and optional 9:16 vertical Shorts rules.
---

# Storyboard & Programmatic 2D Visual Direction

Read canvas dimensions (`1920x1080`), frame rate (`30 fps`, strictly `> 25 fps`), pixel format (`yuv420p`), Rough.js seed, and motion parameters from `@config/visual_style.json` via `ChannelConfig`. Store all scene timelines and incremental visual beats in unified JSON (`episodes/epNNN_slug/script.json`) — never create `scenes.csv`.

---

## 1. Opening Rules (`0:00–0:30`) & Zero-Sting Mandate

1. **Scene 1 Thumbnail Mirror Law (`0:00–0:05`):** Scene 1 MUST replicate the locked Thumbnail's `thumb_primary_subject`, core spatial composition, exact `thumb_color_palette` (2–3 dominant colors), and `thumb_key_prop` on Frame 1 so a viewer validates the click instantly at 0% volume.
2. **Zero Brand Sting / Logo in `0:00–0:30`:** NEVER place any channel logo animation, intro bumper, or generic micro-title card anywhere inside `0:00–0:30`.
3. **Show-Don't-Tell & Silent Autoplay Compliance:** Every intro narration sentence MUST pair with an explicit visual action or progressive visual update illustrating the concept happening — NEVER a passive standing character lecturing abstractly. The entire `0:00–0:20` sequence MUST tell a coherent visual story completely muted (0% volume).
4. **Unexpected Visual Callback (`"Cat in a Wig"`):** If Scenes 1–3 deploy an unexpected/absurd visual hook, record `pending_visual_callback: true` in `continuity_state` and include an explicit visual + verbal payoff scene before resolution.

---

## 2. Sticky Academy Visual Pacing: Incremental Layering on Static Scenes

- **Static Backgrounds Are Allowed:** Do **NOT** ban static scenes/backgrounds and do **NOT** force exhausting hard scene cuts every 2 seconds. A calm static scene or background canvas MAY stay on screen for `6–15+ seconds` to protect cognitive clarity.
- **Mandatory Incremental Visual Micro-Updates:** While a static scene/background stays on screen, layer incremental visual micro-updates (appearing 1–3 word kinetic callouts, icons, Rough.js arrows/circles/underlines, prop additions, or character pose/expression switches):
  - **Opening `0:00–0:20` (Pre-Fullscreen Zone):** Trigger an incremental visual micro-update every **`1.5–3.0 seconds`**.
  - **Episode Body (`0:20` to Outro):** Trigger an incremental visual micro-update every **`3.0–6.0 seconds`**.
- **YPP Visual Activity Floor (`GATE-03`):** Combined incremental layer builds and programmatic 2D motion MUST achieve **`>= 40%` visual activity** across total runtime while passing the human **Mute Test** (visuals alone explain the concept), eliminating static slideshow risk without sacrificing calm Sticky Academy pacing.

---

## 3. Characters, Props & DOAC Visual Adapters

1. **Character Count Cap:** Anchor each episode on **`1–2` recurring core characters** (protagonist + optional recurring counterpart). Allow up to **`3` characters maximum** in an individual scene when narratively needed. Differentiate every character by **exactly 1 unmistakable visual trait** (e.g., hat, glasses, tie, or single accent color).
2. **Posture Over Facial Detail:** Communicate emotion through clear silhouette and posture contrasts rather than intricate micro-facial detail.
3. **Tangible Prop Mapping:** Map every abstract financial concept to a concrete physical prop (e.g., trust = key, compound interest = growing coin stack, overhead = slamming stamp, monetary supply = multiplying units).
4. **DOAC Visual Adapters (Use Only When Triggered by Script):**
   - *Secondary Skeptic Character Objection Shot:* On Intro Skeptic Clash, show a distinct secondary 2D character (different accent prop/color) gesturing skeptically, followed immediately by a visual rebuttal graphic.
   - *Tonal Whiplash Frame:* During an emotional pivot inside `0:12–0:20`, abruptly shift lighting/palette (e.g., bright flat explainer chart -> dark muted 3 AM bedroom scene).
   - *Visual Prop / Diagram Tease:* Flash a partially blurred or silhouetted 3-tier framework, flowchart, or money-leak diagram for `1.5–2.5s` inside `0:15–0:24` via programmatic HTML/SVG.
   - *Guillotine Hard-Cut (Visual Only):* Pair a Mid-Sentence Guillotine line with a `0.3s` hard visual cut (black flash or rapid zoom-snap) with **zero SFX sting** (protects clean Auto-Dubbing audio).

---

## 4. Audio-First Sync & Kinetic Callouts (No Burned-In Full Subtitles)

- **"See It, Then Hear Why" Timing:** Synthesize and lock Chatterbox voiceover + word timestamps first. Time physical visual beats and incremental layer reveals to land a fraction of a second **before** the narration explains them.
- **Kinetic Callouts Only (Long-Form):** STRICTLY BAN burned-in full-sentence subtitles in long-form 16:9 MP4s. Flash ONLY **`1–3 word` kinetic callouts**, exact dates, key study metrics, and named primary sources word-for-word on vocal emphasis. Full subtitles are delivered exclusively as external `.srt` / `.vtt` tracks per language.

---

## 5. Four-Tier $0 Programmatic Motion System (Approved Pure-Python + HTML/SVG Stack)

Diversify purposeful motion across four programmatic tiers using ONLY the approved self-contained stack (Headless Playwright + `Rough.js` / `Rough Notation` / `Vivus` + OpenCV `cv2.warpAffine` + FFmpeg + Pillow). **Banned:** Remotion, Manim CE, Pixlr.com, paid stock templates, desktop GUI editors, Jitter, Lottielab, Rive, `excalidraw-animate`, stock FFmpeg `zoompan`.

| Tier | Target Share (of Motion Mix) | Approved $0 Implementation | Spacing & Anti-Clustering Rules | Best Use vs. Avoid |
| :--- | :--- | :--- | :--- | :--- |
| **Type A: Transparent HTML/SVG Overlays & Incremental Layers** | ~45% | Headless Playwright (`channel="chromium"`) + `Rough.js` / `Rough Notation` (MIT, locked numeric seed, virtual JS clock) -> RGBA PNGs (`omit_background=True`) -> FFmpeg alpha overlay | Never highlight `>30%` of frame; disable multi-frame line-boil wobble; do not stack 2 full heavy Type A sequences back-to-back (`consecutive_same_type == 0` for heavy motion beats) | **Use:** Anchoring arrows, circles, underlines, labels, price tags, counters, and incremental static-scene reveals. **Avoid:** Line-boil jitter or screen clutter. |
| **Type B: Zero-Wobble Subpixel Ken Burns** | ~25% | OpenCV `cv2.warpAffine` (cubic-eased `float32` affine matrix, `INTER_CUBIC` or `INTER_LANCZOS4`) piped raw to FFmpeg (`0.00 px` jitter) | Min `6–10` scenes between Type B shots; alternate direction (gentle push-in vs. slow reveal pull-out); never fast-pan at `<= 25 fps` | **Use:** Character intros, emotional realizations, Act-3 reframing. **Avoid:** Stock FFmpeg `zoompan` shudder. |
| **Type C: Minimal Kinetic Diagrams & Progressive Stroke-Draw** | ~20% | Headless Playwright + SVG `stroke-dashoffset` (`Rough.js` / `Vivus`, MIT) via virtual JS clock | Min `12–15` scenes between Type C diagrams; hold completed diagram state `>= 2s` on screen (counters transient information effect) | **Use:** Causal loops, compounding curves, Mental Accounting bucket splits where build order teaches "how". **Avoid:** Decorative charts duplicating narration. |
| **Type D: Selective Full-Screen 2-Column Comparison Cards** | ~10% | Headless Playwright HTML/CSS 2-column card generator | Hard cap **`<= 3` per episode** (target 2); space **`25–45 scenes` (`~2.5–4.5 min`)** apart (strict floor `>= 25` scenes); **0 back-to-back clustering** | **Use:** Major structural pivots (Intuition vs. Mechanism; Act-3 Character Before vs. After). **Avoid:** Consecutive stat slides or walls of text. |

- **End-Screen Safe Zone (Final `10–15s`):** Reserve a clean, uncluttered layout zone during the Link–Curiosity–Promise bridge for at most **2 clickable YouTube elements** (1 matched video + 1 subscribe button).

---

## 6. Optional Vertical Shorts Module (`scripts/render_vertical.py`)

- Primary strategic focus is strictly long-form 16:9 (`>= 8:05`, ideal `12:00–16:00`) for YPP watch hours.
- When optional Shorts extraction is explicitly invoked via `scripts/render_vertical.py`: extract a self-contained `30–45 second` paradox or sourced study metric from the parent long-form episode and **recompose characters and props natively for 9:16 vertical framing — NEVER blind-crop 16:9 to 9:16**.

---

## 7. Automated Pre-Render Visual QA Gate

- Enforce single-source stage geometry, zero-overlap slots, `prop_add` deduplication, `arrow_rough` and prop-reuse caps via `@config/visual_invariants.json` (never duplicate numeric thresholds in prose).
- Before dispatching Kaggle renders, run `python3 scripts/audit_visuals.py --episode <path>` (invoked automatically by `scripts/validate_build.py`) or run the self-healing workflow in `.agents/skills/visual-qa/SKILL.md`.
