<#
.SYNOPSIS
    构建前端并用 PyInstaller 打包为单文件 Windows 可执行程序。

.DESCRIPTION
    流程：
      1. 在 frontend/ 下执行 npm ci + npm run build，产物写入 frontend/dist/。
      2. 用 PyInstaller --onefile --windowed 打包 backend/desktop.py，
         把 frontend/dist 的静态文件和运行时所需数据一起打进 exe。
      3. 产物位于 dist/DSM-Healthy-Check.exe。

.NOTES
    必须在项目根目录下用项目自己的 venv 运行（.venv\Scripts\python.exe），
    不要污染全局 Python 环境。
#>

$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $PSScriptRoot
Set-Location $RootDir

$VenvPython = Join-Path $RootDir ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    throw "找不到项目虚拟环境: $VenvPython ；请先创建 .venv 并安装 requirements.txt"
}

Write-Host "==> [1/3] 构建前端 (frontend/)" -ForegroundColor Cyan
Push-Location (Join-Path $RootDir "frontend")
try {
    if (Test-Path "package-lock.json") {
        npm ci
    } else {
        npm install
    }
    npm run build
} finally {
    Pop-Location
}

$FrontendDist = Join-Path $RootDir "frontend\dist"
if (-not (Test-Path $FrontendDist)) {
    throw "前端构建未生成 frontend\dist，无法继续打包"
}

Write-Host "==> [2/3] 确认 PyInstaller 可用" -ForegroundColor Cyan
& $VenvPython -m pip show pyinstaller > $null 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "未检测到 PyInstaller，正在安装到项目 venv ..." -ForegroundColor Yellow
    & $VenvPython -m pip install pyinstaller
}

Write-Host "==> [3/3] 使用 PyInstaller 打包 exe" -ForegroundColor Cyan

$IconArg = @()
$IconPath = Join-Path $RootDir "assets\icon.ico"
if (Test-Path $IconPath) {
    $IconArg = @("--icon", $IconPath)
} else {
    Write-Host "未找到 assets\icon.ico，将使用默认图标打包" -ForegroundColor Yellow
}

# --add-data 的分隔符在 Windows 上是分号。
$AddData = "$FrontendDist;frontend_dist"

& $VenvPython -m PyInstaller `
    --name "DSM-Healthy-Check" `
    --onefile `
    --windowed `
    --noconfirm `
    --distpath (Join-Path $RootDir "dist") `
    --workpath (Join-Path $RootDir "build") `
    --specpath (Join-Path $RootDir "build") `
    --add-data $AddData `
    --collect-all webview `
    --collect-submodules uvicorn `
    --hidden-import websockets `
    @IconArg `
    (Join-Path $RootDir "backend\desktop.py")

$ExePath = Join-Path $RootDir "dist\DSM-Healthy-Check.exe"
if (Test-Path $ExePath) {
    Write-Host "`n打包完成: $ExePath" -ForegroundColor Green
} else {
    throw "打包似乎未成功，未找到预期的 exe 文件"
}
