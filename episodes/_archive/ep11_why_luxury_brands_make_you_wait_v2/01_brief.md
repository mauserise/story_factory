# Episode 11 Brief — Why Luxury Brands Make You Wait Before Buying (v2 A/B Build)

## 1. Concept & Strategy Validation (`00_channel_strategy_filter`)
- **Episode ID:** `ep11_why_luxury_brands_make_you_wait_v2`
- **Pipeline Tier:** `schema_version: 3` + PR #48 / #49 / #50 upgrades (anti-metronome TTS cadence, `<= 00:45` early mini-payoff, zero fake hook cutoffs, explicit `LOCATION:` + anti-faceless `NEGATIVE:` guards, `progressive_text`, `overlay_effect`, `speech_bubble <= 5`, and `35%` subtle `float32` motion).
- **A/B Comparison Goal:** Clean from-scratch v2 production on the exact same topic as `ep10` to benchmark retention, audio cadence, and visual polish under the merged PR #48/#49/#50 rules.
- **Target Runtime:** `8:30–9:00` (`~1,200–1,280` words at `140` wpm, `~112` scenes).
- **Stepping Stone Problem Solved:** Spending psychology & status traps — exposes how artificial scarcity, waitlists, purchase-history hoops, and cold boutique service hijack rational buying decisions.
- **Dumb Obvious Test (2-Second Cold Stranger Check):** Everyone has seen velvet ropes outside nearly empty luxury stores. Viewers immediately grasp the mystery ("Why turn away paying customers?") and the payoff ("How waiting rewires perceived value — plus one five-second test that breaks the spell").
- **Format:** Money Psychology Explainer (2D stick-figure, plain B1 English, max 2 recurring characters: `Sam` `@CHAR_REF` and `Claire` `@CHAR_REF_CLAIRE`).

## 2. Locked Packaging Contract (`00_packaging_lock.json`)
- **Locked Title (Rank #1):** `Why Luxury Brands Make You Wait Before Buying` (45 chars, B1 English)
- **Primary Thumbnail Text:** `SOLD OUT` (2 words, zero overlap with title)
- **Focal Concept & Palette:** 1 focal concept (Claire leaning forward eagerly behind a crimson velvet rope outside a muted slate-gray boutique staring at a single glowing crimson-accented bag on a white pedestal), **1 accent color** (vivid crimson red `#DC2626`).
- **0:00–0:06 Visual Handshake:** Scene 1 mirrors Variant A silently — Claire behind the crimson velvet rope reaching toward the single glowing crimson-accented bag on a lit pedestal.
- **0:05–0:20 Input Bias Proof:** Stephen Worchel and his colleagues' two-jar cookie experiment (ten cookies vs. two cookies — identical cookie rated far more valuable when scarce).
- **Early Mini-Payoff (`<= 00:45`):** Directly answers the opening hook before `00:45` with zero mid-sentence guillotine cutoffs: turning you away makes your brain mistake scarcity for quality so you feel lucky to pay full price.

## 3. Core Psychological Mechanisms & Verified Studies
1. **Artificial Scarcity & Shrinking-Jar Reactance:** Stephen Worchel and his colleagues (cookie jar experiment: ten cookies vs. two cookies; suddenly removing eight cookies spiked perceived value even higher).
2. **Price-Pleasure Brain Illusion:** Hilke Plassmann and her team (fMRI wine brain-scan study: identical wine labeled five vs. forty-five dollars lit up the brain's pleasure center brighter at the higher price).
3. **Effort Justification & Pre-Spend Hoops:** Elliot Aronson and his team (severe club initiation study: people who endured an awkward painful test rated a dull group far higher to justify their wasted effort -> maps directly to luxury starter purchases like scarves, belts, and candles).
4. **Aspirational Rejection (The Cold Clerk Effect):** Morgan Ward and her team (luxury boutique service study: cold, dismissive staff killed everyday store sales yet made luxury shoppers willing to pay more to prove they belonged).
5. **Act-3 Hidden Layer Twist (`6:00–7:00`):** The real product on a waitlist is not the leather bag — it is the quiet rejection of everyone else. Once you pass the rope, you become an unpaid defender of the very system that stressed you out.
6. **Opening Character Callback (`7:00–7:45`):** Return to Claire outside the velvet rope, now seeing the empty marble shelves, starter scarf box, and cold clerk with clear eyes.
7. **Single Practical Shift (`7:45–8:30`, ZERO 3-rule checklist):** **The Blind-Shelf Test** — picture the exact bag sitting on a plain discount store shelf with zero line, zero velvet rope, and zero logo; if the thrill vanishes, you were only buying the rope.
8. **End-Screen Bridge (`8:30–8:45`, `10–15s`):** Link–Curiosity–Promise bridge directly into `ep08_fake_discount_trap` ("Why Fake Discounts Work Even When You Know") with zero banned verbal closing cues.

## 4. Cast Role Lock & Visual Upgrades (PR #48/#49/#50)
- **Recurring Characters (Max 2):** `Sam` (`@CHAR_REF`, host ONLY) and `Claire` (`@CHAR_REF_CLAIRE`, everyday shopper ONLY — NEVER cast as store clerk or salesperson).
- **Unnamed Humans:** Uniformed boutique clerks, security guards, waiting shoppers, and lab participants strictly use `@CHAR_REF_BG` with distinct uniform silhouettes and flat pure white `#FFFFFF` skin.
- **PR #50 Overlays & Motion:** Replace flat white stat cards with `progressive_text` (`2–4` beats over clean illustrations with top 25% uncluttered space), deploy `overlay_effect` (`punchline:`, `strike:`, `mark:X`, `mark:CHECK`) at key psychological reveals, use `speech_bubble` (1–3 words) on `4` scenes (`<= 5` max), set `motion_style=auto` for deterministic `35%` subtle `float32` motion (`camera_motion=static`), `sfx_tag=none`, and keep final `16s` free of `progressive_text` / `type_a` overlays.
