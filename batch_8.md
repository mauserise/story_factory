# BATCH 8 — FULL UNCOMPRESSED SHARDED TOPIC ROADMAP (3 Files, All Strictly `< 16 KB`, All 25 Evergreen Topics)

## File 1/3: `config/topic_roadmap/defaults.json`

```json
{
  "schema_version": "1.0.0",
  "channel_profile": {
    "format": "faceless_2d_explainer",
    "min_midroll_seconds": 485,
    "ideal_duration_minutes": [12, 16],
    "language_level": "plain_B1_english",
    "target_geos": ["US", "UK", "CA", "AU", "CH", "DE"]
  },
  "banned_topics_blocklist": [
    "raises_disappearing_lifestyle_creep",
    "tap_to_pay_contactless_spending",
    "decoy_menus_and_popcorn_pricing",
    "fifty_percent_off_retail_sales",
    "supermarket_bread_and_milk_placement",
    "luxury_brand_waitlists"
  ],
  "compliance_defaults": {
    "require_non_advisory_disclaimer": true,
    "allow_individual_stock_picks": false,
    "allow_ai_human_advisor_persona": false,
    "require_country_and_year_stamp_on_rules": true,
    "paid_promo_checkbox_required_if_sponsored": true
  },
  "global_script_guardrails": [
    "Ground every cited statistic strictly in config/study_bank/index.json and its matching studies_0X.json shard.",
    "Do not extrapolate metrics, assume viewer salary, or invent arbitrary dollar examples.",
    "State replication or scope caveats whenever present in the cited study.",
    "Use plain CEFR B1 English with calm Anti-Hype behavioral psychology framing.",
    "Stamp country and year on every institutional or regulatory rule (e.g., US 2009 CARD Act, UK FCA data, May 12, 2025 US FTC Junk Fees Rule).",
    "Never give personalized investment directives, stock/ETF picks, or brokerage recommendations."
  ],
  "shards": [
    "config/topic_roadmap/ep001_ep013.json",
    "config/topic_roadmap/ep014_ep025.json"
  ]
}
```

---

## File 2/3: `config/topic_roadmap/ep001_ep013.json` (`ep001` to `ep013`)

```json
{
  "shard_id": "ep001_ep013",
  "episodes": [
    {
      "episode_id": "ep001",
      "dir_slug": "ep001_minimum_payment_anchor",
      "status": "planned",
      "title_concept": "Why the 'Minimum Payment' Box Quietly Multiplies Your Credit Card Bill",
      "sub_niche": "banking_credit_debt",
      "required_study_ids": ["SAV-01", "SAV-02", "SAV-13"],
      "primary_bias_tags": ["minimum_payment_anchoring", "debt_illiteracy", "compounding_neglect"],
      "seasonal_priority": "Q4_or_Q1_peak",
      "visual_hook": "Character sees a tiny 'Minimum Due' box drop like a heavy iron anchor, dragging down their monthly repayment bar.",
      "script_guardrails": [
        "Do not assume viewer income or invent fake personal debt balances.",
        "Cite exact UK FCA (25% minimum payers; 48% thought lender-recommended) and US 25%-market panel (29% near-minimum; >=22% anchored; <1% adopted 3-year 2009 CARD Act disclosure, decaying by one-third within a year).",
        "Include plain educational non-advisory disclaimer."
      ]
    },
    {
      "episode_id": "ep002",
      "dir_slug": "ep002_smallest_debt_cost",
      "status": "planned",
      "title_concept": "Why Paying Off Your Smallest Debt First Can Cost You More",
      "sub_niche": "banking_credit_debt",
      "required_study_ids": ["SAV-07", "SAV-12"],
      "primary_bias_tags": ["balance_matching", "debt_account_aversion", "apr_neglect"],
      "seasonal_priority": "evergreen",
      "visual_hook": "Character celebrates smashing a tiny piggy-bank debt while a giant high-APR monster grows behind them.",
      "script_guardrails": [
        "Cite Gathergood et al. (2019) UK revolving data (1 in 10 optimal; ~20% put on lowest-APR card; GBP 65/yr on 2 cards, ~GBP 250/yr on 5 cards; directionally replicated in US).",
        "For Amar et al. (2011) SAV-12, state directional finding only—do not invent an unprinted percentage penalty."
      ]
    },
    {
      "episode_id": "ep003",
      "dir_slug": "ep003_expired_card_subscriptions",
      "status": "planned",
      "title_concept": "Why One Expired Bank Card Kills 4x More Subscriptions Than Willpower",
      "sub_niche": "subscriptions_billing_fintech",
      "required_study_ids": ["PAY-06", "PAY-05"],
      "primary_bias_tags": ["auto_renewal_inertia", "overconfidence", "cancellation_friction"],
      "seasonal_priority": "evergreen",
      "visual_hook": "Conveyor belt of recurring app bills stops dead the moment an expired-card barrier drops across the track.",
      "script_guardrails": [
        "Use exact 8% vs 2% retention drop (4x multiplier, conservative lower bound across 2-month window) from Einav, Klopack, and Mahoney (2025) and 70% gym overpayment ($17.27/visit unsubsidized, >9 weeks to cancel) from DellaVigna and Malmendier (2006).",
        "Do not mention tap-to-pay or invent average annual subscription waste totals."
      ]
    },
    {
      "episode_id": "ep004",
      "dir_slug": "ep004_pay_in_4_collision",
      "status": "planned",
      "title_concept": "Why 'Pay in 4' Feels Painless—Until Four Bills Collide at Once",
      "sub_niche": "banking_and_bnpl",
      "required_study_ids": ["PAY-09", "SAV-11"],
      "primary_bias_tags": ["bnpl_spending_spillover", "limited_attention", "overdraft_salience"],
      "seasonal_priority": "evergreen",
      "visual_hook": "Four tiny shopping clouds float effortlessly into a calendar, then stack into one storm cloud triggering an overdraft alarm.",
      "script_guardrails": [
        "Cite Di Maggio, Katz, and Williams (2022) (~16% adoption by 2021, ~30% persistent, ~+1.5% following-week spend, corroborated 18%-21% e-commerce revenue lift) and Stango & Zinman (2014) (>50% avoidable overdrafts, 60% thought enough money, UK FCA 25% cut via text alerts)."
      ]
    },
    {
      "episode_id": "ep005",
      "dir_slug": "ep005_checking_investments_daily",
      "status": "planned",
      "title_concept": "Why Checking Your Investments Every Day Makes You Earn Less",
      "sub_niche": "investing_biases",
      "required_study_ids": ["INV-07", "INV-04"],
      "primary_bias_tags": ["myopic_loss_aversion", "overtrading", "overconfidence"],
      "seasonal_priority": "evergreen",
      "visual_hook": "Split-screen characters: one panics at daily jagged red zigzags while the yearly-checker calmly watches a smooth climb.",
      "script_guardrails": [
        "Explain Barber and Odean (2000) 11.4% vs 17.9% gap with the modern caveat that 1990s commissions were ~3% per round trip plus ~1% spread.",
        "Never recommend specific stocks, ETFs, or brokerages as financial advice."
      ]
    },
    {
      "episode_id": "ep006",
      "dir_slug": "ep006_top_movers_herding",
      "status": "planned",
      "title_concept": "Why 'Top Movers' Lists on Trading Apps Pull Beginners Into Losses",
      "sub_niche": "investing_biases",
      "required_study_ids": ["INV-05", "INV-04"],
      "primary_bias_tags": ["attention_induced_herding", "overtrading", "app_design"],
      "seasonal_priority": "evergreen",
      "visual_hook": "Character sprints onto a rocket ship after the launch alert—just as the fuel gauge hits empty and drops.",
      "script_guardrails": [
        "Cite Barber et al. (2022) exact figures (-4.7% 20-day abnormal returns; -1.8% to -19.6% 1-month post-herding returns) with the scope caveat that effects concentrated in stocks under $1B market cap.",
        "Never name or critique live ticker symbols as investment advice."
      ]
    },
    {
      "episode_id": "ep007",
      "dir_slug": "ep007_sell_winners_hold_losers",
      "status": "planned",
      "title_concept": "Why Investors Sell Winners Early and Babysit Losing Stocks",
      "sub_niche": "investing_biases",
      "required_study_ids": ["INV-03", "INV-01", "INV-06"],
      "primary_bias_tags": ["disposition_effect", "loss_aversion", "sunk_cost_fallacy"],
      "seasonal_priority": "evergreen",
      "visual_hook": "Gardener character cuts down healthy green flowers early while tirelessly watering a dead weed.",
      "script_guardrails": [
        "Cite Odean (1998) 14.8% PGR vs 9.8% PLR, Tversky & Kahneman (1992) lambda ~= 2.25 with the meta-analysis caveat (1.3-1.96), and Arkes & Blumer (1985) theater ticket experiment."
      ]
    },
    {
      "episode_id": "ep008",
      "dir_slug": "ep008_house_money_trap",
      "status": "planned",
      "title_concept": "Why Winning Money Makes People Gamble Worse (The House Money Trap)",
      "sub_niche": "investing_biases",
      "required_study_ids": ["INV-08", "SAV-05"],
      "primary_bias_tags": ["house_money_effect", "break_even_effect", "mental_accounting"],
      "seasonal_priority": "evergreen",
      "visual_hook": "Character locks earned cash in an iron safe but tosses 'bonus chips' onto a shaky roulette wheel.",
      "script_guardrails": [
        "Cite Thaler & Johnson (1990) exact gamble rates (70%-82% after $30 win vs 43%-44% integrated; 54%-60% break-even after $30 loss vs 34%-39% after $9 loss) and Tversky & Kahneman (1981) 88% vs 46% lost bill/ticket framing."
      ]
    },
    {
      "episode_id": "ep009",
      "dir_slug": "ep009_hidden_checkout_fees",
      "status": "planned",
      "title_concept": "Why Hidden Checkout Fees Make You Buy Pricier Seats",
      "sub_niche": "pricing_traps",
      "required_study_ids": ["PRC-02", "PRC-03"],
      "primary_bias_tags": ["drip_pricing", "fee_salience", "tax_salience"],
      "seasonal_priority": "evergreen",
      "visual_hook": "Character crosses a bridge showing a low base ticket price, only for '+15% fee' bricks to drop from the ceiling right at checkout.",
      "script_guardrails": [
        "Include the PRC-02 scope caveat: StubHub experiment (2015) ran prior to the May 12, 2025 US FTC Junk Fees Rule (16 CFR Part 464).",
        "Cite exact +21% revenue, +14.1% purchase likelihood, +5.42% spend (PRC-02) and -8% shelf-tag demand drop (PRC-03)."
      ]
    },
    {
      "episode_id": "ep010",
      "dir_slug": "ep010_50_percent_more_free",
      "status": "planned",
      "title_concept": "Why '50% More Free' Tricks Your Brain Better Than '35% Off'",
      "sub_niche": "pricing_traps",
      "required_study_ids": ["PRC-05"],
      "primary_bias_tags": ["base_value_neglect", "bonus_pack_illusion", "unit_pricing"],
      "seasonal_priority": "evergreen",
      "visual_hook": "Two cereal boxes on a seesaw: the '50% More' label looks huge while simple unit-price math tips the scale to '35% Off.'",
      "script_guardrails": [
        "Cite Chen et al. (2012) exact 73% store unit-sales lift for '50% more free' (= 33.33% off) over '35% off', and include the high-price caveat (discounts won in lab tests: 4.0 vs 3.13 rating).",
        "Do not drift into the banned '50% off retail sales' cliché."
      ]
    },
    {
      "episode_id": "ep011",
      "dir_slug": "ep011_exact_odd_number_price",
      "status": "planned",
      "title_concept": "Why an Exact Odd-Number Price Beats a Round Price in Negotiations",
      "sub_niche": "pricing_and_real_estate",
      "required_study_ids": ["PRC-04", "PRC-01"],
      "primary_bias_tags": ["price_precision_effect", "left_digit_effect", "negotiation_anchoring"],
      "seasonal_priority": "evergreen",
      "visual_hook": "Buyer character chips away at a round '$364,000' block with a hammer, but backs off from an exact '$364,578' blueprint.",
      "script_guardrails": [
        "Use exact study example ($364,578 vs $364,000) and Long Island 0.17% per trailing zero metric (PRC-04), including the seller's-market counteroffer caveat.",
        "Include PRC-01 ~35% demand lift caveat (stronger for new items, weaker alongside 'Sale' cues)."
      ]
    },
    {
      "episode_id": "ep012",
      "dir_slug": "ep012_limit_12_quantity_anchor",
      "status": "planned",
      "title_concept": "Why 'Limit 12 Per Customer' Signs Double How Much You Buy",
      "sub_niche": "pricing_traps",
      "required_study_ids": ["PRC-08", "PRC-10"],
      "primary_bias_tags": ["purchase_quantity_anchoring", "incidental_price_anchoring"],
      "seasonal_priority": "evergreen",
      "visual_hook": "Character walks in for 3 soup cans, sees a 'Limit 12' sign, and leaves hugging a wobbly tower of 7 cans.",
      "script_guardrails": [
        "Cite Wansink et al. (1998) exact 3.3 vs 7.0 cans average.",
        "For Nunes & Boatwright (2004) PRC-10, state $7.29 bid at $10 sweatshirt and directional significant rise at $80—do not invent the unprinted $80-condition mean."
      ]
    },
    {
      "episode_id": "ep013",
      "dir_slug": "ep013_zero_price_penny_flip",
      "status": "planned",
      "title_concept": "Why One Single Penny Flips Logical Buyers Into Emotional Grabbers",
      "sub_niche": "pricing_and_freemium",
      "required_study_ids": ["PRC-07"],
      "primary_bias_tags": ["zero_price_effect", "free_shipping_trap", "freemium"],
      "seasonal_priority": "evergreen",
      "visual_hook": "Scale balancing a luxury truffle vs. a basic candy flips upside down the instant the 1c tag turns into a glowing 'FREE!' sign.",
      "script_guardrails": [
        "Cite Shampanier, Mazar, and Ariely (2007) exact MIT results: 73% Lindt / 27% Hershey's at 15c vs 1c flipping to 69% Hershey's / 31% Lindt at 14c vs free."
      ]
    }
  ]
}
```

---

## File 3/3: `config/topic_roadmap/ep014_ep025.json` (`ep014` to `ep025`)

```json
{
  "shard_id": "ep014_ep025",
  "episodes": [
    {
      "episode_id": "ep014",
      "dir_slug": "ep014_discount_placebo_effect",
      "status": "planned",
      "title_concept": "Why Big Discounts Can Make Identical Products Feel Worse",
      "sub_niche": "consumer_psychology",
      "required_study_ids": ["PRC-06"],
      "primary_bias_tags": ["marketing_placebo_effect", "price_expectation", "perceived_efficacy"],
      "seasonal_priority": "evergreen",
      "visual_hook": "Two characters drink from identical bottles—one paid full price and zips through puzzles, while the discount drinker yawns and slows down.",
      "script_guardrails": [
        "Cite Shiv, Carmon, and Ariely (2005) SoBe Adrenaline Rush ($1.89 vs $0.89) exact stats: Exp. 1 F(1,120) = 34.7, p < 0.0001; workout fatigue 4.5 vs 3.7 (p < 0.10); 0% believed price affected them."
      ]
    },
    {
      "episode_id": "ep015",
      "dir_slug": "ep015_choice_overload_24_vs_6",
      "status": "planned",
      "title_concept": "Why 24 Choices Freeze Shoppers While 6 Choices Close the Sale",
      "sub_niche": "retail_and_retirement",
      "required_study_ids": ["PRC-09", "SAV-03"],
      "primary_bias_tags": ["choice_overload", "default_bias", "decision_paralysis"],
      "seasonal_priority": "evergreen",
      "visual_hook": "Character happily picks from a 6-jar stand, then collapses in brain-fog facing a towering 24-jar (and retirement fund) wall.",
      "script_guardrails": [
        "Include the PRC-09 replication caveat: 2010 and 2015 meta-analyses show the effect is near zero on average and appears mainly when options are complex or buyers are unsure.",
        "Cite Iyengar & Lepper (2000) 60% vs 40% stop rate, 3% vs ~30% buy rate, and Madrian & Shea (2001) 49% (37% new hires) -> 86% automatic 401(k) jump."
      ]
    },
    {
      "episode_id": "ep016",
      "dir_slug": "ep016_unlimited_flat_rate_bias",
      "status": "planned",
      "title_concept": "Why 'Unlimited' Plans Keep Customers Happily Overpaying",
      "sub_niche": "subscriptions_billing_fintech",
      "required_study_ids": ["PAY-07", "PAY-05"],
      "primary_bias_tags": ["flat_rate_bias", "taxi_meter_effect", "overconfidence"],
      "seasonal_priority": "evergreen",
      "visual_hook": "Character pays extra to smash an imaginary ticking taxi meter above their phone, even though they barely use half the plan.",
      "script_guardrails": [
        "Cite Lambrecht & Skiera (2006) exact stats: 48.1% flat-rate bias vs 8.5% pay-per-use bias over 3 months (29.3% vs <1% 5-month persistence), 141%-182% short-term profit lift with no extra churn vs 340%-1,040% churn lift under pay-per-use bias."
      ]
    },
    {
      "episode_id": "ep017",
      "dir_slug": "ep017_bill_shock_overconfidence",
      "status": "planned",
      "title_concept": "Why 'Bill Shock' Hits Even When You Read the Contract",
      "sub_niche": "billing_and_telecom",
      "required_study_ids": ["PAY-08", "SAV-11"],
      "primary_bias_tags": ["usage_overconfidence", "overprecision", "limited_attention"],
      "seasonal_priority": "evergreen",
      "visual_hook": "Confident character draws a flat line for next month's usage—then one surprise spike triggers a trapdoor of overage charges.",
      "script_guardrails": [
        "Cite Grubb & Osborne (2015) student cellular tariff analysis (overprecision + balance inattention; Grubb 2015 JEP $45 overvaluation illustration) paired with Stango & Zinman (2014) balance-alert salience."
      ]
    },
    {
      "episode_id": "ep018",
      "dir_slug": "ep018_gift_cards_play_money",
      "status": "planned",
      "title_concept": "Why Gift Cards and Store Credits Feel Like Play Money",
      "sub_niche": "digital_payments",
      "required_study_ids": ["PAY-03", "PAY-04", "PAY-01"],
      "primary_bias_tags": ["monopoly_money_effect", "pain_of_paying", "payment_coupling"],
      "seasonal_priority": "evergreen",
      "visual_hook": "Character guards real banknotes tightly, then throws Monopoly-style store vouchers at impulse snacks without blinking.",
      "script_guardrails": [
        "Avoid the banned 'tap-to-pay contactless spending' cliché—focus on gift cards, store credits, scrip, and payment coupling.",
        "Include PAY-01 caveat (PAY-02 2024 meta-analysis Hedges' g = 0.135 shows real-world cashless gap is much smaller and shrinking) and state PAY-04 directionally without inventing an unprinted vice-share %."
      ]
    },
    {
      "episode_id": "ep019",
      "dir_slug": "ep019_neighbor_windfall_bankruptcy",
      "status": "planned",
      "title_concept": "Why Your Neighbor's Windfall Can Push Your Street Toward Bankruptcy",
      "sub_niche": "status_and_debt",
      "required_study_ids": ["STS-03", "STS-04"],
      "primary_bias_tags": ["contagious_bankruptcy", "keeping_up_with_the_joneses", "visible_durables"],
      "seasonal_priority": "evergreen",
      "visual_hook": "One house gets a shiny new car; dominoes of 'Debt' flags tip down the block on visible driveways only.",
      "script_guardrails": [
        "Cite Agarwal, Mikhed, and Scholnick (2020) Canadian data (C$100,000 win -> ~11% neighbor bankruptcy rise, up to 14% working-paper margin, visible houses/cars only, zero effect on furniture or ~200 houses away) and Kuhn et al. (2011) Dutch Postcode Lottery (~7 pp car purchase jump, half-year newer car)."
      ]
    },
    {
      "episode_id": "ep020",
      "dir_slug": "ep020_platinum_card_signaling",
      "status": "planned",
      "title_concept": "Why People Pay Extra Just for the Word 'Platinum' on Identical Cards",
      "sub_niche": "banking_and_status",
      "required_study_ids": ["STS-01", "STS-06"],
      "primary_bias_tags": ["conspicuous_status_signaling", "positional_income_bias"],
      "seasonal_priority": "evergreen",
      "visual_hook": "Two characters hold cards with identical perks inside, yet a queue forms for the shiny metallic label at checkout.",
      "script_guardrails": [
        "Cite Bursztyn et al. (2018) 13.7% identical benefits upgrade vs 21.0% Platinum (22.0% pooled, p = 0.004; ~25% price discount equivalent; self-esteem boost reduced demand) and Solnick & Hemenway (1998) ~50% positional income vs 14%-18% vacation time.",
        "Do not drift into the banned 'luxury brand waitlists' cliché."
      ]
    },
    {
      "episode_id": "ep021",
      "dir_slug": "ep021_coworker_pay_asymmetry",
      "status": "planned",
      "title_concept": "Why Finding Out Your Coworker's Pay Only Hurts—and Never Helps",
      "sub_niche": "career_and_status",
      "required_study_ids": ["STS-07", "STS-08", "STS-02"],
      "primary_bias_tags": ["asymmetric_salary_comparison", "relative_earnings", "hedonic_adaptation"],
      "seasonal_priority": "evergreen",
      "visual_hook": "Seeing a higher paycheck next door drops the character's mood bar immediately; seeing a lower one barely moves the needle.",
      "script_guardrails": [
        "Cite Card et al. (2012) UC experiment (~25% -> >50% website usage, 80% checked own department, below-median drop with zero above-median gain), Luttmer (2005) observational caveat, and Di Tella et al. (2010) 65% 4-year income happiness fade vs intact status gain.",
        "Avoid the banned 'raises disappearing / lifestyle creep' cliché framing."
      ]
    },
    {
      "episode_id": "ep022",
      "dir_slug": "ep022_money_stress_bandwidth_tax",
      "status": "planned",
      "title_concept": "Why Money Stress Quietly Steals Your Focus (and Causes Costly Mistakes)",
      "sub_niche": "scarcity_and_banking",
      "required_study_ids": ["STS-05", "SAV-11"],
      "primary_bias_tags": ["cognitive_bandwidth_tax", "financial_scarcity", "overdraft_salience"],
      "seasonal_priority": "evergreen",
      "visual_hook": "Character's brain RAM fills up with floating 'Car Repair' pop-ups, causing them to miss an obvious overdraft alert right ahead.",
      "script_guardrails": [
        "MUST include the STS-05 replication caveat: larger 2018-2021 replication projects did not consistently replicate the New Jersey mall priming effect.",
        "Pair with Tamil Nadu pre/post-harvest farmer study (464 farmers, 54 villages) and Stango & Zinman (2014) / UK FCA text-alert evidence."
      ]
    },
    {
      "episode_id": "ep023",
      "dir_slug": "ep023_separate_bank_buckets",
      "status": "planned",
      "title_concept": "Why Separate Bank Buckets Protect Savings Better Than One Big Account",
      "sub_niche": "saving_and_accounting",
      "required_study_ids": ["SAV-08", "SAV-06", "SAV-05"],
      "primary_bias_tags": ["mental_earmarking", "partitioning", "category_budgeting", "mental_accounting"],
      "seasonal_priority": "evergreen",
      "visual_hook": "Character easily scoops cash out of one big glass jar, but stops dead when looking at a sealed envelope labeled with a family photo.",
      "script_guardrails": [
        "Cite Soman & Cheema (2011) 1 vs 2 sealed envelopes + child photos (follow-up replication: 8.46% vs 6.90%, p < 0.005), Hastings & Shapiro (2013) gasoline ~1.4 pp shift vs 0.02 pp rational prediction, and Tversky & Kahneman (1981) 88% vs 46%."
      ]
    },
    {
      "episode_id": "ep024",
      "dir_slug": "ep024_future_self_stranger",
      "status": "planned",
      "title_concept": "Why Your Brain Treats Your Retired Self Like a Complete Stranger",
      "sub_niche": "saving_and_retirement",
      "required_study_ids": ["SAV-09", "SAV-03"],
      "primary_bias_tags": ["future_self_continuity", "default_bias", "retirement_saving"],
      "seasonal_priority": "evergreen",
      "visual_hook": "Young character ignores a blurry silhouette labeled 'Future You,' until a VR mirror turns it into their own aged face.",
      "script_guardrails": [
        "Cite Hershfield et al. (2011) Study 4 working adults (6.17% vs 4.41% retirement allocation; emotional rendering +1.56 pp, d = 0.771, p = 0.023) and Madrian & Shea (2001) automatic enrollment (49%/37% -> 86%)."
      ]
    },
    {
      "episode_id": "ep025",
      "dir_slug": "ep025_commitment_savings_lock",
      "status": "planned",
      "title_concept": "Why Locking Your Own Money Beats Relying on Willpower",
      "sub_niche": "saving_and_habits",
      "required_study_ids": ["SAV-10", "SAV-04"],
      "primary_bias_tags": ["commitment_savings", "pre_commitment", "self_control_devices"],
      "seasonal_priority": "evergreen",
      "visual_hook": "Character ties themselves to a ship mast (Odysseus style) while siren icons of flash deals float harmlessly past a locked savings box.",
      "script_guardrails": [
        "Include both caveats: Ashraf, Karlan, and Yin (2006) Philippines SEED RCT (+81% offered, +300% openers at 12 months, but 10% active use and statistically insignificant +33% at 2.5 years) and Thaler & Benartzi (2004) SMarT (3.5% -> 13.6% over 40 months, voluntary enrollment rather than RCT)."
      ]
    }
  ]
}
```

---

### Final Migration Completion Summary (All 8 Batches Complete)

- **Total Generated Files:** **37 files** across 8 batches:
  - **Root & Cloud Bootstrap (2):** `AGENTS.md`, `.agents/environment.json`
  - **Flat `.agents/rules/*.md` (8):** `00_repo_engineering_guardrails.md`, `01_writer_hook.md`, `02_storyboard_visuals.md`, `03_audio_tts_mastering.md`, `06_youtube_packager.md`, `08_critic_audit.md`, `09_compliance_monetization_gate.md`, `10_kaggle_ci_render_ops.md` *(every file strictly `< 10 KB`, exact `snake_case` YAML triggers, ~15% always-on budget)*
  - **Progressive-Disclosure Skills (3):** `.agents/skills/{scene-compiler,tts-adapter,ci-smoke-render}/SKILL.md`
  - **Declarative Configs & Draft 2020-12 Schemas (9):** `config/{channel_profile,visual_style,voice_profile,pacing_rules}.json` + 5 schemas in `config/schemas/*.schema.json`
  - **Sharded Study Bank (6):** `config/study_bank/{index,studies_01..05}.json` *(all 49 verified studies + 2 supplemental notes, every shard strictly `< 16 KB`)*
  - **Sharded Topic Roadmap (3):** `config/topic_roadmap/{defaults,ep001_ep013,ep014_ep025}.json` *(all 25 evergreen topics `ep001`–`ep025`, every shard strictly `< 16 KB`)*
  - **On-Demand Playbooks & Engineering Specs (6):** `docs/{antigravity_cloud_playbook,ypp_policy_appeals_mla_guide,script_templates_and_act3_examples,pipeline_architecture_and_bootstrap}.md`, `scripts/PIPELINE_SPEC.md`, `tests/TEST_CONTRACT.md`
- **Conflict Resolution Integrity:** All **25/25** locked decisions (`CONFLICT-01` through `CONFLICT-25`) enforced cleanly with **0 orphaned IDs** across all 154 extracted Step 1 items and **0 broken path references**.