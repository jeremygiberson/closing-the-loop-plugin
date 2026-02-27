#!/usr/bin/env bash
set -euo pipefail

errors=0
warnings=0

error() { echo "  ❌ $1"; ((errors++)) || true; }
warn()  { echo "  ⚠️  $1"; ((warnings++)) || true; }
ok()    { echo "  ✓ $1"; }

echo "🔍 Validating plugin structure..."
echo ""

# --- 1. Core Structure ---
echo "Structure:"
if [ -f ".claude-plugin/plugin.json" ]; then
  ok ".claude-plugin/plugin.json exists"
else
  error "Missing .claude-plugin/plugin.json"
fi

has_components=false
for dir in commands agents skills; do
  [ -d "$dir" ] && has_components=true
done
[ -f "hooks/hooks.json" ] && has_components=true

if $has_components; then
  ok "At least one component directory present"
else
  error "No component directories found (commands/, agents/, skills/, or hooks/)"
fi
echo ""

# --- 2. Validate plugin.json ---
echo "Manifest (plugin.json):"
if [ -f ".claude-plugin/plugin.json" ]; then
  if python3 -c "import json, sys; json.load(open(sys.argv[1]))" .claude-plugin/plugin.json 2>/dev/null; then
    ok "Valid JSON"

    name=$(python3 -c "import json, sys; print(json.load(open(sys.argv[1])).get('name',''))" .claude-plugin/plugin.json)
    version=$(python3 -c "import json, sys; print(json.load(open(sys.argv[1])).get('version',''))" .claude-plugin/plugin.json)
    description=$(python3 -c "import json, sys; print(json.load(open(sys.argv[1])).get('description',''))" .claude-plugin/plugin.json)

    if [ -n "$name" ]; then
      ok "name: $name"
    else
      error "Missing required field: name"
    fi

    if [ -n "$version" ]; then
      if echo "$version" | grep -qE '^[0-9]+\.[0-9]+\.[0-9]+'; then
        ok "version: $version (valid SemVer)"
      else
        error "version '$version' is not valid SemVer (expected X.Y.Z)"
      fi
    else
      error "Missing required field: version"
    fi

    if [ -n "$description" ]; then
      ok "description present"
    else
      error "Missing required field: description"
    fi
  else
    error "plugin.json is not valid JSON"
  fi
fi
echo ""

# --- 3. Validate marketplace.json (if present) ---
if [ -f ".claude-plugin/marketplace.json" ]; then
  echo "Marketplace (marketplace.json):"
  if python3 -c "import json, sys; json.load(open(sys.argv[1]))" .claude-plugin/marketplace.json 2>/dev/null; then
    ok "Valid JSON"
  else
    error "marketplace.json is not valid JSON"
  fi
  echo ""
fi

# --- 4. Validate Skills ---
if [ -d "skills" ]; then
  skill_count=0
  echo "Skills:"
  for skill_dir in skills/*/; do
    [ -d "$skill_dir" ] || continue
    skill_name=$(basename "$skill_dir")

    if [ -f "${skill_dir}SKILL.md" ]; then
      ((skill_count++)) || true

      # Check frontmatter exists
      if head -1 "${skill_dir}SKILL.md" | grep -q '^---'; then
        # Check required frontmatter fields
        fm_name=$(sed -n '/^---$/,/^---$/p' "${skill_dir}SKILL.md" | grep '^name:' | sed 's/^name: *//' | head -1)
        fm_desc=$(sed -n '/^---$/,/^---$/p' "${skill_dir}SKILL.md" | grep '^description:' | head -1)

        if [ -n "$fm_name" ]; then
          if [ "$fm_name" = "$skill_name" ]; then
            ok "$skill_dir — name matches directory"
          else
            error "$skill_dir — frontmatter name '$fm_name' does not match directory '$skill_name'"
          fi
        else
          error "$skill_dir — missing 'name' in frontmatter"
        fi

        if [ -n "$fm_desc" ]; then
          ok "$skill_dir — description present"
        else
          error "$skill_dir — missing 'description' in frontmatter"
        fi
      else
        error "$skill_dir — SKILL.md missing frontmatter (--- delimiters)"
      fi
    else
      error "$skill_dir — missing SKILL.md"
    fi
  done

  if [ $skill_count -eq 0 ]; then
    warn "skills/ directory exists but contains no skills"
  fi
  echo ""
fi

# --- 5. Validate Commands ---
if [ -d "commands" ]; then
  echo "Commands:"
  cmd_count=0
  for cmd_file in commands/*.md; do
    [ -f "$cmd_file" ] || continue
    ((cmd_count++)) || true

    if head -1 "$cmd_file" | grep -q '^---'; then
      fm_desc=$(sed -n '/^---$/,/^---$/p' "$cmd_file" | grep '^description:' | head -1)
      if [ -n "$fm_desc" ]; then
        ok "$cmd_file"
      else
        error "$cmd_file — missing 'description' in frontmatter"
      fi
    else
      error "$cmd_file — missing frontmatter (--- delimiters)"
    fi
  done

  if [ $cmd_count -eq 0 ]; then
    warn "commands/ directory exists but contains no .md files"
  fi
  echo ""
fi

# --- 6. Validate Agents ---
if [ -d "agents" ]; then
  echo "Agents:"
  agent_count=0
  for agent_file in agents/*.md; do
    [ -f "$agent_file" ] || continue
    ((agent_count++)) || true

    if head -1 "$agent_file" | grep -q '^---'; then
      fm_desc=$(sed -n '/^---$/,/^---$/p' "$agent_file" | grep '^description:' | head -1)
      if [ -n "$fm_desc" ]; then
        ok "$agent_file"
      else
        error "$agent_file — missing 'description' in frontmatter"
      fi
    else
      error "$agent_file — missing frontmatter (--- delimiters)"
    fi
  done

  if [ $agent_count -eq 0 ]; then
    warn "agents/ directory exists but contains no .md files"
  fi
  echo ""
fi

# --- 7. Validate Hooks ---
if [ -f "hooks/hooks.json" ]; then
  echo "Hooks:"
  if python3 -c "import json, sys; json.load(open(sys.argv[1]))" hooks/hooks.json 2>/dev/null; then
    ok "hooks.json is valid JSON"
  else
    error "hooks.json is not valid JSON"
  fi
  echo ""
fi

# --- 8. Skill Evaluations ---
if [ -d "skills" ] && [ -f "scripts/evaluate-skills.py" ]; then
  echo "Skill Evaluations:"
  eval_output=$(python3 scripts/evaluate-skills.py 2>&1)
  if [ $? -eq 0 ]; then
    ok "Skill evaluation completed"
    echo "$eval_output" | python3 -c "
import json, sys
data = json.load(sys.stdin)
for name in sorted(data.get('skills', {})):
    score = data['skills'][name].get('overall', 'N/A')
    print(f'  \u2713 {name} — overall score: {score}/10')
" 2>/dev/null || true
  else
    echo "  ⚠️  Skill evaluation encountered an issue (non-blocking)"
    ((warnings++)) || true
  fi
  echo ""
fi

# --- Summary ---
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
if [ $errors -eq 0 ]; then
  echo "✅ Validation passed: $errors errors, $warnings warnings"
  exit 0
else
  echo "❌ Validation failed: $errors errors, $warnings warnings"
  exit 1
fi
