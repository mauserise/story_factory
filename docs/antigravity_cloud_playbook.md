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
