# measures the DoS defence: does the API stay responsive under load, and does it shed excess?
# run the server first, then: python security/dos/dos_probe.py --url http://localhost:8000
# tests only your own app on your own machine.

from __future__ import annotations

import argparse
import statistics
import threading
import time
from pathlib import Path

import httpx

FILES = Path(__file__).resolve().parent / "files"


def percentile(xs, p):
    xs = sorted(xs)
    if not xs:
        return 0.0
    k = (len(xs) - 1) * p / 100
    lo = int(k)
    return xs[lo] if lo + 1 >= len(xs) else xs[lo] + (k - lo) * (xs[lo + 1] - xs[lo])


def ping_health(url, stop, samples):
    with httpx.Client(timeout=10) as c:
        while not stop.is_set():
            t = time.perf_counter()
            try:
                c.get(f"{url}/api/v1/health")
                samples.append((time.perf_counter() - t) * 1000)
            except Exception:
                samples.append(float("nan"))
            time.sleep(0.1)


def expensive_request(url):
    # a real OCR job (scanned PDF at the 5-page cap) is the most costly legitimate request
    data = (FILES / "scanned_5_pages.pdf").read_bytes()
    with httpx.Client(timeout=30) as c:
        return c.post(f"{url}/api/v1/detect/file",
                      files={"file": ("scan.pdf", data, "application/pdf")})


def measure_responsiveness(url):
    # one expensive request runs while we keep pinging health; health should stay fast
    health = []
    stop = threading.Event()
    pinger = threading.Thread(target=ping_health, args=(url, stop, health))
    pinger.start()
    time.sleep(0.5)
    t = time.perf_counter()
    expensive_request(url)
    busy_ms = (time.perf_counter() - t) * 1000
    time.sleep(0.5)
    stop.set()
    pinger.join()
    ok = [x for x in health if x == x]
    print(f"\nResponsiveness (health pings while one {busy_ms:.0f} ms job ran)")
    print(f"  health pings     : {len(ok)}")
    print(f"  median latency   : {statistics.median(ok):.0f} ms")
    print(f"  95th percentile  : {percentile(ok, 95):.0f} ms")


def measure_flood(url, n):
    # fire n detect requests at once; with 2 workers + 4 queued, the rest must get 503, not hang
    text = {"text": "This is a normal paragraph of text used to load-test the detector. " * 6}
    results = []

    def one():
        with httpx.Client(timeout=30) as c:
            t = time.perf_counter()
            try:
                r = c.post(f"{url}/api/v1/detect", json=text)
                results.append((r.status_code, (time.perf_counter() - t) * 1000))
            except Exception:
                results.append((0, float("nan")))

    threads = [threading.Thread(target=one) for _ in range(n)]
    t0 = time.perf_counter()
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    wall = (time.perf_counter() - t0) * 1000
    codes = {}
    for code, _ in results:
        codes[code] = codes.get(code, 0) + 1
    print(f"\nFlood of {n} simultaneous requests (wall {wall:.0f} ms)")
    for code in sorted(codes):
        print(f"  {code or 'error':>5}: {codes[code]}")
    print(f"  server stayed up : {sum(c == 200 for c, _ in results) > 0}")
    return codes


def main():
    ap = argparse.ArgumentParser(description="Measure the DoS defence against your own running server.")
    ap.add_argument("--url", default="http://localhost:8000")
    ap.add_argument("--flood", type=int, default=50)
    args = ap.parse_args()
    measure_responsiveness(args.url)
    measure_flood(args.url, args.flood)


if __name__ == "__main__":
    main()
