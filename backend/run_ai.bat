@echo off
title MBG AI Service (Port 8083)
cd /d "%~dp0ai_service"
echo ========================================================
echo   Menjalankan Layanan AI MBG (YOLOv8) di Port 8083...
echo ========================================================
call venv\Scripts\activate.bat
python -m uvicorn app.main:app --host 127.0.0.1 --port 8083 --reload
pause
