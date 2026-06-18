@echo off
REM PayShield - Start Backend Server (Windows)

cd /d "%~dp0"

IF EXIST "venv\Scripts\activate.bat" (
    call venv\Scripts\activate.bat
)

echo.
echo ==========================================
echo   PayShield Backend Starting...
echo ==========================================
echo.
echo   API URL:      http://localhost:5000
echo   Health Check: http://localhost:5000/api/health
echo   Open: frontend\index.html in your browser
echo.
echo   Press Ctrl+C to stop
echo.

cd backend
python app.py
pause
