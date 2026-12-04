# راه‌اندازی ورود اختیاری GitHub در استودیو لینک

## لازم نیست، مگر اینکه بخواهی وارد شوی
برای دانلود سورس و Setup عمومی نیازی به Login نیست. Login در برنامهٔ نصب‌شده فقط پس از رفتن به **تنظیمات** و فشردن دکمه آغاز می‌شود. نسخهٔ فعلی ورود را آزمایش می‌کند، اما هنوز هیچ فایل شخصی را پشتیبان‌گیری یا بازیابی نمی‌کند.

## ساخت GitHub App برای Device Flow
این App را داخل حساب GitHub خودت بساز؛ کلید خصوصی یا Client Secret نباید به استودیو لینک داده شود.

1. GitHub → **Settings → Developer settings → GitHub Apps → New GitHub App**.
2. نامی که برایت روشن است انتخاب کن، مثلاً `Studio Link — local desktop`. در بخش **Device flow** آن را فعال کن.
3. برای نمایش نام حساب، در **Account permissions** فقط `Profile: Read-only` بده.
4. در **Repository permissions**، `Contents: Read and write` لازم است و `Metadata: Read-only` مجوز پیش‌فرض GitHub App است. مجوزهای دیگر را اضافه نکن.
5. در صورت نمایش گزینهٔ **Where can this GitHub App be installed?**، `Only on this account` را انتخاب کن. هنگام نصب App، فقط یک مخزن خصوصی اختصاصی برای backup را انتخاب کن؛ نصب App روی مخزن پابلیک سورس، آن را خصوصی نمی‌کند.
6. App را بساز و **Client ID** آن را بردار. Client ID عمومی است؛ **Client Secret، private key، PAT یا توکن Cloudflare را کپی نکن**. Device Flow به Client Secret نیاز ندارد.
7. در برنامه برو به **تنظیمات → GitHub اختیاری**، Client ID را وارد و ذخیره کن. سپس اگر خودت خواستی «ورود با GitHub» را بزن؛ کد نمایش‌داده‌شده را فقط در صفحهٔ رسمی `github.com/login/device` وارد کن.

## رفتار و محدودیت‌های فعلی
- قبل از کلیک تو، Device Flow شروع نمی‌شود و برنامه ورود خودکار نمی‌کند.
- هنگام ورود، برنامه درخواست device code می‌دهد و پس از تأیید فقط نام حساب را برای نمایش می‌خواند. فایل محلی آپلود یا مخزن فهرست نمی‌شود.
- Access/refresh token در فایل `github.dpapi` با Windows DPAPI رمز می‌شود؛ Client ID عمومی در `github-config.json` ذخیره می‌شود. این فایل‌ها داخل ZIP/مخزن پابلیک قرار نمی‌گیرند.
- دکمهٔ قطع اتصال کلید محلی را پاک می‌کند. لغو اجازهٔ سمت GitHub جداست: **Settings → Applications → Authorized GitHub Apps**.
- قابلیت پشتیبان‌گیری خصوصی هنوز پیاده نشده است. قبل از افزودن آن باید مخزن مقصد، مسیرهای مجاز، قالب رمزگذاری و اجازهٔ مستقل هر آپلود/بازیابی مشخص و آزمایش شود. مخزن پابلیک برنامه هرگز برای داده‌های شخصی استفاده نمی‌شود.

## اگر خطای مجوز دیدی
مطمئن شو Device Flow روشن و `Profile: Read-only` برای App فعال است. اگر App قدیمی یا Client ID اشتباه است، اول اتصال را قطع کن، Client ID را اصلاح کن و دوباره ورود را آغاز کن. هیچوقت با PAT یا Client Secret جایگزین نکن.
