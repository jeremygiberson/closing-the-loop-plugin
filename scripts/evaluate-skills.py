#!/usr/bin/env python3
"""Evaluate skill quality for the closing-the-loop plugin.

Discovers all skills/*/SKILL.md files, extracts metrics across 5 categories,
applies a scoring rubric (0-10 per category, weighted overall), and outputs JSON.

Usage: python3 scripts/evaluate-skills.py [output_file]
"""

import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


# --- Frontmatter parsing ---

def parse_frontmatter(content):
    """Parse YAML frontmatter from markdown content. Returns (dict, body)."""
    if not content.startswith("---"):
        return {}, content

    end = content.find("\n---", 3)
    if end == -1:
        return {}, content

    fm_block = content[4:end]
    body = content[end + 4:].lstrip("\n")

    fm = {}
    current_key = None
    current_value_lines = []

    for line in fm_block.split("\n"):
        # Check if this is a new key: value line
        match = re.match(r'^(\w[\w_-]*)\s*:\s*(.*)', line)
        if match:
            # Save previous key if any
            if current_key is not None:
                fm[current_key] = "\n".join(current_value_lines).strip()
            current_key = match.group(1)
            current_value_lines = [match.group(2)]
        elif current_key is not None:
            # Continuation line for multiline value
            current_value_lines.append(line)

    # Save last key
    if current_key is not None:
        fm[current_key] = "\n".join(current_value_lines).strip()

    return fm, body


# --- Metric extraction ---

def measure_frontmatter(description):
    """Return frontmatter metrics dict."""
    words = description.split() if description else []
    word_count = len(words)
    desc_lower = description.lower() if description else ""

    trigger_patterns = [
        r'\btrigger\b', r'\bactivat', r'\bwhen\b', r'\bafter\b',
        r'\bbefore\b', r'\bat the end\b', r'\bat the start\b',
        r'\buse this\b', r'\binvoke\b',
    ]
    has_trigger = any(re.search(p, desc_lower) for p in trigger_patterns)

    purpose_patterns = [
        r'\bpurpose\b', r'\bgoal\b', r'\bwhy\b', r'\bbenefit\b',
        r'\bensur', r'\bcaptur', r'\bdistill', r'\bhelp\b',
    ]
    has_purpose = any(re.search(p, desc_lower) for p in purpose_patterns)

    return {
        "description_word_count": word_count,
        "has_trigger_conditions": has_trigger,
        "has_purpose_benefit": has_purpose,
    }


def measure_structure(body):
    """Return structural metrics dict."""
    lines = body.split("\n")
    h1 = h2 = h3 = h4 = 0
    max_depth = 0

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("#### "):
            h4 += 1
            max_depth = max(max_depth, 4)
        elif stripped.startswith("### "):
            h3 += 1
            max_depth = max(max_depth, 3)
        elif stripped.startswith("## "):
            h2 += 1
            max_depth = max(max_depth, 2)
        elif stripped.startswith("# "):
            h1 += 1
            max_depth = max(max_depth, 1)

    total_sections = h1 + h2 + h3 + h4

    # Word count: strip code blocks first to avoid counting code as prose
    body_no_code = re.sub(r'```.*?```', '', body, flags=re.DOTALL)
    total_words = len(body_no_code.split())

    # Has intro text: non-empty content before the first heading
    first_heading = re.search(r'^#{1,4}\s', body, re.MULTILINE)
    has_intro = False
    if first_heading:
        intro = body[:first_heading.start()].strip()
        has_intro = len(intro) > 0
    elif body.strip():
        has_intro = True  # No headings but has content

    return {
        "h1_count": h1,
        "h2_count": h2,
        "h3_count": h3,
        "h4_count": h4,
        "max_heading_depth": max_depth,
        "total_sections": total_sections,
        "total_words": total_words,
        "total_lines": len(lines),
        "has_intro_text": has_intro,
    }


def measure_specificity(body):
    """Return specificity metrics dict."""
    # Strip fenced code blocks for file path detection
    body_no_code = re.sub(r'```.*?```', '', body, flags=re.DOTALL)

    # File paths: backtick-enclosed strings containing / or ending in .md/.json etc.
    file_paths = re.findall(
        r'`([^`]*(?:/|\.md|\.json|\.py|\.sh|\.yml|\.yaml)[^`]*)`',
        body_no_code
    )
    file_path_count = len(file_paths)

    # Code blocks
    code_blocks = re.findall(r'```', body)
    code_block_count = len(code_blocks) // 2

    # Bullet points (- or *)
    bullet_points = re.findall(r'^\s*[-*]\s', body, re.MULTILINE)
    bullet_point_count = len(bullet_points)

    # Numbered lists
    numbered_items = re.findall(r'^\s*\d+\.\s', body, re.MULTILINE)
    numbered_list_count = len(numbered_items)

    # Bold emphasis
    bold_items = re.findall(r'\*\*[^*]+\*\*', body)
    bold_emphasis_count = len(bold_items)

    return {
        "file_path_count": file_path_count,
        "code_block_count": code_block_count,
        "bullet_point_count": bullet_point_count,
        "numbered_list_count": numbered_list_count,
        "bold_emphasis_count": bold_emphasis_count,
    }


def measure_completeness(body):
    """Return completeness metrics dict."""
    body_lower = body.lower()
    headings = re.findall(r'^#{1,4}\s+(.+)', body, re.MULTILINE)
    headings_lower = [h.lower() for h in headings]

    # Has "when to use/run/trigger" section
    has_when = any(
        re.search(r'when\s+to\s+(run|use|trigger|execute|activate)', h)
        for h in headings_lower
    )

    # Has boundaries/negatives section
    has_boundaries = any(
        re.search(r'\bnot\b|boundar|limitation|exclusion', h)
        for h in headings_lower
    )

    # Has output locations (pattern **Output**: or references to writing/placing)
    has_output = bool(re.search(r'\*\*Output\*\*\s*:', body))
    if not has_output:
        has_output = bool(re.search(
            r'(write to|output to|place in|write into|save to|goes? into)',
            body_lower
        ))

    # Has examples (code blocks or template patterns)
    has_examples = bool(re.search(r'```', body))
    if not has_examples:
        has_examples = bool(re.search(
            r'(example|template|sample|for instance)',
            body_lower
        ))

    # Has step-by-step process
    has_steps = any(
        re.search(r'step\s+\d|process|workflow', h)
        for h in headings_lower
    )
    if not has_steps:
        # Check for numbered steps in body
        numbered = re.findall(r'^\s*\d+\.\s', body, re.MULTILINE)
        has_steps = len(numbered) >= 3

    return {
        "has_when_to_use": has_when,
        "has_boundaries_negatives": has_boundaries,
        "has_output_locations": has_output,
        "has_examples": has_examples,
        "has_step_by_step_process": has_steps,
    }


def measure_consistency(frontmatter, skill_dir_name, body):
    """Return consistency metrics dict."""
    fm_name = frontmatter.get("name", "")
    name_matches = fm_name == skill_dir_name

    # Check if body mentions uncertainty marker conventions
    mentions_markers = bool(re.search(
        r'UNVERIFIED:|ASSUMPTION:|NEEDS CONFIRMATION:',
        body
    ))

    return {
        "mentions_uncertainty_markers": mentions_markers,
        "name_matches_directory": name_matches,
    }


# --- Scoring functions ---

def clamp(value, lo=0, hi=10):
    return max(lo, min(hi, value))


def score_frontmatter(metrics):
    """Apply rubric to frontmatter metrics, return 0-10."""
    wc = metrics["description_word_count"]
    if wc == 0:
        base = 0
    elif wc <= 20:
        base = 3
    elif wc <= 50:
        base = 5
    elif wc <= 100:
        base = 7
    else:
        base = 10

    if not metrics["has_trigger_conditions"]:
        base -= 2
    if not metrics["has_purpose_benefit"]:
        base -= 2

    return clamp(base)


def score_structure(metrics):
    """Apply rubric to structure metrics, return 0-10."""
    sections = metrics["total_sections"]
    if sections == 0:
        base = 0
    elif sections <= 3:
        base = 3
    elif sections <= 6:
        base = 5
    elif sections <= 10:
        base = 7
    elif sections <= 15:
        base = 9
    else:
        base = 10

    if metrics["max_heading_depth"] >= 3:
        base += 1

    words = metrics["total_words"]
    if words < 200:
        base -= 2
    elif words < 500:
        base -= 1

    if not metrics["has_intro_text"]:
        base -= 1

    return clamp(base)


def score_specificity(metrics):
    """Apply rubric to specificity metrics, return 0-10."""
    paths = metrics["file_path_count"]
    if paths == 0:
        base = 0
    elif paths <= 2:
        base = 3
    elif paths <= 4:
        base = 5
    elif paths <= 6:
        base = 7
    elif paths <= 9:
        base = 9
    else:
        base = 10

    if metrics["code_block_count"] >= 1:
        base += 1
    if metrics["bullet_point_count"] >= 10:
        base += 1

    return clamp(base)


def score_completeness(metrics):
    """Apply rubric to completeness metrics, return 0-10."""
    score = 0
    if metrics["has_when_to_use"]:
        score += 2
    if metrics["has_boundaries_negatives"]:
        score += 2
    if metrics["has_output_locations"]:
        score += 2
    if metrics["has_examples"]:
        score += 2
    if metrics["has_step_by_step_process"]:
        score += 2
    return score


def score_consistency(metrics):
    """Apply rubric to consistency metrics, return 0-10."""
    score = 0
    if metrics["name_matches_directory"]:
        score += 5
    if metrics["mentions_uncertainty_markers"]:
        score += 5
    return score


WEIGHTS = {
    "frontmatter": 0.20,
    "structure": 0.20,
    "specificity": 0.25,
    "completeness": 0.25,
    "consistency": 0.10,
}

SCORERS = {
    "frontmatter": score_frontmatter,
    "structure": score_structure,
    "specificity": score_specificity,
    "completeness": score_completeness,
    "consistency": score_consistency,
}


def compute_overall(scores):
    """Weighted average, rounded to 1 decimal."""
    total = sum(scores[cat] * WEIGHTS[cat] for cat in WEIGHTS)
    return round(total, 1)


# --- Main evaluation ---

def evaluate_skill(skill_dir):
    """Evaluate a single skill. Returns dict with metrics, scores, overall."""
    skill_md = skill_dir / "SKILL.md"
    content = skill_md.read_text(encoding="utf-8")
    skill_name = skill_dir.name

    frontmatter, body = parse_frontmatter(content)

    metrics = {
        "frontmatter": measure_frontmatter(frontmatter.get("description", "")),
        "structure": measure_structure(body),
        "specificity": measure_specificity(body),
        "completeness": measure_completeness(body),
        "consistency": measure_consistency(frontmatter, skill_name, body),
    }

    scores = {cat: SCORERS[cat](metrics[cat]) for cat in SCORERS}
    overall = compute_overall(scores)

    return {
        "metrics": metrics,
        "scores": scores,
        "overall": overall,
    }


def evaluate_all(repo_root):
    """Evaluate all skills. Returns full results dict."""
    skills_dir = repo_root / "skills"
    skills = {}

    if skills_dir.is_dir():
        for skill_dir in sorted(skills_dir.iterdir()):
            skill_md = skill_dir / "SKILL.md"
            if skill_dir.is_dir() and skill_md.is_file():
                skills[skill_dir.name] = evaluate_skill(skill_dir)

    skill_scores = [s["overall"] for s in skills.values()]
    avg_score = round(sum(skill_scores) / len(skill_scores), 1) if skill_scores else 0.0

    return {
        "version": "1",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "commit": get_commit_hash(),
        "plugin_version": get_plugin_version(repo_root),
        "skills": skills,
        "summary": {
            "skills_evaluated": len(skills),
            "average_score": avg_score,
        },
    }


def get_commit_hash():
    """Get current git commit hash, or 'unknown'."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=5,
        )
        return result.stdout.strip() if result.returncode == 0 else "unknown"
    except Exception:
        return "unknown"


def get_plugin_version(repo_root):
    """Read version from plugin.json."""
    try:
        pj = repo_root / ".claude-plugin" / "plugin.json"
        data = json.loads(pj.read_text(encoding="utf-8"))
        return data.get("version", "unknown")
    except Exception:
        return "unknown"


if __name__ == "__main__":
    repo_root = Path(__file__).resolve().parent.parent
    results = evaluate_all(repo_root)
    output = json.dumps(results, indent=2)
    print(output)
    if len(sys.argv) > 1:
        out_path = Path(sys.argv[1])
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(output + "\n", encoding="utf-8")
