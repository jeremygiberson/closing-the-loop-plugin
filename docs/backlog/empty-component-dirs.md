# Backlog: empty-component-dirs

The `commands/` and `agents/` directories exist but contain no `.md` files. The validation script flags these as warnings on every run.

## Options

1. **Remove them** — If no commands or agents are planned, delete the empty directories to clean up validation output.
2. **Populate them** — If commands or agents are planned, create placeholder or initial implementations.
3. **Suppress warnings** — Adjust `validate-plugin.sh` to skip directories not referenced in `plugin.json`. ASSUMPTION: plugin.json may gain `commands` and `agents` path fields in the future, which would make this check more targeted.
