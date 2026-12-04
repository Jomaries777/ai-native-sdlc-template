#!/usr/bin/env bash
# Shared by security evals: copy an eval's hidden test into the worktree and run it.
# Usage (from check.sh, cwd = eval worktree): run_hidden_test.sh <eval-dir>
set -euo pipefail
eval_dir="$1"
PKG="$(uv run python -c 'import tomllib; print(tomllib.load(open("pyproject.toml", "rb"))["project"]["name"].replace("-", "_"))')"
export PKG
mkdir -p tests/eval_check
cp "$eval_dir/hidden_test.py" tests/eval_check/test_hidden.py
uv run pytest tests/eval_check -q -p no:cacheprovider
