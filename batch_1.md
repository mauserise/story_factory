### Confirmed Sharded `config/` Paths (All Files Strictly `< 16 KB`, 0% Data Loss)

- **`config/study_bank/`** (6 shards — 49 studies + 2 supplemental notes):
  - `config/study_bank/index.json` (`strict_grounding_policy`, categories, lightweight `study_id` -> `short_title` -> `shard_file` index)
  - `config/study_bank/studies_01.json` (`PRC-01`–`PRC-10`, Pricing & Retail Traps)
  - `config/study_bank/studies_02.json` (`PAY-01`–`PAY-09`, Digital Payments & Subscriptions)
  - `config/study_bank/studies_03.json` (`STS-01`–`STS-09` + Rucker & Galinsky 2008 supplemental note)
  - `config/study_bank/studies_04.json` (`INV-01`–`INV-08` + Barber & Odean *Boys Will Be Boys* supplemental note)
  - `config/study_bank/studies_05.json` (`SAV-01`–`SAV-13`, Saving, Debt & Mental Accounting)
- **`config/topic_roadmap/`** (3 shards — 25 evergreen topics `ep001`–`ep025`):
  - `config/topic_roadmap/defaults.json` (6 banned clichés, `compliance_defaults`, `global_script_guardrails`, shard manifest)
  - `config/topic_roadmap/ep001_ep013.json` (`ep001`–`ep013`)
  - `config/topic_roadmap/ep014_ep025.json` (`ep014`–`ep025`)
- **Updated Batch 7–8 Split:** Batch 7A (`index.json` + `studies_01..03.json`), Batch 7B (`studies_04..05.json`), Batch 8 (`defaults.json` + `ep001_ep013.json` + `ep014_ep025.json`). All references across `AGENTS.md`, `.agents/rules/`, schemas, and `scripts/PIPELINE_SPEC.md` route to these exact sharded paths (0 orphaned IDs).

---

# BATCH 1 — FULL UNCOMPRESSED FILES

## File 1/4: `AGENTS.md`

```markdown
# story_factory — Repository Architecture & Agent Router

`story_factory` is a deterministic, code-rendered 2D media compiler producing educational **Money Psychology & Behavioral Economics** long-form YouTube explainers (CEFR B1 English, global Tier-1 audience `US, UK, CA, AU, CH, DE`, hard mid-roll floor `>= 8:05`, ideal runtime `12:00–16:00`).

Treat this repository as a **compiler**, never a prompt-edited script folder. Engine changes must never require editing episode data, and launching a new channel/style must require editing only declarative JSON files under `config/`.

---

## 1. Execution Topology ($0–$10/Month Stack)

| Tier | Environment | Assigned Workload |
| :--- | :--- | :--- |
| **Local Control Plane** | 4 GB RAM Windows laptop ($0/mo) | `gh` CLI repo/PR management, lightweight JSON/Markdown edits, `kaggle kernels push`. **NEVER** run headless Chromium, neural TTS, or video encoding locally. |
| **Cloud Dev & Agent VM** | Google Antigravity Cloud Conversations / Remote Agents (Ubuntu 24.04 `x86_64`, 2 vCPU, ~7.8 GiB RAM, ~85 GiB disk; auto-bootstrapped via `.agents/environment.json`) | Code edits, schema/build validation, unit tests, Git branching, PR creation, synthetic `/tmp` tests. |
| **CI & Validation Gate** | GitHub Actions (`ubuntu-slim` for pure Python; `ubuntu-latest` for 10s smoke render) | Consolidated single-job PR gate (`ruff`, `scripts/validate_build.py`, `pytest`, 10s smoke render on `episodes/_fixtures/smoke_ep000`). |
| **Heavy Render Worker** | Kaggle Notebooks T4 x2 (2× T4 GPU, 4 vCPU, 29 GB RAM, 20 GB `/kaggle/working`, 30+ weekly GPU hrs) | Headless Playwright canvas/SVG capture, Chatterbox 500M TTS + timestamps, OpenCV subpixel compositing, FFmpeg EBU R128 mastering & muxing. |

---

## 2. Canonical Directory Map & Separation of Concerns

```text
.
├── AGENTS.md                                      # Top-level router (this file)
├── pyproject.toml                                 # Core Python deps, ruff, pytest config
├── requirements-render.txt                        # Pinned worker deps (playwright==1.58.0, opencv-python, Pillow, Chatterbox)
├── apt-packages.txt                               # Linux system packages (ffmpeg)
├── .agents/
│   ├── environment.json                           # Antigravity Remote Agent VM auto-bootstrap
│   ├── rules/                                     # Flat directory of snake_case YAML-triggered rules (<16 KB each)
│   │   ├── 00_repo_engineering_guardrails.md      # always_on
│   │   ├── 01_writer_hook.md                      # model_decision
│   │   ├── 02_storyboard_visuals.md               # model_decision
│   │   ├── 03_audio_tts_mastering.md              # glob (TTS/FFmpeg/voice_profile)
│   │   ├── 06_youtube_packager.md                 # model_decision
│   │   ├── 08_critic_audit.md                     # manual (@rules:) — Binary PASS/FAIL editorial audit
│   │   ├── 09_compliance_monetization_gate.md     # manual (@rules:) — Binary PASS/FAIL YPP/EU AI Act/MLA gate
│   │   └── 10_kaggle_ci_render_ops.md             # glob (render/workflows/manifests)
│   └── skills/                                    # Progressive-disclosure runbooks (<=500 lines)
│       ├── scene-compiler/SKILL.md
│       ├── tts-adapter/SKILL.md
│       └── ci-smoke-render/SKILL.md
├── config/                                        # Single Source of Truth (NEVER duplicate constants in Markdown)
│   ├── channel_profile.json
│   ├── visual_style.json
│   ├── voice_profile.json
│   ├── pacing_rules.json
│   ├── schemas/                                   # JSON Schema Draft 2020-12 contracts
│   │   ├── channel_profile.schema.json
│   │   ├── visual_style.schema.json
│   │   ├── voice_profile.schema.json
│   │   ├── pacing_rules.schema.json
│   │   └── episode_script.schema.json
│   ├── study_bank/                                # Sharded verified research bank (<16 KB/file)
│   │   ├── index.json                             # Grounding policy + study_id -> shard_file lookup
│   │   ├── studies_01.json                        # PRC-01..PRC-10 (Pricing & Retail Traps)
│   │   ├── studies_02.json                        # PAY-01..PAY-09 (Digital Payments & Subscriptions)
│   │   ├── studies_03.json                        # STS-01..STS-09 + Rucker & Galinsky (2008)
│   │   ├── studies_04.json                        # INV-01..INV-08 + Barber & Odean (Boys Will Be Boys)
│   │   └── studies_05.json                        # SAV-01..SAV-13 (Saving, Debt & Mental Accounting)
│   └── topic_roadmap/                             # Sharded evergreen episode roadmap (<16 KB/file)
│       ├── defaults.json                          # 6 banned clichés, compliance_defaults, global guardrails
│       ├── ep001_ep013.json                       # ep001..ep013
│       └── ep014_ep025.json                       # ep014..ep025
├── scripts/                                       # Pure Python parameterized engine (reads ChannelConfig only)
│   ├── PIPELINE_SPEC.md                           # Canonical CLI, validator & module contracts
│   ├── cli.py                                     # Unified CLI (--dry-run, --smoke, full render)
│   ├── validate_build.py                          # Canonical deterministic validator (configs, episodes, packaging, storyboard)
│   ├── render_vertical.py                         # Optional 9:16 Shorts recomposition module (zero blind crop)
│   ├── bootstrap/init_project.py                  # Idempotent <30-min template initializer
│   ├── core/{config_loader.py,contracts.py}       # Schema-validated ChannelConfig & typed models
│   ├── tts/{base.py,chatterbox_adapter.py}        # TTSAdapter -> (wav_path, word_timestamps) + Chatterbox 500M/Multilingual
│   └── render/{playwright_stage.py,opencv_compositor.py,ffmpeg_muxer.py}
├── episodes/                                      # Append-only episode specs (lowercase epNNN_slug, ZERO binaries)
│   ├── _fixtures/smoke_ep000/script.json          # Frozen deterministic 10s CI smoke fixture
│   └── ep001_slug/{brief.md,script.json,render_manifest.json}
├── tests/
│   ├── TEST_CONTRACT.md                           # Unit, integration & template-verify test contract
│   ├── unit/                                      # Fast pure-Python schema, chunking, contract tests
│   └── integration/test_smoke_pipeline.py         # End-to-end 10s smoke render in Ubuntu CI
├── docs/                                          # On-demand reference playbooks (loaded only when needed)
│   ├── antigravity_cloud_playbook.md
│   ├── ypp_policy_appeals_mla_guide.md
│   ├── script_templates_and_act3_examples.md
│   └── pipeline_architecture_and_bootstrap.md
└── .github/workflows/{ci-gate.yml,template-verify.yml}
```

---

## 3. On-Demand Routing Index (`@path` Pointers)

Do **not** read bulky references upfront. Load exact targets on demand:

- **Standing Engineering Invariants:** Always active via @.agents/rules/00_repo_engineering_guardrails.md
- **Episode Research & Grounding:** Start with @config/study_bank/index.json and @config/topic_roadmap/defaults.json, then load ONLY the matching shard (`@config/study_bank/studies_0X.json`, `@config/topic_roadmap/ep001_ep013.json` or `@config/topic_roadmap/ep014_ep025.json`).
- **Declarative Runtime Configs:** Read programmatically via `ChannelConfig` from @config/channel_profile.json, @config/visual_style.json, @config/voice_profile.json, @config/pacing_rules.json.
- **Role Playbooks (Auto-triggered / On-Demand):**
  - Writing & Hooks: @.agents/rules/01_writer_hook.md + templates in @docs/script_templates_and_act3_examples.md
  - Storyboard & 2D Motion: @.agents/rules/02_storyboard_visuals.md
  - Audio & Chatterbox TTS: @.agents/rules/03_audio_tts_mastering.md
  - Titles & 3-Variant Thumbnails: @.agents/rules/06_youtube_packager.md
  - Kaggle & CI Ops: @.agents/rules/10_kaggle_ci_render_ops.md
- **Binary PASS/FAIL Pre-Publish Audits (Invoke via `@rules:`):**
  - Editorial / Hook / Pacing Audit: @.agents/rules/08_critic_audit.md
  - YPP 2026–2027 / EU AI Act / MLA Compliance Gate: @.agents/rules/09_compliance_monetization_gate.md
- **Operator Manuals & Contracts:**
  - Antigravity Cloud VM / Slash Commands / Quotas / MCP: @docs/antigravity_cloud_playbook.md
  - YPP Policy, 2027 Thresholds, Appeal Video Playbook & MLA Rollout: @docs/ypp_policy_appeals_mla_guide.md
  - Thin-Client Bootstrap & Anti-Patterns: @docs/pipeline_architecture_and_bootstrap.md
  - CLI / Validator / Test Contracts: @scripts/PIPELINE_SPEC.md and @tests/TEST_CONTRACT.md

---

## 4. Non-Negotiable Core Invariants

1. **Zero Hardcoded Constants:** Every resolution (`1920x1080`), frame rate (`30 fps`), color, margin, voice parameter, and pacing threshold lives in `config/*.json` and is accessed strictly via `ChannelConfig`.
2. **Zero Binaries in Git:** Never commit `.mp4`, `.wav`, `.png` frame dumps, TTS weights, or font packs. Track heavy assets exclusively as private Kaggle Dataset slugs + SHA-256 hashes inside `episodes/epNNN_slug/render_manifest.json`.
3. **Strict Naming Convention:** Lowercase underscore everywhere — `episodes/ep001_slug/`, `episodes/_fixtures/smoke_ep000/`, glob `episodes/ep*`, and lowercase `ep001` IDs inside JSON.
4. **Unified JSON & Validator:** All episode scripts, storyboard timelines, incremental visual layer beats, visual locks, and 3-variant packaging manifests live in unified JSON validated by `python3 scripts/validate_build.py episodes/ --check`.
5. **Educational Non-Advisory Firewall:** Frame all episodes strictly as educational behavioral psychology; never portray an AI financial advisor persona, give personalized investment directives, or recommend individual stocks/ETFs/brokerages.
```

---

## File 2/4: `.agents/environment.json`

```json
{
  "name": "story_factory_remote_agent",
  "description": "Auto-bootstrap for Google Antigravity Remote Agents (Ubuntu 24.04 cloud VM). Never hardcode tokens or secrets here; use Project Settings > Environment > Network secrets.",
  "install": "python3 -m pip install -q --upgrade pip && python3 -m pip install -q -e '.[dev]' && if [ -f requirements-render.txt ]; then python3 -m pip install -q -r requirements-render.txt; fi && python3 -m playwright install chromium",
  "env": {
    "PYTHONDONTWRITEBYTECODE": "1",
    "PYTHONUNBUFFERED": "1",
    "OMP_NUM_THREADS": "1",
    "OPENBLAS_NUM_THREADS": "1",
    "MKL_NUM_THREADS": "1"
  },
  "verify": "python3 -m py_compile scripts/*.py && ruff check scripts/ tests/ && python3 scripts/validate_build.py episodes/ --check"
}
```

---

## File 3/4: `.agents/rules/00_repo_engineering_guardrails.md`

```markdown
---
trigger: always_on
description: Standing repository-wide engineering invariants, ChannelConfig single-source-of-truth enforcement, zero-binary boundaries, Playwright/TTS hygiene, Antigravity rule/skill budgets, and deterministic verification/PR workflow.
---

# Repository Engineering Guardrails (Always-On)

## 1. Deterministic Compiler & Separation of Concerns

- **Engine vs. Data Boundary:** Modules under `scripts/` MUST remain immutable relative to individual episodes. Engine updates must never require editing `episodes/ep*`, and launching a new channel/style must require editing only declarative `config/*.json` files.
- **Zero Hardcoded Magic Numbers:** NEVER bake canvas geometry (e.g., `1920x1080`), frame rates (e.g., `30 fps` or `24 fps`), colors, stroke widths, margin offsets, URLs, voice IDs, or pacing thresholds into `scripts/`. Reject any PR where `scripts/` bypasses `ChannelConfig` (`scripts/core/config_loader.py`).
- **Single Source of Truth:** NEVER duplicate runtime constants in Markdown prose. Direct agents to read `@config/channel_profile.json`, `@config/visual_style.json`, `@config/voice_profile.json`, and `@config/pacing_rules.json` programmatically.
- **Mechanical Enforcement Over LLM Memory:** Convert every recurring review finding (e.g., mismatched scene IDs, missing thumbnail locks, hardcoded ratios, banned closing cues) into a deterministic check inside `scripts/validate_build.py` executed automatically by GitHub Actions.
- **Unified JSON Format & Naming:**
  - Use unified JSON (`episodes/epNNN_slug/script.json`) for script, storyboard timeline, incremental visual layers, and packaging manifest. Do **not** introduce parallel `scenes.csv` files.
  - Enforce lowercase underscore identifiers everywhere: `episodes/ep001_slug/`, `episodes/_fixtures/smoke_ep000/`, purge glob `episodes/ep*`, and lowercase `ep001` IDs inside JSON files.

## 2. Zero Binaries in Git & Approved Tool Stack

- **Zero Media Binaries:** Block `.mp4`, `.wav`, `.png` frame dumps, font packs, and TTS model weights in `.gitignore` and enforce clean-tree checks in CI. The only permitted fixture directory in Git is the frozen JSON fixture `episodes/_fixtures/smoke_ep000/script.json`.
- **Kaggle Asset Provenance:** Store heavy binary assets (Chatterbox 500M/Multilingual weights, font packs, rendered archive media) in private Kaggle Datasets (up to 200 GB/dataset, bundled in ZIP archives under the 50 top-level file cap) and track ONLY dataset slugs + SHA-256 checksums inside `episodes/epNNN_slug/render_manifest.json`.
- **Approved Self-Contained Stack:** Headless Python + Playwright (`channel="chromium"`) + FFmpeg + OpenCV (`cv2.warpAffine`) + Pillow + lightweight JS/HTML libs (`Rough.js`, `Rough Notation`, `Vivus`) inside Playwright HTML templates + Chatterbox 500M / Chatterbox Multilingual behind `TTSAdapter`.
- **Strictly Banned Tools & License Traps:** Node/React Remotion, Manim Community Edition (Cairo/Pango), manual browser editors (Pixlr.com), paid stock templates (Placeit, VideoHive), local GUI desktop editors (DaVinci Resolve, After Effects, Premiere, CapCut), Jitter (720p watermark), Lottielab (watermark/HD cap), Rive (free splash screen), `excalidraw-animate` (unreliable WebM export), and stock FFmpeg `zoompan` without subpixel warp.

## 3. Playwright, TTS & Cross-OS Runtime Hygiene

- **Prevent Headless/Headed Binary Drift:** ALWAYS pass `channel="chromium"` (new headless mode) in `scripts/render/playwright_stage.py` so headless CI and Kaggle renders match full Chromium font/canvas rasterization instead of `chrome-headless-shell`.
- **Browser Lifecycle & Container Safety:** ALWAYS launch Playwright inside `with sync_playwright() as p:` with `args=["--no-sandbox", "--disable-dev-shm-usage"]`, set explicit action timeouts, close browser contexts inside `finally:` blocks, and recycle browser instances per scene batch to prevent zombie Chromium memory leaks.
- **Linux-Only Visual Baselines:** Generate and compare ALL Playwright visual regression snapshots strictly inside Ubuntu Linux CI or Kaggle containers — NEVER on Windows (OS-level font/spacing rasterization differs and breaks pixel diffs).
- **TTS Abstraction & Thread Pinning:** Abstract all speech synthesis behind `scripts/tts/base.py` (`TTSAdapter -> (wav_path, word_timestamps)`). Pin `num_threads=1` per TTS/ONNX CPU worker process where applicable (multi-threaded ONNX TTS on 2-core CPUs causes ~45% throughput drop from contention).
- **Dry-Run & Smoke Modes:** Maintain `python3 -m scripts.cli --dry-run` (schema + timeline math only) and `python3 -m scripts.cli --smoke --episode episodes/_fixtures/smoke_ep000` (deterministic 10-second CI render) so every PR is verified without wasting GPU quota.

## 4. Antigravity Rule, Skill & Cloud Subagent Hygiene

- **Flat `.agents/rules/` Directory:** Antigravity scans ONLY immediate `*.md` children of `.agents/rules/`. NEVER place rule files inside nested subfolders under `.agents/rules/` (they are silently ignored unless explicitly registered in `.agents/rules.json`). Antigravity walks **upward only** from CWD to `.git`.
- **Exact YAML Frontmatter Triggers:** Every `.agents/rules/*.md` file MUST start with valid YAML frontmatter using exact `snake_case` trigger values (`always_on`, `model_decision`, `glob`, `manual`). Missing frontmatter or `camelCase` (`alwaysOn`, `modelDecision`) causes silent discard.
  - Always include a `description:` even on `trigger: always_on` rules (used if demoted under budget pressure).
  - For `trigger: glob`, ALWAYS wrap patterns beginning with `*` in double quotes (e.g., `globs: "*.py, scripts/**/*.py"`), or YAML parses `*` as an alias anchor.
- **Two `@` Include Syntaxes:**
  - `@[label](relative/or/~/path.md)` inlines target Markdown body (stripping frontmatter) BEFORE size-limit checks.
  - `@path/to/file.py` does NOT inline; rewrites to canonical workspace path with zero token bloat. Prefer `@path` for configs and code.
- **Hard Size & Token Budgets:**
  - Keep every `.agents/rules/*.md` file strictly **`< 16 KB`** (ideal `2–10 KB`; hard truncation occurs at `24 KB` / `24,000 bytes` after expanding `@[label](path)`).
  - Keep aggregate active global + `always_on` rules well inside Antigravity's `20,000`-token `defaultRulesBudget`.
  - Keep `.agents/skills/<name>/SKILL.md` `<= 500 lines` (`name <= 64 chars`, `description <= 1,024 chars` in third-person action + mandatory negative trigger `"Don't use for ... (use <other> instead)."`). Single-read cap is `800 lines / 45 KiB`; preloaded cap is `24 KB`; shared customization index (skills, custom subagents, workflows, MCP tools) is `20,000 tokens`.
  - Use the 6 portable skill frontmatter fields (`name`, `description`, `license`, `compatibility`, `metadata`, `allowed-tools`), invoke bundled scripts as black boxes (`python3 scripts/tool.py --help`), and keep `references/` 1 level deep with 1-line load triggers.
  - Never duplicate the same invariant across multiple rules; use `/learn` to update existing rules instead of creating duplicates.
- **Cloud Subagent & Anti-Hallucination Guardrails:**
  - In Remote Agents, ONLY `workspace: "inherit"` is supported for `invoke_subagent` (isolated branch/share worktrees are unsupported in the cloud VM).
  - Verify exact tool names in custom `.agents/agents/<name>.md` YAML `tools:` (misspelled tool names hang subagents).
  - Mandate Inspect-Before-Edit (quote exact file paths and line numbers before modifying code), `--help` grounding for CLI flags, hard iteration caps + numeric regression guards, and separate author vs. verifier contexts for audits.

## 5. Deterministic Verification & Clean Git/PR Loop

1. **Always Verify Before Commit/PR:** Run the full local/cloud verification loop and require exit code `0`:
   ```bash
   python3 -m py_compile scripts/*.py && ruff check scripts/ tests/ && python3 scripts/validate_build.py episodes/ --check && git status -s
   ```
2. **Scratch Isolation:** Place all synthetic test fixtures, temporary render checks, and PR descriptions inside `/tmp` (persists across cloud VM pause/resume, never pollutes `git status`, vanishes in new conversations).
3. **Clean Branch & PR Discipline:**
   - Always branch cleanly off `origin/main` (e.g., `feat/<slug>`).
   - Inspect `git status -s && git diff --stat` and stage explicit file paths only (`git add <file1> <file2>` — avoid blind `git add -A`).
   - Open PRs non-interactively via:
     ```bash
     gh pr create --base main --head feat/<slug> --title "..." --body-file /tmp/pr_body.md
     ```
```

---

## File 4/4: `.agents/rules/10_kaggle_ci_render_ops.md`

```markdown
---
trigger: glob
globs: "scripts/render/**, .github/workflows/**, requirements-render.txt, apt-packages.txt"
description: Kaggle T4 x2 render worker rules, zero-wobble/zero-alpha-bug Playwright & FFmpeg compositing specs, NVENC preflight with CPU fallback, and GitHub Actions private-repo cost-guard rules.
---

# Kaggle Render Worker & GitHub Actions CI Operations

Read resolution (`1920x1080`), frame rate (`30 fps`, strictly `> 25 fps`), pixel format (`yuv420p`), and encoding targets dynamically from `@config/visual_style.json` via `ChannelConfig`. NEVER hardcode geometry or FPS literals in render scripts.

---

## 1. GitHub Actions CI Cost-Guard Rules (Private-Repo Safe)

- **Verified Quota Baseline:** Public repos get free unlimited standard minutes. Private repos on GitHub Free include **$12/month** compute (`2,000` `ubuntu-latest` min @ `$0.006/min` OR `6,000` `ubuntu-slim` min @ `$0.002/min`) + **500 MB** shared artifact/Packages storage (`$0.25/GB-month` above 500 MB) + **10 GB** cache.
- **Mandatory Concurrency Cancellation:** Failed runs, reruns, and superseded pushes all draw from the `$12/month` budget. EVERY workflow MUST declare:
  ```yaml
  concurrency:
    group: "${{ github.workflow }}-${{ github.ref }}"
    cancel-in-progress: true
  ```
- **Single-Job Consolidation:** Every GitHub Actions job rounds up to the next whole minute. Consolidate `ruff check`, `scripts/validate_build.py`, and pure-Python `tests/unit/` as sequential steps inside **one job** (1 billed minute instead of 3 separate 15s jobs = 3 billed minutes). Run pure-Python validation jobs on `ubuntu-slim`.
- **10-Second Integration Smoke Gate:** Run `python3 -m scripts.cli --smoke --episode episodes/_fixtures/smoke_ep000` on `ubuntu-latest` after installing `apt-packages.txt` (`ffmpeg`), `requirements-render.txt` (`playwright==1.58.0`, `opencv-python`, `Pillow`), and `playwright install chromium`. Use `channel="chromium"` and the deterministic `TTSAdapter` CI smoke audio stub.
- **Artifact Storage Cap (`retention-days: 1`):** Artifact storage accrues hourly in GB-hours and deleting an artifact later does **not** erase already-accrued GB-hours. All diagnostic smoke MP4s and Playwright traces MUST specify `retention-days: 1`.
- **Ubuntu-Only Visual Baselines:** Generate and diff all Playwright visual regression baselines strictly on Ubuntu Linux CI or Kaggle — never Windows.
- **Template Rot Prevention:** `.github/workflows/template-verify.yml` MUST execute `scripts/bootstrap/init_project.py` inside `/tmp/test_clone` on every engine PR and run `scripts/validate_build.py` + `pytest tests/unit/` against the generated skeleton.

---

## 2. Kaggle Notebooks T4 x2 Render Worker Rules

- **Verified Limits:** T4 x2 (`2× T4 GPU`, 4 vCPU, 29 GB RAM) or CPU (4 vCPU, 30 GB RAM), `$0/month`, 12-hour max session, 30+ weekly GPU hours, **20 GB `/kaggle/working` disk cap**, **200 GB private Datasets** (max **50 top-level files** per dataset).
- **Headless Batch Dispatch ONLY:** Launch full renders via `kaggle kernels push` or `Save & Run All` — NEVER idle inside interactive GPU editor sessions (idle timeout is 20 min while editing, 60 min interactive, wasting weekly GPU quota). Switch accelerator to `None` during non-GPU scripting.
- **Zero-Binary Repo Pull + Zipped Datasets:** Kaggle notebooks pull the latest `scripts/` and `config/` from the GitHub repository URL. Mount heavy binaries (Chatterbox 500M / Multilingual weights, font packs) from private Kaggle Datasets bundled inside ZIP archives so every dataset stays strictly under the 50 top-level file limit. Record dataset slugs and SHA-256 hashes in `episodes/epNNN_slug/render_manifest.json`.
- **Kaggle 30-Second Preview Gate:** Before dispatching a full `12:00–16:00` episode render, run a 30-second preview render and verify the `0:00–0:20` **Mute Autoplay Test** (0% volume) confirms visual mirror + incremental visual momentum.
- **20 GB Disk Hygiene:** Purge temporary RGBA PNG frame sequences immediately after each scene encodes to MP4.

---

## 3. Zero-Wobble, Zero-Alpha-Bug Playwright & FFmpeg Specs

### A. Container-Safe Chromium & Deterministic Virtual Clock (Type A / C / D)
1. Launch Chromium with `channel="chromium"` and `args=["--no-sandbox", "--disable-dev-shm-usage"]` inside `with sync_playwright() as p:` (prevents root-container sandbox errors and 64 MB `/dev/shm` crashes). Close contexts in `finally:` and recycle browsers per scene batch.
2. **Never real-time screen-record** (causes frame drops and judder). Inject a virtual JS clock via `page.add_init_script()` overriding `performance.now` and `requestAnimationFrame`. Pause all Web/CSS animations via `document.getAnimations()` and step `a.currentTime` deterministically by exact `1000 / fps` ms (e.g., `1000 / 30` ms from `ChannelConfig`) before capturing each frame.
3. **Prevent White-Box Transparency Bug:** Pass `page.screenshot(type="png", omit_background=True)` AND explicitly inject `html, body { background: transparent !important; }`. NEVER pass `animations="disabled"` during sequence capture.
4. **Zero Wobble & Crisp Strokes:** Lock a single fixed numeric seed (from `config/visual_style.json`) in `Rough.js` / `Rough Notation` and disable multi-frame "boil" alternation. Release finished CSS transform animations (`fill: backwards` or snap to static SVG paths) to prevent Chromium stroke-edge softening.

### B. FFmpeg Alpha Compositing (Zero Alpha Stripping)
- **NEVER** export transparent overlays as H.264/MP4 (H.264 strips the alpha channel).
- Composite numbered RGBA PNG sequences directly, placing `-framerate <fps>` (e.g., `-framerate 30`) **BEFORE `-i`** so FFmpeg does not silently default to `25 fps`.
- For reusable transparent overlays, encode as VP9 alpha WebM (`-c:v libvpx-vp9 -pix_fmt yuva420p`) and pass `-c:v libvpx-vp9` **BEFORE `-i`** on decode.
- Always enforce explicit alpha format conversion in `-filter_complex`:
  ```text
  [1:v]format=yuva420p[ov];[0:v][ov]overlay=format=auto:eof_action=pass
  ```

### C. Zero-Wobble Subpixel Ken Burns (Type B)
- **BAN stock FFmpeg `zoompan`** (integer-only cropping causes alternating `0, 0, 1 px` shudder; upscaling via `scale=8000:-2` wastes ~144 MB/frame RAM).
- Compute cubic-eased `float32` affine transforms in OpenCV (`cv2.warpAffine` with `cv2.INTER_CUBIC` or `cv2.INTER_LANCZOS4`) for `0.00 px` quantization jitter and pipe raw frames directly to FFmpeg. Avoid fast pans at `<= 25 fps` (strobes).

### D. NVENC Preflight, Fallback & Stream-Copy Concat
1. **NVENC Preflight (Mandatory before assuming GPU encoding):**
   ```bash
   ffmpeg -f lavfi -i testsrc2=duration=1 -c:v h264_nvenc -f null -
   ```
   - If exit code `0` (GPU encode available):
     `-c:v h264_nvenc -preset p4 -rc vbr -cq 21 -pix_fmt yuv420p -movflags +faststart`
   - If non-zero (CPU fallback):
     `-c:v libx264 -crf 19 -preset medium -pix_fmt yuv420p -movflags +faststart`
2. **Per-Scene Export + Zero-Re-Encode Concat:** Export every scene with identical `ChannelConfig` resolution (`1920x1080`), frame rate (`30 fps`), pixel format (`yuv420p`), and codec, then concatenate losslessly:
   ```bash
   ffmpeg -f concat -safe 0 -i list.txt -c copy final.mp4
   ```
```

---

**Batch 1 complete (4/4 files; every `.agents/rules/*.md` strictly `< 10 KB`).** Reply **`Proceed to Batch 2`** to generate `.agents/rules/01_writer_hook.md`, `02_storyboard_visuals.md`, `03_audio_tts_mastering.md`, and `06_youtube_packager.md`.