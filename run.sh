#!/usr/bin/env bash
# Convenience wrapper: install deps, check .env, run the builder.
# Usage: bash run.sh

set -euo pipefail

cd "$(dirname "$0")"

if [ ! -f .env ]; then
  echo "ERROR: .env not found. Copy .env.example to .env and fill in credentials:"
  echo "  cp .env.example .env"
  echo "  \$EDITOR .env"
  exit 1
fi

# Create venv on first run so global Python is untouched
if [ ! -d .venv ]; then
  echo "Creating Python virtual environment (.venv)..."
  python3 -m venv .venv
fi

# shellcheck disable=SC1091
source .venv/bin/activate

echo "Installing dependencies..."
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt

echo "Starting Filorga bot builder..."
python scripts/build_bot.py "$@"
