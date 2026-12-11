@echo off
rem first_start.bat - Windows version of first_start.sh: one double-click that
rem   1. checks Python (3.10 or newer)
rem   2. creates .venv and installs everything (internet, or offline from .\wheelhouse)
rem   3. runs the tests (offline self-test + unit tests)
rem   4. opens the GUI; it stops when you close the browser tab
rem Options: --skip-tests --reinstall --no-gui --demo --no-browser
rem Later starts: start_gui.bat is quicker (no install, no tests).
setlocal EnableExtensions
cd /d "%~dp0"
set "MACROLIB_NO_PAUSE=1"
set "SKIP_TESTS=0"
set "REINSTALL=0"
set "NO_GUI=0"
set "GUI_OPTS="

:args
if "%~1"=="" goto argsdone
if /i "%~1"=="--skip-tests" (set "SKIP_TESTS=1" & goto nextarg)
if /i "%~1"=="--reinstall" (set "REINSTALL=1" & goto nextarg)
if /i "%~1"=="--no-gui" (set "NO_GUI=1" & goto nextarg)
if /i "%~1"=="--demo" (set "GUI_OPTS=%GUI_OPTS% --demo" & goto nextarg)
if /i "%~1"=="--no-browser" (set "GUI_OPTS=%GUI_OPTS% --no-browser" & goto nextarg)
echo Unknown option: %~1
echo Options: --skip-tests --reinstall --no-gui --demo --no-browser
goto fail
:nextarg
shift
goto args
:argsdone

echo MacroSeries Studio / macro_library - first start

echo.
echo ========================================================================
echo  [1/4] Checking Python
echo ========================================================================
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY goto nopython
%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" || goto nopython
for /f "delims=" %%v in ('%PY% --version') do echo %%v  OK

echo.
echo ========================================================================
echo  [2/4] Setting up .venv (private Python environment in this folder)
echo ========================================================================
if "%REINSTALL%"=="1" goto install
call :packages_work && (echo Already set up: .venv works. ^(Use --reinstall to install again.^) & goto tests)
:install
call setup.bat
call :packages_work || goto browseronly

:tests
set "TESTS_OK=1"
echo.
echo ========================================================================
if "%SKIP_TESTS%"=="1" (
    echo  [3/4] Running the tests - skipped ^(--skip-tests^)
    echo ========================================================================
    goto gui
)
echo  [3/4] Running the tests (offline, about a minute)
echo ========================================================================
call run_tests.bat || set "TESTS_OK=0"
if "%TESTS_OK%"=="0" (
    choice /c YN /m "Start the GUI anyway"
    if errorlevel 2 goto fail
)

:gui
if "%NO_GUI%"=="1" (
    echo.
    echo Done. Start the GUI with start_gui.bat
    goto end
)
echo.
echo ========================================================================
echo  [4/4] Starting the GUI
echo ========================================================================
echo The GUI opens in your browser. It stops by itself when you close its browser tab.
if exist data_backlog.zip echo Included offline data: in 'Data Backlog' click 'Load included backlog' (data_backlog.zip).
echo Next time you can double-click start_gui.bat (quicker: no install, no tests).
echo.
call start_gui.bat%GUI_OPTS%
if errorlevel 1 goto fail
goto end

:packages_work
if not exist .venv\Scripts\python.exe exit /b 1
.venv\Scripts\python -c "import macro_library, flask, pandas, numpy, requests, pytest" >nul 2>nul
exit /b %errorlevel%

:nopython
echo Python 3.10 or newer was not found. Install it from https://www.python.org/downloads/
echo (tick "Add python.exe to PATH" in the installer) and run first_start.bat again.
:browseronly
echo.
echo The full version could not be installed - opening the browser-only version instead.
if exist data_backlog.zip echo Tip: in 'Data Backlog' click 'Import backlog' and choose data_backlog.zip from this folder.
set "MACROLIB_BROWSER_ONLY=1"
call start_gui.bat
:fail
echo.
pause
exit /b 1

:end
exit /b 0
