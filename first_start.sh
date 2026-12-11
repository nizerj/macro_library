#!/usr/bin/env bash
# first_start.sh - one command that gets MacroSeries Studio running (macOS / Linux):
#
#   1. checks Python (3.10 or newer is needed)
#   2. creates .venv (a private Python environment in this folder) and installs
#      everything - from the internet, or offline from a ./wheelhouse folder
#   3. runs the tests (offline self-test + unit tests)
#   4. opens the GUI in your browser; it stops when you close the browser tab
#
# Usage:   ./first_start.sh [options]        (or: bash first_start.sh)
# Options:
#   --skip-tests   do not run the tests (faster; e.g. on later starts)
#   --reinstall    install the packages again even if .venv already works
#   --no-gui       stop after the tests
#   --demo         open the GUI with built-in sample data (no internet needed)
#   --no-browser   start the GUI server without opening a browser tab
#
# Later starts: ./start_gui.sh is quicker (no install, no tests).
cd "$(dirname "$0")"
# The other scripts are run with this same bash, so they work even if copying the
# project (zip, Windows share) removed their "executable" permission.
SH="${BASH:-bash}"

SKIP_TESTS=0; REINSTALL=0; NO_GUI=0; GUI_OPTS=()
for arg in "$@"; do
    case "$arg" in
        --skip-tests) SKIP_TESTS=1 ;;
        --reinstall)  REINSTALL=1 ;;
        --no-gui)     NO_GUI=1 ;;
        --demo|--no-browser) GUI_OPTS+=("$arg") ;;
        -h|--help)    sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "Unknown option: $arg"; echo; sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'; exit 2 ;;
    esac
done

step() {
    echo
    echo "========================================================================"
    echo " [$1/4] $2"
    echo "========================================================================"
}

browser_only() {
    echo
    echo "$1"
    MACROLIB_BROWSER_ONLY=1 "$SH" ./start_gui.sh
    if [ -f data_backlog.zip ]; then
        echo " Tip: in 'Data Backlog' click 'Import backlog' and choose data_backlog.zip"
        echo "      from this folder to use the included data without internet."
    fi
    exit 1
}

packages_work() {
    [ -x .venv/bin/python ] && .venv/bin/python -c "import macro_library, flask, pandas, numpy, requests, pytest" >/dev/null 2>&1
}

echo "MacroSeries Studio / macro_library - first start"
START=$(date +%s)

# ---------------------------------------------------------------- 1. Python
step 1 "Checking Python"
PY=""
# $PYTHON (if set) is tried first; every candidate must be Python 3.10+
for candidate in ${PYTHON:-} python3.13 python3.12 python3.11 python3.10 python3 python; do
    if command -v "$candidate" >/dev/null 2>&1 && \
       "$candidate" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
        PY="$candidate"; break
    fi
done
if [ -z "$PY" ]; then
    echo "Python 3.10 or newer was not found."
    echo "Install it from https://www.python.org/downloads/ (Debian/Ubuntu: sudo apt install python3 python3-venv)"
    echo "and run ./first_start.sh again."
    browser_only "Meanwhile:"
fi
echo "$("$PY" --version 2>&1) ($(command -v "$PY"))  OK"
export PYTHON="$PY"    # setup.sh uses the same interpreter

# ---------------------------------------------------------------- 2. .venv + packages
step 2 "Setting up .venv (private Python environment in this folder)"
if [ "$REINSTALL" -eq 0 ] && packages_work; then
    echo "Already set up: .venv works. (Use --reinstall to install again.)"
else
    if ! "$SH" ./setup.sh || ! packages_work; then
        browser_only "The full version could not be installed (see the messages above)."
    fi
fi

# ---------------------------------------------------------------- 3. tests
TESTS_OK=1
if [ "$SKIP_TESTS" -eq 1 ]; then
    step 3 "Running the tests - skipped (--skip-tests)"
else
    step 3 "Running the tests (offline, about a minute)"
    if ! "$SH" ./run_tests.sh; then
        TESTS_OK=0
        if [ -t 0 ]; then
            read -r -p "Start the GUI anyway? [Y/n] " answer
            case "$answer" in [nN]*) exit 1 ;; esac
        fi
    fi
fi

if [ "$NO_GUI" -eq 1 ]; then
    echo
    echo "Done in $(( $(date +%s) - START )) s. Start the GUI with ./start_gui.sh"
    [ "$TESTS_OK" -eq 1 ] && exit 0 || exit 1
fi

# ---------------------------------------------------------------- 4. GUI
step 4 "Starting the GUI"
echo "The GUI opens in your browser. It stops by itself when you close its browser tab"
echo "(or press Ctrl+C here)."
if [ -f data_backlog.zip ]; then
    echo "Included offline data: in 'Data Backlog' click 'Load included backlog' (data_backlog.zip)."
fi
echo "Next time you can use ./start_gui.sh (quicker: no install, no tests)."
echo
exec "$SH" ./start_gui.sh ${GUI_OPTS[@]+"${GUI_OPTS[@]}"}
