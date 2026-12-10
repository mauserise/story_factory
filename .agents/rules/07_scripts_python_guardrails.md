---
trigger: glob
globs: "scripts/*.py"
description: Zero-cost dependency, read-only check safety, and CLI guardrails when editing Python scripts in scripts/.
---
# Guardrails: Python CLI Tools (`scripts/*.py`)

- **Strict `$0.00` Budget & Stdlib-First Invariant:** Keep all CLI tools dependency-free using Python 3.12 standard library only (only `scripts/outlier_scanner.py` may invoke the `$0` `yt-dlp` binary). Never introduce paid SDKs, paid APIs, or paid SaaS dependencies.
- **Black-Box CLI Ergonomics:** Every script MUST expose a clear `--help` flag (`argparse`), emit deterministic output, and return exit code `0` on pass and non-zero on failure.
- **Read-Only Safety (`--check`):** Preserve strict read-only behavior in `scripts/validate_build.py --check` so QA runs NEVER mutate `04_scenes.csv`, `05_scene_prompts.md`, or any episode deliverable.
- **Protected Episodes (`ep01`–`ep05`):** Never introduce breaking schema regressions against `episodes/ep01_*` through `episodes/ep05_*`.
- **Mandatory Verification After Any Edit:**
  1. `python3 -m py_compile scripts/*.py`
  2. `python3 scripts/validate_build.py episodes/ep05_tap_to_pay_trap --check --strict-thumbnails`
  3. Confirm `git diff episodes/` is completely empty.
