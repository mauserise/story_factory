---
trigger: glob
globs: "scripts/tts/**, scripts/render/ffmpeg*, config/voice_profile.json"
description: Chatterbox 500M & Multilingual TTSAdapter contract, strict Resemble PerTh watermark preservation, zero transition/pop/thud SFX, optional very-low sidechain-ducked BGM, 2-pass -14 LUFS EBU R128 mastering, and external soft subtitles.
---

# Audio, Chatterbox TTS & Loudness Mastering Rules

Read all engine identifiers, loudness targets, ducking levels, and subtitle settings from `@config/voice_profile.json` via `ChannelConfig`.

---

## 1. Production TTS Contract (`Chatterbox 500M` & `Chatterbox Multilingual`)

1. **Abstract Interface (`scripts/tts/base.py`):** Every synthesis backend MUST implement `TTSAdapter` returning `(wav_path, word_timestamps)`. Do **not** couple render scripts directly to a single TTS library.
2. **Production Voice Engine (`scripts/tts/chatterbox_adapter.py`):**
   - Primary English production TTS: MIT-licensed **Chatterbox 500M** using an original/generic non-cloned voice profile.
   - Custom Multi-Language Audio (MLA) upgrades (Rollout Waves 1–3): **Chatterbox Multilingual** (verify license terms prior to commercial rollout).
   - **Hard Voice-Clone Firewall (`GATE-07`):** NEVER clone a real person's voice or imitate a real third-party speaker (triggers mandatory YouTube `AI use = Yes`, violates Sept 23, 2026 Likeness Detection, and breaches Sensitive-Topic Persona rules).
   - **Prosody Modulation:** Modulate TTS emotional intensity and pacing across narrative beats so narration never sounds flat or robotic.
   - **Worker Thread Safety:** Pin `num_threads=1` per CPU/ONNX worker process where applicable to prevent ~45% CPU oversubscription throughput drops.
3. **CI Smoke Stub:** In GitHub Actions 10s smoke tests (`episodes/_fixtures/smoke_ep000`), use a deterministic lightweight `TTSAdapter` CI audio stub rather than Kokoro-82M or Piper production voices.

---

## 2. Resemble PerTh Audio Watermark Preservation (Hard Rule — `GATE-09`)

- MIT-licensed Chatterbox 500M embeds **Resemble PerTh** neural audio watermarks by default. PerTh withstands standard editing, filtering, downsampling, MP3/AAC compression, and 2-pass `-14 LUFS` FFmpeg mastering; YouTube's `verify-ai` does not read PerTh.
- **NEVER run watermark-stripping passes** on Chatterbox audio. Stripping yields zero YouTube monetization advantage while breaking EU AI Act Article 50(2) upstream provenance alignment.

---

## 3. Clean Vocal Clarity for Auto-Dubbing (Zero Transition/Pop/Thud SFX)

1. **SFX Disabled:** **DISABLE transition SFX, chapter stings, and dense pop/thud/stamp micro-SFX completely** (including on Guillotine visual cuts). Keep the narration bed clean so Chatterbox prosody and YouTube Native Auto-Dubbing / Expressive Speech transcription achieve maximum vocal clarity.
2. **Optional Very-Low Ducked BGM Only:** Background music is **optional** (`default: off` or `very_low_ducked`). If used:
   - Source MUST be 100% original, MIT/public-domain, or cleared royalty-free with **ZERO Content ID risk** (any active Content ID claim disqualifies or stalls YouTube Auto-Dubbing eligibility for days even after release).
   - Apply strict **sidechain ducking** at very low volume under voiceover so vocal isolation is never degraded.
3. **Audio-First Pipeline Order:** Generate and lock the mastered narration WAV + exact `word_timestamps` FIRST, then align visual beats (a fraction of a second ahead of speech) and external subtitles.

---

## 4. Two-Pass FFmpeg EBU R128 Mastering & External Soft Subtitles

- **Loudness Standard (`GATE-04`):** Master every English and custom MLA audio track via **2-pass FFmpeg EBU R128 `loudnorm`**:
  - Integrated loudness target: **`-14 LUFS`**
  - True peak ceiling: **`TP <= -1.5 dBTP`**
- **Long-Form Muxing (`scripts/render/ffmpeg_muxer.py`):** Mux 16:9 long-form MP4 cleanly with mastered audio (`-movflags +faststart`), zero burned-in full subtitles.
- **External Soft Subtitles (`MLA-05`):** Export clean, timestamp-aligned `.srt` / `.vtt` subtitle files matching each approved language track for upload in YouTube Studio (never rely solely on unverified ASR).
