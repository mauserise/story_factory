# YPP Monetization Safety (2026–2027), EU AI Act & Multi-Language Audio Guide

Complete human-operator reference backing `@.agents/rules/09_compliance_monetization_gate.md`.

---

## 1. YouTube Inauthentic Content Policy (July 16, 2026 Framework)

YouTube evaluates monetization eligibility at the **channel level**, inspecting the main theme, most viewed videos, newest videos, top watch-time videos, titles, thumbnails, descriptions, and **About** section. A single templated cluster can suspend monetization across the entire catalog.

| Policy Category (July 16, 2026) | Official Disqualifying Examples | Official Allowed Examples | Faceless 2D Money Psychology Verdict |
| :--- | :--- | :--- | :--- |
| **Generic or Repetitive Content** | Image slideshows, templated storylines, or scrolling text with minimal narrative; AI videos from generic templates giving impression of mass production; characters placed in same situation repeatedly with same outcome. | Same intro/outro with substantially different bulk content; a series following recurring characters across episodes where each video has a distinct storyline, focus, or concept. | **HIGH RISK (Fixable):** Eliminate static slideshow density via Sticky Academy incremental visual layering (`>=40%` visual activity), distinct episode arcs, and modulated Chatterbox prosody. |
| **Unsatisfying or Off-putting Content** | Staged animals-in-peril scenarios; unrelated AI clips stitched together to shock; deceptive realistic fakes of celebrity deaths or natural disasters. | Using AI to visualize a unique character and narrative you invented; using AI to edit scripts or generate a unique background visual. | **LOW RISK (Pass):** Invented 2D characters explaining behavioral economics align directly with allowed examples; avoid shock-bait thumbnails. |
| **AI Personas Related to Sensitive Topics** | AI "doctor" providing medical diagnoses/health advice; AI-generated hosts offering financial guidance, investment tips, or wealth management advice; AI personas giving legal advice. | *No allowed examples listed.* | **CRITICAL BOUNDARY RISK:** Strictly maintain educational behavioral psychology framing; zero credentialed advisor personas, investment tips, or stock picks. |
| **Reused Content (Unchanged)** | Compilations, copied web text read aloud, or third-party clips without substantive original commentary — even with permission. | Edited third-party footage with added storyline and original commentary. | **LOW RISK (Pass):** Original B1 behavioral economics scripts + programmatic 2D visuals pass cleanly; never read third-party articles verbatim. |

### Clean-Pass Engineering Signals & Policy Facts
- **Editorial Ownership:** Distinct narrative arc, explicit point of view, and cited peer-reviewed experiments from `config/study_bank/` so 5 consecutive uploads never feel interchangeable.
- **Visual Mute Test:** Visuals alone explain the concept through Sticky Academy incremental layering and programmatic 4-tier motion (`>= 40%` visual activity).
- **Audio Clarity:** 2-pass `-14 LUFS` EBU R128 mastering (`TP <= -1.5 dBTP`), modulated Chatterbox 500M prosody, zero transition/pop/thud SFX, optional very-low sidechain-ducked BGM only.
- **Channel Identity:** Varied thumbnail compositions across consecutive 5-video grids, transparent research methodology documented in the channel **About** section, and strict educational non-advisory framing.
- **Verified Policy Facts (Dispelling Myths):**
  1. Code-rendered 2D animation receives **zero** tool-based immunity (policies judge finished output regardless of tools).
  2. Original non-cloned TTS is **not** banned by voice fingerprinting (YouTube's Sept 23, 2026 Likeness Detection targets unauthorized clones of real creators).
  3. Official YouTube policy states AI detection/disclosure labels do **not** restrict recommendations or monetization.

---

## 2. AI Disclosure (`AI use`), PerTh Watermarks & EU AI Act Article 50

Mandatory disclosure is governed by **realism and viewer deception risk**, not whether an AI tool touched the file.

| Stack Element | Mandatory `AI use = Yes`? | YouTube Label Placement (Post-May 27, 2026) | Exception Flipping to Mandatory `Yes` |
| :--- | :--- | :--- | :--- |
| Programmatic HTML/SVG/OpenCV 2D Motion | **NO** (deterministic motion graphics / infographics) | None | Compositing photorealistic synthetic footage |
| Chatterbox 500M TTS Narration (Original / Generic Voice) | **NO** (non-music synthetic voice not imitating a real third party) | None required on-player; labels for non-music AI audio may appear only in expanded description | Cloning a real person's voice triggers mandatory `Yes` + violates Likeness & Sensitive-Topic Persona rules |
| AI-Assisted Research, Outlines, Titles, Thumbnails | **NO** (explicitly exempt production assistance) | None | Deceptive photorealistic thumbnails risk misleading-metadata enforcement |

- **Automated Detection Backstop (May 27, 2026):** YouTube classifiers, C2PA Content Credentials, and Google SynthID automatically apply a prominent below-player label (long-form) or on-video overlay (Shorts) if significant photorealistic AI goes undisclosed; repeated omission risks forced labeling or YPP suspension.
- **Resemble PerTh Watermark Preservation:** Embedded by default in MIT-licensed Chatterbox 500M; survives editing, filtering, downsampling, MP3/AAC compression, and 2-pass `-14 LUFS` FFmpeg mastering. YouTube's `verify-ai` does not read PerTh. **NEVER strip PerTh watermarks** (zero YouTube upside, breaks EU AI Act provenance alignment).
- **EU AI Act Article 50 (In Force August 2, 2026):**
  - *Art. 50(2) Provider vs. Deployer:* Machine-readable marking binds AI providers (Resemble AI); leaving PerTh intact satisfies upstream compliance.
  - *Art. 50(4) & Art. 3(60) No Deepfake Trigger:* Non-realistic 2D animation + generic synthetic TTS lacks resemblance to real persons/events -> exempt from deepfake labeling.
  - *Art. 50(4) Human Editorial Control Exemption:* Educational economic/financial public-interest scripts are exempt from text-labeling ONLY when human review and editorial responsibility are maintained -> commit human-reviewed scripts, code commit hash, and named editor approval timestamps to Git (`GATE-10`).

---

## 3. Feb 1, 2027 YPP Thresholds, Risk Hygiene & Appeal Video Playbook

### Verified 2027 YPP Eligibility & Maintenance Rules
- **Tier 1 (Fan Funding & Shopping):** Unchanged — `500` subscribers + `3` public uploads (90d) + (`3,000` watch hours in 365d OR `3M` Shorts views in 90d).
- **Tier 2 (Full Ad & Premium Revenue — New Applicants from Feb 1, 2027):** Doubles to **`1,000` subscribers + `8,000` qualified watch hours (365d) OR `20M` qualified Shorts views (90d)**. Long-form watch hours and Shorts views **never combine**.
  - *Runtime Math:* `8,000 hours = 480,000 watch minutes`. A `10-min` video @ `50%` retention (`5.0 min` AVD) requires `96,000 views/year`; extending to **`12–16 minutes`** (clearing the 8-min mid-roll floor) @ `50%` retention (`6–8 min` AVD) lowers the bar to **`60,000–80,000 views/year`**.
- **2027 Activity Maintenance Trap:** Active status requires ANY 1 of 3: `1,000` watch hours (365d), `1M` Shorts views (90d), or `2` long-form videos / `5` Shorts every 90 days. **CRITICAL WARNING:** Dropping below all three enters a 90-day grace window where restoring active status requires `1,000` watch hours or `1M` Shorts views — **the upload-count option is OMITTED from restoration**.

### Channel Risk Hygiene (Mandatory Safeguards)
1. **Strict AdSense Isolation:** Never link experimental or high-velocity automated test channels to the same AdSense or Google account ecosystem as the flagship Money Psychology channel (suspensions cascade across linked accounts).
2. **NEVER Delete Videos Before an Appeal:** YouTube reviews channels in their current state; deleting non-compliant videos with organic engagement violates Creator Integrity (risking full termination). Prune weak uploads ONLY proactively before any notice, or after an appeal is rejected during the 90-day re-application wait.
3. **Warning Protocol & 2FA:** Pause uploads immediately on any monetization warning; secure the Google account with 2-Step Verification using a **hardware key or Google prompt (NOT SMS)**.

### 5-Part YPP Appeal Video Playbook
- **Windows:** `7 days` to appeal a scheduled suspension (pauses suspension during 14-day review) OR `21 days` after immediate suspension (14-day decision; up to 30 days re-admit; 90-day wait if rejected, no second appeal).
- **Mandatory Format:** **Video only** (zero appeal text in description), **`< 5 minutes`**, uploaded **Unlisted** on the appealed channel, narrated in **real human voice (never TTS)**, displaying the exact channel URL within the first 30 seconds:
  1. **`0:00–0:30` — Identity & Scope:** Real human voice, visible channel URL, name exact cited policy, state educational behavioral-economics mission.
  2. **`0:30–1:45` — Editorial Provenance:** Screen-record script workspace / Git commit history across 3–4 distinct episodes showing cited academic studies, manual B1 edits, and structural differences.
  3. **`1:45–3:15` — Visual & Code Proof:** Open Kaggle notebook / Python HTML/SVG/OpenCV render scripts and 2-pass FFmpeg `-14 LUFS` script; step through a short render next to the live published video.
  4. **`3:15–4:15` — Channel-Wide Originality:** Scroll YouTube Studio Content tab across newest 10 and most-viewed 10 videos showing varied thumbnails, distinct episode questions, and educational disclaimers.
  5. **`4:15–4:45` — Policy Alignment:** Map workflow verbatim to YouTube's allowed examples (*"using AI to visualize a unique character and narrative you invented"* and *"a series following a set of characters across episodes... in which each video has a distinct storyline, focus, or concept"*).

---

## 4. Multi-Language Audio (MLA) & Auto-Dubbing Strategy ($0 Scaling)

| Dimension | YouTube Native Auto-Dubbing (2026 Official) | Custom Multi-Language Audio (MLA) Uploads (2026 Official) |
| :--- | :--- | :--- |
| **Eligibility** | Enabled by default globally ($0; `20` target languages from English, `7` with DeepMind Expressive Speech). | Requires **Advanced features** enabled (Desktop Studio). Avoid Made for Kids (linked to track-processing failures). |
| **Hard Disqualifiers** | Videos `>120 min`; overly fast speech; undetectable source language; music-only audio; **any active Content ID claim** (can stay stuck "Not eligible" for days even after release). | Audio-only file matching exact video duration; zero extra copyrighted content. Must delete existing auto-dub for a language before uploading custom track. |
| **Editorial Control** | Cannot edit mistranslated idioms/behavioral-economics terms; Expressive Speech not guaranteed per video. | Full script, terminology, and pacing control via `$0` **Chatterbox Multilingual** (verify license terms). |
| **Localized Thumbnails** | Supported via Desktop Studio `Languages` tab (long-form). | Supported via Desktop Studio `Languages` tab (long-form). |

### Gated Hybrid Workflow & Rollout Waves
1. **Step 1 (Gate Auto-Dubs):** Enable Auto-Dubbing (`Settings -> Channel -> Advanced settings`) with **`Manually review dubs before publishing = ON`**. Review every transcript (`Content -> Languages -> Review`) before clicking Publish.
2. **Step 2 (Upgrade Top Earners):** After `30–60 days`, audit `YouTube Insights -> Audio track`, delete native auto-dubs on the top `2–3` foreign earners, and replace them with script-verified custom **Chatterbox Multilingual** tracks (`-14 LUFS`) + localized thumbnails.
3. **Rollout Priority Waves:**
   - **Wave 1 (Top ROI, Expressive Speech supported):** `de` (German — DACH), `es` (Spanish — US Hispanic/ES/LATAM), `fr` (French — FR/CH/BE/CA).
   - **Wave 2 (Watch-Hour Scale, Expressive Speech supported):** `pt` (Portuguese — BR/PT).
   - **Wave 3 (High-RPM Custom MLA, No Expressive Speech):** `ja` (Japanese), `ko` (Korean), `nl` (Dutch).
   - **Hold / Conditional:** `hi` (Hindi) — hold until English audience signals are locked (`15–20×` lower CPM than US).
4. **English CTR Protection:** Wait until the first `5–10` English uploads establish niche-aligned Suggested Videos data; NEVER publish a translated title/description without an approved live audio track in that language; use text-free or localized thumbnails per active language; audit 30-day APV (`>25%` drop below English baseline -> unpublish & replace/retire).
