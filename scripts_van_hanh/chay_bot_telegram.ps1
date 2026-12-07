# Chay bot Telegram. Token va khoa API duoc luu trong bot\.env (khong dua len Git).
$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$goc = Split-Path $PSScriptRoot -Parent
$tepEnv = Join-Path $goc 'bot\.env'
$api = 'http://localhost:8000'

function Test-KetNoi($url) {
    try { Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 15 | Out-Null; return $true }
    catch { return [bool]$_.Exception.Response }
}

function Invoke-ThuLai([scriptblock]$viec) {
    for ($i = 1; ; $i++) {
        try { return & $viec }
        catch { if ($i -ge 5 -or $_.Exception.Response) { throw }; Start-Sleep -Seconds $i }
    }
}

function Read-BiMat($loiNhac) {
    $s = Read-Host $loiNhac -AsSecureString
    return [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($s)).Trim()
}

if (-not (Test-KetNoi "$api/health")) { Write-Host 'Backend chua chay. Hay chay scripts_van_hanh\khoi_dong_dich_vu.ps1 truoc.'; exit 1 }
try { Invoke-ThuLai { if (-not (Test-KetNoi 'https://api.telegram.org/bot0:x/getMe')) { throw 'mat ket noi' } } }
catch { Write-Host 'May tinh KHONG ket noi duoc api.telegram.org. Hay doi sang mang khac roi chay lai.'; exit 1 }
Write-Host 'Backend va Telegram: ket noi duoc.'

if (Test-Path $tepEnv) {
    $cauHinh = @{}
    Get-Content $tepEnv | ForEach-Object { $k, $v = $_ -split '=', 2; $cauHinh[$k] = $v }
    $token = $cauHinh['TELEGRAM_BOT_TOKEN']; $khoa = $cauHinh['TINGIA_API_KEY']
} else {
    $token = Read-BiMat 'Dan token cua @BotFather (chuot phai de dan), roi Enter'
    $khoa = Read-BiMat 'Dan khoa API (bat dau bang tg_), roi Enter'
}

try { $bot = (Invoke-ThuLai { Invoke-RestMethod -Uri "https://api.telegram.org/bot$token/getMe" -TimeoutSec 15 }).result }
catch {
    if ($_.Exception.Response) { Write-Host 'Token Telegram khong dung. Xoa bot\.env (neu co) roi chay lai.' }
    else { Write-Host 'Ket noi Telegram bi ngat. Hay chay lai.' }
    exit 1
}
try { Invoke-RestMethod -Uri "$api/api/v1/usage" -Headers @{ 'X-API-Key' = $khoa } -TimeoutSec 15 | Out-Null }
catch { Write-Host 'Khoa API khong dung hoac da bi thu hoi. Xoa bot\.env (neu co) roi chay lai.'; exit 1 }

Set-Content -Path $tepEnv -Value "TELEGRAM_BOT_TOKEN=$token", "TINGIA_API_KEY=$khoa" -Encoding ascii
$env:TELEGRAM_BOT_TOKEN = $token
$env:TINGIA_API_KEY = $khoa
$env:TINGIA_API_URL = $api
Write-Host "Mo Telegram tren dien thoai, tim @$($bot.username), bam Start. Nhan Ctrl+C de tat bot."
& (Join-Path $goc '.venv\Scripts\python.exe') (Join-Path $goc 'bot\telegram_bot.py')
