@echo off
setlocal
cd /d "%~dp0"
if exist "tools\ketket.py" goto find_python
echo The Development Center launcher must be inside the portal directory.
goto failed
:find_python
py -3 -c "import sys; raise SystemExit(sys.version_info < (3, 11))" >nul 2>nul
if %errorlevel% equ 0 goto use_launcher
python -c "import sys; raise SystemExit(sys.version_info < (3, 11))" >nul 2>nul
if %errorlevel% equ 0 goto use_python
echo Python 3.11 or newer was not found. Install Python or enable its launcher.
goto failed
:use_launcher
py -3 -B -m tools.studio_entry %*
if errorlevel 1 goto failed
exit /b 0
:use_python
python -B -m tools.studio_entry %*
if errorlevel 1 goto failed
exit /b 0
:failed
pause
exit /b 1
