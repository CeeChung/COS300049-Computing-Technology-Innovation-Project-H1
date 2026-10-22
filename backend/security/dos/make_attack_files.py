# builds real, oversized inputs that trip the cost caps (DoS defence, layer 1).
# these are honestly large, not amplified payloads: each one's real metadata is over a cap,
# so the server rejects it before doing the expensive work.
# usage: python security/dos/make_attack_files.py

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

OUT = Path(__file__).resolve().parent / "files"
LINE = "The committee reviewed the annual report and noted the quarterly figures in detail. "


def text_pdf(pages: int, name: str) -> Path:
    # a real multi-page PDF with a text layer; over the 20-page cap, refused before parsing text
    OUT.mkdir(exist_ok=True)
    path = OUT / name
    c = canvas.Canvas(str(path), pagesize=A4)
    for p in range(pages):
        text = c.beginText(50, 800)
        for _ in range(35):
            text.textLine(LINE)
        c.drawText(text)
        c.showPage()
    c.save()
    return path


def image_only_pdf(pages: int, name: str) -> Path:
    # scanned-style pages (no text layer) so the server falls to the OCR path, capped at 5 pages
    OUT.mkdir(exist_ok=True)
    path = OUT / name
    page = Image.new("L", (1240, 1754), 255)  # one modest A4-ish page
    # some printed lines so OCR has real work to do, like a scanned essay
    draw = ImageDraw.Draw(page)
    for row in range(12):
        draw.text((80, 60 + row * 27), "This scanned line of essay text gives the OCR engine real work to do.", fill=0)
    tmp = OUT / "_page.png"
    page.save(tmp)
    c = canvas.Canvas(str(path), pagesize=A4)
    for _ in range(pages):
        c.drawImage(str(tmp), 20, 20, width=555, height=800)
        c.showPage()
    c.save()
    tmp.unlink()
    return path


def oversized_image(name: str, side: int = 4000) -> Path:
    # a genuine image whose real pixel count is over the 12 MP cap; refused from the header
    OUT.mkdir(exist_ok=True)
    path = OUT / name
    Image.new("L", (side, side), 200).save(path, optimize=True)
    return path


if __name__ == "__main__":
    made = [
        text_pdf(60, "pdf_60_pages.pdf"),
        image_only_pdf(30, "scanned_30_pages.pdf"),
        oversized_image("image_16MP.png", 4000),
        image_only_pdf(5, "scanned_5_pages.pdf"),  # allowed size, the heavy request in dos_probe.py
    ]
    for p in made:
        print(f"{p.name:24} {p.stat().st_size/1000:7.1f} KB")
