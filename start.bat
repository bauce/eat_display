@echo off
setlocal enabledelayedexpansion

cd /d "%~dp0"

rem Isolate from any existing system Python and resolve local OpenSSL/SQLite DLLs
set "PYTHONNOUSERSITE=1"
set "PYTHONUTF8=1"
set "PYTHONPATH="
set "PYTHONHOME="
set "PATH=%~dp0.venv\Scripts;%~dp0python\DLLs;%~dp0python;%PATH%"

set "PORT=8000"
if exist ".env" (
    for /f "usebackq eol=# tokens=1,* delims==" %%A in (".env") do (
        set "K=%%A"
        set "K=!K: =!"
        if /i "!K!"=="APP_PORT" (
            if not "%%B"=="" (
                set "PORT=%%B"
                set "PORT=!PORT: =!"
            )
        )
    )
)

echo ============================================================
echo  Eat Display Server Starting...
echo  Big Screen : http://localhost:%PORT%/
echo  Admin Page : http://localhost:%PORT%/admin
echo  Health API : http://localhost:%PORT%/api/health
echo  Default    : admin / admin123
echo ============================================================
echo.

if exist ".\.venv\Scripts\python.exe" (
    ".\.venv\Scripts\python.exe" -m uvicorn backend.main:app --host 0.0.0.0 --port %PORT%
    if errorlevel 1 pause
    goto :eof
)

where uv >nul 2>nul
if %ERRORLEVEL%==0 (
    uv run --no-dev uvicorn backend.main:app --host 0.0.0.0 --port %PORT%
    if errorlevel 1 pause
    goto :eof
)

where python >nul 2>nul
if %ERRORLEVEL%==0 (
    python -m uvicorn backend.main:app --host 0.0.0.0 --port %PORT%
    if errorlevel 1 pause
    goto :eof
)

echo [ERROR] No .venv, uv, or python found. Please install Python 3.12 first.
pause
exit /b 1
