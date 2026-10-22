# Posts text to /api/v1/detect and returns verdict + probability
# For testing:
# python backend/security/evasion/detect_client.py "some text" --base-url http://127.0.0.1:8000
# uses httpx, already pinned in requirements.txt, so a clean install can run it

import argparse
import time

import httpx

BASE_URL = "http://127.0.0.1:8000"  # not localhost, windows tries IPv6 first and adds 200 ms to every request
_client = httpx.Client(timeout=60)  # shared by all threads, keeps connections open between requests

# busy or temporary errors worth retrying; 503 from our admission control comes with Retry-After
RETRY_STATUS = {429, 500, 502, 503, 504}


def _wait(response, attempt):
    # the server says how long to wait when it is busy, otherwise back off 1, 2, 4 ... up to 10 s
    header = response.headers.get("Retry-After", "") if response is not None else ""
    return float(header) if header.isdigit() else min(2 ** attempt, 10)


def detect(text, base_url=BASE_URL, retries=6, timeout=60):
    url = base_url.rstrip("/") + "/api/v1/detect"
    error = None
    for attempt in range(retries):
        try:
            r = _client.post(url, json={"text": text}, timeout=timeout)
        except httpx.HTTPError as e:
            error = repr(e)
            time.sleep(_wait(None, attempt))
            continue
        if r.status_code in RETRY_STATUS:
            error = f"HTTP {r.status_code}"
            time.sleep(_wait(r, attempt))
            continue
        if r.status_code >= 400:
            try:
                e = r.json()["error"]
                error = f"{e['code']}: {e['message']}"
            except Exception:
                error = f"HTTP {r.status_code}"
            break
        j = r.json()
        return {"verdict": j["verdict"], "probability": j["probability"], "error": None}
    return {"verdict": None, "probability": None, "error": error}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("text")
    ap.add_argument("--base-url", default=BASE_URL)
    args = ap.parse_args()
    for i in range(0, 10):
        print(detect(args.text, args.base_url))
