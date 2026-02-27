# Skill Evaluation Test Harness

## Context

The closing-the-loop plugin ships behavioral specifications as markdown skill files. Currently, only structural validation exists (plugin.json fields, frontmatter presence). There's no way to measure or track the *quality* of skills over time. The goal is a deterministic, static-analysis evaluation framework that scores skill quality, persists results for monitoring, and surfaces regressions in PR comments.

## Implementation Plan

### 1. `scripts/evaluate-skills.py` (new)

Core evaluation engine. Discovers all `skills/*/SKILL.md` files, extracts metrics, applies scoring rubric, outputs JSON.

**Metrics per skill (5 categories):**

| Category (weight) | Metrics |
|---|---|
| Frontmatter (20%) | description word count, has trigger conditions, has purpose/benefit |
| Structure (20%) | heading counts by level, max depth, total words/lines, has intro text |
| Specificity (25%) | file path mentions, code block count, bullet points, numbered lists |
| Completeness (25%) | has when-to-use section, has boundaries/negatives, has output locations, has examples, has step-by-step |
| Consistency (10%) | name matches directory, mentions uncertainty markers |

Each category scores 0–10. Overall = weighted average rounded to 1 decimal.

**Scoring rubric:**

- **Frontmatter**: Base from description word count (0 words→0, 1-20→3, 21-50→5, 51-100→7, >100→10), -2 if missing trigger conditions, -2 if missing purpose/benefit. Clamped 0–10.
- **Structure**: Base from total sections (0→0, 1-3→3, 4-6→5, 7-10→7, 11-15→9, >15→10), +1 if heading depth ≥3, -2 if <200 words, -1 if <500 words, -1 if no intro. Clamped 0–10.
- **Specificity**: Base from file path count (0→0, 1-2→3, 3-4→5, 5-6→7, 7-9→9, ≥10→10), +1 if ≥1 code block, +1 if ≥10 bullet points. Clamped 0–10.
- **Completeness**: 2 points each for: when-to-use section, boundaries/negatives, output locations, examples, step-by-step. Max 10.
- **Consistency**: 5 points for name matching directory, 5 points for mentioning uncertainty markers. Max 10.

**Overall** = (frontmatter × 0.20) + (structure × 0.20) + (specificity × 0.25) + (completeness × 0.25) + (consistency × 0.10)

**Output schema:**
```json
{
  "version": "1",
  "generated_at": "ISO timestamp",
  "commit": "git hash",
  "plugin_version": "from plugin.json",
  "skills": {
    "skill-name": {
      "metrics": {
        "frontmatter": {
          "description_word_count": 137,
          "has_trigger_conditions": true,
          "has_purpose_benefit": true
        },
        "structure": {
          "h1_count": 1,
          "h2_count": 7,
          "h3_count": 9,
          "max_heading_depth": 3,
          "total_sections": 16,
          "total_words": 1618,
          "total_lines": 252,
          "has_intro_text": true
        },
        "specificity": {
          "file_path_count": 7,
          "code_block_count": 1,
          "bullet_point_count": 44,
          "numbered_list_count": 10,
          "bold_emphasis_count": 26
        },
        "completeness": {
          "has_when_to_use": true,
          "has_boundaries_negatives": true,
          "has_output_locations": true,
          "has_examples": true,
          "has_step_by_step_process": true
        },
        "consistency": {
          "mentions_uncertainty_markers": true,
          "name_matches_directory": true
        }
      },
      "scores": {
        "frontmatter": 10,
        "structure": 10,
        "specificity": 10,
        "completeness": 10,
        "consistency": 10
      },
      "overall": 10.0
    }
  },
  "summary": {
    "skills_evaluated": 1,
    "average_score": 10.0
  }
}
```

No external dependencies — Python 3 stdlib only.

**Usage:** `python3 scripts/evaluate-skills.py [output_file]`

**Key implementation notes:**
- Frontmatter parsing: manual (no PyYAML dependency), handle single-line and multiline `description:` values
- File path detection: strip fenced code blocks first, then regex for backtick-enclosed paths containing `/`
- "When to use" detection: heading text matching "When to Run/Use/Trigger" (case-insensitive)
- "Boundaries/negatives": headings or bold text containing "not", "NOT", "boundaries", "limitations"
- Output locations: pattern `**Output**:` plus "write to", "output to", "place in"
- Uncertainty markers: literal strings `UNVERIFIED:`, `ASSUMPTION:`, `NEEDS CONFIRMATION:`

### 2. `evaluations/results.json` (new, generated)

Committed baseline produced by running `python3 scripts/evaluate-skills.py evaluations/results.json`. Serves as the comparison target for PRs.

### 3. `scripts/compare-evaluations.py` (new)

Takes two result JSON files (baseline + current), outputs markdown comparison to stdout.

- Per-skill, per-category score comparison with delta indicators
- Handles new skills, removed skills, and unchanged scores
- Exits 0 if no regressions, 1 if any score decreased

**Usage:** `python3 scripts/compare-evaluations.py <baseline.json> <current.json>`

**PR comment format:**
```markdown
## Skill Evaluation Results

| Skill | Category | Baseline | Current | Delta |
|-------|----------|----------|---------|-------|
| reflect | Frontmatter | 10 | 10 | — |
| reflect | Structure | 10 | 10 | — |
| reflect | Specificity | 10 | 9 | :small_red_triangle_down: -1 |
| reflect | Completeness | 10 | 10 | — |
| reflect | Consistency | 10 | 10 | — |
| reflect | **Overall** | **10.0** | **9.8** | :small_red_triangle_down: **-0.2** |

### Summary
- Skills evaluated: 1
- Average overall score: 9.8 (baseline: 10.0)
- Regressions: 1
```

If no changes: simplified table showing current scores only.

### 4. `scripts/validate-plugin.sh` (update)

Add section after hooks validation that runs the evaluation script and displays per-skill overall scores. Evaluation failure is a **warning** (non-blocking), not an error.

### 5. `.github/workflows/validate.yml` (update)

```yaml
name: Validate Plugin

on:
  pull_request:
    branches: [main]

permissions:
  contents: read
  pull-requests: write

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Validate plugin structure
        run: ./scripts/validate-plugin.sh

      - name: Run skill evaluation
        run: python3 scripts/evaluate-skills.py /tmp/pr-results.json

      - name: Get baseline results from main
        run: |
          git fetch origin main --depth=1
          git show origin/main:evaluations/results.json > /tmp/baseline-results.json 2>/dev/null || echo '{}' > /tmp/baseline-results.json

      - name: Compare evaluations
        id: compare
        run: |
          set +e
          comparison=$(python3 scripts/compare-evaluations.py /tmp/baseline-results.json /tmp/pr-results.json)
          exit_code=$?
          set -e
          echo "$comparison" > /tmp/eval-comment.md
          if [ $exit_code -ne 0 ]; then
            echo "has_regressions=true" >> "$GITHUB_OUTPUT"
          else
            echo "has_regressions=false" >> "$GITHUB_OUTPUT"
          fi

      - name: Post PR comment
        uses: actions/github-script@v7
        with:
          script: |
            const fs = require('fs');
            const body = fs.readFileSync('/tmp/eval-comment.md', 'utf8');
            const marker = '<!-- skill-eval-results -->';
            const fullBody = marker + '\n' + body;
            const comments = await github.rest.issues.listComments({
              owner: context.repo.owner,
              repo: context.repo.repo,
              issue_number: context.issue.number,
            });
            const existing = comments.data.find(c => c.body.startsWith(marker));
            if (existing) {
              await github.rest.issues.updateComment({
                owner: context.repo.owner, repo: context.repo.repo,
                comment_id: existing.id, body: fullBody,
              });
            } else {
              await github.rest.issues.createComment({
                owner: context.repo.owner, repo: context.repo.repo,
                issue_number: context.issue.number, body: fullBody,
              });
            }

      - name: Check for regressions
        if: steps.compare.outputs.has_regressions == 'true'
        run: |
          echo "::warning::Skill evaluation scores have regressed compared to main. See PR comment for details."
          # Uncomment to make regressions block the PR:
          # exit 1
```

Key design decisions:
- **Bootstrapping**: `git show` falls back to `{}` when no baseline exists yet
- **Idempotent comments**: HTML marker `<!-- skill-eval-results -->` ensures comment is updated, not duplicated
- **Non-blocking regressions**: Warning annotation only; commented `exit 1` for future gating
- **`permissions: pull-requests: write`**: Required for posting comments

## Implementation Order

1. `scripts/evaluate-skills.py`
2. `evaluations/results.json` (generate + commit)
3. `scripts/compare-evaluations.py`
4. `scripts/validate-plugin.sh` (update)
5. `.github/workflows/validate.yml` (update)

## Verification

1. Run `python3 scripts/evaluate-skills.py` — confirm JSON output with expected scores for reflect skill
2. Run `python3 scripts/evaluate-skills.py evaluations/results.json` — confirm file written
3. Copy results, tweak a score, run `python3 scripts/compare-evaluations.py` on both — confirm markdown table with deltas
4. Run `./scripts/validate-plugin.sh` — confirm evaluation section appears in output
5. Review workflow YAML for correct step dependencies and fallback handling

## Files Modified/Created

- `scripts/evaluate-skills.py` — **new**
- `scripts/compare-evaluations.py` — **new**
- `evaluations/results.json` — **new** (generated)
- `scripts/validate-plugin.sh` — **update** (add evaluation section)
- `.github/workflows/validate.yml` — **update** (add eval + compare + comment steps)
