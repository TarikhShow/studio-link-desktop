# استودیو لینک ۰٫۴ — پیش‌نمایش سورس و Setup Script

این Release یک **بستهٔ سورس** است و فایل `Setup.exe` ندارد. نصب‌کنندهٔ مستقل Windows x64 در Release جداگانهٔ [v0.4.0](https://github.com/TarikhShow/studio-link-desktop/releases/tag/v0.4.0) ارائه می‌شود.

داخل ZIP سورس، فایل‌های `Setup-Studio-Link.cmd` و `Setup-Studio-Link.ps1` قرار دارند؛ پیش‌نیاز این مسیر Python 3.11+ نسخهٔ ۶۴بیتی همراه Windows Python Launcher است.

- نصب source-script فقط برای حساب فعلی Windows است؛ Administrator یا سرویس پس‌زمینه لازم نیست.
- Login اختیاری از Settings و فقط پس از ثبت Client ID یک GitHub App آغاز می‌شود؛ در این نسخه GitHub backup/restore فایل‌های شخصی فعال نیست.
- Worker جفت‌سازی Cloudflare در این نسخه deploy نشده است.
- Setup script امضای ناشر ندارد؛ پیش از اجرا SHA-256 فایل ZIP را از فایل `.sha256` تطبیق بده و سورس را بررسی کن.
- این ZIP **جایگزین Setup.exe نیست**. تست‌ها و محدودیت‌های بستهٔ مستقل در یادداشت‌های Release ویندوز آمده‌اند.
