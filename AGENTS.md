# story_factory — Always-On Repository Map

Automated production pipeline for **~9–10 minute 16:9 2D stick-figure Money Psychology explainers** (Google Flow standalone `16:9` scenes + offline `1920x1080` SVG `motion/*.html` + deterministic QA gates).

## Hard Invariants (Non-Negotiable)
- **Strict `$0.00/month` Budget:** Zero paid APIs, paid SaaS, or paid CI beyond Google AI Pro. All `scripts/*.py` tools use Python 3.12 stdlib only (plus optional `$0` `yt-dlp` in `scripts/outlier_scanner.py`).
- **Protected Completed Episodes:** `episodes/ep01_*` through `episodes/ep05_*` are **read-only / untouched** (`git diff episodes/` must remain empty unless the user explicitly unlocks a specific legacy episode).
- **Hard-Locked Global Cast (`ep06+`):** Reference `@config/character_cast.json` as the single source of truth — reuse ONLY the **9 active locked characters** (`Sam`, `Claire`, `Victor`, `Ben`, `Hannah`, `Leo`, `Clara`, `Doctor Grant`, `Dealer`; `Marcus` is `legacy_only`; avoid pairing `Claire` + `Clara`).
- **`@CHAR_REF_BG` & Pure White Skin (`ep06+`):** Attach `@CHAR_REF_BG` on every static scene depicting any unnamed/background human (omit on zero-human prop scenes). ALL human characters MUST have **pure white round head and pure white skin** (no tan/peach/beige/brown skin tones; female = small minimalist nose, male = zero nose; fully clothed PG-13 safety shield).

## Canonical Workspace Layout
- `.agents/rules/` — Modular rules (`00_orchestrator.md` always-on; step rules on `model_decision`; file guardrails on `glob`; all `< 16 KB`).
- `.agents/skills/` — On-demand skills: `new-episode` (`/new-episode`), `thumbnail-prompt-architect`, `shorts-repurposer`.
- `.agents/environment.json` — Cloud VM bootstrap (installs `$0` `yt-dlp` quietly if absent; zero secrets).
- `config/` — `@config/character_cast.json`, `hooks.json`, `competitor_channels.txt`.
- `docs/` — Packaging playbook, swipe file, analytics log, and `character_reference_sheets.md`.
- `scripts/` — Treat as black-box CLIs (`python3 scripts/<tool>.py --help` to inspect flags; avoid reading script source into context).
- `.github/workflows/validate.yml` — `$0` CI running syntax, JSON, rule-size, and strict episode validation.

## Verification Commands
```bash
python3 -m py_compile scripts/*.py
python3 scripts/validate_build.py episodes/<ep> --check
python3 scripts/validate_build.py episodes/ep05_tap_to_pay_trap --check --strict-thumbnails
```
