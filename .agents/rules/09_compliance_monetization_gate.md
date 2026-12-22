---
trigger: manual
description: Strictly binary PASS/FAIL YPP 2026-2027 Monetization Safety, EU AI Act Article 50 provenance, and Multi-Language Audio (MLA) pre-publish gate (invoked via @rules:).
---

# Compliance, YPP Monetization Safety & Multi-Language Audio Gate

**Role:** Mandatory Pre-Publish Compliance, YPP Monetization Safety, EU AI Act Art. 50, and Multi-Language Metadata Gate.
**Enforcement:** Strictly **Binary PASS / FAIL**. Any single `FAIL` blocks export, upload, or public scheduling until remediated. Archived legal/policy reference and the 5-part Appeal Video Playbook live in `mauserise/story_factory_vault` (`compliance/ypp_policy_appeals_mla_guide.md`).

---

## 1. Pre-Publish Binary Compliance Gate (All 12 Checks Must PASS)

### A. Inauthentic Content & Sensitive-Topic Persona Gate (YouTube July 16, 2026 Policy)
- [ ] **GATE-01 (Narrative Distinctness):** Script answers one specific behavioral economics question with a unique narrative arc, concrete real-world example or cited study from `@config/study_bank/`, and a distinct conclusion compared to the previous 5 published episodes. (`PASS / FAIL`)
- [ ] **GATE-02 (Zero AI Financial Advisor Persona):** No animated character, synthetic narrator, title, description, or bio claims financial credentials or gives personalized investment tips, stock/ETF/brokerage picks, or wealth-management directives. Framing is strictly educational behavioral psychology with country + year stamps on regulatory/institutional rules. (`PASS / FAIL`)
- [ ] **GATE-03 (Anti-Slideshow Visual Activity Floor — Sticky Academy Hybrid):** At least **`40%`** of total video runtime contains purposeful visual activity — combining incremental visual layering on static scenes (text callouts, icons, arrows, pose/expression changes every `1.5–3s` in `0:00–0:20` and `3–6s` in body) with programmatic HTML/SVG/OpenCV 2D motion — passing the human **Mute Test** where visuals alone explain the concept without requiring frantic scene cuts. (`PASS / FAIL`)
- [ ] **GATE-04 (Vocal Clarity & EBU R128 Loudness Mastering):** Audio passes 2-pass FFmpeg EBU R128 mastering (**`-14 LUFS`**, **`TP <= -1.5 dBTP`**), modulates Chatterbox 500M emotional intensity/pacing across narrative beats, disables transition SFX and dense pop/thud micro-SFX completely, and restricts optional BGM strictly to very low sidechain-ducked volume so YouTube Auto-Dubbing vocal clarity is never degraded. (`PASS / FAIL`)
- [ ] **GATE-05 (Packaging Non-Repetition):** Thumbnail composition, focal color, and visual metaphor differ visibly from the previous 4 uploads when viewed in a 5-video channel grid. Zero deceptive shock-bait or staged distress imagery. (`PASS / FAIL`)
- [ ] **GATE-06 (Zero Content ID Risk):** 100% of audio, optional ducked BGM, and visual assets are original, MIT/public-domain, or cleared royalty-free — guaranteeing zero Content ID claims (which disqualify or stall YouTube Auto-Dubbing eligibility even after release). (`PASS / FAIL`)

### B. AI Disclosure, Provenance & EU AI Act Article 50 Gate
- [ ] **GATE-07 (Realism & Voice-Clone Firewall):** Video contains ZERO photorealistic AI scenes of real people, real places, or fabricated real-world events, ZERO AI music as the primary focus, and ZERO cloned voices of real third parties. (`PASS / FAIL`)
- [ ] **GATE-08 (Studio `AI use` Setting Verification):**
  - If `GATE-07 == PASS` (pure non-realistic 2D programmatic animation + generic/original Chatterbox 500M voice): Set YouTube Studio `Attributes -> AI use = No`.
  - If ANY photorealistic AI footage or realistic altered scene was intentionally included: Set `Attributes -> AI use = Yes` (mandatory under May 27, 2026 automated detection backstop to avoid forced labeling or YPP suspension). (`PASS / FAIL`)
- [ ] **GATE-09 (Chatterbox PerTh Watermark Preservation):** Do **NOT** run watermark-stripping passes on MIT-licensed Chatterbox 500M audio. Keep Resemble PerTh upstream provider markings intact (satisfies EU AI Act Art. 50(2) alignment with zero YouTube penalty). (`PASS / FAIL`)
- [ ] **GATE-10 (EU Art. 50(4) Editorial Audit Trail):** Commit the final human-reviewed script, Kaggle/SVG code commit hash, and named human editor approval timestamp to `episodes/epNNN_slug/` (establishes EU AI Act Art. 50(4) human editorial responsibility exemption and YPP appeal-video proof). (`PASS / FAIL`)

### C. Channel Hygiene & 2027 YPP Threshold Gate
- [ ] **GATE-11 (Audience & Mid-Roll Runtime Hygiene):** Video is explicitly marked **Not Made for Kids** (protects MLA processing and ad monetization). Target long-form runtime **`>= 8:05`** (ideally **`12:00–16:00`**) to unlock mid-roll ads and accelerate qualified watch hours toward the 8,000-hour YPP Tier 2 bar (effective Feb 1, 2027). (`PASS / FAIL`)
- [ ] **GATE-12 (Account & Catalog Hygiene):** Channel runs on a dedicated Google account secured with 2-Step Verification (hardware key / Google prompt, NOT SMS) and strictly isolated from experimental AdSense channels. Never delete flagged videos prior to submitting a YPP appeal; maintain `>= 2` long-form uploads every 90 days for 2027 YPP activity maintenance compliance; document research methodology transparently in the channel's **About** section. (`PASS / FAIL`)

---

## 2. Multi-Language Metadata Checklist (`youtube_upload_pack.md`)

Execute **ONLY** after the English master upload passes `GATE-01` through `GATE-12`, shows zero copyright claims in YouTube Studio, and (for new channels) the first 5–10 English uploads establish niche-aligned Suggested Videos data.

### Channel-Level Prerequisites (Verify Once)
- Desktop YouTube Studio -> `Settings -> Channel -> Advanced settings -> Allow automatic dubbing = ON`.
- **`Manually review dubs before publishing = ON`** (hard requirement; never auto-publish unreviewed dubs).
- Original video language explicitly set to `English (United States)` or `English (United Kingdom)` in upload defaults.
- **Advanced features** verified as `Enabled` (required for custom MLA tracks and localized thumbnails).

### Per-Episode Localization Gate (For Each Active `{lang}` in Rollout Waves 1–3)
*Rollout Priority:* **Wave 1** (Expressive Speech): `de`, `es`, `fr` | **Wave 2** (Expressive Speech): `pt` | **Wave 3** (Custom MLA, No Expressive Speech): `ja`, `ko`, `nl` | **Hold:** `hi` (hold until English audience signals lock).

- [ ] **MLA-01 (Audio Track Live First):** Either (a) YouTube Auto-Dub transcript for `{lang}` has been reviewed in Desktop Studio (`Content -> Languages -> Review`) with zero mistranslated behavioral-economics terms and clicked Publish, **OR** (b) existing auto-dub was deleted and replaced with a verified, duration-matched custom **Chatterbox Multilingual** audio-only track (`-14 LUFS`, zero extra copyrighted audio, license terms verified). **NEVER** publish a `{lang}` title/description without an approved live `{lang}` audio track. (`PASS / FAIL`)
- [ ] **MLA-02 (Idiomatic Translated Title):** Native-idiom `{lang}` title preserving the psychological curiosity hook without stiff literal translation (heuristic: `<= 70 characters` for clean mobile display). (`PASS / FAIL`)
- [ ] **MLA-03 (Localized Description & Educational Disclaimer):** Native `{lang}` description summarizing the episode's behavioral concept, including localized chapter timestamps and a 1-line educational disclaimer (`"Educational behavioral psychology content only; not personalized financial or investment advice"`). (`PASS / FAIL`)
- [ ] **MLA-04 (Localized or Text-Free Thumbnail):** Thumbnail for `{lang}` either contains zero embedded English text (universal 2D visual) **OR** has a dedicated `{lang}` translated thumbnail uploaded via `Desktop Studio -> Languages -> {lang} -> Thumbnail`. (`PASS / FAIL`)
- [ ] **MLA-05 (Translated Soft Subtitles / CC):** Clean `{lang}` `.srt` / `.vtt` subtitle file uploaded matching the approved audio track (never rely solely on unverified ASR). (`PASS / FAIL`)
- [ ] **MLA-06 (30-Day Retention Guardrail — Heuristic):** Log episode in Insights tracking sheet; after 30 days, audit `YouTube Insights -> Audio track`. If `{lang}` Average Percentage Viewed trails English baseline by `> 25%`, unpublish the auto-dub and queue for custom Multilingual replacement or retire `{lang}`. (`PASS / FAIL`)
