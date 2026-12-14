@echo off
setlocal
cd /d "%~dp0"

echo ============================================================
echo   Tetouan 24-Hour Load Forecasting Demo (branch: demo-full)
echo ============================================================

set "PY_EXE="
if exist ".venv\Scripts\python.exe" (
    set "PY_EXE=.venv\Scripts\python.exe"
) else (
    where python >nul 2>&1
    if not errorlevel 1 (
        set "PY_EXE=python"
    )
)

if "%PY_EXE%"=="" (
    echo [ERROR] Python not found. Please install Python or create .venv first.
    pause
    exit /b 1
)

echo [INFO] Using Python: %PY_EXE%
"%PY_EXE%" -c "import streamlit" >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Streamlit is not installed in this Python environment.
    echo         Run: "%PY_EXE%" -m pip install -r requirements.txt
    pause
    exit /b 1
)

if not exist "data\tetouan\observations.parquet" (
    echo [INFO] Preparing Tetouan dataset...
    "%PY_EXE%" scripts\tetouan.py prepare
    if errorlevel 1 (
        echo [ERROR] Failed to prepare Tetouan dataset.
        pause
        exit /b 1
    )
)

if not exist "outputs\tetouan_exp_9modes\summary_9modes.csv" (
    echo [INFO] Running 9-modes Tetouan experiment ^(Zones 1-3^)... This may take a few minutes.
    "%PY_EXE%" scripts\experiment_9modes.py
    if errorlevel 1 (
        echo [ERROR] Failed to run 9-modes Tetouan experiment.
        pause
        exit /b 1
    )
)

echo [INFO] Starting Streamlit Demo UI at http://localhost:8501 ...
"%PY_EXE%" -m streamlit run app\tetouan_demo.py
if errorlevel 1 (
    echo [ERROR] Streamlit exited with an error.
    pause
    exit /b 1
)

endlocal
