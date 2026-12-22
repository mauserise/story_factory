# 08 — Sticky v2 Curated Asset Shopping List & Gap Inventory

> **Scope:** Actionable acquisition guide for `mauserise/story_factory` aligned to `02_visual_and_asset_bible.md`, `03_layout_grammar.md`, `06_migration_diff.md`, and `07_qa_contract.json`.
> **Rule:** Never commit heavy binaries (`.png`, `.jpg`, `.mp4`, `.wav`) directly to Git. Store production packs in private Kaggle Datasets and keep `assets/media_bank/attribution.json` and `assets/backdrops/catalog.json` in sync.

---

## A. Already Covered — Do NOT Re-download

Exact snapshot of existing repo assets (total: **75 SVGs** across character rigs, traits, stamps, and sticker catalog):

| Asset Group | Location | Count | Key IDs / Filenames |
| :--- | :--- | :---: | :--- |
| **`pill_bobble` static poses** | `assets/svg/characters/pill_bobble/` | **12** | `confident_arms_crossed`, `crying_oops`, `dizzy_overwhelmed`, `facepalm`, `happy_wave`, `holding_cart`, `pointing_explain`, `shocked`, `shrug_confused`, `sweating_nervous`, `teacher_board`, `thinking` |
| **`bobble` modular bodies** | `assets/svg/characters/bobble/bodies/` | **7** | `arms_crossed_skeptic`, `bracing_pull`, `head_scratch`, `leaning_inspect`, `pointing_callout`, `standing_explain`, `straining_lift` |
| **`bobble` heads** | `assets/svg/characters/bobble/heads/` | **1** | `round_base` |
| **`bobble` micro-emotions** | `assets/svg/characters/bobble/micro_emotions/` | **5** | `brows_furrowed`, `brows_raised`, `shock_lines`, `sweat_drop`, `tear` |
| **Character traits** | `assets/svg/traits/` | **4** | `glasses`, `hat`, `scarf`, `tie` |
| **Semantic stamps** | `assets/svg/stamps/` | **6** | `check`, `cross`, `double_question`, `prohibition`, `sweat_drop`, `tear` |
| **Props (`catalog.json`)** | `assets/svg/props/` | **24** | `banknote`, `brain_bulb`, `brain_icon`, `clock_timer`, `coin_stack`, `credit_card`, `credit_statement`, `gold_coin`, `hourglass`, `iron_anchor`, `magnifying_glass`, `megaphone`, `price_tag`, `product_can`, `receipt`, `scale_balance`, `shopping_cart`, `sign_board`, `smartphone`, `store_shelf`, `storefront`, `subscription_box`, `wallet`, `warning_stamp` |
| **Stickers (`catalog.json`)** | `assets/stickers/svg/` | **16** | `soup_can_stack`, `aisle_shelf`, `piggy_bank`, `calendar_card`, `bank_building`, `scales_compare`, `smartphone_app`, `lightbulb_idea`, `checklist_pad`, `warning_triangle`, `percent_badge`, `house_home`, `brain_gear`, `grocery_basket`, `chart_bars_up`, `badge_limit_sign` |

*Notes:* `assets/stickers/catalog.json` is `schema_version: "1.0.0"`, `license_default: "repo-original-cc0"` (**40** total entries). Existing `pill_bobble` covers 10 of the 11 Sticky v2 pose archetypes closely enough to avoid re-drawing from scratch.

---

## B. Layer 1 — Character Rig Gaps (`assets/svg/characters/pill_bobble/` & `traits/`)

Target style: thick near-black ink outline (`#141414`, ~`6–8px` at `1280×720`), warm peach head (`#F4CDA0`), uniform rounded bean torso. **Do not** create separate files per shirt color — expose a dynamic fill token/CSS variable instead.

| Priority | Exact Filename | Gap vs. `02_visual_and_asset_bible.md` | Spec / Action |
| :---: | :--- | :--- | :--- |
| **P1** | `assets/svg/characters/pill_bobble/lounging_phone.svg` | Pose #11 (`lounging_phone`) missing. Needed for sofa/home `full_bleed_scene` Pattern Interrupts. | Horizontal reclined torso holding smartphone; pair with `living_room_sofa`. |
| **P1** | `assets/svg/characters/pill_bobble/celebrate_arms_up.svg` | Pose #6 (`celebrate_arms_up`) missing. Needed for windfall/payoff beats. | Both arms raised high, wide grin, optional motion sparks. |
| **P2** | `assets/svg/characters/pill_bobble/holding_prop.svg` | Only `holding_cart.svg` exists for holding interactions. | Generic extended single hand with transparent anchor slot for coin/bill/certificate/ticket. |
| **P2** | `assets/svg/traits/red_tie.svg` *(or recolor `tie.svg`)* | Check whether existing `tie.svg` supports dynamic fill (`#DF3B36`) before adding a new file. | Needed for corporate/exec role contrast (`CEO`, `banker`, `broker`). |
| **Verify** | *Shirt-recolor audit* | Role colors: Cyan (`#46C6D8`), Green (`#68BE6A`), Blue (`#3D9BE9`), Pink (`#F299C2`), Purple (`#A86ED9`), Yellow/Orange (`#F5D04E` / `#F2994A`). | Confirm torso `<path>` uses a single addressable fill ID so 1 SVG serves all 6+ roles + crowd lineups. |

*Code/layout note (no new art needed):* `waist_up` close-up framing is handled by CSS/SVG `viewBox` crop in Phase 3+ renderer code, not duplicate SVG exports.

---

## C. Layer 2 — Missing Flat / Isometric Props & Icons (`assets/stickers/svg/`)

Target style: clean flat vector or soft isometric cutout, crisp near-black outline (`#141414`, `5–7px` equivalent at `1280×720`), solid saturated fills, transparent background, square `512×512` (or normalized `viewBox`). Preferred sources: **CC0 / SVG Repo (`svgrepo.com` CC0 filter) / OpenMoji (`CC BY-SA 4.0`, attribute if used) / custom repo-original CC0**.

| Exact Filename | Category | Metaphor / Money-Psychology Use | Suggested Source / Search |
| :--- | :--- | :--- | :--- |
| `office_building.svg` | `finance` | Company headquarters, corporate debt vs. equity | SVG Repo CC0 (`office building flat`) |
| `factory_smokestack.svg` | `finance` | Production, scaling capacity, manufacturing | SVG Repo CC0 (`factory icon flat`) |
| `money_bag.svg` | `money` | Lump sum, windfall, emergency fund, principal | SVG Repo CC0 (`money bag flat`) |
| `pie_chart_10slice.svg` | `research` | `quant_allocation_stage` ownership / budget splits | Repo-original SVG (10 crisp wedges) |
| `stock_certificate.svg` | `finance` | Share ownership, contract, bond paper | SVG Repo CC0 (`certificate document flat`) |
| `ballot_box.svg` | `finance` | Shareholder voting rights (`1 Share = 1 Vote`) | SVG Repo CC0 (`ballot box vote`) |
| `cake_whole.svg` | `metaphor` | Total equity / household budget pie metaphor | OpenMoji / SVG Repo CC0 (`chocolate cake`) |
| `cake_slice.svg` | `metaphor` | One share / marginal tax / subscription bite | OpenMoji / SVG Repo CC0 (`cake slice`) |
| `ticket_regular.svg` | `metaphor` | Standard vs. premium tier (`vs_split_comparison`) | SVG Repo CC0 (`red ticket icon`) |
| `ticket_vip.svg` | `metaphor` | VIP / preferred / sunk-cost upgrade decoy | SVG Repo CC0 (`gold vip ticket`) |
| `iso_cube_pink.svg` | `metaphor` | Generic asset unit / mental accounting bucket | Repo-original isometric cube (`#EC4899`) |
| `iso_cube_blue.svg` | `metaphor` | Common share / checking bucket unit | Repo-original isometric cube (`#29B6F6`) |
| `iso_cube_green.svg` | `metaphor` | Growth / preferred / savings bucket unit | Repo-original isometric cube (`#66BB6A`) |
| `iso_cube_purple.svg` | `metaphor` | Bond / fixed-income / long-term bucket unit | Repo-original isometric cube (`#9C4DCC`) |
| `globe_world.svg` | `research` | Global markets, diversification, inflation | SVG Repo CC0 (`flat globe icon`) |
| `map_pin_red.svg` | `retail` | Store locations, regional cost comparison | SVG Repo CC0 (`red map pin`) |
| `coffee_cup.svg` | `retail` | Daily small-purchase / latte-factor habits | SVG Repo CC0 (`coffee cup flat`) |
| `car_sedan.svg` | `money` | Auto loan, depreciation, lifestyle creep | SVG Repo CC0 (`car flat vector`) |
| `shopping_bag.svg` | `retail` | Impulse buying, checkout friction, haul | SVG Repo CC0 (`shopping bag flat`) |
| `graduation_cap.svg` | `money` | Student debt, human capital, credential bias | SVG Repo CC0 (`graduation cap flat`) |

*Skip downloading:* duplicates of `bank_building`, `storefront`, `coin_stack`, `banknote`, `gold_coin`, `piggy_bank`, `chart_bars_up`, `calendar_card`, `house_home`, `shopping_cart`, `grocery_basket`, `receipt`, `credit_card`, `wallet`, `price_tag`, `iron_anchor`, `scales_compare`, `hourglass`, `clock_timer`, `smartphone_app`, `warning_triangle`, `percent_badge`, `badge_limit_sign`.

---

## D. Layer 3 — Starter Brand Logos (`assets/media_bank/logos/` — Optional Subfolder)

Small transparent SVG/PNG icons (`256×256`–`512×512`) used only as instant cognitive anchors in `media_callout_split` or market-exchange diagrams.

| Suggested Filename | Category | Typical Use |
| :--- | :--- | :--- |
| `logo_nyse.svg` / `.png` | Exchange | Stock market interior / listing explainers |
| `logo_nasdaq.svg` / `.png` | Exchange | Tech index / market comparison |
| `logo_netflix.svg` | Subscription | Recurring billing / subscription creep examples |
| `logo_spotify.svg` | Subscription | Small monthly fee / anchoring (`$10/mo`) |
| `logo_amazon.svg` | Retail | 1-click checkout / frictionless spending |
| `logo_costco.svg` | Retail | Bulk anchor / membership psychology |
| `logo_apple.svg` | Consumer Tech | Decoy pricing (`good / better / best` tiers) |
| `logo_mcdonalds.svg` | Fast Food | Everyday value menu / price anchoring |
| `logo_visa.svg` | Payments | Pain-of-paying card vs. cash experiments |
| `logo_starbucks.svg` | Retail | Habit loops / gift-card balance psychology |

> **Editorial / Nominative Caution:** Brand logos are trademarks of their owners. Use them **strictly in nominative, educational, non-disparaging commentary** (never imply endorsement, sponsorship, or financial advice). Prefer official Wikimedia Commons SVG wordmarks or clean generic UI mockups when unsure.

---

## E. Layer 4 — Real Photos (`assets/media_bank/`)

Required specs: **minimum `1280px` wide**, `.jpg` / `.jpeg` / `.png` / `.webp`, **real photography only (`is_ai_generated: false`)**.
Allowed licenses (enforced by `scripts/render/media_cards.py`): `CC0`, `Unsplash`, `Pexels`, `Wikimedia-CC0`, `Public-Domain`.

| Exact Filename | Search Terms | Allowed Source | Behavioral Economics Beat |
| :--- | :--- | :--- | :--- |
| `supermarket_aisle_endcap.jpg` | `supermarket aisle shelves products wide` | Unsplash / Pexels | Quantity anchoring, eye-level placement |
| `grocery_checkout_belt.jpg` | `grocery store checkout conveyor belt` | Unsplash / Pexels | Impulse buys, checkout friction |
| `credit_card_terminal_tap.jpg` | `contactless credit card payment terminal` | Unsplash / Pexels | Pain-of-paying reduction |
| `cash_wallet_open.jpg` | `open leather wallet cash bills table` | Unsplash / Pexels | Cash salience vs. digital spend |
| `receipt_long_paper.jpg` | `long supermarket paper receipt closeup` | Unsplash / Pexels | Post-purchase regret, hidden fees |
| `sale_discount_red_tag.jpg` | `retail store red sale discount sign` | Unsplash / Pexels | Fake anchor price, urgency framing |
| `empty_shopping_cart_aisle.jpg` | `empty metal shopping cart store` | Unsplash / Pexels | Cart abandonment, cooling-off rule |
| `coffee_shop_menu_board.jpg` | `cafe menu board coffee prices` | Unsplash / Pexels | Decoy pricing (S / M / L sizes) |
| `nyse_trading_floor.jpg` | `New York Stock Exchange interior` | Wikimedia-CC0 / Unsplash | Market history, crowd psychology |
| `wall_street_sign.jpg` | `Wall Street sign Manhattan` | Unsplash / Pexels | Institutional investing anchor |
| `person_scrolling_phone_couch.jpg` | `person scrolling smartphone couch night` | Unsplash / Pexels | Late-night impulse shopping |
| `delivery_boxes_doorstep.jpg` | `cardboard delivery packages front door` | Unsplash / Pexels | Frictionless ordering aftermath |
| `paper_bills_calculator_desk.jpg` | `household bills calculator desk budget` | Unsplash / Pexels | Sunk cost, monthly budget audit |
| `restaurant_menu_closeup.jpg` | `hands holding restaurant menu table` | Unsplash / Pexels | Price anchoring, menu engineering |

**Required `assets/media_bank/attribution.json` entry fields** (validated strictly by `scripts/render/media_cards.py` — do not rename keys):
- `"file"`: exact relative filename (e.g., `"supermarket_aisle_endcap.jpg"`)
- `"source"`: non-empty source URL or credit string (include author/photographer here)
- `"license"`: exact string from `CC0`, `Unsplash`, `Pexels`, `Wikimedia-CC0`, or `Public-Domain`
- `"is_ai_generated"`: literal boolean `false`

> **Optional — Pop-Culture Memes (`media_callout_split`):** Classic meme macros (e.g., *Undertaker behind AJ Styles*) or celebrity stills (e.g., *Warren Buffett*) are **explicitly optional**. They carry higher copyright/monetization variance than CC0/Unsplash proof photos. Default to clean vector metaphors or Public-Domain/Wikimedia-CC0 photos for monetized Tier-1 runs.

---

## F. Layer 5 — Full-Bleed 2D Backdrops (`assets/backdrops/`)

Required specs: **`1920×1080` (16:9)** flat 2D cartoon illustration matching `sticky_academy_v2` ink weight (`#141414` soft/medium outlines, uncluttered pastel/mid-tone palette so foreground characters pop). Used for **`full_bleed_scene` Pattern Interrupts every `45–90s`**.

| Exact Filename | Category | Mood | Foreground Safe-Zone Note (`[x, y, w, h]`) |
| :--- | :--- | :--- | :--- |
| `living_room_sofa.png` | `home` | `warm_cozy` | Sofa centered-low `[0.18, 0.45, 0.64, 0.45]`; open wall above for captions/phone overlays. |
| `world_map_minimal.png` | `abstract_map` | `neutral_bright` | Flat pastel continents; keep `[0.10, 0.12, 0.80, 0.72]` clear for storefront/pin pops. |
| `corporate_boardroom.png` | `office` | `corporate_clean` | Table along bottom third; clear central wall `[0.22, 0.14, 0.56, 0.48]` for vote/chart beats. |
| `supermarket_aisle_bg.png` | `retail` | `neutral_bright` | Shelves flanking left/right; wide central corridor `[0.28, 0.25, 0.44, 0.65]` for cart/character. |
| `checkout_counter_bg.png` | `retail` | `warm_bright` | Counter across bottom `[0.00, 0.62, 1.00, 0.38]`; clear upper-center for cashier/customer exchange. |
| `bank_lobby_interior.png` | `finance` | `corporate_clean` | Symmetrical pillars far edges; open center floor `[0.25, 0.30, 0.50, 0.60]` for loan/vs beats. |
| `coffee_shop_counter.png` | `retail` | `warm_cozy` | Menu area upper-left `[0.08, 0.10, 0.36, 0.40]`; clear right-center for decoy pricing dialogue. |
| `home_desk_laptop.png` | `home` | `tense_cool` | Desk across bottom-right; open left/top wall `[0.08, 0.14, 0.52, 0.56]` for debt/stat callouts. |
| `city_street_storefronts.png` | `retail` | `neutral_bright` | Low shop skyline; keep center sidewalk `[0.12, 0.48, 0.76, 0.42]` for crowd/walk-in beats. |
| `stock_exchange_hall.png` | `finance` | `tense_cool` | Balcony/boards high up; clean lower-center stage `[0.22, 0.34, 0.56, 0.56]` for trader contrast. |

**Required `assets/backdrops/catalog.json` entry fields:**
`id`, `file`, `category`, `mood`, `safe_zone`, `license`, `source_url`, `author`.
