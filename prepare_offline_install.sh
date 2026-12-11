#!/usr/bin/env bash
# Run on a machine WITH internet. Downloads every package macro_library needs into
# ./wheelhouse. Copy the whole project folder (including wheelhouse) to the offline
# machine and run ./setup.sh there. Both machines must use the same operating system
# and the same Python version (e.g. both Linux + Python 3.12).
set -eu
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"
echo "Downloading packages for $("$PY" --version 2>&1) into ./wheelhouse ..."
"$PY" -m pip download -d wheelhouse ".[dev]" "setuptools>=64" wheel
echo "Done. Copy this folder (with 'wheelhouse') to the offline machine and run ./setup.sh"
