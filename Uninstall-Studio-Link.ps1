$ErrorActionPreference = 'Stop'
$install = Join-Path $env:LOCALAPPDATA 'Programs\Studio Link'
$shell = New-Object -ComObject WScript.Shell
$menuRoot = $shell.SpecialFolders('Programs')
$menu = Join-Path $menuRoot 'Studio Link'
$desktopFolder = $shell.SpecialFolders('Desktop')
$desktopLink = Join-Path $desktopFolder 'استودیو لینک.lnk'
if (-not (Test-Path $install)) { Write-Host 'پوشهٔ برنامه پیدا نشد.'; exit 0 }
Write-Host "این کار تمام فایل‌های داخل پوشهٔ نصب زیر را پاک می‌کند: $install" -ForegroundColor Yellow
Write-Host 'پیش از ادامه، هر فایل شخصی را از پوشهٔ نصب بیرون ببر.'
Write-Host 'داده‌ها و کلیدها در %LOCALAPPDATA%\TarikhShowBridge جدا هستند و این اسکریپت به آن‌ها دست نمی‌زند.'
$answer = Read-Host 'برای تأیید، Y بنویس'
if ($answer -notin @('Y','y')) { Write-Host 'حذف لغو شد.'; exit 1 }
Remove-Item -LiteralPath $install -Recurse -Force
Remove-Item -LiteralPath $desktopLink -Force -ErrorAction SilentlyContinue
$knownLinks = @('استودیو لینک.lnk','راهنمای فارسی.lnk','راهنمای ورود GitHub.lnk','حذف نسخهٔ سورس.lnk')
foreach ($name in $knownLinks) { Remove-Item -LiteralPath (Join-Path $menu $name) -Force -ErrorAction SilentlyContinue }
if ((Test-Path $menu) -and -not (Get-ChildItem -LiteralPath $menu -Force | Select-Object -First 1)) {
  Remove-Item -LiteralPath $menu -Force -ErrorAction SilentlyContinue
}
Write-Host 'فایل‌های نصب حذف شدند؛ داده‌های محلی دست‌نخورده‌اند.' -ForegroundColor Green
