# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a **Claude Code plugin** called `closing-the-loop`. It provides skills that capture hard-won knowledge from implementation efforts back into a project's permanent knowledge base (CLAUDE.md, conventions, backlog docs). The plugin ships behavioral specifications (Markdown skill files), not executable code.

## Plugin Structure

- `.claude-plugin/plugin.json` — Plugin metadata (name, version, author)
- `.claude-plugin/marketplace.json` — Marketplace distribution config
- `skills/<name>/SKILL.md` — Skill definitions (the core deliverable of this plugin)
- `hooks/hooks.json` — Hook configurations
- `commands/` — Slash command definitions
- `agents/` — Sub-agent definitions
- `scripts/` — Utility scripts (Python 3 and Bash)
- `evaluations/results.json` — Committed skill evaluation baseline (regenerate after skill changes)
- `docs/plans/` — Implementation plans for future work
- `docs/conventions/` — Project conventions index
- `docs/backlog/` — Maintenance backlog items

## Validation & Evaluation

```bash
./scripts/validate-plugin.sh
```

Validates plugin structure (plugin.json fields, frontmatter, component directories) and runs skill quality evaluation. Run from the repo root.

### Skill Evaluation

```bash
python3 scripts/evaluate-skills.py                        # print results to stdout
python3 scripts/evaluate-skills.py evaluations/results.json  # also write to file
```

Evaluates each skill across 5 categories (frontmatter quality, structural completeness, specificity, completeness, consistency) and produces a 0-10 score per category plus a weighted overall. After modifying a skill, regenerate `evaluations/results.json` and commit it — this file serves as the baseline for CI comparison on PRs.

```bash
python3 scripts/compare-evaluations.py <baseline.json> <current.json>
```

Compares two evaluation result files and outputs a markdown summary. Used by CI to post PR comments showing score changes.

## How Skills Work

Each skill lives in `skills/<name>/SKILL.md`. The SKILL.md file uses YAML frontmatter (`name`, `description`) followed by Markdown that serves as both documentation and behavioral specification for Claude Code. Skills are self-contained — the Markdown IS the implementation.

## Current Skills

- **reflect** — Triggers at the end of implementation efforts to distill learned knowledge into permanent project locations (CLAUDE.md directives, `docs/conventions/`, `docs/backlog/`, code comments). The reflect skill expects target projects to have or create `docs/conventions/` and `docs/backlog/` directory structures.

## Authoring Conventions

- Skill descriptions in YAML frontmatter should be thorough — they are used by Claude Code to determine when to trigger the skill
- Skills should specify concrete output locations (file paths, directory structures) rather than vague guidance
- Mark uncertain knowledge with prefixes: `UNVERIFIED:`, `ASSUMPTION:`, `NEEDS CONFIRMATION:`
- Plugin name in `plugin.json` uses spaces; marketplace name in `marketplace.json` uses kebab-case
- Scripts must use Python 3 stdlib only — no pip dependencies. This keeps CI simple (no install step) and matches the existing pattern in `validate-plugin.sh`
- After modifying any skill, regenerate `evaluations/results.json` and include it in your commit
