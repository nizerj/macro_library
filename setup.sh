#!/usr/bin/env bash
# One-time setup (macOS / Linux): creates .venv - a private Python environment
# inside this folder - and installs macro_library plus the test tools into it.
# If a "wheelhouse" folder exists here (see prepare_offline_install.sh), the
# installation works without internet.
set -eu
cd "$(dirname "$0")"

PY="${PYTHON:-}"
if [ -z "$PY" ]; then
    for candidate in python3.13 python3.12 python3.11 python3.10 python3 python; do
        if command -v "$candidate" >/dev/null 2>&1; then PY="$candidate"; break; fi
    done
fi
if [ -z "$PY" ]; then
    echo "Python was not found. Install Python 3.10 or newer from https://www.python.org/downloads/ and run ./setup.sh again."
    exit 1
fi
if ! "$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'; then
    echo "Python 3.10 or newer is required, but '$PY' is $("$PY" --version 2>&1)."
    echo "Install a newer Python, or run:  PYTHON=/path/to/python3.12 ./setup.sh"
    exit 1
fi
echo "Using $("$PY" --version 2>&1) ($(command -v "$PY"))"

if [ ! -x .venv/bin/python ]; then
    echo "Creating the virtual environment in .venv ..."
    "$PY" -m venv .venv || { echo "Could not create .venv. On Debian/Ubuntu: sudo apt install python3-venv"; exit 1; }
fi

if [ -d wheelhouse ]; then
    echo "Installing from ./wheelhouse (offline) ..."
    .venv/bin/python -m pip install --no-index --find-links wheelhouse -e ".[dev]"
else
    if ! .venv/bin/python -c "import urllib.request; urllib.request.urlopen('https://pypi.org/simple/pip/', timeout=5)" >/dev/null 2>&1; then
        echo
        echo "No internet connection (pypi.org is not reachable) and no 'wheelhouse' folder here."
        echo "On a machine with internet run ./prepare_offline_install.sh, copy the 'wheelhouse'"
        echo "folder next to this script and run ./setup.sh again."
        exit 1
    fi
    echo "Installing packages from the internet (first time takes a few minutes) ..."
    .venv/bin/python -m pip install --upgrade pip
    .venv/bin/python -m pip install -e ".[dev]" || {
        echo
        echo "Installation failed. No internet? Create a 'wheelhouse' folder on a machine with internet"
        echo "(./prepare_offline_install.sh), copy it next to this script and run ./setup.sh again."
        exit 1
    }
fi

echo
echo "Setup complete."
echo "  Start the GUI:     ./start_gui.sh          (or ./start_gui.sh --demo for built-in sample data)"
echo "  Run the tests:     ./run_tests.sh"
echo "  Terminal commands: .venv/bin/macro-lib --help"
