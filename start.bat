@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul

cd /d "%~dp0"

rem 隔离外部 Python 环境变量，优先使用当前目录的独立 .venv
set "PYTHONNOUSERSITE=1"
set "PYTHONUTF8=1"
set "PYTHONPATH="
set "PYTHONHOME="

set "PORT=8000"
if exist ".env" (
    for /f "usebackq tokens=1,* delims==" %%A in (".env") do (
        set "K=%%A"
        if /i "!K!"=="APP_PORT" (
            if not "%%B"=="" set "PORT=%%B"
        )
    )
)

echo ==========================================
echo  特殊用餐信息展示大屏服务启动中...
echo  展示大屏: http://localhost:%PORT%/
echo  管理后台: http://localhost:%PORT%/admin
echo  健康检查: http://localhost:%PORT%/api/health
echo  默认账号: admin / admin123
echo ==========================================

if exist ".\.venv\Scripts\python.exe" (
    ".\.venv\Scripts\python.exe" -m uvicorn backend.main:app --host 0.0.0.0 --port %PORT%
    goto :eof
)

where uv >nul 2>nul
if %ERRORLEVEL%==0 (
    uv run --no-dev uvicorn backend.main:app --host 0.0.0.0 --port %PORT%
    goto :eof
)

where python >nul 2>nul
if %ERRORLEVEL%==0 (
    python -m uvicorn backend.main:app --host 0.0.0.0 --port %PORT%
    goto :eof
)

echo [错误] 未检测到 .venv、uv 或 python，请先安装 Python 3.12 并创建虚拟环境。
pause
exit /b 1
