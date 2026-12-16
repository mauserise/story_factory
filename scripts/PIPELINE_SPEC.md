# `scripts/` Engine & Canonical Validator Specification

Every Python module under `scripts/` MUST be parameterized exclusively through `ChannelConfig` (`scripts/core/config_loader.py`), contain zero hardcoded magic numbers (resolution, FPS, colors, margins, voice speeds), and never mutate episode data during engine upgrades.

---

## 1. Canonical Module Layout

| Path | Responsibility & Contract |
| :--- | :--- |
| `scripts/cli.py` | Unified CLI supporting `--dry-run` (schema + timeline/layer math only), `--smoke --episode episodes/_fixtures/smoke_ep000` (10s CI render), `--preview-sec 30` (Kaggle 30s Mute Autoplay preview), `tts` subcommand, and full episode render. |
| `scripts/validate_build.py` | **THE canonical single deterministic validator** (`python3 scripts/validate_build.py episodes/ --check`). Consolidates config schema validation, sharded data-bank validation, code hygiene, episode timeline, packaging, and compliance checks. |
| `scripts/bootstrap/init_project.py` | Idempotent `<30-minute` template initializer: validates CLI inputs against `config/schemas/`, writes fresh `config/*.json`, resets channel framing in `AGENTS.md`, purges `episodes/ep*` while preserving `episodes/_fixtures/smoke_ep000/`, stamps fresh Kaggle Dataset slug into manifest templates. |
| `scripts/core/config_loader.py` | Validates and loads `config/{channel_profile,visual_style,voice_profile,pacing_rules}.json` into typed `ChannelConfig`, plus lazy shard loaders for `config/study_bank/index.json` -> `studies_01..06.json` and `config/topic_roadmap/defaults.json` -> `ep001_ep013.json` / `ep014_ep025.json`. |
| `scripts/core/contracts.py` | Typed dataclasses/Pydantic models: `ChannelConfig`, `EpisodeScript`, `Scene`, `IncrementalLayerEvent`, `ThumbnailPackage`, `VisualLock`, `EditorialAuditTrail`, `AssetManifest`. |
| `scripts/tts/base.py` | Abstract `TTSAdapter` contract returning `(wav_path: Path, word_timestamps: list[WordTimestamp])`. |
| `scripts/tts/chatterbox_adapter.py` | Production MIT **Chatterbox 500M** adapter (generic non-cloned voice, modulated prosody, Resemble PerTh preserved) + **Chatterbox Multilingual** adapter for Wave 1–3 MLA + deterministic `TTSAdapter` CI smoke stub (`num_threads=1` on CPU sub-workers). |
| `scripts/render/playwright_stage.py` | Headless Chromium (`channel="chromium"`, `args=["--no-sandbox", "--disable-dev-shm-usage"]`, `with sync_playwright() as p:`, `finally:` cleanup, browser recycling), virtual JS clock (`1000 / fps` ms), `omit_background=True` + transparent CSS, locked `Rough.js` seed (`Rough.js`, `Rough Notation`, `Vivus`), 1280×720 thumbnail renderer + `Pillow`/`OpenCV` post-polish. |
| `scripts/render/opencv_compositor.py` | Type B zero-wobble subpixel Ken Burns via `cv2.warpAffine` (`float32` cubic-eased matrix, `INTER_LANCZOS4` / `INTER_CUBIC`) piped raw to FFmpeg + visual activity telemetry (`>= 40%` check). |
| `scripts/render/ffmpeg_muxer.py` | NVENC preflight (`h264_nvenc` -> CPU `libx264` fallback), Type A RGBA PNG / VP9 `yuva420p` alpha overlay (`-framerate <fps>` before `-i`), 2-pass EBU R128 mastering (`-14 LUFS`, `TP <= -1.5 dBTP`, zero transition/pop/thud SFX, optional very-low sidechain-ducked BGM), stream-copy concat (`ffmpeg -f concat -safe 0 -i list.txt -c copy`), and `.srt`/`.vtt` soft-subtitle exporter. |
| `scripts/render_vertical.py` | **Optional** vertical Shorts extraction module: extracts a `30–45s` self-contained paradox/stat and recomposes characters/props natively for `9:16` — NEVER blind-crops `16:9`. |

---

## 2. Deterministic Checks Enforced by `scripts/validate_build.py`

Invocation: `python3 scripts/validate_build.py episodes/ --check` (exit `0` on full pass; non-zero with explicit violation codes on any failure).

1. **Config & Sharded Data Bank Integrity:**
   - Validate `config/{channel_profile,visual_style,voice_profile,pacing_rules}.json` against Draft 2020-12 `config/schemas/*.schema.json` with zero unknown keys.
   - Validate every `shard_file` listed in `config/study_bank/index.json` exists, stays `< 16 KB`, and contains every indexed `study_id` without duplicates.
   - Validate `config/topic_roadmap/defaults.json` and both episode shards (`ep001_ep013.json`, `ep014_ep025.json`) stay `< 16 KB`, use lowercase `epNNN` IDs, and link only to valid `study_id` entries.
2. **Engine Hygiene & Clean Git Tree:**
   - Reject hardcoded magic numbers (`1920`, `1080`, `24fps`, `30fps` literals outside config loaders/tests) in `scripts/`.
   - Reject any `.mp4`, `.wav`, or `.png` binary tracked or untracked inside `episodes/` (outside `/tmp`).
3. **Episode Naming, Provenance, Uniqueness & Compliance Firewall:**
   - Enforce lowercase directory naming (`epNNN_slug`, ignoring frozen `_fixtures/smoke_ep000`) and matching `episode_id` (`epNNN`).
   - Confirm `brief.md` exists, every cited `study_id` resolves in `config/study_bank/`, **non-duplicated hook structures across consecutive episodes** (`primary_hook_archetype` + opening hook framing do not repeat identically across back-to-back episodes), zero overlap with the 6 banned clichés in `config/topic_roadmap/defaults.json`, and zero AI financial advisor persona / stock-pick / personalized investment directive flags.
   - Confirm non-advisory educational disclaimer flag and (when `status == "ready_to_publish"`) `editorial_audit_trail` commit hash + named human editor approval timestamp (`GATE-10`).
4. **Intro, Sticky Academy Layering & Storyboard Timing (Unified JSON):**
   - Fail if `0:00–0:30` contains any `logo`, `intro_bumper`, `brand_sting`, or `subscribe_cta` (and zero subscribe CTA in first 60s).
   - Fail if intro duration `> 45s` (warn/flag outside `20–30s` / `50–70` words).
   - Verify `scene_number == 1` explicitly includes `thumb_color_palette` colors and `thumb_key_prop` from the approved thumbnail visual lock.
   - Verify Sticky Academy incremental visual micro-updates fire every `<= 3.0s` inside `0:00–0:20` and `<= 6.0s` in the body (static backgrounds `6–15+s` allowed), achieving `>= 40%` total visual activity.
   - Verify motion anti-clustering: `consecutive_same_heavy_type == 0`, `type_D_count <= 3` AND `type_D_gap >= 25` scenes (target `25–45` scenes / `~2.5–4.5 min`), `type_C` hold `>= 2.0s`, `type_A` highlight `<= 30%`, max `3` characters/scene (`1–2` recurring core), zero burned-in full subtitles, kinetic callouts `<= 3 words`.
   - Verify any `pending_visual_callback: true` ("Cat in a Wig") or `mid_sentence_guillotine` has a matching explicit resolution beat later in the timeline.
   - Verify non-smoke long-form runtime `>= 485s` (`8:05`), `1s` silent pauses respect `60–90s` opening safe zone and `80%` outro cutoff, Act-3 contains `hidden_layer_twist` + `opening_character_callback` + `compressed_45s_practical_shift`, ZERO `selective_recap`, ZERO banned closing cues (`in conclusion`, `to summarize`, `that's it for this video`, `in the end`, `to recap`, `finally`), and `10–15s` Link–Curiosity–Promise end-screen bridge.
5. **3-Variant Programmatic Packaging Checks:**
   - Verify exactly 3 thumbnail variants (`A_visual_conflict_split_contrast`, `B_extreme_emotion_mystery_object`, `C_contrarian_scale_shock`) exist in episode JSON.
   - Verify on-thumbnail text for each variant is `<= 3 words` and never duplicates the episode title verbatim.
   - Verify `foreground_left`, `conflict_right`, `text_zone`, `bottom_right_empty: true`, `style_lock_ref`, `expectation_contract`, and `exceed_mechanism` are present on every variant.
