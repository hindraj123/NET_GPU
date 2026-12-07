#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
python_bin=${PYTHON:-python3}
if [ -z "${PYTHON:-}" ] && [ -x .venv/bin/python ]; then
    python_bin=.venv/bin/python
fi
"$python_bin" -m unittest discover -s tests -v
