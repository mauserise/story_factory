# BATCH 4 — FULL UNCOMPRESSED FILES

## File 1/6: `config/channel_profile.json`

```json
{
  "schema_version": "1.0.0",
  "channel_name": "Money Psychology Lab",
  "niche_slug": "money_psychology_behavioral_economics",
  "format": "faceless_2d_explainer",
  "aspect_ratio": "16:9",
  "optional_vertical_shorts_module": "scripts/render_vertical.py",
  "language_level": "CEFR_B1",
  "original_language": "English (United States)",
  "target_geos": ["US", "UK", "CA", "AU", "CH", "DE"],
  "naming_convention": {
    "episode_id_pattern": "^ep[0-9]{3}$",
    "episode_dir_pattern": "^ep[0-9]{3}_[a-z0-9_]+$",
    "smoke_fixture_dir": "episodes/_fixtures/smoke_ep000",
    "purge_glob": "episodes/ep*"
  },
  "target_runtime": {
    "min_midroll_seconds": 485,
    "ideal_min_seconds": 720,
    "ideal_max_seconds": 960
  },
  "compliance_firewall": {
    "framing": "educational_behavioral_psychology",
    "allow_ai_financial_advisor_persona": false,
    "allow_personalized_financial_advice": false,
    "allow_individual_stock_picks": false,
    "allow_wealth_management_directives": false,
    "require_non_advisory_disclaimer": true,
    "require_country_and_year_stamp_on_rules": true,
    "paid_promo_checkbox_required_if_sponsored": true,
    "not_made_for_kids": true,
    "studio_ai_use_default": "No",
    "about_section_methodology_required": true,
    "ypp_2027_maintenance_min_longform_per_90d": 2,
    "dedicated_isolated_adsense_2fa": true
  },
  "data_banks": {
    "study_bank_index": "config/study_bank/index.json",
    "topic_roadmap_defaults": "config/topic_roadmap/defaults.json"
  },
  "mla_rollout": {
    "manual_review_before_publish": true,
    "english_baseline_min_uploads": 5,
    "wave_1_expressive": ["de", "es", "fr"],
    "wave_2_expressive": ["pt"],
    "wave_3_custom_mla": ["ja", "ko", "nl"],
    "hold_conditional": ["hi"],
    "retention_30d_drop_threshold_pct": 25
  }
}
```

---

## File 2/6: `config/visual_style.json`

```json
{
  "schema_version": "1.0.0",
  "canvas": {
    "width": 1920,
    "height": 1080,
    "aspect_ratio": "16:9",
    "fps": 30,
    "min_fps_exclusive": 25,
    "pixel_format": "yuv420p"
  },
  "encoding": {
    "nvenc_codec": "h264_nvenc",
    "nvenc_preset": "p4",
    "nvenc_rc": "vbr",
    "nvenc_cq": 21,
    "cpu_fallback_codec": "libx264",
    "cpu_fallback_crf": 19,
    "cpu_fallback_preset": "medium",
    "movflags": "+faststart",
    "alpha_overlay_format": "yuva420p"
  },
  "playwright": {
    "channel": "chromium",
    "launch_args": ["--no-sandbox", "--disable-dev-shm-usage"],
    "omit_background": true,
    "virtual_clock_step_ms": 33.333333,
    "rough_js_seed": 42,
    "allow_line_boil_wobble": false,
    "allowed_js_libs": ["roughjs", "rough-notation", "vivus"]
  },
  "palette_tokens": {
    "background_paper": "#F7F5F0",
    "background_muted_night": "#1C2331",
    "ink_primary": "#1A1D24",
    "accent_primary": "#2B59C3",
    "accent_warning": "#D64545",
    "accent_positive": "#2E8B57",
    "accent_highlight": "#F4C430"
  },
  "typography": {
    "primary_font": "Inter, Arial, sans-serif",
    "callout_weight": 800,
    "stroke_width_px": 3
  },
  "sticky_academy_layering": {
    "allow_static_backgrounds": true,
    "intro_micro_update_interval_sec": [1.5, 3.0],
    "body_micro_update_interval_sec": [3.0, 6.0],
    "min_visual_activity_pct": 40
  },
  "characters": {
    "core_recurring_min": 1,
    "core_recurring_max": 2,
    "max_per_scene": 3,
    "distinct_visual_traits_per_character": 1,
    "posture_over_facial_detail": true
  },
  "motion_tiers": {
    "type_A_share_pct": 45,
    "type_A_max_frame_highlight_pct": 30,
    "type_B_share_pct": 25,
    "type_B_interpolation": "INTER_LANCZOS4",
    "type_B_min_scene_gap": 6,
    "type_C_share_pct": 20,
    "type_C_min_scene_gap": 12,
    "type_C_min_hold_sec": 2.0,
    "type_D_share_pct": 10,
    "type_D_max_per_episode": 3,
    "type_D_target_per_episode": 2,
    "type_D_min_scene_gap": 25,
    "consecutive_same_heavy_type": 0
  },
  "thumbnails": {
    "width": 1280,
    "height": 720,
    "min_legibility_check_px": [168, 94],
    "required_variants": [
      "A_visual_conflict_split_contrast",
      "B_extreme_emotion_mystery_object",
      "C_contrarian_scale_shock"
    ],
    "max_words": 3,
    "allow_title_duplication": false,
    "max_visual_elements": 3,
    "target_negative_space_pct": 50,
    "bottom_right_empty": true,
    "required_spatial_zones": ["foreground_left", "conflict_right", "text_zone"],
    "max_background_contextual_symbols": 1,
    "text_style": {
      "font_family": "sans-serif",
      "weight": "bold",
      "fill": "#FFFFFF",
      "outline": "#000000",
      "outline_thick": true,
      "drop_shadow": true
    },
    "post_polish_engine": "python_pillow_opencv"
  },
  "end_screen": {
    "max_clickable_elements": 2,
    "uncluttered_safe_zone": true
  }
}
```

---

## File 3/6: `config/voice_profile.json`

```json
{
  "schema_version": "1.0.0",
  "production_engine": "chatterbox_500m",
  "license": "MIT",
  "voice_type": "original_generic_non_cloned",
  "allow_real_person_voice_cloning": false,
  "custom_mla_engine": "chatterbox_multilingual",
  "ci_smoke_engine": "deterministic_tts_stub",
  "worker_num_threads": 1,
  "modulate_emotional_prosody": true,
  "watermark_policy": {
    "provider": "resemble_perth",
    "preserve_perth_watermark": true,
    "allow_watermark_stripping": false
  },
  "audio_layering": {
    "allow_transition_sfx": false,
    "allow_pop_thud_sfx": false,
    "bgm_mode": "optional_very_low_sidechain_ducked",
    "bgm_default_enabled": false,
    "bgm_require_zero_content_id_risk": true
  },
  "mastering": {
    "method": "ffmpeg_2pass_ebu_r128",
    "target_lufs": -14.0,
    "max_true_peak_dbtp": -1.5,
    "lra": 11.0,
    "sample_rate_hz": 48000
  },
  "subtitles": {
    "burned_in_full_subtitles_longform": false,
    "kinetic_callout_max_words": 3,
    "external_soft_subtitle_formats": ["srt", "vtt"]
  }
}
```

---

## File 4/6: `config/pacing_rules.json`

```json
{
  "schema_version": "1.0.0",
  "runtime": {
    "hard_min_seconds": 485,
    "ideal_min_seconds": 720,
    "ideal_max_seconds": 960
  },
  "narration": {
    "wpm_min": 130,
    "wpm_max": 150,
    "breathing_space_spoken_density": 0.80,
    "max_ideas_per_sentence": 1,
    "central_questions_per_video": 1
  },
  "intro": {
    "target_min_seconds": 20,
    "target_max_seconds": 30,
    "auto_fail_over_seconds": 45,
    "target_min_words": 50,
    "target_max_words": 70,
    "title_thumb_mirror_window_seconds": 5,
    "input_bias_window_seconds": [5, 25],
    "cold_viewer_context_max_sentences": 2,
    "primary_hook_archetypes_per_episode": 1,
    "max_doac_levers": 2,
    "allow_logo_or_sting_in_first_30s": false,
    "allow_subscribe_cta_in_first_60s": false
  },
  "visual_updates": {
    "intro_0_20s_interval_seconds": [1.5, 3.0],
    "body_interval_seconds": [3.0, 6.0],
    "min_visual_activity_pct": 40,
    "audio_first_visual_lead": true
  },
  "body_structure": {
    "narrative_arc": "7_block_value_escalation_but_therefore",
    "allow_selective_recap": false,
    "attention_reset_interval_seconds": [60, 90],
    "midpoint_refresh_pct": 50,
    "silent_section_pause_seconds": 1.0,
    "ad_pause_opening_safe_zone_seconds": [60, 90],
    "ad_pause_outro_cutoff_pct": 80,
    "optional_midroll_cta_seconds": [5, 7]
  },
  "act3_and_outro": {
    "required_beats": [
      "hidden_layer_twist",
      "opening_character_callback",
      "compressed_45s_practical_shift"
    ],
    "practical_shift_seconds": 45,
    "allow_checklist_ending": false,
    "end_screen_bridge_seconds": [10, 15],
    "youtube_end_screen_window_seconds": [5, 20],
    "banned_closing_cues": [
      "in conclusion",
      "to summarize",
      "that's it for this video",
      "in the end",
      "to recap",
      "finally"
    ]
  }
}
```

---

## File 5/6: `scripts/PIPELINE_SPEC.md`

```markdown
# `scripts/` Engine & Canonical Validator Specification

Every Python module under `scripts/` MUST be parameterized exclusively through `ChannelConfig` (`scripts/core/config_loader.py`), contain zero hardcoded magic numbers (resolution, FPS, colors, margins, voice speeds), and never mutate episode data during engine upgrades.

---

## 1. Canonical Module Layout

| Path | Responsibility & Contract |
| :--- | :--- |
| `scripts/cli.py` | Unified CLI supporting `--dry-run` (schema + timeline/layer math only), `--smoke --episode episodes/_fixtures/smoke_ep000` (10s CI render), `--preview-sec 30` (Kaggle 30s Mute Autoplay preview), `tts` subcommand, and full episode render. |
| `scripts/validate_build.py` | **THE canonical single deterministic validator** (`python3 scripts/validate_build.py episodes/ --check`). Consolidates config schema validation, sharded data-bank validation, code hygiene, episode timeline, packaging, and compliance checks. |
| `scripts/bootstrap/init_project.py` | Idempotent `<30-minute` template initializer: validates CLI inputs against `config/schemas/`, writes fresh `config/*.json`, resets channel framing in `AGENTS.md`, purges `episodes/ep*` while preserving `episodes/_fixtures/smoke_ep000/`, stamps fresh Kaggle Dataset slug into manifest templates. |
| `scripts/core/config_loader.py` | Validates and loads `config/{channel_profile,visual_style,voice_profile,pacing_rules}.json` into typed `ChannelConfig`, plus lazy shard loaders for `config/study_bank/index.json` -> `studies_01..05.json` and `config/topic_roadmap/defaults.json` -> `ep001_ep013.json` / `ep014_ep025.json`. |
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
3. **Episode Naming, Provenance & Compliance Firewall:**
   - Enforce lowercase directory naming (`epNNN_slug`, ignoring frozen `_fixtures/smoke_ep000`) and matching `episode_id` (`epNNN`).
   - Confirm `brief.md` exists, every cited `study_id` resolves in `config/study_bank/`, zero overlap with the 6 banned clichés in `config/topic_roadmap/defaults.json`, and zero AI financial advisor persona / stock-pick / personalized investment directive flags.
   - Confirm non-advisory educational disclaimer flag and (when `status == "ready_to_publish"`) `editorial_audit_trail` commit hash + named human editor approval timestamp (`GATE-10`).
4. **Intro, Sticky Academy Layering & Storyboard Timing (Unified JSON):**
   - Fail if `0:00–0:30` contains any `logo`, `intro_bumper`, `brand_sting`, or `subscribe_cta` (and zero subscribe CTA in first 60s).
   - Fail if intro duration `> 45s` (warn/flag outside `20–30s` / `50–70` words).
   - Verify `scene_number == 1` explicitly includes `thumb_color_palette` colors and `thumb_key_prop` from the approved thumbnail visual lock.
   - Verify Sticky Academy incremental visual micro-updates fire every `<= 3.0s` inside `0:00–0:20` and `<= 6.0s` in the body (static backgrounds `6–15+s` allowed), achieving `>= 40%` total visual activity.
   - Verify motion anti-clustering: `consecutive_same_heavy_type == 0`, `type_D_count <= 3` AND `type_D_gap >= 25` scenes, `type_C` hold `>= 2.0s`, `type_A` highlight `<= 30%`, max `3` characters/scene (`1–2` recurring core), zero burned-in full subtitles, kinetic callouts `<= 3 words`.
   - Verify any `pending_visual_callback: true` ("Cat in a Wig") or `mid_sentence_guillotine` has a matching explicit resolution beat later in the timeline.
   - Verify non-smoke long-form runtime `>= 485s` (`8:05`), `1s` silent pauses respect `60–90s` opening safe zone and `80%` outro cutoff, Act-3 contains `hidden_layer_twist` + `opening_character_callback` + `compressed_45s_practical_shift`, ZERO `selective_recap`, ZERO banned closing cues (`in conclusion`, `to summarize`, `that's it for this video`, `in the end`, `to recap`, `finally`), and `10–15s` Link–Curiosity–Promise end-screen bridge.
5. **3-Variant Programmatic Packaging Checks:**
   - Verify exactly 3 thumbnail variants (`A_visual_conflict_split_contrast`, `B_extreme_emotion_mystery_object`, `C_contrarian_scale_shock`) exist in episode JSON.
   - Verify on-thumbnail text for each variant is `<= 3 words` and never duplicates the episode title verbatim.
   - Verify `foreground_left`, `conflict_right`, `text_zone`, `bottom_right_empty: true`, `style_lock_ref`, `expectation_contract`, and `exceed_mechanism` are present on every variant.
```

---

## File 6/6: `tests/TEST_CONTRACT.md`

```markdown
# `tests/` Verification & Smoke Pipeline Contract

All tests MUST execute cleanly inside Ubuntu 24.04 Linux (Antigravity Remote Agents, GitHub Actions, or Kaggle) with zero reliance on 4 GB Windows hosts and zero heavy GPU weights during CI.

---

## 1. Unit Test Suite (`tests/unit/` — Runs on `ubuntu-slim`)

Executed sequentially inside the single consolidated PR CI job alongside `ruff check` and `scripts/validate_build.py`:

1. **Schema & Config Loader Tests (`test_config_loader.py`):**
   - Validate `config/{channel_profile,visual_style,voice_profile,pacing_rules}.json` against Draft 2020-12 `config/schemas/*.schema.json`.
   - Confirm unknown keys, `fps <= 25`, `burned_in_full_subtitles_longform: true`, `preserve_perth_watermark: false`, or `allow_transition_sfx: true` raise validation errors.
   - Confirm sharded loaders resolve all 49 studies + 2 supplemental notes across `config/study_bank/studies_01..05.json` and all 25 topics across `config/topic_roadmap/{ep001_ep013,ep014_ep025}.json`, and confirm every shard is strictly `< 16 KB`.
2. **Canonical Validator Tests (`test_validate_build.py`):**
   - Positive test against `episodes/_fixtures/smoke_ep000/script.json` and a synthetic `12:00` episode in `/tmp`.
   - Negative tests confirming failures on: missing `thumb_key_prop` in Scene 1, logo/sting in `0:00–0:30`, intro `> 45s`, dead static stretch `> 3.0s` in `0:00–0:20` without incremental micro-update, `> 3` words on thumbnail, verbatim title duplication on thumbnail, missing 3rd variant, banned closing cue (`"to recap"`), unclosed Guillotine / `"Cat in a Wig"`, AI financial advisor persona phrase, or uppercase `EP-001` directory naming.
3. **Bootstrap Idempotency Test (`test_init_project.py`):**
   - Execute `scripts/bootstrap/init_project.py` twice in `/tmp/test_clone` (mirroring `.github/workflows/template-verify.yml`), verifying valid generated configs, purged `episodes/ep*`, preserved `episodes/_fixtures/smoke_ep000/`, and passing `scripts/validate_build.py`.

---

## 2. Integration Smoke Test (`tests/integration/test_smoke_pipeline.py` — Runs on `ubuntu-latest`)

- **Frozen Deterministic Fixture:** `episodes/_fixtures/smoke_ep000/script.json` — a `10.0`-second fixture exercising Scene 1 Thumbnail Mirror, incremental layer micro-updates every `2.0s`, Type A transparent Rough.js overlay (`yuva420p`), Type B OpenCV subpixel warp, kinetic `<= 3 word` callouts, and all 3 thumbnail variants (A/B/C).
- **Execution Command:**
  ```bash
  python3 -m scripts.cli --smoke --episode episodes/_fixtures/smoke_ep000 --output-dir /tmp/smoke_out
  ```
- **Assertions:**
  - Playwright launches with `channel="chromium"` and `args=["--no-sandbox", "--disable-dev-shm-usage"]`, leaving zero zombie Chromium processes.
  - Deterministic `TTSAdapter` CI stub synthesizes `10.0s` audio mastered via 2-pass FFmpeg EBU R128 (`-14 LUFS`, `TP <= -1.5 dBTP`) + valid `.srt` soft subtitle export.
  - `ffprobe` confirms `/tmp/smoke_out/smoke_ep000.mp4` matches `ChannelConfig` (`1920x1080`, `30 fps`, `yuv420p`, `duration ~= 10.0s`).
  - Any Playwright visual regression snapshots are generated and diffed **strictly on Ubuntu Linux**, never Windows.
  - GitHub Actions diagnostic upload (`smoke_ep000.mp4`, traces) enforces `retention-days: 1`.
```

---

**Batch 4 complete (6/6 files; every file strictly `< 7 KB` and routed to sharded `config/study_bank/` and `config/topic_roadmap/`).** Reply **`Proceed to Batch 5`** to generate all 5 Draft 2020-12 JSON Schemas in `config/schemas/`.

