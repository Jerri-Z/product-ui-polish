# 手机模拟器一键截图工具
# 用法：
#   .\shot_mobile.ps1 home        # 截一张，命名 home_01.png
#   .\shot_mobile.ps1             # 交互模式，输页面名连续截，空回车退出
# 使用前修改下面三个变量：$adb / $device / $shotDir

param([string]$PageName = "")

$adb = "D:\application\雷电模拟器\install\leidian\LDPlayer14\adb.exe"
$device = "emulator-5554"
$shotDir = "C:\path\to\prototype\screenshots"

if (-not (Test-Path $shotDir)) { New-Item -ItemType Directory -Path $shotDir | Out-Null }

function Take-Shot([string]$name) {
    $existing = Get-ChildItem $shotDir -Filter "${name}_*.png" -ErrorAction SilentlyContinue
    $seq = ($existing.Count + 1).ToString("00")
    $file = Join-Path $shotDir "${name}_${seq}.png"
    & $adb -s $device shell screencap -p /sdcard/_shot_tmp.png 2>$null
    & $adb -s $device pull /sdcard/_shot_tmp.png $file 2>$null
    & $adb -s $device shell rm /sdcard/_shot_tmp.png 2>$null
    if (Test-Path $file) {
        $size = [math]::Round((Get-Item $file).Length / 1KB)
        Write-Host "OK  ->  $file  (${size} KB)" -ForegroundColor Green
    } else {
        Write-Host "FAIL：截图失败，确认模拟器在运行" -ForegroundColor Red
    }
}

if ($PageName -ne "") {
    Take-Shot $PageName
} else {
    Write-Host "交互模式：输页面名回车截图，直接回车退出" -ForegroundColor Cyan
    Write-Host "命名建议：模块简写_页面，如 home / view-main / edit-toolbar"
    while ($true) {
        $name = Read-Host "页面名"
        if ([string]::IsNullOrWhiteSpace($name)) { break }
        Take-Shot $name.Trim()
    }
}
