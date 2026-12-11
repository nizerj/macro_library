@echo off
rem Run on a machine WITH internet. Downloads every package macro_library needs into
rem .\wheelhouse. Copy the whole project folder (including wheelhouse) to the offline
rem machine and run setup.bat there. Both machines must use the same Windows and the
rem same Python version.
setlocal
cd /d "%~dp0"
set "PY=python"
where py >nul 2>nul && set "PY=py -3"
%PY% -m pip download -d wheelhouse ".[dev]" "setuptools>=64" wheel || (echo Download failed. & pause & exit /b 1)
echo Done. Copy this folder (with "wheelhouse") to the offline machine and run setup.bat
pause
