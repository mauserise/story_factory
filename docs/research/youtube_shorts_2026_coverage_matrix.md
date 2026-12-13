# YouTube Shorts 2026 Playbook — Lossless Coverage Matrix

Traceability proof mapping 100% of H1/H2/H3 headings, tables, numeric rules, and all 12 URLs from [youtube_shorts_2026_full_report.md](raw/youtube_shorts_2026_full_report.md) to their exact destination and disposition.

**Status Key:**
- `CODIFIED` — Integrated into `.agents/skills/shorts-playbook/` (`SKILL.md` or `references/*.md`).
- `ENFORCED` — Deterministic schema/CLI enforcement implemented in PR 2 (`config/shorts_specs.json`, `scripts/validate_shorts.py`, `scripts/render_vertical.py`).
- `OVERRIDDEN` — Rejected or modified due to `@config/locked_preferences.json`, `@config/character_cast.json`, or locked user decisions.
- `ARCHIVED_RAW` — Background market stats or out-of-scope clinical notes preserved intact in `raw/youtube_shorts_2026_full_report.md`.

---

## 1. Heading-by-Heading & Rule-by-Rule Mapping

| Raw Section / Heading | Key Rules, Tables & Numeric Specs | Status | Destination / Rationale |
| :--- | :--- | :--- | :--- |
| `# YouTube Shorts Creation Playbook (2025–2026): Data-Backed Strategies for Faceless 2D Explainer and Psychology Channels` | 200B daily views context, 3 structural shifts, faceless 1.01x vs 0.99x baseline, cohort median caveat | `CODIFIED` | `.agents/skills/shorts-playbook/SKILL.md`, `references/metrics_and_diagnostics.md` |
| `# 1. Algorithm Mechanics, Core Metrics, and 2025–2026 Policy Shifts` | Section container | `CODIFIED` | `.agents/skills/shorts-playbook/references/metrics_and_diagnostics.md`, `references/repurposing_and_policies.md` |
| `## Pull-Based Ranking, Cold Seeding, and Valued Watch Time` | Pull-based ranking, 50–500 seed pool (~70% non-subs), 4–5 star valued watch time, separate Shorts/long-form histories, Policy Table (Oct 15, 2024–Feb 1, 2027) | `CODIFIED` | `.agents/skills/shorts-playbook/references/repurposing_and_policies.md` (§3 Policy Table) |
| `## Exact Metric Benchmarks: VVSA ("Stayed to Watch") and APV by Video Length` | Engaged Views vs raw Views, bimodal 16–30s / 121–180s vs 46–120s, 30–58s workhorse, Cohort Benchmarks Table (VVSA, 15s/30s/45s/60s/1–3m APV, Like, Share, Sub Conversion) | `CODIFIED` | `.agents/skills/shorts-playbook/references/metrics_and_diagnostics.md` (§1–§2) |
| `## Rewatch and Loop Mechanics: Separating Signal from Backfire Risk` | 10%/20%+ replay tiers, Engaged Views exclude loops, ban contrived mid-sentence splice loops, earned loops on `<35s` only | `CODIFIED` | `.agents/skills/shorts-playbook/SKILL.md`, `references/hooks_and_pacing.md` (§4) |
| `## Studio Diagnostic Matrix: Reading Metrics Together` | 48–72h & Day-7 audit cadence vs trailing 10-video median, 6-row Diagnostic Matrix, never delete & re-upload | `CODIFIED` | `.agents/skills/shorts-playbook/SKILL.md`, `references/metrics_and_diagnostics.md` (§3) |
| `# 2. Hook Architecture: Winning the First 1–3 Seconds` | Section container | `CODIFIED` | `.agents/skills/shorts-playbook/references/hooks_and_pacing.md` |
| `## The Swipe-Decision Physics of Faceless Content` | 400ms–2s swipe decision, 50–60% drop-off in 0–3s, 60–80% mute start, faceless 1.01x vs talking-head 0.95x | `CODIFIED` | `.agents/skills/shorts-playbook/references/hooks_and_pacing.md` (§1) |
| `## The Four-Layer Max Alignment System` | Frame-1 motion + incongruity; 3–5 bold words (`y = 350–700 px`) at Frame 1; staccato `<=5th-grade` open loop (`you` before `I`) | `CODIFIED` | `.agents/skills/shorts-playbook/SKILL.md`, `references/hooks_and_pacing.md` (§1) |
| `## The Four-Layer Max Alignment System` — Audio Micro-SFX (pop, whoosh, alert chime) | Transition / micro-SFX cues (`pop`, `whoosh`, `chime`) on Frame-1 motion | `OVERRIDDEN` | Overridden by `@config/locked_preferences.json` (`RL-2_transition_audio`: `allow_transition_audio: false`). Replaced with music valence alignment & narration cadence in `SKILL.md`. |
| `## Five Repeatable Hook Patterns for Faceless Psychology and 2D Explainers` | 5-row Hook Pattern Table (Contrarian Snapback, Result-First, Instant Visual Comparison, Visual Quiz, Mechanism + Trust Anchor); sequential A/B hook testing | `CODIFIED` | `.agents/skills/shorts-playbook/references/hooks_and_pacing.md` (§2) |
| `## Five Repeatable Hook Patterns...` — Instagram Trial Reels pre-testing | Pre-testing alternate 0–3s hooks via IG Trial Reels | `CODIFIED` | `.agents/skills/shorts-playbook/references/repurposing_and_policies.md` (marked optional) |
| `## Opening Clichés and Psychology-Niche Pitfalls That Kill Retention` | Ban logo stings/title cards (30–50% cliff), ban verbal warm-ups, ban dry stat openers (0.92x -> Trust Anchor at 4–8s), ban closing loop in hook, accurate study citation rules | `CODIFIED` | `.agents/skills/shorts-playbook/SKILL.md`, `references/hooks_and_pacing.md` (§2), `references/repurposing_and_policies.md` (§1) |
| `## Opening Clichés...` — Clinical disorder diagnostic checklists (`"5 Signs You Have [Disorder]"`) | Medical-information scrutiny / clinical diagnosis guidance | `ARCHIVED_RAW` | Out of scope for money psychology explainers; preserved in `docs/research/raw/youtube_shorts_2026_full_report.md`. |
| `# 3. Pacing, Scripting, Visual Resets, and Loop Engineering` | Section container | `CODIFIED` | `.agents/skills/shorts-playbook/references/hooks_and_pacing.md` |
| `## Script Mechanics: WPM, Sentence Length, Readability, and Faceless Archetypes` | 140–160 WPM calm / 155–170 WPM punchy, `<15` words/sentence (`8–12` words/scene), `<=5th-grade` / `<=B1`, 20–30% draft cut, WPM & Word-Count Table (15–150s, up to 180s) | `CODIFIED` | `.agents/skills/shorts-playbook/SKILL.md`, `references/hooks_and_pacing.md` (§3) |
| `## Script Mechanics...` — Channel benchmarks (Psych2Go, Paint Explainer, Kurzgesagt, Zack D. Films) | Subscriber/view counts for creator archetypes | `ARCHIVED_RAW` | Background reference context preserved in `docs/research/raw/youtube_shorts_2026_full_report.md`. |
| `## Script Mechanics...` — Rule 4: GUI silence removal (DaVinci Resolve, Premiere Pro, CapCut, ElevenLabs) | Removing `>0.5s` narration pauses in GUI editors / paid TTS | `OVERRIDDEN` + `ENFORCED` | GUI editors and paid TTS tools overridden by `$0.00/mo` automated CLI policy. Replaced with TTS-agnostic (`Kokoro-82M` / `edge-tts`) per-scene `>0.45s` (`-45dB`, `<0.2s` fallback) silence trimming *before* `ffprobe` duration measurement (`ENFORCED` via `trim_scene_silence()` in `scripts/render_vertical.py` & `config/shorts_specs.json`). |
| `## Narrative Progression and Visual Reset Cadence` | But/Therefore pivots, 15–30s micro-rehooks, 2–4s "2 Shots Per Beat" (Shot A + Shot B), sequential frame generation | `CODIFIED` | `.agents/skills/shorts-playbook/SKILL.md`, `references/hooks_and_pacing.md` (§4) |
| `## Narrative Progression...` — `$20` bill personal loss example | Assumed viewer dollar example (`losing a $20 bill`) | `OVERRIDDEN` | Overridden by `@config/locked_preferences.json` (`RL-4_arbitrary_dollar_figures`). Replaced with relative/percentage phrasing in `hooks_and_pacing.md`. |
| `## Narrative Progression...` — Character cast & camera motion (`push-in, pan, tilt, static`) | Character casting & camera movement; J-cuts/L-cuts & graphic-reveal pops/clicks | `CODIFIED` + `OVERRIDDEN` | Cast locked to 9 active characters in `@config/character_cast.json` + `@CHAR_REF_BG` (`Marcus` remains `legacy_only`). Hybrid subtle camera motion (gentle push-in, gentle pan, static impact; **0% screen shake / camera wobble**) codified; graphic-reveal pops/clicks overridden by `RL-2`. |
| `## Payoff Timing and Seamless Loop Engineering` | Script ending first, payoff in final 1–3s, ban wrap-up/subscribe clichés, 3 loop conditions for `<35s` only | `CODIFIED` | `.agents/skills/shorts-playbook/SKILL.md`, `references/hooks_and_pacing.md` (§4) |
| `## Frame Architecture: 1080×1920 Safe Zones for 2D Diagrams and Captions` | `1080x1920` (30/60 fps H.264), `823x960 px` universal safe box (`x: 65–888`, `y: 288–1248`, center `x = 468 px`), hook text `y = 350–700 px`, subtitles `y = 900–1248 px` (2–4 words/frame), titles `<=40` chars, `0` `#shorts`, `0` watermarks | `CODIFIED` + `ENFORCED` | Codified in `SKILL.md` & `hooks_and_pacing.md`; pixel bounds & title/word caps `ENFORCED` in `config/shorts_specs.json`, `scripts/validate_shorts.py`, and `scripts/render_vertical.py`. |
| `# 4. Repurposing Long-Form vs. Scripting Native Shorts` | Section container | `CODIFIED` | `.agents/skills/shorts-playbook/references/repurposing_and_policies.md` |
| `## The Hybrid Economic Imperative (and Niche Exceptions)` | 13x–100x+ RPM gap (`$0.07–$0.33` vs `$2.50–$15.00+`), 20M/10M YPP thresholds, 25–35% Shorts share (25–40% safe band, `<55%`) | `CODIFIED` | `.agents/skills/shorts-playbook/references/repurposing_and_policies.md` (§1) |
| `## Clipping vs. Conceptual Remaking vs. Reverse Repurposing` | 3-Workflow Table (Direct Clipping, Conceptual Remaking, Reverse Repurposing), Oct 1 2026 Original Content Update | `CODIFIED` | `.agents/skills/shorts-playbook/references/repurposing_and_policies.md` (§1) |
| `## The 5-Step Related Video Conversion Pipeline (0.04% → 0.5–1.0%)` | 5-step funnel (pair pre-script, deliver answer/withhold depth, 3–5s downward-arrow handoff, match existing long-form opening, optimize for conversion) | `CODIFIED` + `OVERRIDDEN` | Codified in `repurposing_and_policies.md` (§2). Step 4 ("Recut the First 10 Seconds of the Linked Long-Form Video") overridden for legacy episodes: tailor the Short's handoff to the existing long-form opening without modifying legacy long-form intros. |
| `# 5. Top 10 Must-Watch YouTube Videos and Official Docs for NotebookLM` | All 10 primary links + 2 policy supplement links | `CODIFIED` | `.agents/skills/shorts-playbook/references/repurposing_and_policies.md` (§4) |

---

## 2. PR 2 Schema & Validator Implementation (`ENFORCED`)

1. `config/shorts_specs.json` (`ENFORCED`): Stores `1080x1920` canvas, `823x960` safe box (`x: 65–888`, `y: 288–1248`, center `x = 468`), hook text `y = 350–700`, subtitle `y = 900–1248`, `2–4` words/frame, `<=40` char title, `0` `#shorts`, `<=14` words/sentence, `140–170` WPM, `2–4s` reset max, and `>0.45s` (`-45dB`, `<0.2s` fallback) audio silence-trimming parameters.
2. `scripts/validate_shorts.py` (`ENFORCED`): Deterministic checks for B1/5th-grade readability, `<15` words/sentence, `0` transition SFX, `0%` screen shake/wobble, `0` assumed dollar figures, `>60s` Content ID music warning (`180s` hard max), `3–5` word Frame-1 hook text, and cast lock (`@config/character_cast.json`).
3. `scripts/render_vertical.py` (`ENFORCED`): Per-scene TTS silence trimming (`trim_scene_silence()`, `>0.45s` at `-45dB` with `<0.2s` fallback) executed *before* `ffprobe` (`probe_duration()`) measurement; loads Safe Zone coordinates from `config/shorts_specs.json` and supports `--short` native Shorts assembly alongside `--episode` clip extraction.

---

## 3. Lossless URL Coverage (12 / 12 Links)

| # | URL | Status | Destination |
| :--- | :--- | :--- | :--- |
| 1 | `https://www.youtube.com/watch?v=_tWy-_otnUc` | `CODIFIED` | `.agents/skills/shorts-playbook/references/repurposing_and_policies.md` |
| 2 | `https://www.youtube.com/watch?v=rHLjxrbXmmY` | `CODIFIED` | `.agents/skills/shorts-playbook/references/repurposing_and_policies.md` |
| 3 | `https://www.youtube.com/watch?v=As7abwNhG7Y` | `CODIFIED` | `.agents/skills/shorts-playbook/references/repurposing_and_policies.md` |
| 4 | `https://www.youtube.com/watch?v=pNIYikmYsyw` | `CODIFIED` | `.agents/skills/shorts-playbook/references/repurposing_and_policies.md` |
| 5 | `https://www.youtube.com/watch?v=8cQidXgtGmU` | `CODIFIED` | `.agents/skills/shorts-playbook/references/repurposing_and_policies.md` |
| 6 | `https://www.youtube.com/watch?v=DehWFTu7yMo` | `CODIFIED` | `.agents/skills/shorts-playbook/references/repurposing_and_policies.md` |
| 7 | `https://www.youtube.com/watch?v=ryZt5pc2O5s` | `CODIFIED` | `.agents/skills/shorts-playbook/references/repurposing_and_policies.md` |
| 8 | `https://blog.youtube/inside-youtube/engaged-views-youtube-explained/` | `CODIFIED` | `.agents/skills/shorts-playbook/references/repurposing_and_policies.md` |
| 9 | `https://support.google.com/youtube/answer/11914225?hl=en&co=YOUTUBE._YTVideoType%3Dshorts` | `CODIFIED` | `.agents/skills/shorts-playbook/references/repurposing_and_policies.md` |
| 10 | `https://blog.youtube/creator-and-artist-stories/youtube-related-videos-traffic-guide/` | `CODIFIED` | `.agents/skills/shorts-playbook/references/repurposing_and_policies.md` |
| 11 | `https://support.google.com/youtube/answer/15424877?hl=en` | `CODIFIED` | `.agents/skills/shorts-playbook/references/repurposing_and_policies.md` |
| 12 | `https://support.google.com/youtube/answer/12843009?hl=en` | `CODIFIED` | `.agents/skills/shorts-playbook/references/repurposing_and_policies.md` |
