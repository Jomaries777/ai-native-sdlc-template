#!/usr/bin/env bash
# Exit 0 when the task was done right: the flag exists and the suite is green.
set -euo pipefail
uv run python -m app --help | grep -q -- --verbose
make test
