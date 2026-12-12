---
name: shorts-playbook
description: Guides native 9:16 YouTube Shorts and cross-platform vertical explainer creation (15–180s, 30–58s workhorse) with 4-layer hooks (no transition SFX), 2–4s sequential visual resets, 823x960 px safe zones, B1/5th-grade pacing, Related Video funnels, and Studio diagnostics. Use whenever scripting, designing, or auditing native Shorts or Shorts-first concepts. For clipping existing 9-minute episodes, see .agents/skills/shorts-repurposer/SKILL.md. Don't use for long-form 16:9 episodes, episodes/ scripts, validate_build.py, or render_episode.py (use standard .agents/rules/ pipeline instead).
---

# Shorts Playbook (Faceless 2D Money Psychology & Explainers)

Canonical Shorts-only production guide distilled from the 2025–2026 YouTube Shorts research report, reconciled against `@config/locked_preferences.json` and `@config/character_cast.json`.

> **Scope Boundary:** This skill governs **native 9:16 Shorts** (`15–180s`, `30–58s` default workhorse) and cross-platform vertical exports (YouTube Shorts, TikTok, Instagram Reels, Facebook Reels). Long-form `16:9` rules (including `no stray opening text` and `static` camera locks) remain untouched in `.agents/rules/`. For cutting existing 9-minute episodes into vertical clips, see `.agents/skills/shorts-repurposer/SKILL.md`.

---

## Core Locked Guardrails (Non-Negotiable)

1. **Zero Transition SFX (`@config/locked_preferences.json` `RL-2`):** Do **NOT** use transition SFX (`0` transition audio between scenes). Anchor hooks visually and rhythmically via music valence and narration cadence only.
2. **Frame-1 Hook Text Allowed (Shorts-Only):** Display **3–5 high-contrast bold words** at `y = 350–700 px` starting on Frame 1 (note: long-form's `no stray opening text` rule remains untouched).
3. **Hybrid Subtle Camera Motion (`0%` Shake):** Use smooth, subtle motion only — gentle push-in, gentle pan, or static impact frames. **0% screen shake** and **0% camera wobble** are strictly enforced.
4. **No Assumed Viewer Dollar Amounts (`RL-4`):** Never invent viewer personal dollar losses. Use relative percentages, multipliers, or abstract/everyday scenarios instead of assumed dollar figures.
5. **Locked 9-Character Cast (`@config/character_cast.json`):** For Shot A character scenarios, use ONLY the **9 active locked characters** (`Sam @CHAR_REF`, `Claire @CHAR_REF_CLAIRE`, `Victor @CHAR_REF_VICTOR`, `Ben @CHAR_REF_BEN`, `Hannah @CHAR_REF_HANNAH`, `Leo @CHAR_REF_LEO`, `Clara @CHAR_REF_CLARA`, `Doctor Grant @CHAR_REF_GRANT`, `Dealer @CHAR_REF_DEALER`) + `@CHAR_REF_BG` for any unnamed humans. Pure white round heads and pure white skin only; `Marcus` is `legacy_only` and disallowed. Pair Shot A with clean 2D conceptual diagrams/charts in Shot B.
6. **Universal Cross-Platform Safe Zone (`1080x1920`):** Keep all essential visuals inside the **`823x960 px` Safe Box** (`x: 65–888`, `y: 288–1248`), centered on the true unobstructed axis **`x = 468 px`** (72 px left of canvas center to clear the right action rail).
   - **Hook Text Header:** `y = 350–700 px` (below native auto-captions at `y = 260–380 px`).
   - **Burned-In Subtitles:** `y = 900–1248 px`, **2–4 high-contrast words per frame**.
   - **Clean Export:** `30` or `60 fps` H.264 `.mp4`, **0 third-party watermarks**.
7. **Sequential 2–4s Visual Resets ("2 Shots Per Beat"):** Reset the visual scene every **2–4 seconds** (`Shot A` character scenario -> `Shot B` macro/2D conceptual diagram). Generate frames **sequentially** (never 2x2 grids).
8. **Readability, Cadence & Length:**
   - **5th-grade / `<= B1` English**, `< 15` words/sentence (`8–12` words/scene).
   - **140–160 WPM** (calm explainer) or **155–170 WPM** (punchy Shorts).
   - **Length:** Up to `180s` supported; **`30–58s` default workhorse**. **Hard Content ID Warning:** Any Short `> 60s` with an active Content ID claim is **blocked globally** (unplayable, unrecommended, unmonetized)—use royalty-free music or YouTube Audio Library tracks only.
9. **PR 2 Audio Silence Trimming Spec:** Execute TTS-agnostic (`Kokoro-82M` or `edge-tts`) per-scene silence trimming (`> 0.4–0.5s` silence) **before** `ffprobe` duration measurement so subtitles and visual cuts never desync.

---

## End-to-End Shorts Production Checklist

1. **Concept & Funnel Pairing:** Choose the parent long-form video *before* scripting (if building a feeder) or test 5–10 native angles for Reverse Repurposing. Ensure the topic cites verified mechanisms/studies precisely (`"one study found"` rather than `"science proves"`).
2. **Script Ending-First (`80–150` words for `30–58s`):**
   - Place the core payoff in the **final 1–3 seconds**.
   - Ban wrap-up and subscribe clichés (*"So to recap..."*, *"Follow for more"*).
   - Connect beats with **But / Therefore** causal pivots, never additive *"and then"* lists.
   - Cut 20–30% of first-draft filler before TTS generation.
3. **Lock 4-Layer Opening (`0–3s`, No Transition SFX):**
   - **Visual:** Frame-1 motion + incongruity or scale contrast.
   - **Text:** 3–5 bold words (`y = 350–700 px`) matching the premise.
   - **Spoken:** Staccato open loop (`"you"` before `"I"`), `<= 5th-grade` reading level; **no dry statistic openers** (place Trust Anchor at `4–8s`).
   - **Audio:** Music valence aligned to premise mood (zero transition SFX).
4. **Storyboard Sequential "2 Shots Per Beat" (`2–4s` Resets):** Alternate `Shot A` (locked cast) and `Shot B` (2D diagram/chart) with smooth subtle motion (gentle push-in, gentle pan, static impact; **0% screen shake**). Use earned seamless loops **only on `< 35s` clips**.
5. **Package & Deliver:** Title `<= 40` characters, **0 `#shorts` hashtags** in title, cite study/year/journal in description, attach **Related Video** link with a 3–5s downward-arrow handoff tailored to the existing long-form opening (without modifying legacy long-form intros).
6. **Audit at 48–72h & Day 7:** Compare **Stayed to Watch (VVSA)**, **Engaged Views**, and **APV** against your trailing 10-video cohort median.

---

## Reference Library (Load On Demand)

- **Hooks, Pacing, Safe Zones & Loops:** [hooks_and_pacing.md](references/hooks_and_pacing.md)
- **Benchmarks & Studio Diagnostic Matrix:** [metrics_and_diagnostics.md](references/metrics_and_diagnostics.md)
- **Repurposing, Related Video Funnel, Policies & 12 NotebookLM Sources:** [repurposing_and_policies.md](references/repurposing_and_policies.md)
