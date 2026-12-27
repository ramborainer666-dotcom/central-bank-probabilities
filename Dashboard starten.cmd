@echo off
setlocal
cd /d "%~dp0"
echo Central Bank Dashboard startet lokal auf http://127.0.0.1:8766/dashboard/index.html
echo Kein Git-Abgleich und keine stillen Software-Updates.
py -3 local_server.py
if errorlevel 1 echo Server konnte nicht gestartet werden. Port 8766 pruefen.
pause
