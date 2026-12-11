# Post-Mortem Video Audit Log (`video-postmortem-audit`)

Append-only forensic ledger for finished rendered `.mp4` videos (`ep06+` long-form 16:9 explainers and companion 35–55s vertical Shorts/Reels).  
**Core Rule:** Never re-edit already-rendered `.mp4` files. Every logged audit drives **closed-loop preventive patches** into `story_factory` (`.agents/rules/`, `.agents/skills/`, `scripts/validate_build.py`, or external render specs) using `.agents/skills/video-postmortem-audit/SKILL.md`.

> **NotebookLM Cross-Episode Synthesis Cadence (`$0`):** Every **3 audited episodes**, upload this file alongside `docs/analytics_log.md` into NotebookLM to detect recurring multi-episode retention, audio, or visual drift patterns and prune redundant rule prose before patching.

---

## Scorecard Summary Table

| Episode ID | Audit Date | Mode (`A`/`B`/`SHORTS`) | Duration | Raw Score | Cap(s) Triggered | Final Score | P0 / P1 / P2 | Verdict | Applied Preventive PR / Commit |
| :--- | :---: | :---: | :---: | :---: | :--- | :---: | :---: | :---: | :--- |
| `ep06_free_shipping_trap` | 2026-12-11 | `MODE_A_PRE_UPLOAD` | ~09:15 | `47/100` | `<=60` (5 P0s: D3/D5/D6/D7) | **`47/100`** | `5 / 6 / 2` | `ITERATE_PIPELINE` | PR #26 (`1d131af`) + `feat/ep06-postmortem-patches` (3 patches) + `PR-D` (`feat/kaggle-audio-render-vertical-engine`) |

---

## P2 Recurrence Tracker (Rule of Two Gate)

> **Governance Rule:** P2 polish defects are logged here and **NOT** patched into `.agents/rules/*` or `scripts/*` until `Recurrence Count >= 2` across distinct episodes.

| Pattern Key | Dimension | Description of Recurring P2 Defect | Episodes Seen | Count | Status (`WATCHING` / `PROMOTED_TO_PATCH`) | Target File / PR |
| :--- | :---: | :--- | :--- | :---: | :---: | :--- |
| `prop_pre_purchase_leak` | D5 | Target item (`FLAW-12`: yellow desk lamp) already visibly sitting on character's desk before the purchase occurs | `ep06_free_shipping_trap` | 1 | `WATCHING` | `04_continuity_auditor.md` *(wait for count >= 2)* |
| `predictable_final_twist` | D4 | Final twist (`FLAW-13`: "free shipping was baked into prices") is too obvious / telegraphed rather than reframing | `ep06_free_shipping_trap` | 1 | `WATCHING` | `01_writer_hook.md` / `02_critic_refiner.md` *(wait for count >= 2)* |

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

### `ep06_free_shipping_trap` — `MODE_A_PRE_UPLOAD` (`2026-12-11`)
- **Scorecard:** Raw `47/100` | Caps: `<=60` (5 P0s across D3, D5, D6, D7) | **Final: `47/100`** | Counts: `P0: 5 | P1: 6 | P2: 2` | **Verdict:** `ITERATE_PIPELINE`
- **Layer A Telemetry:** Duration `~09:15` | Audio Mix: `0%` BGM/SFX bed, multiple unintended dead-air gaps `>0.35s`, dry `00:30` guillotine cut | Static Holds `>=4.0s`: `40+` (including `5s` opener) | *(Mode B: N/A — Pre-Upload Mode A)*
- **Prioritized Flaw Ledger (P0 / P1 / P2):**
  - **Already Covered by PR #26 (`1d131af` — `ep07+` High-Density & Zero-Repetition Gate):**
    - `FLAW-01` (**P0** | `D3` | `02:00–05:10`): Only 2 real studies/cases (2007 MIT candy booth + Amazon France 1-franc bug), below the `>= 4` distinct verified facts/studies minimum -> Root Cause: `.agents/rules/01_writer_hook.md`, `.agents/rules/02_critic_refiner.md`, `.agents/skills/money-facts-bank/SKILL.md` (`RULE` + `SKILL`) -> Status: **Covered in PR #26**.
    - `FLAW-02` (**P0** | `D3` | `00:40–08:30`): Say-It-Once breach — `$32 / $6 / $18 / $50 / $12` cart math replayed 5x across blocks -> Root Cause: `.agents/rules/01_writer_hook.md`, `scripts/validate_build.py` (`RULE` + `VALIDATOR_CODE`) -> Status: **Covered in PR #26** (`validate_ep07_density_and_repetition`).
    - `FLAW-09` (**P1** | `D4` | `02:30–07:30`): Two `>= 120s` flat informational plateaus lacking fresh mechanisms or emotional arc shifts -> Root Cause: `.agents/rules/01_writer_hook.md`, `.agents/rules/02_critic_refiner.md` (`RULE`) -> Status: **Covered in PR #26**.
  - **Patched in This PR (`feat/ep06-postmortem-patches` — Max 3 Preventive `ep07+` Patches):**
    - `FLAW-03` (**P0** | `D6` | `00:05`, `00:30`, `00:42`, `01:05`, `07:55`): Raw adjectival currency and coin literals (`"$18 mug"`, `"$0 banner"`, `"$32 desk lamp"`, `"$0.01"`) caused TTS grammar glitches (`"eighteen dollars mugs"`, `"zero dollars and one cents"`) -> Root Cause: `scripts/validate_build.py` (`VALIDATOR_CODE`) -> **Patch #1 (`ep07+`):** Deterministic TTS adjectival currency (`$X <noun>`) & raw `$0.01` gate requiring TTS-safe phrasing (`18-dollar mug`, `zero-dollar banner`, `one cent`).
    - `FLAW-04` (**P0** | `D7` | `02:15–03:15`, `04:45` / `motion_081.html`): Fictional cast character `"Doctor Grant"` / `"Dr. Grant"` falsely credited with running the 2007 MIT candy experiment (real study: Shampanier, Mazar & Ariely, 2007) AND broken percentage math (`"$32 AVG + 15%-30% = $50"` when `$32 + 15%..30% = $36.80..$41.60`, actual markup `+56%`) -> Root Cause: `.agents/rules/02_critic_refiner.md` + `scripts/validate_build.py` (`RULE` + `VALIDATOR_CODE`) -> **Patch #2 (`ep07+`):** Critic ban on crediting fictional cast as study authors + deterministic `%` arithmetic equation validator across `02_story_final.md` and `motion/*.html`.
    - `FLAW-05` (**P0** | `D5` | Multiple static crowd/background scenes) + `FLAW-08` (**P1** | `D5` | `motion_043.html`, `motion_052.html`, `motion_066.html`): Background humans rendered with non-white/tinted skin tones despite `@CHAR_REF_BG`, AND SVG bar charts suffered title/value-label vertical collisions (`motion_052.html` `69%` colliding with `y=-235` header), missing x-axis labels, and left-to-right bar-order mismatch (`69% | 31%` header vs. `31% | 69%` bars) -> Root Cause: `.agents/rules/03_visual_director.md` + `scripts/validate_build.py` (`RULE` + `VALIDATOR_CODE`) -> **Patch #3 (`ep07+`):** Explicit background crowd `#FFFFFF` skin reinforcement + SVG bar-chart x-axis, `>=16px` gap, and bar-order rule & deterministic `motion/*.html` SVG bar-chart geometry/label validator.
  - **Render & Audio Engine (`PR-D` — `feat/kaggle-audio-render-vertical-engine`):**
    - `FLAW-06` (**P1** | `D5` | `00:00–09:00`): `40+` static holds `>= 4.0s` including a `5s` opener -> Root Cause: External Kaggle/FFmpeg render pacing & ken-burns/cut timing (`EXTERNAL_RENDER`) -> Status: **RESOLVED (`PR-D` — render/audio engine implemented)** via `scripts/render_episode.py` (Ken Burns micro-zoom + automatic `1.0 -> 1.08` mid-scene punch-in on static scenes `>= 3.8s` and `<= 2.4s` beat pacing in `0:00–0:20`).
    - `FLAW-07` (**P1** | `D6` | `00:00–09:15`): `0%` BGM/SFX mix and unintended dead-air gaps `> 0.35s` -> Root Cause: External Kaggle/FFmpeg audio mastering pipeline (`EXTERNAL_RENDER`) -> Status: **RESOLVED (`PR-D` — render/audio engine implemented)** via `scripts/generate_sfx_pack.py` + `scripts/render_episode.py` (hard dead-air trim `> 0.30s`, chapter seam cap `0.45s`, voice-first `0:00–0:20`, ducked `bgm_bed.wav` `-24 dB` to `-28 dB` with `0.3s` twist drops, synced `sfx_tag` bus, and `loudnorm=I=-15:TP=-1.5:LRA=11`).
    - `FLAW-10` (**P1** | `D9` | `09:00–09:15`): Final-15s End-Screen safe-zone clutter / card overlap -> Root Cause: External render outro layout (`EXTERNAL_RENDER`) -> Status: **RESOLVED (`PR-D` — render/audio engine implemented)** via `scripts/render_episode.py` (final-15s upper-center safe-frame scaling/offset clearing YouTube End-Screen card zones) + `scripts/render_vertical.py` (`1080x1920` 3-platform renderer enforcing 2026 Universal Safe Box `x: 65–888, y: 288–1248`).
    - `FLAW-11` (**P1** | `D9`/`D6` | `00:30`): Dry Mid-Sentence Guillotine cut lacking sharp SFX impact hit -> Root Cause: External render SFX trigger pipeline (`EXTERNAL_RENDER`) -> Status: **RESOLVED (`PR-D` — render/audio engine implemented)** via `scripts/generate_sfx_pack.py` (`smash_cut.wav`) + `scripts/render_episode.py` (`0.05s` guillotine hook cut + synced `smash_cut.wav` hit).
  - **Logged P2 Polish Defects (Rule-of-Two — `WATCHING`, Count = 1, Not Patched):**
    - `FLAW-12` (**P2** | `D5` | `00:38–00:50`): Target yellow desk lamp already visibly on Claire's desk before she purchases it -> Logged in P2 Recurrence Tracker (`prop_pre_purchase_leak`, Count 1).
    - `FLAW-13` (**P2** | `D4` | `08:40–09:00`): Predictable/obvious final twist ("free shipping was baked into prices") -> Logged in P2 Recurrence Tracker (`predictable_final_twist`, Count 1).
- **Top 3 Repeatable Wins (`MM:SS`):**
  1. `00:00–00:08` — Direct dollar-loss opener framing (`$288` leak on `$0` shipping) pairs cleanly with crisp `$0` vs. `$288` contrast cards.
  2. `01:30–02:05` — Tactile `"$12 cash vs. random cat mug"` real-world trade test reframes checkout math into visceral loss intuition.
  3. `07:35–08:20` — Concrete 5-second friction systems (True-Price Rule, Real-Needs Bridge List, 1-Cent Test) avoid willpower platitudes.
- **Top 3 Extractable Vertical Clips (`35–55s` -> `/shorts-repurposer`):**
  1. `00:36–01:28` (`52s`, `S013–S027`) — Hook: `"THE $12 CART LOSS"` | Safe Box Risk: `LOW` (`split_stack`)
  2. `02:16–03:04` (`48s`, `S041–S054`) — Hook: `"1-CENT BRAIN FLIP"` | Safe Box Risk: `MEDIUM` (bar chart overlap in `motion_052.html` must stay fixed in `ep07+`)
  3. `07:39–08:31` (`52s`, `S134–S148`) — Hook: `"THE ONE-CENT RULE"` | Safe Box Risk: `LOW` (`center_crop`)
- **Applied Preventive Patches (Max 3 Per Episode; Rule-of-Two Checked):**
  1. **Patch #1 (`FLAW-03`):** `scripts/validate_build.py` (`strict_ep07`) — TTS adjectival currency (`$X <noun>`) & raw `$0.01` gate.
  2. **Patch #2 (`FLAW-04`):** `.agents/rules/02_critic_refiner.md` + `scripts/validate_build.py` (`strict_ep07`) — Real-author attribution rule & deterministic `%` markup/discount arithmetic gate (`02_story_final.md` + `motion/*.html`).
  3. **Patch #3 (`FLAW-05` + `FLAW-08`):** `.agents/rules/03_visual_director.md` + `scripts/validate_build.py` (`strict_ep07`) — Background crowd `#FFFFFF` skin reinforcement + SVG bar-chart x-axis, `>=16px` clearance, and bar-order integrity gate.

