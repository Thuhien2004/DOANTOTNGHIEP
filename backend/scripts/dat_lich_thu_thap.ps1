# Đặt lịch chạy chay_thu_thap_hang_ngay.ps1 mỗi ngày bằng Windows Task Scheduler (chạy dưới tài khoản hiện tại, không cần quyền quản trị).
#   powershell -File backend\scripts\dat_lich_thu_thap.ps1                 đặt lịch lúc 06:30 mỗi ngày
#   powershell -File backend\scripts\dat_lich_thu_thap.ps1 -Gio 21:15      đổi giờ chạy
#   powershell -File backend\scripts\dat_lich_thu_thap.ps1 -ChayNgay       đặt lịch và chạy thử ngay một lần
#   powershell -File backend\scripts\dat_lich_thu_thap.ps1 -Go             gỡ lịch
# Máy tắt đúng giờ thì tác vụ chạy bù khi máy bật lại; chạy trên pin vẫn được; chỉ chạy khi có mạng; không chạy chồng hai lần.
param([string]$Gio = "06:30", [switch]$Go, [switch]$ChayNgay)

$ten = "KiemTraTinGia-ThuThapNguon"
if ($Go) {
    Unregister-ScheduledTask -TaskName $ten -Confirm:$false -ErrorAction SilentlyContinue
    "Đã gỡ lịch $ten"
    return
}

$ps1 = (Resolve-Path (Join-Path $PSScriptRoot "chay_thu_thap_hang_ngay.ps1")).Path
$hanh_dong = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$ps1`""
$kich_hoat = New-ScheduledTaskTrigger -Daily -At $Gio
$cai_dat = New-ScheduledTaskSettingsSet -StartWhenAvailable -RunOnlyIfNetworkAvailable -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 1)
Register-ScheduledTask -TaskName $ten -Action $hanh_dong -Trigger $kich_hoat -Settings $cai_dat -Force `
    -Description "Thu thập bài từ nguồn chính thống và nguồn kiểm chứng cho hệ thống kiểm tra tin giả (mỗi ngày)." | Out-Null
$t = Get-ScheduledTask -TaskName $ten
"Đã đặt lịch '$ten' chạy mỗi ngày lúc $Gio (trạng thái: $($t.State)). Gỡ bằng: -Go"
if ($ChayNgay) { Start-ScheduledTask -TaskName $ten; "Đã chạy thử, xem data\nguon_ngoai\nhat_ky.log" }
