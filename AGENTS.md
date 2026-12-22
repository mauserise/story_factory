# story_factory — Repository Architecture & Agent Router

`story_factory` is a deterministic, code-rendered 2D media compiler producing educational **Money Psychology & Behavioral Economics** long-form YouTube explainers (CEFR B1 English, Tier-1 audience `US, UK, CA, AU, CH, DE`, floor `>= 8:05`, ideal `12:00–16:00`).

Treat this repo as a **compiler**, never a prompt-edited script folder. Engine changes must never require editing episode data; new channels/styles change only `config/*.json`.

## 1. Execution Topology ($0–$10/mo Stack)

| Tier | Environment | Workload |
| :--- | :--- | :--- |
| **Local Control Plane** | 4 GB Windows laptop ($0/mo) | `gh` CLI, lightweight JSON/MD edits, `kaggle kernels push`. **NO** Chromium, TTS, or video encode. |
| **Cloud Dev & Agent VM** | Antigravity VM (Ubuntu 24.04, 2 vCPU, ~7.8 GiB RAM) | Code edits, schema/build validation, unit tests, Layer-2 DOM audits, Git/PRs, `/tmp` tests. |
| **CI Gate** | GitHub Actions (`ubuntu-slim` + `ubuntu-24.04`) | Job 1: `py_compile`, `ruff`, `validate_build.py`, `--dry-run`, `pytest tests/unit/`. Job 2: smoke render + `audit_dom.py`. |
| **Heavy Render Worker** | Kaggle T4 x2 (4 vCPU, 29 GB RAM, 20 GB `/kaggle/working`) | Headless Playwright capture, Chatterbox 500M TTS, OpenCV compositing, FFmpeg EBU R128 muxing. |

## 2. Directory Map

See @docs/CODE_MAP.md for the full module, config, asset, and test map (plus bulky-read avoidance pointers).

## 3. On-Demand Routing (`@path` Pointers)

Load exact targets on demand — do **not** read bulky references upfront:
- **Standing Guardrails:** Always active via @.agents/rules/00_repo_engineering_guardrails.md
- **Research & Roadmap:** @config/study_bank/index.json and @config/topic_roadmap/defaults.json, then ONLY the matching shard (`studies_0X.json`, `ep001_ep013.json`, `ep014_ep025.json`).
- **Declarative Configs:** Read via `ChannelConfig` from @config/channel_profile.json, @config/visual_style.json, @config/visual_invariants.json, @config/voice_profile.json, @config/audio_mastering.json, @config/pacing_rules.json.
- **Visual QA & Hardening:** @scripts/audit_visuals.py, @scripts/audit_dom.py, @.agents/skills/visual-qa/SKILL.md, @.agents/skills/bug-to-invariant/SKILL.md.
- **Role Rules:** Writing @.agents/rules/01_writer_hook.md (+ @docs/script_templates_and_act3_examples.md); Storyboard @.agents/rules/02_storyboard_visuals.md; Audio @.agents/rules/03_audio_tts_mastering.md; Packaging @.agents/rules/06_youtube_packager.md; Kaggle/CI @.agents/rules/10_kaggle_ci_render_ops.md; Customization Hygiene @.agents/rules/11_agent_customization_hygiene.md.
- **Binary PASS/FAIL Audits (`@rules:`):** Editorial @.agents/rules/08_critic_audit.md; Compliance @.agents/rules/09_compliance_monetization_gate.md.
- **Contracts & Vault:** @scripts/PIPELINE_SPEC.md, @tests/TEST_CONTRACT.md; archived ops/compliance docs live in `mauserise/story_factory_vault` (`INDEX.md`).

## 4. Non-Negotiable Core Invariants

1. **Zero Hardcoded Constants:** Every resolution, FPS, color, margin, voice parameter, and pacing threshold lives in `config/*.json` and is accessed strictly via `ChannelConfig`.
2. **Zero Binaries in Git:** Never commit `.mp4`, `.wav`, `.png` dumps, TTS weights, or font packs. Track heavy assets as private Kaggle Dataset slugs + SHA-256 hashes in `episodes/epNNN_slug/render_manifest.json`.
3. **Strict Naming:** Lowercase underscore everywhere — `episodes/ep001_slug/`, `episodes/_fixtures/smoke_ep000/`, glob `episodes/ep*`, lowercase `ep001` IDs.
4. **Unified JSON & Validator:** Scripts, timelines, layer beats, visual locks, and 3-variant packaging live in unified JSON validated by `python3 scripts/validate_build.py episodes/ --check`.
5. **Educational Non-Advisory Firewall:** Frame episodes strictly as educational behavioral psychology; never portray an AI financial advisor or recommend individual stocks/ETFs/brokerages.
