# the two Assignment 3 defences

import io
import zipfile


def _png_1px():
    import base64
    return base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")


def _upload(client, filename, content, ctype="application/octet-stream"):
    return client.post("/api/v1/detect/file", files={"file": (filename, content, ctype)})


# unsafe file upload defence

def test_path_traversal_filename(client):
    r = _upload(client, "../../app/main.py", b"print(1)\n", "text/plain")
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "INVALID_FILENAME"


def test_exe_disguised_as_pdf(client):
    r = _upload(client, "essay.pdf", b"MZ\x90\x00" + b"\x00" * 100, "application/pdf")
    assert r.status_code == 415
    assert r.json()["error"]["code"] == "CONTENT_TYPE_MISMATCH"


def test_png_bytes_with_jpg_extension(client):
    r = _upload(client, "pic.jpg", _png_1px(), "image/jpeg")
    assert r.status_code == 415


def test_zip_slip_docx(client):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", "<document/>")
        z.writestr("../../evil.txt", "x")
    r = _upload(client, "resume.docx", buf.getvalue())
    assert r.status_code == 415
    assert r.json()["error"]["code"] == "UNSAFE_ARCHIVE"


def test_disallowed_extension(client):
    r = _upload(client, "legacy.doc", b"\xd0\xcf\x11\xe0data", "application/msword")
    assert r.status_code == 415
    assert r.json()["error"]["code"] == "UNSUPPORTED_FILE_TYPE"


def test_valid_text_file_scored(client):
    body = ("This paragraph is written to be long enough for the detector to score it properly, "
            "well past the twenty-five word minimum it needs to produce a reliable result here.")
    r = _upload(client, "note.txt", body.encode(), "text/plain")
    assert r.status_code == 200
    assert r.json()["input"]["source"] == ".txt"


# denial of service defence (caps enforced before the work)

def test_pdf_over_page_cap_rejected(client):
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import A4
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    for _ in range(25):
        c.drawString(50, 800, "page of text")
        c.showPage()
    c.save()
    r = _upload(client, "big.pdf", buf.getvalue(), "application/pdf")
    assert r.status_code == 413
    assert r.json()["error"]["code"] == "PDF_TOO_MANY_PAGES"


def test_oversized_image_rejected(client):
    from PIL import Image
    buf = io.BytesIO()
    Image.new("L", (4000, 4000), 200).save(buf, format="PNG")
    r = _upload(client, "huge.png", buf.getvalue(), "image/png")
    assert r.status_code == 413
    assert r.json()["error"]["code"] == "IMAGE_TOO_LARGE"
