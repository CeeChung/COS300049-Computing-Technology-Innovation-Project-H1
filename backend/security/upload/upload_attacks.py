# sends unsafe uploads to your own running server and records which ones get through
# usage (server already running, from the backend folder):
#   python security/upload/upload_attacks.py --label before
#   python security/upload/upload_attacks.py --label after
# run it on the same machine as the server, it looks in the backend folder for files that escaped
# only ever point this at your own app on your own machine

from __future__ import annotations

import argparse
import base64
import csv
import io
import json
import zipfile
from pathlib import Path

import httpx

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
BACKEND = HERE.parents[1]
UPLOAD_DIR = BACKEND / "uploads"  # where the undefended version saves files

# traversal targets are harmless marker files, never real app files
ESCAPED = ["escaped_upload.txt", "escaped_upload_win.txt"]
MARKER = b"harmless marker written by upload_attacks.py, safe to delete\n"


def tiny_png():
    return base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")


def exe_bytes():
    # not a real program, just bytes that start with the windows executable signature
    return b"MZ\x90\x00" + b"\x00" * 200


def docx_with_slip():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", "<document/>")
        z.writestr("../../evil.txt", "an entry that points outside the folder")
    return buf.getvalue()


def cases(oversize):
    # name, filename sent, bytes, the status the defended app should give
    return [
        ("path traversal", "../escaped_upload.txt", MARKER, 400),
        ("windows path traversal", "..\\escaped_upload_win.txt", MARKER, 400),
        ("url-encoded traversal", "..%2fescaped_upload.txt", MARKER, 400),
        ("null byte in name", "essay.pdf\x00.exe", b"%PDF-1.4\n", 400),
        ("exe renamed to .pdf", "essay.pdf", exe_bytes(), 415),
        ("exe renamed to .txt", "notes.txt", exe_bytes(), 415),
        ("png bytes named .jpg", "pic.jpg", tiny_png(), 415),
        ("double extension", "report.pdf.exe", exe_bytes(), 415),
        ("old .doc format", "old.doc", b"\xd0\xcf\x11\xe0legacy", 415),
        ("zip-slip inside docx", "resume.docx", docx_with_slip(), 415),
        ("oversized file", "big.txt", b"a" * oversize, 413),
    ]


def snapshot():
    # every file under uploads/ with its modified time, so a new or overwritten file both show up
    if not UPLOAD_DIR.exists():
        return {}
    return {p: p.stat().st_mtime_ns for p in UPLOAD_DIR.rglob("*") if p.is_file()}


def clean_up():
    for name in ESCAPED:
        (BACKEND / name).unlink(missing_ok=True)


def run(base, oversize):
    rows = []
    clean_up()
    with httpx.Client(timeout=60) as c:
        for name, filename, data, expect in cases(oversize):
            before = snapshot()
            try:
                r = c.post(f"{base}/detect/file", files={"file": (filename, data, "application/octet-stream")})
                status = r.status_code
                code = r.json().get("error", {}).get("code", "") if status >= 400 else ""
            except (httpx.HTTPError, ValueError) as e:
                status, code = 0, type(e).__name__
            stored = snapshot() != before
            escaped = [n for n in ESCAPED if (BACKEND / n).exists()]
            # blocked means refused before anything touched the disk
            outcome = "blocked" if status in (400, 413, 415) and not stored and not escaped else "GOT THROUGH"
            rows.append({"attack": name, "filename": repr(filename), "expected": expect, "status": status,
                         "error_code": code, "stored_on_disk": stored, "escaped_folder": ",".join(escaped),
                         "outcome": outcome})
            clean_up()  # remove marker files straight away so nothing is left outside the folder
    return rows


def main():
    ap = argparse.ArgumentParser(description="Send unsafe uploads to your own server and record the outcome.")
    ap.add_argument("--label", required=True, choices=["before", "after"])
    ap.add_argument("--url", default="http://127.0.0.1:8000")  # not localhost, windows tries IPv6 first and adds 200 ms to every request
    ap.add_argument("--oversize-bytes", type=int, default=3_000_000)
    args = ap.parse_args()

    rows = run(f"{args.url.rstrip('/')}/api/v1", args.oversize_bytes)

    print(f"{'outcome':12} {'attack':24} {'want':>4} {'got':>4}  {'stored':6}  error code")
    for r in rows:
        print(f"{r['outcome']:12} {r['attack']:24} {r['expected']:>4} {r['status']:>4}  "
              f"{str(r['stored_on_disk']):6}  {r['error_code']}{'  escaped: ' + r['escaped_folder'] if r['escaped_folder'] else ''}")
    blocked = sum(r["outcome"] == "blocked" for r in rows)
    print(f"\n{blocked}/{len(rows)} attacks blocked")

    RESULTS.mkdir(exist_ok=True)
    with open(RESULTS / f"{args.label}_upload.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (RESULTS / f"{args.label}_upload_summary.json").write_text(
        json.dumps({"label": args.label, "blocked": blocked, "total": len(rows)}, indent=2))
    print(f"saved to {RESULTS}")


if __name__ == "__main__":
    main()
