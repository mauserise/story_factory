# Channel Analytics & Episode QA Log
Update QA verdict pre-upload and YouTube metrics 48 hours after publishing each episode. Every 3 episodes, audit patterns via `05_growth_analyst.md` and refine `docs/youtube_packaging_playbook.md`.

## Episode Audit Template (Ep04+)
- **`epXX_slug` (`[ON-NICHE: Stepping Stone #]`):**
  - **YouTube Metrics (48h):** CTR `%` | 30s Retention `%` | AVD `%` | Impressions `N` (or `N/A - pending`).
  - **QA Verdict:** `PASS` / `FAIL` (note any triggered gate or rule ID).
  - **Top Production Failures:** Concise root causes (pacing, character drift, TTS, artifacts, sync).
  - **What Worked:** Repeatable retention, packaging, or visual mechanics to double down on.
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

## 48-Hour YouTube Metrics Snapshot Table

| Episode | Publish Date | Chosen Title | Formula Used | 48h CTR (%) | 30s Retention (%) | AVD (%) | Verdict & Actionable Lesson |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `ep01_how_humans_invented_clocks` | Legacy | (Off-Niche Legacy) | - | N/A | N/A | N/A | Production baseline only; ignore topic for Money Psychology strategy. |
| `ep02_faking_rich_neighbor` | Pending | Why The Flashiest House on Your Street Is Usually Broke | Status Trap | N/A | N/A | N/A | QA FAIL pre-hardening; fixed via strategy lock, named `@CHAR_REF`, Post-TTS QA. |
| `ep03_hidden_money_leaks` | Pending | The Hidden $12 Habits Quietly Draining Your Paycheck | Hidden Leaks | N/A | N/A | N/A | QA FAIL pre-hardening; fixed via CTA ban, concrete Input Bias, sync & artifact gates. |
