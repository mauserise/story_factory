# 02 — Visual Language, Open-Canvas Rules & 5-Layer Asset Bible (Reference: Sticky Academy `BXGD_nVi3mo`)

## 1. Canvas & Background Discipline
- **Primary Canvas:** Pure, unboxed white (`~#FFFFFF`). Roughly 90%+ of unique states in the contact sheets sit directly on an open white field with zero rounded cards, zero drop-shadow panels, and zero persistent header bars.
- **Framing Rule:** Rectangular borders are **never** generic UI containers. A frame appears **only** when it represents a physical object:
  1. **Wooden-framed chalkboard** (`~#8B5A2B` wood border, dark charcoal/green slate `~#1E2220`–`~#3A5240`): used for concept anchors (`[00:14]`, `[00:18]`, `[05:59]–[06:03]`). In `shot_metrics.json`, chalkboard entry/exit drives huge full-frame deltas (`84.15%` at `00:17`, `79.98%` at `00:21`, `52.37%` at `05:58`, `52.22%` at `06:07`).
  2. **Thin-outline white presentation board:** used once to introduce the Maya case study (`[01:33]`).
  3. **Wooden picture frame:** used for the closing Warren Buffett clip/still (`[07:00]`).
- **Full-Bleed Illustrated Backdrops (Pattern Interrupts):** Triggered sparingly to break white-canvas fatigue. All 3 appear inside the `03:41–04:30` stretch and match the largest pixel-change spikes in `shot_metrics.json`:
  - `03:42–03:46` — Cozy living room / sofa (`95.93%` / `77.47%` changed pixels)
  - `03:50` — World map dotted with storefront icons (`99.14%` changed pixels)
  - `04:26` — Wood-paneled corporate boardroom (`96.22%` / `97.49%` changed pixels)

---

## 2. Color Palette (Visual Approximations from `grid_01–04.jpg`)

| Role | Color Name | Approx. Hex | Usage Evidence |
| :--- | :--- | :--- | :--- |
| Canvas BG | Pure White | `~#FFFFFF` | Open explainer stage (default) |
| Ink / Strokes | Near-Black | `~#141414` | Heavy character outlines, arrows, primary text |
| Skin Tone | Warm Peach | `~#F4CDA0` | All characters (uniform head base) |
| Narrator Shirt | Cyan / Teal | `~#46C6D8` / `~#56CFB0` | Default guide character (`[00:00]`, `[00:54]`, `[03:28]`, `[07:05]`) |
| Role Shirt A | Leaf Green | `~#68BE6A` | Chalkboard teacher, Jordan, Company rep, Investor |
| Role Shirt B | Sky Blue | `~#3D9BE9` | Secondary narrator, Shareholder, Trader |
| Role Shirt C | Pastel Pink | `~#F299C2` | Maya (story protagonist) |
| Role Shirt D | Lavender / Purple | `~#A86ED9` | Preferred stockholder, sofa user |
| Crowd Fill | Yellow / Orange | `~#F5D04E` / `~#F2994A` | Investors / queue background diversity (`[02:22]`, `[03:59]`) |
| Positive / Growth | Signal Green | `~#3AA655` | `Buy`, dividends checkmark, rising bar chart (`[04:48]`) |
| Negative / Alert | Signal Red | `~#DF3B36` | `Sell`, loan `X`, no-vote/no-dividend `⊘` stamp, loss arrows |
| Stock Cube Coding | Pink / Blue / Green / Purple | `~#EC4899` / `~#29B6F6` / `~#66BB6A` / `~#9C4DCC` | Generic (`[00:45]`), Common (`[04:08]`), Preferred (`[05:06]`), Bonds (`[05:45]`) |
| Chalkboard Slate | Charcoal / Dark Green | `~#1E2220` / `~#3E5643` | High-contrast rule/comparison moments |

---

## 3. Character Rig Specification (`bean_v2` System)

- **Silhouette & Proportions:** One single master body rig reused for **every** character across the entire video:
  - Oversized circular/oval head (~45–50% of full-body height), 2–3 tiny curved hair strokes on top.
  - Rounded trapezoidal/bean torso (colored fill = role ID).
  - Simple stick-like curved arms and short vertical legs (thick dark ink).
  - **Heavy uniform outline:** roughly `6–8px` at `1280×720` (visibly bolder than thin wireframe stickmen).
- **Framing Scales (3 Reusable Crops):**
  1. **Waist-up Close-up (Narrator Anchor):** Character fills ~40–60% of frame height (`[00:00]`, `[00:18]`, `[00:58]`, `[03:28]`). Creates instant eye contact and energy.
  2. **Full-body Medium (Story / Interaction):** Character fills ~30–45% of frame height alongside props or dialogue partners (`[00:05]`, `[00:23]`, `[02:40]`, `[03:24]`).
  3. **Group / Crowd Lineup:** 3 to 7 recolored copies placed side-by-side (`[00:05]`, `[02:22]`, `[03:59]`, `[04:57]`).
- **Exact Facial Expression & Pose Matrix Observed (Only ~11 States Needed):**
  1. `thinking_chin` — hand to chin, raised puzzled brows + floating `?` (`[00:00]`, `[00:27]`, `[01:02]`, `[05:54]`, `[06:07]`)
  2. `explaining_point_right` — one arm raised pointing/gesturing right, neutral-warm smile (`[00:09]`, `[00:58]`, `[01:11]`, `[03:28]`)
  3. `chalkboard_pointer` — holding diagonal black pointer stick (`[00:14]`, `[01:33]`)
  4. `holding_prop` — single hand holding stock certificate, coin, or ballot paper (`[00:23]`, `[03:24]`, `[04:26]`)
  5. `happy_wave` — open smile, arm raised toward viewer (`[00:40]`, `[06:43]`, `[07:05]`)
  6. `celebrate_arms_up` — both/one arm raised high, wide grin (`[02:48]`, `[06:30]`)
  7. `worried_frown` — downturned mouth, slanted brows (`[02:57]`, `[03:02]`)
  8. `panic_hands_on_head` — both hands gripping sides of head + sweat/tear droplets (`[03:06]`, `[03:11]`, `[06:38]`)
  9. `shocked_whoa` — open `O` mouth, hands on cheeks/head (`[04:52]`)
  10. `apologetic_shrug` — palms up/out, brows raised (`[04:43]`)
  11. `lounging_phone` — horizontal posture on sofa holding phone (`[03:42]`)
- **Role Differentiation Rule:** Never invent new anatomical shapes per character. Assign **1 persistent shirt color per entity** across the entire episode (`Maya = Pink`, `Jordan = Green`, `Shareholder/Trader = Blue`, `Preferred = Purple`, `Narrator = Cyan/Green`).

---

## 4. Typography & Comic Annotation Hierarchy

- **Primary Sans-Serif (Clean Bold Rounded):** Used for titles (`Why Do Companies Sell Stocks?`), concept tags (`Company`, `Dividends`), numbers (`$100,000`, `1-2% interest`), and narrator captions above characters (`But the concept is the same.`).
- **Kinetic Keyword / Word Flash:** Single capitalized bold word positioned cleanly next to a large waist-up character (`SCROLLED` at `[00:00]`).
- **Chalkboard Style:** Thin light-green/white handwritten font on multi-line agenda boards (`[00:14]`), bold crisp white sans-serif on single-equation boards (`Stocks = Ownership` at `[00:18]`, `Maximum growth` / `Reliable income` at `[05:59]–[06:03]`).
- **Comic Dialogue & Micro-Reactions (No heavy speech-bubble borders!):** Floating italic/plain micro-text placed right beside or above character heads:
  - Question marks: `?`, `???` (`[00:05]`, `[00:27]`)
  - Emotional interjections: `Oh..nooooo...` (`[03:02]`), `Ouch!!` (`[03:11]`), `Whoaa....` (`[04:52]`)
  - Dialogue exchanges: `Here's a piece of profit` / `Oh thanks....` (`[03:24]`), `Sorry we can't..` / `Where's my dividends?` (`[04:39]–[04:43]`)
- **Connector & Stamp Language:** Simple crisp straight/curved black arrows (`→`, branching `<`), red `X` (`[01:24]`), green checkmark (`[01:24]`, `[05:23]`), thick red prohibition circle `⊘` (`[04:43]`, `[05:19]`), red strikethrough line over superseded numbers (`~~$100,000~~ → $80,000` at `[03:02]`), red downward emphasis arrows (`[05:41]`).

---

## 5. The 5-Layer Mixed Asset System (Inventory Observed)

1. **Layer 1 — `bean_v2` Vector Characters:** ~11 core poses × 5–6 shirt recolors (see Section 3).
2. **Layer 2 — Flat & Isometric Vector Icons (Reusable Cutouts):**
   - *Buildings & Places:* Office/company building, bank building, factory w/ smokestacks, red/white striped storefront (`Fresh Kicks` / `Stock Exchange` stall).
   - *Money & Metrics:* Stacked banknotes, gold coin (`Dividends`), money bag, pie chart (10 wedges), rising green bar chart, ballot box, stock certificate paper.
   - *Metaphor Objects:* Chocolate cake + single slice, concert tickets (red Regular / gold VIP), **3D isometric colored cubes** (pink, blue, green, purple), globe, calendar (`5`), red map location pins, UI emoji badges (`✅`, `👍`).
3. **Layer 3 — Real Brand Logos & App Icons:**
   - Used as instant cognitive shortcuts: `Netflix` (`[00:45]`), `NYSE` (`[03:37]`, `[03:55]`, `[03:59]`), `Nasdaq` (`[03:55]`), retail brand icons around the Stock Exchange stall (e.g., McDonald's golden `M` + consumer logos at `[03:33]`), and 3 investing-app tiles (`[03:46]`).
4. **Layer 4 — Real Photos & Cultural Memes (Pattern Interrupts / Proof):**
   - *Proof / Context photos:* Stock charts + Warren Buffett + trading floor montage (`[00:09]`), real NYSE interior photo (`[03:37]`), online retailer laptop screenshot (`[02:57]`), framed Warren Buffett still (`[07:00]`).
   - *Meme punchline:* Classic pop-culture photo macro (`Undertaker behind AJ Styles` with direct text labels `Common Stocks` / `Preferred Stocks` at `[05:10]`).
5. **Layer 5 — Full-Bleed 2D Illustrated Backdrops:**
   - `3` distinct 16:9 cartoon environments (`living_room_sofa`, `world_map`, `corporate_boardroom`). Characters composite directly into the scene foreground.

---

## 6. `story_factory` Compatibility & Policy Notes
- **Adopt directly:** Open white canvas (`#FFFFFF`) as default, thick-outlined ~11-pose recolorable SVG rig, 3 framing scales, color-coded isometric/flat metaphor icons, red `⊘` / strikethrough / checkmark semantic stamps, floating unboxed comic reactions, and wooden chalkboard strictly for rule/equation beats.
- **Asset Strategy Alignment:** Because `story_factory` assembles reusable cutouts/stickers onto white backgrounds rather than generating random AI images per scene, build Layers 1, 2, 3, and 5 once as curated SVG/PNG libraries in `assets/`.
- **Optional Decision (Flagged for Phase 2):** Layer 4 memes/celebrity photos (`Undertaker`, `Warren Buffett`) carry higher copyright/brand-tone variance — keep Layer 4 as an **optional `media_callout` slot** using safe-license Wikimedia/Unsplash photos and clean vector substitutes if skipping copyrighted memes.
