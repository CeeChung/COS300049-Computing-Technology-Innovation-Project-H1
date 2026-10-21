# Posts text to /api/v1/detect
# For testing:
# python backend/security/evasion/detect_client.py "some text" --base-url http://localhost:8000

import argparse
import time

import requests

BASE_URL = "http://localhost:8000"
_session = requests.Session()

def detect(text, base_url=BASE_URL, retries=3, timeout=60):
    url = base_url.rstrip("/") + "/api/v1/detect"
    error = None
    for attempt in range(retries):
        try:
            r = _session.post(url, json={"text": text}, timeout=timeout)
            if r.status_code in (429, 500, 502, 503, 504):
                error = f"HTTP {r.status_code}"
                time.sleep(2 ** attempt)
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
        except requests.RequestException as e:
            error = repr(e)
            time.sleep(2 ** attempt)
    return {"verdict": None, "probability": None, "error": error}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("text")
    ap.add_argument("--base-url", default=BASE_URL)
    args = ap.parse_args()
    for i in range(0, 10):
        print(detect(args.text, args.base_url))
