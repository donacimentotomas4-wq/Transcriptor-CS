@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================================
echo   Transcriptor Cono Sur y Andino (AR / BO / PE / PY)
echo   Iniciando servidor local en http://127.0.0.1:8765
echo   No cierres esta ventana mientras uses la aplicacion.
echo ============================================================
start "" http://127.0.0.1:8765
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8765
pause
