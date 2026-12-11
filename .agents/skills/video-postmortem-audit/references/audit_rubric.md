# Post-Mortem Video Audit Rubric (v2.0 — 10 Dimensions, 100 Points)

> Reference file for `.agents/skills/video-postmortem-audit/SKILL.md`.  
> **Target Audience & Format:** US Tier-1 adults (ages 20–45) watching ~9–10 min 16:9 faceless 2D stick-figure Money Psychology & Behavioral Finance explainers (plus companion 35–55s 9:16 YouTube Shorts, Instagram Reels, and Facebook Unified Reels).

---

## 1. Weighted Scoring Matrix (Long-Form 9–10 Min 16:9 Explainer)

| ID | Dimension | Weight | Core Diagnostic Question | Primary Failure Surface(s) |
| :-: | :--- | :---: | :--- | :--- |
| **D1** | **Audience Fit, Tier-1 Tone & Policy Safety** | **10** | Does a skeptical 20–45 US adult feel respected, understood, and intrigued — with zero condescension or "inauthentic template" vibes? | `00_channel_strategy_filter.md`, `01_writer_hook.md` |
| **D2** | **Packaging-to-Payoff Contract & `0:00–0:30` Hook** | **15** | Does `0:00–0:05` mirror Title+Thumbnail visually & verbally, deliver concrete Input Bias in `0:05–0:25`, hold cold viewers past `0:30`, and pay off the promise without premature spoiler? | `06_youtube_packager.md`, `01_writer_hook.md`, `03_visual_director.md` |
| **D3** | **Information Density & Zero-Repetition** | **12** | Does it deliver `>= 4` distinct verified studies/cases, introduce genuinely new substance every `90–120s`, and obey Say-It-Once (zero circular math/example replay)? | `01_writer_hook.md`, `02_critic_refiner.md`, `config/facts_bank.json` |
| **D4** | **Narrative Tension, Curiosity Loops & Emotional Arc** | **12** | Does every beat flow via `BUT / THEREFORE` with layered open loops, closed callbacks (Guillotine / Visual Hook), 80/20 front-loading, and clear emotional modulation? | `01_writer_hook.md`, `02_critic_refiner.md` |
| **D5** | **Visual Rhythm, Continuity, Cognitive Load & Mobile Legibility** | **15** | Zero `>= 4.0s` static holds, `1.5–2.5s` intro cuts, active poses, mobile-legible `motion/*.html` (`>= 40–60px`, dwell `>= 1s/13 chars`, low cognitive overload), 100% cast/pure-white-skin/nose continuity, zero AI artifacts or number mismatches? | `03_visual_director.md`, `04_continuity_auditor.md`, `08_scenes_csv_invariants.md`, `validate_build.py` |
| **D6** | **Audio Mix, TTS Prosody & SFX/BGM Pacing** | **12** | Is narration crisp, natural, mispronunciation-free, and non-monotonous, with zero dead air `> 0.35s`, clean `0:00–0:20` voice-first audio, properly ducked BGM (`-20 to -24 dB`), and tasteful synced SFX? | `03_visual_director.md`, `04_continuity_auditor.md`, `deadair.py`, External Render/TTS |
| **D7** | **Credibility, Real-World Evidence & Practical Utility** | **9** | Are claims anchored in real named research/company mechanics (not cartoon hypotheticals alone), mathematically verified, and paired with concrete friction-based systems + a DM-share trigger? | `01_writer_hook.md`, `02_critic_refiner.md`, `config/facts_bank.json` |
| **D8** | **Closed-Loop Root-Cause Traceability** | *(Meta-Gate)* | *(Mandatory 100% completeness gate on the Audit Report itself: every P0/P1 flaw MUST map to an exact `story_factory` file + preventive patch spec. Excluded from 100-pt viewer score to prevent paperwork inflation.)* | All Repo Files + `docs/video_audit_log.md` |
| **D9** | **Structural Transitions, Chapters & Binge-Outro** | **10** | Are all 6 block transitions smooth and earned, chapters accurate/compelling, final 20s End-Screen safe, and outro `<= 10s` (`<= 6s` binge bridge, zero farewell clichés, zero mid-roll subscribe)? | `01_writer_hook.md`, `06_youtube_packager.md`, `03_visual_director.md`, `validate_build.py` |
| **D10** | **Vertical-Clip Extractability & Multi-Platform Readiness** | **5** | Does the episode contain `>= 2–3` self-contained `35–55s` vertical turns (`[Fresh Opener -> Turn -> Hard Landing]`) whose core visuals survive the `9:16` Safe Box (`x: 65–888, y: 288–1248`)? | `01_writer_hook.md`, `shorts-repurposer/SKILL.md`, `shorts_clipper.py`, `social_pack_lint.py` |
| **TOTAL** | **Composite Video Quality Score** | **100** | **Pass Benchmark for Template Lock:** `>= 88 / 100` with **0 P0 flaws** | |

---

## 2. Detailed Behavioral Anchors & Measurable Criteria (D1–D10)

### D1 — Audience Fit, Tier-1 Tone & Policy Safety (10 pts)
- **9–10 (Elite):** Speaks peer-to-peer to financially stressed US adults (20–45); attacks hidden systems/brain biases (never insults the viewer); solves 1 of the 4 Stepping Stone problems cleanly; feels unmistakably original and human-authored (safe under YouTube's "Inauthentic Content" policy).
- **6–8 (Passable):** On-niche and clear, but has 1–2 textbook/generic phrasing beats or slightly juvenile analogies.
- **0–5 (Fail):** Condescending/preachy tone ("just stop buying lattes"), vague consensus advice, off-niche topic, or generic AI-slop phrasing ("In today's fast-paced world...").

### D2 — Packaging-to-Payoff Contract & `0:00–0:30` Hook (15 pts)
- `0:00–0:05`: Immediate Verbal Title Mirror + Visual Thumbnail Mirror (subject, key prop, palette/lighting) with zero greeting or `0:00` logo bumper.
- `0:03–0:15`: Explicit **Personal Why** (viewer's real wallet/time at stake) + 70/30 Curiosity Gap passing the `"How?/Why?"` test.
- `0:05–0:25`: Concrete **Input Bias Proof** (named dataset, real dollar scale, or specific experiment — zero vague `"studies show"`).
- `0:00–0:30`: Intro `<= 30s` (`<= 45s` complex investigation only), `>= 3` DOAC levers, Dread-to-Agency pivot before Quest 1, zero premature spoiler of the core answer before ~50–60% runtime.
- **Ending Contract Check:** Final twist/payoff fulfills and elevates `expectation_contract` from `00_packaging_lock.json`.
- **Mode B Benchmark:** Target `>= 65%` retention at `0:30` (losing `> 40%` in 0:00–0:30 flags a severe hook/packaging breach).

### D3 — Information Density & Zero-Repetition (12 pts)
- **4-Fact Minimum:** Contains `>= 4` distinct verified facts/experiments/company cases (1 primary mechanism + `>= 3` supporting studies/cases).
- **Novelty Cadence:** Every `90–120s` window introduces a genuinely new mechanism, experiment, or actionable rule.
- **Say-It-Once Law:** Opening example and dollar arithmetic are explained in **ONE** block only — zero re-explaining the same math or replaying Block 2's example in Block 4 or Block 5.
- **Tight Runtime Discipline:** ~9–10 min (`~1,250–1,450` words) with zero filler padding or restated summaries.

### D4 — Narrative Tension, Curiosity Loops & Emotional Arc (12 pts)
- **Causal Spine:** Strict `BUT / THEREFORE` progression (flag every flat `"and then / next / also"` listicle span).
- **Layered Open Loops:** Every closed sub-loop opens the next loop; any `Mid-Sentence Guillotine` or `Unexpected Visual Hook` is explicitly paid off later (unclosed callback = P0).
- **80/20 Front-Loading:** High kinetic and intellectual energy in `0:00–2:00` with an early tactical micro-payoff.
- **Emotional Arc Modulation:** Clear emotional shifts across the runtime (Friction/Dread → Self-Recognition → Surprise → "Aha!" → Agency → Reframing Twist); flag any `>= 120s` flat informational plateau.

### D5 — Visual Rhythm, Continuity, Cognitive Load & Mobile Legibility (15 pts)
- **Pacing & Cuts:** `0:00–0:20` visual change every `1.5–2.5s`; `0:20–2:00` max `2.5–3.5s` (40–50% of `motion/*.html` front-loaded); **ZERO static holds `>= 4.0s`** anywhere.
- **Show-Don't-Tell & Active Poses:** Visuals dramatize conflict/mechanism dynamically; zero passive standing/lecturing stick figures and zero visual-to-narration mismatches.
- **Cognitive Load & Mobile Legibility (1920x1080 on ~6.1" phone):** On-screen `motion/*.html` body text `>= 40–60 px` (titles `>= 60–90 px`), `<= 30 chars/line`, `<= 3` lines, dwell `>= 1s per 13 chars` (`>= 2.3s` per 30-char line), 1 clear focal datum per card (zero split-attention clash with narration), and bottom 15% (`y > 918`) free of vital labels.
- **100% Script-to-Screen Number Sync:** Every dollar figure, percentage, year, and step counter on screen matches spoken narration verbatim.
- **Continuity & Artifact Sweep (`ep06+`):** Locked cast anatomy/outfits consistent across cuts; **pure white round head and pure white skin** on 100% of named AND background humans (zero tan/peach/beige/brown drift); female = minimalist nose, male = zero nose; **zero** AI watermarks, split-screen leaks, garbled text, or deformed limbs.

### D6 — Audio Mix, TTS Prosody & SFX/BGM Pacing (12 pts)
- **TTS Intelligibility & Prosody:** Zero mispronunciations, cross-scene name drift, clipped syllables, decimal/comma glitches (`5.000`), or robotic flat-cadence stretches `>= 45s`.
- **Dead Air & Pacing:** Zero unintended gaps `> 0.35s` (verified via Layer A `scripts/deadair.py`); intentional `400ms` pauses used ONLY at chapter transitions and final punchline.
- **Audio Layering & Loudness:** Integrated loudness `-16 to -14 LUFS`, true peak `< -1.0 dBTP` (Layer A FFmpeg); `0:00–0:20` clean voice-first mix (zero BGM masking speech); post-`0:20` BGM ducked `-20 to -24 dB` with `0.2–0.5s` silence drops before twists; crisp, synced, non-spammy SFX.

### D7 — Credibility, Real-World Evidence & Practical Utility (9 pts)
- **Evidence Balance:** Real named studies/researchers/corporate pricing designs carry the proof (not endless hypothetical stickman skits).
- **Verifiable Math:** All compounding, annualization, and percentage claims calculate accurately in voice and on screen.
- **Actionable Systems:** Block 5 delivers 3 concrete, 5-minute environment/friction fixes applied to **fresh scenarios** (zero willpower platitudes).
- **Sharability Gate:** At least one crisp, screenshot-worthy or DM-shareable insight.

### D9 — Structural Transitions, Chapters & Binge-Outro Engineering (10 pts)
- **Seamless Block Transitions:** All 6 block seams bridge via narrative curiosity/causal pivot + sonic cue (zero clunky `"Now let's move on to point three"` resets).
- **Chapter Alignment:** Rendered narrative turns match `youtube_upload_pack.md` chapters within `+/- 5s`; chapter titles intrigue without spoiling the twist.
- **CTA Discipline:** ZERO subscribe/like/bell pitches in `0:00–0:30` or mid-roll body.
- **Retention-Safe Outro & End-Screen Safe Zones:** Total outro `<= 10s` (`<= 6s` utility/binge bridge + max 1 brief natural subscribe line); zero wrap-up clichés (`"in conclusion"`, `"to summarize"`, `"thanks for watching"`); zero trailing dead air; final 20s keep critical visuals/text clear of YouTube End Screen card zones.

### D10 — Vertical-Clip Extractability & Multi-Platform Readiness (5 pts)
- **Standalone Clip Yield:** At least `2–3` distinct `35–55s` spans exist with `[Fresh Opener -> BUT/THEREFORE Turn -> Hard Landing]` requiring zero prior episode context.
- **9:16 Safe-Box Survivability:** Core focal points and `motion/*.html` graphics in those spans survive the 2026 Universal Safe Box (`x: 65–888, y: 288–1248`) without clipping key numbers or faces.

---

## 3. Hard Score Caps & Severity Taxonomy (Anti-Inflation Engine)

Compute `raw_score = sum(D1..D7, D9..D10)`. Apply the **lowest triggered Hard Cap**: `final_score = min(raw_score, lowest_cap)`.

| Triggered Condition | Hard Cap | Severity | Mandatory Repo SLA |
| :--- | :---: | :---: | :--- |
| Missing `0:00–0:05` Verbal+Visual Title/Thumb Mirror, OR `0:00` logo/greeting bumper, OR intro/mid-roll subscribe pitch | **`<= 60`** | **P0** | Mandatory patch before next episode (`01_writer_hook.md` / `03_visual_director.md` / `validate_build.py`) |
| `< 4` distinct real studies/cases, OR opening example/math repeated across `> 1` block (Say-It-Once breach), OR `>= 120s` with zero new substance | **`<= 60`** | **P0** | Mandatory patch before next episode (`01_writer_hook.md` / `02_critic_refiner.md`) |
| Unclosed `Mid-Sentence Guillotine` or `Unexpected Visual Hook` callback, OR core answer spoiled before Scene 6 / 50% mark | **`<= 60`** | **P0** | Mandatory patch before next episode (`02_critic_refiner.md` / `04_continuity_auditor.md`) |
| Any human with non-white/tinted skin drift (`ep06+`), wrong cast identity, garbled AI text/watermark in static 16:9 scene, OR script-vs-screen number mismatch | **`<= 60`** | **P0** | Mandatory patch before next episode (`04_continuity_auditor.md` / `validate_build.py`) |
| Unintelligible TTS glitch, cross-scene character-name pronunciation drift, OR BGM drowning narration in `0:00–0:20` | **`<= 60`** | **P0** | Mandatory patch (`04_continuity_auditor.md` Post-TTS QA + External Render Audio Spec) |
| `>= 1` static hold `>= 4.0s`, OR `0:00–0:20` cut slower than `2.5s`, OR `motion/*.html` text illegible on mobile / dwell `< 1s per 13 chars` | **`<= 68`** | **P1** | High-priority patch within max-3 budget (`03_visual_director.md` / `08_scenes_csv_invariants.md` / `validate_build.py`) |
| Bloated outro `> 10s`, wrap-up cliché (`"in conclusion"`, `"thanks for watching"`), End-Screen zone collision, OR `>= 3` unintended dead-air splices `> 0.35s` | **`<= 70`** | **P1** | High-priority patch within max-3 budget (`01_writer_hook.md` / `06_youtube_packager.md` / External Render) |
| Flat emotional arc (`>= 120s` plateau), condescending tone line, willpower-only fix, OR `< 2` extractable `35–55s` vertical beats | **`<= 75`** | **P1** | High-priority patch within max-3 budget (`01_writer_hook.md` / `02_critic_refiner.md` / `shorts-repurposer`) |
| Minor visual polish, mild transition friction, subtle SFX level tweak, or single borderline phrasing beat | *No Cap* | **P2** | Log in `docs/video_audit_log.md`; **DO NOT patch repo until seen in `>= 2` episodes (Rule of Two)** |

---

## 4. Companion Shorts / Reels Fast-Audit Mode (`SHORTS_35_55S`, 100 Points)

When auditing a rendered `35–55s` vertical `.mp4` (YouTube Shorts, Instagram Reels, Facebook Unified Reels):

| Gate | Dimension | Weight | Pass Criteria |
| :-: | :--- | :---: | :--- |
| **S1** | Mute-First `0:00–0:03` Visual + Spoken Hook | **25** | Instant visual interrupt + `6–14` word spoken hook naming `you/your` + concrete number; zero dangling openers (`and/so/but/this`); target `< 30%` 3s skip rate |
| **S2** | Self-Contained Psychological Turn | **20** | Clear `BUT / THEREFORE` flip requiring zero long-form context |
| **S3** | Visual Pacing & 2026 Universal 9:16 Safe Box | **20** | Visual change every `1.5–2.5s`; ALL captions, charts, and faces strictly inside `x: 65–888, y: 288–1248`; zero platform watermarks; pure white skin + locked cast intact |
| **S4** | Audio Clarity & TTS Energy | **15** | `-14 LUFS`, punchy cadence, zero unintended dead air `> 0.25s`, clean SFX accents |
| **S5** | Hard Landing / Seamless Loop & Runtime | **10** | Ends on a punchy finished line (or seamless syntactic loop into frame 1), zero trailing dead air, strictly `35–55s` |
| **S6** | Organic Comment-to-Message / Funnel Fit | **10** | Natural curiosity trigger supporting `$0` Meta Business Suite native `"Comment to message"` / Pinned Comment CTA without spam |

- **Shorts Hard Caps:** `<= 60` (**P0**) for dangling opener, Safe Box clipping, watermark leak, tinted skin, TTS glitch, or runtime outside `35–55s`; `<= 70` (**P1**) for static hold `>= 3.0s` or weak landing.
- **Platform Retention Targets:** `70–80%+` APV on YouTube Shorts (`> 100%` on shorter seamless loops); `< 30%` 3s skip rate on IG/FB Reels.

---

## 5. Root-Cause-to-Repo Mapping Table (Closed-Loop Patch Matrix)

> **CI Headroom Guardrail (`.github/workflows/validate.yml`):** Every `.agents/rules/*.md` MUST remain strictly `< 16,000` bytes (`< 15,500` B safety target). Note tight headroom on `01_writer_hook.md` (~14.6 KB) and `03_visual_director.md` (~13.4 KB) — prefer `scripts/validate_build.py` code assertions or compress superseded prose when patching those files.

| Flaw Category Observed in Rendered `.mp4` | Dim & Default Sev | Failure Surface | Exact Target File(s) in `story_factory` | Preferred Patch Type | Concrete Preventive Mechanism |
| :--- | :---: | :---: | :--- | :---: | :--- |
| **Off-niche topic / weak Stepping Stone / generic AI angle** | D1 (P0/P1) | F1 | `.agents/rules/00_channel_strategy_filter.md`<br>`config/facts_bank.json` | `RULE` / `DATA` | Tighten Stepping Stone rejection gate or add primary-sourced counter-intuitive facts |
| **Condescending / shaming tone ("stop buying lattes")** | D1 (P1) | F3 / F4 | `.agents/rules/01_writer_hook.md`<br>`.agents/rules/02_critic_refiner.md` | `RULE` | Add explicit banned shaming patterns to Tone guardrail & Critic cap check |
| **Broken `0:00–0:05` Title/Thumb mirror or weak Input Bias** | D2 (P0) | F2 / F3 / F7 | `.agents/rules/06_youtube_packager.md`<br>`.agents/rules/01_writer_hook.md`<br>`scripts/validate_build.py` | `VALIDATOR_CODE` + `RULE` | Enforce keyword/prop overlap check between `00_packaging_lock.json` and Scene 1 narration/prompt |
| **Intro `> 30s`, `0:00` logo bumper, or intro/mid-roll subscribe CTA** | D2 / D9 (P0) | F3 / F7 | `scripts/validate_build.py`<br>`.agents/rules/01_writer_hook.md` | `VALIDATOR_CODE` | Expand CTA/bumper regex & intro duration estimator in `validate_build.py --strict-intro` |
| **Repetition bloat (Say-It-Once breach) or `< 4` real studies/cases** | D3 (P0) | F3 / F4 / F7 | `.agents/rules/01_writer_hook.md`<br>`.agents/rules/02_critic_refiner.md`<br>`scripts/validate_build.py` | `RULE` + `VALIDATOR_CODE` | Require `fact_sources` / `block_novelty_map` in `critique.json`; add repeated-number/ngram detector in validator |
| **Flat emotional arc (`>= 120s` plateau) or `"and then"` listicle flow** | D4 (P1) | F3 / F4 | `.agents/rules/01_writer_hook.md`<br>`.agents/rules/02_critic_refiner.md` | `RULE` | Require emotional-beat shifts across all 6 blocks in Critic's Step 5 pass |
| **Unclosed Guillotine / Visual Hook callback or premature spoiler** | D4 (P0) | F4 / F7 | `.agents/rules/02_critic_refiner.md`<br>`scripts/validate_build.py` | `VALIDATOR_CODE` | Validate `pending_visual_callback` / `guillotine_open_loop` closure scene indices in `03_story_bible.json` |
| **Static hold `>= 4.0s` or slow `0:00–0:20` cuts (`> 2.5s`)** | D5 (P1) | F5 / F7 | `.agents/rules/03_visual_director.md`<br>`.agents/rules/08_scenes_csv_invariants.md`<br>`scripts/validate_build.py` | `VALIDATOR_CODE` | Tighten duration estimator (`words / rate + pause_ms`) in `validate_build.py` to flag `>= 3.6s` safety buffer |
| **Passive lecturing stickmen or visual-to-narration mismatch** | D5 (P1) | F5 / F6 | `.agents/rules/03_visual_director.md`<br>`.agents/rules/04_continuity_auditor.md` | `RULE` | Require active-verb poses and mute-autoplay narration-to-visual alignment verification |
| **Illegible `motion/*.html` mobile fonts (`< 40px`), clutter, or dwell `< 1s/13 chars`** | D5 (P1) | F5 / F7 | `.agents/rules/03_visual_director.md`<br>`scripts/validate_build.py` | `VALIDATOR_CODE` | Add static HTML/SVG check in `validate_build.py` flagging `font-size < 40` (non-badge), dense chars per scene duration, or labels in `y > 918` |
| **Tinted skin drift, missing `@CHAR_REF_BG`, wrong nose, cast drift, or AI text/watermarks** | D5 (P0) | F5 / F6 / F7 | `.agents/rules/04_continuity_auditor.md`<br>`scripts/validate_build.py`<br>`docs/character_reference_sheets.md` | `RULE` + `VALIDATOR_CODE` | Strengthen `04_continuity_auditor.md` Part 2(c) sweep + verify `@CHAR_REF_BG` & pure-white-skin tokens in `validate_build.py` |
| **Script-to-screen number/label mismatch** | D5 (P0) | F6 / F7 | `scripts/validate_build.py`<br>`.agents/rules/04_continuity_auditor.md` | `VALIDATOR_CODE` | Cross-parse numeric literals in `04_scenes.csv` vs. `motion/motion_NNN.html` inside `validate_build.py` |
| **TTS mispronunciation, name drift, or decimal corruption (`5.000`)** | D6 (P0) | F5 / F6 / F7 | `.agents/rules/03_visual_director.md`<br>`.agents/rules/04_continuity_auditor.md`<br>`scripts/validate_build.py` | `VALIDATOR_CODE` + `RULE` | Add phonetic lexicon / decimal-dot check in `validate_build.py` + enforce line-level TTS regen in Step 7 |
| **LUFS off-target, BGM drowning `0:00–0:20`, clipping SFX, or dead air `> 0.35s`** | D6 (P0/P1) | F8 | *External Kaggle/FFmpeg Render Script*<br>`.agents/rules/03_visual_director.md`<br>`scripts/deadair.py` | `EXTERNAL_RENDER` | Lock FFmpeg `loudnorm=I=-15:TP=-1.5:LRA=7`, hard-mute BGM `0–20s`, duck `-22 dB` post-`0:20`, auto-trim silences `> 0.35s` except `pause_ms=400` |
| **Weak practical fixes (willpower fluff) or missing DM-share trigger** | D7 (P1) | F2 / F3 | `.agents/rules/01_writer_hook.md`<br>`.agents/rules/06_youtube_packager.md` | `RULE` | Require every Block 5 fix to pass the "5-Minute Environment Change Test" (zero willpower required) |
| **Clunky transitions, chapter drift (`> 5s`), bloated outro (`> 10s`), End-Screen collision** | D9 (P1) | F2 / F3 / F7 | `.agents/rules/06_youtube_packager.md`<br>`.agents/rules/01_writer_hook.md`<br>`scripts/validate_build.py` | `VALIDATOR_CODE` + `RULE` | Recalibrate `[Est.]` chapter WPM from rendered audio; check final 20s `motion/*.html` against YouTube End-Screen safe boxes |
| **`< 2` standalone `35–55s` vertical beats or 9:16 Safe Box clipping** | D10 / S3 (P1/P0) | F3 / F8 | `.agents/rules/01_writer_hook.md`<br>`.agents/skills/shorts-repurposer/SKILL.md`<br>`scripts/social_pack_lint.py` | `SKILL` + `VALIDATOR_CODE` | Enforce pre-planned 3 vertical beat markers and validate `x: 65–888, y: 288–1248` via `social_pack_lint.py` |
