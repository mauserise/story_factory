---
name: visual-qa
description: Runs the zero-Chromium pre-render visual auditor (scripts/audit_visuals.py) against config/visual_invariants.json and executes a minimal prop/layer-only self-healing loop (max 3 iterations) before Kaggle rendering. Don't use for script writing, narration edits, or audio/TTS debugging.
license: MIT
compatibility: Python 3.12+, Ubuntu 24.04 Linux (Antigravity Remote Agents / GitHub Actions / Kaggle)
metadata:
  owner: story_factory
  stage: pre_render_visual_qa
allowed-tools: Bash Read Edit
---

# Pre-Render Visual QA Self-Healing Skill (`visual-qa`)

Use this skill to catch and repair stage collisions, duplicate `prop_add` entries, missing SVG assets, `arrow_rough` spam, and single-prop overuse before dispatching any Kaggle T4 render.

## Hard Guardrails

- **Single Source of Truth:** Read all numeric caps from `@config/visual_invariants.json` via `scripts/audit_visuals.py`. Never hardcode threshold numbers in prompts or ad-hoc checks.
- **Zero Narration / Timing Edits:** When fixing violations, modify ONLY visual fields (`prop_ids`, `incremental_layers[*].layer_type` / `prop_id` / `label`, `layout_template`, `character_pose`, `character_expression`, `column_cards[*].prop_id`). **Never** alter `narration`, scene count, `duration_sec`, `silent_pause_after_sec`, `offset_sec`, or `anchor_word`.
- **Iteration Cap:** Perform at most **3** self-healing fix iterations. If violations remain after iteration 3, stop and report the exact remaining diagnostics.

## 3-Step Self-Healing Loop

### Step 1: Audit (Black-Box CLI)
Run the zero-Chromium auditor on the target episode directory or `script.json`:
```bash
python3 scripts/audit_visuals.py --episode <path>
```
Optional machine-readable output:
```bash
python3 scripts/audit_visuals.py --episode <path> --json
```
Exit code `0` with `0 violations` completes the audit — skip to Step 3 verification.

### Step 2: Apply Minimal Prop/Layer-Only Fixes (Max 3 Iterations)
Map each reported violation code to its minimal non-editorial repair:

| Code | Fix |
| :--- | :--- |
| `VIS-DUP-PROP-ADD` | Remove the duplicated `prop_id` from `scene.prop_ids` so the base plate holds 1 static prop and `prop_add` animates the second prop into `prop_secondary`, or swap `prop_add.prop_id` to a distinct complementary prop. |
| `VIS-DROPPED-BASE-PROP` | Keep at most 1 non-`prop_add` base prop in `scene.prop_ids` whenever the scene also contains a `prop_add` event (since `prop_add` occupies `prop_secondary`), or remove the redundant `prop_add` if both base props should stay static. |
| `VIS-ARROW-OVERUSE` | Convert redundant `arrow_rough` events in-place (preserving `offset_sec` and `anchor_word`) to `pose_expression_change` (with valid `target_pose`, `target_expression`) or `kinetic_callout` (with `<= 3` word label) until ratio `<= max_arrow_scene_ratio`. |
| `VIS-PROP-OVERUSE` | Swap repetitive prop IDs (e.g., `price_tag`) for context-matched SVGs in `assets/svg/props/` (such as `product_can`, `store_shelf`, `shopping_cart`, `sign_board`) until every prop is `<= max_single_prop_ratio`. |
| `VIS-MISSING-SVG` | Fix typos in `prop_id` / `character_pose` / `character_expression` to match existing files under `assets/svg/`, or add a valid SVG + schema enum entry if a new prop is genuinely required. |
| `VIS-SLOT-OVERLAP` / `VIS-SLOT-BOUNDS` | Fix geometry math in `compute_stage_slots()` inside `scripts/render/playwright_stage.py` (never hack around overlap in episode JSON). |
| `VIS-BRACING-PULL-SIDE` | Ensure `resolve_layout_variant()` keeps `bracing_pull` scenes on a left-character variant (`thumbnail_mirror`, `standard`, or `spotlight_card`). |

Preserve Scene 1 Thumbnail Mirror locks (`thumb_key_prop` and `thumb_color_palette` in `stage_spec`) and keep `kinetic_callouts` `<= 3` words.

### Step 3: Re-Run Audit & Regression Checks Until Green
After each repair pass (up to 3 total iterations), verify exit code `0`:
```bash
python3 scripts/audit_visuals.py --episode <path> \
  && python3 scripts/validate_build.py episodes/ --check \
  && pytest tests/unit/ -q
```
Confirm no narration or audio-timing fields changed via `git diff <path>/script.json`.
