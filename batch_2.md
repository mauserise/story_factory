# BATCH 2 — FULL UNCOMPRESSED FILES

## File 1/4: `.agents/rules/01_writer_hook.md`

```markdown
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
- **Character Continuity:** Build around **1–2 recurring core characters** per episode (max 3 characters in an individual scene when needed).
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
```

---

## File 2/4: `.agents/rules/02_storyboard_visuals.md`

```markdown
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
| **Type D: Selective Full-Screen 2-Column Comparison Cards** | ~10% | Headless Playwright HTML/CSS 2-column card generator | Hard cap **`<= 3` per episode** (target 2); min **`>= 25` scenes** apart; **0 back-to-back clustering** | **Use:** Major structural pivots (Intuition vs. Mechanism; Act-3 Character Before vs. After). **Avoid:** Consecutive stat slides or walls of text. |

- **End-Screen Safe Zone (Final `10–15s`):** Reserve a clean, uncluttered layout zone during the Link–Curiosity–Promise bridge for at most **2 clickable YouTube elements** (1 matched video + 1 subscribe button).

---

## 6. Optional Vertical Shorts Module (`scripts/render_vertical.py`)

- Primary strategic focus is strictly long-form 16:9 (`>= 8:05`, ideal `12:00–16:00`) for YPP watch hours.
- When optional Shorts extraction is explicitly invoked via `scripts/render_vertical.py`: extract a self-contained `30–45 second` paradox or sourced study metric from the parent long-form episode and **recompose characters and props natively for 9:16 vertical framing — NEVER blind-crop 16:9 to 9:16**.
```

---

## File 3/4: `.agents/rules/03_audio_tts_mastering.md`

```markdown
---
trigger: glob
globs: "scripts/tts/**, scripts/render/ffmpeg*, config/voice_profile.json"
description: Chatterbox 500M & Multilingual TTSAdapter contract, strict Resemble PerTh watermark preservation, zero transition/pop/thud SFX, optional very-low sidechain-ducked BGM, 2-pass -14 LUFS EBU R128 mastering, and external soft subtitles.
---

# Audio, Chatterbox TTS & Loudness Mastering Rules

Read all engine identifiers, loudness targets, ducking levels, and subtitle settings from `@config/voice_profile.json` via `ChannelConfig`.

---

## 1. Production TTS Contract (`Chatterbox 500M` & `Chatterbox Multilingual`)

1. **Abstract Interface (`scripts/tts/base.py`):** Every synthesis backend MUST implement `TTSAdapter` returning `(wav_path, word_timestamps)`. Do **not** couple render scripts directly to a single TTS library.
2. **Production Voice Engine (`scripts/tts/chatterbox_adapter.py`):**
   - Primary English production TTS: MIT-licensed **Chatterbox 500M** using an original/generic non-cloned voice profile.
   - Custom Multi-Language Audio (MLA) upgrades (Rollout Waves 1–3): **Chatterbox Multilingual** (verify license terms prior to commercial rollout).
   - **Hard Voice-Clone Firewall (`GATE-07`):** NEVER clone a real person's voice or imitate a real third-party speaker (triggers mandatory YouTube `AI use = Yes`, violates Sept 23, 2026 Likeness Detection, and breaches Sensitive-Topic Persona rules).
   - **Prosody Modulation:** Modulate TTS emotional intensity and pacing across narrative beats so narration never sounds flat or robotic.
   - **Worker Thread Safety:** Pin `num_threads=1` per CPU/ONNX worker process where applicable to prevent ~45% CPU oversubscription throughput drops.
3. **CI Smoke Stub:** In GitHub Actions 10s smoke tests (`episodes/_fixtures/smoke_ep000`), use a deterministic lightweight `TTSAdapter` CI audio stub rather than Kokoro-82M or Piper production voices.

---

## 2. Resemble PerTh Audio Watermark Preservation (Hard Rule — `GATE-09`)

- MIT-licensed Chatterbox 500M embeds **Resemble PerTh** neural audio watermarks by default. PerTh withstands standard editing, filtering, downsampling, MP3/AAC compression, and 2-pass `-14 LUFS` FFmpeg mastering; YouTube's `verify-ai` does not read PerTh.
- **NEVER run watermark-stripping passes** on Chatterbox audio. Stripping yields zero YouTube monetization advantage while breaking EU AI Act Article 50(2) upstream provenance alignment.

---

## 3. Clean Vocal Clarity for Auto-Dubbing (Zero Transition/Pop/Thud SFX)

1. **SFX Disabled:** **DISABLE transition SFX, chapter stings, and dense pop/thud/stamp micro-SFX completely** (including on Guillotine visual cuts). Keep the narration bed clean so Chatterbox prosody and YouTube Native Auto-Dubbing / Expressive Speech transcription achieve maximum vocal clarity.
2. **Optional Very-Low Ducked BGM Only:** Background music is **optional** (`default: off` or `very_low_ducked`). If used:
   - Source MUST be 100% original, MIT/public-domain, or cleared royalty-free with **ZERO Content ID risk** (any active Content ID claim disqualifies or stalls YouTube Auto-Dubbing eligibility for days even after release).
   - Apply strict **sidechain ducking** at very low volume under voiceover so vocal isolation is never degraded.
3. **Audio-First Pipeline Order:** Generate and lock the mastered narration WAV + exact `word_timestamps` FIRST, then align visual beats (a fraction of a second ahead of speech) and external subtitles.

---

## 4. Two-Pass FFmpeg EBU R128 Mastering & External Soft Subtitles

- **Loudness Standard (`GATE-04`):** Master every English and custom MLA audio track via **2-pass FFmpeg EBU R128 `loudnorm`**:
  - Integrated loudness target: **`-14 LUFS`**
  - True peak ceiling: **`TP <= -1.5 dBTP`**
- **Long-Form Muxing (`scripts/render/ffmpeg_muxer.py`):** Mux 16:9 long-form MP4 cleanly with mastered audio (`-movflags +faststart`), zero burned-in full subtitles.
- **External Soft Subtitles (`MLA-05`):** Export clean, timestamp-aligned `.srt` / `.vtt` subtitle files matching each approved language track for upload in YouTube Studio (never rely solely on unverified ASR).
```

---

## File 4/4: `.agents/rules/06_youtube_packager.md`

```markdown
---
trigger: model_decision
description: TNT 90% Click Confidence Gate, calm educational title archetypes, 3-Variant synchronized programmatic thumbnail contract (A/B/C), spatial composition invariants, single-variable revision protocol, and Python Pillow/OpenCV $0 post-polish.
---

# YouTube Packaging & Programmatic 2D Thumbnail Contract

Read typography, spatial zone, contrast, and safe-zone defaults from `@config/visual_style.json`. Every packaging manifest lives inside unified episode JSON and is validated deterministically by `scripts/validate_build.py`.

---

## 1. TNT 90% Click Confidence Gate & Scene-1 Visual Handoff

1. **90% Click Confidence Gate:** Do **NOT** release an episode package to `@.agents/rules/01_writer_hook.md` until the Title + Thumbnail achieve high confidence of earning cold clicks **without** clickbait mismatch.
2. **Expectation Contract:** Explicitly define both fields in the episode manifest:
   - `expectation_contract`: Exact premise/tension the viewer expects confirmed in `0:00–0:05`.
   - `exceed_mechanism`: Exact Input Bias proof (`0:05–0:25`) that surpasses packaging expectations.
3. **Thumbnail-to-Scene-1 Visual Lock:** Export a structured visual lock from the primary approved Thumbnail for `@.agents/rules/02_storyboard_visuals.md`:
   - `thumb_primary_subject`: Exact central object/character action.
   - `thumb_color_palette`: 2–3 dominant colors (e.g., slate blue, bone white, charcoal black).
   - `thumb_key_prop`: Signature visual element that MUST appear on Frame 1 (`0:00–0:05`).

---

## 2. Calm Educational Title Archetypes (B1 Curiosity Packaging)

Select from evidence-led, non-alarmist behavioral economics archetypes (keep localized `{lang}` titles `<= 70 characters` for clean mobile display):
1. **ELI5 / Concrete Metaphor Simplifier:** `[Complex Force] Explained Like You're 5` / `[Everyday Money Trap] Explained with [Simple Object]`.
2. **Hidden Behavioral Incentives (Calm Framing):** Exposes institutional pricing, billing, or design asymmetry neutrally without fear-mongering.
3. **Time-Boxed Mastery & Concrete Ratios:** Exact study multipliers or ratios (`Why One Expired Bank Card Kills 4× More Subscriptions Than Willpower`).
4. **Contrarian Everyday Paradox:** Challenges an intuitive money habit (`Why "50% More Free" Tricks Your Brain Better Than "35% Off"`).

- **BANNED Title Framing:** Alarmist macro-crisis / collapse panic, deceptive shock-bait, staged distress, or personalized financial-advice promises (`"Buy This Now"`, `"How to Get Rich"`).

---

## 3. Unified 3-Variant Synchronized Packaging System (Mandatory)

Never generate a single blind option. Every packaging run MUST output **3 synchronized Title + Thumbnail concepts** plus a brief **Engagement Prediction** ranking which variant should win CTR and why (store `engagement_prediction` strictly outside render/asset specs):

- **Variant A — Visual Conflict / Split Contrast:** Direct visual opposition (e.g., illusion vs. reality, before vs. after, 6 jars vs. 24 jars).
- **Variant B — Extreme Emotion + Single Mystery Object:** Strong character posture/reaction actively interacting with ONE focal intrigue prop.
- **Variant C — Contrarian / Scale Shock:** Unexpected visual scale, ratio, or counterintuitive action (e.g., tiny "Minimum Due" box weighing down an iron anchor).

Upload all 3 polished variants to **YouTube Studio Test & Compare** (evaluated on Watch Time Share).

---

## 4. Programmatic 2D Thumbnail Composition Invariants

1. **Intention-First (1 Emotion / 1 Conflict):** Build every variant around ONE unmistakable visual conflict and ONE dominant viewer emotion.
2. **Strict Element & Whitespace Caps:**
   - **1 clear focal point** and **`<= 3` distinct visual elements**.
   - Preserve **`~50%` uncluttered negative space**.
   - Keep the **bottom-right corner completely empty** (YouTube duration timestamp badge).
   - Verify legibility at **`168×94 px`** mobile thumbnail scale.
3. **Strict Text Budget & Zero Title Duplication:**
   - On-thumbnail text MUST be **`0–3 words`** (`<= 3 words`), bold white sans-serif typography with thick black outline/drop shadow.
   - Text MUST complement the title and seed a visual question — **NEVER repeat the episode title verbatim**.
   - *MLA Localization Rule (`MLA-04`):* For multi-language rollout waves, either ship a `0-word` universal visual OR render dedicated localized `{lang}` text thumbnails via the same programmatic template.
4. **Explicit Spatial Zones (No Ambiguous Placement):** Every variant in JSON MUST declare `foreground_left`, `conflict_right`, `text_zone`, and a style-lock reference.
5. **Active Interaction (Show, Don't Stand):** Characters MUST actively react, point, hold, pull, or interact with the focal prop — passive standing poses are banned.
6. **Color & Contrast Hierarchy:** Desaturate and simplify the background (max **1** recognizable contextual symbol); keep the foreground character and focal conflict prop at high saturation with crisp contrast (avoid noisy gradients).
7. **5-Video Channel Grid Non-Repetition (`GATE-05`):** Composition, focal color, and visual metaphor MUST differ visibly from the previous 4 uploads.

---

## 5. Single-Variable Revision & $0 Python Post-Polish

- **Single-Variable Revision Protocol:** When a rendered thumbnail is `~80%` right (strong layout, weak wording or misaligned badge), lock all remaining layout/style parameters and modify **ONLY 1 targeted variable** (e.g., `text_copy` or `text_zone`) instead of rebuilding from scratch.
- **$0 Automated Post-Polish (`Pillow` / `OpenCV` Only):** Run a lightweight programmatic Python polish pass (subtle S-curve contrast boost, Unsharp Mask sharpening, focal saturation lift) on the exported 1280×720 PNG. Do **not** depend on manual browser editors (Pixlr.com) or paid desktop suites.
```

---

**Batch 2 complete (4/4 files; every file strictly `< 10 KB` and 100% aligned with all locked conflict decisions).** Reply **`Proceed to Batch 3`** to generate `.agents/rules/08_critic_audit.md`, `.agents/rules/09_compliance_monetization_gate.md`, and all 3 `.agents/skills/*/SKILL.md` runbooks.