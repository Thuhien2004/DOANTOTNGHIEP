# Thu thập nguồn đối chiếu ngoài rồi báo Dịch vụ AI nạp lại chỉ mục. Dùng cho tác vụ đặt lịch hằng ngày (xem dat_lich_thu_thap.ps1).
# Có thể chạy tay: powershell -File backend\scripts\chay_thu_thap_hang_ngay.ps1
# Nhật ký: data\nguon_ngoai\nhat_ky.log (tự cắt gọn). Dịch vụ AI chưa chạy thì chỉ thu thập, lần khởi động sau sẽ tự nạp bài mới.
$goc = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$py = Join-Path $goc ".venv\Scripts\python.exe"
$log = Join-Path $goc "data\nguon_ngoai\nhat_ky.log"
$tam = Join-Path $env:TEMP "thu_thap_nguon_ngoai.out"
New-Item -ItemType Directory -Force (Split-Path $log) | Out-Null

function Ghi([string]$noi_dung) { "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $noi_dung" | Add-Content -Encoding UTF8 -Path $log }

Ghi "=== Bắt đầu thu thập"
if (-not (Test-Path $py)) { Ghi "LỖI: không thấy $py"; exit 2 }

$tien_trinh = Start-Process -FilePath $py -WorkingDirectory (Join-Path $goc "backend") -Wait -PassThru -WindowStyle Hidden `
    -ArgumentList "-X", "utf8", "scripts/thu_thap_nguon_ngoai.py", "--xoa-bai-cu" `
    -RedirectStandardOutput $tam -RedirectStandardError "$tam.err"
Get-Content $tam -Encoding UTF8 | Where-Object { $_ -match "^==|bài mới|^Đã|!" } | ForEach-Object { Ghi "  $_" }
if ($tien_trinh.ExitCode -ne 0) {
    Ghi "LỖI: bộ thu thập thoát với mã $($tien_trinh.ExitCode)"
    Get-Content "$tam.err" -Encoding UTF8 -Tail 5 | ForEach-Object { Ghi "  $_" }
    exit $tien_trinh.ExitCode
}

try {
    $kq = Invoke-RestMethod -Uri "http://127.0.0.1:8001/ai/evidence/external/reload" -Method Post -TimeoutSec 300
    Ghi "Đã nạp lại chỉ mục: $($kq | ConvertTo-Json -Compress)"
} catch {
    Ghi "Chưa nạp lại được chỉ mục (Dịch vụ AI chưa chạy hoặc chưa nạp mô hình): $($_.Exception.Message)"
}

$dong = @(Get-Content $log -Encoding UTF8)
if ($dong.Count -gt 3000) { $dong | Select-Object -Last 2000 | Set-Content -Encoding UTF8 -Path $log }  # giữ nhật ký gọn
Ghi "=== Xong"
