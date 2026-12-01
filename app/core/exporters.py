"""Export search results to Excel, Word or PDF (right-to-left Persian supported)."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from app import i18n
from app.config import font_path
from app.core import entities as E
from app.core.db import Database
from app.i18n import t

PDF_TEXT_LIMIT = 3000     # characters of file text per file in Word/PDF
EXCEL_CELL_LIMIT = 32000  # Excel's per-cell maximum is 32767


def _collect(db: Database, file_ids: list[int], types: list[str], include_text: bool):
    files, details = [], []
    for fid in file_ids:
        f = db.get_file(fid)
        if f is None:
            continue
        ents = [e for e in db.get_entities(fid) if e["type"] in types]
        grouped = {tp: [e["value"] for e in ents if e["type"] == tp] for tp in types}
        files.append({
            "name": f["name"], "kind": t(f"kind.{f['kind']}"), "size": i18n.size(f["size"]),
            "modified": i18n.date(f["mtime"]), "path": f["path"],
            "data": {tp: "\n".join(dict.fromkeys(v)) for tp, v in grouped.items()},
            "text": db.get_text(fid) if include_text else "",
        })
        details += [{"name": f["name"], "path": f["path"], "type": t(f"e.{e['type']}"),
                     "value": e["value"], "norm": e["norm"]} for e in ents]
    return files, details


def _headers(types: list[str], include_text: bool) -> list[str]:
    h = ["#", t("r.name"), t("r.kind"), t("r.size"), t("r.modified")] + [t(f"e.{tp}") for tp in types]
    if include_text:
        h.append(t("p.text"))
    return h + [t("x.path")]


def _row(i: int, f: dict, types: list[str], include_text: bool, text_limit: int) -> list[str]:
    r = [str(i), f["name"], f["kind"], f["size"], f["modified"]] + [f["data"][tp] for tp in types]
    if include_text:
        r.append(f["text"][:text_limit])
    return r + [f["path"]]


def export(db: Database, file_ids: list[int], path: str, types: list[str] | None = None,
           include_text: bool = False) -> str:
    types = [tp for tp in (types if types is not None else E.ENTITY_TYPES) if tp in E.ENTITY_TYPES]
    files, details = _collect(db, file_ids, types, include_text)
    ext = Path(path).suffix.lower()
    if ext == ".xlsx":
        _xlsx(path, files, details, types, include_text)
    elif ext == ".docx":
        _docx(path, files, types, include_text)
    elif ext == ".pdf":
        _pdf(path, files, types, include_text)
    else:
        raise ValueError(f"unsupported format {ext}")
    return path


# ------------------------------------------------------------------ Excel
def _xlsx(path, files, details, types, include_text):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    rtl = i18n.is_rtl()
    wb = Workbook()
    head_font = Font(bold=True, color="FFFFFF")
    head_fill = PatternFill("solid", fgColor="2563EB")
    align = Alignment(horizontal="right" if rtl else "left", vertical="top", wrap_text=True)

    def sheet(ws, headers, rows, widths):
        ws.sheet_view.rightToLeft = rtl
        ws.append(headers)
        for c in ws[1]:
            c.font, c.fill, c.alignment = head_font, head_fill, align
        for r in rows:
            ws.append(r)
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = w
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.alignment = align
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions

    ws = wb.active
    ws.title = t("x.files_sheet")
    rows = [_row(i, f, types, include_text, EXCEL_CELL_LIMIT) for i, f in enumerate(files, 1)]
    widths = [6, 35, 12, 12, 14] + [24] * len(types) + ([80] if include_text else []) + [60]
    sheet(ws, _headers(types, include_text), rows, widths)

    ws2 = wb.create_sheet(t("x.data_sheet"))
    sheet(ws2, [t("r.name"), t("x.type"), t("x.value"), t("x.normalized"), t("x.path")],
          [[d["name"], d["type"], d["value"], d["norm"], d["path"]] for d in details],
          [35, 16, 30, 22, 60])
    wb.save(path)


# ------------------------------------------------------------------ Word
def _docx(path, files, types, include_text):
    import docx
    from docx.enum.section import WD_ORIENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Pt, RGBColor

    rtl = i18n.is_rtl()
    d = docx.Document()
    sec = d.sections[0]
    sec.orientation = WD_ORIENT.LANDSCAPE
    sec.page_width, sec.page_height = sec.page_height, sec.page_width

    style = d.styles["Normal"]
    style.font.name = "Vazirmatn"
    style.font.size = Pt(10)
    rpr = style.element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.append(fonts)
    for a in ("w:ascii", "w:hAnsi", "w:cs"):
        fonts.set(qn(a), "Vazirmatn")

    def para_rtl(p):
        if rtl:
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            ppr = p._p.get_or_add_pPr()
            ppr.append(OxmlElement("w:bidi"))
            for r in p.runs:
                r._r.get_or_add_rPr().append(OxmlElement("w:rtl"))

    h = d.add_heading(t("x.report_title"), level=1)
    para_rtl(h)
    p = d.add_paragraph(f"{t('x.generated')}: {i18n.date(datetime.now().timestamp(), True)} · "
                        f"{i18n.num(len(files))} {t('r.name')}")
    para_rtl(p)

    headers = _headers(types, False)
    table = d.add_table(rows=1, cols=len(headers))
    table.style = "Light Grid Accent 1"
    if rtl:
        tblpr = table._tbl.tblPr
        tblpr.append(OxmlElement("w:bidiVisual"))
    for c, txt in zip(table.rows[0].cells, headers):
        c.text = txt
        for run in c.paragraphs[0].runs:
            run.bold = True
        para_rtl(c.paragraphs[0])
    for i, f in enumerate(files, 1):
        cells = table.add_row().cells
        for c, txt in zip(cells, _row(i, f, types, False, 0)):
            c.text = txt
            para_rtl(c.paragraphs[0])

    if include_text:
        for f in files:
            hh = d.add_heading(f["name"], level=2)
            para_rtl(hh)
            body = f["text"][:PDF_TEXT_LIMIT] or t("p.no_text")
            pp = d.add_paragraph(body)
            for r in pp.runs:
                r.font.color.rgb = RGBColor(0x33, 0x33, 0x33)
            para_rtl(pp)
    d.save(path)


# ------------------------------------------------------------------ PDF
def _shape(s: str) -> str:
    """Reorder Persian text for PDF drawing (reportlab has no bidi support)."""
    if not s:
        return ""
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
        return get_display(arabic_reshaper.reshape(s))
    except ImportError:
        return s


def _pdf(path, files, types, include_text):
    from xml.sax.saxutils import escape

    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle

    for w in ("Regular", "Bold"):
        name = f"Vazirmatn-{w}"
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name, str(font_path(w))))

    rtl = i18n.is_rtl()
    al = TA_RIGHT if rtl else TA_LEFT
    st = ParagraphStyle("c", fontName="Vazirmatn-Regular", fontSize=7.5, leading=11, alignment=al,
                        wordWrap="LTR")
    sth = ParagraphStyle("h", parent=st, fontName="Vazirmatn-Bold", textColor=colors.white)
    title = ParagraphStyle("t", parent=st, fontName="Vazirmatn-Bold", fontSize=15, leading=22)
    body = ParagraphStyle("b", parent=st, fontSize=8.5, leading=13)

    def wrap(line: str, style, width: float) -> list[str]:
        """Wrap in logical order first, so each visual line is shaped on its own."""
        words, out, cur = line.split(" "), [], ""
        for w in words:
            cand = f"{cur} {w}" if cur else w
            if cur and pdfmetrics.stringWidth(_shape(cand), style.fontName, style.fontSize) > width:
                out.append(cur)
                cur = w
            else:
                cur = cand
        out.append(cur)
        return out

    def P(s, style=st, width=None):
        lines = []
        for line in str(s).splitlines() or [""]:
            lines += wrap(line, style, width - 6) if width else [line]
        return Paragraph("<br/>".join(escape(_shape(x)) for x in lines), style)

    page_w = landscape(A4)[0] - 2 * cm
    fixed = [1.0, 5.0, 1.8, 1.8, 2.0]
    rest = page_w / cm - sum(fixed)
    per = rest / (len(types) + 2)
    widths = [w * cm for w in fixed + [per] * len(types) + [per * 2]]

    headers = _headers(types, False)
    data = [[P(h, sth, w) for h, w in zip(headers, widths)]]
    for i, f in enumerate(files, 1):
        data.append([P(c, st, w) for c, w in zip(_row(i, f, types, False, 0), widths)])
    if rtl:  # mirror the column order
        data = [list(reversed(r)) for r in data]
        widths = list(reversed(widths))

    tbl = LongTable(data, colWidths=widths, repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563EB")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F5F9")]),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))

    story = [P(t("x.report_title"), title, page_w),
             P(f"{t('x.generated')}: {i18n.date(datetime.now().timestamp(), True)}", st, page_w),
             Spacer(1, 8), tbl]
    if include_text:
        bold = ParagraphStyle("n", parent=body, fontName="Vazirmatn-Bold")
        for f in files:
            story += [Spacer(1, 14), P(f["name"], bold, page_w),
                      P(f["text"][:PDF_TEXT_LIMIT] or t("p.no_text"), body, page_w)]
    doc = SimpleDocTemplate(path, pagesize=landscape(A4), leftMargin=cm, rightMargin=cm,
                            topMargin=cm, bottomMargin=cm, title=t("x.report_title"))
    doc.build(story)
