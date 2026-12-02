$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $RootDir

Write-Host "========================================================" -ForegroundColor Cyan
Write-Host "  脏数据一键救星 (Dirty Data Savior) - PowerShell 一键启动" -ForegroundColor Cyan
Write-Host "========================================================" -ForegroundColor Cyan

# 1. 准备后端
Write-Host "`n[1/4] 检查后端 Python 虚拟环境..." -ForegroundColor Yellow
$BackendDir = Join-Path $RootDir "backend"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Host "      正在创建虚拟环境 .venv ..."
    python -m venv (Join-Path $BackendDir ".venv")
}

Write-Host "[2/4] 安装/同步后端 Python 依赖..." -ForegroundColor Yellow
& $VenvPython -m pip install -r (Join-Path $BackendDir "requirements.txt") -q

Write-Host "      正在后台窗口启动 FastAPI 后端 (http://localhost:8000)..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$BackendDir'; .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload"

# 2. 准备前端
Write-Host "`n[3/4] 检查并同步前端依赖 (npm install)..." -ForegroundColor Yellow
$FrontendDir = Join-Path $RootDir "frontend"
Push-Location $FrontendDir
npm install
Pop-Location

Write-Host "[4/4] 正在后台窗口启动 Vite 前端 (http://localhost:5173)..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$FrontendDir'; npm run dev"

Write-Host "`n========================================================" -ForegroundColor Cyan
Write-Host "  启动完成！" -ForegroundColor Green
Write-Host "  - 前端访问地址: http://localhost:5173"
Write-Host "  - 后端 API 文档: http://localhost:8000/docs"
Write-Host "========================================================" -ForegroundColor Cyan

Start-Sleep -Seconds 2
Start-Process "http://localhost:5173"
