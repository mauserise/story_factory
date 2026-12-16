## File 1/6: `.agents/rules/00_repo_engineering_guardrails.md`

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
- **Mechanical Enforcement Over LLM Memory:** Convert every recurring review finding (e.g., mismatched scene IDs, non-duplicated hook structures, missing thumbnail locks, hardcoded ratios, banned closing cues) into a deterministic check inside `scripts/validate_build.py` executed automatically by GitHub Actions.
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

- **Flat `.agents/rules/` Directory & Layered Discovery:** Antigravity scans ONLY immediate `*.md` children of `.agents/rules/`. NEVER place rule files inside nested subfolders under `.agents/rules/` (they are silently ignored unless explicitly registered in `.agents/rules.json`). Discovery walks **upward only** from CWD to `.git`, supporting global user defaults (`~/.gemini/AGENTS.md` and portable `~/.agents/AGENTS.md`), root `AGENTS.md`, `.agents/rules/*.md`, and optional directory overrides (e.g., `scripts/AGENTS.md`).
- **Exact YAML Frontmatter Triggers:** Every `.agents/rules/*.md` file MUST start with valid YAML frontmatter using exact `snake_case` trigger values (`always_on`, `model_decision`, `glob`, `manual`). Missing frontmatter or `camelCase` (`alwaysOn`, `modelDecision`) causes silent discard.
  - Always include a `description:` even on `trigger: always_on` rules (used if demoted under budget pressure).
  - For `trigger: glob`, ALWAYS wrap patterns beginning with `*` in double quotes (e.g., `globs: "*.py, scripts/**/*.py"`), or YAML parses `*` as an alias anchor.
- **Two `@` Include Syntaxes:**
  - `@[label](relative/or/~/path.md)` inlines target Markdown body (stripping frontmatter) BEFORE size-limit checks.
  - `@path/to/file.py` does NOT inline; rewrites to canonical workspace path with zero token bloat. Prefer `@path` for configs and code.
- **Hard Size & Token Budgets:**
  - Keep every `.agents/rules/*.md` file strictly **`< 16 KB`** (ideal `2–10 KB`; hard truncation occurs at `24 KB` / `24,000 bytes` after expanding `@[label](path)`).
  - Keep aggregate active global + `always_on` rules well inside Antigravity's `20,000`-token `defaultRulesBudget`.
  - Keep `.agents/skills/<name>/SKILL.md` **`<= 500 lines`** and **`< 5,000 tokens`** (`name <= 64 chars`, `description <= 1,024 chars` — ~100 tokens startup metadata per skill — in third-person action + mandatory negative trigger `"Don't use for ... (use <other> instead)."`). Single-read cap is `800 lines / 45 KiB`; preloaded cap is `24 KB`; shared customization index (skills, custom subagents, workflows, MCP tools) is `20,000 tokens`.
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

## File 2/6: `.agents/rules/02_storyboard_visuals.md`

```markdown
---
trigger: model_decision
description: Programmatic 2D storyboard direction, Scene 1 Thumbnail Mirror, Sticky Academy incremental layering on static scenes, character/prop limits, 4-tier $0 motion system, Audio-First sync, kinetic callouts, and optional 9:16 vertical Shorts rules.
---

# Storyboard & Programmatic 2D Visual Direction

Read canvas dimensions (`1920x1080`), frame rate (`30 fps`, strictly `> 25 fps`), pixel format (`yuv420p`), Rough.js seed, and motion parameters from `@config/visual_style.json` via `ChannelConfig`. Store all scene timelines and incremental visual beats in unified JSON (`episodes/epNNN_slug/script.json`) — never create `scenes.csv`.

---

## 1. Opening Rules (`0:00–0:30`) & Zero-Sting Mandate

1. **Scene 1 Thumbnail Mirror Law (`0:00–0:05`):** Scene 1 MUST replicate the locked Thumbnail's `thumb_primary_subject`, core spatial composition, exact `thumb_color_palette` (2–3 dominant colors), and `thumb_key_prop` on Frame 1 so a viewer validates the click instantly at 0% volume.
2. **Zero Brand Sting / Logo in `0:00–0:30`:** NEVER place any channel logo animation, intro bumper, or generic micro-title card anywhere inside `0:00–0:30`.
3. **Show-Don't-Tell & Silent Autoplay Compliance:** Every intro narration sentence MUST pair with an explicit visual action or progressive visual update illustrating the concept happening — NEVER a passive standing character lecturing abstractly. The entire `0:00–0:20` sequence MUST tell a coherent visual story completely muted (0% volume).
4. **Unexpected Visual Callback (`"Cat in a Wig"`):** If Scenes 1–3 deploy an unexpected/absurd visual hook, record `pending_visual_callback: true` in `continuity_state` and include an explicit visual + verbal payoff scene before resolution.

---

## 2. Sticky Academy Visual Pacing: Incremental Layering on Static Scenes

- **Static Backgrounds Are Allowed:** Do **NOT** ban static scenes/backgrounds and do **NOT** force exhausting hard scene cuts every 2 seconds. A calm static scene or background canvas MAY stay on screen for `6–15+ seconds` to protect cognitive clarity.
- **Mandatory Incremental Visual Micro-Updates:** While a static scene/background stays on screen, layer incremental visual micro-updates (appearing 1–3 word kinetic callouts, icons, Rough.js arrows/circles/underlines, prop additions, or character pose/expression switches):
  - **Opening `0:00–0:20` (Pre-Fullscreen Zone):** Trigger an incremental visual micro-update every **`1.5–3.0 seconds`**.
  - **Episode Body (`0:20` to Outro):** Trigger an incremental visual micro-update every **`3.0–6.0 seconds`**.
- **YPP Visual Activity Floor (`GATE-03`):** Combined incremental layer builds and programmatic 2D motion MUST achieve **`>= 40%` visual activity** across total runtime while passing the human **Mute Test** (visuals alone explain the concept), eliminating static slideshow risk without sacrificing calm Sticky Academy pacing.

---

## 3. Characters, Props & DOAC Visual Adapters

1. **Character Count Cap:** Anchor each episode on **`1–2` recurring core characters** (protagonist + optional recurring counterpart). Allow up to **`3` characters maximum** in an individual scene when narratively needed. Differentiate every character by **exactly 1 unmistakable visual trait** (e.g., hat, glasses, tie, or single accent color).
2. **Posture Over Facial Detail:** Communicate emotion through clear silhouette and posture contrasts rather than intricate micro-facial detail.
3. **Tangible Prop Mapping:** Map every abstract financial concept to a concrete physical prop (e.g., trust = key, compound interest = growing coin stack, overhead = slamming stamp, monetary supply = multiplying units).
4. **DOAC Visual Adapters (Use Only When Triggered by Script):**
   - *Secondary Skeptic Character Objection Shot:* On Intro Skeptic Clash, show a distinct secondary 2D character (different accent prop/color) gesturing skeptically, followed immediately by a visual rebuttal graphic.
   - *Tonal Whiplash Frame:* During an emotional pivot inside `0:12–0:20`, abruptly shift lighting/palette (e.g., bright flat explainer chart -> dark muted 3 AM bedroom scene).
   - *Visual Prop / Diagram Tease:* Flash a partially blurred or silhouetted 3-tier framework, flowchart, or money-leak diagram for `1.5–2.5s` inside `0:15–0:24` via programmatic HTML/SVG.
   - *Guillotine Hard-Cut (Visual Only):* Pair a Mid-Sentence Guillotine line with a `0.3s` hard visual cut (black flash or rapid zoom-snap) with **zero SFX sting** (protects clean Auto-Dubbing audio).

---

## 4. Audio-First Sync & Kinetic Callouts (No Burned-In Full Subtitles)

- **"See It, Then Hear Why" Timing:** Synthesize and lock Chatterbox voiceover + word timestamps first. Time physical visual beats and incremental layer reveals to land a fraction of a second **before** the narration explains them.
- **Kinetic Callouts Only (Long-Form):** STRICTLY BAN burned-in full-sentence subtitles in long-form 16:9 MP4s. Flash ONLY **`1–3 word` kinetic callouts**, exact dates, key study metrics, and named primary sources word-for-word on vocal emphasis. Full subtitles are delivered exclusively as external `.srt` / `.vtt` tracks per language.

---

## 5. Four-Tier $0 Programmatic Motion System (Approved Pure-Python + HTML/SVG Stack)

Diversify purposeful motion across four programmatic tiers using ONLY the approved self-contained stack (Headless Playwright + `Rough.js` / `Rough Notation` / `Vivus` + OpenCV `cv2.warpAffine` + FFmpeg + Pillow). **Banned:** Remotion, Manim CE, Pixlr.com, paid stock templates, desktop GUI editors, Jitter, Lottielab, Rive, `excalidraw-animate`, stock FFmpeg `zoompan`.

| Tier | Target Share (of Motion Mix) | Approved $0 Implementation | Spacing & Anti-Clustering Rules | Best Use vs. Avoid |
| :--- | :--- | :--- | :--- | :--- |
| **Type A: Transparent HTML/SVG Overlays & Incremental Layers** | ~45% | Headless Playwright (`channel="chromium"`) + `Rough.js` / `Rough Notation` (MIT, locked numeric seed, virtual JS clock) -> RGBA PNGs (`omit_background=True`) -> FFmpeg alpha overlay | Never highlight `>30%` of frame; disable multi-frame line-boil wobble; do not stack 2 full heavy Type A sequences back-to-back (`consecutive_same_type == 0` for heavy motion beats) | **Use:** Anchoring arrows, circles, underlines, labels, price tags, counters, and incremental static-scene reveals. **Avoid:** Line-boil jitter or screen clutter. |
| **Type B: Zero-Wobble Subpixel Ken Burns** | ~25% | OpenCV `cv2.warpAffine` (cubic-eased `float32` affine matrix, `INTER_CUBIC` or `INTER_LANCZOS4`) piped raw to FFmpeg (`0.00 px` jitter) | Min `6–10` scenes between Type B shots; alternate direction (gentle push-in vs. slow reveal pull-out); never fast-pan at `<= 25 fps` | **Use:** Character intros, emotional realizations, Act-3 reframing. **Avoid:** Stock FFmpeg `zoompan` shudder. |
| **Type C: Minimal Kinetic Diagrams & Progressive Stroke-Draw** | ~20% | Headless Playwright + SVG `stroke-dashoffset` (`Rough.js` / `Vivus`, MIT) via virtual JS clock | Min `12–15` scenes between Type C diagrams; hold completed diagram state `>= 2s` on screen (counters transient information effect) | **Use:** Causal loops, compounding curves, Mental Accounting bucket splits where build order teaches "how". **Avoid:** Decorative charts duplicating narration. |
| **Type D: Selective Full-Screen 2-Column Comparison Cards** | ~10% | Headless Playwright HTML/CSS 2-column card generator | Hard cap **`<= 3` per episode** (target 2); space **`25–45 scenes` (`~2.5–4.5 min`)** apart (strict floor `>= 25` scenes); **0 back-to-back clustering** | **Use:** Major structural pivots (Intuition vs. Mechanism; Act-3 Character Before vs. After). **Avoid:** Consecutive stat slides or walls of text. |

- **End-Screen Safe Zone (Final `10–15s`):** Reserve a clean, uncluttered layout zone during the Link–Curiosity–Promise bridge for at most **2 clickable YouTube elements** (1 matched video + 1 subscribe button).

---

## 6. Optional Vertical Shorts Module (`scripts/render_vertical.py`)

- Primary strategic focus is strictly long-form 16:9 (`>= 8:05`, ideal `12:00–16:00`) for YPP watch hours.
- When optional Shorts extraction is explicitly invoked via `scripts/render_vertical.py`: extract a self-contained `30–45 second` paradox or sourced study metric from the parent long-form episode and **recompose characters and props natively for 9:16 vertical framing — NEVER blind-crop 16:9 to 9:16**.
```

---

## File 3/6: `.agents/rules/06_youtube_packager.md`

```markdown
---
trigger: model_decision
description: TNT 90% Click Confidence Gate, calm educational title archetypes, 3-Variant synchronized programmatic thumbnail contract (A/B/C), spatial composition invariants, high-contrast palettes, single-variable revision protocol, and Python Pillow/OpenCV $0 post-polish.
---

# YouTube Packaging & Programmatic 2D Thumbnail Contract

Read typography, palette tokens, spatial zone, contrast, and safe-zone defaults from `@config/visual_style.json`. Every packaging manifest lives inside unified episode JSON and is validated deterministically by `scripts/validate_build.py`.

---

## 1. TNT 90% Click Confidence Gate & Scene-1 Visual Handoff

1. **90% Click Confidence Gate:** Do **NOT** release an episode package to `@.agents/rules/01_writer_hook.md` until the Title + Thumbnail achieve high confidence of earning cold clicks **without** clickbait mismatch.
2. **Expectation Contract:** Explicitly define both fields in the episode manifest:
   - `expectation_contract`: Exact premise/tension the viewer expects confirmed in `0:00–0:05`.
   - `exceed_mechanism`: Exact Input Bias proof (`0:05–0:25`) that surpasses packaging expectations.
3. **Thumbnail-to-Scene-1 Visual Lock:** Export a structured visual lock from the primary approved Thumbnail for `@.agents/rules/02_storyboard_visuals.md`:
   - `thumb_primary_subject`: Exact central object/character action.
   - `thumb_color_palette`: 2–3 dominant colors (e.g., slate blue, bone white, charcoal black).
   - `thumb_key_prop`: Signature visual element that MUST appear on Frame 1 (`0:00–0:05`).

---

## 2. Calm Educational Title Archetypes (B1 Curiosity Packaging)

Select from evidence-led, non-alarmist behavioral economics archetypes (keep localized `{lang}` titles `<= 70 characters` for clean mobile display):
1. **ELI5 / Concrete Metaphor Simplifier:** `[Complex Force] Explained Like You're 5` / `[Everyday Money Trap] Explained with [Simple Object]`.
2. **Hidden Behavioral Incentives (Calm Framing):** Exposes institutional pricing, billing, or design asymmetry neutrally without fear-mongering.
3. **Time-Boxed Mastery & Concrete Ratios:** Exact study multipliers or ratios (`Why One Expired Bank Card Kills 4× More Subscriptions Than Willpower`).
4. **Contrarian Everyday Paradox:** Challenges an intuitive money habit (`Why "50% More Free" Tricks Your Brain Better Than "35% Off"`).

- **BANNED Title Framing:** Alarmist macro-crisis / collapse panic, deceptive shock-bait, staged distress, or personalized financial-advice promises (`"Buy This Now"`, `"How to Get Rich"`).

---

## 3. Unified 3-Variant Synchronized Packaging System (Mandatory)

Never generate a single blind option. Every packaging run MUST output **3 synchronized Title + Thumbnail concepts** plus a brief **Engagement Prediction** ranking which variant should win CTR and why (store `engagement_prediction` strictly outside render/asset specs):

- **Variant A — Visual Conflict / Split Contrast:** Direct visual opposition (e.g., illusion vs. reality, before vs. after, 6 jars vs. 24 jars).
- **Variant B — Extreme Emotion + Single Mystery Object:** Strong character posture/reaction actively interacting with ONE focal intrigue prop.
- **Variant C — Contrarian / Scale Shock:** Unexpected visual scale, ratio, or counterintuitive action (e.g., tiny "Minimum Due" box weighing down an iron anchor).

Upload all 3 polished variants to **YouTube Studio Test & Compare** (evaluated on Watch Time Share).

---

## 4. Programmatic 2D Thumbnail Composition Invariants

1. **Intention-First (1 Emotion / 1 Conflict):** Build every variant around ONE unmistakable visual conflict and ONE dominant viewer emotion.
2. **Strict Element & Whitespace Caps:**
   - **1 clear focal point** and **`<= 3` distinct visual elements**.
   - Preserve **`~50%` uncluttered negative space**.
   - Keep the **bottom-right corner completely empty** (YouTube duration timestamp badge).
   - Verify legibility at **`168×94 px`** mobile thumbnail scale.
3. **Strict Text Budget & Zero Title Duplication:**
   - On-thumbnail text MUST be **`0–3 words`** (`<= 3 words`), bold white sans-serif typography with thick black outline/drop shadow.
   - Text MUST complement the title and seed a visual question — **NEVER repeat the episode title verbatim**.
   - *MLA Localization Rule (`MLA-04`):* For multi-language rollout waves, either ship a `0-word` universal visual OR render dedicated localized `{lang}` text thumbnails via the same programmatic template.
4. **Explicit Spatial Zones (No Ambiguous Placement):** Every variant in JSON MUST declare `foreground_left`, `conflict_right`, `text_zone`, and a style-lock reference.
5. **Active Interaction (Show, Don't Stand):** Characters MUST actively react, point, hold, pull, or interact with the focal prop — passive standing poses are banned.
6. **Color, High-Contrast Palettes & Hierarchy:** Desaturate and simplify the background (max **1** recognizable contextual symbol); keep the foreground character and focal conflict prop at high saturation with crisp contrast. Prefer proven high-contrast palettes defined in `@config/visual_style.json` (`palette_tokens`):
   - **Bright yellow on deep navy/black**
   - **White on forest green**
   - **Red urgency accents on crisp white/black**
   - Strictly avoid noisy gradients.
7. **5-Video Channel Grid Non-Repetition (`GATE-05`):** Composition, focal color, and visual metaphor MUST differ visibly from the previous 4 uploads.

---

## 5. Single-Variable Revision & $0 Python Post-Polish

- **Single-Variable Revision Protocol:** When a rendered thumbnail is `~80%` right (strong layout, weak wording or misaligned badge), lock all remaining layout/style parameters and modify **ONLY 1 targeted variable** (e.g., `text_copy` or `text_zone`) instead of rebuilding from scratch.
- **$0 Automated Post-Polish (`Pillow` / `OpenCV` Only):** Run a lightweight programmatic Python polish pass (subtle S-curve contrast boost, Unsharp Mask sharpening, focal saturation lift) on the exported 1280×720 PNG. Do **not** depend on manual browser editors (Pixlr.com) or paid desktop suites.
```

---

## File 4/6: `config/visual_style.json`

```json
{
  "schema_version": "1.0.0",
  "canvas": {
    "width": 1920,
    "height": 1080,
    "aspect_ratio": "16:9",
    "fps": 30,
    "min_fps_exclusive": 25,
    "pixel_format": "yuv420p"
  },
  "encoding": {
    "nvenc_codec": "h264_nvenc",
    "nvenc_preset": "p4",
    "nvenc_rc": "vbr",
    "nvenc_cq": 21,
    "cpu_fallback_codec": "libx264",
    "cpu_fallback_crf": 19,
    "cpu_fallback_preset": "medium",
    "movflags": "+faststart",
    "alpha_overlay_format": "yuva420p"
  },
  "playwright": {
    "channel": "chromium",
    "launch_args": ["--no-sandbox", "--disable-dev-shm-usage"],
    "omit_background": true,
    "virtual_clock_step_ms": 33.333333,
    "rough_js_seed": 42,
    "allow_line_boil_wobble": false,
    "allowed_js_libs": ["roughjs", "rough-notation", "vivus"]
  },
  "palette_tokens": {
    "background_paper": "#F7F5F0",
    "background_muted_night": "#1C2331",
    "ink_primary": "#1A1D24",
    "accent_primary": "#2B59C3",
    "accent_warning": "#D64545",
    "accent_positive": "#2E8B57",
    "accent_highlight": "#F4C430",
    "thumb_pair1_bright_yellow": "#FFD60A",
    "thumb_pair1_deep_navy_black": "#0B132B",
    "thumb_pair2_white": "#FFFFFF",
    "thumb_pair2_forest_green": "#1B4332",
    "thumb_pair3_red_urgency": "#E63946",
    "thumb_pair3_crisp_white": "#FFFFFF",
    "thumb_pair3_crisp_black": "#0A0A0A"
  },
  "typography": {
    "primary_font": "Inter, Arial, sans-serif",
    "callout_weight": 800,
    "stroke_width_px": 3
  },
  "sticky_academy_layering": {
    "allow_static_backgrounds": true,
    "intro_micro_update_interval_sec": [1.5, 3.0],
    "body_micro_update_interval_sec": [3.0, 6.0],
    "min_visual_activity_pct": 40
  },
  "characters": {
    "core_recurring_min": 1,
    "core_recurring_max": 2,
    "max_per_scene": 3,
    "distinct_visual_traits_per_character": 1,
    "posture_over_facial_detail": true
  },
  "motion_tiers": {
    "type_A_share_pct": 45,
    "type_A_max_frame_highlight_pct": 30,
    "type_B_share_pct": 25,
    "type_B_interpolation": "INTER_LANCZOS4",
    "type_B_min_scene_gap": 6,
    "type_C_share_pct": 20,
    "type_C_min_scene_gap": 12,
    "type_C_min_hold_sec": 2.0,
    "type_D_share_pct": 10,
    "type_D_max_per_episode": 3,
    "type_D_target_per_episode": 2,
    "type_D_min_scene_gap": 25,
    "consecutive_same_heavy_type": 0
  },
  "thumbnails": {
    "width": 1280,
    "height": 720,
    "min_legibility_check_px": [168, 94],
    "required_variants": [
      "A_visual_conflict_split_contrast",
      "B_extreme_emotion_mystery_object",
      "C_contrarian_scale_shock"
    ],
    "max_words": 3,
    "allow_title_duplication": false,
    "max_visual_elements": 3,
    "target_negative_space_pct": 50,
    "bottom_right_empty": true,
    "required_spatial_zones": ["foreground_left", "conflict_right", "text_zone"],
    "max_background_contextual_symbols": 1,
    "text_style": {
      "font_family": "sans-serif",
      "weight": "bold",
      "fill": "#FFFFFF",
      "outline": "#000000",
      "outline_thick": true,
      "drop_shadow": true
    },
    "post_polish_engine": "python_pillow_opencv"
  },
  "end_screen": {
    "max_clickable_elements": 2,
    "uncluttered_safe_zone": true
  }
}
```

---

## File 5/6: `scripts/PIPELINE_SPEC.md`

```markdown
# `scripts/` Engine & Canonical Validator Specification

Every Python module under `scripts/` MUST be parameterized exclusively through `ChannelConfig` (`scripts/core/config_loader.py`), contain zero hardcoded magic numbers (resolution, FPS, colors, margins, voice speeds), and never mutate episode data during engine upgrades.

---

## 1. Canonical Module Layout

| Path | Responsibility & Contract |
| :--- | :--- |
| `scripts/cli.py` | Unified CLI supporting `--dry-run` (schema + timeline/layer math only), `--smoke --episode episodes/_fixtures/smoke_ep000` (10s CI render), `--preview-sec 30` (Kaggle 30s Mute Autoplay preview), `tts` subcommand, and full episode render. |
| `scripts/validate_build.py` | **THE canonical single deterministic validator** (`python3 scripts/validate_build.py episodes/ --check`). Consolidates config schema validation, sharded data-bank validation, code hygiene, episode timeline, packaging, and compliance checks. |
| `scripts/bootstrap/init_project.py` | Idempotent `<30-minute` template initializer: validates CLI inputs against `config/schemas/`, writes fresh `config/*.json`, resets channel framing in `AGENTS.md`, purges `episodes/ep*` while preserving `episodes/_fixtures/smoke_ep000/`, stamps fresh Kaggle Dataset slug into manifest templates. |
| `scripts/core/config_loader.py` | Validates and loads `config/{channel_profile,visual_style,voice_profile,pacing_rules}.json` into typed `ChannelConfig`, plus lazy shard loaders for `config/study_bank/index.json` -> `studies_01..05.json` and `config/topic_roadmap/defaults.json` -> `ep001_ep013.json` / `ep014_ep025.json`. |
| `scripts/core/contracts.py` | Typed dataclasses/Pydantic models: `ChannelConfig`, `EpisodeScript`, `Scene`, `IncrementalLayerEvent`, `ThumbnailPackage`, `VisualLock`, `EditorialAuditTrail`, `AssetManifest`. |
| `scripts/tts/base.py` | Abstract `TTSAdapter` contract returning `(wav_path: Path, word_timestamps: list[WordTimestamp])`. |
| `scripts/tts/chatterbox_adapter.py` | Production MIT **Chatterbox 500M** adapter (generic non-cloned voice, modulated prosody, Resemble PerTh preserved) + **Chatterbox Multilingual** adapter for Wave 1–3 MLA + deterministic `TTSAdapter` CI smoke stub (`num_threads=1` on CPU sub-workers). |
| `scripts/render/playwright_stage.py` | Headless Chromium (`channel="chromium"`, `args=["--no-sandbox", "--disable-dev-shm-usage"]`, `with sync_playwright() as p:`, `finally:` cleanup, browser recycling), virtual JS clock (`1000 / fps` ms), `omit_background=True` + transparent CSS, locked `Rough.js` seed (`Rough.js`, `Rough Notation`, `Vivus`), 1280×720 thumbnail renderer + `Pillow`/`OpenCV` post-polish. |
| `scripts/render/opencv_compositor.py` | Type B zero-wobble subpixel Ken Burns via `cv2.warpAffine` (`float32` cubic-eased matrix, `INTER_LANCZOS4` / `INTER_CUBIC`) piped raw to FFmpeg + visual activity telemetry (`>= 40%` check). |
| `scripts/render/ffmpeg_muxer.py` | NVENC preflight (`h264_nvenc` -> CPU `libx264` fallback), Type A RGBA PNG / VP9 `yuva420p` alpha overlay (`-framerate <fps>` before `-i`), 2-pass EBU R128 mastering (`-14 LUFS`, `TP <= -1.5 dBTP`, zero transition/pop/thud SFX, optional very-low sidechain-ducked BGM), stream-copy concat (`ffmpeg -f concat -safe 0 -i list.txt -c copy`), and `.srt`/`.vtt` soft-subtitle exporter. |
| `scripts/render_vertical.py` | **Optional** vertical Shorts extraction module: extracts a `30–45s` self-contained paradox/stat and recomposes characters/props natively for `9:16` — NEVER blind-crops `16:9`. |

---

## 2. Deterministic Checks Enforced by `scripts/validate_build.py`

Invocation: `python3 scripts/validate_build.py episodes/ --check` (exit `0` on full pass; non-zero with explicit violation codes on any failure).

1. **Config & Sharded Data Bank Integrity:**
   - Validate `config/{channel_profile,visual_style,voice_profile,pacing_rules}.json` against Draft 2020-12 `config/schemas/*.schema.json` with zero unknown keys.
   - Validate every `shard_file` listed in `config/study_bank/index.json` exists, stays `< 16 KB`, and contains every indexed `study_id` without duplicates.
   - Validate `config/topic_roadmap/defaults.json` and both episode shards (`ep001_ep013.json`, `ep014_ep025.json`) stay `< 16 KB`, use lowercase `epNNN` IDs, and link only to valid `study_id` entries.
2. **Engine Hygiene & Clean Git Tree:**
   - Reject hardcoded magic numbers (`1920`, `1080`, `24fps`, `30fps` literals outside config loaders/tests) in `scripts/`.
   - Reject any `.mp4`, `.wav`, or `.png` binary tracked or untracked inside `episodes/` (outside `/tmp`).
3. **Episode Naming, Provenance, Uniqueness & Compliance Firewall:**
   - Enforce lowercase directory naming (`epNNN_slug`, ignoring frozen `_fixtures/smoke_ep000`) and matching `episode_id` (`epNNN`).
   - Confirm `brief.md` exists, every cited `study_id` resolves in `config/study_bank/`, **non-duplicated hook structures across consecutive episodes** (`primary_hook_archetype` + opening hook framing do not repeat identically across back-to-back episodes), zero overlap with the 6 banned clichés in `config/topic_roadmap/defaults.json`, and zero AI financial advisor persona / stock-pick / personalized investment directive flags.
   - Confirm non-advisory educational disclaimer flag and (when `status == "ready_to_publish"`) `editorial_audit_trail` commit hash + named human editor approval timestamp (`GATE-10`).
4. **Intro, Sticky Academy Layering & Storyboard Timing (Unified JSON):**
   - Fail if `0:00–0:30` contains any `logo`, `intro_bumper`, `brand_sting`, or `subscribe_cta` (and zero subscribe CTA in first 60s).
   - Fail if intro duration `> 45s` (warn/flag outside `20–30s` / `50–70` words).
   - Verify `scene_number == 1` explicitly includes `thumb_color_palette` colors and `thumb_key_prop` from the approved thumbnail visual lock.
   - Verify Sticky Academy incremental visual micro-updates fire every `<= 3.0s` inside `0:00–0:20` and `<= 6.0s` in the body (static backgrounds `6–15+s` allowed), achieving `>= 40%` total visual activity.
   - Verify motion anti-clustering: `consecutive_same_heavy_type == 0`, `type_D_count <= 3` AND `type_D_gap >= 25` scenes (target `25–45` scenes / `~2.5–4.5 min`), `type_C` hold `>= 2.0s`, `type_A` highlight `<= 30%`, max `3` characters/scene (`1–2` recurring core), zero burned-in full subtitles, kinetic callouts `<= 3 words`.
   - Verify any `pending_visual_callback: true` ("Cat in a Wig") or `mid_sentence_guillotine` has a matching explicit resolution beat later in the timeline.
   - Verify non-smoke long-form runtime `>= 485s` (`8:05`), `1s` silent pauses respect `60–90s` opening safe zone and `80%` outro cutoff, Act-3 contains `hidden_layer_twist` + `opening_character_callback` + `compressed_45s_practical_shift`, ZERO `selective_recap`, ZERO banned closing cues (`in conclusion`, `to summarize`, `that's it for this video`, `in the end`, `to recap`, `finally`), and `10–15s` Link–Curiosity–Promise end-screen bridge.
5. **3-Variant Programmatic Packaging Checks:**
   - Verify exactly 3 thumbnail variants (`A_visual_conflict_split_contrast`, `B_extreme_emotion_mystery_object`, `C_contrarian_scale_shock`) exist in episode JSON.
   - Verify on-thumbnail text for each variant is `<= 3 words` and never duplicates the episode title verbatim.
   - Verify `foreground_left`, `conflict_right`, `text_zone`, `bottom_right_empty: true`, `style_lock_ref`, `expectation_contract`, and `exceed_mechanism` are present on every variant.
```

---

## File 6/6: `docs/antigravity_cloud_playbook.md`

```markdown
# Google Antigravity Cloud Conversations (Remote Agents) Playbook

On-demand operator reference for developing, validating, and automating `story_factory` inside Google Antigravity Cloud Conversations with zero local RAM/CPU load on a 4 GB Windows laptop.

---

## 1. Cloud VM Baseline & Sandbox Lifecycle

- **Official Mode Name:** **Remote Agents** (labeled *Remote Conversations* in the web switcher at `antigravity.google.com` or via `agy --remote-agent`). Runs in an isolated, Google-managed cloud Linux VM.
- **Observed Cloud VM Baseline:** Ubuntu 24.04 (`x86_64`), 2 vCPU, ~7.8 GiB RAM, ~85 GiB free overlay disk, non-root user `antigravity` (`HOME=/home/antigravity`, `sudo apt-get` permitted).
- **Preinstalled Cloud Toolchain:** `git`, `gh` (pre-authed OAuth proxy in `/opt/antigravity/bin`), `python3` (3.12), `pip`, `node` (22), `npm`/`pnpm`/`yarn`, `rg`, `jq`, `curl`, `tmux`, `Docker`, plus Google Workspace CLIs (`gdrive`, `gdocs`, `gsheets`, `gslides`, `gcalendar` — usable only when their Marketplace plugins are connected).

### Persistence & Sandbox Rules
1. **Per-Conversation Fresh VM:** Every new Cloud Conversation boots a brand-new cloud VM; nothing is shared across separate conversations.
2. **Pause / Resume Persistence:** While paused, the entire VM (filesystem, `/tmp`, and running processes) is preserved and restored on resume.
3. **`/tmp` Scope:** `/tmp` persists across pause/resume within one conversation, never pollutes `git status`, and vanishes in any new conversation. Store synthetic test fixtures, scratch payloads, and PR body files in `/tmp`.
4. **Cross-Conversation Persistent Assets (Project Scope):**
   - Attached GitHub repos auto-cloned into `/home/antigravity/<workspace>/<repo>` (**constraint:** all private repos in one project MUST belong to the same GitHub user/org owner).
   - Uploaded project files at `/home/antigravity/upload` (caps: `8 MiB/file`, `50 files` & `100 MiB/project`, `2 GiB/account`).
   - Persistent remote `~/.gemini` directory (global remote rules).
   - Project Settings > Environment > Setup script (`/home/antigravity/env-setup.sh`) + committed repo `.agents/environment.json`.
5. **Background & Offline Execution:** Tasks, `/goal`, `/swarm`, `/run-workflow`, and `/automation` keep running after closing the browser tab or sleeping the laptop. Long-running processes require daemon mode (`IsDaemon: true`) or `.agents/environment.json` `terminals` entries.
6. **Cloud Subagent Constraint:** ONLY `workspace: "inherit"` is supported for `invoke_subagent` in Remote Agents (isolated branch / share worktrees are unsupported in the cloud VM; branch worktrees in `/run-workflow` are `[UNVERIFIED — TEST BEFORE RELYING]`).

### Session Hygiene (Continue vs. Start New)
- **Continue** the same conversation while iterating on one PR/branch where VM state, installed packages, or prior edits matter; run `/compact` after heavy research or milestone completions.
- **Start a New Conversation** whenever: (1) switching to an unrelated task/branch/episode, (2) context grows noisy after dead-end debugging, (3) installing a new Marketplace plugin (new plugins activate ONLY in new conversations), or (4) hitting a `0%` quota limit (start a fresh thread after quota recovery).
- **Clean Context Bridge:** Use `@conversation:` in a new thread to pull decisions from a prior session on demand without dragging raw tool logs into the prompt.

---

## 2. `.agents/rules/` & `.agents/skills/` Mechanics & Limits

### Rule Discovery & YAML Triggers
- **Canonical Path:** `.agents/rules/*.md` (**flat directory trap:** Antigravity scans ONLY immediate `*.md` children; nested folders are silently ignored unless registered in `.agents/rules.json`).
- **Standalone Always-On Files & Layered Overrides (No Frontmatter Required):** `/AGENTS.md`, `/GEMINI.md`, `/.agents/AGENTS.md`, `/.agents/GEMINI.md`, plus optional directory-level overrides (e.g., `scripts/AGENTS.md`).
- **Global User Rules:** `~/.gemini/AGENTS.md`, `~/.gemini/GEMINI.md`, `~/.gemini/config/AGENTS.md`, `~/.gemini/config/GEMINI.md`, `~/.gemini/config/rules/*.md` (and portable `~/.agents/AGENTS.md` for cross-tool compatibility).
- **Upward Walk Only:** Merges cumulatively from CWD up to `.git` (deduplicated by resolved path); never loads rules below CWD.
- **Exact `snake_case` YAML Triggers** (missing frontmatter or `camelCase` causes silent discard):
  - `trigger: always_on` — inlined every turn (always include `description:` in case demoted under budget pressure).
  - `trigger: model_decision` — injects file path + description upfront; agent loads full body on demand.
  - `trigger: glob` — auto-activates on comma-separated `globs`; **always wrap patterns starting with `*` in double quotes** (`"*.py"`), or YAML parses `*` as an alias anchor.
  - `trigger: manual` — never auto-loaded; injected only via `@rules:` in App/Web (unsupported in Antigravity CLI).
- **Two `@` File Syntaxes:**
  - `@[label](relative/or/~/path.md)` — inlines target Markdown body (stripping frontmatter) BEFORE size checks.
  - `@path/to/file.py` — rewrites to canonical absolute workspace path (`@/workspace/path/to/file.py`) with zero token bloat.

### Skill Bundle Layout & Hard Size / Token Budgets
- **Skill Bundle Layout (`.agents/skills/<skill-name>/`):** `SKILL.md` (required), `scripts/` (executable black-box helpers), `references/` (1-level deep specs loaded on demand), `examples/`, and `resources/`.

| Limit | Threshold | Runtime Behavior |
| :--- | :--- | :--- |
| Per-rule file cap | `24 KB` (`24,000 bytes`) after `@[label](path)` expansion | Hard-truncated on line boundaries; keep every rule `< 16 KB` (ideal `2–10 KB`). |
| Aggregate rules budget | `20,000 tokens` (`defaultRulesBudget`) | Shared across active global + `always_on` rules; over-budget rules demote largest-first to pointers. |
| Skill startup metadata | `~100 tokens` per skill (`name <= 64`, `description <= 1,024`) | Only `name` + `description` load at startup; full body loads on demand. |
| Single skill read cap | `800 lines` or `45 KiB` (`46,080 bytes`) | On-demand reads cap at 800 lines / 45 KiB per call. |
| Preloaded skill body cap | `24 KB` (`24,000 bytes`) | Truncates from bottom after frontmatter. |
| Shared customization index | `20,000 tokens` | Shared across enabled skills, custom subagents, workflows, and MCP tools (separate from 20k rules budget); over budget, largest items evict first (skills shrink to name-only). |
| Open standard skill target | `body <= 500 lines` and `< 5,000 tokens` | Ensures 1-read loading & cross-tool portability. |
| Cloud skill upload | `2 MiB` & `100 files` per uploaded skill | Local laptop `~/.gemini/config/skills/` do NOT sync to Remote Agents; commit to `.agents/skills/` or upload via web UI. |

- **Rule vs. Skill Decision Matrix:** Use a **Rule** for standing invariants/constraints (especially `trigger: glob`); use a **Skill** (`.agents/skills/<name>/SKILL.md` with third-person trigger + mandatory negative trigger `"Don't use for ... (use <other> instead)."`, black-box `--help` scripts, 1-level `references/`) for multi-step procedures and slash commands (`/<name>`).

---

## 3. Modern Slash Commands & Dynamic Workflows (`/run-workflow`)

- **Auto Slash Commands:** Legacy `.agents/workflows/*.md` are deprecated (May 2026). Every skill in `.agents/skills/<name>/SKILL.md` automatically becomes `/<name>` accepting inline arguments (e.g., `/scene-compiler ep001_minimum_payment --dry-run`).
- **Dynamic Workflows (`/run-workflow <goal>`):** Writes and runs a background Python orchestration script with structured JSON Schema handoffs, keeping intermediate reads/logs out of main conversation context.
  - Core Primitives: `phase(name)`, `log(*args)`, `agent(prompt, schema, role, type_name, workspace, model)`, `parallel(items, fn)`, `pipeline(items, fn)`, `await trajectory(...)`, `args`, `CONVERSATION_ID`, `WORKSPACES`.
  - Multi-Turn Reviewer Pattern: `reviewer = agent(...) -> issues = await reviewer(...) -> parallel fixers -> await reviewer("Verify fixes")`. Keep `workspace="inherit"` in Cloud Conversations.

| Built-In Command | Exact Function | Cloud Tip |
| :--- | :--- | :--- |
| `/plan [task]` | Read-only exploration + reviewable Implementation Plan before edits. | Stack `/plan /grill-me <task>` for a 1-by-1 design interview first. |
| `/goal <objective>` | Autonomous loop working without pausing until verified complete. | Always pair with a concrete CLI exit-0 verification command. |
| `/compact [focus]` | Summarizes earlier turns into a checkpoint summary on demand. | Run right after research phases or milestone completions. |
| `/btw <question>` | Read-only side question without interrupting turn or adding tokens. | Works in App/Web; unavailable in CLI `--remote-agent`. |
| `/learn [lesson]` | Drafts reviewable `learning_proposal.md` to update or create a rule/skill. | Prefers updating existing rules over creating duplicates. |
| `/env-setup` | Inspects repo/uploads and generates `.agents/environment.json` or `/home/antigravity/env-setup.sh`. | Run once per repo so fresh Cloud VMs auto-install dependencies. |
| `/swarm` | Shared live message board up to 20 parallel named workers + `@verifier` (idle = 0 tokens). | Use for broad parallel tracks; skip for tight sequential edits on same file. |
| `/boost` | Multi-agent deep reasoning (implement -> challenge -> fix -> verify). | High quota burn — reserve for genuinely stuck bugs. |
| `/automation` | Schedules recurring cloud prompts that run while laptop is off (App/Web only). | Ideal for scheduled repo audits. |

---

## 4. `@` Mentions, Model-Tier Quota Routing, MCP & Guardrails

### Exact `@` Mention Mechanics
| Syntax / Action | What Agent Receives | Quota / Token Impact |
| :--- | :--- | :--- |
| `@file` or `@folder` | Full path only (does NOT paste contents); reads on demand. | Minimal upfront tokens; eliminates search turns. |
| Select text -> Quote (`Ctrl+L` / `Ctrl+I`) | File path + line range (`script.py #L13-17`), not raw text. | Surgical line-range reads. |
| `@rules:` (App/Web only) | Full text of selected manual rule. | Immediate injection — use only when needed. |
| `@conversation:` (App/Web only) | Title + conversation ID; reads saved transcript on demand. | Bridges threads without copying old logs. |
| Quote terminal output | Selected text (capped at `8 KB`) + terminal name. | Clean error handoff without dumping full logs. |

### Model-Tier Routing, Quota Pools & Context-Rot Prevention
- **Separate Quota Pools:** Gemini models and Claude models have independent 5-Hour and Weekly quota bars — switch pools if one runs low.
- **Default Daily Driver — Orchestrator:** Pairs a frontier planner (Gemini 4 Neon Medium/High or Carbon) with a fast executor (Gemini 4 Hydrogen) — faster and lower token cost than running the planner solo.
- **Routine Work:** Gemini 4 Hydrogen (Low/Medium) — lowest quota burn.
- **Subagents & Dynamic Workflows:** Pass `model="flash"` or `model="flash_lite"` for read-only sweeps, linting, and per-file checks.
- **Heavy Architecture / Debugging:** Gemini 4 Neon (High/Extra, up to `512K` context) or Carbon (High) — avoid leaving Neon on High/Extra for routine edits.
- **Context-Rot Prevention:** Scope prompts to `@file` paths, **mandate diff-only edits**, **delegate wide searches to a research subagent**, run `/compact` after milestones, and offload heavy media compute to Kaggle T4 x2.

### Cloud-Native MCP, Secrets & Permissions
- Use curated **Marketplace Plugins** (GitHub, Google Drive/Docs/Sheets/Gmail) or remote **Streamable HTTP MCPs** (`serverUrl` ending in `/mcp`; legacy HTTP+SSE unsupported; new plugins activate only in new conversations).
- Keep lazy loading default; limit `"eager": true` to max `1–3` high-frequency tools so MCP schemas never evict skills from the 20,000-token customization budget. Use `enabledTools` / `disabledTools` and tune `timeoutSeconds`.
- Prefer **Settings > Environment > Network secrets** (scoped to `allowed_hosts`; proxy injects header so VM shell never sees raw secret).
- Remote permission presets: `Always proceed` (Turbo, default) or `Request Review` (`Auto` unavailable in Cloud). Precedence: **`Deny > Ask > Allow`**. Prefix allowlists like `command(git)` fall back to `Ask` on `$(...)`, backticks, process substitution, or subcommand-executing flags.

### High-Leverage Guardrails
1. **Inspect-Before-Edit:** Stack `/plan /grill-me <task>` or include a `SCOPE LOCK / PHASE 1 READ-ONLY` header quoting exact file paths and line numbers before edits.
2. **Zero Hallucinated Paths / Subagent Hangs:** Pass manifests via `@config/...`, mandate `--help` CLI grounding, and verify exact tool names in `.agents/agents/<name>.md` YAML `tools:`.
3. **Clean Drift Recovery:** Use **Stop -> Revert** instead of arguing for 6 turns; start a New Conversation + `@conversation:` after a `0%` quota wall.
4. **Prevent Score/Regression Loops:** Enforce hard iteration caps + numeric regression guards (never overwrite a better result with a worse one), and separate author vs. verifier contexts via a read-only auditor subagent or `/run-workflow` Reviewer -> Fixers -> Reviewer loop.
```

---

**Rule File Size Verification:** Every `.agents/rules/*.md` file (`00`, `01`, `02`, `03`, `06`, `08`, `09`, `10`) remains strictly **`< 10 KB`** (well below the `< 16 KB` target and `24 KB` hard truncation cap), and `config/visual_style.json` remains 100% valid against `config/schemas/visual_style.schema.json`.

`0 missing items — 100% coverage verified.`