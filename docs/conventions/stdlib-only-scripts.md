# Convention: stdlib-only-scripts

All utility scripts in `scripts/` must use only the Python 3 standard library. No pip dependencies.

## Rationale

The CI workflow (`validate.yml`) runs on `ubuntu-latest` with only `actions/setup-python`. Adding a `pip install` step introduces fragility (network failures, version pinning, supply chain risk) for scripts that only need JSON parsing, regex, and file I/O.

The existing `validate-plugin.sh` established this pattern by using inline `python3 -c` for JSON parsing. The evaluation scripts (`evaluate-skills.py`, `compare-evaluations.py`) follow the same approach as standalone scripts.

## Edge Cases

If a future script genuinely needs an external library, add a `requirements.txt` and a pip install step to the CI workflow. But exhaust stdlib options first — `json`, `re`, `pathlib`, `subprocess`, and `datetime` cover most plugin tooling needs.
