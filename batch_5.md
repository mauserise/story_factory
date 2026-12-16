# BATCH 5 — FULL UNCOMPRESSED FILES

## File 1/5: `config/schemas/channel_profile.schema.json`

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://story-factory.local/schemas/channel_profile.schema.json",
  "title": "Channel Profile Configuration",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version",
    "channel_name",
    "niche_slug",
    "format",
    "aspect_ratio",
    "optional_vertical_shorts_module",
    "language_level",
    "original_language",
    "target_geos",
    "naming_convention",
    "target_runtime",
    "compliance_firewall",
    "data_banks",
    "mla_rollout"
  ],
  "properties": {
    "schema_version": { "type": "string", "pattern": "^[0-9]+\\.[0-9]+\\.[0-9]+$" },
    "channel_name": { "type": "string", "minLength": 2, "maxLength": 100 },
    "niche_slug": { "type": "string", "pattern": "^[a-z0-9_]+$" },
    "format": { "type": "string", "const": "faceless_2d_explainer" },
    "aspect_ratio": { "type": "string", "enum": ["16:9"] },
    "optional_vertical_shorts_module": { "type": "string", "const": "scripts/render_vertical.py" },
    "language_level": { "type": "string", "const": "CEFR_B1" },
    "original_language": {
      "type": "string",
      "enum": ["English (United States)", "English (United Kingdom)"]
    },
    "target_geos": {
      "type": "array",
      "minItems": 1,
      "uniqueItems": true,
      "items": { "type": "string", "pattern": "^[A-Z]{2}$" }
    },
    "naming_convention": {
      "type": "object",
      "additionalProperties": false,
      "required": ["episode_id_pattern", "episode_dir_pattern", "smoke_fixture_dir", "purge_glob"],
      "properties": {
        "episode_id_pattern": { "type": "string", "const": "^ep[0-9]{3}$" },
        "episode_dir_pattern": { "type": "string", "const": "^ep[0-9]{3}_[a-z0-9_]+$" },
        "smoke_fixture_dir": { "type": "string", "const": "episodes/_fixtures/smoke_ep000" },
        "purge_glob": { "type": "string", "const": "episodes/ep*" }
      }
    },
    "target_runtime": {
      "type": "object",
      "additionalProperties": false,
      "required": ["min_midroll_seconds", "ideal_min_seconds", "ideal_max_seconds"],
      "properties": {
        "min_midroll_seconds": { "type": "integer", "minimum": 485 },
        "ideal_min_seconds": { "type": "integer", "minimum": 720 },
        "ideal_max_seconds": { "type": "integer", "minimum": 720, "maximum": 1200 }
      }
    },
    "compliance_firewall": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "framing",
        "allow_ai_financial_advisor_persona",
        "allow_personalized_financial_advice",
        "allow_individual_stock_picks",
        "allow_wealth_management_directives",
        "require_non_advisory_disclaimer",
        "require_country_and_year_stamp_on_rules",
        "paid_promo_checkbox_required_if_sponsored",
        "not_made_for_kids",
        "studio_ai_use_default",
        "about_section_methodology_required",
        "ypp_2027_maintenance_min_longform_per_90d",
        "dedicated_isolated_adsense_2fa"
      ],
      "properties": {
        "framing": { "type": "string", "const": "educational_behavioral_psychology" },
        "allow_ai_financial_advisor_persona": { "type": "boolean", "const": false },
        "allow_personalized_financial_advice": { "type": "boolean", "const": false },
        "allow_individual_stock_picks": { "type": "boolean", "const": false },
        "allow_wealth_management_directives": { "type": "boolean", "const": false },
        "require_non_advisory_disclaimer": { "type": "boolean", "const": true },
        "require_country_and_year_stamp_on_rules": { "type": "boolean", "const": true },
        "paid_promo_checkbox_required_if_sponsored": { "type": "boolean", "const": true },
        "not_made_for_kids": { "type": "boolean", "const": true },
        "studio_ai_use_default": { "type": "string", "enum": ["No", "Yes"] },
        "about_section_methodology_required": { "type": "boolean", "const": true },
        "ypp_2027_maintenance_min_longform_per_90d": { "type": "integer", "minimum": 2 },
        "dedicated_isolated_adsense_2fa": { "type": "boolean", "const": true }
      }
    },
    "data_banks": {
      "type": "object",
      "additionalProperties": false,
      "required": ["study_bank_index", "topic_roadmap_defaults"],
      "properties": {
        "study_bank_index": { "type": "string", "const": "config/study_bank/index.json" },
        "topic_roadmap_defaults": { "type": "string", "const": "config/topic_roadmap/defaults.json" }
      }
    },
    "mla_rollout": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "manual_review_before_publish",
        "english_baseline_min_uploads",
        "wave_1_expressive",
        "wave_2_expressive",
        "wave_3_custom_mla",
        "hold_conditional",
        "retention_30d_drop_threshold_pct"
      ],
      "properties": {
        "manual_review_before_publish": { "type": "boolean", "const": true },
        "english_baseline_min_uploads": { "type": "integer", "minimum": 5 },
        "wave_1_expressive": { "type": "array", "items": { "type": "string" } },
        "wave_2_expressive": { "type": "array", "items": { "type": "string" } },
        "wave_3_custom_mla": { "type": "array", "items": { "type": "string" } },
        "hold_conditional": { "type": "array", "items": { "type": "string" } },
        "retention_30d_drop_threshold_pct": { "type": "number", "minimum": 1, "maximum": 50 }
      }
    }
  }
}
```

---

## File 2/5: `config/schemas/visual_style.schema.json`

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://story-factory.local/schemas/visual_style.schema.json",
  "title": "Visual Style & Programmatic 2D Motion Configuration",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version",
    "canvas",
    "encoding",
    "playwright",
    "palette_tokens",
    "typography",
    "sticky_academy_layering",
    "characters",
    "motion_tiers",
    "thumbnails",
    "end_screen"
  ],
  "properties": {
    "schema_version": { "type": "string", "pattern": "^[0-9]+\\.[0-9]+\\.[0-9]+$" },
    "canvas": {
      "type": "object",
      "additionalProperties": false,
      "required": ["width", "height", "aspect_ratio", "fps", "min_fps_exclusive", "pixel_format"],
      "properties": {
        "width": { "type": "integer", "const": 1920 },
        "height": { "type": "integer", "const": 1080 },
        "aspect_ratio": { "type": "string", "const": "16:9" },
        "fps": { "type": "integer", "const": 30 },
        "min_fps_exclusive": { "type": "integer", "const": 25 },
        "pixel_format": { "type": "string", "const": "yuv420p" }
      }
    },
    "encoding": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "nvenc_codec",
        "nvenc_preset",
        "nvenc_rc",
        "nvenc_cq",
        "cpu_fallback_codec",
        "cpu_fallback_crf",
        "cpu_fallback_preset",
        "movflags",
        "alpha_overlay_format"
      ],
      "properties": {
        "nvenc_codec": { "type": "string", "const": "h264_nvenc" },
        "nvenc_preset": { "type": "string" },
        "nvenc_rc": { "type": "string" },
        "nvenc_cq": { "type": "integer", "minimum": 15, "maximum": 28 },
        "cpu_fallback_codec": { "type": "string", "const": "libx264" },
        "cpu_fallback_crf": { "type": "integer", "minimum": 15, "maximum": 24 },
        "cpu_fallback_preset": { "type": "string" },
        "movflags": { "type": "string", "const": "+faststart" },
        "alpha_overlay_format": { "type": "string", "const": "yuva420p" }
      }
    },
    "playwright": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "channel",
        "launch_args",
        "omit_background",
        "virtual_clock_step_ms",
        "rough_js_seed",
        "allow_line_boil_wobble",
        "allowed_js_libs"
      ],
      "properties": {
        "channel": { "type": "string", "const": "chromium" },
        "launch_args": { "type": "array", "items": { "type": "string" }, "minItems": 2 },
        "omit_background": { "type": "boolean", "const": true },
        "virtual_clock_step_ms": { "type": "number", "exclusiveMinimum": 0 },
        "rough_js_seed": { "type": "integer", "minimum": 1 },
        "allow_line_boil_wobble": { "type": "boolean", "const": false },
        "allowed_js_libs": {
          "type": "array",
          "items": { "type": "string", "enum": ["roughjs", "rough-notation", "vivus"] },
          "uniqueItems": true
        }
      }
    },
    "palette_tokens": {
      "type": "object",
      "additionalProperties": { "type": "string", "pattern": "^#[0-9A-Fa-f]{6}$" },
      "minProperties": 4
    },
    "typography": {
      "type": "object",
      "additionalProperties": false,
      "required": ["primary_font", "callout_weight", "stroke_width_px"],
      "properties": {
        "primary_font": { "type": "string", "minLength": 2 },
        "callout_weight": { "type": "integer", "minimum": 600, "maximum": 900 },
        "stroke_width_px": { "type": "number", "minimum": 1, "maximum": 10 }
      }
    },
    "sticky_academy_layering": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "allow_static_backgrounds",
        "intro_micro_update_interval_sec",
        "body_micro_update_interval_sec",
        "min_visual_activity_pct"
      ],
      "properties": {
        "allow_static_backgrounds": { "type": "boolean", "const": true },
        "intro_micro_update_interval_sec": {
          "type": "array",
          "prefixItems": [
            { "type": "number", "minimum": 1.0, "maximum": 2.0 },
            { "type": "number", "minimum": 2.0, "maximum": 3.0 }
          ],
          "minItems": 2,
          "maxItems": 2
        },
        "body_micro_update_interval_sec": {
          "type": "array",
          "prefixItems": [
            { "type": "number", "minimum": 2.0, "maximum": 4.0 },
            { "type": "number", "minimum": 4.0, "maximum": 6.0 }
          ],
          "minItems": 2,
          "maxItems": 2
        },
        "min_visual_activity_pct": { "type": "number", "minimum": 40, "maximum": 100 }
      }
    },
    "characters": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "core_recurring_min",
        "core_recurring_max",
        "max_per_scene",
        "distinct_visual_traits_per_character",
        "posture_over_facial_detail"
      ],
      "properties": {
        "core_recurring_min": { "type": "integer", "const": 1 },
        "core_recurring_max": { "type": "integer", "const": 2 },
        "max_per_scene": { "type": "integer", "maximum": 3, "minimum": 1 },
        "distinct_visual_traits_per_character": { "type": "integer", "const": 1 },
        "posture_over_facial_detail": { "type": "boolean", "const": true }
      }
    },
    "motion_tiers": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "type_A_share_pct",
        "type_A_max_frame_highlight_pct",
        "type_B_share_pct",
        "type_B_interpolation",
        "type_B_min_scene_gap",
        "type_C_share_pct",
        "type_C_min_scene_gap",
        "type_C_min_hold_sec",
        "type_D_share_pct",
        "type_D_max_per_episode",
        "type_D_target_per_episode",
        "type_D_min_scene_gap",
        "consecutive_same_heavy_type"
      ],
      "properties": {
        "type_A_share_pct": { "type": "number" },
        "type_A_max_frame_highlight_pct": { "type": "number", "maximum": 30 },
        "type_B_share_pct": { "type": "number" },
        "type_B_interpolation": { "type": "string", "enum": ["INTER_LANCZOS4", "INTER_CUBIC"] },
        "type_B_min_scene_gap": { "type": "integer", "minimum": 6 },
        "type_C_share_pct": { "type": "number" },
        "type_C_min_scene_gap": { "type": "integer", "minimum": 12 },
        "type_C_min_hold_sec": { "type": "number", "minimum": 2.0 },
        "type_D_share_pct": { "type": "number" },
        "type_D_max_per_episode": { "type": "integer", "maximum": 3 },
        "type_D_target_per_episode": { "type": "integer", "maximum": 3 },
        "type_D_min_scene_gap": { "type": "integer", "minimum": 25 },
        "consecutive_same_heavy_type": { "type": "integer", "const": 0 }
      }
    },
    "thumbnails": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "width",
        "height",
        "min_legibility_check_px",
        "required_variants",
        "max_words",
        "allow_title_duplication",
        "max_visual_elements",
        "target_negative_space_pct",
        "bottom_right_empty",
        "required_spatial_zones",
        "max_background_contextual_symbols",
        "text_style",
        "post_polish_engine"
      ],
      "properties": {
        "width": { "type": "integer", "const": 1280 },
        "height": { "type": "integer", "const": 720 },
        "min_legibility_check_px": {
          "type": "array",
          "prefixItems": [{ "type": "integer", "const": 168 }, { "type": "integer", "const": 94 }],
          "minItems": 2,
          "maxItems": 2
        },
        "required_variants": {
          "type": "array",
          "minItems": 3,
          "maxItems": 3,
          "items": {
            "type": "string",
            "enum": [
              "A_visual_conflict_split_contrast",
              "B_extreme_emotion_mystery_object",
              "C_contrarian_scale_shock"
            ]
          },
          "uniqueItems": true
        },
        "max_words": { "type": "integer", "maximum": 3 },
        "allow_title_duplication": { "type": "boolean", "const": false },
        "max_visual_elements": { "type": "integer", "maximum": 3 },
        "target_negative_space_pct": { "type": "number", "minimum": 40, "maximum": 65 },
        "bottom_right_empty": { "type": "boolean", "const": true },
        "required_spatial_zones": {
          "type": "array",
          "items": { "type": "string", "enum": ["foreground_left", "conflict_right", "text_zone"] },
          "minItems": 3,
          "maxItems": 3,
          "uniqueItems": true
        },
        "max_background_contextual_symbols": { "type": "integer", "maximum": 1 },
        "text_style": {
          "type": "object",
          "additionalProperties": false,
          "required": ["font_family", "weight", "fill", "outline", "outline_thick", "drop_shadow"],
          "properties": {
            "font_family": { "type": "string" },
            "weight": { "type": "string", "const": "bold" },
            "fill": { "type": "string", "const": "#FFFFFF" },
            "outline": { "type": "string", "const": "#000000" },
            "outline_thick": { "type": "boolean", "const": true },
            "drop_shadow": { "type": "boolean", "const": true }
          }
        },
        "post_polish_engine": { "type": "string", "const": "python_pillow_opencv" }
      }
    },
    "end_screen": {
      "type": "object",
      "additionalProperties": false,
      "required": ["max_clickable_elements", "uncluttered_safe_zone"],
      "properties": {
        "max_clickable_elements": { "type": "integer", "maximum": 2 },
        "uncluttered_safe_zone": { "type": "boolean", "const": true }
      }
    }
  }
}
```

---

## File 3/5: `config/schemas/voice_profile.schema.json`

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://story-factory.local/schemas/voice_profile.schema.json",
  "title": "Voice, Chatterbox TTS & Audio Mastering Configuration",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version",
    "production_engine",
    "license",
    "voice_type",
    "allow_real_person_voice_cloning",
    "custom_mla_engine",
    "ci_smoke_engine",
    "worker_num_threads",
    "modulate_emotional_prosody",
    "watermark_policy",
    "audio_layering",
    "mastering",
    "subtitles"
  ],
  "properties": {
    "schema_version": { "type": "string", "pattern": "^[0-9]+\\.[0-9]+\\.[0-9]+$" },
    "production_engine": { "type": "string", "const": "chatterbox_500m" },
    "license": { "type": "string", "const": "MIT" },
    "voice_type": { "type": "string", "const": "original_generic_non_cloned" },
    "allow_real_person_voice_cloning": { "type": "boolean", "const": false },
    "custom_mla_engine": { "type": "string", "const": "chatterbox_multilingual" },
    "ci_smoke_engine": { "type": "string", "const": "deterministic_tts_stub" },
    "worker_num_threads": { "type": "integer", "const": 1 },
    "modulate_emotional_prosody": { "type": "boolean", "const": true },
    "watermark_policy": {
      "type": "object",
      "additionalProperties": false,
      "required": ["provider", "preserve_perth_watermark", "allow_watermark_stripping"],
      "properties": {
        "provider": { "type": "string", "const": "resemble_perth" },
        "preserve_perth_watermark": { "type": "boolean", "const": true },
        "allow_watermark_stripping": { "type": "boolean", "const": false }
      }
    },
    "audio_layering": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "allow_transition_sfx",
        "allow_pop_thud_sfx",
        "bgm_mode",
        "bgm_default_enabled",
        "bgm_require_zero_content_id_risk"
      ],
      "properties": {
        "allow_transition_sfx": { "type": "boolean", "const": false },
        "allow_pop_thud_sfx": { "type": "boolean", "const": false },
        "bgm_mode": { "type": "string", "const": "optional_very_low_sidechain_ducked" },
        "bgm_default_enabled": { "type": "boolean" },
        "bgm_require_zero_content_id_risk": { "type": "boolean", "const": true }
      }
    },
    "mastering": {
      "type": "object",
      "additionalProperties": false,
      "required": ["method", "target_lufs", "max_true_peak_dbtp", "lra", "sample_rate_hz"],
      "properties": {
        "method": { "type": "string", "const": "ffmpeg_2pass_ebu_r128" },
        "target_lufs": { "type": "number", "const": -14.0 },
        "max_true_peak_dbtp": { "type": "number", "maximum": -1.5 },
        "lra": { "type": "number", "minimum": 5.0, "maximum": 15.0 },
        "sample_rate_hz": { "type": "integer", "const": 48000 }
      }
    },
    "subtitles": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "burned_in_full_subtitles_longform",
        "kinetic_callout_max_words",
        "external_soft_subtitle_formats"
      ],
      "properties": {
        "burned_in_full_subtitles_longform": { "type": "boolean", "const": false },
        "kinetic_callout_max_words": { "type": "integer", "maximum": 3 },
        "external_soft_subtitle_formats": {
          "type": "array",
          "items": { "type": "string", "enum": ["srt", "vtt"] },
          "minItems": 1,
          "uniqueItems": true
        }
      }
    }
  }
}
```

---

## File 4/5: `config/schemas/pacing_rules.schema.json`

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://story-factory.local/schemas/pacing_rules.schema.json",
  "title": "Script & Visual Pacing Configuration",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version",
    "runtime",
    "narration",
    "intro",
    "visual_updates",
    "body_structure",
    "act3_and_outro"
  ],
  "properties": {
    "schema_version": { "type": "string", "pattern": "^[0-9]+\\.[0-9]+\\.[0-9]+$" },
    "runtime": {
      "type": "object",
      "additionalProperties": false,
      "required": ["hard_min_seconds", "ideal_min_seconds", "ideal_max_seconds"],
      "properties": {
        "hard_min_seconds": { "type": "integer", "minimum": 485 },
        "ideal_min_seconds": { "type": "integer", "minimum": 720 },
        "ideal_max_seconds": { "type": "integer", "minimum": 720, "maximum": 1200 }
      }
    },
    "narration": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "wpm_min",
        "wpm_max",
        "breathing_space_spoken_density",
        "max_ideas_per_sentence",
        "central_questions_per_video"
      ],
      "properties": {
        "wpm_min": { "type": "integer", "const": 130 },
        "wpm_max": { "type": "integer", "const": 150 },
        "breathing_space_spoken_density": { "type": "number", "const": 0.8 },
        "max_ideas_per_sentence": { "type": "integer", "const": 1 },
        "central_questions_per_video": { "type": "integer", "const": 1 }
      }
    },
    "intro": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "target_min_seconds",
        "target_max_seconds",
        "auto_fail_over_seconds",
        "target_min_words",
        "target_max_words",
        "title_thumb_mirror_window_seconds",
        "input_bias_window_seconds",
        "cold_viewer_context_max_sentences",
        "primary_hook_archetypes_per_episode",
        "max_doac_levers",
        "allow_logo_or_sting_in_first_30s",
        "allow_subscribe_cta_in_first_60s"
      ],
      "properties": {
        "target_min_seconds": { "type": "integer", "const": 20 },
        "target_max_seconds": { "type": "integer", "const": 30 },
        "auto_fail_over_seconds": { "type": "integer", "const": 45 },
        "target_min_words": { "type": "integer", "const": 50 },
        "target_max_words": { "type": "integer", "const": 70 },
        "title_thumb_mirror_window_seconds": { "type": "integer", "const": 5 },
        "input_bias_window_seconds": {
          "type": "array",
          "prefixItems": [{ "type": "integer", "const": 5 }, { "type": "integer", "const": 25 }],
          "minItems": 2,
          "maxItems": 2
        },
        "cold_viewer_context_max_sentences": { "type": "integer", "maximum": 2 },
        "primary_hook_archetypes_per_episode": { "type": "integer", "const": 1 },
        "max_doac_levers": { "type": "integer", "maximum": 2, "minimum": 1 },
        "allow_logo_or_sting_in_first_30s": { "type": "boolean", "const": false },
        "allow_subscribe_cta_in_first_60s": { "type": "boolean", "const": false }
      }
    },
    "visual_updates": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "intro_0_20s_interval_seconds",
        "body_interval_seconds",
        "min_visual_activity_pct",
        "audio_first_visual_lead"
      ],
      "properties": {
        "intro_0_20s_interval_seconds": {
          "type": "array",
          "prefixItems": [{ "type": "number", "const": 1.5 }, { "type": "number", "const": 3.0 }],
          "minItems": 2,
          "maxItems": 2
        },
        "body_interval_seconds": {
          "type": "array",
          "prefixItems": [{ "type": "number", "const": 3.0 }, { "type": "number", "const": 6.0 }],
          "minItems": 2,
          "maxItems": 2
        },
        "min_visual_activity_pct": { "type": "number", "minimum": 40 },
        "audio_first_visual_lead": { "type": "boolean", "const": true }
      }
    },
    "body_structure": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "narrative_arc",
        "allow_selective_recap",
        "attention_reset_interval_seconds",
        "midpoint_refresh_pct",
        "silent_section_pause_seconds",
        "ad_pause_opening_safe_zone_seconds",
        "ad_pause_outro_cutoff_pct",
        "optional_midroll_cta_seconds"
      ],
      "properties": {
        "narrative_arc": { "type": "string", "const": "7_block_value_escalation_but_therefore" },
        "allow_selective_recap": { "type": "boolean", "const": false },
        "attention_reset_interval_seconds": {
          "type": "array",
          "prefixItems": [{ "type": "integer", "const": 60 }, { "type": "integer", "const": 90 }],
          "minItems": 2,
          "maxItems": 2
        },
        "midpoint_refresh_pct": { "type": "integer", "const": 50 },
        "silent_section_pause_seconds": { "type": "number", "const": 1.0 },
        "ad_pause_opening_safe_zone_seconds": {
          "type": "array",
          "prefixItems": [{ "type": "integer", "const": 60 }, { "type": "integer", "const": 90 }],
          "minItems": 2,
          "maxItems": 2
        },
        "ad_pause_outro_cutoff_pct": { "type": "integer", "const": 80 },
        "optional_midroll_cta_seconds": {
          "type": "array",
          "prefixItems": [{ "type": "integer", "const": 5 }, { "type": "integer", "const": 7 }],
          "minItems": 2,
          "maxItems": 2
        }
      }
    },
    "act3_and_outro": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "required_beats",
        "practical_shift_seconds",
        "allow_checklist_ending",
        "end_screen_bridge_seconds",
        "youtube_end_screen_window_seconds",
        "banned_closing_cues"
      ],
      "properties": {
        "required_beats": {
          "type": "array",
          "items": {
            "type": "string",
            "enum": [
              "hidden_layer_twist",
              "opening_character_callback",
              "compressed_45s_practical_shift"
            ]
          },
          "minItems": 3,
          "maxItems": 3,
          "uniqueItems": true
        },
        "practical_shift_seconds": { "type": "integer", "const": 45 },
        "allow_checklist_ending": { "type": "boolean", "const": false },
        "end_screen_bridge_seconds": {
          "type": "array",
          "prefixItems": [{ "type": "integer", "const": 10 }, { "type": "integer", "const": 15 }],
          "minItems": 2,
          "maxItems": 2
        },
        "youtube_end_screen_window_seconds": {
          "type": "array",
          "prefixItems": [{ "type": "integer", "const": 5 }, { "type": "integer", "const": 20 }],
          "minItems": 2,
          "maxItems": 2
        },
        "banned_closing_cues": {
          "type": "array",
          "items": { "type": "string" },
          "minItems": 6
        }
      }
    }
  }
}
```

---

## File 5/5: `config/schemas/episode_script.schema.json`

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://story-factory.local/schemas/episode_script.schema.json",
  "title": "Unified Episode Script, Storyboard Timeline & Packaging Manifest",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version",
    "episode_id",
    "slug",
    "is_smoke_fixture",
    "status",
    "title",
    "central_question",
    "primary_hook_archetype",
    "doac_levers",
    "cited_study_ids",
    "characters",
    "packaging",
    "visual_lock",
    "continuity_state",
    "scenes",
    "act3_verification",
    "end_screen_bridge",
    "compliance_attestation"
  ],
  "properties": {
    "schema_version": { "type": "string", "pattern": "^[0-9]+\\.[0-9]+\\.[0-9]+$" },
    "episode_id": { "type": "string", "pattern": "^(ep[0-9]{3}|smoke_ep000)$" },
    "slug": { "type": "string", "pattern": "^[a-z0-9_]+$" },
    "is_smoke_fixture": { "type": "boolean" },
    "status": {
      "type": "string",
      "enum": ["draft", "in_audit", "ready_to_render", "ready_to_publish", "published"]
    },
    "title": { "type": "string", "minLength": 10, "maxLength": 100 },
    "central_question": { "type": "string", "minLength": 10 },
    "primary_hook_archetype": {
      "type": "string",
      "enum": [
        "1_curiosity_cliffhanger",
        "2_in_medias_res_rewind",
        "3_audience_callout_tough_love",
        "4_straight_contract",
        "5_raised_stakes_emotional_override",
        "6_spiky_pov_contrarian",
        "7_unexpected_visual_hook",
        "8_surprising_stat_ego_trigger",
        "9_personal_hypothetical_question"
      ]
    },
    "doac_levers": {
      "type": "array",
      "maxItems": 2,
      "uniqueItems": true,
      "items": {
        "type": "string",
        "enum": [
          "self_diagnosis_mirror",
          "anti_hype_disarm_delayed_authority",
          "free_micro_payoff",
          "internal_skeptic_clash_tonal_whiplash",
          "dread_to_agency_pendulum",
          "mid_sentence_guillotine"
        ]
      }
    },
    "cited_study_ids": {
      "type": "array",
      "minItems": 1,
      "uniqueItems": true,
      "items": { "type": "string", "pattern": "^(PRC|PAY|STS|INV|SAV)-[0-9]{2}$" }
    },
    "characters": {
      "type": "object",
      "additionalProperties": false,
      "required": ["core_recurring", "supporting"],
      "properties": {
        "core_recurring": {
          "type": "array",
          "minItems": 1,
          "maxItems": 2,
          "items": {
            "type": "object",
            "additionalProperties": false,
            "required": ["character_id", "distinct_visual_trait"],
            "properties": {
              "character_id": { "type": "string", "pattern": "^[a-z0-9_]+$" },
              "distinct_visual_trait": { "type": "string", "minLength": 3 }
            }
          }
        },
        "supporting": {
          "type": "array",
          "items": {
            "type": "object",
            "additionalProperties": false,
            "required": ["character_id", "distinct_visual_trait"],
            "properties": {
              "character_id": { "type": "string", "pattern": "^[a-z0-9_]+$" },
              "distinct_visual_trait": { "type": "string", "minLength": 3 }
            }
          }
        }
      }
    },
    "packaging": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "expectation_contract",
        "exceed_mechanism",
        "engagement_prediction",
        "variants"
      ],
      "properties": {
        "expectation_contract": { "type": "string", "minLength": 10 },
        "exceed_mechanism": { "type": "string", "minLength": 10 },
        "engagement_prediction": { "type": "string", "minLength": 10 },
        "variants": {
          "type": "array",
          "minItems": 3,
          "maxItems": 3,
          "items": {
            "type": "object",
            "additionalProperties": false,
            "required": [
              "variant_type",
              "title_candidate",
              "thumbnail_text",
              "style_lock_ref",
              "foreground_left",
              "conflict_right",
              "text_zone",
              "bottom_right_empty",
              "visual_element_count",
              "active_interaction"
            ],
            "properties": {
              "variant_type": {
                "type": "string",
                "enum": [
                  "A_visual_conflict_split_contrast",
                  "B_extreme_emotion_mystery_object",
                  "C_contrarian_scale_shock"
                ]
              },
              "title_candidate": { "type": "string", "minLength": 10, "maxLength": 100 },
              "thumbnail_text": { "type": "string", "maxLength": 40 },
              "style_lock_ref": { "type": "string", "minLength": 3 },
              "foreground_left": { "type": "string", "minLength": 5 },
              "conflict_right": { "type": "string", "minLength": 5 },
              "text_zone": { "type": "string", "minLength": 3 },
              "bottom_right_empty": { "type": "boolean", "const": true },
              "visual_element_count": { "type": "integer", "minimum": 1, "maximum": 3 },
              "active_interaction": { "type": "string", "minLength": 5 }
            }
          }
        }
      }
    },
    "visual_lock": {
      "type": "object",
      "additionalProperties": false,
      "required": ["thumb_primary_subject", "thumb_color_palette", "thumb_key_prop"],
      "properties": {
        "thumb_primary_subject": { "type": "string", "minLength": 3 },
        "thumb_color_palette": {
          "type": "array",
          "minItems": 2,
          "maxItems": 3,
          "items": { "type": "string", "minLength": 3 }
        },
        "thumb_key_prop": { "type": "string", "minLength": 2 }
      }
    },
    "continuity_state": {
      "type": "object",
      "additionalProperties": false,
      "required": ["pending_visual_callback", "has_mid_sentence_guillotine"],
      "properties": {
        "pending_visual_callback": { "type": "boolean" },
        "visual_callback_resolved_scene": { "type": ["integer", "null"] },
        "has_mid_sentence_guillotine": { "type": "boolean" },
        "guillotine_resolved_scene": { "type": ["integer", "null"] }
      }
    },
    "scenes": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": [
          "scene_number",
          "block_role",
          "duration_sec",
          "narration",
          "stage_spec",
          "characters_in_scene",
          "motion_tier",
          "incremental_layers",
          "kinetic_callouts",
          "silent_pause_after_sec"
        ],
        "properties": {
          "scene_number": { "type": "integer", "minimum": 1 },
          "block_role": {
            "type": "string",
            "enum": [
              "hook",
              "opening_dilemma",
              "value_beat_1",
              "midroll_cta_optional",
              "value_beat_2",
              "value_beat_3",
              "act3_hidden_layer_twist",
              "act3_opening_character_callback",
              "act3_practical_shift",
              "end_screen_bridge"
            ]
          },
          "duration_sec": { "type": "number", "exclusiveMinimum": 0 },
          "narration": { "type": "string" },
          "stage_spec": { "type": "string", "minLength": 5 },
          "characters_in_scene": {
            "type": "array",
            "maxItems": 3,
            "items": { "type": "string" }
          },
          "motion_tier": {
            "type": "string",
            "enum": ["static_layered", "type_A", "type_B", "type_C", "type_D"]
          },
          "incremental_layers": {
            "type": "array",
            "items": {
              "type": "object",
              "additionalProperties": false,
              "required": ["offset_sec", "layer_type", "description"],
              "properties": {
                "offset_sec": { "type": "number", "minimum": 0 },
                "layer_type": {
                  "type": "string",
                  "enum": ["kinetic_callout", "icon", "arrow_rough", "prop_add", "pose_expression_change", "diagram_step"]
                },
                "description": { "type": "string", "minLength": 3 }
              }
            }
          },
          "kinetic_callouts": {
            "type": "array",
            "items": { "type": "string", "maxLength": 40 }
          },
          "silent_pause_after_sec": { "type": "number", "minimum": 0, "maximum": 1.5 }
        }
      }
    },
    "act3_verification": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "has_hidden_layer_twist",
        "has_opening_character_callback",
        "has_compressed_45s_practical_shift",
        "has_selective_recap"
      ],
      "properties": {
        "has_hidden_layer_twist": { "type": "boolean" },
        "has_opening_character_callback": { "type": "boolean" },
        "has_compressed_45s_practical_shift": { "type": "boolean" },
        "has_selective_recap": { "type": "boolean", "const": false }
      }
    },
    "end_screen_bridge": {
      "type": "object",
      "additionalProperties": false,
      "required": ["duration_sec", "link_line", "curiosity_line", "promise_line", "target_next_episode_id"],
      "properties": {
        "duration_sec": { "type": "number", "minimum": 0, "maximum": 20 },
        "link_line": { "type": "string" },
        "curiosity_line": { "type": "string" },
        "promise_line": { "type": "string" },
        "target_next_episode_id": { "type": "string", "pattern": "^(ep[0-9]{3}|smoke_ep000)$" }
      }
    },
    "compliance_attestation": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "educational_non_advisory_only",
        "zero_photorealistic_ai_and_voice_clones",
        "studio_ai_use_setting",
        "not_made_for_kids"
      ],
      "properties": {
        "educational_non_advisory_only": { "type": "boolean", "const": true },
        "zero_photorealistic_ai_and_voice_clones": { "type": "boolean", "const": true },
        "studio_ai_use_setting": { "type": "string", "enum": ["No", "Yes"] },
        "not_made_for_kids": { "type": "boolean", "const": true }
      }
    },
    "editorial_audit_trail": {
      "type": "object",
      "additionalProperties": false,
      "required": ["human_editor_name", "approval_timestamp_utc", "code_commit_hash"],
      "properties": {
        "human_editor_name": { "type": "string", "minLength": 2 },
        "approval_timestamp_utc": { "type": "string", "format": "date-time" },
        "code_commit_hash": { "type": "string", "minLength": 7, "maxLength": 40 }
      }
    }
  }
}
```

---

**Batch 5 complete (5/5 Draft 2020-12 JSON Schemas, aligned 1-to-1 with Batch 4 configs and sharded data-bank paths).** Reply **`Proceed to Batch 6`** to generate all 4 on-demand operator & creative playbooks under `docs/`.
