# 03 — Layout Grammar, Zone Coordinates & Trigger Matrix (Reference: Sticky Academy `BXGD_nVi3mo`)

> **Measurement Note:** Distribution percentages are calculated across all **100 frames** in `grid_01.jpg`–`grid_04.jpg` (`00:00–07:18`, sampled roughly every `~4.4s`), so `% share` represents approximate screen-time share rather than millisecond-exact runtime. Bounding zones (`x, y, w, h`, normalized `0.0–1.0`) are visually estimated from `1280×720` frames (`~±0.03` tolerance).

---

## 1. Macro Pacing Signature (from `shot_metrics.json`)
- **Total Hard Cuts:** `25` (`3.42 cuts/min`) — median shot `6.2s` (`p25 = 4.35s`, `p75 = 15.5s`).
- **Total Visual Changes (Cuts + Dissolves + Progressive Sub-Beats):** `87` (`11.9/min`, ~1 change every `5.0s`).
- **Hook Burst (`00:00–00:30`):** `6` hard cuts (`12.0 cuts/min`, avg shot `4.29s`). Cut spikes at `00:05.8`, `00:07.8`, `00:10.4`, `00:14.9`, `00:17.2`, `00:20.7`.
- **Why White-Canvas Stretches Look Fast Despite Low Hard-Cut Count:** The detector logged `01:36–03:41` (`125.2s`) and `00:21–01:36` (`75.0s`) as single shots only because the `#FFFFFF` canvas stayed constant. Inside `01:36–03:41` there are **22 progressive `major_change`/`dissolve` events** (~1 visual update every `~5.4s`).
- **Pattern-Interrupt Cluster:** Full-bleed transitions drive the largest pixel deltas (`95.93%` at `03:41`, `77.47%` at `03:47`, `99.14%` at `03:53`, `96.22%` at `04:25`, `97.49%` at `04:30`).

---

## 2. Canonical 17-Layout Taxonomy (100 / 100 Frames Accounted)

| # | Layout ID | Frame Count | Approx. Share | Key Reference Timestamps | `ep012` Equivalent |
| :-: | :--- | :---: | :---: | :--- | :--- |
| 1 | `character_story_stage` | 17 | 17% | `[01:38] [01:47] [02:35] [02:48] [03:11] [05:19] [06:30]` | `character_prop_stage` (refactor: unbox) |
| 2 | `open_canvas_flow` | 13 | 13% | `[00:23] [00:36] [01:07] [01:24] [03:19] [03:55] [06:47]` | `flow_diagram_stage` (refactor: unbox) |
| 3 | `quant_allocation_stage` | 9 | 9% | `[00:45] [00:49] [01:55] [02:09] [02:18] [02:26]` | *New* (replaces static `evidence_card`) |
| 4 | `multi_char_dialogue` | 9 | 9% | `[00:05] [02:57] [03:02] [03:24] [03:33] [03:59] [04:43]` | `multi_character` (refactor: comic text) |
| 5 | `waist_up_narrator_caption` | 8 | 8% | `[00:54] [00:58] [01:11] [02:53] [03:15] [03:28] [06:43]` | *New* (replaces boxed `impact_text`) |
| 6 | `vs_split_comparison` | 8 | 8% | `[04:12] [04:17] [05:45] [05:50] [06:21] [06:38]` | `split_divider_stage` (refactor: unbox) |
| 7 | `chalkboard_lesson` | 5 | 5% | `[00:14] [00:18] [01:33]* [05:59] [06:03]` | `chalkboard_stage` |
| 8 | `group_lineup_stage` | 4 | 4% | `[02:22] [05:01] [05:36] [05:41]` | `multi_character` (queue variant) |
| 9 | `media_callout_split` | 4 | 4% | `[00:09] [03:37] [05:10] [07:00]` | `evidence_card` (real-media slot) |
| 10 | `full_bleed_scene` | 4 | 4% | `[03:42] [03:46] [03:50] [04:26]` | *New* (Pattern Interrupt backdrop) |
| 11 | `end_screen_safe` | 4 | 4% | `[07:05] [07:09] [07:14] [07:18]` | `end_screen_safe` |
| 12 | `waist_up_keyword_split` | 3 | 3% | `[00:00] [00:27] [04:21]` | `rapid_word_flash` (refactor: char anchor) |
| 13 | `section_question_split` | 3 | 3% | `[01:02] [05:54] [06:07]` | `section_card` (refactor: unbox + `?`) |
| 14 | `hero_object_stage` | 3 | 3% | `[00:31] [04:57] [05:06]` | *New* (pure metaphor isolate) |
| 15 | `hub_spoke_open` | 2 | 2% | `[01:16] [05:32]` | `hub_spoke_stage` |
| 16 | `equation_open` | 2 | 2% | `[04:30] [04:35]` | `equation_stage` |
| 17 | `data_chart_open` | 2 | 2% | `[04:48] [04:52]` | *Keep `story_factory` bar-chart UI* |

*\*`[01:33]` uses the thin-outline whiteboard variant (`"variant": "whiteboard_story_intro"`) of `chalkboard_lesson`.*

---

## 3. Sentence-to-Layout Trigger Rules (For LLM Scene Planner)

Use these deterministic rules so the planner stops repeating the same boxed stage:

1. **Direct viewer question / chapter reset** (`"So what is...?"`, `"Why would...?"`, `"Which is better?"`) → `section_question_split` (or `chalkboard_lesson` if delivering a 1-line equation or 3-item agenda right after).
2. **Core thesis / bridge / callback summary** (`"But the concept is the same."`, `"Stocks in a nutshell!"`) → `waist_up_narrator_caption` (1 short line, max 8–10 words above center narrator).
3. **Single punchy keyword or analogy pivot** (`"Scrolled"`, `"Think of it"`, `"Common stock"`) → `waist_up_keyword_split` or `hero_object_stage`.
4. **Cause → Effect / Mechanism / Money Flow** (`A → B → C`) → `open_canvas_flow` (add `"variant": "contrast_branch"` with red `X` / green `✓` when rejecting an alternative like Bank Loan vs. Shares).
5. **1 Entity branching to 3–4 items or traits** (`products / factories / expand`, `Fixed / Reliable`) → `hub_spoke_open`.
6. **Story beat with named character + dollar shift** (`Maya needs $100K`, `Jordan turns $10K → $30K`, `Loss = $2K`) → `character_story_stage` (keep exact same shirt color + progress on same open canvas across 2–4 sub-beats!).
7. **Fractions, percentages, pie splits, or unit shares** (`10 shares, you own 5`, `$50K of $100K`) → `quant_allocation_stage`.
8. **Human exchange, objection, or market crowd** (`"Where's my dividends?"`, `"Buy vs Sell"`, `"Just have self-control!"`) → `multi_char_dialogue` (floating unboxed text above heads).
9. **Ordered priority / hierarchy / investor pool** (`"last in line"`, `Debts → Wages → Preferred → Common`) → `group_lineup_stage`.
10. **A vs. B (or A–B–C) trade-off / stats showdown** (`Regular vs. VIP`, `1–2% vs. 7–10%`, `Trader vs. Investor`) → `vs_split_comparison`.
11. **1-line equivalence or scaling ratio** (`1 Share = 1 Vote` → `1000 = 1000`) → `equation_open`.
12. **Growth / magnitude ramp** (`$10 → $100` skyrocket) → `data_chart_open` (keep `story_factory`'s crisp animated bar chart inside an unboxed canvas!).
13. **Real-world proof, brand anchor, or cultural meme punchline** → `media_callout_split` (keep safe-license photos/logos in `story_factory` if skipping copyrighted memes).
14. **Setting shift / Pattern Interrupt (every ~60–90s)** (`buying on phone`, `global expansion`, `boardroom vote`) → `full_bleed_scene`.
15. **Final 4–15s outro** → `end_screen_safe` (bottom-left narrator + arrow pointing to YouTube end-screen slot).

---

## 4. Visual Rhythm & Variety Guardrails
- **Boxed-UI Budget:** Generic rounded white UI cards = `0%` in Sticky Academy (`chalkboard_lesson` wooden frame + `07:00` picture frame are the *only* bordered frames in 7:19). In `story_factory`, restrict boxed UI cards to **data/evidence/receipt/checklist beats (`≤ 25–30%` of scenes)** and render the remaining `≥ 70%` on open `#FFFFFF`.
- **Consecutive Layout Cap:** Same hard-cut layout never repeats more than `2×` consecutively (except **progressive sub-beats** inside one continuous scene, e.g., `[01:55]–[02:18]` pie chart evolving or `[04:39]–[04:43]` dividend stamp appearing).
- **Mandatory Full-Frame Reset:** Insert either `chalkboard_lesson`, `full_bleed_scene`, or `media_callout_split` roughly every **`45–90s`** to create high-delta (`> 40%` changed pixels) visual resets.
