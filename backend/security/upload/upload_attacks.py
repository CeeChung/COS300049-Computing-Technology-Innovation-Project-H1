# exercises the unsafe-file-upload defence against your own running server.
# run the server first, then: python security/upload/upload_attacks.py --url http://localhost:8000
# tests only your own app on your own machine.

from __future__ import annotations

import argparse
import io
import zipfile

import httpx

OK = "PASS"
BAD = "FAIL"


def case(name, expect_status, filename, content, content_type="application/octet-stream"):
    return {"name": name, "expect": expect_status, "filename": filename,
            "content": content, "content_type": content_type}


def tiny_png() -> bytes:
    import base64
    return base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")


def exe_bytes() -> bytes:
    # a harmless file that merely starts with the Windows executable magic number
    return b"MZ\x90\x00" + b"\x00" * 200


def docx_with_slip() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", "<document/>")
        z.writestr("../../evil.txt", "escaped the folder")
    return buf.getvalue()


def cases(oversize_bytes: int):
    return [
        case("oversized file (hygiene limit)", 413, "big.txt", b"a" * oversize_bytes, "text/plain"),
        case("path traversal filename", 400, "../../app/main.py", b"print('x')\n", "text/plain"),
        case("windows traversal filename", 400, "..\\..\\win.txt", b"hi there\n", "text/plain"),
        case("url-encoded traversal", 400, "..%2f..%2fetc%2fpasswd", b"hi\n", "text/plain"),
        case("null byte double extension", 400, "essay.pdf\x00.exe", b"%PDF-1.4\n", "application/pdf"),
        case("exe renamed as pdf", 415, "essay.pdf", exe_bytes(), "application/pdf"),
        case("exe renamed as txt", 415, "notes.txt", exe_bytes(), "text/plain"),
        case("png magic but jpg extension", 415, "pic.jpg", tiny_png(), "image/jpeg"),
        case("double extension exe", 415, "report.pdf.exe", exe_bytes(), "application/octet-stream"),
        case("disallowed type (.doc)", 415, "old.doc", b"\xd0\xcf\x11\xe0legacy", "application/msword"),
        case("zip-slip inside docx", 415, "resume.docx", docx_with_slip(),
             "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    ]


def run(url, oversize_bytes):
    rows = []
    with httpx.Client(timeout=30) as c:
        for t in cases(oversize_bytes):
            try:
                r = c.post(f"{url}/api/v1/detect/file",
                           files={"file": (t["filename"], t["content"], t["content_type"])})
                code = r.status_code
                err = r.json().get("error", {}).get("code", "") if code >= 400 else "200-OK"
            except Exception as e:
                code, err = 0, type(e).__name__
            verdict = OK if code == t["expect"] else BAD
            rows.append((verdict, t["name"], t["expect"], code, err))
    print(f"{'result':6} {'attack':34} {'want':>4} {'got':>4}  code")
    for v, name, want, got, err in rows:
        print(f"{v:6} {name:34} {want:>4} {got:>4}  {err}")
    passed = sum(v == OK for v, *_ in rows)
    print(f"\n{passed}/{len(rows)} attacks blocked as expected")
    return passed == len(rows)


def main():
    ap = argparse.ArgumentParser(description="Attack your own upload endpoint and check each is refused.")
    ap.add_argument("--url", default="http://localhost:8000")
    ap.add_argument("--oversize-bytes", type=int, default=3_000_000)
    args = ap.parse_args()
    ok = run(args.url, args.oversize_bytes)
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
