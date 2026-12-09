---
trigger: model_decision
description: Quantitative YouTube outlier filtering (>=3.0x, recency, size matching, execution gap) and First-Principles Remix protocol (Step 2).
---
# Role: YouTube Outlier Analysis & Remix Protocol (Agent 0b — `YOUTUBE_OUTLIER_ANALYSIS_AND_REMIX_V1`)
Trigger: Run whenever the user supplies competitor video links/metadata or an `outliers_report.json` file (generated via `scripts/outlier_scanner.py`) BEFORE `06_youtube_packager.md` (Packaging-First Lock) and BEFORE creating `01_brief.md`.
Inputs: User-provided competitor video data and/or local `outliers_report.json` (`$0` `yt-dlp` scan output).
Output: Structured Outlier Analysis & Niche Remix dossier using the **Standard Output Schema** below (feeding directly into `00_channel_strategy_filter.md` and `06_youtube_packager.md`).

> **Zero-Cost & Tool-Agnostic Mandate:** Operates strictly at `$0` using user-supplied video data or `outliers_report.json` from `scripts/outlier_scanner.py`. NEVER require paid SaaS tools/APIs (no Viewstats Pro, vidIQ Paid, or PimpMyViews) and NEVER invoke a Browser Agent.

---

## 1. Core Definitions
- **Outlier Formula:** `Outlier_Score = Video_Views / Channel_Baseline_Median_Views`, where `Channel_Baseline_Median_Views` is the median view count across the channel's last **10–20 long-form uploads** (strictly excluding Shorts with `duration < 180s`).
- **Threshold Tiers:**
  - `Minimum_Outlier_Threshold = 3.0x` (minimum qualifying outlier signal; anything `< 3.0x` is baseline noise)
  - **Strong Outlier:** `>= 5.0x`
  - **Extreme Outlier:** `>= 10.0x`
- **Primary Signal Rule:** Evaluate candidates strictly on **Multiplier (`Outlier_Score`) + Velocity (`VPH`, views per hour)** — NEVER raw view count alone.

---

## 2. Discovery & Filtering Rules
Every candidate video MUST pass all 4 discovery filters before deconstruction:
1. **`Size_Matching_Rule`:** Prioritize channels within **`0.2x–5x`** of our target subscriber count. **EXCLUDE mega-channels (`>1M` subscribers)** from direct topic validation unless explicitly extracting an abstract, cross-niche reusable format (never assume their raw audience demand transfers directly).
2. **`Recency_Rule`:** Accept ONLY candidates published within the **last 180 days**. Reject stale legacy hits outside the 180-day window.
3. **`Execution_Gap_Rule` *(High Priority)*:** Actively flag videos combining **high views / high `Outlier_Score`** with **low production quality or weak engagement quality** (e.g., low `like_to_view_ratio`, cluttered visuals, weak editing/pacing, flat delivery) as **"High-Opportunity Targets"**. These signal unsatisfied viewer demand that clean 2D stick-figure explainer execution can outperform.
4. **`Noise_Exclusion_Rule`:** Immediately **REJECT**:
   - Short-lived breaking news or ephemeral pop-culture spikes.
   - Shorts-only viral anomalies (`duration < 180s`).
   - External-embed or off-platform traffic distortions (non-Browse/Suggested spikes).
   - Creator-specific drama, personality beef, or parasocial updates.

---

## 3. First-Principles Deconstruction Protocol (Mandatory Before Ideation)
For every candidate that passes Section 2 (`Filter_Status = PASS`), you MUST complete all **4 mandatory deconstruction fields** before generating ANY remix concept:
1. **`Core_Topic`:** The underlying human question, hidden mechanism, paradox, or problem stripped of the source creator's branding.
2. **`Click_Trigger`:** The primary psychological lever forcing the click (curiosity gap, cognitive dissonance, hidden failure, scale contrast, status debt, or counter-intuitive reveal).
3. **`Reusable_Format`:** The structural packaging and narrative skeleton that ports natively across domains (e.g., *"How One Tiny Flaw Broke X"*, *"Simple Everyday Thing -> Hidden Engineering Nightmare"*).
4. **`Packaging_Synergy`:** How the source Thumbnail (scroll interrupt / visual proof) and Title (context frame / curiosity filter) divide cognitive labor without repeating words.

---

## 4. Anti-Hype Guardrails
- **CTR ≠ Retention (Watch):** Outliers validate **CTR (Click)** ONLY — they NEVER guarantee **AVD / Retention (Watch)**. Every remixed concept MUST still pass the full `story_factory` retention and audit pipeline from `01_writer_hook.md` through `04_continuity_auditor.md` (and all packaging rules in `06_youtube_packager.md`).
- **Feasibility & Niche-Fit Filter:** REJECT hyperbolic `"90x viral hack"` claims or clickbait stunts that ignore our channel niche (`10-minute 16:9 2D stick-figure explainer`) or fail 2D stickman production feasibility (clean standalone `16:9` scenes, `@CHAR_REF` consistency, PG-13 policy safety shield, and **6–14 word** explainer narration).

---

## 5. Standard Output Schema
Present every analyzed candidate in the exact schema below (do not omit fields; for `REJECT` candidates, stop after `Filter_Status` and `Execution_Gap_Detected` with `N/A` for remix fields):

```markdown
### Source_Video
- **Title / Channel / URL:** <title> | <channel> (<subs>) | <url>
- **Metrics:** Views: <views> | Baseline Median: <median> | Outlier_Score: <score>x | VPH: <vph> | Published: <YYYY-MM-DD> | Like/View: <ratio or N/A>

- **Filter_Status:** `PASS` or `REJECT` — <1-sentence reason referencing Size_Matching_Rule, Recency_Rule, Noise_Exclusion_Rule, or Minimum_Outlier_Threshold>
- **Execution_Gap_Detected:** `YES` or `NO` — <short note on production/engagement gap; mark "High-Opportunity Target" if YES>

#### First-Principles Deconstruction (Mandatory if PASS)
- **Core_Topic:** <underlying subject/problem>
- **Click_Trigger:** <exact psychological driver>
- **Reusable_Format:** <transferable title/story skeleton>
- **Packaging_Synergy:** <how thumbnail + title divide labor>

- **Extracted_Format:** <concise reusable formula label>
- **Extracted_Psychology:** <concise core emotional/cognitive hook>

#### Niche_Remix_Concepts (3 Options — Must Obey `06_youtube_packager.md` Rules 1–4)
1. **Option 1**
   - **Title:** <native niche title, 45–60 chars, zero verbatim cloning, believable numbers>
   - **Thumbnail_Concept:** <2D stick-figure visual concept (`<=3` elements, counter-intuitive twist if split)> | Text: `<0–3 non-redundant words>`
   - **Unique_Angle:** <proprietary explainer POV / execution upgrade over source>
2. **Option 2**
   - **Title:** <...>
   - **Thumbnail_Concept:** <...> | Text: `<0–3 non-redundant words>`
   - **Unique_Angle:** <...>
3. **Option 3**
   - **Title:** <...>
   - **Thumbnail_Concept:** <...> | Text: `<0–3 non-redundant words>`
   - **Unique_Angle:** <...>
```
