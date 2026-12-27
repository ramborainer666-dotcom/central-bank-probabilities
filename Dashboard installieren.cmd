@echo off
setlocal
cd /d "%~dp0"
echo Central Bank Dashboard - sichtbare Windows-Installation ohne Git oder VBS
py -3 install_windows.py
if errorlevel 1 echo Installation konnte nicht abgeschlossen werden.
echo.
pause
