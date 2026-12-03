# Dat tac vu Task Scheduler tu bat 3 dich vu khi dang nhap Windows. Go bo: .\dat_tu_khoi_dong.ps1 -Go
param([switch]$Go)
$ten = 'KiemTraTinGia-KhoiDongDichVu'
if ($Go) { Unregister-ScheduledTask -TaskName $ten -Confirm:$false; "Da go $ten"; return }

$kb = Join-Path $PSScriptRoot 'khoi_dong_dich_vu.ps1'
$hanhDong = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$kb`""
$kichHoat = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
$kichHoat.Delay = 'PT30S'
$caiDat = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
Register-ScheduledTask -TaskName $ten -Action $hanhDong -Trigger $kichHoat -Settings $caiDat `
    -Description 'Tu bat Dich vu AI, Backend, Frontend khi dang nhap Windows' -Force | Out-Null
"Da dat tac vu $ten (chay 30 giay sau khi dang nhap)"
