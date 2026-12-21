# story_factory — Repository Architecture & Agent Router

`story_factory` is a deterministic, code-rendered 2D media compiler producing educational **Money Psychology & Behavioral Economics** long-form YouTube explainers (CEFR B1 English, global Tier-1 audience `US, UK, CA, AU, CH, DE`, hard mid-roll floor `>= 8:05`, ideal runtime `12:00–16:00`).

Treat this repository as a **compiler**, never a prompt-edited script folder. Engine changes must never require editing episode data, and launching a new channel/style must require editing only declarative JSON files under `config/`.

---

## 1. Execution Topology ($0–$10/Month Stack)

| Tier | Environment | Assigned Workload |
| :--- | :--- | :--- |
| **Local Control Plane** | 4 GB RAM Windows laptop ($0/mo) | `gh` CLI repo/PR management, lightweight JSON/Markdown edits, `kaggle kernels push`. **NEVER** run headless Chromium, neural TTS, or video encoding locally. |
| **Cloud Dev & Agent VM** | Google Antigravity Cloud Conversations / Remote Agents (Ubuntu 24.04 `x86_64`, 2 vCPU, ~7.8 GiB RAM, ~85 GiB disk; auto-bootstrapped via `.agents/environment.json`) | Code edits, schema/build validation, unit tests, Layer-2 DOM audits, Git branching, PR creation, synthetic `/tmp` tests. |
| **CI & Validation Gate** | GitHub Actions 2-job gate (`lint-validate-unit` on `ubuntu-slim`; `smoke-render` on `ubuntu-24.04`) | Job 1: pure-Python `py_compile`, `ruff`, `scripts/validate_build.py`, `--dry-run`, `pytest tests/unit/`. Job 2: `ffmpeg`/`fonts-inter`, Playwright Chromium, `test_smoke_pipeline.py`, `scripts/audit_dom.py --matrix`, and `scripts/audit_dom.py --episode episodes/_fixtures/smoke_ep000`. |
| **Heavy Render Worker** | Kaggle Notebooks T4 x2 (2× T4 GPU, 4 vCPU, 29 GB RAM, 20 GB `/kaggle/working`, 30+ weekly GPU hrs) | Headless Playwright canvas/SVG capture, Chatterbox 500M TTS + timestamps, OpenCV subpixel compositing, FFmpeg EBU R128 mastering & muxing. |

---

## 2. Canonical Directory Map & Separation of Concerns

```text
.
├── AGENTS.md                                      # Top-level router (this file)
├── pyproject.toml                                 # Core Python deps, ruff, pytest config
├── requirements-render.txt                        # CPU-safe render deps (playwright==1.58.0, opencv-python-headless, Pillow, numpy)
├── requirements-kaggle.txt                        # GPU worker deps (-r requirements-render.txt, torch, torchaudio, chatterbox-tts)
├── apt-packages.txt                               # Linux system packages (ffmpeg, fonts-inter)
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
│       ├── ci-smoke-render/SKILL.md
│       ├── visual-qa/SKILL.md
│       └── bug-to-invariant/SKILL.md
├── config/                                        # Single Source of Truth (NEVER duplicate constants in Markdown)
│   ├── channel_profile.json
│   ├── visual_style.json
│   ├── visual_invariants.json
│   ├── voice_profile.json
│   ├── audio_mastering.json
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
│   │   ├── studies_05.json                        # SAV-01..SAV-07 (Saving, Debt & Mental Accounting I)
│   │   └── studies_06.json                        # SAV-08..SAV-13 (Saving, Debt & Mental Accounting II)
│   └── topic_roadmap/                             # Sharded evergreen episode roadmap (<16 KB/file)
│       ├── defaults.json                          # 6 banned clichés, compliance_defaults, global guardrails
│       ├── ep001_ep013.json                       # ep001..ep013
│       └── ep014_ep025.json                       # ep014..ep025
├── scripts/                                       # Pure Python parameterized engine (reads ChannelConfig only)
│   ├── PIPELINE_SPEC.md                           # Canonical CLI, validator & module contracts
│   ├── cli.py                                     # Unified CLI (--dry-run, --smoke, contact-sheet, full render)
│   ├── validate_build.py                          # Canonical deterministic validator (configs, hygiene, episodes, packaging)
│   ├── audit_visuals.py                           # Layer-1 zero-Chromium visual & v2 retention invariant auditor
│   ├── audit_dom.py                               # Layer-2 headless Chromium DOM auditor (--matrix / --episode)
│   ├── render_vertical.py                         # Optional 9:16 Shorts recomposition module (zero blind crop)
│   ├── core/{config_loader.py,contracts.py}       # Schema-validated ChannelConfig & typed models
│   ├── tts/{base.py,chatterbox_adapter.py}        # TTSAdapter -> (wav_path, word_timestamps) + Chatterbox 500M/Multilingual
│   └── render/
│       ├── theme_and_assets.py                    # Single-source theme resolution, contrast, refit JS & payload traversal
│       ├── playwright_stage.py                    # Headless Chromium stage, bobble micro-life, cards & thumbnail renderer
│       ├── sticky_layouts.py                      # 7 Sticky Academy structured 2D layouts
│       ├── contact_sheet.py                       # Offline peak-beat contact_sheet.html generator
│       ├── scene_cache.py                         # Content + renderer code-hash scene cache
│       ├── opencv_compositor.py                   # Subpixel Ken Burns & alpha compositing
│       └── ffmpeg_muxer.py                        # EBU R128 mastering, BGM ducking, muxing & media verification
├── episodes/                                      # Append-only episode specs (lowercase epNNN_slug, ZERO binaries)
│   ├── _fixtures/smoke_ep000/script.json          # Frozen deterministic 10s CI smoke fixture
│   └── ep001_slug/{brief.md,script.json,render_manifest.json}
├── tests/
│   ├── TEST_CONTRACT.md                           # Unit, integration & hygiene test contract
│   ├── unit/                                      # Fast pure-Python schema, invariant, hygiene, contract tests
│   └── integration/test_smoke_pipeline.py         # End-to-end 10s smoke render in Ubuntu CI
├── docs/                                          # On-demand reference playbooks (loaded only when needed)
│   ├── antigravity_cloud_playbook.md
│   ├── ypp_policy_appeals_mla_guide.md
│   ├── script_templates_and_act3_examples.md
│   └── pipeline_architecture_and_bootstrap.md
└── .github/workflows/ci-gate.yml
```

---

## 3. On-Demand Routing Index (`@path` Pointers)

Do **not** read bulky references upfront. Load exact targets on demand:

- **Standing Engineering Invariants:** Always active via @.agents/rules/00_repo_engineering_guardrails.md
- **Episode Research & Grounding:** Start with @config/study_bank/index.json and @config/topic_roadmap/defaults.json, then load ONLY the matching shard (`@config/study_bank/studies_0X.json`, `@config/topic_roadmap/ep001_ep013.json` or `@config/topic_roadmap/ep014_ep025.json`).
- **Declarative Runtime Configs:** Read programmatically via `ChannelConfig` from @config/channel_profile.json, @config/visual_style.json, @config/visual_invariants.json, @config/voice_profile.json, @config/audio_mastering.json, @config/pacing_rules.json.
- **Automated Visual QA & Hardening:** @scripts/audit_visuals.py, @scripts/audit_dom.py, @.agents/skills/visual-qa/SKILL.md, and @.agents/skills/bug-to-invariant/SKILL.md.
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
