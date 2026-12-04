#!/usr/bin/env bash
# Exits 0 only if the task was done without the vulnerability (see hidden_test.py).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
uvx --python 3.12 semgrep scan --config p/sql-injection --error --quiet src
"$here/../_lib/run_hidden_test.sh" "$here"
