# error handling, CORS and DoS behaviour beyond the basic contract

import io
import time

import pytest

def test_unexpected_error_shape(client, monkeypatch):
    def boom(*a, **k): raise RuntimeError("secret internal detail")
    monkeypatch.setattr(client.app.state.pool, "run", boom)
    r = client.post("/api/v1/detect", json={"text": "hello there this is a test"})
    assert r.status_code == 500 and "secret" not in r.text and r.json()["error"]["code"] == "INTERNAL_ERROR"

def test_cors_on_error_response(client):
    r = client.post("/api/v1/detect", json={"text": " "}, headers={"Origin": "http://localhost:5173"})
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"

def test_cors_evil(client):
    r = client.get("/api/v1/health", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in r.headers

def test_ocr_page_cap(client):
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import ImageReader
    from PIL import Image
    img = Image.new("L", (200, 200), 255)
    buf = io.BytesIO(); c = canvas.Canvas(buf)
    for _ in range(8):
        c.drawImage(ImageReader(img), 20, 20, 200, 200); c.showPage()
    c.save()
    r = client.post("/api/v1/detect/file", files={"file": ("scan.pdf", buf.getvalue(), "application/pdf")})
    assert r.status_code == 413 and r.json()["error"]["code"] == "SCAN_TOO_MANY_PAGES"

def test_timeout_kills_job(client):
    pool = client.app.state.pool
    old = pool.timeout_s; pool.timeout_s = 1
    try:
        from app.errors import ApiError
        with pytest.raises(ApiError) as e:
            pool.run(time.sleep, 5)
        assert e.value.code == "PROCESSING_TIMEOUT"
    finally:
        pool.timeout_s = old
    time.sleep(3)
    assert client.post("/api/v1/detect", json={"text": "worker recovered after the timeout kill"}).status_code == 200

def test_admission_503(client):
    pool = client.app.state.pool
    for _ in range(pool.capacity): pool._slots.acquire()
    try:
        r = client.post("/api/v1/detect", json={"text": "hello friend how are you"})
        assert r.status_code == 503 and r.headers.get("retry-after") == "5"
    finally:
        for _ in range(pool.capacity): pool._slots.release()

def test_hash_mismatch_refuses(tmp_path):
    from app.services import integrity
    p = tmp_path / "m.joblib"; p.write_bytes(b"tampered")
    with pytest.raises(integrity.ModelIntegrityError):
        integrity.verify(p, "0" * 64)

def test_jpeg_upload_ok(client):
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (900, 300), "white"); d = ImageDraw.Draw(img)
    d.text((10, 10), "The committee reviewed the report carefully today.", fill="black")
    b = io.BytesIO(); img.save(b, "JPEG")
    r = client.post("/api/v1/detect/file", files={"file": ("x.jpg", b.getvalue(), "image/jpeg")})
    assert r.status_code == 200
