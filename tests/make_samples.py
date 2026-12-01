"""Generate sample documents (Persian + English) for tests."""
from __future__ import annotations

import os
from pathlib import Path

FA_TEXT = ("قرارداد فروش بین آقای علی رضایی با کد ملی 0499370899 و شماره موبایل 09123456789 "
           "به مبلغ 25,000,000 تومان در تاریخ 1402/05/12 منعقد شد.")
EN_TEXT = "Invoice for Mr. John Smith, amount 1,500,000 Rial, date 2023-08-03, email john@example.com"


def make_all(folder: str | Path) -> dict[str, Path]:
    d = Path(folder)
    (d / "sub").mkdir(parents=True, exist_ok=True)
    out = {}

    import docx
    doc = docx.Document()
    doc.add_paragraph(FA_TEXT)
    t = doc.add_table(rows=1, cols=2)
    t.rows[0].cells[0].text = "تلفن"
    t.rows[0].cells[1].text = "021-88776655"
    out["docx"] = d / "قرارداد.docx"
    doc.save(out["docx"])

    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["نام", "مبلغ", "تاریخ"])
    ws.append(["خانم مریم احمدی", "12000000 ریال", "1401/12/01"])
    out["xlsx"] = d / "sub" / "لیست.xlsx"
    wb.save(out["xlsx"])

    from pptx import Presentation
    prs = Presentation()
    s = prs.slides.add_slide(prs.slide_layouts[1])
    s.shapes.title.text = "گزارش"
    s.placeholders[1].text = EN_TEXT
    out["pptx"] = d / "report.pptx"
    prs.save(out["pptx"])

    import pymupdf
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((50, 72), EN_TEXT, fontsize=10)
    out["pdf"] = d / "invoice.pdf"
    pdf.save(out["pdf"])

    out["txt"] = d / "note.txt"
    out["txt"].write_text(FA_TEXT, encoding="utf-8")

    # image with Persian text for OCR (needs a font with Persian glyphs)
    font = _persian_font()
    if font:
        from PIL import Image, ImageDraw, ImageFont
        img = Image.new("RGB", (1400, 220), "white")
        dr = ImageDraw.Draw(img)
        f = ImageFont.truetype(font, 48, layout_engine=ImageFont.Layout.RAQM) \
            if ImageFont.core.HAVE_RAQM else ImageFont.truetype(font, 48)
        dr.text((1350, 60), "قرارداد شماره موبایل 09121112233", fill="black", font=f,
                anchor="ra", direction="rtl" if ImageFont.core.HAVE_RAQM else None)
        out["png"] = d / "scan.png"
        img.save(out["png"])

    out["other"] = d / "data.bin"
    out["other"].write_bytes(os.urandom(64))
    return out


def _persian_font() -> str | None:
    for p in ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
              "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf",
              r"C:\Windows\Fonts\tahoma.ttf"]:
        if Path(p).is_file():
            return p
    return None
