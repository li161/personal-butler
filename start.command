#!/bin/bash
set -e
cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 is required: https://www.python.org/downloads/"
  exit 1
fi
if ! command -v npm >/dev/null 2>&1; then
  echo "Node.js LTS is required: https://nodejs.org/"
  exit 1
fi

if [ ! -x ".venv/bin/python" ]; then
  python3 -m venv .venv
fi
.venv/bin/python -m pip install -r backend/requirements.txt

if [ ! -d "frontend/node_modules" ]; then
  (cd frontend && npm install)
fi
(cd frontend && npm run build)

exec .venv/bin/python run_desktop.py
