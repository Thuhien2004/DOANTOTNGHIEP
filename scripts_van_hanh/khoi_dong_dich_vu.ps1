# Bat 3 dich vu (AI 8001, Backend 8000, Frontend 5173) neu chua chay. Nhat ky: data\nhat_ky_dich_vu\
$goc = Split-Path $PSScriptRoot -Parent
$py = Join-Path $goc '.venv\Scripts\python.exe'
$nk = Join-Path $goc 'data\nhat_ky_dich_vu'
New-Item -ItemType Directory -Force $nk | Out-Null

function Dang-Chay($cong) { [bool](Get-NetTCPConnection -LocalPort $cong -State Listen -ErrorAction SilentlyContinue) }

function Bat-Dich-Vu($ten, $cong, $file, $thamSo, $thuMuc) {
    if (Dang-Chay $cong) { "$(Get-Date -f s) $ten da chay (cong $cong)" | Add-Content "$nk\khoi_dong.log"; return }
    Start-Process $file -ArgumentList $thamSo -WorkingDirectory $thuMuc -WindowStyle Hidden `
        -RedirectStandardOutput "$nk\$ten.log" -RedirectStandardError "$nk\$ten.err"
    "$(Get-Date -f s) da bat $ten (cong $cong)" | Add-Content "$nk\khoi_dong.log"
}

Bat-Dich-Vu 'ai' 8001 $py @('-m', 'uvicorn', 'app.main:app', '--port', '8001') (Join-Path $goc 'ai_service')
Start-Sleep -Seconds 5
Bat-Dich-Vu 'backend' 8000 $py @('-m', 'uvicorn', 'app.main:app', '--port', '8000') (Join-Path $goc 'backend')
Bat-Dich-Vu 'frontend' 5173 'C:\Program Files\nodejs\npm.cmd' @('run', 'dev') (Join-Path $goc 'frontend\frontend')
