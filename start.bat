@echo off
chcp 65001 >nul
title Dirty Data Savior - 一键启动器

echo ========================================================
echo   脏数据一键救星 (Dirty Data Savior) - 本地一键启动
echo ========================================================
echo.

cd /d "%~dp0"

:: 1. 检查并初始化后端环境
echo [1/4] 正在检查后端 Python 环境...
cd backend
if not exist ".venv" (
    echo       正在创建 Python 虚拟环境 .venv ...
    python -m venv .venv
)
echo [2/4] 正在检查并安装后端依赖...
call .venv\Scripts\activate.bat
pip install -r requirements.txt -q

:: 启动后端窗口
echo       正在启动 FastAPI 后端服务 (Port: 8000)...
start "DirtyDataSavior-Backend (8000)" cmd /k "cd /d "%~dp0backend" && call .venv\Scripts\activate.bat && uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload"

cd /d "%~dp0"

:: 2. 检查并初始化前端环境
echo [3/4] 正在检查并同步前端 Node.js 依赖...
cd frontend
call npm install

:: 启动前端窗口
echo [4/4] 正在启动 Vue3 + Vite 前端服务 (Port: 5173)...
start "DirtyDataSavior-Frontend (5173)" cmd /k "cd /d "%~dp0frontend" && npm run dev"

echo.
echo ========================================================
echo   前后端服务已在新窗口启动！
echo   - 前端页面: http://localhost:5173
echo   - 后端文档: http://localhost:8000/docs
echo ========================================================
timeout /t 3 >nul
start http://localhost:5173
