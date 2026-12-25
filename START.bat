@echo off
setlocal
cd /d "%~dp0"

set "PY="
if defined PROGTRACK_PYTHON if exist "%PROGTRACK_PYTHON%" set "PY=%PROGTRACK_PYTHON%"
if not defined PY if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
if not defined PY (
    where conda >nul 2>&1
    if not errorlevel 1 (
        for /f "delims=" %%I in ('conda run -n ml python -c "import sys; print(sys.executable)" 2^>nul') do (
            if exist "%%I" set "PY=%%I"
        )
    )
)
if not defined PY if exist "C:\Dev\envs\conda\ml\python.exe" set "PY=C:\Dev\envs\conda\ml\python.exe"
if not defined PY (
    where py >nul 2>&1 && (
        for /f "delims=" %%I in ('py -3.12 -c "import sys; print(sys.executable)" 2^>nul') do set "PY=%%I"
    )
)
if not defined PY (
    where python >nul 2>&1 && (
        for /f "delims=" %%I in ('where python') do (
            if not defined PY set "PY=%%I"
        )
    )
)

if not defined PY (
    echo Error: No compatible Python 3.12 environment found.
    echo Set PROGTRACK_PYTHON or create .venv and run: pip install -r requirements.txt
    pause
    exit /b 1
)

echo Using Python: %PY%
"%PY%" -c "import fastapi, uvicorn, pandas, sklearn, streamlit" >nul 2>&1
if errorlevel 1 (
    echo Error: Selected Python environment is missing required dependencies.
    echo Run: "%PY%" -m pip install -r requirements.txt
    pause
    exit /b 1
)

if not exist "frontend\dist\index.html" (
    echo frontend\dist\index.html not found. Building React frontend...
    pushd frontend
    call npm ci && call npm run build
    if errorlevel 1 (
        popd
        goto failed
    )
    popd
)

"%PY%" launch.py
if errorlevel 1 goto failed
exit /b 0

:failed
echo Startup failed. Review the error message above.
pause
exit /b 1
