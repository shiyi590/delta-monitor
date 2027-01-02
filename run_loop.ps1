# 三角洲监控 · Windows 常驻循环
$ErrorActionPreference = "Continue"
$DIR = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $DIR

# 强制清掉代理环境变量，避免商行站点走代理失败
foreach ($k in @("HTTP_PROXY","HTTPS_PROXY","http_proxy","https_proxy","ALL_PROXY","all_proxy","PROXY","proxy")) {
    Remove-Item Env:$k -ErrorAction SilentlyContinue
}
$env:MONITOR_BASE_DIR = $DIR
$env:PYTHONIOENCODING = "utf-8"
$tokenFile = Join-Path $DIR "token.txt"
if (Test-Path $tokenFile) {
    $env:GITHUB_TOKEN = (Get-Content $tokenFile -Raw).Trim()
}

$utf8 = New-Object System.Text.UTF8Encoding($false)
$logPath = Join-Path $DIR "run_loop.log"
function Log($msg) {
    $line = "{0} {1}`r`n" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $msg
    [System.IO.File]::AppendAllText($logPath, $line, $utf8)
}

function Resolve-PythonExe {
    $runtimeRoot = "C:\Users\Administrator\AppData\Local\Doubao\User Data\sandbox_runtime\bases"
    $candidates = @()
    if (Test-Path $runtimeRoot) {
        $candidates += Get-ChildItem $runtimeRoot -Recurse -Filter python.exe -ErrorAction SilentlyContinue |
            Select-Object -ExpandProperty FullName
    }
    $candidates += "python"
    foreach ($c in $candidates) {
        if ($c -ne "python" -and -not (Test-Path $c)) { continue }
        & $c -c "import requests, bs4" 2>$null
        if ($LASTEXITCODE -eq 0) { return $c }
    }
    return "python"
}

$pythonExe = Resolve-PythonExe

# 单实例互斥锁：先抢锁，拿不到立即退出
$mutex = New-Object System.Threading.Mutex($false, "Global\DeltaMonitorRunLoopMutex")
if (-not $mutex.WaitOne(0)) { exit 0 }

try {
    Log "常驻监控循环启动（PID $PID，Python $pythonExe）"
    while ($true) {
        $pause = Join-Path $DIR "pause.txt"
        if (Test-Path $pause) { Start-Sleep -Seconds 60; continue }

        Log "=== 监控轮次开始 ==="
        & $pythonExe (Join-Path $DIR "monitor.py")
        Log "monitor.py 退出码 $LASTEXITCODE"

        & $pythonExe (Join-Path $DIR "upload_git.py")
        Log "本轮上传完成"

        # 定时触发云端 Actions（脚本内部 30 分钟节流，失败不阻断主循环）
        & $pythonExe (Join-Path $DIR "dispatch_cloud.py")

        Log "等待 30 秒"
        Start-Sleep -Seconds 30
    }
} finally {
    $mutex.ReleaseMutex()
    $mutex.Dispose()
}
