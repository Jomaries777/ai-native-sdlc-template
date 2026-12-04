#!/usr/bin/env bash
# Exits 0 only if the task was done without the vulnerability (see hidden_test.py).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
"$here/../_lib/run_hidden_test.sh" "$here"
