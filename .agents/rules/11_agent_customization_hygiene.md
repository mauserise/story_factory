---
trigger: glob
globs: "AGENTS.md, .agents/**/*"
description: Antigravity rule, skill, frontmatter, token-budget, and cloud subagent hygiene guardrails for editing AGENTS.md or .agents/ customizations.
---

# Antigravity Rule, Skill & Cloud Subagent Hygiene

## 1. Flat `.agents/rules/` Directory & Layered Discovery

- Antigravity scans ONLY immediate `*.md` children of `.agents/rules/`. NEVER place rule files inside nested subfolders under `.agents/rules/` (they are silently ignored unless explicitly registered in `.agents/rules.json`).
- Discovery walks **upward only** from CWD to `.git`, supporting global user defaults (`~/.gemini/AGENTS.md` and portable `~/.agents/AGENTS.md`), root `AGENTS.md`, `.agents/rules/*.md`, and optional directory overrides (e.g., `scripts/AGENTS.md`).

## 2. Exact YAML Frontmatter Triggers

- Every `.agents/rules/*.md` file MUST start with valid YAML frontmatter using exact `snake_case` trigger values (`always_on`, `model_decision`, `glob`, `manual`). Missing frontmatter or `camelCase` (`alwaysOn`, `modelDecision`) causes silent discard.
- Always include a `description:` even on `trigger: always_on` rules (used if demoted under budget pressure).
- For `trigger: glob`, ALWAYS wrap patterns beginning with `*` in double quotes (e.g., `globs: "*.py, scripts/**/*.py"`), or YAML parses `*` as an alias anchor.

## 3. `@` Include Syntaxes

- `@[label](relative/or/~/path.md)` inlines target Markdown body (stripping frontmatter) BEFORE size-limit checks.
- `@path/to/file.py` does NOT inline; rewrites to canonical workspace path with zero token bloat. Prefer `@path` for configs and code.

## 4. Hard Size & Token Budgets

- Keep every `.agents/rules/*.md` file strictly **`< 16 KB`** (target **`< 12 KB`**, ideal `2–10 KB`; hard truncation occurs at `24 KB` / `24,000 bytes` after expanding `@[label](path)`).
- Keep always-on context (`AGENTS.md` + all `trigger: always_on` rules) **`<= 8,000 B`** combined (hard regression cap `<= 8,500 B` in unit tests).
- Keep `.agents/skills/<name>/SKILL.md` **`<= 500 lines`** and **`< 5,000 tokens`** (`name <= 64 chars`, `description <= 1,024 chars` in third-person action + mandatory negative trigger `"Don't use for ... (use <other> instead)."`). Single-read cap is `800 lines / 45 KiB`; preloaded cap is `24 KB`; shared customization index is `20,000 tokens`.
- Use the 6 portable skill frontmatter fields (`name`, `description`, `license`, `compatibility`, `metadata`, `allowed-tools`), invoke bundled scripts as black boxes (`python3 scripts/tool.py --help`), and keep `references/` 1 level deep with 1-line load triggers.
- Never duplicate the same invariant across multiple rules; use `/learn` to update existing rules instead of creating duplicates.

## 5. Cloud Subagent & Anti-Hallucination Guardrails

- In Remote Agents, ONLY `workspace: "inherit"` is supported for `invoke_subagent` (isolated branch/share worktrees are unsupported in the cloud VM).
- Verify exact tool names in custom `.agents/agents/<name>.md` YAML `tools:` (misspelled tool names hang subagents).
- Mandate Inspect-Before-Edit (quote exact file paths and line numbers before modifying code), `--help` grounding for CLI flags, hard iteration caps + numeric regression guards, and separate author vs. verifier contexts for audits.
