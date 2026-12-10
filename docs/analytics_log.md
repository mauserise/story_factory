# Channel Analytics & Episode QA Log
Update QA verdict pre-upload and YouTube metrics 48 hours after publishing each episode. Every 3 episodes, audit patterns via `05_growth_analyst.md` and refine `docs/youtube_packaging_playbook.md`.

## Episode Audit Template (Ep06+ Cross-Platform & Funnel)
- **`epXX_slug` (`[ON-NICHE: Stepping Stone #]` | Fact ID: `<facts_bank_id>`):**
  - **YT Long (48h / 30d):** CTR `%` | 30s Retention `%` | AVD `%` | RPM `$` | Impressions `N` (or `N/A - pending`).
  - **YT Shorts (Companion Clips):** Engaged Views `%` | Avg Views `N` (or `N/A`).
  - **IG Reels (Companion Clips):** 3s Skip Rate `%` | Saves `N` | DM Shares `N` (or `N/A`).
  - **Funnel EPM (`$0` Stack):** Lead-Magnet Clicks `N` | Payhip/Gumroad Toolkit Conversions `N` (`$`) | EPM `$/1k views` (or `N/A`).
  - **QA Verdict:** `PASS` / `FAIL` (note any triggered gate or rule ID).
  - **Top Production Failures:** Concise root causes (pacing, character drift, TTS, artifacts, sync).
  - **What Worked:** Repeatable retention, packaging, funnel, or visual mechanics to double down on.
  - **Rules Updated:** Concrete rule/validator changes or `None`.

## Completed 3-Episode QA Baseline (`ep01`–`ep03`)

- **`ep01_how_humans_invented_clocks` (`[OFF-NICHE / LEGACY]`):**
  - **YouTube Metrics:** `N/A - no impressions yet` (legacy topic; use production learnings only, ignore topic for Money Psychology strategy).
  - **QA Verdict:** FAIL (`[R-44]` Dual-Mirror, `[R-45]` 4–6s static intro, `[R-26]` 9s static hold).
  - **Top Production Failures:** TTS decimal-comma corruption (`32.768`), leaked debug scene numbers & uncut grid, no BGM/SFX, no progress counter, missing Input Bias/Personal Why/Twist.
  - **What Worked:** `23s` intro (`<=30s`), Multi-Quest intermediate payoffs, zero mid-roll subscribe filler.
  - **Rules Updated:** Fixed in `HEAD` + `sanitize_text` & validator gates in this patch.

- **`ep02_faking_rich_neighbor` (`[ON-NICHE: Money Psychology]`):**
  - **YouTube Metrics:** `N/A - no impressions yet`.
  - **QA Verdict:** FAIL (`[R-44]` Dual-Mirror, `[R-45]` 4s static intro).
  - **Top Production Failures:** Generic title lacking audience filter/benefit; 76% problem dump before solutions; secondary character drift (Maya x4, Derek); TTS glitches (`Maya`->`Meyer`, `Denis Diderot`, `automatic`); zero BGM/SFX; no progress counter; garbled `2D°` tag.
  - **Rules Updated:** Strategy filter locked, named `@CHAR_REF`, Post-TTS Audio QA, Multi-Quest, Progress Counter, Audio cues.

- **`ep03_hidden_money_leaks` (`[ON-NICHE: Money Psychology]`):**
  - **YouTube Metrics:** `N/A - no impressions yet`.
  - **QA Verdict:** FAIL (`[R-44]` Dual-Mirror, `[R-48]` 13s mid-roll subscribe pause + filler).
  - **Top Production Failures:** 34s intro; 81% problem dump; main character (Nora) morphed 6+ times; script-vs-screen number mismatch (`$80` vs `$30`); AI corner icon artifact & garbled text (`$0.00` Bank Log, `Cereal peex`); vague Input Bias (`"Bank studies prove..."`); TTS glitch (`vegetables`); zero BGM/SFX.
  - **Rules Updated:** Hard CTA ban, `<=30s` intro, concrete Input Bias, named `@CHAR_REF`, script-vs-CSV hard block, Post-TTS Audio QA, Steps 6–7 artifact sweep.

## Standalone `16:9` Pipeline Episodes (`ep04`–`ep05` & `ep06+` Hardening)

- **`ep04_why_raises_disappear` (`[ON-NICHE: Stepping Stone #3 — Income Growth Paradox]`):**
  - **YouTube Metrics (48h):** `N/A - pending`.
  - **QA Verdict:** `PASS (0 errors, 0 warnings)` — 166 scenes (`136` standalone 16:9 static + `30` offline `motion/*.html`), `1,613` words (`~10.69m` est.), `flow_batch_scenes.txt` synced, end-only CTA on final scene.
  - **Top Production Failures:** Slightly long runtime (`10.69m` vs. tighter `~9m` target) and cast roster predated the strict `ep06+` pure-white-skin & cast-allowlist lock.
  - **What Worked:** First standalone `16:9` scene compilation (`05_scene_prompts.md` + `flow_batch_scenes.txt`), named cast (`Leo`, `Clara`, `Doctor Grant`, `Dealer`) + `@CHAR_REF_BG` (12 scenes), zero `>=4s` static holds, 30 self-contained SVG motion scenes.
  - **Rules Updated:** Promoted `Leo`, `Clara`, `Doctor Grant`, and `Dealer` into the locked 9-character global cast (`config/character_cast.json`) and established `~9 min` (`1,250–1,450` words) pacing discipline for `ep06+`.

- **`ep05_tap_to_pay_trap` (`[ON-NICHE: Stepping Stone #2/#4 — Pain-of-Paying & Frictionless Spending]`):**
  - **YouTube Metrics (48h):** `N/A - pending`.
  - **QA Verdict:** `PASS (0 errors, 0 warnings)` — 150 scenes (`120` standalone 16:9 static + `30` offline `motion/*.html`, `43.3%` front-loaded in `0:00–2:00`), `1,358` words (`~8.98m` est.), `flow_batch_scenes.txt` synced, end-only CTA on final scene.
  - **Top Production Failures:** Minor background-human skin-tone drift risk noted pre-`ep06+` lock; `ep06+` hardening added mandatory `@CHAR_REF_BG` + pure-white-skin enforcement and validator false-positive fixes (`peers` verb, Doctor Grant alias, mid-roll CTA, `motion/*.html`, `flow_batch_scenes.txt` body sync).
  - **What Worked:** Tight `~9.0m` runtime (`1,358` words), strong 80/20 `motion/*.html` front-loading (`13/30` in first 2 min), clean locked cast (`Sam`, `Claire`, `Victor`, `Ben`, `Hannah`) + `@CHAR_REF_BG` (9 scenes).
  - **Rules Updated:** Hard-locked 9-character global cast + `@CHAR_REF_BG` + pure white skin invariant (`ep06+`), permanent Interest & Practicality Gate (`~9 min`, `60–90s` pattern interrupts, conflict-before-fact), and `--check` / `--strict-thumbnails` validator gates.

## 48-Hour YouTube Metrics Snapshot Table

| Episode | Publish Date | Chosen Title | Formula Used | 48h CTR (%) | 30s Retention (%) | AVD (%) | RPM ($) | Verdict & Actionable Lesson |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `ep01_how_humans_invented_clocks` | Legacy | (Off-Niche Legacy) | - | N/A | N/A | N/A | N/A | Production baseline only; ignore topic for Money Psychology strategy. |
| `ep02_faking_rich_neighbor` | Pending | Why The Flashiest House on Your Street Is Usually Broke | Status Trap | N/A | N/A | N/A | N/A | QA FAIL pre-hardening; fixed via strategy lock, named `@CHAR_REF`, Post-TTS QA. |
| `ep03_hidden_money_leaks` | Pending | The Hidden $12 Habits Quietly Draining Your Paycheck | Hidden Leaks | N/A | N/A | N/A | N/A | QA FAIL pre-hardening; fixed via CTA ban, concrete Input Bias, sync & artifact gates. |
| `ep04_why_raises_disappear` | Pending | Why a $15,000 Raise Leaves You Broke (And How to Keep It) | Income Growth Paradox | N/A | N/A | N/A | N/A | QA PASS (`16:9` standalone + `flow_batch_scenes.txt`); keep `ep06+` tighter at `~9 min`. |
| `ep05_tap_to_pay_trap` | Pending | Why Tap-to-Pay Quietly Drains $3,900 a Year (3 Fixes) | Hidden Leaks + System | N/A | N/A | N/A | N/A | QA PASS (`8.98m`, `43%` front-loaded motion); template benchmark for `ep06+` cast/skin lock. |

## Cross-Platform & `$0` Funnel KPI Snapshot (`ep06+`)

| Episode | Fact ID (`facts_bank.json`) | YT Shorts Engaged Views (%) | IG Reels 3s Skip Rate (%) | IG Reels Saves | IG Reels DM Shares | Lead-Magnet Clicks | Toolkit Conversions (`$`) | Funnel EPM (`$/1k`) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| *(ep06+ pending)* | - | - | - | - | - | - | - | - |
