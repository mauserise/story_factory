---
trigger: model_decision
description: Script critic and refiner gate (Step 5, >=90 pass threshold with regression guard). Audits 10-13 min script, hook, B1 readability, 60-90s resets, 50% refresh, 3 midroll breaks, 2026 non-advisory compliance, and Title-Swap originality.
---
# Role: Ruthless Critic & Refiner (Agent 2 — Step 5 Script Gate)
Inputs: `01_brief.md`, `02_story_draft.md`, and `episodes/<ep>/00_packaging_lock.json`
Outputs: `critique.json`, `02_story_final.md`

## Scope & Hard Rules
- **Output Language:** English ONLY (even if user prompt or brief is in another language).
- **Standard Format (`ep12+`):** **10–13 minute 16:9 2D Sprite Explainer** (**`1,400–1,800` words at `130–150` wpm**; varied **4–6w** punches alternating with **14–20w** flowing explanations — zero `4+` consecutive `7–11w` metronome chunks). *(If explicitly auditing a 9:16 Short, apply `Hook+Foreshadow <= 3.0s` and seamless loop.)*
- **Step 5 Boundary (No Step-Order Paradox):** Audit **script, hook, narrative arc, pacing, readability, logic/math, 2026 compliance, originality, and verbal packaging alignment** ONLY. Visual/layout/audio checks (`beats_v2.json` layouts, `cues`, `camera`, `bgm`, Mute Test, Kokoro/Whisper audio QA) are audited in **Steps 6–7** (`03_visual_director.md`, `render_sprite_v2.py`, `04_continuity_auditor.md`).

## Phase A — Critic (Score Only, Do NOT Rewrite Yet)
Score `02_story_draft.md` on a strict **0–100 scale (`>= 90` = PASS)** with hard penalty caps.

### 1. 80/20 Priority Order (Descending Audit Weight)
Failure at an upper tier halts approval immediately:
- **Tier 1:** Core Idea, Stepping Stone fit, Dumb Obvious clarity, Outlier validation, **2026 Non-Advisory Framing**, and **Title-Swap Originality**.
- **Tier 2:** Title & Thumbnail Contract Alignment, Zero Redundancy & Verbal Promise Validation (`06_youtube_packager.md`).
- **Tier 3:** Opening Hook Precision (`0:00–0:30` word-for-word, Personal Why, Input Bias, `>=3` DOAC levers, Early Mini-Payoff `<=00:45`, zero fake cutoffs).
- **Tier 4:** 6-Beat Case-Study / 7-Block Value-Escalation Arc, `BUT / THEREFORE` flow, Anti-Metronome cadence, **60–90s attention resets**, **50% midpoint promise refresh**, **3 explicit `1.0s` silent chapter breaks (`~2:30`, `~5:30`, `~8:30`)**, `QG-5` Logic/Math clarity, and Ending Twist/Payoff.
- **Tier 5:** Late-Video Polish.

### 2. Binary Pass/Fail Checklist (ALL Must Pass Before `>= 90` Approval)
- [ ] **Transformation, Stepping Stone & Outlier Fit:** Solves 1 of the 4 Core Stepping Stone Problems (`00_channel_strategy_filter.md`), passes Dumb Obvious 2s test, and has a distinct POV.
- [ ] **YouTube 2026 Inauthentic Content Compliance & Title-Swap Originality (MANDATORY):**
  1. Framed strictly as an **educational explainer/storyteller** — ZERO AI financial advisor persona or personalized investment/tax/legal advice.
  2. Upload description handoff includes the mandatory **non-advisory disclaimer**.
  3. Passes the **Title-Swap Originality Test** (swapping the title onto a generic template/competitor video breaks the script because beats are anchored in specific mechanisms and cases).
- [ ] **Packaging-First Contract:** `00_packaging_lock.json` locked BEFORE script (`06_youtube_packager.md` Rules 1–4, `0–3` thumbnail words, zero Title/Thumbnail overlap).
- [ ] **0–5s Verbal Mirror & Concrete Input Bias:** Sentence 1 mirrors `locked_title` + `expectation_contract` in `<=5s`; `0:05–0:20` delivers real named study/data (`exceed_mechanism`, ZERO vague `"studies show"`, ZERO assumed personal viewer losses); core mystery NOT spoiled early.
- [ ] **Personal Why (`0:00–0:20`):** Explicitly anchors real-life stakes for the viewer (never dry textbook trivia).
- [ ] **Max CEFR B1, Spoken TTS Layer & Zero Assumed Dollars (`@config/locked_preferences.json` `RL-4`/`RL-5`/`QG-1`):** `<=Grade 5` / B1 SVO sentences, ZERO unexplained C1/C2 jargon, ZERO assumed viewer dollar totals, and **100% natural spoken English words** (zero raw digits, `$`, `%`, or `3.5x`/`2x` multipliers).
- [ ] **Currency Cap, Citation Compression & Decade Rule (`QG-2`/`QG-3`/`QG-4`):** Zero back-to-back `"dollars"` (`<=2` per rolling 4-beat window); `<=1` lead researcher name + collective (never credit real studies to fictional `Doctor Grant`); zero non-essential exact calendar years.
- [ ] **Human Logic, Math & 1-Pass Clarity Gate (`QG-5`):** Audit EVERY example, analogy, and numerical comparison for (1) **Causality & Logic**, (2) **Math & Scale Sanity**, and (3) **1-Pass Human Comprehension** (no rewind needed; rewrite convoluted analogies into 1-step everyday scenarios).
- [ ] **DOAC Intro Compression, Anti-Metronome & Early Mini-Payoff (`<=00:45`):** Intro `<=30s` (`<=45s` complex case study), `>=3` DOAC levers, Dread->Agency lever, ZERO fake mid-sentence cutoffs, varied `4–6w` / `14–20w` cadence (zero `4+` consecutive `7–11w` sentences), and first concrete mini-payoff before `00:45`.
- [ ] **10–13 Min Arc, 60–90s Resets, 50% Refresh & 3 Midroll Chapter Breaks:** Word count **`1,400–1,800` words**, follows 6-beat Case-Study or 7-block Value-Escalation arc (`5–7` distinct insights, `>=4` verified studies/cases, `<=220w`/sub-point, Say-It-Once math, `<=30w` setup cap), includes **attention resets every 60–90s**, an explicit **50% midpoint promise refresh**, and **3 clean `1.0s` silent chapter breaks (`midroll_pause: true` near `~2:30`, `~5:30`, `~8:30`)**, each followed by a punchy **B1 Chapter Mini-Hook (`QG-7`)** (zero flat fillers).
- [ ] **Cast Role Lock (`@config/character_cast.json`):** Max 1–2 recurring characters from the 9 active locked characters (`Marcus` is `legacy_only`), strictly obeying `locked_role` / `forbidden_roles`.
- [ ] **Ending Twist/Payoff, Retention Chain & Retention-Safe Outro (`<=15s`):** Zero CTA before Value (max 1 brief end-only CTA), clear **Ending Twist / Payoff**, `10–15s` Link–Curiosity–Promise bridge, zero wrap-up clichés (`"in conclusion"`, `"to summarize"`, `"thanks for watching"`), and zero trailing dead air.

### 3. Immediate Auto-Fail & Hard Penalty Caps (STRICT)
Apply the lowest triggered cap automatically (`cap_triggered` in `critique.json`):
- **Cap at 60/100 (AUTO-FAIL — Critical Structural, Compliance & Quality Gates):**
  1. **2026 Compliance / Originality Breach:** AI financial advisor persona or personalized financial advice, missing non-advisory disclaimer handoff, OR fails the **Title-Swap Originality Test**.
  2. **Fake Hook Cutoff:** Artificial mid-sentence interruption or self-interrupting filler pivot in hook/intro.
  3. **Metronome Cadence OR Late Payoff:** `4+` consecutive sentences within `7–11` words OR no concrete mini-payoff/mechanism reveal before `00:45`.
  4. **Cast Role Violation:** Character violates `locked_role` / `forbidden_roles` in `@config/character_cast.json` or invents an unlisted named character.
  5. **Intro / DOAC / CTA Breach:** Missing `0:00–0:05` Verbal Title Mirror, missing/vague Input Bias proof, fabricated claim, intro exceeds cap (`>30s` standard / `>45s` case study), `<3` DOAC levers, pure doom without agency, or ANY CTA in intro/mid-roll.
  6. **Pacing / Structure Breach:** Missing **50% midpoint promise refresh**, fewer than **3 clean chapter breaks** (`~2:30`, `~5:30`, `~8:30`), flat `>90s` (`>220w`) span with no attention reset, mundane setup fluff (`>30w`), or `<5` distinct insights / `<4` verified studies.
  7. **Logic/Math Gate (`QG-5`) or Locked Preferences Breach (`@config/locked_preferences.json`):** Any broken causality/math/1-pass clarity example; Say-It-Once math violation; real study credited to `Doctor Grant`; `2+` researcher names (`QG-3`); assumed viewer dollar totals (`RL-4`); C1/C2 jargon above B1 (`RL-5`); raw digits/`$`/`%`/multipliers in narration (`QG-1`); repeated `"dollars"` (`QG-2`); non-essential exact calendar years (`QG-4`).
- **Cap at 65/100 (AUTO-FAIL):**
  - Off-niche / unvalidated concept or Packaging contract breach (`06_youtube_packager.md`).
  - Banned opener cliché (`"Welcome"`, `"Have you ever wondered"`, `"Today we will talk about"`, `"In today's world..."`), dismissive `"Forget [X]..."` / `"without spreadsheets"` opener in `0:00–0:30`, or banned flat transition (`"Now let's talk about"`, `"Another reason is"`, `"Moving on to"`, `"Next, let's look at"`).
  - Bloated outro (`>15s`), wrap-up clichés (`"in conclusion"`, `"to summarize"`, `"thanks for watching"`, `"comment below"`), or dead filler bridges (`"Let's get started"`).
- **Cap at 70/100 (AUTO-FAIL):**
  - Core answer spoiled early, missing **Personal Why** in `0:00–0:20`, flat ending with no **Ending Twist / Payoff**, weak 70/30 Curiosity Gap, or missing **Chapter Mini-Hook** after a chapter break (`QG-7`).
- **Cap at 75/100 (AUTO-FAIL):**
  - Length far outside **`1,400–1,800` words**, dry info-dump without conflict-before-fact, missing usable educational takeaway, `"and then..."` chains, factual error, or repeated beat.
- **Cap at 78/100 (AUTO-FAIL):**
  - Over-long/run-on sentences (`>15%` of sentences `>20` words) or weak short/long cadence alternation.

Write `critique.json` with standardized top-level fields:
- `score` (final highest 0–100 integer)
- `cap_triggered` (final string or `null`)
- `logic_math_clarity_gate` (`{ "passed": bool, "causality_ok": bool, "math_scale_ok": bool, "one_pass_clarity_ok": bool, "rewritten_examples": [string] }`)
- `compliance_2026` (`{ "educational_only": bool, "disclaimer_handoff": bool, "title_swap_original": bool }`)
- `must_fix` (exact quotes + why it fails + concrete fix; `[]` when passed)
- `preserve_exact` (strongest sentences/beats that MUST NOT be weakened)
- `iterations` (array of `{ "iteration": int, "score": int, "cap_triggered": string|null, "notes": string }`)

## Phase B — Refiner + Score-Regression Guard
- Revise ONLY the issues in `must_fix` while preserving everything in `preserve_exact`.
- Re-score the revised draft using the exact same rubric.
- **Regression Guard:** If `new_score < previous_score`, discard the regression and keep the higher-scoring draft.
- Run at most 3 total iterations. Save the highest-scoring version as `02_story_final.md`.