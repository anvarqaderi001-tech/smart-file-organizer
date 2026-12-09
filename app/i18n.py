"""Persian / English / Sorani Kurdish UI strings.  t("key") returns the text for the current language.

S holds (Persian, English); Kurdish lives in app/i18n_ku.py and falls back to English per key."""
from __future__ import annotations

_lang = "fa"

S: dict[str, tuple[str, str]] = {
    # navigation
    "nav.home": ("خانه و اسکن", "Home & Scan"),
    "nav.search": ("جست‌وجو", "Search"),
    "nav.categories": ("دسته‌بندی‌ها", "Categories"),
    "nav.history": ("تاریخچهٔ عملیات", "Operations history"),
    "nav.settings": ("تنظیمات", "Settings"),
    "nav.assistant": ("دستیار", "Assistant"),
    # home / scan
    "home.title": ("خوش آمدید", "Welcome"),
    "home.subtitle": ("پوشه‌ها را اضافه کنید تا برنامه متن همهٔ فایل‌ها را بخواند و فهرست کند.",
                      "Add folders and the app will read and index the text of every file."),
    "home.folders": ("پوشه‌های تحت پوشش", "Indexed folders"),
    "home.add_folder": ("افزودن پوشه", "Add folder"),
    "home.remove": ("حذف", "Remove"),
    "home.scan": ("شروع اسکن", "Start scan"),
    "home.rescan_all": ("بازخوانی کامل", "Full re-read"),
    "home.pause": ("توقف موقت", "Pause"),
    "home.resume": ("ادامه", "Resume"),
    "home.cancel": ("لغو", "Cancel"),
    "home.no_folders": ("هنوز پوشه‌ای اضافه نشده است.", "No folders added yet."),
    "home.stats.files": ("فایل فهرست‌شده", "Indexed files"),
    "home.stats.size": ("حجم کل", "Total size"),
    "home.stats.errors": ("فایل ناخوانا", "Unreadable"),
    "home.ocr_missing": ("موتور OCR پیدا نشد؛ متن عکس‌ها خوانده نمی‌شود.",
                         "OCR engine not found; image text will not be read."),
    "scan.listing": ("در حال فهرست کردن فایل‌ها…", "Listing files…"),
    "scan.indexing": ("در حال خواندن فایل‌ها…", "Reading files…"),
    "scan.done": ("اسکن تمام شد", "Scan finished"),
    "scan.cancelled": ("اسکن لغو شد", "Scan cancelled"),
    "scan.summary": ("{found} فایل · {done} خوانده شد · {skipped} بدون تغییر · {errors} خطا · {removed} حذف‌شده",
                     "{found} files · {done} read · {skipped} unchanged · {errors} errors · {removed} removed"),
    # kinds
    "kind.word": ("ورد", "Word"), "kind.excel": ("اکسل", "Excel"), "kind.pdf": ("PDF", "PDF"),
    "kind.image": ("عکس", "Image"), "kind.powerpoint": ("پاورپوینت", "PowerPoint"),
    "kind.text": ("متنی", "Text"), "kind.other": ("سایر", "Other"),
    "kind.video": ("ویدیو", "Video"), "kind.audio": ("صدا", "Audio"), "kind.archive": ("فشرده", "Archive"),
    "kind.all": ("همه", "All"),
    # filters
    "f.title": ("فیلترها", "Filters"),
    "f.text": ("متن داخل فایل", "Text in file"),
    "f.text.ph": ("مثلاً: قرارداد اجاره", "e.g. lease contract"),
    "f.filename": ("نام فایل", "File name"),
    "f.kinds": ("نوع فایل", "File type"),
    "f.folder": ("فقط داخل پوشه", "Only in folder"),
    "f.modified": ("تاریخ تغییر فایل", "File modified date"),
    "f.from": ("از", "From"), "f.to": ("تا", "To"),
    "f.date.ph": ("شمسی مثل 1402/01/01 یا میلادی مثل 2023/03/21", "e.g. 2023/03/21 or Jalali 1402/01/01"),
    "f.extracted": ("اطلاعات داخل متن", "Data inside the text"),
    "f.national_code": ("کد ملی", "National code"),
    "f.phone": ("تلفن / موبایل", "Phone / mobile"),
    "f.person": ("نام شخص", "Person name"),
    "f.email": ("ایمیل", "Email"),
    "f.any_ph": ("خالی = مهم نیست · * = هر مقداری · یا مقدار مشخص",
                 "empty = ignore · * = any value · or a specific value"),
    "f.amount": ("مبلغ (ریال)", "Amount (Rial)"),
    "f.has_amount": ("مبلغ داشته باشد", "Has an amount"),
    "f.text_date": ("تاریخ نوشته‌شده در متن", "Date written in text"),
    "f.has_date": ("تاریخ داشته باشد", "Has a date"),
    "f.min": ("حداقل", "Min"), "f.max": ("حداکثر", "Max"),
    "f.match": ("ترکیب شرط‌ها", "Combine conditions"),
    "f.match_all": ("همهٔ شرط‌ها", "All conditions"),
    "f.match_any": ("هر کدام از شرط‌ها", "Any condition"),
    "f.search": ("جست‌وجو", "Search"),
    "f.clear": ("پاک کردن", "Clear"),
    "f.bad_date": ("تاریخ «{v}» نامعتبر است.", "Invalid date “{v}”."),
    # results
    "r.name": ("نام فایل", "Name"), "r.kind": ("نوع", "Type"), "r.folder": ("پوشه", "Folder"),
    "r.size": ("حجم", "Size"), "r.modified": ("تاریخ تغییر", "Modified"), "r.snippet": ("متن", "Text"),
    "r.count": ("{total} نتیجه · صفحهٔ {page} از {pages}", "{total} results · page {page} of {pages}"),
    "r.selected": ("{n} انتخاب‌شده", "{n} selected"),
    "r.prev": ("قبلی", "Previous"), "r.next": ("بعدی", "Next"),
    "r.select_page": ("انتخاب این صفحه", "Select page"),
    "r.select_all": ("انتخاب همهٔ نتایج", "Select all results"),
    "r.clear_sel": ("لغو انتخاب", "Clear selection"),
    "r.copy": ("کپی به…", "Copy to…"), "r.move": ("جابه‌جایی به…", "Move to…"),
    "r.export": ("خروجی", "Export"),
    "r.save_category": ("ذخیره به‌عنوان دسته", "Save as category"),
    "r.sort": ("مرتب‌سازی", "Sort"),
    "r.sort.mtime": ("جدیدترین", "Newest"), "r.sort.name": ("نام", "Name"),
    "r.sort.size": ("بزرگ‌ترین", "Largest"), "r.sort.kind": ("نوع", "Type"),
    "r.empty": ("نتیجه‌ای پیدا نشد.", "No results."),
    "r.open": ("باز کردن فایل", "Open file"), "r.open_folder": ("باز کردن پوشه", "Open folder"),
    "r.no_selection": ("ابتدا فایل‌هایی را انتخاب کنید.", "Select some files first."),
    # preview
    "p.title": ("پیش‌نمایش", "Preview"),
    "p.extracted": ("اطلاعات استخراج‌شده", "Extracted data"),
    "p.text": ("متن فایل", "File text"),
    "p.none": ("یک فایل را انتخاب کنید.", "Select a file."),
    "p.no_text": ("متنی از این فایل خوانده نشد.", "No text was read from this file."),
    "p.error": ("خطا", "Error"),
    "p.ocr": ("متن با OCR خوانده شده", "Text read by OCR"),
    "e.national_code": ("کد ملی", "National code"), "e.phone": ("تلفن", "Phone"),
    "e.amount": ("مبلغ", "Amount"), "e.date": ("تاریخ", "Date"),
    "e.person": ("نام", "Name"), "e.email": ("ایمیل", "Email"),
    # transfer
    "t.title_copy": ("کپی فایل‌ها", "Copy files"), "t.title_move": ("جابه‌جایی فایل‌ها", "Move files"),
    "t.confirm": ("{n} فایل به پوشهٔ زیر {op} شود؟\n{dest}", "{op} {n} files to:\n{dest}?"),
    "t.op_copy": ("کپی", "Copy"), "t.op_move": ("منتقل", "Move"),
    "t.keep_structure": ("ساختار زیرپوشه‌ها حفظ شود", "Keep sub-folder structure"),
    "t.done": ("{ok} فایل انجام شد، {failed} ناموفق.", "{ok} files done, {failed} failed."),
    "t.undo_hint": ("از «تاریخچهٔ عملیات» می‌توانید برگردانید.", "You can undo it in Operations history."),
    # export
    "x.title": ("خروجی گرفتن", "Export"),
    "x.format": ("قالب", "Format"),
    "x.scope": ("کدام فایل‌ها؟", "Which files?"),
    "x.scope_sel": ("فقط انتخاب‌شده‌ها ({n})", "Selected only ({n})"),
    "x.scope_all": ("همهٔ نتایج ({n})", "All results ({n})"),
    "x.fields": ("اطلاعات استخراج‌شده در خروجی", "Extracted data to include"),
    "x.text": ("متن کامل فایل‌ها هم بیاید", "Include full file text"),
    "x.done": ("خروجی ذخیره شد", "Export saved"),
    "x.open": ("باز کردن", "Open"),
    "x.report_title": ("گزارش فایل‌ها", "Files report"),
    "x.files_sheet": ("فایل‌ها", "Files"), "x.data_sheet": ("اطلاعات استخراج‌شده", "Extracted data"),
    "x.path": ("مسیر", "Path"), "x.type": ("نوع اطلاعات", "Data type"),
    "x.value": ("مقدار", "Value"), "x.normalized": ("مقدار استاندارد", "Normalized"),
    "x.generated": ("تاریخ تهیه", "Generated"),
    # categories
    "c.title": ("دسته‌بندی‌های من", "My categories"),
    "c.subtitle": ("هر دسته مجموعه‌ای از شرط‌هاست و روی همهٔ فایل‌های فهرست‌شده اعمال می‌شود.",
                   "Each category is a set of conditions applied to all indexed files."),
    "c.new": ("دستهٔ جدید", "New category"), "c.edit": ("ویرایش", "Edit"), "c.delete": ("حذف", "Delete"),
    "c.name": ("نام دسته", "Category name"), "c.color": ("رنگ", "Color"),
    "c.empty": ("هنوز دسته‌ای نساخته‌اید. «دستهٔ جدید» را بزنید.", "No categories yet. Click “New category”."),
    "c.confirm_delete": ("دستهٔ «{name}» حذف شود؟ (فایل‌ها دست نمی‌خورند)",
                         "Delete category “{name}”? (files are not touched)"),
    "c.files": ("{n} فایل", "{n} files"),
    "c.name_required": ("نام دسته را وارد کنید.", "Enter a category name."),
    "c.saved": ("دسته ذخیره شد", "Category saved"),
    # history
    "h.title": ("تاریخچهٔ کپی و جابه‌جایی", "Copy & move history"),
    "h.when": ("زمان", "When"), "h.op": ("عملیات", "Operation"), "h.count": ("تعداد", "Files"),
    "h.status": ("وضعیت", "Status"), "h.undo": ("برگرداندن", "Undo"), "h.undone": ("برگردانده شد", "Undone"),
    "h.active": ("انجام‌شده", "Done"), "h.refresh": ("به‌روزرسانی", "Refresh"),
    "h.confirm": ("این عملیات برگردانده شود؟ کپی‌ها حذف و فایل‌های منتقل‌شده به جای قبلی برمی‌گردند.",
                  "Undo this operation? Copies are deleted and moved files go back."),
    # settings
    "s.appearance": ("ظاهر", "Appearance"),
    "s.language": ("زبان برنامه", "Language"),
    "s.theme": ("تم", "Theme"),
    "s.theme.auto": ("خودکار (مطابق ویندوز)", "Automatic (follow Windows)"),
    "s.theme.light": ("روشن", "Light"), "s.theme.dark": ("تیره", "Dark"),
    "s.restart": ("تغییر زبان پس از اجرای دوبارهٔ برنامه اعمال می‌شود.", "Language change applies after restart."),
    "s.reading": ("خواندن فایل‌ها", "Reading files"),
    "s.ocr": ("خواندن متن عکس‌ها و PDFهای اسکن‌شده (OCR)", "Read text in images and scanned PDFs (OCR)"),
    "s.ocr_pages": ("حداکثر صفحات OCR برای هر PDF", "Max OCR pages per PDF"),
    "s.max_mb": ("فایل‌های بزرگ‌تر از (مگابایت) خوانده نشوند", "Skip files larger than (MB)"),
    "s.workers": ("تعداد پردازش هم‌زمان", "Parallel workers"),
    "s.excludes": ("پوشه‌هایی که نادیده گرفته شوند (هر خط یک نام)", "Folders to ignore (one name per line)"),
    "s.names": ("فهرست نام اشخاص برای تشخیص (هر خط یک نام)", "Person names to detect (one per line)"),
    "s.names_hint": ("بعد از تغییر فهرست، «بازخوانی کامل» را بزنید.", "Run a full re-read after changing this list."),
    "s.save": ("ذخیرهٔ تنظیمات", "Save settings"),
    "s.saved": ("تنظیمات ذخیره شد", "Settings saved"),
    "s.data": ("داده‌ها", "Data"),
    "s.db_path": ("محل پایگاه داده", "Database location"),
    "s.clear_index": ("پاک کردن کل فهرست", "Clear the whole index"),
    "s.clear_confirm": ("کل فهرست پاک شود؟ (فایل‌های شما دست نمی‌خورند)", "Clear the whole index? (your files are not touched)"),
    "s.about": ("درباره", "About"),
    "s.advanced": ("تنظیمات پیشرفته", "Advanced settings"),
    "s.restart_title": ("اجرای دوبارهٔ برنامه", "Restart the app"),
    "s.restart_ask": ("برای اعمال زبان جدید باید برنامه دوباره اجرا شود. الان دوباره اجرا شود؟",
                      "The app must restart to apply the new language. Restart now?"),
    # assistant
    "as.title": ("دستیار ساده", "Simple assistant"),
    "as.subtitle": ("در چند قدم فایل‌های موردنظرتان را پیدا کنید و کپی یا جابه‌جا کنید.",
                    "Find the files you need in a few steps, then copy or move them."),
    "as.step1": ("کجا؟", "Where?"), "as.step2": ("چه چیزی؟", "What?"),
    "as.step3": ("چه کاری؟", "What to do?"), "as.step4": ("نتیجه", "Result"),
    "as.where_hint": ("درایو یا پوشه‌ای را که می‌خواهید در آن بگردیم انتخاب کنید.",
                      "Choose the drive or folder to look in."),
    "as.drives": ("درایوها", "Drives"), "as.add_drive": ("افزودن درایو", "Add drive"),
    "as.chosen": ("جاهای انتخاب‌شده", "Chosen places"),
    "as.need_place": ("حداقل یک درایو یا پوشه انتخاب کنید.", "Choose at least one drive or folder."),
    "as.what_kinds": ("چه نوع فایلی؟", "Which kind of file?"),
    "as.keyword": ("کلمه یا عبارت (اختیاری)", "Word or phrase (optional)"),
    "as.keyword_ph": ("مثلاً: بیمارستان", "e.g. hospital"),
    "as.where_search": ("کلمه کجا جست‌وجو شود؟", "Where to look for the word?"),
    "as.in_name": ("در نام فایل", "In the file name"), "as.in_text": ("داخل متن فایل", "Inside the file text"),
    "as.in_both": ("هر دو", "Both"),
    "as.deep_note": ("جست‌وجو در متن زمان بیشتری می‌برد، چون محتوای فایل‌ها خوانده می‌شود.",
                     "Searching inside text takes longer because file contents are read."),
    "as.action": ("با فایل‌های پیداشده چه شود؟", "What should happen to the files found?"),
    "as.act_show": ("فقط نشان بده", "Just show them"), "as.act_copy": ("کپی کن", "Copy them"),
    "as.act_move": ("جابه‌جا کن", "Move them"),
    "as.dest": ("پوشهٔ مقصد", "Destination folder"), "as.new_folder": ("پوشهٔ جدید…", "New folder…"),
    "as.new_folder_name": ("نام پوشهٔ جدید", "New folder name"),
    "as.new_folder_parent": ("پوشهٔ جدید کجا ساخته شود؟", "Where to create the new folder?"),
    "as.by_kind": ("هر نوع در زیرپوشهٔ خودش", "Each type in its own sub-folder"),
    "as.need_dest": ("پوشهٔ مقصد را انتخاب کنید.", "Choose a destination folder."),
    "as.next": ("بعدی", "Next"), "as.back": ("قبلی", "Back"), "as.start": ("شروع", "Start"),
    "as.again": ("شروع دوباره", "Start over"),
    "as.scanning": ("در حال بررسی فایل‌ها…", "Checking files…"),
    "as.found_none": ("فایلی با این شرایط پیدا نشد.", "No files match."),
    "as.run_copy": ("اجرا: کپی {n} فایل", "Run: copy {n} files"),
    "as.run_move": ("اجرا: جابه‌جایی {n} فایل", "Run: move {n} files"),
    "as.summary": ("{n} فایل پیدا شد", "{n} files found"),
    # common
    "ok": ("تأیید", "OK"), "cancel": ("انصراف", "Cancel"), "yes": ("بله", "Yes"), "no": ("خیر", "No"),
    "save": ("ذخیره", "Save"), "done": ("انجام شد", "Done"), "error": ("خطا", "Error"),
    "warning": ("هشدار", "Warning"), "browse": ("انتخاب…", "Browse…"),
}


def set_language(lang: str) -> None:
    global _lang
    _lang = lang if lang in ("fa", "en", "ckb") else "fa"


def language() -> str:
    return _lang


def is_rtl() -> bool:
    return _lang in ("fa", "ckb")


def t(key: str, **kw) -> str:
    pair = S.get(key)
    if pair is None:
        return key
    if _lang == "ckb":
        from app.i18n_ku import KU
        s = KU.get(key) or pair[1]
    else:
        s = pair[0] if _lang == "fa" else pair[1]
    return s.format(**kw) if kw else s


_DIGITS = {"fa": str.maketrans("0123456789,.", "۰۱۲۳۴۵۶۷۸۹٬٫"),
           "ckb": str.maketrans("0123456789,.", "٠١٢٣٤٥٦٧٨٩٬٫")}


def num(n) -> str:
    """Format a number with thousands separators (Persian digits in fa)."""
    s = f"{n:,.0f}" if isinstance(n, (int, float)) else str(n)
    return s.translate(_DIGITS[_lang]) if _lang in _DIGITS else s


def size(b: int) -> str:
    units = {"en": ["B", "KB", "MB", "GB", "TB"], "ckb": ["بایت", "کب", "مب", "گب", "تب"]}.get(
        _lang, ["بایت", "ک‌ب", "م‌ب", "گ‌ب", "ت‌ب"])
    v, i = float(b), 0
    while v >= 1024 and i < len(units) - 1:
        v /= 1024
        i += 1
    s = f"{v:.0f}" if i == 0 or v >= 100 else f"{v:.1f}"
    if _lang in _DIGITS:
        s = s.translate(_DIGITS[_lang])
    return f"{s} {units[i]}"


def date(ts: float, with_time: bool = False) -> str:
    """Timestamp -> Jalali date in fa, ISO date in en."""
    from datetime import datetime
    d = datetime.fromtimestamp(ts)
    if _lang == "fa":
        try:
            import jdatetime
            j = jdatetime.datetime.fromgregorian(datetime=d)
            s = j.strftime("%Y/%m/%d %H:%M" if with_time else "%Y/%m/%d")
        except ImportError:
            s = d.strftime("%Y/%m/%d")
        return s.translate(_DIGITS["fa"])
    s = d.strftime("%Y-%m-%d %H:%M" if with_time else "%Y-%m-%d")
    return s.translate(_DIGITS["ckb"]) if _lang == "ckb" else s


def parse_date(text: str) -> str | None:
    """'1402/05/12' (Jalali) or '2023-08-03' (Gregorian) -> ISO Gregorian, '' -> ''."""
    import re
    from app.core.entities import _to_iso
    from app.core.textnorm import normalize
    s = normalize(text).strip()
    if not s:
        return ""
    m = re.fullmatch(r"(\d{4})[/\-.](\d{1,2})[/\-.](\d{1,2})", s)
    if not m:
        return None
    return _to_iso(*map(int, m.groups()))
