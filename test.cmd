@echo off
setlocal
cd /d "%~dp0"
set "PYTHONHOME="
set "PYTHONPATH="
set "PYTHONNOUSERSITE=1"
if not exist ".runtime\ready" call build.cmd
if not exist ".runtime\ready" exit /b 1
".runtime\tools\python.exe" -m unittest discover -s tests -v
pause
