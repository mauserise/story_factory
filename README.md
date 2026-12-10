# story_factory

Automated production pipeline for **~9–10 minute 16:9 2D stick-figure Money Psychology explainers** (Google Flow standalone `16:9` scenes + offline `1920x1080` SVG `motion/*.html` + deterministic QA gates).

## 8-Step Production Pipeline
Executed strictly in order via `.agent/rules/00_orchestrator.md` (and reusable workflow `.agent/workflows/new-episode.md`):

| Step | Stage | Primary Rule / Skill | Output(s) |
| :---: | :--- | :--- | :--- |
| 1 | Frame (Clarify First) | `00_orchestrator.md` | 3–5 clarifying answers |
| 2 | Strategy & Outlier Gate | `00_channel_strategy_filter.md` (+ `00b_outlier_remix_protocol.md`) | `episodes/<ep>/01_brief.md` |
| 3 | Packager Stage 1 (Lock) | `06_youtube_packager.md` | `episodes/<ep>/00_packaging_lock.json` |
| 4 | Writer (~9 min / 1,250–1,450w) | `01_writer_hook.md` | `episodes/<ep>/02_story_draft.md` |
| 5 | Critic & Refiner (`>=90` + Interest Gate) | `02_critic_refiner.md` | `episodes/<ep>/critique.json`, `02_story_final.md` |
| 6 | Visual Director & Audio Spec | `03_visual_director.md` | `03_story_bible.json`, `04_scenes.csv`, `motion/*.html` |
| 7 | Validation & Pre-Render QA | `scripts/validate_build.py`, `scripts/build_flow_batch.py`, `04_continuity_auditor.md` | `05_scene_prompts.md`, `flow_batch_scenes.txt` |
| 8 | Packager Stage 2 (Upload & Thumbs) | `06_youtube_packager.md` + `.agent/skills/thumbnail-prompt-architect/SKILL.md` | `youtube_upload_pack.md`, `06_thumbnail_prompt.md` |

## Key CLI Commands

```bash
# 1. Validate episode & compile standalone 16:9 prompts (05_scene_prompts.md)
python3 scripts/validate_build.py episodes/<ep>

# 2. Build Google Flow standalone batch file (flow_batch_scenes.txt, excluding Grid 00*)
python3 scripts/build_flow_batch.py episodes/<ep>

# 3. Final Stage 2 strict validation (requires 06_thumbnail_prompt.md & checks flow_batch body parity)
python3 scripts/validate_build.py episodes/<ep> --strict-thumbnails

# 4. Read-only validation (zero file mutations to 04_scenes.csv or 05_scene_prompts.md)
python3 scripts/validate_build.py episodes/<ep> --check --strict-thumbnails

# 5. $0 Competitor Outlier Scanner (requires yt-dlp)
python3 scripts/outlier_scanner.py --channels config/competitor_channels.txt --output outliers_report.json

# 6. Optional Pre-Publish QA, Repurposing & Post-Publish Retention Helpers (zero-dependency)
python3 scripts/hookscore.py --hook 'Why does a $5,000 raise disappear in 90 days?'
python3 scripts/title_lint.py --title 'Why a $5,000 Raise Vanishes in 90 Days' --thumb 'ZERO LEFT'
python3 scripts/shorts_clipper.py path/to/transcript.srt --min 35 --max 55 --top 5
python3 scripts/retention_audit.py path/to/retention.csv --duration 540 --transcript path/to/transcript.srt
```

## `ep06+` Hard-Locked Cast, `@CHAR_REF_BG` & Pure White Skin Invariant
- **9 Active Locked Characters (`config/character_cast.json`):** `Sam` (`@CHAR_REF`), `Claire` (`@CHAR_REF_CLAIRE`), `Victor` (`@CHAR_REF_VICTOR`), `Ben` (`@CHAR_REF_BEN`), `Hannah` (`@CHAR_REF_HANNAH`), `Leo` (`@CHAR_REF_LEO`), `Clara` (`@CHAR_REF_CLARA`), `Doctor Grant` (`@CHAR_REF_GRANT`, alias `@CHAR_REF_DOCTOR_GRANT`), and `Dealer` (`@CHAR_REF_DEALER`).
- **Retired / Legacy Only:** `Marcus` (`@CHAR_REF_MARCUS`) is restricted to `ep01`–`ep05` and disallowed in `ep06+`.
- **Naming Caution:** Avoid pairing `Claire` and `Clara` in the same episode unless strictly needed.
- **Mandatory `@CHAR_REF_BG`:** Every `ep06+` static scene depicting any unnamed/background human MUST attach `@CHAR_REF_BG` (omitted on pure zero-human prop scenes).
- **Pure White Skin Invariant:** ALL human characters (named cast and unnamed humans) MUST have **pure white round heads and pure white skin** (no realistic, tan, peach, beige, or brown skin tones); female = small minimalist nose, male = zero nose.
- **Ready-to-Paste Reference Sheets:** See `docs/character_reference_sheets.md` (100% synced with `config/character_cast.json`).

## Repository Layout
- `.agent/rules/` — Modular production rules (`00_orchestrator.md` always-on; step-specific rules loaded on demand).
- `.agent/skills/` — On-demand specialist skills (`thumbnail-prompt-architect`, `shorts-repurposer`).
- `.agent/workflows/` — Reusable slash workflows (`new-episode.md`).
- `config/` — Locked cast schema (`character_cast.json`), competitor channel list (`competitor_channels.txt`), and 21-formula hook library (`hooks.json`).
- `docs/` — Packaging playbook, swipe file, analytics log, and character reference sheets.
- `scripts/` — Deterministic validator (`validate_build.py`), Google Flow batch compiler (`build_flow_batch.py`), `$0` outlier scanner (`outlier_scanner.py`), and zero-dependency QA/repurposing tools (`hookscore.py`, `title_lint.py`, `shorts_clipper.py`, `retention_audit.py`, `deadair.py`).
- `episodes/` — Completed episode deliverables (`ep01_*`–`ep05_*`).