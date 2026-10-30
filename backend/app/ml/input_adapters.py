from __future__ import annotations

import io
import re
import zipfile
from html.parser import HTMLParser

from . import clean
from .limits import LIMITS, InputLimitError

TEXT_EXT = {".txt", ".md", ".markdown"}
HTML_EXT = {".html", ".htm"}
IMAGE_EXT = {".png", ".jpg", ".jpeg"}
SUPPORTED = TEXT_EXT | HTML_EXT | IMAGE_EXT | {".docx", ".pdf"}


# markdown 

_MD_SIGNALS = [
    re.compile(r"^\s{0,3}#{1,6}\s", re.M),            # # heading
    re.compile(r"^\s*[-*+•]\s+\S", re.M),              # - bullet
    re.compile(r"^\s*\d+[.)]\s+\S", re.M),             # 1. numbered item
    re.compile(r"\*\*[^*\n]+\*\*|__[^_\n]+__"),        # **bold**
    re.compile(r"\[[^\]\n]+\]\([^)\s]+\)"),             # [link](url)
    re.compile(r"^```", re.M),                         # code fence
    re.compile(r"^\s*\|.*\|\s*$", re.M),               # | table |
]


def looks_like_markdown(text: str) -> bool:
    # two different kinds of markup (or many of one kind) = formatted chatbot output
    hits = [len(p.findall(text)) for p in _MD_SIGNALS]
    return sum(h > 0 for h in hits) >= 2 or max(hits) >= 3


def _end_sentence(s: str) -> str:
    # a heading or bullet is a sentence the reader sees; without a full stop the sentence
    # splitter glues it to the next line and fakes very uneven sentence lengths (burstiness)
    s = s.strip()
    return s if not s or s[-1] in ".!?:;" else s + "."


def _strip_inline(s: str) -> str:
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", s)              # images
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)          # [text](url) -> text
    s = re.sub(r"(\*\*|__)(.+?)\1", r"\2", s)               # bold
    s = re.sub(r"(?<![\w*])\*(?!\s)([^*\n]+?)\*(?!\w)", r"\1", s)  # *italic*
    s = re.sub(r"(?<![\w_])_(?!\s)([^_\n]+?)_(?!\w)", r"\1", s)    # _italic_
    s = re.sub(r"`([^`]+)`", r"\1", s)                      # `code`
    s = re.sub(r"~~(.+?)~~", r"\1", s)                      # ~~strike~~
    return s


def markdown_to_prose(text: str) -> tuple[str, list[str]]:
    notes, out, para = [], [], []
    text = re.sub(r"```.*?```", "", text, flags=re.S)       # code is not prose
    if "```" in text:
        notes.append("unclosed code fence")

    def flush():
        if para:
            out.append(" ".join(para))
            para.clear()

    for raw in text.split("\n"):
        line = raw.strip()
        if not line or re.fullmatch(r"[-*_=\s]{3,}", line):  # blank line or horizontal rule
            flush()
            continue
        if re.fullmatch(r"\|?[\s:|-]+\|?", line):              # table separator row
            continue
        m = re.match(r"^#{1,6}\s+(.*)", line)
        if m:
            flush(); out.append(_end_sentence(_strip_inline(m.group(1)))); continue
        m = re.match(r"^(?:[-*+•]|\d+[.)])\s+(.*)", line)
        if m:
            flush(); out.append(_end_sentence(_strip_inline(m.group(1)))); continue
        if line.startswith("|"):                                # table row -> one sentence
            cells = [c.strip() for c in line.strip("|").split("|") if c.strip()]
            flush(); out.append(_end_sentence(", ".join(_strip_inline(c) for c in cells))); continue
        para.append(_strip_inline(re.sub(r"^>\s?", "", line)))  # normal line (or quote)
    flush()
    return "\n\n".join(p for p in out if p.strip()), notes


# html

class _HTMLText(HTMLParser):
    BLOCK = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "section", "article", "blockquote"}
    HEAD = {"h1", "h2", "h3", "h4", "h5", "h6", "li"}

    def __init__(self):
        super().__init__()
        self.parts, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.skip += 1
        elif tag in self.BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"):
            self.skip = max(0, self.skip - 1)
        elif tag in self.HEAD:
            self.parts.append("\u2029")                 # marks "end of heading/list item"
        elif tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def looks_like_html(text: str) -> bool:
    return len(re.findall(r"</?(p|div|span|br|li|h[1-6]|body|html)\b", text, re.I)) >= 2


def html_to_text(html: str) -> str:
    p = _HTMLText()
    p.feed(html)
    text = "".join(p.parts)
    # headings / list items end a sentence, same rule as markdown
    text = re.sub(r"([^.!?:;\s])\s*\u2029", r"\1.\n", text).replace("\u2029", "\n")
    return re.sub(r"\n\s*\n+", "\n\n", text)


# documents

def check_docx_size(data: bytes) -> None:
    # zip bomb guard: sum the declared sizes in the central directory before python-docx expands anything
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        total = sum(i.file_size for i in z.infolist())
        packed = sum(i.compress_size for i in z.infolist()) or 1
    if total > LIMITS.docx_max_unzipped:
        raise InputLimitError("DOCX_TOO_LARGE", f"The Word file expands to more than {LIMITS.docx_max_unzipped // 1_000_000} MB.")
    if total / packed > LIMITS.docx_max_ratio:
        raise InputLimitError("DOCX_TOO_COMPRESSED", "The Word file is compressed far more than a normal document.")


def read_docx(data: bytes) -> str:
    from docx import Document
    check_docx_size(data)
    doc, lines = Document(io.BytesIO(data)), []
    for p in doc.paragraphs:
        t = p.text.strip()
        if not t:
            continue
        style = (p.style.name or "").lower() if p.style is not None else ""
        lines.append(_end_sentence(t) if ("heading" in style or "list" in style or "title" in style) else t)
    for table in doc.tables:                            # table rows -> one sentence each
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                lines.append(_end_sentence(", ".join(dict.fromkeys(cells))))
    return "\n\n".join(lines)


def _join_wrapped_lines(text: str) -> str:
    # PDF and OCR break lines at the page edge, not at sentence ends: re-join them,
    # repair hyphenated words ("detec-\ntion"), keep blank lines as paragraph breaks
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    paras = re.split(r"\n\s*\n", text)
    return "\n\n".join(re.sub(r"\s*\n\s*", " ", p).strip() for p in paras if p.strip())


def read_pdf(data: bytes) -> tuple[str, list[str]]:
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(data))
    # page count is read from the cross-reference table, before any page is parsed or rendered
    if len(reader.pages) > LIMITS.pdf_max_pages:
        raise InputLimitError("PDF_TOO_MANY_PAGES", f"PDFs are limited to {LIMITS.pdf_max_pages} pages.")
    pages = [pg.extract_text() or "" for pg in reader.pages]
    text = "\n\n".join(pages)
    if len(text.split()) >= 5:
        return _join_wrapped_lines(text), []
    # no text layer = scanned PDF -> render pages and OCR them, the most expensive path in the app
    import pypdfium2 as pdfium
    pdf = pdfium.PdfDocument(data)
    if len(pdf) > LIMITS.ocr_max_pages:
        raise InputLimitError("SCAN_TOO_MANY_PAGES", f"Scanned PDFs are limited to {LIMITS.ocr_max_pages} pages.")
    imgs = []
    for i in range(len(pdf)):
        w, h = pdf[i].get_size()
        # scale chosen so a page with a huge declared size still renders under the pixel cap
        scale = min(2.0, (LIMITS.image_max_pixels / max(w * h, 1)) ** 0.5)
        if scale < 0.25:
            raise InputLimitError("PDF_PAGE_TOO_LARGE", "A PDF page is too large to read.")
        imgs.append(pdf[i].render(scale=scale).to_pil())
    return "\n\n".join(ocr_image(im) for im in imgs), ["scanned PDF: text recovered with OCR"]


# images (OCR)

_OCR = {}


def _init_ocr():
    # Tesseract reads English best (keeps spaces); RapidOCR is the pip-only fallback
    try:
        import os
        import pytesseract
        win = r"C:\Program Files\Tesseract-OCR\tesseract.exe"   # default Windows install path
        if os.name == "nt" and os.path.exists(win):
            pytesseract.pytesseract.tesseract_cmd = win
        pytesseract.get_tesseract_version()                    # raises if the program is missing
        _OCR.update(engine=pytesseract, name="tesseract")
    except Exception:
        from rapidocr_onnxruntime import RapidOCR
        _OCR.update(engine=RapidOCR(), name="rapidocr")


def _ocr_lines(img):
    if "engine" not in _OCR:
        _init_ocr()
    if _OCR["name"] == "rapidocr":
        import numpy as np
        result, _ = _OCR["engine"](np.array(img.convert("RGB")))
        # result = [box, text, score]; sort top-to-bottom then left-to-right (reading order)
        items = sorted(result or [], key=lambda r: (round(r[0][0][1] / 12), r[0][0][0]))
        return _group_lines(items)
    return _OCR["engine"].image_to_string(img)


def _group_lines(items) -> str:
    # rebuild paragraphs from OCR boxes: a vertical gap larger than ~1.6 line heights = new paragraph
    lines, last_y, last_h = [], None, None
    for box, txt, _ in items:
        y, h = box[0][1], box[3][1] - box[0][1]
        if last_y is not None and y - last_y > 1.6 * max(h, last_h, 1):
            lines.append("")
        lines.append(txt)
        last_y, last_h = y, h
    return "\n".join(lines)


def open_image(data: bytes):
    from PIL import Image
    img = Image.open(io.BytesIO(data))
    # Image.open only reads the header, so the size check happens before any pixel is decoded
    if img.width * img.height > LIMITS.image_max_pixels:
        raise InputLimitError("IMAGE_TOO_LARGE", f"Images are limited to {LIMITS.image_max_pixels // 1_000_000} megapixels.")
    return img


def ocr_image(img) -> str:
    from PIL import ImageOps
    img = ImageOps.exif_transpose(img).convert("L")      # phone photos: fix rotation, greyscale
    if img.width < 1000 and img.width * img.height * 4 <= LIMITS.image_max_pixels:
        img = img.resize((img.width * 2, img.height * 2))  # small screenshots: upscale for OCR
    return _join_wrapped_lines(_ocr_lines(img))


# entry point

def _cap(text: str, notes: list[str]) -> str:
    if len(text) > LIMITS.max_text_chars:
        notes.append(f"only the first {LIMITS.max_text_chars:,} characters were scored")
        return text[:LIMITS.max_text_chars]
    return text


def load_input(source: str | bytes, kind: str = "paste") -> dict:
    # every input, pasted or uploaded, ends up as the same clean plain text, so the model always sees
    # text cleaned the same way as in training (plus the 2.8 defence). steps and notes are shown to the user
    # source = pasted text, or the bytes of an upload with kind = its extension
    steps, notes = [], []
    if kind in IMAGE_EXT:
        text = ocr_image(open_image(source)); steps.append(f"OCR ({_OCR.get('name')})")
    elif kind == ".pdf":
        text, n = read_pdf(source); notes += n; steps.append("PDF text layer")
    elif kind == ".docx":
        text = read_docx(source); steps.append("Word paragraphs")
    else:
        text = source.decode("utf-8") if isinstance(source, bytes) else str(source)
        steps.append("pasted text" if kind == "paste" else "text file")
        if kind in HTML_EXT or looks_like_html(text):
            text = html_to_text(text); steps.append("HTML -> text")
    text = _cap(text, notes)

    if looks_like_markdown(text):
        text, n = markdown_to_prose(text); notes += n; steps.append("markdown -> prose")
    text, n_disguised = clean.normalise_with_report(text)  # 2.8 defence: look-alikes and hidden characters undone
    if n_disguised >= clean.WARN_AT:
        notes.append(f"{n_disguised} disguised characters (look-alike letters or hidden formatting) "
                     "were found and cleaned before scoring")
    text, n_masked = clean.mask_pii(text)
    steps.append("normalise + mask" + (f" ({n_masked} masked)" if n_masked else ""))
    if len(text.split()) < 25:
        notes.append("fewer than 25 words: score is unreliable")
    return {"text": text, "source": kind, "steps": steps, "notes": notes}
