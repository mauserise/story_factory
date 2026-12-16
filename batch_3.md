# BATCH 3 — FULL UNCOMPRESSED FILES

## File 1/5: `.agents/rules/08_critic_audit.md`

```markdown
---
trigger: manual
description: Strictly binary PASS/FAIL pre-render editorial, hook, Sticky Academy pacing, Act-3, study-grounding, and 3-variant packaging audit gate (invoked via @rules: inside a separate verifier context).
---

# Editorial, Hook, Pacing & Packaging Critic Audit Gate (Binary PASS/FAIL)

**Enforcement:** Strictly **Binary PASS / FAIL**. Any single `FAIL` blocks rendering until remediated. There is **no** numeric score or partial-credit cap. Execute this audit inside a **separate read-only verifier context** (never let the drafting turn self-approve) and pair with `@.agents/rules/09_compliance_monetization_gate.md` for YPP/legal compliance.

---

## A. Opening & Hybrid Hook Integrity (`0:00–0:30`)

- [ ] **CRIT-01 (0–5s Dual Mirror):** Sentence 1 explicitly mirrors the locked Title's core keywords/premise within `0:00–0:05`, AND Scene 1 visually replicates `thumb_primary_subject`, spatial composition, `thumb_color_palette` (2–3 dominant colors), and `thumb_key_prop` on Frame 1. (`PASS / FAIL`)
- [ ] **CRIT-02 (Intro Length & Word Budget):** Intro runs **`20–30 seconds`** (**`50–70 words`**; `<= 10–15s` if fast tactical). **HARD FAIL** if intro exceeds **`45 seconds`**, includes greetings/preamble, or opens at `0:00` with credentials, speaker bios, or researcher titles before delivering hook tension. (`PASS / FAIL`)
- [ ] **CRIT-03 (Zero `0:00–0:30` Logo, Sting or Subscribe Pitch):** Zero channel logo animations, intro bumpers, or micro-title cards anywhere in `0:00–0:30`, AND zero subscribe/channel-growth CTAs inside `0:00–0:30` (or the first 60 seconds). If an optional mid-roll CTA is used, it is `<= 7s` and sits strictly AFTER an early major payoff. (`PASS / FAIL`)
- [ ] **CRIT-04 (Input Bias Proof):** Between `0:05–0:25`, the intro explicitly signals credible, verifiable research/analytical/visual effort (peer-reviewed studies, real datasets, custom visual proof) that **exceeds** packaging expectations — zero fabricated budgets or unverifiable claims. (`PASS / FAIL`)
- [ ] **CRIT-05 (Hybrid Hook Discipline & Safety Guardrails):** Intro selects **1 primary archetype** from the 9-Archetype Matrix + layers **at most 1–2 DOAC levers** (never cramming 3+ levers into 50–70 words) AND obeys every guardrail:
  - Tough Love attacks the habit/mechanic only, never insults the viewer.
  - Zero artificial countdowns or cringe fake stakes (`"I must explain this in 60 seconds or else"`).
  - Calm Anti-Hype framing + **Dread-to-Agency balance** (if pain/anxiety is raised, a clear control lever is provided before `0:30`; zero alarmist crisis/shock-bait).
  - Any Spiky POV has concrete logical proof in the body.
  - Any Question hook is specific, personal, and tension-driven (generic `"Have you ever wondered?"` / `"Who can relate?"` = `FAIL`).
  - Any `"Cat in a Wig"` unexpected visual hook (`pending_visual_callback: true`) OR **Mid-Sentence Guillotine** cut receives an explicit visual/verbal payoff/completion later in the episode body. (`PASS / FAIL`)

---

## B. Sticky Academy Pacing, Motion & 3-Filter Stress Test

- [ ] **CRIT-06 (Incremental Visual Micro-Updates):** Static scenes/backgrounds are allowed (`6–15+s`), **provided** incremental visual micro-updates (kinetic callouts, icons, arrows, prop additions, pose/expression switches) occur every **`1.5–3.0s`** in `0:00–0:20` and every **`3.0–6.0s`** in the body — zero passive lecturing character or dead static stretches lacking micro-updates. (`PASS / FAIL`)
- [ ] **CRIT-07 (3-Filter Stress Test — Script + Kaggle 30s Preview Gate):**
  - *Mute / Autoplay Pass:* Is `0:00–0:20` visually gripping and narratively understandable at `0%` volume?
  - *Noisy Environment Pass:* Does visual progression retain focus despite external distractions?
  - *7-Year-Old Attention Pass:* Scan every second of `0:00–0:20`; mark any dead-momentum second `CUT_OR_UPGRADE` and fail until fixed. (`PASS / FAIL`)
- [ ] **CRIT-08 (Character, Callout & Motion Anti-Clustering Hygiene):**
  - `1–2` recurring core characters per episode (max `3` in any single scene), each with 1 unmistakable visual trait.
  - Zero burned-in full-sentence subtitles in long-form (only `1–3 word` kinetic callouts, dates, metrics, and primary sources).
  - Motion anti-clustering verified: `consecutive_same_type == 0` on heavy motion beats, `type_D_count <= 3` (target 2) with `type_D_gap >= 25` scenes, Type C completed state held `>= 2s`, Type A highlights `<= 30%` of frame. (`PASS / FAIL`)

---

## C. Body Structure, Pacing, Act-3 & Zero-Cue Outro

- [ ] **CRIT-09 (Runtime, WPM Density & Mid-Roll Pacing):** Target runtime clears `>= 8:05` (ideal `12:00–16:00`), written for `130–150 WPM` at `~80%` breathing-space density, 1 idea per sentence, 1 central question (no unfocused listicle). Includes attention resets every `60–90s`, midpoint promise refresh near `50%`, and `1s` silent section pauses strictly inside the `60–90s` opening safe zone and before the `80%` outro cutoff. (`PASS / FAIL`)
- [ ] **CRIT-10 (Causal Progression & Act-3 Anti-Checklist Payoff):** Body chains beats with **"But / Therefore"** logic (never `"and then"`) along the 7-Block Value-Escalation arc and delivers all three Act-3 beats: (1) **Hidden Layer Twist**, (2) **Opening Character Callback** closing the Macro Loop, and (3) **Compressed 45s Practical Shift** (1 concrete mental filter/pause + 1 reflection question — NEVER a 3-tip/10-rule checklist). (`PASS / FAIL`)
- [ ] **CRIT-11 (Zero Recap & Zero Banned Closing Cues):** Episode contains **ZERO** `"Selective Recap"` block and **ZERO** banned wrap-up phrases (`"in conclusion"`, `"to summarize"`, `"that's it for this video"`, `"in the end"`, `"to recap"`, `"finally"`), ending with a crisp **`10–15s`** Link -> Curiosity -> Promise end-screen bridge leaving an uncluttered zone for max 2 clickable YouTube elements. (`PASS / FAIL`)

---

## D. Research Grounding & 3-Variant Packaging Integrity

- [ ] **CRIT-12 (Strict Study Bank Grounding & Global Tier-1 B1 Tone):** Every cited statistic matches its exact shard under `@config/study_bank/studies_0X.json` (zero extrapolated metrics, zero invented percentages where `exact_raw_numbers` is empty, replication caveats stated when present), zero invented dollar examples, zero assumed viewer salary, country + year stamped on institutional/regulatory rules, plain CEFR B1 English, and zero overlap with the 6 banned clichés in `@config/topic_roadmap/defaults.json`. (`PASS / FAIL`)
- [ ] **CRIT-13 (3-Variant Packaging & Visual Lock Contract):** Episode JSON contains all 3 synchronized variants (**A: Visual Conflict/Split Contrast**, **B: Extreme Emotion + Mystery Object**, **C: Contrarian/Scale Shock**), brief `engagement_prediction` kept outside render specs, `expectation_contract` + `exceed_mechanism`, `0–3 words` on every thumbnail with zero verbatim title duplication, explicit `foreground_left`/`conflict_right`/`text_zone`, empty bottom-right safe zone, `<= 3` visual elements, `~50%` whitespace, active character interaction, and valid Scene-1 visual lock. (`PASS / FAIL`)
```

---

## File 2/5: `.agents/rules/09_compliance_monetization_gate.md`

```markdown
---
trigger: manual
description: Strictly binary PASS/FAIL YPP 2026-2027 Monetization Safety, EU AI Act Article 50 provenance, and Multi-Language Audio (MLA) pre-publish gate (invoked via @rules:).
---

# Compliance, YPP Monetization Safety & Multi-Language Audio Gate

**Role:** Mandatory Pre-Publish Compliance, YPP Monetization Safety, EU AI Act Art. 50, and Multi-Language Metadata Gate.
**Enforcement:** Strictly **Binary PASS / FAIL**. Any single `FAIL` blocks export, upload, or public scheduling until remediated. Full legal/policy context and the 5-part Appeal Video Playbook live in `@docs/ypp_policy_appeals_mla_guide.md`.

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
```

---

## File 3/5: `.agents/skills/scene-compiler/SKILL.md`

```markdown
---
name: scene-compiler
description: Compiles validated story_factory episode JSON timelines into headless Playwright 2D incremental layers (Type A/C/D), OpenCV subpixel Ken Burns clips (Type B), and stream-copied FFmpeg MP4 renders on Ubuntu Linux or Kaggle T4. Don't use for script writing (use 01_writer_hook.md) or TTS synthesis/loudness mastering (use tts-adapter instead).
license: MIT
compatibility: Python 3.12+, Ubuntu 24.04 Linux / Kaggle T4 x2, Playwright 1.58.0 Chromium, OpenCV, Pillow, FFmpeg
metadata:
  owner: story_factory
  stage: render_compile
allowed-tools: Bash Read Write Edit
---

# Scene Compiler Skill (`scene-compiler`)

Compile unified episode timelines (`episodes/epNNN_slug/script.json`) into zero-wobble, zero-alpha-bug 16:9 programmatic 2D scenes and final concatenated MP4s strictly from `ChannelConfig`.

## Prerequisites (Inspect Before Running)

1. Run `python3 scripts/validate_build.py episodes/epNNN_slug --check` first; abort if validation fails.
2. Check CLI flags via black-box `--help` before executing:
   ```bash
   python3 -m scripts.cli --help
   ```
3. Verify all render parameters (`1920x1080`, `30 fps`, `yuv420p`, Rough.js numeric seed) load from `@config/visual_style.json` via `ChannelConfig` — never pass hardcoded magic numbers.
4. Confirm mastered audio + `word_timestamps` from `tts-adapter` are locked before compiling visual timing ("See It, Then Hear Why").

## Step-by-Step Execution Procedure

### Step 1: Dry-Run Timeline & Layer Math Verification
```bash
python3 -m scripts.cli --dry-run --episode episodes/epNNN_slug
```
Confirm:
- Total duration clears `>= 8:05` (target `12:00–16:00`), or `10s` for `smoke_ep000`.
- Incremental visual micro-updates fire every `1.5–3.0s` in `0:00–0:20` and `3.0–6.0s` in body (`>= 40%` visual activity).
- `consecutive_same_type == 0`, `type_D_count <= 3`, `type_D_gap >= 25` scenes, and zero burned-in full-sentence subtitles.

### Step 2: Programmatic 2D Scene Rendering (4-Tier Stack)
- **Playwright Launch Invariants (Type A / C / D):**
  - Launch inside `with sync_playwright() as p:` with `channel="chromium"` and `args=["--no-sandbox", "--disable-dev-shm-usage"]`.
  - Close contexts in `finally:` and recycle browser instances per scene batch.
  - Inject virtual JS clock via `page.add_init_script()` overriding `performance.now` and `requestAnimationFrame`; pause animations via `document.getAnimations()` and step `a.currentTime` by exact `1000 / fps` ms per frame.
  - Pass `page.screenshot(type="png", omit_background=True)` with injected `html, body { background: transparent !important; }`; NEVER pass `animations="disabled"`.
  - Lock fixed numeric seed in `Rough.js` / `Rough Notation` (no boil wobble); snap finished CSS transforms to static SVG paths.
- **Type B (OpenCV Subpixel Ken Burns):**
  - Render via `cv2.warpAffine` (`float32` cubic-eased matrix, `INTER_CUBIC` or `INTER_LANCZOS4`) piped raw to FFmpeg (`0.00 px` jitter; never stock FFmpeg `zoompan`).
- **Type A Alpha Compositing:**
  - Place `-framerate <fps>` BEFORE `-i` on numbered RGBA PNGs (or `-c:v libvpx-vp9` BEFORE `-i` on VP9 alpha WebM).
  - Apply `-filter_complex "[1:v]format=yuva420p[ov];[0:v][ov]overlay=format=auto:eof_action=pass"`.
  - Immediately delete temporary RGBA PNG sequences after each scene encodes to protect Kaggle's `20 GB` `/kaggle/working` cap.

### Step 3: NVENC Preflight, Per-Scene Encode & Stream-Copy Concat
1. Run NVENC preflight:
   ```bash
   ffmpeg -f lavfi -i testsrc2=duration=1 -c:v h264_nvenc -f null -
   ```
   - Exit `0`: encode scenes with `-c:v h264_nvenc -preset p4 -rc vbr -cq 21 -pix_fmt yuv420p -movflags +faststart`.
   - Non-zero: fall back to `-c:v libx264 -crf 19 -preset medium -pix_fmt yuv420p -movflags +faststart`.
2. Verify every scene MP4 shares identical resolution, `fps`, `yuv420p`, and codec, then concatenate losslessly:
   ```bash
   ffmpeg -f concat -safe 0 -i /tmp/list.txt -c copy /tmp/final_video.mp4
   ```

### Step 4: Thumbnail Render & $0 Python Post-Polish
- Render all 3 variants (A/B/C) at `1280×720` from unified packaging JSON via Playwright (`channel="chromium"`).
- Run automated `Pillow` / `OpenCV` polish (subtle S-curve contrast boost, Unsharp Mask sharpening, focal saturation lift) and verify legibility at `168×94 px`.

### Step 5: Optional Vertical Shorts Extraction (Only If Explicitly Requested)
```bash
python3 scripts/render_vertical.py --episode episodes/epNNN_slug --help
```
Recompose `30–45s` self-contained paradox natively for `9:16` — NEVER blind-crop `16:9`.

## Verification & Clean Tree Check
- Confirm zero `.mp4`, `.wav`, or `.png` outputs remain inside the Git working tree (`git status -s`).
- Record Kaggle Dataset slugs and SHA-256 hashes inside `episodes/epNNN_slug/render_manifest.json`.
```

---

## File 4/5: `.agents/skills/tts-adapter/SKILL.md`

```markdown
---
name: tts-adapter
description: Synthesizes Chatterbox 500M English narration and Chatterbox Multilingual MLA tracks behind TTSAdapter, verifies Resemble PerTh watermark preservation, applies 2-pass -14 LUFS EBU R128 mastering with optional very-low sidechain-ducked BGM, and exports external .srt/.vtt soft subtitles. Don't use for visual scene rendering (use scene-compiler) or CI smoke tests (use ci-smoke-render instead).
license: MIT
compatibility: Python 3.12+, Kaggle T4 x2 GPU (Chatterbox 500M / Multilingual), FFmpeg
metadata:
  owner: story_factory
  stage: audio_tts
allowed-tools: Bash Read Write Edit
---

# TTS Adapter & Mastering Skill (`tts-adapter`)

Generate clean, expressive, watermark-intact voiceover tracks and timestamp-aligned soft subtitles for `story_factory` episodes.

## Hard Guardrails

1. **Production Engine Only:** Use MIT-licensed **Chatterbox 500M** (original/generic non-cloned voice) for English masters and **Chatterbox Multilingual** (license verified) for Wave 1–3 custom MLA replacements. Never clone a real person's voice (`GATE-07`).
2. **Preserve Resemble PerTh Watermark (`GATE-09`):** NEVER run any denoise/resynthesis pass intended to strip Chatterbox PerTh audio watermarks.
3. **Zero Transition/Pop/Thud SFX (`CONFLICT-12`):** Disable transition SFX, chapter stings, and pop/thud/stamp micro-SFX completely so YouTube Auto-Dubbing vocal clarity stays uncompromised.
4. **Optional Very-Low Ducked BGM:** Default to clean voice-only narration. If optional cleared royalty-free/MIT/public-domain BGM is enabled in `@config/voice_profile.json`, apply strict sidechain ducking at very low volume under speech (zero Content ID risk under `GATE-06`).
5. **Worker Thread Pinning:** Pin `num_threads=1` on CPU/ONNX sub-workers where applicable.

## Step-by-Step Procedure

### Step 1: Inspect CLI & Voice Config
```bash
python3 -m scripts.cli tts --help
```
Read active parameters exclusively from `@config/voice_profile.json` via `ChannelConfig`.

### Step 2: Audio-First Synthesis (`TTSAdapter`)
1. Run `scripts/tts/chatterbox_adapter.py` against `episodes/epNNN_slug/script.json` on Kaggle T4 x2 (never locally on 4 GB Windows).
2. Modulate emotional intensity and pacing markers per narrative beat (Hook, Dilemma, Mechanism, Twist, Callback, Practical Shift) while inserting exact `1.0s` silent pauses at approved natural section breaks (inside `60–90s` opening safe zone and before `80%` outro cutoff).
3. Output raw narration WAV + exact `word_timestamps` JSON to `/tmp/` or `/kaggle/working/` (never inside Git).

### Step 3: Two-Pass FFmpeg EBU R128 Mastering (`-14 LUFS`, `TP <= -1.5 dBTP`)
1. **Pass 1 (Measure):**
   ```bash
   ffmpeg -i /tmp/raw_mix.wav -af loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json -f null -
   ```
2. **Pass 2 (Apply measured values linearly):**
   ```bash
   ffmpeg -i /tmp/raw_mix.wav -af "loudnorm=I=-14:TP=-1.5:LRA=11:measured_I=<MI>:measured_TP=<MTP>:measured_LRA=<MLRA>:measured_thresh=<MT>:offset=<OFF>:linear=true" -ar 48000 /tmp/master_en.wav
   ```
3. Verify measured output meets `I = -14.0 LUFS (±0.5)` and `TP <= -1.5 dBTP`.

### Step 4: External Soft Subtitles & Custom MLA Track Alignment
- Export clean timestamp-aligned `.srt` and `.vtt` subtitle files from `word_timestamps` for YouTube Studio upload (`MLA-05`); never burn full subtitles into long-form MP4s.
- For custom Wave 1–3 MLA upgrades (`de, es, fr, pt, ja, ko, nl`), verify the custom `{lang}` audio file matches exact English master duration, passes 2-pass `-14 LUFS`, adds zero copyrighted audio, and replaces the deleted native auto-dub cleanly.

### Step 5: Manifest & Clean Tree Verification
- Record SHA-256 hashes of mastered audio artifacts in `episodes/epNNN_slug/render_manifest.json`.
- Verify `git status -s` contains zero `.wav`, `.mp3`, `.aac`, or `.mp4` files.
```

---

## File 5/5: `.agents/skills/ci-smoke-render/SKILL.md`

```markdown
---
name: ci-smoke-render
description: Executes deterministic pre-render validation (scripts/validate_build.py), 10-second Ubuntu CI smoke renders on episodes/_fixtures/smoke_ep000, and Kaggle 30-second Preview Mute Autoplay checks without wasting GPU quota. Don't use for full 12-16 min Kaggle episode rendering (use scene-compiler) or production Chatterbox TTS mastering (use tts-adapter instead).
license: MIT
compatibility: Python 3.12+, Ubuntu 24.04 Linux (GitHub Actions / Antigravity Remote Agents / Kaggle)
metadata:
  owner: story_factory
  stage: validation_smoke
allowed-tools: Bash Read
---

# CI Smoke Render & Pre-Flight Validation Skill (`ci-smoke-render`)

Verify every PR, config edit, and episode timeline deterministically before committing or dispatching heavy Kaggle T4 GPU renders.

## Step-by-Step Verification Procedure

### Step 1: Pure-Python Syntax, Lint & Unified Build Validation (0 GPU Cost)
Run the consolidated verification command and require exit code `0`:
```bash
python3 -m py_compile scripts/*.py \
  && ruff check scripts/ tests/ \
  && python3 scripts/validate_build.py episodes/ --check \
  && pytest tests/unit/ -q
```
Confirm `scripts/validate_build.py` checks:
- All `config/*.json`, `config/study_bank/*.json`, and `config/topic_roadmap/*.json` validate cleanly against Draft 2020-12 schemas in `config/schemas/`.
- Zero hardcoded magic numbers in `scripts/` bypassing `ChannelConfig`.
- Episode JSON obeys lowercase `epNNN_slug` naming, includes `brief.md`, valid `study_id` links, non-advisory firewall, zero banned clichés, zero `0:00–0:30` logos/stings, Scene 1 Thumbnail Mirror lock (`thumb_color_palette` + `thumb_key_prop`), `1.5–3.0s` opening / `3.0–6.0s` body incremental visual micro-updates, `>= 40%` visual activity, 3 thumbnail variants (A/B/C) with `<= 3 words`, zero title duplication, explicit zones, and Act-3 structure with zero banned closing cues.

### Step 2: Deterministic 10-Second Linux Smoke Render (`smoke_ep000`)
Execute inside Ubuntu Linux CI or Antigravity Remote Agent VM (never on 4 GB Windows):
```bash
python3 -m scripts.cli --smoke --episode episodes/_fixtures/smoke_ep000 --output-dir /tmp/smoke_out
```
Verify:
- Uses `channel="chromium"` with `args=["--no-sandbox", "--disable-dev-shm-usage"]`, `with sync_playwright() as p:`, and `finally:` context cleanup.
- Uses the deterministic `TTSAdapter` CI smoke audio stub (zero Kokoro/Piper production coupling, zero heavy GPU weights required).
- Output `/tmp/smoke_out/smoke_ep000.mp4` matches `ChannelConfig` (`1920x1080`, `30 fps`, `yuv420p`) and passes `pytest tests/integration/test_smoke_pipeline.py`.
- All GitHub Actions diagnostic artifacts (`smoke_ep000.mp4`, Playwright traces) enforce `retention-days: 1`.

### Step 3: Kaggle 30-Second Preview Gate (Pre-Full-Render)
Before launching a full `12:00–16:00` render via `kaggle kernels push`:
1. Dispatch `--preview-sec 30` headless on Kaggle for `episodes/epNNN_slug`.
2. Inspect `0:00–0:20` at **`0%` volume (Mute Autoplay Test)** and confirm Frame 1 Thumbnail Mirror + `1.5–3.0s` incremental visual momentum + zero `CUT_OR_UPGRADE` dead seconds.

### Step 4: Clean Working Tree Check
```bash
git status -s
```
Confirm zero `.mp4`, `.wav`, `.png`, or temporary `/tmp` artifacts leaked into the Git repository.
```

---

**Batch 3 complete (5/5 files; both manual rules strictly `< 10 KB` and strictly binary PASS/FAIL; all 3 skills portable + `< 100 lines`).** Reply **`Proceed to Batch 4`** to generate `config/channel_profile.json`, `config/visual_style.json`, `config/voice_profile.json`, `config/pacing_rules.json`, `scripts/PIPELINE_SPEC.md`, and `tests/TEST_CONTRACT.md`.
