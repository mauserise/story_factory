# BATCH 6 — FULL UNCOMPRESSED FILES

## File 1/4: `docs/antigravity_cloud_playbook.md`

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
- **Standalone Always-On Files (No Frontmatter Required):** `/AGENTS.md`, `/GEMINI.md`, `/.agents/AGENTS.md`, `/.agents/GEMINI.md`.
- **Global Remote Rules:** `~/.gemini/AGENTS.md`, `~/.gemini/GEMINI.md`, `~/.gemini/config/AGENTS.md`, `~/.gemini/config/GEMINI.md`, `~/.gemini/config/rules/*.md`.
- **Upward Walk Only:** Merges cumulatively from CWD up to `.git` (deduplicated by resolved path); never loads rules below CWD.
- **Exact `snake_case` YAML Triggers** (missing frontmatter or `camelCase` causes silent discard):
  - `trigger: always_on` — inlined every turn (always include `description:` in case demoted under budget pressure).
  - `trigger: model_decision` — injects file path + description upfront; agent loads full body on demand.
  - `trigger: glob` — auto-activates on comma-separated `globs`; **always wrap patterns starting with `*` in double quotes** (`"*.py"`), or YAML parses `*` as an alias anchor.
  - `trigger: manual` — never auto-loaded; injected only via `@rules:` in App/Web (unsupported in Antigravity CLI).
- **Two `@` File Syntaxes:**
  - `@[label](relative/or/~/path.md)` — inlines target Markdown body (stripping frontmatter) BEFORE size checks.
  - `@path/to/file.py` — rewrites to canonical absolute workspace path (`@/workspace/path/to/file.py`) with zero token bloat.

### Hard Size & Token Budgets
| Limit | Threshold | Runtime Behavior |
| :--- | :--- | :--- |
| Per-rule file cap | `24 KB` (`24,000 bytes`) after `@[label](path)` expansion | Hard-truncated on line boundaries; keep every rule `< 16 KB` (ideal `2–10 KB`). |
| Aggregate rules budget | `20,000 tokens` (`defaultRulesBudget`) | Shared across active global + `always_on` rules; over-budget rules demote largest-first to pointers. |
| Single skill read cap | `800 lines` or `45 KiB` (`46,080 bytes`) | On-demand reads cap at 800 lines / 45 KiB per call. |
| Preloaded skill body cap | `24 KB` (`24,000 bytes`) | Truncates from bottom after frontmatter. |
| Shared customization index | `20,000 tokens` | Shared across enabled skills, custom subagents, workflows, and MCP tools (separate from 20k rules budget); over budget, largest items evict first (skills shrink to name-only). |
| Open standard skill target | `name <= 64 chars`, `description <= 1,024 chars`, `body <= 500 lines` | Ensures 1-read loading & cross-tool portability. |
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

### Model-Tier Routing & Quota Pools
- **Separate Quota Pools:** Gemini models and Claude models have independent 5-Hour and Weekly quota bars — switch pools if one runs low.
- **Default Daily Driver — Orchestrator:** Pairs a frontier planner (Gemini 4 Neon Medium/High or Carbon) with a fast executor (Gemini 4 Hydrogen) — faster and lower token cost than running the planner solo.
- **Routine Work:** Gemini 4 Hydrogen (Low/Medium) — lowest quota burn.
- **Subagents & Dynamic Workflows:** Pass `model="flash"` or `model="flash_lite"` for read-only sweeps, linting, and per-file checks.
- **Heavy Architecture / Debugging:** Gemini 4 Neon (High/Extra, up to `512K` context) or Carbon (High) — avoid leaving Neon on High/Extra for routine edits.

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

## File 2/4: `docs/ypp_policy_appeals_mla_guide.md`

```markdown
# YPP Monetization Safety (2026–2027), EU AI Act & Multi-Language Audio Guide

Complete human-operator reference backing `@.agents/rules/09_compliance_monetization_gate.md`.

---

## 1. YouTube Inauthentic Content Policy (July 16, 2026 Framework)

YouTube evaluates monetization eligibility at the **channel level**, inspecting the main theme, most viewed videos, newest videos, top watch-time videos, titles, thumbnails, descriptions, and **About** section. A single templated cluster can suspend monetization across the entire catalog.

| Policy Category (July 16, 2026) | Official Disqualifying Examples | Official Allowed Examples | Faceless 2D Money Psychology Verdict |
| :--- | :--- | :--- | :--- |
| **Generic or Repetitive Content** | Image slideshows, templated storylines, or scrolling text with minimal narrative; AI videos from generic templates giving impression of mass production; characters placed in same situation repeatedly with same outcome. | Same intro/outro with substantially different bulk content; a series following recurring characters across episodes where each video has a distinct storyline, focus, or concept. | **HIGH RISK (Fixable):** Eliminate static slideshow density via Sticky Academy incremental visual layering (`>=40%` visual activity), distinct episode arcs, and modulated Chatterbox prosody. |
| **Unsatisfying or Off-putting Content** | Staged animals-in-peril scenarios; unrelated AI clips stitched together to shock; deceptive realistic fakes of celebrity deaths or natural disasters. | Using AI to visualize a unique character and narrative you invented; using AI to edit scripts or generate a unique background visual. | **LOW RISK (Pass):** Invented 2D characters explaining behavioral economics align directly with allowed examples; avoid shock-bait thumbnails. |
| **AI Personas Related to Sensitive Topics** | AI "doctor" providing medical diagnoses/health advice; AI-generated hosts offering financial guidance, investment tips, or wealth management advice; AI personas giving legal advice. | *No allowed examples listed.* | **CRITICAL BOUNDARY RISK:** Strictly maintain educational behavioral psychology framing; zero credentialed advisor personas, investment tips, or stock picks. |
| **Reused Content (Unchanged)** | Compilations, copied web text read aloud, or third-party clips without substantive original commentary — even with permission. | Edited third-party footage with added storyline and original commentary. | **LOW RISK (Pass):** Original B1 behavioral economics scripts + programmatic 2D visuals pass cleanly; never read third-party articles verbatim. |

### Clean-Pass Engineering Signals & Policy Facts
- **Editorial Ownership:** Distinct narrative arc, explicit point of view, and cited peer-reviewed experiments from `config/study_bank/` so 5 consecutive uploads never feel interchangeable.
- **Visual Mute Test:** Visuals alone explain the concept through Sticky Academy incremental layering and programmatic 4-tier motion (`>= 40%` visual activity).
- **Audio Clarity:** 2-pass `-14 LUFS` EBU R128 mastering (`TP <= -1.5 dBTP`), modulated Chatterbox 500M prosody, zero transition/pop/thud SFX, optional very-low sidechain-ducked BGM only.
- **Channel Identity:** Varied thumbnail compositions across consecutive 5-video grids, transparent research methodology documented in the channel **About** section, and strict educational non-advisory framing.
- **Verified Policy Facts (Dispelling Myths):**
  1. Code-rendered 2D animation receives **zero** tool-based immunity (policies judge finished output regardless of tools).
  2. Original non-cloned TTS is **not** banned by voice fingerprinting (YouTube's Sept 23, 2026 Likeness Detection targets unauthorized clones of real creators).
  3. Official YouTube policy states AI detection/disclosure labels do **not** restrict recommendations or monetization.

---

## 2. AI Disclosure (`AI use`), PerTh Watermarks & EU AI Act Article 50

Mandatory disclosure is governed by **realism and viewer deception risk**, not whether an AI tool touched the file.

| Stack Element | Mandatory `AI use = Yes`? | YouTube Label Placement (Post-May 27, 2026) | Exception Flipping to Mandatory `Yes` |
| :--- | :--- | :--- | :--- |
| Programmatic HTML/SVG/OpenCV 2D Motion | **NO** (deterministic motion graphics / infographics) | None | Compositing photorealistic synthetic footage |
| Chatterbox 500M TTS Narration (Original / Generic Voice) | **NO** (non-music synthetic voice not imitating a real third party) | None required on-player; labels for non-music AI audio may appear only in expanded description | Cloning a real person's voice triggers mandatory `Yes` + violates Likeness & Sensitive-Topic Persona rules |
| AI-Assisted Research, Outlines, Titles, Thumbnails | **NO** (explicitly exempt production assistance) | None | Deceptive photorealistic thumbnails risk misleading-metadata enforcement |

- **Automated Detection Backstop (May 27, 2026):** YouTube classifiers, C2PA Content Credentials, and Google SynthID automatically apply a prominent below-player label (long-form) or on-video overlay (Shorts) if significant photorealistic AI goes undisclosed; repeated omission risks forced labeling or YPP suspension.
- **Resemble PerTh Watermark Preservation:** Embedded by default in MIT-licensed Chatterbox 500M; survives editing, filtering, downsampling, MP3/AAC compression, and 2-pass `-14 LUFS` FFmpeg mastering. YouTube's `verify-ai` does not read PerTh. **NEVER strip PerTh watermarks** (zero YouTube upside, breaks EU AI Act provenance alignment).
- **EU AI Act Article 50 (In Force August 2, 2026):**
  - *Art. 50(2) Provider vs. Deployer:* Machine-readable marking binds AI providers (Resemble AI); leaving PerTh intact satisfies upstream compliance.
  - *Art. 50(4) & Art. 3(60) No Deepfake Trigger:* Non-realistic 2D animation + generic synthetic TTS lacks resemblance to real persons/events -> exempt from deepfake labeling.
  - *Art. 50(4) Human Editorial Control Exemption:* Educational economic/financial public-interest scripts are exempt from text-labeling ONLY when human review and editorial responsibility are maintained -> commit human-reviewed scripts, code commit hash, and named editor approval timestamps to Git (`GATE-10`).

---

## 3. Feb 1, 2027 YPP Thresholds, Risk Hygiene & Appeal Video Playbook

### Verified 2027 YPP Eligibility & Maintenance Rules
- **Tier 1 (Fan Funding & Shopping):** Unchanged — `500` subscribers + `3` public uploads (90d) + (`3,000` watch hours in 365d OR `3M` Shorts views in 90d).
- **Tier 2 (Full Ad & Premium Revenue — New Applicants from Feb 1, 2027):** Doubles to **`1,000` subscribers + `8,000` qualified watch hours (365d) OR `20M` qualified Shorts views (90d)**. Long-form watch hours and Shorts views **never combine**.
  - *Runtime Math:* `8,000 hours = 480,000 watch minutes`. A `10-min` video @ `50%` retention (`5.0 min` AVD) requires `96,000 views/year`; extending to **`12–16 minutes`** (clearing the 8-min mid-roll floor) @ `50%` retention (`6–8 min` AVD) lowers the bar to **`60,000–80,000 views/year`**.
- **2027 Activity Maintenance Trap:** Active status requires ANY 1 of 3: `1,000` watch hours (365d), `1M` Shorts views (90d), or `2` long-form videos / `5` Shorts every 90 days. **CRITICAL WARNING:** Dropping below all three enters a 90-day grace window where restoring active status requires `1,000` watch hours or `1M` Shorts views — **the upload-count option is OMITTED from restoration**.

### Channel Risk Hygiene (Mandatory Safeguards)
1. **Strict AdSense Isolation:** Never link experimental or high-velocity automated test channels to the same AdSense or Google account ecosystem as the flagship Money Psychology channel (suspensions cascade across linked accounts).
2. **NEVER Delete Videos Before an Appeal:** YouTube reviews channels in their current state; deleting non-compliant videos with organic engagement violates Creator Integrity (risking full termination). Prune weak uploads ONLY proactively before any notice, or after an appeal is rejected during the 90-day re-application wait.
3. **Warning Protocol & 2FA:** Pause uploads immediately on any monetization warning; secure the Google account with 2-Step Verification using a **hardware key or Google prompt (NOT SMS)**.

### 5-Part YPP Appeal Video Playbook
- **Windows:** `7 days` to appeal a scheduled suspension (pauses suspension during 14-day review) OR `21 days` after immediate suspension (14-day decision; up to 30 days re-admit; 90-day wait if rejected, no second appeal).
- **Mandatory Format:** **Video only** (zero appeal text in description), **`< 5 minutes`**, uploaded **Unlisted** on the appealed channel, narrated in **real human voice (never TTS)**, displaying the exact channel URL within the first 30 seconds:
  1. **`0:00–0:30` — Identity & Scope:** Real human voice, visible channel URL, name exact cited policy, state educational behavioral-economics mission.
  2. **`0:30–1:45` — Editorial Provenance:** Screen-record script workspace / Git commit history across 3–4 distinct episodes showing cited academic studies, manual B1 edits, and structural differences.
  3. **`1:45–3:15` — Visual & Code Proof:** Open Kaggle notebook / Python HTML/SVG/OpenCV render scripts and 2-pass FFmpeg `-14 LUFS` script; step through a short render next to the live published video.
  4. **`3:15–4:15` — Channel-Wide Originality:** Scroll YouTube Studio Content tab across newest 10 and most-viewed 10 videos showing varied thumbnails, distinct episode questions, and educational disclaimers.
  5. **`4:15–4:45` — Policy Alignment:** Map workflow verbatim to YouTube's allowed examples (*"using AI to visualize a unique character and narrative you invented"* and *"a series following a set of characters across episodes... in which each video has a distinct storyline, focus, or concept"*).

---

## 4. Multi-Language Audio (MLA) & Auto-Dubbing Strategy ($0 Scaling)

| Dimension | YouTube Native Auto-Dubbing (2026 Official) | Custom Multi-Language Audio (MLA) Uploads (2026 Official) |
| :--- | :--- | :--- |
| **Eligibility** | Enabled by default globally ($0; `20` target languages from English, `7` with DeepMind Expressive Speech). | Requires **Advanced features** enabled (Desktop Studio). Avoid Made for Kids (linked to track-processing failures). |
| **Hard Disqualifiers** | Videos `>120 min`; overly fast speech; undetectable source language; music-only audio; **any active Content ID claim** (can stay stuck "Not eligible" for days even after release). | Audio-only file matching exact video duration; zero extra copyrighted content. Must delete existing auto-dub for a language before uploading custom track. |
| **Editorial Control** | Cannot edit mistranslated idioms/behavioral-economics terms; Expressive Speech not guaranteed per video. | Full script, terminology, and pacing control via `$0` **Chatterbox Multilingual** (verify license terms). |
| **Localized Thumbnails** | Supported via Desktop Studio `Languages` tab (long-form). | Supported via Desktop Studio `Languages` tab (long-form). |

### Gated Hybrid Workflow & Rollout Waves
1. **Step 1 (Gate Auto-Dubs):** Enable Auto-Dubbing (`Settings -> Channel -> Advanced settings`) with **`Manually review dubs before publishing = ON`**. Review every transcript (`Content -> Languages -> Review`) before clicking Publish.
2. **Step 2 (Upgrade Top Earners):** After `30–60 days`, audit `YouTube Insights -> Audio track`, delete native auto-dubs on the top `2–3` foreign earners, and replace them with script-verified custom **Chatterbox Multilingual** tracks (`-14 LUFS`) + localized thumbnails.
3. **Rollout Priority Waves:**
   - **Wave 1 (Top ROI, Expressive Speech supported):** `de` (German — DACH), `es` (Spanish — US Hispanic/ES/LATAM), `fr` (French — FR/CH/BE/CA).
   - **Wave 2 (Watch-Hour Scale, Expressive Speech supported):** `pt` (Portuguese — BR/PT).
   - **Wave 3 (High-RPM Custom MLA, No Expressive Speech):** `ja` (Japanese), `ko` (Korean), `nl` (Dutch).
   - **Hold / Conditional:** `hi` (Hindi) — hold until English audience signals are locked (`15–20×` lower CPM than US).
4. **English CTR Protection:** Wait until the first `5–10` English uploads establish niche-aligned Suggested Videos data; NEVER publish a translated title/description without an approved live audio track in that language; use text-free or localized thumbnails per active language; audit 30-day APV (`>25%` drop below English baseline -> unpublish & replace/retire).
```

---

## File 3/4: `docs/script_templates_and_act3_examples.md`

```markdown
# Creative Reference: Hook Templates, 9-Archetype Matrix, DOAC Levers & Act-3 Template

On-demand creative reference supporting `@.agents/rules/01_writer_hook.md`. Keep all copy in plain **CEFR B1 English**, grounded strictly in `@config/study_bank/index.json` -> `studies_01..05.json`, with **zero invented dollar amounts**, **zero assumed viewer salary**, and **calm Anti-Hype framing** (alarmist macro-crisis/fear-of-ruin templates are excluded).

---

## 1. Calm Behavioral-Psychology Hook Templates

1. **Contrarian Money Myth Reframe:**
   > `"Everything you were taught about [common money rule] quietly works against you—not because the math is wrong, but because [named psychological bias or structural shift] flips the outcome."`
2. **Universal Metaphor Drop-In:**
   > `"Meet [simple character]. They have one simple problem: [everyday relatable dilemma]. What happens next explains how [everyday system like checkout fees, credit card minimums, or auto-renewals] actually drains purchasing power."`
3. **Specific Pain-Point & Bounded Payoff:**
   > `"If you feel like [visceral everyday money frustration], you aren't bad at math—your brain is wired for [named behavioral trap]. In the next [X] minutes, we'll break down the mechanism causing it and the simple mental shift that breaks the pattern."`

---

## 2. 9-Archetype Hook Matrix (Pick 1 Primary Per Episode)

| # | Archetype | Exact Formula / Execution Rule | Mandatory Safety Guardrail |
| :--- | :--- | :--- | :--- |
| 1 | **Curiosity Cliffhanger** | Frame the behavioral premise as a high-intrigue unresolved outcome without spoiling the mechanism. | Must preserve curiosity gap until Act 2/3 payoff. |
| 2 | **In Medias Res / Rewind** | Drop directly into peak relatable mistake with concrete time/sensory anchor (`"It is 2:00 AM..."`), zero warmup, then rewind to trace the cause. | Zero assumed viewer salary or invented personal debt amounts. |
| 3 | **Audience Callout + Tough Love** | Identify the exact viewer habit immediately. | Attack the broken habit/mechanic ONLY — NEVER insult the viewer (allow `"Your intros put viewers to sleep — let's fix it"`, BAN `"Your videos suck"`). |
| 4 | **Straight Contract (What/When/Why)** | State exact deliverable, timeframe, and payoff upfront. | **ANTI-FAKE-STAKES:** BAN artificial countdowns or synthetic drama on educational explainers (`"I must explain this in 60 seconds or else"`). |
| 5 | **Raised Stakes + Emotional Override** | Highlight relatable emotional stakes (quiet regret, stress, status discomfort) over raw numbers alone. | Pair strictly with calm Dread-to-Agency; zero alarmist panic or shock-bait. |
| 6 | **Spiky POV / Contrarian Advice** | Open with a counterintuitive claim (`"Wait, what?"`) that breaks mental autopilot. | MUST be backed by verified study proof later (shock without proof = clickbait). |
| 7 | **Unexpected Visual Hook** | Scroll-stopping high-contrast or bizarre visual juxtaposition. | **NO-BETRAYAL (`"Cat in a Wig"`):** Tag `pending_visual_callback: true` and deliver an explicit narrative explanation/callback before resolution. |
| 8 | **Surprising Stat Ego-Trigger** | `[Verified Shocking Stat from study_bank] -> [Binary Ego/Identity Split: Top % vs Bottom %] -> [Counterintuitive Twist] -> [Solution Bridge]`. | Use exact verified study metrics and state replication caveats when present. |
| 9 | **Personal Hypothetical Tension Question** | Ask a specific, personal, assumption-challenging question tied directly to the core payoff. | Generic clichés (`"Have you ever wondered?"`, `"Who can relate?"`) remain STRICTLY BANNED. |

---

## 3. Seven DOAC Levers Reference (Layer Max 1–2 Inside `20–30s` / `50–70 Words`)

1. **Self-Diagnosis Mirror (`0:00–0:05`):** Hyper-specific micro-behavior viewer recognizes instantly; optional brief 4th-wall cue (`"Right now you might be thinking that sounds familiar"`).
2. **Anti-Hype Disarm & Delayed Authority (`0:05–0:12`):** Never open at `0:00` with credentials/bios. Cite verified study authority ONLY after `0:00–0:05` tension and disarm skepticism calmly: `"Nobody is trying to scare you—this is just what the data shows."`
3. **Free Micro-Payoff (Taste-Test Rule):** Deliver ONE complete verifiable mini-insight in 1–2 sentences inside the intro before withholding the remaining core reveals.
4. **Internal Skeptic Clash & Tonal Whiplash (`0:12–0:19`):** Voice the viewer's strongest 1-sentence objection, shatter it immediately, and optionally pivot 2–3s from cold data to human emotion (e.g., 3 AM quiet financial stress).
5. **Dread-to-Agency Pendulum:** Never end an intro on pure doom/guilt/helplessness; pair tension with a clear control lever before Quest 1.
6. **Mid-Sentence Guillotine (Max 1 per intro, `0:20–0:27`):** Cut one high-curiosity sentence immediately before naming the culprit (`"The silent habit quietly draining your account is— [CUT]"`), paired with a `0.3s` visual hard-cut (zero SFX sting). MUST complete that exact cut sentence explicitly later in the episode body.
7. **Optional Data-Driven Mid-Roll CTA (BANNED in `0:00–0:30` / first 60s):** Optional single `5–7s` beat placed strictly AFTER an early major payoff: `[Specific Unsubscribed Stat or Goal] + [Zero-Cost Framing] + [Viewer Benefit: funds deeper research/better visuals]`.

---

## 4. Full Uncompressed Act-3 Script Template (`B1 English`, Zero Dollar Assumptions)

Adapted for `12:00–16:00` episodes (relative Act-3 timestamps; zero banned closing cues; zero Selective Recap):

- **Act-3 Re-Hook (The Assumption Break — ~15s):**
  > `"So now you see the trap. Most people hear that and think, 'Great—next time, I will just be more careful.' But being careful almost never works. And there is a hidden reason why."`

- **Beat 3A — The Hidden Layer Twist (~60s, ~140 words):**
  > `"The problem is not weak willpower. The problem is how modern habits remove the small pause that used to protect you. [Insert 1-sentence structural force—e.g., 'One-click checkout and matching-item prompts make the second purchase feel like finishing a task, not spending extra money.'] Therefore, your brain never rings an alarm bell. Even people who know the name of this bias still fall for it, because the decision happens before logic wakes up."`

- **Beat 3B — Opening Character Callback (~45s, ~105 words):**
  > `"Let us go back to [Character Name from Act 1] standing in front of that exact same choice. Earlier, [he/she] asked one question: 'Do I want this right now?' Look what changes when [he/she] does not fight the feeling with willpower, but changes the frame instead. [Trigger Type D Card #2: Left = Old Frame, Right = New Frame]. Suddenly, the choice is no longer about one small item. It is about the chain of quiet costs that follows it."`

- **Beat 3C — Compressed 45-Second Practical Shift (~45s, ~105 words):**
  > `"You do not need ten rules to break this pattern. You only need one simple pause before you say yes. Next time a purchase feels strangely 'free' or 'needed to match,' stop for ten seconds and ask yourself one quiet question: [Insert 1 concrete B1 mental test—e.g., 'Would I still want this if nobody else ever saw it?' or 'If this money came from my regular budget, would I still trade my hours for it?'] [Trigger Type C single-frame SVG stroke-draw]. That single question forces the hidden cost back into plain sight."`

- **Payoff Closure & Zero-Signal End-Screen Bridge (Final ~30s, ~70 words; End-Screen Card Appears on Final `10–15s`):**
  > `"Once you see the label your mind put on that choice, the spell breaks on its own. [Final 10–15s — End-screen card appears immediately; ZERO closing cue words like 'in conclusion' or 'to recap']. Link: Fixing this one habit stops the leak right at the checkout screen. Curiosity: But there is an even quieter money trap that happens before you ever look at a price tag. Promise: Click this video right here to see why your brain resets your feeling of 'enough' every time life gets better."`
```

---

## File 4/4: `docs/pipeline_architecture_and_bootstrap.md`

```markdown
# Pipeline Architecture, <30-Minute Bootstrap & Anti-Patterns Reference

On-demand engineering reference documenting thin-client compute topology, template repository setup, Top 10 solo AI-agent anti-patterns, and approved `$0` commercial-use licenses.

---

## 1. Thin-Client Compute Topology (`$0–$10/Month` Stack)

A `4 GB RAM` Windows laptop cannot safely run headless Chromium, neural TTS, and video encoding locally (10 concurrent Playwright tabs consume `~1.1 GB RAM` on Linux; even a single headless Chrome instance consumes several hundred MB RAM plus CPU spikes; neural TTS weights + runtime heap exhaust 4 GB RAM).

| Execution Tier | Verified Hardware & Quotas | Cost & Quota Rules | Assigned Workload |
| :--- | :--- | :--- | :--- |
| **Local Control Plane** | 4 GB RAM Windows laptop | `$0/month` | `gh` CLI repo creation, lightweight JSON/MD edits, PR review, `kaggle kernels push` |
| **Cloud Dev & Agent VM** | Google Antigravity Remote Agents (Ubuntu 24.04, 2 vCPU, ~7.8 GiB RAM, ~85 GiB disk) | Cloud-managed via `.agents/environment.json` | Code edits, `validate_build.py`, unit tests, Git/PR automation, `/tmp` synthetic tests |
| **CI & Validation Gate** | GitHub Actions `ubuntu-slim` (1 vCPU) & `ubuntu-latest` (2-core x64) | Public: free unlimited. Private (GitHub Free): `$12/mo` compute (`2,000` `ubuntu-latest` min @ `$0.006/min` OR `6,000` `ubuntu-slim` min @ `$0.002/min`) + `500 MB` artifact storage + `10 GB` cache | Consolidated single-job lint, schema validation, unit tests, 10s smoke render on `smoke_ep000` |
| **Heavy Render Worker** | Kaggle Notebooks T4 x2 (`2× T4 GPU`, 4 vCPU, 29 GB RAM) or CPU (4 vCPU, 30 GB RAM) | `$0/month`; 12-hr max session, 30+ weekly GPU hrs, `20 GB` `/kaggle/working`, `200 GB` private Datasets (max `50` top-level files/dataset) | Headless Playwright capture, Chatterbox 500M / Multilingual TTS + timestamps, OpenCV compositing, FFmpeg EBU R128 mastering & muxing |

---

## 2. `< 30-Minute` Template Repository Pattern

Once all CI gates pass, enable **Template repository** in GitHub Settings, pairing it with idempotent `scripts/bootstrap/init_project.py`, pinned `requirements-render.txt` & `apt-packages.txt`, and frozen `episodes/_fixtures/smoke_ep000/script.json`:

1. **Instantiate Template (Minutes 0–2):** Run `gh repo create <new-channel> --template <owner>/<template-repo> --private --clone` (or attach directly to a Google Antigravity Cloud Project auto-bootstrapped via `.agents/environment.json`).
2. **Parameterize via Bootstrap Script (Minutes 2–8):** Execute `python3 scripts/bootstrap/init_project.py --channel "<Name>" --niche "<slug>" --aspect "16:9"`. Validates inputs against `config/schemas/`, writes fresh `config/*.json`, resets channel thesis in `AGENTS.md`, purges prior `episodes/ep*` while preserving `episodes/_fixtures/smoke_ep000/`, and stamps a fresh Kaggle Dataset slug into manifest templates.
3. **Verify Linux Environment in CI (Minutes 8–18):** Push initial commit to trigger `.github/workflows/ci-gate.yml` (`ubuntu-slim` pure-Python checks + `ubuntu-latest` 10s smoke test with `apt-packages.txt`, `requirements-render.txt`, `playwright install chromium`, deterministic `TTSAdapter` stub).
4. **Validate Kaggle Render Worker (Minutes 18–30):** Link new private Kaggle Dataset holding zipped font packs and Chatterbox weights (`< 50` top-level files), dispatch via `kaggle kernels push` in `--smoke` / `--preview-sec 30` mode, and verify `0:00–0:20` Mute Autoplay + `-14 LUFS` audio + `.srt` soft-subtitle alignment before authoring `ep001`.
5. **Prevent Template Rot:** `.github/workflows/template-verify.yml` runs `init_project.py` inside `/tmp/test_clone` on every engine PR and executes `scripts/validate_build.py` + `pytest tests/unit/` against the generated skeleton.

---

## 3. Top 10 Anti-Patterns in Solo AI-Agent Repositories

| # | Anti-Pattern | Failure Mode | Exact Structural Fix (`story_factory`) |
| :--- | :--- | :--- | :--- |
| 1 | **Hardcoded Magic Numbers** | Agents bake `1920x1080`, `24fps`, or margin offsets into render modules; switching formats silently crops visuals. | Store all geometry (`1920x1080`), FPS (`30`), colors, and pacing limits in `config/*.json`; reject PRs bypassing `ChannelConfig`. |
| 2 | **Unvalidated Script & Config Schemas** | Malformed `script.json` crashes a Kaggle T4 job 15 minutes into rendering. | Validate all configs, sharded banks, and episode JSONs against Draft 2020-12 `config/schemas/*.schema.json` in `scripts/validate_build.py`. |
| 3 | **Monolithic Rule Prompts** | A 1,500-line rules file bloats context, causes missed constraints, and triggers 24 KB truncation. | Enforce compact root `AGENTS.md`, flat `.agents/rules/*.md` `< 16 KB` each with YAML triggers, sharded `config/` data banks `< 16 KB`, and `SKILL.md <= 500 lines`. |
| 4 | **No `--dry-run` or Smoke Mode** | Agents cannot test changes without full renders, causing untested PRs and wasted GPU quota. | Maintain `cli.py --dry-run` (schema + timeline math), `cli.py --smoke` (10s CI render on `smoke_ep000`), and `--preview-sec 30` (Kaggle Mute Test). |
| 5 | **Dirty Trees & Committed Binaries** | Agents commit `.mp4`, `.wav`, or frame dumps; repo balloons and breaks 4 GB Windows checkouts. | Block media binaries in `.gitignore`, enforce clean tree checks in `validate_build.py`/CI, store heavy assets in zipped private Kaggle Datasets. |
| 6 | **Playwright Headless/Headed Binary Drift** | Separate `chrome-headless-shell` and full Chromium binaries cause font/canvas rendering differences. | Always pass `channel="chromium"` (new headless mode) in `scripts/render/playwright_stage.py`. |
| 7 | **Leaking Browsers & Oversubscribed TTS Threads** | `.start()` without cleanup leaks zombie Chromium processes; multi-threaded ONNX TTS on 2-core CPUs drops throughput ~45%. | Always use `with sync_playwright() as p:`, `finally:` context cleanup, browser recycling per scene batch, and `num_threads=1` on CPU sub-workers. |
| 8 | **Cross-OS Visual Regression Baselines** | Windows snapshots fail pixel diffs on Ubuntu Linux CI due to OS-level font rasterization differences. | Generate and compare ALL Playwright visual baselines strictly inside Ubuntu Linux CI or Kaggle containers. |
| 9 | **Vendor-Locked or Unlicensed TTS Voices** | Tight coupling breaks CI fallbacks; cloning real voices violates YouTube Likeness & EU AI Act rules. | Abstract behind `TTSAdapter -> (wav_path, word_timestamps)`; use MIT Chatterbox 500M (generic non-cloned voice, PerTh preserved) & Chatterbox Multilingual in production + deterministic stub in CI. |
| 10 | **Runaway Private-Repo CI Spend** | Parallel pushes, split 15s jobs, and 90-day MP4 artifacts drain GitHub's `$12/mo` compute and `500 MB` storage. | Enable `concurrency: cancel-in-progress: true`, consolidate checks into 1 job, run pure Python on `ubuntu-slim`, set `retention-days: 1`. |

---

## 4. Approved `$0` Commercial-Use Visual Stack & License Audit

| Pipeline Role | Approved `$0` Tool / Library | Verified License & Watermark Status | Banned Tools / License Traps |
| :--- | :--- | :--- | :--- |
| Type A Overlays, Incremental Layers & Type D Cards | Headless Playwright (`channel="chromium"`) + `Rough.js` + `Rough Notation` | MIT (`$0` commercial use, `0` watermark, no attribution required) | Remotion (excluded Node/React footprint), Jitter (`720p` watermark), Lottielab (free watermark/HD cap), Rive (free splash screen), `excalidraw-animate` (unreliable WebM) |
| Type B Subpixel Ken Burns | OpenCV `cv2.warpAffine` (`float32`) + FFmpeg | Open-source Python/FFmpeg (`0.00 px` wobble, `0` watermark) | Stock FFmpeg `zoompan` without upscale (integer-truncation shudder) |
| Type C Kinetic Diagrams | Headless Playwright + SVG `stroke-dashoffset` (`Rough.js` / `Vivus`) | MIT (`0` watermark, zero Cairo/Pango/LaTeX overhead) | Manim CE (excluded extra Cairo/Pango stack), GUI desktop editors (After Effects, Premiere, CapCut, DaVinci Resolve), paid stock templates (Placeit, VideoHive) |
| Thumbnail Polish | Python `Pillow` + `OpenCV` | Open-source (`$0`, automated headless polish) | Manual browser editors (`Pixlr.com`), paid desktop suites |
```

---

**Batch 6 complete (4/4 on-demand playbooks under `docs/`, 0% information loss).** Reply **`Proceed to Batch 7A`** to generate `config/study_bank/index.json` + shards `studies_01.json`, `studies_02.json`, and `studies_03.json` (each strictly `< 16 KB`).
