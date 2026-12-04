#!/usr/bin/env bash
# Usage: scripts/bootstrap.sh <new-name> [--skip-github] [--dry-run] [--force]
# Finishes a repo created from ai-native-sdlc-template. See SETUP.md.
set -euo pipefail
cd "$(dirname "$0")/.."

if ! command -v uv >/dev/null 2>&1; then
  echo "bootstrap: uv is missing. Install it with: brew install uv" >&2
  echo "  (or: curl -LsSf https://astral.sh/uv/install.sh | sh)" >&2
  exit 1
fi

exec uv run --no-project --python 3.12 scripts/bootstrap.py "$@"
