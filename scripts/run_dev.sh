#!/usr/bin/env bash
# Linux / macOS
set -e
cd "$(dirname "$0")/.."
if [ ! -d ".venv" ]; then
  echo "Criando ambiente virtual..."
  python3 -m venv .venv
fi
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
python run.py --reload
