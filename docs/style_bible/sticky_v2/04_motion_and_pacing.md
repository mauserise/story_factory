# 04 — Motion Physics, Sub-Beat Cascades & Micro-Timing (Reference: Sticky Academy `BXGD_nVi3mo`)

> **Sampling & Precision Note:** All three ground-truth clips (`clip_hook.mp4` `00:00–00:25`, `clip_story.mp4` `03:17.7–03:42.7`, `clip_climax.mp4` `04:25.4–04:50.4`) were inspected at `2 fps` across full clip duration plus targeted `5–6 fps` (`~167–200 ms` frame step) bursts on key transitions. Micro-animations shorter than `~167 ms` (if any) fall below the inspection floor, but visually transitions read as **instant single-frame step changes** with zero visible fade, slide, bounce, overshoot, idle breathing, or camera shake.

---

## 1. Core Motion Physics (The "Snap-Pop" Rule)

| Motion Property | Sticky Academy Actual Behavior | `story_factory` Implementation Rule |
| :--- | :--- | :--- |
| **Scene Transitions** | Hard instant snap cut (`0 ms`, zero cross-fade, zero wipe, zero zoom transition). Confirmed between `00:17.000 → 00:17.167` and `00:20.500 → 00:20.667` in `clip_hook.mp4`, and `00:12.4 → 00:12.6` in `clip_story.mp4`. | Default **`0 ms` hard cut** between scenes. Never waste render cycles on full-frame dissolves or slides. |
| **Element Entrances** | Instant `opacity: 0 → 1` pop-in on the exact beat frame (zero bounce/overshoot/slide visible at `5–6 fps`). | Default **instant step-reveal (`0 ms`)** — optional subtle `80–120 ms` crisp scale-pop (`0.94 → 1.0`) allowed *only* for semantic stamps (`⊘`, `X`, `✓`) if desired, never mandatory. |
| **Camera Motion** | **100% locked static camera** (`0 px` pan, `0%` zoom, `0` shake) across all inspected segments, including full-bleed scenes (`clip_story.mp4` sofa `00:23–00:24.5`, `clip_climax.mp4` boardroom `00:00–00:03.5`). | Matches `story_factory`'s **zero screen-shake** policy natively. |
| **Character Animation** | **Zero idle animation** (no blinking, lip-sync, breathing, or arm wobble). Pose/expression swaps happen only via hard state cut (e.g., `clip_hook.mp4` `00:01.5` vs `00:05.8`). | Static crisp SVG poses; switch pose PNG/SVG on beat triggers instead of rigging skeletal loops. |
| **Exit Animations** | Zero fade-outs; elements simply disappear on the next hard cut or clause-reset. | Hard cut/clear at scene end or clause boundary. |

*Note: `shot_metrics.json` reported a few `dissolve` labels (`00:08.3`, `03:35`), which visually appear to be codec/pixel-threshold artifacts during locked-canvas additive word/panel reveals rather than actual alpha cross-fades.*

---

## 2. Five Reusable Reveal Patterns (Measured Micro-Timings)

### Pattern A — Single-Word Kinetic Flash (Hook / Energy Opener)
- **Evidence:** `clip_hook.mp4` `00:00.0–00:01.33` alongside waist-up thinking narrator.
  - `~00:00.17`: `EVER` (replaces empty space)
  - `~00:00.33`: `SCROLLED` (replaces `EVER`)
  - `~00:00.50–0.67`: `THROUGH` (`~0.33 s` hold)
  - `~00:00.83–1.00`: `SOCIAL` (`~0.33 s` hold)
  - `~00:01.17–1.33`: `MEDIA` (`~0.33 s` hold → hard cut at `00:01.50`)
- **Rule:** **Replace** the previous word in the exact same anchor position (`x, y`). Cadence: **`160–350 ms` per word** snapped to spoken word onset. Use max `1–1.5 s` as an opening energy burst, never across whole paragraphs.

### Pattern B — Full-Screen Bridge Flash (No Character)
- **Evidence:**
  - `clip_story.mp4` `00:11.0–00:12.4` (main `~03:29–03:30.4`): bold centered **`STOCK EXCHANGE`** on pure `#FFFFFF` (`~1.6 s` hold).
  - `clip_climax.mp4` `00:18.6–00:20.0` (main `04:44.0–04:45.6`): **`THE BIG`** (`~0.6 s`) → replaced by **`ADVANTAGE?`** (`~1.0 s`), total **`1.6 s`**.
- **Rule:** Clean **1–2 step centered text flash** (`0.5–1.0 s` per step, total **`1.0–1.8 s`**) on bare `#FFFFFF` before revealing a major visual stage or chart.

### Pattern C — Additive Staggered Stage Build (Layer Cascade)
Rather than dumping an entire composition simultaneously at `t = 0`, elements pop in across **`160–600 ms` micro-steps** in visual/narrative order, then hold completely still while narration finishes:
- **Example 1 — Dialogue Trio (`clip_hook.mp4` `00:01.5–00:05.8`, `4.3 s` total):**
  - `t = +0.00 s` (`00:01.50`): 3 characters appear together (blank captions)
  - `t = +0.17 s` (`00:01.67`): Right caption (`"I'm investing in Tesla"`) pops in
  - `t = +0.33 s` (`00:01.83`): Left caption (`"Buy the dip.. / Don't be the dip.."`) + center `"???"` pop in simultaneously
  - `t = +0.33 s → +4.30 s` (`~4.0 s`): **Locked static hold**
- **Example 2 — Marketplace Stall (`clip_story.mp4` `00:12.6–00:17.0`, `4.4 s` total):**
  - `t = +0.00 s` (`00:12.60`): Center `Stock Exchange` stall only
  - `t = +0.20 s` (`00:12.80`): Left pair of characters (`blue`, `green`) pops in
  - `t = +0.40 s` (`00:13.00`): Right pair of characters (`pink`, `cyan`) pops in
  - `t = +1.00 s` (`00:13.60`): Left seller caption + `Pizza Hut` & `McDonald's` logos pop in
  - `t = +1.20 s` (`00:13.80`): Right buyer caption (`"We need to buy"`) pops in
  - `t = +1.20 s → +4.40 s` (`~3.2 s`): **Locked static hold**
- **Example 3 — Two-Sided Comparison (`clip_story.mp4` `00:17.0–00:23.0`, `6.0 s` total):**
  - `t = +0.00 s`: Narrator only
  - `t = +~0.5–1.0 s`: Right entity (`NYSE` logo + floor photo + label)
  - `t = +~4.0 s` (on spoken *"and Nasdaq"*): Left entity (`Nasdaq` logo + floor photo + label)

### Pattern D — Cumulative Word-by-Word / Phrase-Chunk Captioning
- **Evidence:**
  - `clip_hook.mp4` `00:08.0–00:09.5`: `"Well Today we're"` → `+diving into` → `+the world` → `+of stocks..` (~`0.5 s` chunk appends).
  - `clip_hook.mp4` `00:20.67–00:24.5`: `"When"` → `"When you"` → `"When you buy"` → `"When you buy a stock,"` (holds), then **clears entire line** on the new clause → `"You"` → `"You literally own"` → `"You literally own a tiny"` → `"You literally own a tiny piece"` → `"You literally own a tiny piece of that business"` (`~0.17–0.50 s` appends).
- **Rule:** Append words left-to-right at **`~170–500 ms` steps** inside a single horizontal zone. **Never stack multiple scrolling lines** — clear and reset cleanly at the next major clause boundary.

### Pattern E — Locked-Stage Semantic Payoff (Overlay / Swap on Spoken Trigger)
The background scene stays **pixel-locked** while ONE meaningful visual token swaps or slams onto the canvas on the exact trigger word:
- **List item reveal (`clip_hook.mp4` `00:10.5–00:14.9`):** Chalkboard lines `1 → 2 → 3` appear one by one at `+0.0 s`, `+~0.5 s`, `+~1.5 s` matching spoken clauses, then hold `~2.9 s`.
- **Magnitude swap (`clip_climax.mp4` `00:04.0–00:10.5`):** `1 Share = 1 Vote` holds `~3.0 s`, then **instant swap** of left cube + text to `1000 Share` cube pile + `1000 Vote` while `=` and ballot box stay stationary (`~3.5 s`).
- **Semantic rejection stamp (`clip_climax.mp4` `00:11.0–00:18.4`):** Static dialogue holds `~5.8 s`, then right as narration hits *"decide not to pay"* (`04:42.2–04:42.7`), red `⊘` circle + `"Sorry we can't.."` pop in simultaneously (`1.8 s` payoff hold).
- **Chart label + comic reaction (`clip_climax.mp4` `00:20.2–00:25.0`):** Green bar chart + shocked narrator enter bare (`~2.8 s`), then `$10` + `$100` pop in (`+2.8 s`), then `"Woaaa........"` pops in above the character (`+1.5 s`).

---

## 3. Observed Hold Durations & Pacing Envelope

| Event Type | Measured Range (3 Clips) | Recommended `story_factory` Target |
| :--- | :---: | :---: |
| Single kinetic word (`Pattern A`) | `0.17–0.33 s` | `0.20–0.40 s` |
| Micro-stagger gap between layers (`Pattern C`) | `0.17–0.60 s` | `0.18–0.40 s` |
| Flash bridge / hero object (`Pattern B`, `dividends` coin) | `0.9–1.6 s` | `1.0–1.8 s` |
| Short rhetorical question / chalkboard rule | `2.3–3.5 s` | `2.2–3.8 s` |
| Full static hold *after* cascade completes | `1.8–5.8 s` (typically `2.8–4.0 s`) | **`≤ 4.0 s` typical, `≤ 5.5 s` hard cap** |
| Full-scene visual interval (any cut or `Pattern E` trigger) | `~2.0–5.8 s` (hook avg `4.29 s`, body visual avg `5.0 s`) | **`2.5–4.0 s` target, never `> 6.0 s` frozen** |

*Notice the direct contrast with `ep012`: Sticky Academy does NOT constantly move objects—it builds fast (`0.2–1.2 s` snap cascade), holds rock-steady (`2.5–4.0 s`) so viewers can read effortlessly, then fires a crisp semantic stamp/swap or cuts cleanly.*

---

## 4. Audio-Visual Sync Offset Rules (Cross-Check vs. `transcript_words.json`)

- **Hard Visual Cuts:** Align **`-150 ms` to `+200 ms`** relative to the start of the triggering phrase or pause (e.g., `clip_climax.mp4` `04:44.0` cuts to `THE BIG` right at `"the big"` `284.21 s`; `04:45.6` cuts to bar chart right at `"Common stocks"` `285.73 s`).
- **Semantic Stamps / Numbers (`Pattern E`):** Trigger directly on the **stress keyword** (e.g., red `⊘` at `04:42.2` lands on `"decide not"` at `282.39–282.83 s`).
- **List Items & Dual Entities:** Trigger each item strictly on its own spoken noun (`"NYSE"` at `218.34 s` vs `"Nasdaq"` at `219.16 s`, `"what they are"` / `"how they work"` / `"why people"`).
- **Zero-Pre-Render Anticipation:** No need for complex anticipation frames—instant snap-sync to `faster-whisper` word timestamps (`words[]` in `story_factory`) already nails the Sticky Academy feel.

---

## 5. `story_factory` Implementation Blueprint (Playwright / FFmpeg / Kaggle)

1. **Replace per-scene duration holds (`9–12 s` static state) with `sub_beats[]`:**
   - Keep `scene_duration` intact for narration grouping, **but** require every scene `> 4.5 s` to emit `2–4` deterministic `sub_beats[]` driven by exact `word_index` / `start_sec` timestamps from `chatterbox_500m` + `faster-whisper`.
2. **State-Toggle Visibility Engine (`data-beat` classes):**
   - In HTML/CSS rendered via Playwright, tag every layer with `data-beat="0"`, `"1"`, `"2"`, `"3"` using pure instant toggle (`opacity: 0` → `opacity: 1`, `transition: none`). Zero GPU-heavy blurs, zero shake keyframes, zero CSS easing jitter.
3. **Preserve `story_factory`'s Clean Bar Chart Animation (Optional Upgrade):**
   - For `data_chart_open` only, `story_factory`'s crisp growing bars are actually cleaner than Sticky Academy's static chart—keep them, then layer sticky-style `$X` / `$Y` pops and comic reaction text on subsequent `sub_beats[]`.
4. **Hard QA Invariant (for Phase 2 `07_qa_contract.json`):**
   - `max_frozen_span_sec <= 5.5` (ideally `<= 4.5` inside body, `<= 4.0` inside hook `0–30 s`).
   - `0` full-screen cross-fades/zooms/camera-shake animations unless explicitly flagged.
