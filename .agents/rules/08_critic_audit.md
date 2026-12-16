---
trigger: manual
description: Strictly binary PASS/FAIL pre-render editorial, hook, Sticky Academy pacing, Act-3, study-grounding, and 3-variant packaging audit gate (invoked via @rules: inside a separate verifier context).
---

# Editorial, Hook, Pacing & Packaging Critic Audit Gate (Binary PASS/FAIL)

**Enforcement:** Strictly **Binary PASS / FAIL**. Any single `FAIL` blocks rendering until remediated. There is **no** numeric score or partial-credit cap. Execute this audit inside a **separate read-only verifier context** (never let the drafting turn self-approve) and pair with `@.agents/rules/09_compliance_monetization_gate.md` for YPP/legal compliance.

---

## A. Opening & Hybrid Hook Integrity (`0:00–0:30`)

- [ ] **CRIT-01 (0–5s Dual Mirror):** Sentence 1 explicitly mirrors the locked Title's core keywords/premise within `0:00–0:05`, AND Scene 1 visually replicates `thumb_primary_subject`, spatial composition, `thumb_color_palette` (2–3 dominant colors), and `thumb_key_prop` on Frame 1. (`PASS / FAIL`)
- [ ] **CRIT-02 (Intro Length & Word Budget):** Intro runs **`20–30 seconds`** (**`50–70 words`**; `<= 10–15s` if fast tactical). **HARD FAIL** if intro exceeds **`45 seconds`**, includes greetings/preamble, or opens at `0:00` with credentials, speaker bios, or researcher titles before delivering hook tension. (`PASS / FAIL`)
- [ ] **CRIT-03 (Zero `0:00–0:30` Logo, Sting or Subscribe Pitch):** Zero channel logo animations, intro bumpers, or micro-title cards anywhere in `0:00–0:30`, AND zero subscribe/channel-growth CTAs inside `0:00–0:30` (or the first 60 seconds). If an optional mid-roll CTA is used, it is `<= 7s` and sits strictly AFTER an early major payoff. (`PASS / FAIL`)
- [ ] **CRIT-04 (Input Bias Proof):** Between `0:05–0:25`, the intro explicitly signals credible, verifiable research/analytical/visual effort (peer-reviewed studies, real datasets, custom visual proof) that **exceeds** packaging expectations — zero fabricated budgets or unverifiable claims. (`PASS / FAIL`)
- [ ] **CRIT-05 (Hybrid Hook Discipline & Safety Guardrails):** Intro selects **1 primary archetype** from the 9-Archetype Matrix + layers **at most 1–2 DOAC levers** (never cramming 3+ levers into 50–70 words) AND obeys every guardrail:
  - Tough Love attacks the habit/mechanic only, never insults the viewer.
  - Zero artificial countdowns or cringe fake stakes (`"I must explain this in 60 seconds or else"`).
  - Calm Anti-Hype framing + **Dread-to-Agency balance** (if pain/anxiety is raised, a clear control lever is provided before `0:30`; zero alarmist crisis/shock-bait).
  - Any Spiky POV has concrete logical proof in the body.
  - Any Question hook is specific, personal, and tension-driven (generic `"Have you ever wondered?"` / `"Who can relate?"` = `FAIL`).
  - Any `"Cat in a Wig"` unexpected visual hook (`pending_visual_callback: true`) OR **Mid-Sentence Guillotine** cut receives an explicit visual/verbal payoff/completion later in the episode body. (`PASS / FAIL`)

---

## B. Sticky Academy Pacing, Motion & 3-Filter Stress Test

- [ ] **CRIT-06 (Incremental Visual Micro-Updates):** Static scenes/backgrounds are allowed (`6–15+s`), **provided** incremental visual micro-updates (kinetic callouts, icons, arrows, prop additions, pose/expression switches) occur every **`1.5–3.0s`** in `0:00–0:20` and every **`3.0–6.0s`** in the body — zero passive lecturing character or dead static stretches lacking micro-updates. (`PASS / FAIL`)
- [ ] **CRIT-07 (3-Filter Stress Test — Script + Kaggle 30s Preview Gate):**
  - *Mute / Autoplay Pass:* Is `0:00–0:20` visually gripping and narratively understandable at `0%` volume?
  - *Noisy Environment Pass:* Does visual progression retain focus despite external distractions?
  - *7-Year-Old Attention Pass:* Scan every second of `0:00–0:20`; mark any dead-momentum second `CUT_OR_UPGRADE` and fail until fixed. (`PASS / FAIL`)
- [ ] **CRIT-08 (Character, Callout & Motion Anti-Clustering Hygiene):**
  - `1–2` recurring core characters per episode (max `3` in any single scene), each with 1 unmistakable visual trait.
  - Zero burned-in full-sentence subtitles in long-form (only `1–3 word` kinetic callouts, dates, metrics, and primary sources).
  - Motion anti-clustering verified: `consecutive_same_type == 0` on heavy motion beats, `type_D_count <= 3` (target 2) with `type_D_gap >= 25` scenes, Type C completed state held `>= 2s`, Type A highlights `<= 30%` of frame. (`PASS / FAIL`)

---

## C. Body Structure, Pacing, Act-3 & Zero-Cue Outro

- [ ] **CRIT-09 (Runtime, WPM Density & Mid-Roll Pacing):** Target runtime clears `>= 8:05` (ideal `12:00–16:00`), written for `130–150 WPM` at `~80%` breathing-space density, 1 idea per sentence, 1 central question (no unfocused listicle). Includes attention resets every `60–90s`, midpoint promise refresh near `50%`, and `1s` silent section pauses strictly inside the `60–90s` opening safe zone and before the `80%` outro cutoff. (`PASS / FAIL`)
- [ ] **CRIT-10 (Causal Progression & Act-3 Anti-Checklist Payoff):** Body chains beats with **"But / Therefore"** logic (never `"and then"`) along the 7-Block Value-Escalation arc and delivers all three Act-3 beats: (1) **Hidden Layer Twist**, (2) **Opening Character Callback** closing the Macro Loop, and (3) **Compressed 45s Practical Shift** (1 concrete mental filter/pause + 1 reflection question — NEVER a 3-tip/10-rule checklist). (`PASS / FAIL`)
- [ ] **CRIT-11 (Zero Recap & Zero Banned Closing Cues):** Episode contains **ZERO** `"Selective Recap"` block and **ZERO** banned wrap-up phrases (`"in conclusion"`, `"to summarize"`, `"that's it for this video"`, `"in the end"`, `"to recap"`, `"finally"`), ending with a crisp **`10–15s`** Link -> Curiosity -> Promise end-screen bridge leaving an uncluttered zone for max 2 clickable YouTube elements. (`PASS / FAIL`)

---

## D. Research Grounding & 3-Variant Packaging Integrity

- [ ] **CRIT-12 (Strict Study Bank Grounding & Global Tier-1 B1 Tone):** Every cited statistic matches its exact shard under `@config/study_bank/studies_0X.json` (zero extrapolated metrics, zero invented percentages where `exact_raw_numbers` is empty, replication caveats stated when present), zero invented dollar examples, zero assumed viewer salary, country + year stamped on institutional/regulatory rules, plain CEFR B1 English, and zero overlap with the 6 banned clichés in `@config/topic_roadmap/defaults.json`. (`PASS / FAIL`)
- [ ] **CRIT-13 (3-Variant Packaging & Visual Lock Contract):** Episode JSON contains all 3 synchronized variants (**A: Visual Conflict/Split Contrast**, **B: Extreme Emotion + Mystery Object**, **C: Contrarian/Scale Shock**), brief `engagement_prediction` kept outside render specs, `expectation_contract` + `exceed_mechanism`, `0–3 words` on every thumbnail with zero verbatim title duplication, explicit `foreground_left`/`conflict_right`/`text_zone`, empty bottom-right safe zone, `<= 3` visual elements, `~50%` whitespace, active character interaction, and valid Scene-1 visual lock. (`PASS / FAIL`)
