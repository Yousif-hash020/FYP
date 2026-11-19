@echo off
title NeuroProctor Enterprise - Full Docker Stack
echo ========================================================
echo Launching NeuroProctor Enterprise in Full Docker Mode
echo ========================================================
echo.

cd /d %~dp0

echo [1/3] Building and starting all Docker containers...
docker compose --env-file .env -f infrastructure/compose/compose.yml -f infrastructure/compose/media.yml --profile infra --profile identity --profile app --profile media up -d --build

echo.
echo [2/3] Applying database migrations and seeding demo accounts...
timeout /t 5 >nul
.\apps\api\.venv\Scripts\python.exe scripts\database_setup.py
.\apps\api\.venv\Scripts\python.exe scripts\seed_demo_users.py

echo.
echo ========================================================
echo Docker Containers are UP and RUNNING!
echo Frontend (Web UI) : http://localhost:5173
echo Backend (API Docs): http://localhost:8000/docs
echo Keycloak Console  : http://localhost:8081
echo ========================================================
echo.
timeout /t 3 >nul
start http://localhost:5173
 