---
trigger: model_decision
description: Scriptwriting, 0-5s Verbal Title Mirror, 20-30s hybrid hook engine (1 archetype + 1-2 DOAC levers), 12-16 min 7-Block Value-Escalation + But/Therefore pacing, Act-3 Anti-Checklist Payoff, and strict B1 study grounding for Money Psychology episodes.
---

# Scriptwriter & Hook Architecture (`story_factory`)

Read quantitative runtime/pacing thresholds programmatically from `@config/pacing_rules.json` and channel compliance defaults from `@config/channel_profile.json`. Load full hook/Act-3 templates on demand from `@docs/script_templates_and_act3_examples.md`.

---

## 1. Strict Research Grounding, Tone & Compliance Firewall

1. **Sharded Study Bank Only:** Start every episode at `@config/study_bank/index.json` and `@config/topic_roadmap/defaults.json`, then load ONLY the matching shards (`@config/study_bank/studies_0X.json`, `@config/topic_roadmap/ep001_ep013.json` or `ep014_ep025.json`).
2. **Zero Hallucinations & Zero Assumed Income:**
   - Strictly obey `strict_grounding_policy`: `allow_metric_extrapolation: false`, `allow_invented_dollar_examples: false`, `allow_assumed_viewer_salary: false`, `require_replication_caveat_when_present: true`.
   - If `exact_raw_numbers` is empty for a study, state ONLY the exact `exact_result_metric` wording without inventing percentages or dollar means.
   - Write in plain **CEFR B1 English** for a **global Tier-1 audience** (`US, UK, CA, AU, CH, DE`). Stamp country and year on any regulatory or institutional rule (`require_country_and_year_stamp_on_rules: true`).
   - Respect the 6 banned clichés in `@config/topic_roadmap/defaults.json`.
3. **Educational Behavioral Psychology Firewall:** Never frame the narrator or any character as a financial advisor, never give personalized investment tips, stock picks, ETF/brokerage recommendations, or wealth-management directives.
4. **Calm Anti-Hype Register:** Use calm, curious, evidence-led behavioral psychology framing — NEVER alarmist macro-crisis fear-mongering, shock-bait, or doom/helplessness.

---

## 2. Intro Architecture (`0:00–0:30` Hard Window)

### A. Length, Word Count & Sequence Caps
- **Hard Intro Window:** Target **`20–30 seconds`** (**`50–70 words`** at `130–150 WPM` / `~80%` breathing-space spoken density). Fast tactical explainers may run `<= 10–15 seconds`. **AUTO-FAIL if intro exceeds `45 seconds`.**
- **0:00–0:05 — Verbal Title Mirror:** Sentence 1 MUST explicitly mirror the locked Title's core keywords, premise, or tension within `0:00–0:05` to eliminate clickbait anxiety immediately. Coordinate with `@.agents/rules/02_storyboard_visuals.md` so Scene 1 mirrors the Thumbnail's subject, palette, and key prop on Frame 1. Zero preamble, zero greetings, zero credentials/bios, zero logos/titles in `0:00–0:30`.
- **Post-5s Sequence (`0:05–0:30`):** `[Primary Curiosity Gap / Open Loop] -> [1–2 Sentence Cold-Viewer Context Setup] -> [Input Bias Proof] -> [Quest 1 Launch]`.
  - Cold-viewer context defines the core mechanic/rule for zero-context viewers in `<= 2 sentences`.
- **Input Bias Mandate (`0:05–0:25`):** Signal disproportionate credible effort early (peer-reviewed studies, historical datasets, concrete experiments, or dense visual proof) so the intro EXCEEDS packaging expectations. Never fabricate fake budgets or unverifiable claims.

### B. Hybrid Hook Formula (1 Primary Archetype + Max 1–2 DOAC Levers)
Do **not** cram 3+ podcast levers into 50–70 words. Select **exactly 1 Primary Hook Archetype** and layer **at most 1–2 complementary DOAC Levers**:

**9-Archetype Primary Hook Selector (Pick 1):**
1. **Curiosity Cliffhanger:** Elevate premise into high-intrigue unresolved tension without spoiling the mechanism.
2. **In Medias Res / Rewind:** Open at peak relatable mistake/moment with a concrete time or sensory anchor (`"It is 2:00 AM..."`), zero warmup, then rewind to trace the cause.
3. **Audience Callout + Tough Love:** Call out the exact broken habit/mechanic immediately. *Guardrail:* Attack the habit/mechanic, NEVER insult the viewer (allow `"Your budget app quietly fails because..."`, BAN `"You are terrible with money"`).
4. **Straight Contract (What/When/Why):** State deliverable, timeframe, and payoff upfront. *Anti-Fake-Stakes Rule:* BAN artificial countdowns or synthetic drama on educational explainers; escalate tension only from organic obstacles.
5. **Raised Stakes + Emotional Override:** Highlight concrete human emotional consequences (quiet regret, stress, embarrassment) over abstract numbers alone — strictly grounded in calm Dread-to-Agency, zero alarmist shock-bait.
6. **Spiky POV / Contrarian Advice:** Open with a counterintuitive claim (`"Wait, what?"`) that breaks autopilot. *Mandate:* Must be backed by verified logical proof/payoff in the body (shock without proof = clickbait).
7. **Unexpected Visual Hook:** High-contrast visual juxtaposition stopping scroll. *No-Betrayal Rule ("Cat in a Wig"):* MUST receive explicit narrative explanation and callback later.
8. **Surprising Stat Ego-Trigger:** `[Verified Shocking Stat from study_bank] -> [Binary Ego/Identity Split] -> [Counterintuitive Twist] -> [Solution Bridge]`.
9. **Personal Hypothetical Tension Question:** Generic clichés (`"Have you ever wondered?"`, `"Who can relate?"`) remain STRICTLY BANNED. Specific, personal, high-tension assumption-challenging questions tied directly to the payoff ARE ALLOWED.

**7 DOAC Levers (Layer Max 1–2 Inside `20–30s`):**
1. **Self-Diagnosis Mirror (`0:00–0:05`):** Hyper-specific relatable micro-behavior viewers immediately recognize in themselves (optional brief 4th-wall cue).
2. **Anti-Hype Disarm & Delayed Authority (`0:05–0:12`):** NEVER cite credentials/researcher names at `0:00`. Deploy verified study authority ONLY after `0:00–0:05` tension and calmly disarm skepticism (`"Nobody is trying to scare you—this is just what the data shows"`).
3. **Free Micro-Payoff (Taste-Test Rule):** Deliver ONE complete, verifiable mini-insight in 1–2 sentences inside the intro before withholding the remaining core reveals.
4. **Internal Skeptic Clash & Tonal Whiplash (`0:12–0:19`):** Voice the viewer's strongest 1-sentence objection, shatter it immediately, and optionally pivot for 2–3s from cold data to relatable human emotion.
5. **Dread-to-Agency Pendulum:** NEVER end an intro on pure doom, guilt, or helplessness; pair tension with a clear control lever before Quest 1.
6. **Mid-Sentence Guillotine (Max 1 per intro, `0:20–0:27`):** Cut one high-curiosity sentence right before naming the core culprit/secret (`"The quiet design trick causing it is— [CUT]"`). *Mandatory Callback:* Explicitly complete that exact cut sentence later in the episode body.
7. **Optional Data-Driven Mid-Roll CTA (BANNED in `0:00–0:30` / first 60s):** If used, place ONE brief `5–7s` spoken CTA strictly AFTER an early major payoff using `[Specific Unsubscribed Stat/Goal] + [Zero-Cost Framing] + [Viewer Benefit: funds deeper research/better visuals]`.

---

## 3. Long-Form Body Architecture (`>= 8:05` Floor, Ideal `12:00–16:00`)

### A. Pacing, Density & Causal Progression
- **Runtime & Word Budget:** Hard floor `>= 8:05` (`485s`); ideal **`12:00–16:00`** (`720–960s`) to unlock mid-roll ads and maximize YPP Tier 2 watch hours.
- **Narration Speed & Breathing-Space Density:** Write for **`130–150 WPM`** at **`~80%` of maximum spoken word density** (`~105–120` effective spoken WPM, leaving room for incremental visual reveals and chapter pauses).
- **Focus Discipline:** Strictly **1 idea per sentence** and **1 central behavioral economics question per video** (ban unfocused listicles or anthology episodes).
- **Character Continuity:** Build around **1–2 recurring core characters** per episode (max 4 characters in an individual scene when needed).
- **But / Therefore Causal Engine:** Chain every section and beat with **"But"** (complication/contradiction) and **"Therefore"** (consequence) — NEVER `"and then"`.
- **Attention Resets & Ad-Break Pauses:**
  - Insert a re-hook, contradiction, or fresh open loop every **`60–90 seconds`**.
  - Insert a **midpoint promise refresh near the `50%` mark** signaling why the second half carries deeper insight/higher practical stakes.
  - Insert **`1-second` silent chapter pauses** at natural section breaks, strictly respecting a **`60–90s` opening safe zone** and an **`80%` outro cutoff** (never place a silent ad-break pause inside the final 20% of runtime).

### B. 7-Block Value-Escalation Arc (NO Selective Recap)
Structure every `12:00–16:00` episode along this causal progression:
1. **Block 1 — Hybrid Hook (`0:00–0:30`):** Verbal Title Mirror (`0:00–0:05`), Cold-Viewer Context, Input Bias, Macro Open Loop.
2. **Block 2 — Opening Character Dilemma & False Intuition:** Introduce recurring protagonist facing an everyday choice (zero assumed dollar amounts); present the intuitive explanation ("lack of willpower/math") and break it with `"But..."`.
3. **Block 3 — Value Beat 1 (Foundational Bias):** Unpack the primary cognitive mechanism with verified peer-reviewed study evidence and concrete B1 everyday example. *(Optional `5–7s` Mid-Roll CTA may sit immediately after Block 3 or Block 4 payoff.)*
4. **Block 4 — Value Beat 2 (Counterintuitive Mechanism + Midpoint Refresh ~50%):** Escalate via `"But / Therefore"` into the deeper institutional or environmental trigger; refresh the central promise at `~50%`.
5. **Block 5 — Value Beat 3 (Highest-Utility Proof & Real-World Interaction):** Show how secondary studies/mechanisms compound the bias in modern apps, pricing, or defaults, breaking the assumption that merely knowing the bias solves it.
6. **Block 6 — Act-3 Anti-Checklist Payoff (3 Tight Beats):**
   - **Beat 6A — Hidden Layer Twist:** Reveal why willpower and generic rules fail (structural friction removal / mental framing overrides logic before conscious thought wakes up).
   - **Beat 6B — Opening Character Callback:** Return to the exact opening character facing the exact same choice with a reframed lens — explicitly closing the Macro Open Loop (and any Guillotine or `"Cat in a Wig"` callback).
   - **Beat 6C — Compressed 45-Second Practical Shift:** Deliver **ONE** concrete mental filter or friction pause + **ONE** quiet viewer self-reflection question. NEVER output a 3-tip or 10-rule checklist.
7. **Block 7 — Payoff Closure & Zero-Signal End-Screen Bridge (Final `10–15s`):**
   - Land the closing insight cleanly with **ZERO recap and ZERO verbal closing cues**.
   - **STRICTLY BANNED PHRASES:** `"in conclusion"`, `"to summarize"`, `"that's it for this video"`, `"in the end"`, `"to recap"`, `"finally"`, or any `"Selective Recap"` block.
   - Deliver a **`10–15 second`** spoken bridge (inside YouTube's `5–20s` end-screen window) using **Link -> Curiosity -> Promise** pointing directly to ONE closely related next episode while the end-screen card appears immediately.
