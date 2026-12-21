# story_factory

Deterministic, code-rendered **2D Sticky Academy media compiler** for educational **Money Psychology & Behavioral Economics** long-form YouTube explainers (`16:9`, CEFR B1 English, global Tier-1 audience, hard mid-roll floor `>= 8:05`, ideal runtime `12:00–16:00`).

Every geometry token, color palette, typography stack, voice setting, pacing cap, and visual invariant lives declaratively under `config/*.json` and is read strictly through `ChannelConfig`. Episodes are unified JSON specifications (`episodes/epNNN_slug/script.json`) rendered by headless Chromium (Playwright), OpenCV subpixel compositing, Chatterbox TTS, and FFmpeg EBU R128 mastering.

## Architecture at a Glance

- **`config/`** — Single source of truth: `channel_profile.json`, `visual_style.json`, `visual_invariants.json`, `voice_profile.json`, `audio_mastering.json`, `pacing_rules.json`, Draft 2020-12 `schemas/`, sharded `study_bank/`, and `topic_roadmap/`.
- **`scripts/`** — Parameterized Python compiler engine:
  - `cli.py` — Unified CLI (`--dry-run`, `--smoke`, `contact-sheet`, full render)
  - `validate_build.py` — Canonical schema, engine hygiene, bank, editorial, and visual validator
  - `audit_visuals.py` — Layer-1 zero-Chromium static visual & v2 retention invariant auditor (`--strict-v2`)
  - `audit_dom.py` — Layer-2 headless Chromium DOM auditor (`--matrix` / `--episode [--scenes ...]`)
  - `render/` — `theme_and_assets.py`, `playwright_stage.py`, `sticky_layouts.py`, `contact_sheet.py`, `scene_cache.py`, `opencv_compositor.py`, `ffmpeg_muxer.py`
  - `tts/` — `TTSAdapter` interface + Chatterbox 500M / Multilingual adapter
- **`.agents/`** — Scoped agent rules (`rules/*.md`, `< 16 KB` each) and progressive-disclosure skills (`scene-compiler`, `tts-adapter`, `ci-smoke-render`, `visual-qa`, `bug-to-invariant`).
- **`episodes/`** — Lowercase `epNNN_slug/` specs (zero media binaries in Git) plus frozen 10-second CI fixture `episodes/_fixtures/smoke_ep000/script.json`.

## Key Commands

```bash
# Pure-Python checks (runs locally or on ubuntu-slim CI)
python3 -m py_compile $(find scripts tests -name '*.py')
ruff check scripts/ tests/
python3 scripts/validate_build.py episodes/ --check
python3 scripts/audit_visuals.py --episode episodes/ep012_limit_12_quantity_anchor
python3 scripts/audit_visuals.py --episode episodes/ep012_limit_12_quantity_anchor --strict-v2
python3 -m scripts.cli --dry-run --episode episodes/_fixtures/smoke_ep000
pytest tests/unit/ -v

# Headless Chromium / FFmpeg checks (Ubuntu Cloud VM, CI, or Kaggle only)
pytest tests/integration/test_smoke_pipeline.py -v
python3 scripts/audit_dom.py --matrix
python3 scripts/audit_dom.py --episode episodes/_fixtures/smoke_ep000
python3 -m scripts.cli contact-sheet --episode episodes/ep012_limit_12_quantity_anchor --out /tmp/contact_sheet.html
```

## 2-Job GitHub Actions CI Gate (`.github/workflows/ci-gate.yml`)

1. **`lint-validate-unit` (`ubuntu-slim`)** — Pure-Python, `ffmpeg`-free, Chromium-free syntax check, `ruff`, `validate_build.py`, `--dry-run`, and `pytest tests/unit/`.
2. **`smoke-render` (`ubuntu-24.04`)** — Installs `apt-packages.txt` (`ffmpeg`, `fonts-inter`), `requirements-render.txt`, and Playwright Chromium, then runs `tests/integration/test_smoke_pipeline.py`, `scripts/audit_dom.py --matrix`, and `scripts/audit_dom.py --episode episodes/_fixtures/smoke_ep000`.

Heavy GPU dependencies (`torch`, `torchaudio`, `chatterbox-tts`) live exclusively in `requirements-kaggle.txt` for Kaggle T4 x2 render runs. See `AGENTS.md` for full routing and non-negotiable engineering guardrails.