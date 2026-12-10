---
name: money-facts-bank
description: Selects, verifies, and tracks unused everyday Money Psychology traps and behavioral finance studies from config/facts_bank.json for ep06+ episodes and Shorts/Reels. Use during Step 1/Step 2 topic framing, concept validation, or Shorts hook ideation to pull 1 unused verified fact and mark used_in after production. Don't use for writing full episode scripts or visual scenes (use new-episode instead), designing 16:9 thumbnail prompts (use thumbnail-prompt-architect instead), or cutting vertical clips from finished episodes (use shorts-repurposer instead).
---

# Skill: Money Facts Bank (`config/facts_bank.json`)

Use `config/facts_bank.json` as the verified, `$0.00/month` behavioral-finance topic reservoir for `ep06+` Money Psychology explainers and Shorts/Reels hooks.

> **Black-Box CLI Policy:** Run repository validator tools as black-box CLIs (`python3 scripts/validate_build.py --help` to inspect flags) rather than reading script source code into context.

## Strict Guardrails
- **Strict `$0.00/month` Budget:** Zero paid research APIs, paid journal paywalls, or paid databases. Rely only on verified, publicly documented behavioral-finance studies and transparent everyday arithmetic.
- **One Unused Entry Per Episode:** Pick exactly **1 entry** where `"used_in": null` as the core episode engine (or combine at most 2 closely related unused entries only if explicitly requested in `01_brief.md`). Never reuse an entry whose `used_in` is already set.
- **Protected Episodes (`ep01`–`ep05`):** Never modify `episodes/ep01_*`–`episodes/ep05_*` and never add duplicate topics already covered by `ep02` (status/Diderot), `ep03` (`$12` daily leaks), `ep04` (lifestyle creep / raises disappearing), or `ep05` (tap-to-pay / pain of paying).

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

## 4-Step Usage Workflow
1. **Select an Unused Trap (Step 1 / Step 2):**
   - Inspect `config/facts_bank.json` and filter strictly for entries with `"used_in": null`.
   - Present 2–3 candidate unused entries (matching the user's Stepping Stone problem) during Step 1 clarification or Step 2 (`00_channel_strategy_filter.md`), then lock **1 primary entry**.
2. **Verify All Math & Citations Before Scripting (Zero Fabrication):**
   - Recalculate every dollar figure, percentage, and annual total in `concrete_math_or_truth` (e.g., weekly x 50–52, monthly x 12, loan interest totals) before inserting it into `01_brief.md` or `00_packaging_lock.json`.
   - Confirm `source_or_basis` names a real study/report — never replace it with vague `"studies show"` phrasing or invented statistics.
3. **Wire Into Packaging & Script (Steps 3–4):**
   - Feed `long_form_angle` + `everyday_moment` into `00_packaging_lock.json` (`locked_title`, `expectation_contract`).
   - Feed `source_or_basis` + `concrete_math_or_truth` into `exceed_mechanism` (`0:05–0:20` Input Bias proof).
   - Anchor Quest 1 in `everyday_moment`, explain `mechanism` via conflict-before-fact storytelling, and deliver `practical_fix` as a concrete real-world takeaway.
4. **Mark `used_in` After Production & Validate:**
   - Only AFTER the episode passes final QA (`episodes/epXX_<slug>` complete), update that entry's `"used_in"` from `null` to `"epXX_<slug>"` in `config/facts_bank.json`.
   - Verify schema and episode compliance with the black-box CLI:
     ```bash
     python3 scripts/validate_build.py episodes/epXX_<slug> --check --strict-thumbnails
     ```
   - Never leave duplicate `id`s, missing keys, or fewer than 20 entries in `config/facts_bank.json`.
