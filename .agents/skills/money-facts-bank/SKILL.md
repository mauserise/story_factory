---
name: money-facts-bank
description: Selects, verifies, and tracks unused everyday Money Psychology traps and behavioral finance studies from config/facts_bank.json for ep06+ episodes and Shorts/Reels. Use during Step 1/Step 2 topic framing, concept validation, or Shorts hook ideation to pull 1 unused verified fact and mark used_in after production. Don't use for writing full episode scripts or visual scenes (use new-episode instead), designing 16:9 thumbnail prompts (use thumbnail-prompt-architect instead), or cutting vertical clips from finished episodes (use shorts-repurposer instead).
---

# Skill: Money Facts Bank (`config/facts_bank.json`)

Use `config/facts_bank.json` as the verified, `$0.00/month` behavioral-finance topic reservoir for `ep06+` Money Psychology explainers and Shorts/Reels hooks.

> **Black-Box CLI Policy:** Run repository validator tools as black-box CLIs (`python3 scripts/validate_build.py --help` to inspect flags) rather than reading script source code into context.

## Strict Guardrails
- **Strict `$0.00/month` Budget:** Zero paid research APIs, paid journal paywalls, or paid databases. Rely only on verified, publicly documented behavioral-finance studies and transparent everyday arithmetic.
- **One Unused Primary Entry Per Episode:** Pick exactly **1 entry** where `"used_in": null` as the core episode engine (or combine at most 2 closely related unused entries only if explicitly requested in `01_brief.md`). Never reuse an entry whose `used_in` is already set.
- **Mandatory `ep07+` 4-Fact Research Pack (Pre-Draft Gate):** For every `ep07+` long-form episode, compiling 1 entry from `facts_bank.json` is NOT enough. Before drafting `02_story_draft.md`, you MUST assemble a verified **4-Fact Research Pack** inside `01_brief.md` consisting of:
  1. **Fact 1 (Primary Mechanism):** The locked unused entry from `config/facts_bank.json` (anchors Block 2's single everyday math example + Block 3's core mechanism).
  2. **Facts 2–4 (3 Distinct Supporting Studies / Real-World Cases):** Three separate, publicly verifiable behavioral-finance experiments, corporate/real-world cases, or counter-intuitive studies (e.g., lab experiment -> corporate/real-world case -> counter-intuitive third study) mapped to Block 4 (~180 words each) so every 90–120s delivers genuinely new evidence without looping Block 2's math.
- **Protected Episodes (`ep01`–`ep06`):** Never modify `episodes/ep01_*`–`episodes/ep06_*` and never add duplicate topics already covered by `ep02` (status/Diderot), `ep03` (`$12` daily leaks), `ep04` (lifestyle creep / raises disappearing), `ep05` (tap-to-pay / pain of paying), or `ep06` (free shipping / zero-price trap).

## Required Schema (`config/facts_bank.json`)
Every object inside `facts[]` MUST include all 10 keys:
- `id`: unique `kebab-case` identifier
- `topic`: concise everyday trap name
- `mechanism`: plain-English psychological mechanism (zero academic bloat)
- `source_or_basis`: real published author(s), year, journal, or public agency report
- `everyday_moment`: hyper-specific, relatable micro-scene the viewer recognizes in 2 seconds
- `concrete_math_or_truth`: verifiable dollar math or published percentage (double-check every figure)
- `practical_fix`: 1 concrete, zero-cost habit or rule viewers can apply today
- `long_form_angle`: packaging-ready `~9 min` 16:9 episode angle
- `short_reels_hook`: punchy `1–2s` scroll-stop hook line for Shorts/Reels
- `used_in`: `null` until assigned and shipped, then `"epXX_<slug>"`

## 5-Step Usage Workflow
1. **Select an Unused Primary Trap (Step 1 / Step 2):**
   - Inspect `config/facts_bank.json` and filter strictly for entries with `"used_in": null`.
   - Present 2–3 candidate unused entries (matching the user's Stepping Stone problem) during Step 1 clarification or Step 2 (`00_channel_strategy_filter.md`), then lock **1 primary entry**.
2. **Compile the `ep07+` 4-Fact Research Pack (Before `02_story_draft.md`):**
   - Pair the locked primary `facts_bank.json` entry with **3 distinct, verified supporting studies/real-world cases** (publicly documented experiments, real company pricing/behavior cases, or agency datasets; strictly `$0.00` sources).
   - Assign each of the 4 facts to its own block (Primary Mechanism -> Block 2/3; 3 Supporting Studies/Cases -> Block 4a/4b/4c) and pre-assign **3 fresh everyday scenarios** for Block 5's actionable rules so Block 2's example and dollar math are stated **ONCE** and never repeated.
3. **Verify All Math & Citations Before Scripting (Zero Fabrication):**
   - Recalculate every dollar figure, percentage, and annual total in `concrete_math_or_truth` and in all 3 supporting cases (e.g., weekly x 50–52, monthly x 12, loan interest totals) before inserting them into `01_brief.md` or `00_packaging_lock.json`.
   - Confirm every `source_or_basis` and supporting case names a real study/company/report — never replace them with vague `"studies show"` phrasing or invented statistics.
4. **Wire Into Packaging & Script (Steps 3–4):**
   - Feed `long_form_angle` + `everyday_moment` into `00_packaging_lock.json` (`locked_title`, `expectation_contract`).
   - Feed `source_or_basis` + `concrete_math_or_truth` into `exceed_mechanism` (`0:05–0:20` Input Bias proof).
   - Follow the 6-Block 10-Minute Blueprint (`01_writer_hook.md`): state `everyday_moment` + math ONCE in Block 2, unpack 2 distinct mechanisms in Block 3, deliver all 3 supporting cases in Block 4, and apply `practical_fix` + 2 complementary rules to **fresh** everyday scenarios in Block 5.
5. **Mark `used_in` After Production & Validate:**
   - Only AFTER the episode passes final QA (`episodes/epXX_<slug>` complete), update that entry's `"used_in"` from `null` to `"epXX_<slug>"` in `config/facts_bank.json`.
   - Verify schema and episode compliance with the black-box CLI:
     ```bash
     python3 scripts/validate_build.py episodes/epXX_<slug> --check --strict-thumbnails
     ```
   - Never leave duplicate `id`s, missing keys, or fewer than 20 entries in `config/facts_bank.json`.
