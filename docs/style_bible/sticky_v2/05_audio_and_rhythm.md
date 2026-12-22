# 05 — Audio, Voice Dynamics, Pauses & Music Balance (Reference: Sticky Academy `BXGD_nVi3mo`)

> **Measurement Note:** Voice character, music bed, and SFX observations come from listening directly to the three extracted 25-second clips (`clip_hook.mp4`, `clip_story.mp4`, `clip_climax.mp4`). Timing and WPM figures come from `transcript_words.json` (`faster-whisper medium`, `cuda/float16`) and `shot_metrics.json`. Because `shot_metrics.json` records `has_audio: true` without DSP loudness/BPM extraction, exact LUFS, dB ducking deltas, and music BPM are **unmeasured** here; recommended dB values in Section 5 are starting defaults for `story_factory`'s FFmpeg mix to tune by ear on a 30-second preview.

---

## 1. Quantitative Audio & Speech Profile

| Metric | Measured Value | Source / Note |
| :--- | :--- | :--- |
| Full Runtime | `438.67 s` (`07:19`) | `has_audio: true` |
| Spoken Narration Span | `0.00–434.80 s` (`07:14.80`) | `~3.87 s` end-screen tail (music only) |
| Total Words | `1,238` words | `95` Whisper segments |
| Overall Speaking Rate | **`169.3 WPM`** (`170.8 WPM` active spoken span) | Whole video average |
| Hook Speaking Rate (`00:00–00:30`) | **`182.0 WPM`** (`91` words) | `~7.5%` faster than body |
| `clip_hook.mp4` (`00:00–00:25`) | `76` words (`182.4 WPM` local), `6` cuts | Opening energy burst |
| `clip_story.mp4` (`03:18–03:43`) | `75` words (`180.0 WPM` local), `1` cut | Fast steady explanation |
| `clip_climax.mp4` (`04:25–04:50`) | `72` words (`172.8 WPM` local), `5` cuts | `words_in_clip: 72` (`selection_reason` label notes `71`) |
| Pauses `≥ 0.60 s` | `14` pauses | Max pause **`1.33 s`** |

---

## 2. Voiceover Delivery & Prosody (Observed in 3 Clips)

- **Voice Profile:** Single upbeat, warm, studio-clean male American English narrator (polished human or high-tier neural narration quality) with zero audible room reverb or background noise.
- **Intonation Mechanics:**
  - **Rising hook curiosity:** Clear upward pitch lifts on opening questions (*"buying the dip?"*, *"Tesla?"*, *"what exactly they're buying?"* in `clip_hook.mp4`) and bridge questions (*"shopping for these company slices?"* in `clip_story.mp4`).
  - **Parallel rhythmic punch:** Contrasting pairs use crisp beat-matched cadence (`"Got one share?"` → pause → `"That's one vote."` → `"Got 1,000 shares?"` → pause → `"That's 1,000 votes."` in `clip_climax.mp4`).
  - **Micro-emphasis before visual payoff:** Slight vocal stress on reveal tags (`"dividends"`, `"the big advantage"`) lands right before the corresponding visual card, chart, or stamp enters.
- **Diction & Energy:** Consistently bright, fast-moving, and approachable—never flat lecture monotone, never shouting/hyped trailer style.

---

## 3. Strategic Pause Map (Verified Gaps from `transcript_words.json`)

Pauses are **not** random breathing gaps; they sit right before punchlines, section headers, key terms, or contrast reveals:

| Timestamp Gap | Duration | Triggered Next Phrase / Purpose |
| :--- | :---: | :--- |
| `00:16.84 → 00:17.44` | `0.60 s` | *"Simply put..."* (definition reset after hook question) |
| `00:23.98 → 00:24.98` | `1.00 s` | *"Pretty cool, right?"* (micro-reaction punchline) |
| `00:58.48 → 00:59.09` | `0.61 s` | *"You might be wondering..."* (section question bridge) |
| `01:58.14 → 01:58.80` | `0.66 s` | *"each share's worth..."* (before unit-math number) |
| `02:05.74 → 02:06.56` | `0.82 s` | *"Jordan..."* (introducing new character beat) |
| `03:26.95 → 03:27.67` | `0.72 s` | *"They go to what's called a stock exchange"* (answer reveal) |
| `03:37.22 → 03:38.34` | `1.12 s` | *"NYSE and Nasdaq"* (named exchange reveal) |
| `04:09.56 → 04:10.20` | `0.64 s` | *"Think of them like regular tickets..."* (analogy pivot) |
| `04:16.46 → 04:17.37` | `0.91 s` | *"common stock"* (major category label) |
| `04:30.99 → 04:31.63` | `0.64 s` | *"That's one vote."* (parallel scaling payoff) |
| `05:05.02 → 05:06.35` | **`1.33 s`** | *"preferred stock"* (longest reset between categories) |
| `05:43.81 → 05:44.48` | `0.67 s` | *"Think of preferred stock as a middle ground..."* (summary analogy) |
| `06:13.19 → 06:14.09` | `0.90 s` | *"simple potential growth"* (direct answer payoff) |

*Whisper Timing Caveat:* Whisper occasionally absorbs brief silences into the start of the next word with low confidence (e.g., `"ever"` at `00:05.00–00:06.06`, `prob: 0.039`; `"if"` at `02:46.72–02:47.48`, `prob: 0.052`). Treat `transcript_words.json` word gaps as approximate when syncing micro-pauses.

---

## 4. Music Bed & Transition SFX Discipline

- **Music Bed Character:** One steady, light, cheerful corporate/explainer track (major-key plucked/synth or marimba-like melody over soft, upbeat percussion) runs smoothly underneath all three clips (`00:00–00:25`, `03:18–03:43`, `04:25–04:50`).
- **Dynamic Behavior:** Consistent, unobtrusive background volume that keeps vocal consonants clear; no harsh pumping, no dramatic bass cuts, and no silence drops during the narrator's short pauses.
- **Transition SFX:** **No noticeable heavy whooshes, risers, bass hits, or slapstick pop SFX** across the three inspected clips. Visual snap-cuts and additive cascades rely purely on vocal stress + the steady music groove.
- **Why This Matters:** Validates `story_factory`'s **zero transition SFX** rule—you do **not** need SFX packs to replicate Sticky Academy's watchability.

---

## 5. `story_factory` Audio Implementation Rules (chatterbox_500m + FFmpeg)

1. **TTS Pacing Target (`chatterbox_500m`):**
   - Tune narration speed to approximate **`~165–175 WPM` overall** (optionally ~5% brisker inside the `0–30 s` hook, keeping B1 English diction crystal-clear).
2. **Deterministic Pause Insertion (SSML / Silence Concatenation):**
   - `0.55–0.70 s` before definitions, key numbers, or parallel punchlines.
   - `0.85–1.00 s` before micro-reactions (*"Sounds smart, right?"*) or sub-section labels.
   - `1.10–1.35 s` before major Act/Concept resets (max 2–4 per episode).
   - Keep `~3–4 s` clean music-only tail for YouTube end-screen cards (`end_screen_safe`).
3. **FFmpeg Mix & Loudness Defaults (Starting Point — Measure on 30 s Preview):**
   - Normalize narration loudness around YouTube standard (`~-16` to `-14 LUFS`, `true peak ≤ -1.0 dBTP` via `loudnorm`).
   - Keep a **single copyright-safe light upbeat explainer bed** (neutral/major-key, minimal melodic clutter) gently ducked well beneath speech (typical starting point: **`~-18 to -24 dB` under voiceover**, tuned by ear so consonants never mask).
   - **Zero transition SFX** (preserve existing `story_factory` invariant).
4. **Word-Sync Alignment (`faster-whisper`):**
   - Use word-start timestamps directly for visual `sub_beats[]` (`04_motion_and_pacing.md`), adding a sanity guard for low-confidence stretched tokens (`prob < 0.25`) so a visual pop never fires early inside a silence gap.
5. **Optional Phase-2 Upgrade (Not Blocking):**
   - If you ever want exact reference LUFS/ducking deltas or BPM, run a 1-line FFmpeg `ebur128` / `librosa` check inside Kaggle once—not required to start Phase 2.
