<div dir="rtl">

# سازمان‌دهندهٔ هوشمند فایل — Smart File Organizer

برنامهٔ ویندوزی برای خواندن متن **همهٔ فایل‌ها**، استخراج اطلاعات و دسته‌بندی آن‌ها. کاملاً **آفلاین** است و هیچ اطلاعاتی از کامپیوتر شما خارج نمی‌شود.

## امکانات
- **خواندن متن:** Word (‎.docx و ‎.doc قدیمی)، Excel (‎.xlsx، ‎.xls، ‎.csv)، PDF (معمولی و اسکن‌شده)، پاورپوینت، فایل‌های متنی، و **عکس‌ها** (OCR فارسی و انگلیسی)
- **استخراج خودکار اطلاعات:** کد ملی (با بررسی رقم کنترل)، تلفن و موبایل، مبلغ (تبدیل به ریال)، تاریخ شمسی و میلادی، نام اشخاص، ایمیل
- **جست‌وجو:** همهٔ فیلترها را می‌شود با هم ترکیب کرد. نتایج در صفحه‌های ۲۰تایی نمایش داده می‌شوند و پیش‌نمایش متن هم هست.
- **دسته‌بندی دلخواه:** هر ترکیبی از شرط‌ها را به‌عنوان دسته ذخیره کنید. نمایش اول فقط نمایشی است، بعد فایل‌های انتخابی را **کپی** یا **جابه‌جا** می‌کنید.
- **برگرداندن عملیات** از صفحهٔ «تاریخچه»
- **خروجی** Excel، Word و PDF با فارسی راست‌به‌چپ
- **دستیار ساده:** در چهار قدم (کجا؟ چه چیزی؟ چه کاری؟ نتیجه) فایل‌ها را پیدا کنید و کپی یا جابه‌جا کنید؛ بدون نیاز به فیلترهای پیشرفته
- فایل‌های **ویدیو، صدا و فشرده** هم با نام، نوع، حجم و تاریخ پیدا می‌شوند (متنشان خوانده نمی‌شود)
- رابط مدرن (Fluent)، تم روشن و تیره، فارسی، انگلیسی و **کوردی سورانی**

## نصب
1. به بخش [**Releases**](https://github.com/anvarqaderi001-tech/smart-file-organizer/releases) بروید.
2. فایل `SmartFileOrganizer-Setup-x.y.z.exe` را دانلود کنید.
3. اجرایش کنید. اگر ویندوز پیام **«Windows protected your PC»** داد، روی **More info** و بعد **Run anyway** بزنید. دلیل این پیام آن است که برنامه امضای دیجیتال تجاری ندارد.
4. موتور OCR (Tesseract) داخل همین نصب است و لازم نیست جداگانه نصبش کنید.

نیازمندی‌ها: ویندوز ۱۰ یا ۱۱ ۶۴ بیتی، دست‌کم ۴ گیگابایت رم (۸ گیگابایت پیشنهاد می‌شود).

## شروع کار
بار اول زبان را انتخاب کنید. بعد از آن صفحهٔ **دستیار** باز می‌شود: درایو یا پوشه، نوع فایل و کلمهٔ موردنظر را بدهید و بگویید با فایل‌ها چه شود. برای کار پیشرفته‌تر:

1. در صفحهٔ **خانه و اسکن** روی «افزودن پوشه» بزنید و پوشه‌های اسناد را انتخاب کنید.
2. «شروع اسکن» را بزنید. اسکن اول ممکن است طول بکشد، به‌خصوص اگر عکس زیاد دارید. اسکن‌های بعدی فقط فایل‌های جدید یا تغییرکرده را می‌خوانند.
3. در صفحهٔ **جست‌وجو** فیلترها را پر کنید. در فیلدهای کد ملی، تلفن، نام و ایمیل:
   - خالی یعنی آن فیلد مهم نیست
   - `*` یعنی فایل‌هایی که هر مقداری از آن نوع دارند
   - یا خود مقدار را بنویسید
4. تاریخ‌ها را می‌توانید شمسی (`1402/01/01`) یا میلادی (`2023/03/21`) بنویسید.
5. فایل‌ها را تیک بزنید و «کپی به…»، «جابه‌جایی به…» یا «خروجی» را انتخاب کنید.

**محل ذخیرهٔ داده‌ها:** `%LOCALAPPDATA%\SmartFileOrganizer`. با حذف برنامه، فهرست و تنظیمات شما پاک نمی‌شود.

## برای برنامه‌نویس‌ها

</div>

```bash
pip install -r requirements.txt
python main.py                 # graphical interface
python main.py scan "D:\Docs"  # command line
python main.py search --text "قرارداد" --national-code "*"
python -m pytest -q            # tests
```

**Building the installer:** every push to `main` runs `.github/workflows/build.yml` on Windows
(tests → PyInstaller → bundle Tesseract + Persian data → Inno Setup) and publishes the installer as a
GitHub Release (version `1.0.<run number>`; the major/minor part comes from `APP_VERSION` in `app/config.py`).

| Path | Purpose |
|---|---|
| `app/core/` | extraction, OCR, entities, SQLite FTS5 index, scanner, search, file operations, exporters |
| `app/ui/` | PySide6 + PySide6-Fluent-Widgets interface |
| `app/i18n.py`, `app/i18n_ku.py` | Persian / English strings, Sorani Kurdish strings |
| `SmartFileOrganizer.spec` | PyInstaller recipe |
| `installer/setup.iss` | Inno Setup script |

Fonts: [Vazirmatn](https://github.com/rastikerdar/vazirmatn) (SIL OFL). OCR: [Tesseract](https://github.com/tesseract-ocr/tesseract) (Apache 2.0).
