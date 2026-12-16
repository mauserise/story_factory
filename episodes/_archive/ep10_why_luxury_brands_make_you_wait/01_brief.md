# Episode 10 Brief — Why Luxury Brands Make You Wait Before Buying

## 1. Concept & Strategy Validation (`00_channel_strategy_filter`)
- **Episode ID:** `ep10_why_luxury_brands_make_you_wait`
- **Pipeline Tier:** `schema_version: 3` (`@config/motion_specs.json` + `@config/audio_specs.json` + `@config/locked_preferences.json`)
- **Target Runtime:** `8:00–9:00` (`~1,220–1,290` words at `140` wpm, `~112` scenes)
- **Stepping Stone Problem Solved:** Spending psychology & status traps — exposes why artificial scarcity, waitlists, and purchase-history hoops hijack rational buying decisions.
- **Dumb Obvious Test (2-Second Cold Stranger Check):** Everyone has seen long lines outside empty luxury stores or heard of impossible handbag and watch waitlists. Viewers immediately understand the mystery ("Why turn away paying customers?") and the payoff ("How the wait itself makes you pay more — and one test to break the spell").
- **Format:** Money Psychology Explainer (2D stick-figure, B1 English, max 2 recurring characters: `Sam` `@CHAR_REF` and `Claire` `@CHAR_REF_CLAIRE`).

## 2. Locked Packaging Contract (`00_packaging_lock.json`)
- **Locked Title (Rank #1):** `Why Luxury Brands Make You Wait Before Buying` (45 chars, B1 English)
- **Primary Thumbnail Text:** `SOLD OUT` (2 words, zero overlap with title)
- **Focal Concept & Palette:** 1 focal concept (stick-figure buyer leaning eagerly behind a velvet rope outside a sleek boutique staring at a single glowing crimson-accented bag/tag), **1 accent color** (vivid crimson red `#DC2626`) against muted slate-gray and ivory.
- **0:00–0:06 Visual Handshake:** Scene 1 mirrors Variant A silently — Claire behind the crimson velvet rope reaching toward the single glowing crimson-accented bag on a lit pedestal.
- **0:05–0:20 Input Bias Proof:** Stephen Worchel and his colleagues' two-jar cookie experiment (10 cookies vs. 2 cookies — identical cookie rated far more valuable when scarce).

## 3. Core Psychological Mechanisms & Verified Studies
1. **Artificial Scarcity & Reactance:** Stephen Worchel and his colleagues (cookie jar experiment: ten cookies vs. two cookies; dropping from ten to two spiked perceived value even higher).
2. **Price-Pleasure Illusion (Veblen Effect):** Hilke Plassmann and her team (brain scan wine study: identical wine labeled five vs. forty-five dollars lit up the brain's pleasure center brighter at the higher price).
3. **Effort Justification & Pre-Spend Hoops:** Elliot Aronson and his team (severe initiation study: people who endured a painful test to enter a dull group rated it far higher to justify their wasted effort -> maps directly to luxury "pre-spend" on scarves, belts, and homeware).
4. **Aspirational Rejection (The Snooty Clerk Effect):** Morgan Ward and her team (luxury boutique service study: cold, dismissive staff at aspirational luxury brands actually increased shoppers' willingness to pay to prove they belonged, unlike everyday stores).
5. **Act-3 Hidden Layer Twist (`6:00–7:00`):** The real product on a waitlist isn't the bag — it's the exclusion of everyone else. Once you survive the line, you become an unpaid ambassador defending the very system that stressed you out.
6. **Opening Character Callback (`7:00–7:45`):** Return to Claire outside the velvet rope, now seeing the half-empty shelf and purchase-history game with clear eyes.
7. **Compressed 45s Single Practical Shift (`7:45–8:30`):** **The Blind-Shelf Test** (single memorable shift, ZERO 3-rule checklist) — picture the exact item stacked on a plain discount shelf with zero line and zero logo; if the thrill vanishes, you were buying the velvet rope.
8. **End-Screen Bridge (`8:30–8:45`, `10–15s`):** Link–Curiosity–Promise bridge directly into `ep08_fake_discount_trap` ("Why Fake Discounts Work Even When You Know") with zero banned verbal closing cues.

## 4. Cast & Hard Guardrails
- **Recurring Characters (Max 2):** `Sam` (`@CHAR_REF`, host) and `Claire` (`@CHAR_REF_CLAIRE`, shopper).
- **Unnamed Humans:** `@CHAR_REF_BG` on every static scene containing clerks, guards, shoppers, or researchers; pure white round head and pure white `#FFFFFF` skin on ALL humans.
- **Hard v3 Locks:** `0%` camera wobble (`camera_motion=static`), `0` transition SFX (`sfx_tag=none`), `~20%` 4-tier motion (`type_a` ~45%, `type_b` ~25%, `type_c` ~20%, `type_d` ~10%, `type_d <= 3`, `>= 12s` static gap, `0` consecutive motion), B1 English, spoken-only narration (`QG-1`), currency cap (`QG-2`), zero assumed viewer dollar amounts (`RL-4`).
