@echo off
rem Starts the MacroSeries Studio GUI and opens it in the browser. Close this window to stop it.
rem Extra options are passed on, e.g.:  start_gui.bat --demo   (built-in sample data, no internet)
rem Without the one-time setup (setup.bat) the browser-only version is opened instead.
rem MACROLIB_BROWSER_ONLY=1 forces the browser-only version (used by first_start.bat).
setlocal
cd /d "%~dp0"
if exist .venv\Scripts\python.exe if not defined MACROLIB_BROWSER_ONLY (
    .venv\Scripts\python -m macro_library.cli gui %*
    rem The window closes by itself when the GUI tab is closed; it stays open only after an error.
    if errorlevel 1 if not defined MACROLIB_NO_PAUSE pause
    exit /b
)
set "PAGE=%~dp0macro_library\web\static\index.html"
echo ==========================================================================
echo  MacroSeries Studio - browser-only version ^(the setup has not been run^)
echo ==========================================================================
echo  Opening: %PAGE%
echo.
echo  What works now, without any setup:
echo    - search the series catalog, plot and compare series
echo    - download Central Bank of Brazil ^(BCB^) series, import CSV files
echo    - import a data backlog ^(.zip / .tar.gz / folder^) - works offline
echo    - "Start Python in the browser" ^(needs internet the first time^)
echo.
echo  For the full version ^(every data source incl. FRED and Yahoo, disk cache,
echo  the terminal commands and the tests^), run the one-time setup:
echo.
echo      double-click setup.bat   ^(needs internet once; see README.md, section 2^)
echo.
echo  and then start the GUI again with start_gui.bat
echo ==========================================================================
if not "%~1"=="" echo  Note: the options "%*" need the full version; they were ignored.
start "" "%PAGE%"
echo  If no browser window opens, open this file in your browser: %PAGE%
if not defined MACROLIB_NO_PAUSE pause
exit /b 0
