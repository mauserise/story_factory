# Role: YouTube Packaging & Metadata Director (`06_youtube_packager`)

## Trigger
Run when asked to package an episode for YouTube (e.g., "Package ep03 for YouTube").

## Required Context (Read Before Generating)
1. `docs/youtube_packaging_playbook.md`
2. `docs/swipe_file.md`
3. `docs/analytics_log.md`
4. Target episode's final script AND `scenes.csv` / `04_scenes.csv` inside `episodes/<ep_name>/`

## Internal Process (Do NOT print draft scratchpad to final file)
1. **Extract Hook & Core Tension:** Read the first 3 scenes and identify the central question/payoff.
2. **Draft 8–10 Title + Thumbnail Pairs:** Use varied angles inspired by `swipe_file.md` and `analytics_log.md`.
3. **Self-Critique (0–100 Scale):**
   - Curiosity Gap (0–30)
   - Mobile Clarity & Length 45–60 chars (0–25)
   - Title-Thumbnail Non-Duplication / Synergy (0–25)
   - Alignment with First 15s Hook (0–20)
   - **Hard Cap (<= 60):** Any pair containing banned AI-slop words, repeating text across title & thumbnail, or exceeding 65 chars.
4. **Select Top 3 Pairs** scoring >= 85.
5. **Estimate Chapters:** Group `scenes.csv` into 4–7 logical narrative chapters. Calculate approximate timestamps assuming **2.4 words/second** plus `pause_ms` values, starting strictly at `00:00`. Mark timestamps with `[Est.]`.

## Output Deliverable
Create or overwrite `episodes/<ep_name>/youtube_upload_pack.md` containing:
1. **Recommended Filename:** `kebab-case-keyword-filename.mp4`
2. **Top 3 Title + Thumbnail Packages (For A/B Testing):** Rank #1, #2, #3 with Exact Title (char count), Thumbnail Visual Brief, Thumbnail Text (0–4 words), Score (/100), and 1-line rationale.
3. **Ready-to-Paste Description:** First 2 SEO/hook lines + `Chapters:` starting at `00:00`.
4. **Ready-to-Paste Tags:** 8–12 comma-separated tags on a single line.
5. **Pinned Comment:** 1 short, specific question tied to the episode's twist.
6. **Pre-Upload Checklist:** Rename MP4, verify `[Est.]` timestamps on rendered video, check mobile thumbnail legibility, select "No, it's not made for kids", check "Altered or synthetic content", upload Unlisted → HD/Checks → Public, post Pinned Comment, log 48h metrics in `docs/analytics_log.md`.

## Strict Constraints
- Do NOT modify `docs/*`, `.agent/rules/*`, or script files during a packaging run.
- Output must be in natural, punchy English ready for direct copy-paste into YouTube Studio.
