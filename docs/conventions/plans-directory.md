# Convention: plans-directory

Implementation plans live in `docs/plans/` with descriptive kebab-case filenames (e.g., `skill-evaluation-harness.md`).

## Rationale

Plans capture architectural decisions, scoring rubrics, API designs, and CI workflow details that are useful beyond the immediate implementation. Storing them in the repo (rather than only in Claude's ephemeral plan directory) makes them available for future reference, review, and re-execution.

## Format

Plans should include at minimum:
- **Context** — Why this change is needed
- **Implementation Plan** — Ordered steps with file paths
- **Verification** — How to test the changes
