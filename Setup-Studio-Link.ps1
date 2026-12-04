$ErrorActionPreference = 'Stop'
$source = Join-Path $PSScriptRoot 'desktop'
if (-not (Test-Path (Join-Path $source 'app.py'))) {
  Write-Host 'پوشهٔ desktop کنار Setup پیدا نشد. ابتدا بستهٔ سورس را کامل Extract کن.' -ForegroundColor Red
  exit 2
}
$launcher = Get-Command py.exe -ErrorAction SilentlyContinue
if ($null -eq $launcher) {
  Write-Host 'Python Launcher (py.exe) پیدا نشد. Python 3.11+ نسخهٔ 64-bit را از وب‌سایت رسمی نصب کن و Setup را دوباره اجرا کن:' -ForegroundColor Yellow
  Write-Host 'https://www.python.org/downloads/windows/'
  Start-Process 'https://www.python.org/downloads/windows/'
  exit 2
}
& $launcher.Source -3 -c "import sys,struct; sys.exit(0 if sys.version_info >= (3,11) and struct.calcsize('P') == 8 else 1)"
if ($LASTEXITCODE -ne 0) {
  Write-Host 'Python 3.11+ نسخهٔ 64-bit لازم است. از وب‌سایت رسمی نصب کن و دوباره اجرا کن:' -ForegroundColor Yellow
  Write-Host 'https://www.python.org/downloads/windows/'
  Start-Process 'https://www.python.org/downloads/windows/'
  exit 2
}
$install = Join-Path $env:LOCALAPPDATA 'Programs\Studio Link'
if (Test-Path $install) {
  Write-Host 'نسخهٔ قبلی در همان پوشه وجود دارد. فایل‌های برنامه به‌روزرسانی می‌شوند؛ داده‌های محلی جدا می‌مانند.' -ForegroundColor Yellow
  $answer = Read-Host 'ادامه بدهم؟ (Y/N)'
  if ($answer -notin @('Y','y')) { Write-Host 'نصب لغو شد.'; exit 1 }
}
New-Item -ItemType Directory -Force -Path $install | Out-Null
Copy-Item -Path (Join-Path $source '*') -Destination $install -Recurse -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'Uninstall-Studio-Link.ps1') -Destination (Join-Path $install 'Uninstall-Studio-Link.ps1') -Force
$shell = New-Object -ComObject WScript.Shell
$menuRoot = $shell.SpecialFolders('Programs')
$menu = Join-Path $menuRoot 'Studio Link'
$desktop = $shell.SpecialFolders('Desktop')
New-Item -ItemType Directory -Force -Path $menu | Out-Null
$links = @(
  @{Path=(Join-Path $menu 'استودیو لینک.lnk'); Target=(Join-Path $install 'Start-Windows.cmd'); Args=''; Work=$install},
  @{Path=(Join-Path $desktop 'استودیو لینک.lnk'); Target=(Join-Path $install 'Start-Windows.cmd'); Args=''; Work=$install},
  @{Path=(Join-Path $menu 'حذف نسخهٔ سورس.lnk'); Target='powershell.exe'; Args="-NoLogo -NoProfile -ExecutionPolicy Bypass -File `"$(Join-Path $install 'Uninstall-Studio-Link.ps1')`""; Work=$install}
)
foreach ($item in $links) {
  $shortcut = $shell.CreateShortcut($item.Path)
  $shortcut.TargetPath = $item.Target
  $shortcut.Arguments = $item.Args
  $shortcut.WorkingDirectory = $item.Work
  $shortcut.Save()
}
Write-Host ''
Write-Host 'استودیو لینک نصب شد؛ برای اجرا از منوی Start یا دسکتاپ استفاده کن.' -ForegroundColor Green
Write-Host 'این نسخه به Python 3.11+ نیاز دارد و نصب‌کنندهٔ exe امضاشده نیست.'
Write-Host 'داده‌های محلی در %LOCALAPPDATA%\TarikhShowBridge هستند و با حذف برنامه پاک نمی‌شوند.'
