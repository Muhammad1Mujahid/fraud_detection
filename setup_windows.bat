@echo off
REM ============================================================
REM PayShield - Automated Setup Script (Windows)
REM ============================================================

echo.
echo ==========================================
echo   PayShield - Fraud Detection Setup
echo ==========================================
echo.

REM ── 1. Check Python ──────────────────────────────────────
echo [1/5] Checking Python...
python --version >nul 2>&1
IF %ERRORLEVEL% NEQ 0 (
    echo ERROR: Python not found.
    echo Download from: https://www.python.org/downloads/
    echo Make sure to check "Add Python to PATH" during install
    pause
    exit /b 1
)
python --version
echo Python OK

REM ── 2. Tesseract check ───────────────────────────────────
echo.
echo [2/5] Checking Tesseract OCR...
tesseract --version >nul 2>&1
IF %ERRORLEVEL% NEQ 0 (
    echo.
    echo IMPORTANT: Tesseract OCR is NOT installed.
    echo.
    echo Please install it manually:
    echo   1. Go to: https://github.com/UB-Mannheim/tesseract/wiki
    echo   2. Download: tesseract-ocr-w64-setup-5.x.x.exe
    echo   3. Install to: C:\Program Files\Tesseract-OCR\
    echo   4. Add to PATH: C:\Program Files\Tesseract-OCR\
    echo   5. Re-run this script
    echo.
    pause
    exit /b 1
)
echo Tesseract OK

REM ── 3. Virtual environment ───────────────────────────────
echo.
echo [3/5] Creating virtual environment...
IF NOT EXIST "venv" (
    python -m venv venv
    echo Virtual environment created
) ELSE (
    echo Virtual environment already exists
)
call venv\Scripts\activate.bat

REM ── 4. Install packages ──────────────────────────────────
echo.
echo [4/5] Installing Python packages (this may take 2-3 minutes)...
pip install --upgrade pip --quiet
pip install -r backend\requirements.txt
IF %ERRORLEVEL% NEQ 0 (
    echo ERROR: Package installation failed
    pause
    exit /b 1
)
echo Packages installed OK

REM ── 5. Sample screenshots ────────────────────────────────
echo.
echo [5/5] Generating sample test screenshots...
python sample_screenshots\generate_samples.py
echo Sample screenshots ready

echo.
echo ==========================================
echo   Setup Complete!
echo ==========================================
echo.
echo Next steps:
echo   1. Start backend:   double-click start_server.bat
echo   2. Open browser:    open frontend\index.html
echo   3. Test images in:  sample_screenshots\
echo.
pause
