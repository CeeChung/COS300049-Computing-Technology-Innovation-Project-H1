# input_adapters.py - accept many input types and turn every one into the same clean prose,
# so the detector measures the writing, not the container it arrived in.
#   pasted text / .txt   -> as is
#   chatbot markdown     -> headings and bullets become full sentences, symbols removed
#   .html / pasted HTML  -> visible text only, block tags become line breaks
#   .docx                -> paragraphs; headings / list items treated like markdown ones
#   .pdf                 -> text layer, with line-wrap and hyphen repair; scanned PDF -> OCR
#   .png / .jpg (screenshot or photo) -> OCR (Tesseract, else RapidOCR)
# Every path ends in the same steps as training data: normalise_text + mask_pii (clean.py).

from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

import clean

TEXT_EXT = {".txt", ".md", ".markdown"}
HTML_EXT = {".html", ".htm"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff"}
SUPPORTED = TEXT_EXT | HTML_EXT | IMAGE_EXT | {".docx", ".pdf"}


# ---------------- markdown ----------------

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


# ---------------- html ----------------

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
            self.parts.append(" ")                 # marks "end of heading/list item"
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
    text = re.sub(r"([^.!?:;\s])\s* ", r"\1.\n", text).replace(" ", "\n")
    return re.sub(r"\n\s*\n+", "\n\n", text)


# ---------------- documents ----------------

def read_docx(path) -> str:
    from docx import Document
    doc, lines = Document(str(path)), []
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


def read_pdf(path) -> tuple[str, list[str]]:
    from pypdf import PdfReader
    pages = [pg.extract_text() or "" for pg in PdfReader(str(path)).pages]
    text = "\n\n".join(pages)
    if len(text.split()) >= 5:
        return _join_wrapped_lines(text), []
    # no text layer = scanned PDF -> render each page and OCR it
    import pypdfium2 as pdfium
    pdf = pdfium.PdfDocument(str(path))
    imgs = [pdf[i].render(scale=2).to_pil() for i in range(len(pdf))]
    return "\n\n".join(ocr_image(im) for im in imgs), ["scanned PDF: text recovered with OCR"]


# ---------------- images (OCR) ----------------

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


def ocr_image(img) -> str:
    from PIL import Image, ImageOps
    if not isinstance(img, Image.Image):
        img = Image.open(img)
    img = ImageOps.exif_transpose(img).convert("L")      # phone photos: fix rotation, greyscale
    if img.width < 1000:                                  # small screenshots: upscale for OCR
        img = img.resize((img.width * 2, img.height * 2))
    return _join_wrapped_lines(_ocr_lines(img))


# ---------------- entry point ----------------

def _as_path(source):
    if isinstance(source, Path):
        return source
    s = str(source)
    if len(s) < 260 and "\n" not in s and Path(s).suffix.lower() in SUPPORTED and Path(s).exists():
        return Path(s)
    return None


def load_input(source, kind: str | None = None) -> dict:
    # source = a file path or a pasted string; returns the text the model will see + a log
    steps, notes = [], []
    path = _as_path(source)
    kind = kind or (path.suffix.lower() if path else "paste")

    if kind in IMAGE_EXT:
        text = ocr_image(path); steps.append(f"OCR ({_OCR.get('name')})")
    elif kind == ".pdf":
        text, n = read_pdf(path); notes += n; steps.append("PDF text layer")
    elif kind == ".docx":
        text = read_docx(path); steps.append("Word paragraphs")
    else:
        text = path.read_text(encoding="utf-8", errors="replace") if path else str(source)
        steps.append("text file" if path else "pasted text")
        if kind in HTML_EXT or looks_like_html(text):
            text = html_to_text(text); steps.append("HTML -> text")

    if looks_like_markdown(text):
        text, n = markdown_to_prose(text); notes += n; steps.append("markdown -> prose")
    text = clean.normalise_text(text)
    text, n_masked = clean.mask_pii(text)
    steps.append("normalise + mask" + (f" ({n_masked} masked)" if n_masked else ""))
    if len(text.split()) < 25:
        notes.append("fewer than 25 words: score is unreliable")
    return {"text": text, "source": kind, "steps": steps, "notes": notes}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Show the clean text the detector sees for any input.")
    ap.add_argument("source", help="file path (.txt .md .html .docx .pdf .png .jpg) or quoted text")
    r = load_input(ap.parse_args().source)
    print(" -> ".join(r["steps"]))
    for n in r["notes"]:
        print("note:", n)
    print("-" * 60 + "\n" + r["text"])
