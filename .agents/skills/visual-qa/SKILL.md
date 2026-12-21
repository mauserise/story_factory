---
name: visual-qa
description: Runs the zero-Chromium pre-render visual auditor (scripts/audit_visuals.py) against config/visual_invariants.json and the Layer-2 headless Chromium DOM auditor (scripts/audit_dom.py), executing a minimal prop/layer-only self-healing loop (max 3 iterations) before Kaggle rendering. Don't use for script writing, narration edits, audio/TTS debugging, or turning engine bugs into new invariants (use bug-to-invariant instead).
license: MIT
compatibility: Python 3.12+, Ubuntu 24.04 Linux (Antigravity Remote Agents / GitHub Actions / Kaggle)
metadata:
  owner: story_factory
  stage: pre_render_visual_qa
allowed-tools: Bash Read Edit
---

# Pre-Render Visual QA Self-Healing Skill (`visual-qa`)

Use this skill to catch and repair stage collisions, duplicate `prop_add` entries, missing SVG assets, invalid beat offsets, `arrow_rough` spam, layout-rhythm repeats, retention regressions, and live Chromium DOM defects before dispatching any Kaggle T4 render.

## Hard Guardrails

- **Single Source of Truth:** Read all numeric caps from `@config/visual_invariants.json` via `scripts/audit_visuals.py`. Never hardcode threshold numbers in prompts or ad-hoc checks.
- **Zero Narration / Timing Edits:** When fixing episode violations, modify ONLY visual fields: `prop_ids`, `incremental_layers[*].layer_type` / `prop_id` / `label` / `stamp_id` / `face_overlay` / `target_slot` / `target_pose` / `target_expression`, `layout_template`, `layout_payload`, `speech_notes`, `word_by_word_title`, `character_pose`, `character_expression`, `character_cast`, `character_micro_emotions`, `prop_face_overlays`, `flash_words`, and `column_cards[*].prop_id`. **Never** alter `narration`, scene count, `duration_sec`, `silent_pause_after_sec`, `offset_sec`, or `anchor_word`.
- **Iteration Cap:** Perform at most **3** self-healing fix iterations. If violations remain after iteration 3, stop and report exact remaining diagnostics.
- **Engine Bugs Go Through `/bug-to-invariant`:** If a defect lives in renderer HTML/CSS/SVG/geometry rather than episode data, follow `@.agents/skills/bug-to-invariant/SKILL.md` instead of patching episode JSON.

## 3-Step Self-Healing Loop

### Step 1: Audit (Layer-1 Static + Layer-2 Headless Chromium DOM)
Run the zero-Chromium static visual auditor (add `--strict-v2` to enforce retention invariants as hard errors on legacy presets):
```bash
python3 scripts/audit_visuals.py --episode <path>
python3 scripts/audit_visuals.py --episode <path> --strict-v2
python3 scripts/audit_visuals.py --episode <path> --json
```
On Ubuntu CI / Antigravity Cloud VM / Kaggle (never on 4 GB local Windows laptop), also run the Layer-2 headless Chromium DOM auditor:
```bash
python3 scripts/audit_dom.py --matrix
python3 scripts/audit_dom.py --episode <path> --scenes 1,2,4,5,6,47
```
Exit code `0` with `0 violations` completes the audit — skip to Step 3 verification.

### Step 2: Apply Minimal Visual-Only Fixes (Max 3 Iterations)
Map every `VIS-*` code emitted by `scripts/audit_visuals.py` to its minimal repair:

| Code | Severity | Fix |
| :--- | :--- | :--- |
| `VIS-CONFIG` | Hard | Repair invalid JSON or out-of-range values in `@config/visual_invariants.json` or episode `script.json`. |
| `VIS-DUP-PROP-ADD` | Hard | Remove the duplicated `prop_id` from `scene.prop_ids` so the base plate holds 1 static prop and `prop_add` animates the second prop into `prop_secondary`, or swap `prop_add.prop_id`. |
| `VIS-DROPPED-BASE-PROP` | Hard | Keep at most 1 non-`prop_add` base prop in `scene.prop_ids` whenever `prop_add` is present, or remove the redundant `prop_add`. |
| `VIS-ARROW-OVERUSE` | Hard | Convert redundant `arrow_rough` events in-place (preserving `offset_sec` and `anchor_word`) to `pose_expression_change` or `kinetic_callout` (`<= 3` words) until ratio `<= max_arrow_scene_ratio`. |
| `VIS-PROP-OVERUSE` | Hard | Swap repetitive prop IDs for context-matched SVGs under `assets/svg/props/` until every prop is `<= max_single_prop_ratio`. |
| `VIS-TYPO-CARD-OVERUSE` | Hard | Convert excess `section_card`, `impact_text`, or `rapid_word_flash` scenes to stage or structured Sticky Academy layouts until ratio `<= max_typography_card_ratio`. |
| `VIS-LAYOUT-RHYTHM` | Hard | Diversify consecutive identical `layout_template` runs (using structured Sticky Academy layouts or `multi_character`) so runs stay `<= max_consecutive_same_layout`. |
| `VIS-MISSING-SVG` | Hard | Fix typos in `prop_id`, `stamp_id`, `face_overlay`, `character_pose`, `character_expression`, or `micro_emotions` to match existing files under `assets/svg/`. |
| `VIS-MISSING-STAMP-ID` | Hard | Supply a valid `stamp_id` (`check`, `cross`, `prohibition`, `double_question`, `sweat_drop`, `tear`) on every `layer_type: "stamp"` event. |
| `VIS-INVALID-FACE-TARGET` | Hard | Restrict `prop_face_overlays` keys to `'primary'`, `'secondary'`, or a valid `prop_id` enum entry. |
| `VIS-DUP-MICRO-STAMP` | Hard | Remove the redundant `sweat_drop`/`tear` stamp when the same character `micro_emotion` is already active in the scene (or vice versa). |
| `VIS-SPEECH-NOTE-OFFSET` | Hard | Clamp `speech_notes[*].offset_sec` inside `[0, scene.duration_sec]`. |
| `VIS-WBW-TITLE-OFFSET` | Hard | Clamp `word_by_word_title.start_offset_sec` inside `[0, scene.duration_sec]`. |
| `VIS-LAYOUT-OFFSET` | Hard | Clamp every explicit `offset_sec` inside `layout_payload` (`items`, `left`, `right`, `nodes`, `edges`, `spokes`, `lhs`, `rhs`, `stamps`) to `[0, scene.duration_sec]`. |
| `VIS-SLOT-OVERLAP` | Hard | Fix geometry math in `compute_stage_slots()` / `compute_word_by_word_title_rect()` inside `scripts/render/playwright_stage.py` (never hack overlap in episode JSON). |
| `VIS-SLOT-BOUNDS` | Hard | Fix slot or label bounds math in `scripts/render/playwright_stage.py` so every slot stays strictly inside canvas and subtitle-safe bounds. |
| `VIS-BRACING-PULL-SIDE` | Hard | Ensure `resolve_layout_variant()` keeps `bracing_pull` scenes on a left-character variant (`thumbnail_mirror`, `standard`, or `spotlight_card`). |
| `VIS-RAPID-FLASH-DURATION` | Hard (`sticky_academy_v2` / `--strict-v2`); Advisory (legacy) | Shorten `rapid_word_flash` scenes to `<= max_rapid_word_flash_sec` or switch longer beats to a structured/stage layout. |
| `VIS-RENDERED-HOLD` | Hard (`sticky_academy_v2` / `--strict-v2`); Advisory (legacy) | Add distinct rendered visual beats (`layout_payload` item/node/spoke/column offsets, `prop_add`, `stamp`, `speech_note`, or `pose_expression_change`) so max rendered hold stays `<= max_rendered_hold_sec`. |
| `VIS-DUP-CALLOUT-TEXT` | Hard (`sticky_academy_v2` / `--strict-v2`); Advisory (legacy) | Remove no-op `incremental_layers[0].label == kinetic_callouts[0]` beats and differentiate text across `word_by_word_title`, `speech_notes`, `kinetic_callouts`, and prop labels (`<= max_semantic_overlap_ratio`). |
| `VIS-SPEECH-NOTE-ECHO` | Hard (`sticky_academy_v2` / `--strict-v2`); Advisory (legacy) | Rewrite `speech_note.text` to deliver contrast, reaction, or humor instead of echoing `scene.narration` or `word_by_word_title`. |

Layer-2 `scripts/audit_dom.py` emits `DOM-FONT-LOAD`, `DOM-FONT-FALLBACK`, `DOM-OVERFLOW`, `DOM-OVERLAP`, `DOM-SAFE-ZONE`, `DOM-SURFACE`, `DOM-CONTRAST`, `DOM-HALO-CENTER`, `DOM-RWF-FRAME0`, `DOM-BOBBLE-MOUTH`, and `DOM-BOBBLE-BROWS`. Route any engine-level `DOM-*` failure to `@.agents/skills/bug-to-invariant/SKILL.md`.

Preserve Scene 1 Thumbnail Mirror locks (`thumb_key_prop` and `thumb_color_palette` in `stage_spec`) and keep `kinetic_callouts` `<= 3` words.

### Step 3: Re-Run Audit & Regression Checks Until Green
After each repair pass (up to 3 total iterations), verify exit code `0`:
```bash
python3 scripts/audit_visuals.py --episode <path> \
  && python3 scripts/validate_build.py episodes/ --check \
  && pytest tests/unit/ -q
```
Confirm zero narration or audio-timing fields changed via `git diff <path>/script.json`.
