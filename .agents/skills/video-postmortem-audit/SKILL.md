---
name: video-postmortem-audit
description: Runs closed-loop post-mortem forensic audits on finished rendered .mp4 videos (9–10 min 16:9 explainers and 35–55s vertical Shorts/Reels) using $0 local CLI telemetry (FFmpeg, scripts/deadair.py, scripts/retention_audit.py) paired with Google AI Studio / Gemini multimodal review, logs timestamped findings in docs/video_audit_log.md, and maps P0/P1 flaws to surgical preventive patches in story_factory. Use whenever auditing a finished .mp4 video, running a post-render or 48h post-publish retention post-mortem, or updating pipeline rules from video defects. Don't use for pre-production script drafting or episode generation (use /new-episode instead).
---

# Post-Mortem Video Audit System (`video-postmortem-audit`)

> **Core Rule:** NEVER re-edit already-rendered `.mp4` files. Every audit exists strictly for **closed-loop learning** — diagnosing exact `MM:SS` flaws and shipping surgical preventive patches to `story_factory` so future episodes (`ep07+`) never repeat them.
> **Budget Invariant:** Strict **`$0.00/month`** (Google AI Studio / Gemini + local FFmpeg + Python stdlib CLIs + GitHub + NotebookLM). Zero paid APIs or SaaS.
> **Black-Box CLI Policy:** Invoke `scripts/deadair.py`, `scripts/retention_audit.py`, and `scripts/validate_build.py` as black-box CLIs (`--help` to inspect flags) rather than reading script source code into context.

## Progressive Disclosure References
Load these bundled files on demand during execution:
- **`references/audit_rubric.md`** — Full 10-dimension (100-pt) rubric, behavioral anchors, Hard Score Caps, P0/P1/P2 SLAs, 6-gate `SHORTS_35_55S` Fast-Audit Mode, and the complete **Root-Cause-to-Repo Mapping Table**.
- **`references/ai_studio_prompt.md`** — Ready-to-paste **Google AI Studio / Gemini Master Audit Prompt** (Long-Form + `SHORTS_35_55S` override, strict `MM:SS` evidence, zero generic praise, Markdown + machine-parseable JSON output).

---

## Step 1 — Select Audit Mode & Gather Context

Choose ONE mode before running telemetry:
- **`MODE_A_PRE_UPLOAD` (Post-Render Forensic Audit):** Run immediately after rendering the final 9–10 min 16:9 `.mp4` (no YouTube Studio analytics yet). Inputs: `.mp4`, `episodes/<ep>/00_packaging_lock.json`, `episodes/<ep>/youtube_upload_pack.md`, and optional transcript (`.srt`/`.vtt`/Whisper `.json`).
- **`MODE_B_POST_PUBLISH` (48h+ Retention-Correlated Post-Mortem):** Run 48h–30d after publishing. Adds YouTube Studio Audience Retention CSV (`retention.csv`) + CTR / 30s Retention / AVD snapshot so `>= 4%` viewer exit cliffs are correlated directly with observed video flaws.
- **`SHORTS_35_55S` (Vertical Clip Fast-Audit):** Run on a rendered `35–55s` 9:16 vertical `.mp4` (YouTube Shorts, Instagram Reels, Facebook Unified Reels) against the 6-gate vertical rubric and 2026 Universal Safe Box (`x: 65–888, y: 288–1248`).

---

## Step 2 — Layer A: Run `$0` Local CLI Telemetry (Ground Truth)

Because Gemini default video understanding samples at **1 FPS** and **1 Kbps mono audio**, collect exact loudness, dead-air, and retention-cliff metrics locally FIRST so Gemini never guesses sub-second or dB measurements:

```bash
# Inspect CLI flags (black-box)
python3 scripts/deadair.py --help
python3 scripts/retention_audit.py --help

# 1. Optional FFmpeg exact duration, resolution, FPS, integrated LUFS & True Peak
ffprobe -v error -show_entries format=duration -show_entries stream=width,height,r_frame_rate -of default=noprint_wrappers=1 path/to/episode.mp4
ffmpeg -i path/to/episode.mp4 -af ebur128=peak=true -f null - 2>&1 | tail -n 15

# 2. Exact dead-air (>0.35s), filler, and repeated-take EDL (when transcript exists)
python3 scripts/deadair.py path/to/transcript.srt --floor 0.35 --json

# 3. MODE_B_POST_PUBLISH ONLY: Exact YouTube Studio retention cliffs (>=4% drops) & mid-video slide
python3 scripts/retention_audit.py path/to/retention.csv --duration <SECONDS> --transcript path/to/transcript.srt --json
```

Target audio telemetry baselines (flag deviations as Layer A evidence):
- **Integrated Loudness:** `-16 to -14 LUFS` | **True Peak:** `< -1.0 dBTP` | **Dead Air:** zero unintended gaps `> 0.35s` (`> 0.25s` for `SHORTS_35_55S`).

---

## Step 3 — Layer B: Run Google AI Studio / Gemini Multimodal Watch Pass

1. Open **Google AI Studio** (`$0` / Google AI Pro tier, Gemini Pro multimodal model; enable high `media_resolution` if available).
2. Upload the finished `.mp4` (standard single-pass video understanding supports up to 10 minutes — exact fit for our 9–10 min explainers).
3. Open **`references/ai_studio_prompt.md`**, copy the Master Audit Prompt, and fill in the `EPISODE CONTEXT` block:
   - Episode ID, Audit Mode, Locked Title, Locked Thumbnail Visual & Text, `expectation_contract`, `exceed_mechanism`, Planned Chapters, and the Layer A telemetry JSON from Step 2.
4. Run the prompt and verify the returned output satisfies **both** evidence gates before accepting it:
   - Every flaw cites exact `MM:SS–MM:SS`, verbatim quote (when audio-related), and visible frame observation.
   - Raw score (0–100), triggered Hard Cap(s), Final Score (`min(raw, lowest_cap)`), and fenced JSON block are all present and internally consistent.
   - Any sub-second visual/audio suspicion is tagged `[VERIFY_LOCALLY]` rather than asserted as fact.

---

## Step 4 — Log Findings in `docs/video_audit_log.md`

Append a clean structured entry to **`docs/video_audit_log.md`** containing:
1. Episode ID, Audit Mode, Date, Raw Score, Triggered Cap(s), Final Score, P0/P1/P2 counts, and Verdict (`PASS >= 88 & 0 P0` vs. `ITERATE_PIPELINE`).
2. Every P0, P1, and P2 flaw with `MM:SS` evidence and mapped `story_factory` root-cause file(s).
3. Updated **P2 Recurrence Tracker** (Rule-of-Two counter across episodes).
4. Top 3 repeatable wins (with `MM:SS`) and Top 3 extractable `35–55s` vertical clip timestamps (handed off to `/shorts-repurposer`).
5. **NotebookLM Synthesis Cadence:** Every **3 audited episodes**, export `docs/video_audit_log.md` alongside `docs/analytics_log.md` into NotebookLM (`$0`) to surface cross-episode systemic patterns before updating core templates.

> **Separation of Concerns:** Keep `docs/analytics_log.md` owned by `05_growth_analyst.md` (channel KPIs, CTR/AVD/Funnel EPM, packaging playbook). Keep `docs/video_audit_log.md` focused on timestamped `.mp4` craft forensics, P0/P1/P2 recurrence, and preventive repo patches.

---

## Step 5 — Execute Closed-Loop Preventive Patches (Strict Governance)

Consult the **Root-Cause-to-Repo Mapping Table** in `references/audit_rubric.md` and enforce ALL 5 Patch Governance Rules:

1. **Max 3 Preventive Patches Per Episode:** Ship fixes for ALL **P0** flaws plus the highest-leverage **P1** flaws, capped at **3 targeted diffs per audit** to prevent rule thrash.
2. **Rule of Two for P2 Flaws:** Log P2 polish issues in `docs/video_audit_log.md`, but **NEVER** patch `.agents/rules/*` or `scripts/*` for a P2 until it recurs in **`>= 2` distinct episodes**.
3. **Prefer Deterministic Code Over Rule Prose:** Whenever a flaw is machine-checkable (e.g., `motion/*.html` mobile font size `< 40px`, script-vs-screen number mismatch, chapter spacing, dead-air regex), add a deterministic assertion to `scripts/validate_build.py` (following `07_scripts_python_guardrails.md` — Python 3.12 stdlib only) instead of appending prose rules.
4. **Mandatory `< 15,500`-Byte Rule Buffer (CI Hard Cap `< 16,000 B`):** Before editing any `.agents/rules/*.md` file (especially tight-headroom rules like `01_writer_hook.md` and `03_visual_director.md`), check byte size with `wc -c .agents/rules/*.md`. Compress or deduplicate superseded lines so every rule stays strictly `< 15,500` bytes (CI fails at `>= 16,000` bytes).
5. **Protected Episodes Lock:** NEVER modify `episodes/ep01_*` through `episodes/ep05_*` (or any already-completed episode) during post-mortem patching.

---

## Step 6 — Mandatory Verification Before Committing Patches

After applying any preventive patch to `story_factory`, run all checks until 100% green:

```bash
python3 -m py_compile scripts/*.py
wc -c .agents/rules/*.md                                              # ALL must be < 16000 bytes
python3 scripts/validate_build.py episodes/ep05_tap_to_pay_trap --check --strict-thumbnails
python3 scripts/validate_build.py episodes/ep06_free_shipping_trap --check --strict-thumbnails
git diff episodes/                                                    # MUST be empty
```

Record the merged PR / commit hash in the episode's `Applied Preventive Patches` row in `docs/video_audit_log.md`.
