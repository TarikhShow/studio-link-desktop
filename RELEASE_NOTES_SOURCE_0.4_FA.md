# استودیو لینک ۰٫۴ — پیش‌نمایش سورس و Setup Script

این Release یک **بستهٔ سورس** است و فایل `Setup.exe` ندارد. داخل ZIP، فایل‌های `Setup-Studio-Link.cmd` و `Setup-Studio-Link.ps1` قرار دارند؛ پیش‌نیاز نصب، Python 3.11+ نسخهٔ ۶۴بیتی همراه Windows Python Launcher است.

- نصب فقط برای حساب فعلی Windows است؛ Administrator یا سرویس پس‌زمینه لازم نیست.
- Login اختیاری از Settings و فقط پس از ثبت Client ID یک GitHub App آغاز می‌شود؛ هنوز GitHub backup/restore فایل‌های شخصی فعال نیست.
- Worker جفت‌سازی Cloudflare در این نسخه deploy نشده است.
- Setup script امضای ناشر ندارد؛ پیش از اجرا، SHA256 فایل ZIP را از فایل `.sha256` تطبیق بده و سورس را بررسی کن.
- آزمون محلی: ۳۳ تست Python موفق، یک تست Windows-only روی Linux رد شد، تست Miniflare/D1 محلی موفق؛ Windows installer و رایانهٔ مالک هنوز آزمایش نشده‌اند.
