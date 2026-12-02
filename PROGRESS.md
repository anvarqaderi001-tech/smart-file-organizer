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

## بخش ۲ — رابط کاربری ✅ انجام شد
| فایل | کار |
|---|---|
| `app/i18n.py` | همهٔ متن‌های رابط به فارسی/انگلیسی، قالب‌بندی عدد/حجم/تاریخ شمسی، `parse_date` (شمسی یا میلادی) |
| `app/core/exporters.py` | خروجی Excel (دو برگه، RTL)، Word (جدول RTL، افقی)، PDF (reportlab + reshaper + bidi + وزیرمتن، شکستن خط فارسی) |
| `app/ui/common.py` | دکمه‌ها، اعلان‌ها، تأیید، `FuncWorker`/`ScanWorker` (QThread) |
| `app/ui/filter_panel.py` | فرم فیلترها (مشترک بین جست‌وجو و ویرایش دسته) |
| `app/ui/results_view.py` | جدول ۲۰تایی + صفحه‌بندی، انتخاب بین صفحه‌ها، پیش‌نمایش متن و اطلاعات، کپی/جابه‌جایی، پنجرهٔ خروجی |
| `app/ui/pages.py` | خانه/اسکن، جست‌وجو، دسته‌بندی‌ها، تاریخچه (برگرداندن)، تنظیمات |
| `app/ui/main_window.py` | FluentWindow، فونت وزیرمتن، RTL، تم، `run()` |
| `app/assets/` | فونت وزیرمتن (OFL)، `icon.png`، `icon.ico` |
| `tests/test_ui.py` | تست رابط بدون نمایش (fa و en) — همهٔ ۹ تست پاس |

اجرای رابط: `python main.py` (بدون آرگومان)

## بخش ۳ — ساخت فایل نصبی ✅ انجام شد
| فایل | کار |
|---|---|
| `SmartFileOrganizer.spec` | دستور PyInstaller (یک‌پوشه‌ای، بدون کنسول، با آیکون و فونت‌ها) |
| `installer/setup.iss` | Inno Setup: نصب بدون نیاز به ادمین، میانبر دسکتاپ و منوی استارت |
| `.github/workflows/build.yml` | روی windows-latest: تست → PyInstaller → Tesseract + fas/eng → Setup.exe؛ هر push به main در Releases منتشر می‌شود |
| `README.md` | راهنمای فارسی نصب و استفاده |

انتشار نسخهٔ جدید: هر push به شاخهٔ main خودکار یک Release تازه (`v1.0.<شماره اجرا>`) می‌سازد.

## ایده‌های بعدی (اختیاری)
- فارسی کردن خود صفحه‌های نصب‌کننده (فایل زبان Persian.isl)
- پایش خودکار پوشه‌ها (اسکن خودکار هنگام تغییر فایل‌ها)
- استخراج متن عکس‌های داخل فایل‌های Word/PDF

## نکات فنی
- تست‌ها: `python -m pytest -q` (برای OCR فارسی `TESSDATA_PREFIX` را به پوشه‌ای با `fas.traineddata` بدهید)
- مبالغ همیشه به **ریال** ذخیره می‌شوند؛ تاریخ‌ها به ISO میلادی (برای فیلتر بازه)
- دیتابیس در `%LOCALAPPDATA%\SmartFileOrganizer\index.db`
