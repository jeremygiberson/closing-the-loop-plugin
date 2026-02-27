#!/usr/bin/env python3
"""Compare two skill evaluation result files and produce markdown summary.

Usage: python3 scripts/compare-evaluations.py <baseline.json> <current.json>

Exits 0 if no regressions, 1 if any score decreased.
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

CATEGORIES = ["frontmatter", "structure", "specificity", "completeness", "consistency"]


def load_results(path):
    """Load and validate results JSON. Returns dict (empty skills if invalid)."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (json.JSONDecodeError, FileNotFoundError, OSError):
        return {"version": "1", "skills": {}, "summary": {}}

    if "skills" not in data:
        data["skills"] = {}
    return data


def format_delta(baseline_val, current_val):
    """Format a delta cell with directional indicator."""
    if baseline_val is None:
        return "_(new)_"
    delta = current_val - baseline_val
    if delta == 0:
        return "\u2014"
    elif delta > 0:
        if isinstance(delta, float):
            return f":arrow_up: +{delta:.1f}"
        return f":arrow_up: +{delta}"
    else:
        if isinstance(delta, float):
            return f":small_red_triangle_down: {delta:.1f}"
        return f":small_red_triangle_down: {delta}"


def generate_markdown(baseline, current):
    """Generate full markdown comparison."""
    b_skills = baseline.get("skills", {})
    c_skills = current.get("skills", {})
    all_names = sorted(set(list(b_skills.keys()) + list(c_skills.keys())))

    if not all_names:
        return "## Skill Evaluation Results\n\nNo skills found to evaluate.\n"

    # Check if anything changed
    has_changes = False
    new_skills = []
    removed_skills = []
    rows = []
    regressions = 0

    for name in all_names:
        b = b_skills.get(name)
        c = c_skills.get(name)

        if c and not b:
            new_skills.append(name)
            has_changes = True
            for cat in CATEGORIES:
                rows.append({
                    "skill": name,
                    "category": cat.capitalize(),
                    "baseline": "—",
                    "current": str(c["scores"][cat]),
                    "delta": "_(new)_",
                })
            rows.append({
                "skill": name,
                "category": "**Overall**",
                "baseline": "—",
                "current": f"**{c['overall']}**",
                "delta": "_(new)_",
            })
            continue

        if b and not c:
            removed_skills.append(name)
            has_changes = True
            for cat in CATEGORIES:
                rows.append({
                    "skill": name,
                    "category": cat.capitalize(),
                    "baseline": str(b["scores"][cat]),
                    "current": "—",
                    "delta": "_(removed)_",
                })
            rows.append({
                "skill": name,
                "category": "**Overall**",
                "baseline": f"**{b['overall']}**",
                "current": "—",
                "delta": "_(removed)_",
            })
            continue

        # Both exist — compare
        for cat in CATEGORIES:
            b_val = b["scores"][cat]
            c_val = c["scores"][cat]
            delta = format_delta(b_val, c_val)
            if c_val < b_val:
                regressions += 1
                has_changes = True
            elif c_val > b_val:
                has_changes = True
            rows.append({
                "skill": name,
                "category": cat.capitalize(),
                "baseline": str(b_val),
                "current": str(c_val),
                "delta": delta,
            })

        b_overall = b["overall"]
        c_overall = c["overall"]
        delta = format_delta(b_overall, c_overall)
        if c_overall < b_overall:
            has_changes = True
        elif c_overall > b_overall:
            has_changes = True
        rows.append({
            "skill": name,
            "category": "**Overall**",
            "baseline": f"**{b_overall}**",
            "current": f"**{c_overall}**",
            "delta": f"**{delta}**" if delta != "\u2014" else delta,
        })

    # Build markdown
    lines = ["## Skill Evaluation Results", ""]

    if not has_changes and not new_skills and not removed_skills:
        lines.append("No changes detected. All skill scores match the baseline.")
        lines.append("")
        lines.append("| Skill | Overall Score |")
        lines.append("|-------|--------------|")
        for name in all_names:
            c = c_skills.get(name, b_skills.get(name))
            lines.append(f"| {name} | {c['overall']} |")
    else:
        lines.append("| Skill | Category | Baseline | Current | Delta |")
        lines.append("|-------|----------|----------|---------|-------|")
        for row in rows:
            lines.append(
                f"| {row['skill']} | {row['category']} | "
                f"{row['baseline']} | {row['current']} | {row['delta']} |"
            )

        if new_skills:
            lines.extend(["", "### New Skills", ""])
            for name in new_skills:
                lines.append(f"- **{name}** (overall: {c_skills[name]['overall']})")

        if removed_skills:
            lines.extend(["", "### Removed Skills", ""])
            for name in removed_skills:
                lines.append(f"- **{name}** (was: {b_skills[name]['overall']})")

    # Summary
    c_summary = current.get("summary", {})
    b_summary = baseline.get("summary", {})
    c_avg = c_summary.get("average_score", 0.0)
    b_avg = b_summary.get("average_score", 0.0)
    c_count = c_summary.get("skills_evaluated", 0)

    lines.extend(["", "### Summary", ""])
    lines.append(f"- Skills evaluated: {c_count}")
    if b_avg > 0:
        lines.append(f"- Average overall score: {c_avg} (baseline: {b_avg})")
    else:
        lines.append(f"- Average overall score: {c_avg}")
    if regressions > 0:
        lines.append(f"- **Regressions: {regressions}**")

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    lines.extend([
        "",
        f"> Generated by `scripts/compare-evaluations.py` at {timestamp}",
    ])

    return "\n".join(lines) + "\n"


def has_regressions(baseline, current):
    """Return True if any category score decreased."""
    b_skills = baseline.get("skills", {})
    c_skills = current.get("skills", {})

    for name in c_skills:
        if name not in b_skills:
            continue
        for cat in CATEGORIES:
            if c_skills[name]["scores"][cat] < b_skills[name]["scores"][cat]:
                return True
        if c_skills[name]["overall"] < b_skills[name]["overall"]:
            return True
    return False


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: compare-evaluations.py <baseline.json> <current.json>",
              file=sys.stderr)
        sys.exit(2)

    baseline = load_results(sys.argv[1])
    current = load_results(sys.argv[2])

    markdown = generate_markdown(baseline, current)
    print(markdown)

    sys.exit(1 if has_regressions(baseline, current) else 0)
