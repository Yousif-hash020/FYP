@echo off
title NeuroProctor Enterprise Local Launcher
echo ========================================================
echo Starting NeuroProctor Enterprise Local Development Stack
echo ========================================================
echo.

cd /d %~dp0

echo [1/3] Ensuring Docker infrastructure is active...
.\apps\api\.venv\Scripts\python.exe scripts\prepare_windows_media.py --start
if errorlevel 1 exit /b 1
if not exist artifacts\media mkdir artifacts\media

echo.
echo [2/3] Launching FastAPI Backend (Port 8000)...
start "NeuroProctor Backend" /b .\apps\api\.venv\Scripts\python.exe scripts\serve_local_api.py > artifacts\media\host-api.log 2>&1

echo.
echo [3/3] Launching React Vite Frontend (Port 5173)...
start "NeuroProctor Frontend" /b cmd /c "cd apps\web && npm run dev -- --host 127.0.0.1 > ..\..\artifacts\media\host-web.log 2>&1"

echo.
echo ========================================================
echo System is launching!
echo Frontend UI : http://localhost:5173
echo API Swagger : http://localhost:8000/docs
echo Keycloak    : http://localhost:8081
echo ========================================================
echo.
timeout /t 3 >nul
start http://localhost:5173
