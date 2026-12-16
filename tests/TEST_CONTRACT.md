# `tests/` Verification & Smoke Pipeline Contract

All tests MUST execute cleanly inside Ubuntu 24.04 Linux (Antigravity Remote Agents, GitHub Actions, or Kaggle) with zero reliance on 4 GB Windows hosts and zero heavy GPU weights during CI.

---

## 1. Unit Test Suite (`tests/unit/` — Runs on `ubuntu-slim`)

Executed sequentially inside the single consolidated PR CI job alongside `ruff check` and `scripts/validate_build.py`:

1. **Schema & Config Loader Tests (`test_config_loader.py`):**
   - Validate `config/{channel_profile,visual_style,voice_profile,pacing_rules}.json` against Draft 2020-12 `config/schemas/*.schema.json`.
   - Confirm unknown keys, `fps <= 25`, `burned_in_full_subtitles_longform: true`, `preserve_perth_watermark: false`, or `allow_transition_sfx: true` raise validation errors.
   - Confirm sharded loaders resolve all 49 studies + 2 supplemental notes across `config/study_bank/studies_01..06.json` and all 25 topics across `config/topic_roadmap/{ep001_ep013,ep014_ep025}.json`, and confirm every shard is strictly `< 16 KB`.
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
