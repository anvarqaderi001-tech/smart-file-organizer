"""Text extraction for every supported file type."""
from __future__ import annotations

import io
import re
import struct
import zipfile
from dataclasses import dataclass
from pathlib import Path

from app.core import ocr

KINDS = {
    "word": {".docx", ".doc", ".docm", ".rtf", ".odt"},
    "excel": {".xlsx", ".xlsm", ".xls", ".csv", ".ods"},
    "pdf": {".pdf"},
    "image": {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".gif", ".webp"},
    "powerpoint": {".pptx", ".pptm"},
    "text": {".txt", ".md", ".log", ".json", ".xml", ".html", ".htm", ".ini"},
    # no text is read from these; they are found by name, type, size and date
    "video": {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".m4v", ".mpg", ".mpeg", ".3gp"},
    "audio": {".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a", ".wma", ".opus"},
    "archive": {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".tgz"},
}
EXT_KIND = {ext: kind for kind, exts in KINDS.items() for ext in exts}
TEXT_KINDS = {"word", "excel", "pdf", "image", "powerpoint", "text"}   # kinds whose text can be read


def kind_of(path: str | Path) -> str:
    return EXT_KIND.get(Path(path).suffix.lower(), "other")


@dataclass
class ExtractResult:
    text: str = ""
    ocr_used: bool = False
    error: str | None = None


@dataclass
class ExtractOptions:
    ocr_enabled: bool = True
    ocr_languages: str = "fas+eng"
    max_pdf_ocr_pages: int = 40
    max_text_chars: int = 2_000_000


# ---------------------------------------------------------------- plain text
def _decode(data: bytes) -> str:
    if data.startswith(b"\xff\xfe") or data.startswith(b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    for enc in ("utf-8-sig", "cp1256"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


_TAGS = re.compile(r"<[^>]+>")


def _text_file(path: str, limit: int) -> str:
    with open(path, "rb") as f:
        data = f.read(limit * 2)
    s = _decode(data)
    if Path(path).suffix.lower() in (".html", ".htm", ".xml"):
        s = _TAGS.sub(" ", s)
    return s


def _rtf(path: str, limit: int) -> str:
    raw = _text_file(path, limit)
    # decode \'hh escapes (ANSI) and \uN unicode escapes, then drop control words
    raw = re.sub(r"\\u(-?\d+)\??", lambda m: chr(int(m.group(1)) % 65536), raw)
    raw = re.sub(r"\\'([0-9a-fA-F]{2})",
                 lambda m: bytes([int(m.group(1), 16)]).decode("cp1256", "replace"), raw)
    raw = re.sub(r"\\[a-zA-Z]+-?\d* ?|[{}]", "", raw)
    return raw


# ---------------------------------------------------------------- word
def _docx(path: str) -> str:
    import docx
    d = docx.Document(path)
    parts = [p.text for p in d.paragraphs]
    for t in d.tables:
        for row in t.rows:
            parts.append("\t".join(c.text for c in row.cells))
    for s in d.sections:
        for hf in (s.header, s.footer):
            parts.extend(p.text for p in hf.paragraphs)
    return "\n".join(parts)


def _doc(path: str) -> str:
    """Legacy Word 97-2003 .doc via the piece table (pure Python)."""
    import olefile
    with olefile.OleFileIO(path) as ole:
        wd = ole.openstream("WordDocument").read()
        flags = struct.unpack_from("<H", wd, 0x0A)[0]
        table_name = "1Table" if flags & 0x0200 else "0Table"
        if not ole.exists(table_name):
            table_name = "0Table" if table_name == "1Table" else "1Table"
        table = ole.openstream(table_name).read()
        fc_clx, lcb_clx = struct.unpack_from("<II", wd, 0x01A2)
        clx = table[fc_clx:fc_clx + lcb_clx]
        i = 0
        while i < len(clx) and clx[i] == 0x01:  # skip Prc blocks
            cb = struct.unpack_from("<H", clx, i + 1)[0]
            i += 3 + cb
        if i >= len(clx) or clx[i] != 0x02:
            raise ValueError("no piece table")
        lcb = struct.unpack_from("<I", clx, i + 1)[0]
        plc = clx[i + 5:i + 5 + lcb]
        n = (lcb - 4) // 12
        cps = struct.unpack_from(f"<{n + 1}I", plc, 0)
        out = []
        for k in range(n):
            fc = struct.unpack_from("<I", plc, (n + 1) * 4 + k * 8 + 2)[0]
            count = cps[k + 1] - cps[k]
            if fc & 0x40000000:
                off = (fc & ~0x40000000) // 2
                out.append(wd[off:off + count].decode("cp1252", errors="replace"))
            else:
                out.append(wd[fc:fc + count * 2].decode("utf-16-le", errors="replace"))
    text = "".join(out)
    text = text.replace("\r", "\n").replace("\x07", "\t")
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", text)


def _odf(path: str) -> str:
    with zipfile.ZipFile(path) as z:
        xml = z.read("content.xml").decode("utf-8", errors="replace")
    xml = re.sub(r"</text:p>|<text:line-break/>|</table:table-row>", "\n", xml)
    xml = re.sub(r"</table:table-cell>", "\t", xml)
    return _TAGS.sub("", xml)


# ---------------------------------------------------------------- excel
def _cell(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def _xlsx(path: str, limit: int) -> str:
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    parts, size = [], 0
    try:
        for ws in wb.worksheets:
            parts.append(f"# {ws.title}")
            for row in ws.iter_rows(values_only=True):
                line = "\t".join(_cell(v) for v in row).strip()
                if line:
                    parts.append(line)
                    size += len(line)
                    if size > limit:
                        return "\n".join(parts)
    finally:
        wb.close()
    return "\n".join(parts)


def _xls(path: str, limit: int) -> str:
    import xlrd
    book = xlrd.open_workbook(path, on_demand=True)
    parts, size = [], 0
    for sh in book.sheets():
        parts.append(f"# {sh.name}")
        for r in range(sh.nrows):
            line = "\t".join(_cell(v) for v in sh.row_values(r)).strip()
            if line:
                parts.append(line)
                size += len(line)
                if size > limit:
                    return "\n".join(parts)
    return "\n".join(parts)


# ---------------------------------------------------------------- powerpoint
def _pptx(path: str) -> str:
    from pptx import Presentation
    prs = Presentation(path)
    parts = []
    for i, slide in enumerate(prs.slides, 1):
        parts.append(f"# Slide {i}")
        for shape in slide.shapes:
            if shape.has_text_frame:
                parts.append(shape.text_frame.text)
            if getattr(shape, "has_table", False) and shape.has_table:
                for row in shape.table.rows:
                    parts.append("\t".join(c.text for c in row.cells))
        if slide.has_notes_slide:
            parts.append(slide.notes_slide.notes_text_frame.text)
    return "\n".join(parts)


# ---------------------------------------------------------------- pdf
def _pdf(path: str, opt: ExtractOptions) -> tuple[str, bool]:
    import pymupdf
    from PIL import Image
    parts, used_ocr, ocr_pages = [], False, 0
    can_ocr = opt.ocr_enabled and ocr.available()
    with pymupdf.open(path) as doc:
        if doc.needs_pass:
            raise ValueError("password-protected PDF")
        for page in doc:
            t = page.get_text("text") or ""
            if len(t.strip()) < 30 and can_ocr and ocr_pages < opt.max_pdf_ocr_pages \
                    and page.get_images(full=False):
                pix = page.get_pixmap(dpi=200, colorspace=pymupdf.csGRAY)
                img = Image.open(io.BytesIO(pix.tobytes("png")))
                t = ocr.ocr_image(img, opt.ocr_languages)
                used_ocr = True
                ocr_pages += 1
            parts.append(t)
            if sum(len(p) for p in parts) > opt.max_text_chars:
                break
    return "\n".join(parts), used_ocr


# ---------------------------------------------------------------- dispatcher
def extract(path: str, opt: ExtractOptions | None = None) -> ExtractResult:
    opt = opt or ExtractOptions()
    ext = Path(path).suffix.lower()
    kind = EXT_KIND.get(ext, "other")
    res = ExtractResult()
    try:
        if ext == ".docx" or ext == ".docm":
            res.text = _docx(path)
        elif ext == ".doc":
            res.text = _doc(path)
        elif ext in (".odt", ".ods"):
            res.text = _odf(path)
        elif ext == ".rtf":
            res.text = _rtf(path, opt.max_text_chars)
        elif ext in (".xlsx", ".xlsm"):
            res.text = _xlsx(path, opt.max_text_chars)
        elif ext == ".xls":
            res.text = _xls(path, opt.max_text_chars)
        elif ext in (".pptx", ".pptm"):
            res.text = _pptx(path)
        elif ext == ".pdf":
            res.text, res.ocr_used = _pdf(path, opt)
        elif kind == "image":
            if opt.ocr_enabled and ocr.available():
                res.text = ocr.ocr_file(path, opt.ocr_languages)
                res.ocr_used = True
        elif kind in ("text",) or ext == ".csv":
            res.text = _text_file(path, opt.max_text_chars)
    except Exception as e:  # noqa: BLE001 - one bad file must not stop a scan
        res.error = f"{type(e).__name__}: {e}"[:500]
    if res.text and len(res.text) > opt.max_text_chars:
        res.text = res.text[:opt.max_text_chars]
    return res
