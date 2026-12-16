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
