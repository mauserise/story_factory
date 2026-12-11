# Post-Mortem Video Audit Log (`video-postmortem-audit`)

Append-only forensic ledger for finished rendered `.mp4` videos (`ep06+` long-form 16:9 explainers and companion 35–55s vertical Shorts/Reels).  
**Core Rule:** Never re-edit already-rendered `.mp4` files. Every logged audit drives **closed-loop preventive patches** into `story_factory` (`.agents/rules/`, `.agents/skills/`, `scripts/validate_build.py`, or external render specs) using `.agents/skills/video-postmortem-audit/SKILL.md`.

> **NotebookLM Cross-Episode Synthesis Cadence (`$0`):** Every **3 audited episodes**, upload this file alongside `docs/analytics_log.md` into NotebookLM to detect recurring multi-episode retention, audio, or visual drift patterns and prune redundant rule prose before patching.

---

## Scorecard Summary Table

| Episode ID | Audit Date | Mode (`A`/`B`/`SHORTS`) | Duration | Raw Score | Cap(s) Triggered | Final Score | P0 / P1 / P2 | Verdict | Applied Preventive PR / Commit |
| :--- | :---: | :---: | :---: | :---: | :--- | :---: | :---: | :---: | :--- |
| *(ep06+ pending first `.mp4` audit)* | - | - | - | - | - | - | - | - | - |

---

## P2 Recurrence Tracker (Rule of Two Gate)

> **Governance Rule:** P2 polish defects are logged here and **NOT** patched into `.agents/rules/*` or `scripts/*` until `Recurrence Count >= 2` across distinct episodes.

| Pattern Key | Dimension | Description of Recurring P2 Defect | Episodes Seen | Count | Status (`WATCHING` / `PROMOTED_TO_PATCH`) | Target File / PR |
| :--- | :---: | :--- | :--- | :---: | :---: | :--- |
| *(none logged yet)* | - | - | - | 0 | `WATCHING` | - |

---

## Episode Post-Mortem Entry Template (Copy & Append Below)

```markdown
### `epXX_slug` — `<MODE_A_PRE_UPLOAD | MODE_B_POST_PUBLISH | SHORTS_35_55S>` (`YYYY-MM-DD`)
- **Scorecard:** Raw `XX/100` | Caps: `<None or <=60 (...)>` | **Final: `XX/100`** | Counts: `P0: N | P1: N | P2: N` | **Verdict:** `<PASS | ITERATE_PIPELINE>`
- **Layer A Telemetry:** Duration `MM:SS` | Loudness `-XX.X LUFS` / True Peak `-X.X dBTP` | Dead Air `>0.35s`: `N` | *(Mode B)* 30s Retention `XX%`, AVD `XX%`, Cliffs `>=4%`: `<timestamps or N/A>`
- **Prioritized Flaw Ledger (P0 / P1 / P2):**
  - `FLAW-01` (**P0** | `D#` | `MM:SS–MM:SS`): `<Observed quote + visual>` -> Root Cause: `<target_file>` (`RULE | VALIDATOR_CODE | SKILL | EXTERNAL_RENDER`) -> Patch: `<exact preventive change>`
- **Top 3 Repeatable Wins (`MM:SS`):**
  1. `MM:SS` — `<specific visual/narrative mechanic to repeat>`
- **Top 3 Extractable Vertical Clips (`35–55s` -> `/shorts-repurposer`):**
  1. `MM:SS–MM:SS` (`XXs`) — Hook: `"<rewritten 6–14w hook>"` | Safe Box Risk: `LOW | MEDIUM | HIGH`
- **Applied Preventive Patches (Max 3 Per Episode; Rule-of-Two Checked):**
  1. `<PR # / commit hash>` — `<file(s) patched & verified byte headroom>`
```

---

## Audit Entries

*(Append chronological `ep06+` post-mortem entries below.)*
