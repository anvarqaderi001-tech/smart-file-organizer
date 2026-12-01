# وضعیت پیشرفت پروژه / Project progress

> این فایل برای ادامهٔ کار در جلسه‌های بعد است. هر جلسه از اینجا شروع کنید.
> Resume point for future sessions — read this first.

## طرح تأییدشده (خلاصه)
- برنامهٔ ویندوز ۱۰، کاملاً آفلاین، رابط مدرن Fluent (روشن/تیره)، دوزبانه فارسی/انگلیسی، فونت وزیرمتن
- خواندن متن Word / Excel / PDF / عکس (OCR فارسی+انگلیسی با Tesseract) / پاورپوینت / متن
- جست‌وجو با فیلترهای ترکیبی: متن، نام فایل، نوع، تاریخ فایل، کد ملی، تلفن، مبلغ، تاریخ داخل متن، نام اشخاص، ایمیل
- نتایج در صفحه‌های ۲۰تایی؛ خروجی Excel / Word / PDF
- دسته‌بندی را کاربر تعریف می‌کند (= فیلتر ذخیره‌شده)؛ اول نمایشی، بعد کپی یا جابه‌جایی انتخابی با امکان برگشت
- نصب: GitHub Actions فایل Setup.exe می‌سازد (Tesseract داخل نصب)
- مخزن: https://github.com/anvarqaderi001-tech/smart-file-organizer

## بخش ۱ — موتور اصلی ✅ انجام شد
| فایل | کار |
|---|---|
| `app/config.py` | مسیرها، تنظیمات (`Settings`)، پیدا کردن Tesseract همراه برنامه |
| `app/core/textnorm.py` | یکسان‌سازی متن فارسی (ی/ک عربی، ارقام فارسی، نیم‌فاصله) |
| `app/core/extractors.py` | استخراج متن: docx, doc (پارسر خالص پایتون), rtf, odt, xlsx, xls, csv, pptx, pdf (+OCR صفحات اسکن‌شده), عکس‌ها, txt/html |
| `app/core/ocr.py` | OCR با Tesseract، بزرگ/کوچک‌کردن عکس برای دقت و مصرف رم |
| `app/core/entities.py` | کد ملی (با رقم کنترل)، تلفن، مبلغ (ریال؛ تومان×۱۰، هزار/میلیون/میلیارد)، تاریخ شمسی/میلادی، نام اشخاص، ایمیل |
| `app/core/db.py` | SQLite + FTS5؛ جدول‌های files, fts, entities, categories, operations |
| `app/core/scanner.py` | اسکن پوشه‌ها چندنخی، افزایشی، توقف/ادامه/لغو، حذف فایل‌های پاک‌شده |
| `app/core/search.py` | `Filter` + `search()` صفحه‌بندی ۲۰تایی، snippet، `all_ids()`، `extract_table()` برای خروجی |
| `app/core/fileops.py` | `transfer()` کپی/جابه‌جایی با گزارش، `undo()` |
| `main.py` | رابط خط فرمان آزمایشی (`scan` / `search` / `stats`) |
| `tests/` | ۷ تست کامل (همه پاس) + تست دستی doc/xls/OCR فارسی |

## بخش ۲ — رابط کاربری ⏳ بعدی
- `app/ui/` با PySide6 + PySide6-Fluent-Widgets (FluentWindow، تم روشن/تیره، RTL)
- صفحه‌ها: داشبورد/اسکن (انتخاب پوشه، نوار پیشرفت، توقف/ادامه) · جست‌وجو (پنل فیلترها، جدول ۲۰تایی، قبلی/بعدی، پیش‌نمایش متن و اطلاعات استخراج‌شده) · دسته‌بندی‌ها (ساخت/ویرایش، نمایش، انتخاب و کپی/جابه‌جایی، تاریخچه و برگشت) · تنظیمات (زبان، تم، OCR، پوشه‌های مستثنی، فهرست نام‌ها)
- `app/i18n.py` ترجمهٔ فارسی/انگلیسی
- `app/core/exporters.py`: Excel (openpyxl, RTL)، Word (python-docx, RTL)، PDF (reportlab + arabic-reshaper + python-bidi + فونت وزیرمتن)
- اسکن در `QThread` و به‌روزرسانی رابط با سیگنال
- `main.py` بدون آرگومان → `app.ui.main_window.run()`

## بخش ۳ — ساخت فایل نصبی ⏳
- `build/app.spec` برای PyInstaller (onedir)
- `installer/setup.iss` برای Inno Setup، همراه Tesseract + fas/eng tessdata
- `.github/workflows/build.yml` روی windows-latest: تست، ساخت، انتشار Setup.exe در Releases با برچسب `v*`
- `README.md` راهنمای فارسی نصب و استفاده

## نکات فنی
- تست‌ها: `python -m pytest -q` (برای OCR فارسی `TESSDATA_PREFIX` را به پوشه‌ای با `fas.traineddata` بدهید)
- مبالغ همیشه به **ریال** ذخیره می‌شوند؛ تاریخ‌ها به ISO میلادی (برای فیلتر بازه)
- دیتابیس در `%LOCALAPPDATA%\SmartFileOrganizer\index.db`
