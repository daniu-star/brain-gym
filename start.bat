@echo off
setlocal EnableExtensions
chcp 65001 >nul
title 健脑房 - 一键启动

set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"
cd /d "%ROOT%"

:: 优先使用已验证依赖齐全的 Python 3.14，否则回退系统 PATH 的 python
set "PY=C:\Python314\python.exe"
if not exist "%PY%" set "PY=python"
set "PYTHONIOENCODING=utf-8"
set "PYTHONPATH=%ROOT%\packages"

echo.
echo ================================================
echo   健脑房 · 正在清理旧进程并启动最新本地环境
echo   Python: %PY%
echo ================================================
echo.

:: 0. 自动清理占用 8000 / 8011 端口的旧版残留进程，防止加载陈旧后端代码
powershell -NoProfile -Command "foreach($pt in 8000,8011){ $pids = (Get-NetTCPConnection -LocalPort $pt -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique); foreach($p in $pids){ if($p -gt 4){ Stop-Process -Id $p -Force -ErrorAction SilentlyContinue } } }; Start-Sleep -Milliseconds 400"

:: 1. 启动最新后端 API (:8000)
echo [1/3] 正在启动后端服务 ^(http://127.0.0.1:8000^)...
start "BrainGym API (:8000)" /MIN /D "%ROOT%\apps\api" cmd /k "set PYTHONIOENCODING=utf-8 && set PYTHONPATH=%ROOT%\packages && "%PY%" -m uvicorn app.main:app --host 127.0.0.1 --port 8000"

:: 2. 启动前端与反代服务 (:8011 -> /api -> :8000)
echo [2/3] 正在启动前端服务 ^(http://127.0.0.1:8011^)...
start "BrainGym Web (:8011)" /MIN /D "%ROOT%" cmd /k "set PYTHONIOENCODING=utf-8 && "%PY%" scripts\dev.py --port 8011 --api 8000"

:: 3. 等待服务就绪（最多 12 秒）后自动打开浏览器
echo [3/3] 等待服务就绪...
powershell -NoProfile -Command "$ok=$false; for($i=0;$i -lt 24;$i++){ try { $r=Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 'http://127.0.0.1:8000/health'; $w=Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 'http://127.0.0.1:8011/index.html'; if($r.StatusCode -eq 200 -and $w.StatusCode -eq 200){ $ok=$true; break } } catch {}; Start-Sleep -Milliseconds 500 }; if(-not $ok){ exit 1 }"

if errorlevel 1 (
    echo.
    echo [警告] 服务启动超时，请检查最小化的 BrainGym API / Web 窗口日志。
    pause
    exit /b 1
)

echo.
echo 已就绪！正在打开浏览器：http://127.0.0.1:8011/index.html#/
echo （如需停止服务，直接关闭任务栏中的 BrainGym API 与 BrainGym Web 窗口即可）
start "" "http://127.0.0.1:8011/index.html#/"
timeout /t 2 >nul
exit /b 0
