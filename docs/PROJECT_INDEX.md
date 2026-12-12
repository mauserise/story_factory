# story_factory — Project Index (Master Hub)

Single-screen navigation map for Cloud Conversations. Read this file and `## Top Index` of [SESSION_LOG.md](SESSION_LOG.md) at session start. See [AGENTS.md](../AGENTS.md) for hard invariants and [validate.yml](../.github/workflows/validate.yml) for `$0` CI checks.

## Active Rules (`.agents/rules/`)
| Rule | Scope / Role |
| :--- | :--- |
| [00_orchestrator.md](../.agents/rules/00_orchestrator.md) | Always-on 8-step episode pipeline orchestrator |
| [00_channel_strategy_filter.md](../.agents/rules/00_channel_strategy_filter.md) | Step 2 channel strategy & concept validation gate |
| [00b_outlier_remix_protocol.md](../.agents/rules/00b_outlier_remix_protocol.md) | Step 2 competitor outlier filtering (`>=3.0x`) & remix |
| [01_writer_hook.md](../.agents/rules/01_writer_hook.md) | Step 4 script, hook, B1 spoken TTS layer & chapter re-hooks |
| [02_critic_refiner.md](../.agents/rules/02_critic_refiner.md) | Step 5 script QA (`>=90`), logic/math 1-pass clarity & anti-repetition |
| [03_visual_director.md](../.agents/rules/03_visual_director.md) | Step 6 story bible, conceptual visuals, Motion v2 & two-layer sync |
| [04_continuity_auditor.md](../.agents/rules/04_continuity_auditor.md) | Step 7 continuity, Mute/idiom audit, Pre-Render & Post-TTS QA |
| [05_growth_analyst.md](../.agents/rules/05_growth_analyst.md) | Analytics audits (Modes A/B/C) & Outlier Multiplication |
| [06_youtube_packager.md](../.agents/rules/06_youtube_packager.md) | Stage 1 lock, Stage 2 upload pack, 10-hook vertical bank |
| [07_scripts_python_guardrails.md](../.agents/rules/07_scripts_python_guardrails.md) | Glob guardrail for `scripts/*.py` (`$0` stdlib CLI rules) |
| [08_scenes_csv_invariants.md](../.agents/rules/08_scenes_csv_invariants.md) | Glob guardrail for `episodes/*/04_scenes.csv` |

## VM Bootstrap (`.agents/`)
- [.agents/environment.json](../.agents/environment.json) — Cloud VM bootstrap (`ffmpeg`/`ffprobe` + `$0` `yt-dlp`).

## On-Demand Skills (`.agents/skills/`)
- [new-episode](../.agents/skills/new-episode/SKILL.md) — 4-phase / 8-step production workflow (`/new-episode`, `.agents/skills/new-episode/SKILL.md`).
- [money-facts-bank](../.agents/skills/money-facts-bank/SKILL.md) — Select & track verified unused Money Psychology facts.
- [thumbnail-prompt-architect](../.agents/skills/thumbnail-prompt-architect/SKILL.md) — 3-variant A/B/C 16:9 Google Flow thumbnail prompts.
- [shorts-repurposer](../.agents/skills/shorts-repurposer/SKILL.md) — 3-platform (`YT/IG/FB`) `35–55s` vertical clip packaging.
- [video-postmortem-audit](../.agents/skills/video-postmortem-audit/SKILL.md) — Closed-loop post-render `.mp4` audit & preventive patches.

## Core Configs (`config/`)
- [character_cast.json](../config/character_cast.json) — Hard-locked 9-character Global Cast (`ep06+`) & `@CHAR_REF_BG`.
- [locked_preferences.json](../config/locked_preferences.json) — Single source of truth for 5 Red Lines (`RL-1`–`RL-5`) & 7 Quality Gates (`QG-1`–`QG-7`: spoken TTS split, dollar cap, citation compression, decade rule, logic/math gate, conceptual visuals, chapter re-hooks).
- [motion_tokens.json](../config/motion_tokens.json) — Editorial Paper Motion v2 design tokens (`ep08+`).
- [facts_bank.json](../config/facts_bank.json) — Verified behavioral finance facts & usage tracking.
- [hooks.json](../config/hooks.json) — Scored hook bank & patterns.
- [competitor_channels.txt](../config/competitor_channels.txt) — Target competitor channel list for `outlier_scanner.py`.

## Core Production Scripts (`scripts/` — Black-Box CLIs)
| Script | Purpose |
| :--- | :--- |
| [hardware_profile.py](../scripts/hardware_profile.py) | Dual GPU/CPU hardware detector & encoder profile selector |
| [scene_schema.py](../scripts/scene_schema.py) | Shared `v1`/`v2` scene manifest adapter & pacing constants |
| [generate_motion_v2.py](../scripts/generate_motion_v2.py) | Offline 5-archetype Editorial Paper `motion/*.html` generator |
| [render_episode.py](../scripts/render_episode.py) | Lossless stream-copy `16:9` master assembler (`v1`/`v2`) |
| [render_vertical.py](../scripts/render_vertical.py) | `9:16` vertical clip renderer (2026 Safe Box) |
| [validate_build.py](../scripts/validate_build.py) | Deterministic pre-render, cast, thumbnail & v2 QA validator |
| [build_flow_batch.py](../scripts/build_flow_batch.py) | Compiles `flow_batch_scenes.txt` for Google Flow batch runs |
| [social_pack_lint.py](../scripts/social_pack_lint.py) | Lints `07_vertical_clips.json` across YT/IG/FB constraints |

## Permanent Test Suite (`tests/`)
- [test_pipeline_compatibility.py](../tests/test_pipeline_compatibility.py) — `$0` stdlib `unittest` 5-pillar compatibility suite (legacy `v1`, Motion `v2`, GPU/CPU + `/dev/shm` + stream copy, 5 Red Lines, repo hygiene).

## Knowledge Docs (`docs/`)
- [SESSION_LOG.md](SESSION_LOG.md) · [youtube_packaging_playbook.md](youtube_packaging_playbook.md) · [swipe_file.md](swipe_file.md) · [analytics_log.md](analytics_log.md) · [video_audit_log.md](video_audit_log.md) · [character_reference_sheets.md](character_reference_sheets.md) · [media_kit_template.md](media_kit_template.md)

## Episode Status
| Episode | Directory | Pipeline Tier / Status |
| :--- | :--- | :--- |
| `ep01` | [ep01_how_humans_invented_clocks](../episodes/ep01_how_humans_invented_clocks) | `legacy v1 / protected` (read-only) |
| `ep02` | [ep02_faking_rich_neighbor](../episodes/ep02_faking_rich_neighbor) | `legacy v1 / protected` (read-only) |
| `ep03` | [ep03_hidden_money_leaks](../episodes/ep03_hidden_money_leaks) | `legacy v1 / protected` (read-only) |
| `ep04` | [ep04_why_raises_disappear](../episodes/ep04_why_raises_disappear) | `legacy v1 / protected` (read-only) |
| `ep05` | [ep05_tap_to_pay_trap](../episodes/ep05_tap_to_pay_trap) | `legacy v1 / protected` (read-only) |
| `ep06` | [ep06_free_shipping_trap](../episodes/ep06_free_shipping_trap) | `legacy v1 / protected` (read-only) |
| `ep07` | [ep07_decoy_menu_trap](../episodes/ep07_decoy_menu_trap) | `legacy v1 / protected` (read-only) |
| `ep08` | [ep08_fake_discount_trap](../episodes/ep08_fake_discount_trap) | `v2 Editorial Paper + Locked 5 Red Lines` (PASS) |
| `ep09+` | `episodes/ep09_*` *(upcoming)* | `v2 Editorial Paper + Dual GPU/CPU + Pacing Caps` |
