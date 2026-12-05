#!/usr/bin/env bash
# Usage: scripts/setup.sh [--check]
# Guided, resumable setup for a repo created from ai-native-sdlc-template.
# Explains each step, asks before changing anything, and skips what's done.
set -euo pipefail
cd "$(dirname "$0")/.."

if ! command -v uv >/dev/null 2>&1; then
  if command -v brew >/dev/null 2>&1; then
    read -r -p "setup: uv is missing. Install it with Homebrew now? [Y/n] " answer
    [[ "${answer:-y}" =~ ^[Yy] ]] || exit 1
    brew install uv
  else
    echo "setup: install uv first: brew install uv" >&2
    echo "  (or: curl -LsSf https://astral.sh/uv/install.sh | sh)" >&2
    exit 1
  fi
fi

exec uv run --no-project --python 3.12 scripts/setup_project.py "$@"
