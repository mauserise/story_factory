# Hooks, Pacing, Visual Resets, and Loop Engineering

## 1. Swipe-Decision Physics & The 4-Layer Opening (0–3s)

Shorts viewers enter mid-scroll and decide to stay or swipe in **400ms–2s**. Roughly **50–60% of drop-offs** occur in seconds `0–3`, and **60–80% of viewers** watch opening seconds on mute. Faceless 2D explainers carry zero algorithmic penalty (`1.01x` baseline vs. `0.99x` face-on-camera and `0.95x` talking-head).

Synchronize all four opening layers across seconds `0–3` (no transition SFX):
1. **Visual Hook (Frame-1 Motion + Incongruity):** Open directly on motion, split-screen contrast, extreme scale contrast, or an unfamiliar visual metaphor.
2. **Text Hook (3–5 Bold Words on Frame 1):** High-contrast sans-serif inside `y = 350–700 px` (below native auto-captions at `y = 260–380 px`). Frame viewer tension, not academic jargon.
3. **Spoken Hook (Staccato Open Loop + "You" Before "I"):** `<= 5th-grade` / `<= B1` reading level (`< 15` words/sentence). Open an unresolved knowledge gap.
4. **Audio Hook (Music Valence Alignment):** Match background music mood to the premise immediately. **No transition SFX** (no pop, alert, or transition audio cues between scenes).

---

## 2. Five Repeatable Hook Patterns

| Hook Pattern | Psychological Mechanism | Faceless 2D Explainer Template (Visual + Text + Spoken) |
| :--- | :--- | :--- |
| **1. Contrarian Snapback** | Challenges a held belief; cognitive dissonance forces resolution. | **Text:** `STOP TRUSTING YOUR MEMORY.` **Visual:** Flat-vector Polaroid fracturing and redrawing. **Spoken:** *"Every time you remember an event, your brain deletes the original file—and rewrites it."* |
| **2. Result-First / Mid-Action** | Starts at the ~30% mark, skipping slow context. | **Text:** `WHY 90% QUIT HERE.` **Visual:** Locked cast character dropping a glowing progress bar at 80%. **Spoken:** *"This ten-second hesitation is why the Sunk Cost Fallacy traps smart people."* |
| **3. Instant Visual Comparison** | Dual-frame or scale contrast communicates stakes on mute. | **Text:** `TWO IDENTICAL INSULTS.` **Visual:** Split-screen 2D scenario changing one color-coded variable. **Spoken:** *"Two people hear the exact same insult—yet only one replays it at three AM. Here's why."* |
| **4. Visual Quiz / Spot-the-Bias** | Activates completion bias and comments. | **Text:** `PICK IN 3 SECONDS.` **Visual:** Minimalist cognitive illusion with a 3-second countdown bar. **Spoken:** *"Pick the safer door in three seconds—eighty percent of people fail this test for one hidden reason."* |
| **5. Specific Mechanism + Trust Anchor** | Concrete value inside 4s + real study/researcher authority. | **Text:** `ONE WORD CHANGED MEMORY.` **Visual:** Two 2D cars bumping while "SMASHED" stamps over "HIT". **Spoken:** *"Changing one word made eyewitnesses invent broken glass that never existed. Psychologist Elizabeth Loftus proved why."* |

**Forbidden Opening Clichés:**
- **No branded logo stings, title cards, or slow fade-ins** (causes 30–50% early drop-off).
- **No verbal warm-ups or lecture framing** (*"Hey guys,"* *"In this video we'll explore..."*).
- **No dry statistic openers** (`0.92x` baseline): open on relatable tension first, then place the study **Trust Anchor at seconds 4–8**.
- **No closing the loop inside the hook** (never let the viewer guess the answer by second 3).

---

## 3. Script Cadence, WPM & Word-Count Targets

- **Speaking Rate:** `140–160 WPM` (calm explainer) or `155–170 WPM` (punchy Shorts).
- **Readability:** `<= 5th-grade` / `<= B1` English; `< 15` words/sentence (`8–12` words/scene).
- **Draft Cut:** Trim `20–30%` of first-draft filler before TTS generation.
- **PR 2 Silence Trimming Spec:** Trim per-scene TTS silences `> 0.4–0.5s` **before** `ffprobe` duration measurement so subtitles and visual cuts stay frame-accurate.

| Target Length | @ 150 WPM (Calm) | @ 165 WPM (Punchy) | Beat Architecture | Best Format |
| :--- | :--- | :--- | :--- | :--- |
| **15–20s** | 38–50 words | 41–55 words | 1 Hook + 2–3 Micro-Beats + Instant Payoff | Single counterintuitive fact, illusion, myth punch |
| **30–35s** | 75–88 words | 83–96 words | 4–5 Beats (Hook -> Foreshadow -> Twist -> Payoff) | 34s sweet spot; single bias mechanism |
| **45–60s** *(Workhorse)* | 112–150 words | 124–165 words | 5–8 Beats (20–30w) or 10 x 10w scenes | Everyday bias scenario, classic study, quiz reveal |
| **90–150s** *(Up to 180s)* | 225–375 words | 248–412 words | 3 Mini-Chapters + micro-rehooks every 20–30s | Full experiment teardown, multi-step model |

> **Content ID Global-Block Warning:** Any Short `> 60s` with an active Content ID claim is **blocked globally**. Use royalty-free music or YouTube Audio Library tracks only.

---

## 4. Visual Resets, Camera Motion, Safe Zones & Loops

- **But / Therefore Causal Pivots:** Replace *"and then / next"* with **But / Therefore** causality. On `60–180s` Shorts, add verbal micro-rehooks every `15–30s`.
- **Concrete Metaphor Rewrite (No Assumed Dollar Amounts):** Rewrite abstract lines into drawable everyday metaphors using relative/percentage framing (e.g., *"Your brain hurts twice as much losing half a day's pay as it enjoys finding a bonus"* — never assume viewer personal dollar figures).
- **"2 Shots Per Beat" (2–4s Sequential Resets):** Divide each 5–8s beat into **Shot A** (locked 9-character cast from `@config/character_cast.json` + `@CHAR_REF_BG`) and **Shot B** (2D macro diagram/chart). Generate frames **sequentially** (no 2x2 grids).
- **Hybrid Subtle Camera Motion:** Alternate gentle push-in, gentle pan, and static impact frames. **0% screen shake** and **0% camera wobble** (strictly prohibited).
- **Payoff & Earned Loops:** Script the ending first; land the core payoff in the **final 1–3s**. Ban wrap-up clichés (*"To summarize,"* *"Follow for more"*). Use seamless loops **only on `< 35s` Shorts** where the final line genuinely recontextualizes Frame 1 (matching palette/motion, no fade to black).
- **Universal `1080x1920` Safe Box (`823x960 px`):** Keep all key visuals/labels inside `x: 65–888`, `y: 288–1248` (`x = 468 px` center); hook text at `y = 350–700 px`; burned-in subtitles at `y = 900–1248 px` (`2–4` words/frame); titles `<= 40` chars with `0` `#shorts` hashtags; `0` third-party watermarks.
