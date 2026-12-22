# story_factory — Code Map

> **Bulky-Read Avoidance:** Never read `episodes/ep*/script.json` or `assets/svg/props/**` end-to-end.
> Use targeted `python3 -c` JSON slices or `rg -n "<pattern>"` to inspect only the scene/symbol you need.
> For routine audits, prefer `--summary` on `audit_visuals.py` / `audit_dom.py` and default quiet `pytest`.

## Pipeline Entrypoints & Auditors
- `scripts/cli.py` — Unified CLI (`--dry-run`, `--smoke`, contact-sheet, full render).
- `scripts/validate_build.py` — Deterministic validator (configs, hygiene, episodes, packaging).
- `scripts/audit_visuals.py` — Layer-1 zero-Chromium visual & retention invariant auditor (`--summary`, `--json`, `--strict-v2`).
- `scripts/audit_dom.py` — Layer-2 headless Chromium DOM auditor (`--matrix`, `--episode`, `--scenes`, `--summary`, `--json`).
- `scripts/render_vertical.py` — Optional 9:16 Shorts recomposition module (zero blind crop).

## Core Contracts & TTS Adapters
- `scripts/core/config_loader.py` — Schema-validated `ChannelConfig` loader (single source of truth).
- `scripts/core/contracts.py` — Typed episode/scene/timeline dataclasses.
- `scripts/tts/base.py` — `TTSAdapter -> (wav_path, word_timestamps)` interface.
- `scripts/tts/chatterbox_adapter.py` — Chatterbox 500M / Multilingual adapter.

## Render Engine (`scripts/render/`)
- `theme_and_assets.py` — Theme resolution, contrast helpers, refit JS & payload traversal.
- `playwright_stage.py` — Headless Chromium stage, bobble micro-life, cards & thumbnail renderer.
- `sticker_library.py` — Strangler-Fig loader for `assets/stickers/catalog.json` and static `pill_bobble` poses.
- `sticky_layouts.py` — Sticky Academy structured 2D layouts.
- `media_cards.py` — Strangler-Fig `media_spotlight` layout: CC0 `photo_card` (+`attribution.json`), `retail_aisle_sign`/`receipt_card` mockups, `mini_stat_chart`.
- `contact_sheet.py` — Offline peak-beat `contact_sheet.html` generator.
- `scene_cache.py` — Content + renderer code-hash scene cache.
- `opencv_compositor.py` — Subpixel Ken Burns (`cv2.warpAffine`) & alpha compositing.
- `ffmpeg_muxer.py` — EBU R128 mastering, BGM ducking, muxing & media verification.

## Declarative Configs, Assets & Data
- `config/*.json` — `channel_profile`, `visual_style`, `visual_invariants`, `voice_profile`, `audio_mastering`, `pacing_rules`.
- `config/schemas/*.schema.json` — JSON Schema Draft 2020-12 contracts.
- `config/study_bank/` & `config/topic_roadmap/` — Sharded research bank & evergreen roadmap (read `index.json` / `defaults.json` first).
- `assets/` — `audio/`, `fonts/`, `js/`, `sprites/`, `svg/{characters,overlays,props,stamps,traits}/`.
- `episodes/` — `_fixtures/smoke_ep000/script.json` (CI fixture) and `epNNN_slug/{brief.md,script.json,render_manifest.json}`.

## Specs & Tests
- `scripts/PIPELINE_SPEC.md` & `tests/TEST_CONTRACT.md` — CLI, validator & test contracts.
- `tests/unit/` — Pure-Python schema, invariant, hygiene, contract, and sticker-board tests.
- `tests/integration/test_smoke_pipeline.py` — 10s Ubuntu CI smoke render gate.
