# story_factory — Project Index (Master Hub)

Single-screen navigation map for Cloud Conversations. Read this file and `## Top Index` of [SESSION_LOG.md](SESSION_LOG.md) at session start. See [AGENTS.md](../AGENTS.md) for hard invariants and [validate.yml](../.github/workflows/validate.yml) for `$0` CI checks.

## Active Rules (`.agents/rules/`)
| Rule | Scope / Role |
| :--- | :--- |
| [00_orchestrator.md](../.agents/rules/00_orchestrator.md) | Always-on 8-step `ep12+` `beats_v2` pipeline orchestrator |
| [00_channel_strategy_filter.md](../.agents/rules/00_channel_strategy_filter.md) | Step 2 channel strategy & concept validation gate |
| [00b_outlier_remix_protocol.md](../.agents/rules/00b_outlier_remix_protocol.md) | Step 2 competitor outlier filtering (`>=3.0x`) & remix |
| [01_writer_hook.md](../.agents/rules/01_writer_hook.md) | Step 4 10–13 min script, B1 TTS, 6-beat/7-block arc & 2026 compliance |
| [02_critic_refiner.md](../.agents/rules/02_critic_refiner.md) | Step 5 script QA (`>=90`), logic/math clarity & Title-Swap originality |
| [03_visual_director.md](../.agents/rules/03_visual_director.md) | Step 6 `beats_v2.json` authoring, Sticky Academy alternation & cues |
| [04_continuity_auditor.md](../.agents/rules/04_continuity_auditor.md) | Step 7 `beats_v2` validation, layout/midroll audit & Kokoro/Whisper QA |
| [05_growth_analyst.md](../.agents/rules/05_growth_analyst.md) | Analytics audits (Modes A/B/C) & Outlier Multiplication |
| [06_youtube_packager.md](../.agents/rules/06_youtube_packager.md) | Stage 1 lock, Stage 2 upload pack, 10-hook vertical bank |
| [07_scripts_python_guardrails.md](../.agents/rules/07_scripts_python_guardrails.md) | Glob guardrail for `scripts/*.py` (`$0` stdlib CLI rules) |
| [08_scenes_csv_invariants.md](../.agents/rules/08_scenes_csv_invariants.md) | Glob guardrail for legacy `episodes/*/04_scenes.csv` |

## VM Bootstrap & Assets (`.agents/`, `assets/`)
- [.agents/environment.json](../.agents/environment.json) — Cloud VM bootstrap (`ffmpeg`/`ffprobe` + `$0` `yt-dlp`).
- [assets/sprites/](../assets/sprites/) — Transparent 2D character sprite library (`<sprite_id>/<pose>.png|.svg`) for `render_sprite_v2.py`.

## On-Demand Skills (`.agents/skills/`)
- [new-episode](../.agents/skills/new-episode/SKILL.md) — 4-phase / 8-step `ep12+` `beats_v2` production workflow (`/new-episode`).
- [money-facts-bank](../.agents/skills/money-facts-bank/SKILL.md) — Select & track verified unused Money Psychology facts.
- [thumbnail-prompt-architect](../.agents/skills/thumbnail-prompt-architect/SKILL.md) — 3-variant A/B/C 16:9 Google Flow thumbnail prompts.
- [shorts-repurposer](../.agents/skills/shorts-repurposer/SKILL.md) — 3-platform (`YT/IG/FB`) `35–55s` vertical clip packaging.
- [video-postmortem-audit](../.agents/skills/video-postmortem-audit/SKILL.md) — Closed-loop post-render `.mp4` audit & preventive patches.

## Core Configs (`config/`)
- [beats_v2_schema.json](../config/beats_v2_schema.json) — Canonical JSON schema for `ep12+` programmatic 2D sprite explainers (`beats_v2.json`).
- [character_cast.json](../config/character_cast.json) — Hard-locked 9-character Global Cast (`ep06+`, `sprite_v2` metadata & `@CHAR_REF_BG`).
- [locked_preferences.json](../config/locked_preferences.json) — Single source of truth for 5 Red Lines (`RL-1`–`RL-5`) & 7 Quality Gates (`QG-1`–`QG-7`).
- [motion_tokens.json](../config/motion_tokens.json) — Editorial Paper palette & typography tokens (`ep08+` / `beats_v2`).
- [facts_bank.json](../config/facts_bank.json) — Verified behavioral finance facts & usage tracking.
- [hooks.json](../config/hooks.json) — Scored hook bank & patterns.
- [competitor_channels.txt](../config/competitor_channels.txt) — Target competitor channel list for `outlier_scanner.py`.

## Core Production Scripts (`scripts/` — Black-Box CLIs)
| Script | Purpose |
| :--- | :--- |
| [render_sprite_v2.py](../scripts/render_sprite_v2.py) | `$0` Programmatic 2D sprite/vector explainer engine (`ep12+` `beats_v2.json`) |
| [hardware_profile.py](../scripts/hardware_profile.py) | Dual GPU/CPU hardware detector & encoder profile selector |
| [scene_schema.py](../scripts/scene_schema.py) | Shared `v1`/`v2` scene manifest adapter & pacing constants |
| [generate_motion_v2.py](../scripts/generate_motion_v2.py) | Offline 5-archetype Editorial Paper `motion/*.html` generator (`ep08`–`ep11`) |
| [render_episode.py](../scripts/render_episode.py) | Lossless stream-copy `16:9` master assembler (`ep01`–`ep11` legacy) |
| [render_vertical.py](../scripts/render_vertical.py) | `9:16` vertical clip renderer (2026 Safe Box) |
| [validate_build.py](../scripts/validate_build.py) | Deterministic pre-render, cast, thumbnail & v2 QA validator (`ep01`–`ep11`) |
| [social_pack_lint.py](../scripts/social_pack_lint.py) | Lints `07_vertical_clips.json` across YT/IG/FB constraints |

## Permanent Test Suite (`tests/`)
- [test_pipeline_compatibility.py](../tests/test_pipeline_compatibility.py) — `$0` stdlib `unittest` 5-pillar compatibility suite (legacy `v1`, Motion `v2`, GPU/CPU, 5 Red Lines, repo hygiene).
- [test_sprite_v2.py](../tests/test_sprite_v2.py) — `$0` stdlib `unittest` suite for `config/beats_v2_schema.json` and `scripts/render_sprite_v2.py`.

## Knowledge Docs (`docs/`)
- [SESSION_LOG.md](SESSION_LOG.md) · [youtube_packaging_playbook.md](youtube_packaging_playbook.md) · [swipe_file.md](swipe_file.md) · [analytics_log.md](analytics_log.md) · [video_audit_log.md](video_audit_log.md) · [media_kit_template.md](media_kit_template.md)

## Episode Status
| Episode | Directory | Pipeline Tier / Status |
| :--- | :--- | :--- |
| `ep01`–`ep07` | [ep01](../episodes/ep01_how_humans_invented_clocks) · [ep05](../episodes/ep05_tap_to_pay_trap) · [ep07](../episodes/ep07_decoy_menu_trap) | `legacy v1 / protected` (read-only) |
| `ep08`–`ep11` | [ep08](../episodes/ep08_fake_discount_trap) · [ep09](../episodes/ep09_supermarket_bread_trap) · [ep10](../episodes/ep10_why_luxury_brands_make_you_wait) · [ep11](../episodes/ep11_why_luxury_brands_make_you_wait_v2) | `v2/v3 Editorial Paper` (protected / read-only) |
| `ep12+` | `episodes/ep12_*` *(active)* | `beats_v2` Programmatic 2D Sprite Engine (`render_sprite_v2.py`) |
