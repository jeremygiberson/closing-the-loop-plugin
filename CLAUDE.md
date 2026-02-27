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
- `scripts/` — Utility scripts

## Validation

```bash
./scripts/validate-plugin.sh
```

This checks for the existence of `.claude-plugin/plugin.json`. Run from the repo root.

## How Skills Work

Each skill lives in `skills/<name>/SKILL.md`. The SKILL.md file uses YAML frontmatter (`name`, `description`) followed by Markdown that serves as both documentation and behavioral specification for Claude Code. Skills are self-contained — the Markdown IS the implementation.

## Current Skills

- **reflect** — Triggers at the end of implementation efforts to distill learned knowledge into permanent project locations (CLAUDE.md directives, `docs/conventions/`, `docs/backlog/`, code comments). The reflect skill expects target projects to have or create `docs/conventions/` and `docs/backlog/` directory structures.

## Authoring Conventions

- Skill descriptions in YAML frontmatter should be thorough — they are used by Claude Code to determine when to trigger the skill
- Skills should specify concrete output locations (file paths, directory structures) rather than vague guidance
- Mark uncertain knowledge with prefixes: `UNVERIFIED:`, `ASSUMPTION:`, `NEEDS CONFIRMATION:`
- Plugin name in `plugin.json` uses spaces; marketplace name in `marketplace.json` uses kebab-case
