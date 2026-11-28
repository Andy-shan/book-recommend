# 一键启动后端(8000) + 前端(5173)，仅 Windows PowerShell 用；macOS/Linux 见 README 的两条命令
#
#   .\dev.ps1              启动并在浏览器打开首页
#   .\dev.ps1 -NoBrowser   只启动，不开浏览器
#   .\dev.ps1 -Stop        停掉本项目起的 8000 / 5173 进程
#
# 前置：backend\.venv 已建好并装完 requirements.txt，frontend\node_modules 已 npm install。
# 没做的话先按 README「从零启动」走一遍。

param(
    [switch]$NoBrowser,
    [switch]$Stop
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendDir = Join-Path $root 'backend'
$frontendDir = Join-Path $root 'frontend'
$python = Join-Path $backendDir '.venv\Scripts\python.exe'

function Stop-Tree([int]$ProcessId) {
    $children = Get-CimInstance Win32_Process -Filter "ParentProcessId=$ProcessId" -ErrorAction SilentlyContinue
    foreach ($child in $children) { Stop-Tree -ProcessId $child.ProcessId }
    Stop-Process -Id $ProcessId -Force -ErrorAction SilentlyContinue
}

function Stop-Port([int]$Port) {
    $conn = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue
    if ($conn) {
        Stop-Tree -ProcessId $conn[0].OwningProcess
        "已停止占用 $Port 的进程 (pid=$($conn[0].OwningProcess))"
    } else {
        "端口 $Port 空闲"
    }
}

if ($Stop) {
    Stop-Port 8000
    Stop-Port 5173
    return
}

if (-not (Test-Path -LiteralPath $python)) {
    throw "找不到 $python，请先在 backend 下建虚拟环境并安装依赖（见 README）"
}
if (-not (Test-Path -LiteralPath (Join-Path $frontendDir 'node_modules'))) {
    throw "找不到 frontend\node_modules，请先执行 npm install"
}

Start-Process -FilePath $python -ArgumentList 'manage.py', 'runserver', '127.0.0.1:8000', '--noreload' `
    -WorkingDirectory $backendDir -WindowStyle Hidden
Start-Process -FilePath 'cmd.exe' -ArgumentList '/c', 'npm run dev' `
    -WorkingDirectory $frontendDir -WindowStyle Hidden

# 等端口真正 listen，最多 20 秒
$deadline = (Get-Date).AddSeconds(20)
while ((Get-Date) -lt $deadline) {
    $ok = (Get-NetTCPConnection -State Listen -LocalPort 8000 -ErrorAction SilentlyContinue) -and
          (Get-NetTCPConnection -State Listen -LocalPort 5173 -ErrorAction SilentlyContinue)
    if ($ok) { break }
    Start-Sleep -Seconds 1
}

"后端  http://127.0.0.1:8000  (API 文档 /api/schema/swagger-ui/)"
"前端  http://localhost:5173  (接口经 Vite 代理转发到 8000)"
"停止： .\dev.ps1 -Stop"

if (-not $NoBrowser) { Start-Process 'http://localhost:5173' }
