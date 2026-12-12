# story_factory — Session Log

> **Protocol:** Cloud Conversations scan `## Top Index` first (`<= 25` lines) before drilling into detailed milestone blocks below. Prepend new entries ONLY after a PR is merged (using real PR numbers and commit SHAs — never invent placeholder PR numbers).

## Top Index
| Date | PR / Ref | One-Line Summary | Anchor |
| :--- | :--- | :--- | :--- |
| 2026-12-12 | PR #34 (`709a754`) | Editorial Paper design tokens, 5-archetype offline Motion v2 generator & v2 validation | [#pr-34-editorial-paper-motion-v2](#pr-34-editorial-paper-motion-v2) |
| 2026-12-12 | PR #33 (`ab8dd95`) | Dual GPU/CPU hardware profiler, lossless stream-copy assembly, v1/v2 adapter & pacing caps | [#pr-33-dual-gpucpu--pacing-caps](#pr-33-dual-gpucpu--pacing-caps) |

---

## Milestone Entries

### PR #34: Editorial Paper Motion v2
- **Date:** 2026-12-12
- **Commit:** `709a754`
- **Scope:** Added `config/motion_tokens.json` (Editorial Paper palette/typography tokens), `scripts/generate_motion_v2.py` (5-archetype offline `1920x1080` SVG motion generator), v2 validation checks in `scripts/validate_build.py`, and updated `.agents/rules/03_visual_director.md` for `ep08+` motion production.
- **Verification:** Passed `py_compile`, JSON validation, rule-size checks (`< 20 KB`), and read-only regression checks on legacy episodes (`ep01`–`ep07` untouched).

### PR #33: Dual GPU/CPU & Pacing Caps
- **Date:** 2026-12-12
- **Commit:** `ab8dd95`
- **Scope:** Added `scripts/hardware_profile.py` (auto-detecting GPU/CPU encoders) and `scripts/scene_schema.py` (`v1`/`v2` manifest adapter), upgraded `scripts/render_episode.py` and `scripts/render_vertical.py` for lossless stream-copy assembly, and enforced strict pacing caps across `01_writer_hook.md`, `02_critic_refiner.md`, and `scripts/validate_build.py`.
- **Verification:** Passed `py_compile`, `$0` CI workflow validation, and read-only legacy episode compatibility checks.
