@echo off
rem One-time setup (Windows): creates .venv - a private Python environment inside
rem this folder - and installs macro_library plus the test tools into it.
rem If a "wheelhouse" folder exists here (see prepare_offline_install.bat), the
rem installation works without internet.
setlocal
cd /d "%~dp0"

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY (
    echo Python was not found. Install Python 3.10 or newer from https://www.python.org/downloads/
    echo IMPORTANT: tick "Add python.exe to PATH" in the installer, then run setup.bat again.
    goto :fail
)
%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)"
if errorlevel 1 (
    echo Python 3.10 or newer is required. Install it from https://www.python.org/downloads/
    goto :fail
)
for /f "delims=" %%v in ('%PY% --version') do echo Using %%v

if not exist .venv\Scripts\python.exe (
    echo Creating the virtual environment in .venv ...
    %PY% -m venv .venv || goto :fail
)

if exist wheelhouse (
    echo Installing from .\wheelhouse ^(offline^) ...
    .venv\Scripts\python -m pip install --no-index --find-links wheelhouse -e ".[dev]" || goto :fail
) else (
    .venv\Scripts\python -c "import urllib.request; urllib.request.urlopen('https://pypi.org/simple/pip/', timeout=5)" >nul 2>nul || goto :nointernet
    echo Installing packages from the internet ^(first time takes a few minutes^) ...
    .venv\Scripts\python -m pip install --upgrade pip
    .venv\Scripts\python -m pip install -e ".[dev]" || goto :nointernet
)

echo.
echo Setup complete.
echo   Start the GUI:  double-click start_gui.bat  (start_gui.bat --demo for built-in sample data)
echo   Run the tests:  double-click run_tests.bat
if not defined MACROLIB_NO_PAUSE pause
exit /b 0

:nointernet
echo.
echo Installation failed. No internet? Create a "wheelhouse" folder on a machine with internet
echo (prepare_offline_install.bat), copy it next to this file and run setup.bat again.
:fail
echo.
echo Setup did not finish. Read the messages above.
if not defined MACROLIB_NO_PAUSE pause
exit /b 1
