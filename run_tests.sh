#!/usr/bin/env bash
# Runs every test (no internet needed): the offline self-test, then the unit tests.
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then echo "Run ./setup.sh first."; exit 1; fi

echo "=== 1/2  Offline self-test (synthetic data) ==="
.venv/bin/python -m macro_library.selftest; selftest=$?
echo
echo "=== 2/2  Unit tests (pytest) ==="
.venv/bin/python -m pytest -q tests; unit=$?
echo
if [ $selftest -eq 0 ] && [ $unit -eq 0 ]; then
    echo "ALL TESTS PASSED"
else
    echo "SOME TESTS FAILED - see the [FAIL] / FAILED lines above."
    exit 1
fi
