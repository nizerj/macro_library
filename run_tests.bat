@echo off
rem Runs every test (no internet needed): the offline self-test, then the unit tests.
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
    echo Run setup.bat first.
    if not defined MACROLIB_NO_PAUSE pause
    exit /b 1
)
echo === 1/2  Offline self-test (synthetic data) ===
.venv\Scripts\python -m macro_library.selftest
set SELFTEST=%errorlevel%
echo.
echo === 2/2  Unit tests (pytest) ===
.venv\Scripts\python -m pytest -q tests
set UNIT=%errorlevel%
echo.
set "RC=1"
if "%SELFTEST%%UNIT%"=="00" set "RC=0"
if "%RC%"=="0" (
    echo ALL TESTS PASSED
) else (
    echo SOME TESTS FAILED - see the [FAIL] / FAILED lines above.
)
if not defined MACROLIB_NO_PAUSE pause
exit /b %RC%
