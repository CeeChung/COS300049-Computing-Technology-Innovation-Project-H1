# measures the DoS defence against your own running server, once "before" and once "after"
# usage (server already running, from the backend folder):
#   python security/dos/dos_probe.py --label before --server-pid 12345
#   python security/dos/dos_probe.py --label after --server-pid 12345
# each test is repeated --rounds times (default 3) so one lucky or unlucky run does not decide the result
# the server pid is the number uvicorn prints in "Started server process [12345]"
# only ever point this at your own app on your own machine

from __future__ import annotations

import argparse
import csv
import json
import statistics
import threading
import time
from pathlib import Path

import httpx

HERE = Path(__file__).resolve().parent
FILES = HERE / "files"
RESULTS = HERE / "results"
NORMAL_TEXT = ("This is a normal paragraph used to check the detector still answers other users "
               "while one heavy request is running. It is long enough to be scored properly. ") * 3


def percentile(values, p):
    values = sorted(v for v in values if v is not None)
    if not values:
        return None
    k = (len(values) - 1) * p / 100
    lo = int(k)
    hi = min(lo + 1, len(values) - 1)
    return values[lo] + (k - lo) * (values[hi] - values[lo])


class MemorySampler:
    # peak memory of the server and its worker processes, sampled every 100 ms
    def __init__(self, pid):
        self.pid, self.peak_mb, self._stop = pid, 0.0, threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def _run(self):
        import psutil
        try:
            root = psutil.Process(self.pid)
        except psutil.NoSuchProcess:
            print(f"warning: no process with pid {self.pid}, memory not measured")
            return
        while not self._stop.is_set():
            try:
                procs = [root] + root.children(recursive=True)
                rss = sum(p.memory_info().rss for p in procs if p.is_running())
                self.peak_mb = max(self.peak_mb, rss / 1e6)
            except psutil.Error:
                pass
            time.sleep(0.1)

    def __enter__(self):
        if self.pid:
            self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()


def timed(client, method, url, **kwargs):
    # returns (status, milliseconds); status 0 means the request timed out or the connection failed
    start = time.perf_counter()
    try:
        status = client.request(method, url, **kwargs).status_code
    except httpx.HTTPError:
        status = 0
    return status, (time.perf_counter() - start) * 1000


def responsiveness(base, heavy_file, rows, rounds):
    # heavy uploads run one after another while health is pinged every 100 ms and a normal check is sent every second
    stop, t0 = threading.Event(), time.perf_counter()

    def record(kind, started, status, ms, rnd=""):
        # t_s is when the request was sent, so a ping stuck behind the heavy upload shows where it began
        rows.append({"t_s": round(started - t0, 3), "kind": kind, "round": rnd, "status": status, "ms": round(ms, 1)})

    def ping_health():
        with httpx.Client(timeout=30) as c:
            while not stop.is_set():
                record("health", time.perf_counter(), *timed(c, "GET", f"{base}/health"))
                time.sleep(0.1)

    def normal_checks():
        with httpx.Client(timeout=60) as c:
            while not stop.is_set():
                record("normal_detect", time.perf_counter(), *timed(c, "POST", f"{base}/detect", json={"text": NORMAL_TEXT}))
                time.sleep(1.0)

    side = [threading.Thread(target=ping_health), threading.Thread(target=normal_checks)]
    for t in side:
        t.start()
    time.sleep(2.0)  # a quiet baseline before the heavy request starts

    heavy = []
    data = heavy_file.read_bytes()
    with httpx.Client(timeout=300) as c:
        for rnd in range(1, rounds + 1):
            record("heavy_start", time.perf_counter(), 0, 0, rnd)
            status, ms = timed(c, "POST", f"{base}/detect/file",
                               files={"file": (heavy_file.name, data, "application/octet-stream")})
            record("heavy_done", time.perf_counter(), status, ms, rnd)
            heavy.append({"round": rnd, "status": status, "ms": round(ms)})
            time.sleep(2.0)  # quiet gap so each round starts from an idle server

    stop.set()
    for t in side:
        t.join()
    return heavy


def flood(base, n):
    # n checks fired at the same moment; a defended server answers some and refuses the rest with 503
    time.sleep(3.0)  # let any earlier work drain first
    results, barrier = [], threading.Barrier(n)

    def one():
        with httpx.Client(timeout=120) as c:
            barrier.wait()
            results.append(timed(c, "POST", f"{base}/detect", json={"text": NORMAL_TEXT}))

    threads = [threading.Thread(target=one) for _ in range(n)]
    start = time.perf_counter()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return results, (time.perf_counter() - start) * 1000


def attack_files(base):
    # each oversized input from make_attack_files.py: refused fast when defended, slow when not
    rows = []
    with httpx.Client(timeout=300) as c:
        for f in sorted(FILES.glob("*")):
            if f.name.startswith("scanned_5"):
                continue  # that one is the allowed heavy request, not an attack
            status, ms = timed(c, "POST", f"{base}/detect/file",
                               files={"file": (f.name, f.read_bytes(), "application/octet-stream")})
            rows.append({"file": f.name, "status": status, "ms": round(ms, 1)})
    return rows


def stats(values):
    # median, p95 and max of response times in ms
    if not values:
        return {"pings": 0, "median": None, "p95": None, "max": None}
    return {"pings": len(values), "median": round(statistics.median(values), 1),
            "p95": round(percentile(values, 95), 1), "max": round(max(values), 1)}


def count_statuses(results):
    counts = {}
    for status, _ in results:
        counts[str(status)] = counts.get(str(status), 0) + 1
    return counts


def save_csv(path, rows):
    if rows:
        with open(path, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)


def main():
    ap = argparse.ArgumentParser(description="Measure the DoS defence on your own running server.")
    ap.add_argument("--label", required=True, choices=["before", "after"])
    ap.add_argument("--url", default="http://127.0.0.1:8000")  # not localhost, windows tries IPv6 first and adds 200 ms to every request
    ap.add_argument("--server-pid", type=int, default=None, help="uvicorn's pid, to measure peak memory")
    ap.add_argument("--heavy", default="scanned_5_pages.pdf", help="file in security/dos/files used as the heavy request")
    ap.add_argument("--flood", type=int, default=50)
    ap.add_argument("--rounds", type=int, default=3, help="repeat the heavy upload and the flood this many times")
    args = ap.parse_args()

    if not FILES.exists():
        raise SystemExit("run python security/dos/make_attack_files.py first")
    base = f"{args.url.rstrip('/')}/api/v1"
    RESULTS.mkdir(exist_ok=True)

    with MemorySampler(args.server_pid) as mem:
        print(f"1/3 responsiveness during {args.rounds} heavy uploads ...")
        timeline = []
        heavy = responsiveness(base, FILES / args.heavy, timeline, args.rounds)

        flood_rows, flood_rounds = [], []
        for rnd in range(1, args.rounds + 1):
            print(f"2/3 flood round {rnd}/{args.rounds}: {args.flood} simultaneous checks ...")
            results, wall = flood(base, args.flood)
            flood_rows += [{"round": rnd, "status": s, "ms": round(ms, 1)} for s, ms in results]
            flood_rounds.append({"round": rnd, "wall_ms": round(wall), "status_counts": count_statuses(results)})

        print("3/3 oversized attack files ...")
        files_rows = attack_files(base)

    # health pings whose time in flight overlapped a heavy request show whether other users were blocked
    per_round, during_all = [], []
    for h in heavy:
        t_start = next(r["t_s"] for r in timeline if r["kind"] == "heavy_start" and r["round"] == h["round"])
        t_end = next(r["t_s"] for r in timeline if r["kind"] == "heavy_done" and r["round"] == h["round"])
        during = [r["ms"] for r in timeline if r["kind"] == "health" and r["status"]
                  and r["t_s"] <= t_end and r["t_s"] + r["ms"] / 1000 >= t_start]
        during_all += during
        per_round.append({**h, **stats(during)})

    summary = {
        "label": args.label,
        "rounds": args.rounds,
        "heavy_file": args.heavy,
        "health_during_heavy_ms": {**stats(during_all), "per_round": per_round},
        "flood": {"requests_per_round": args.flood,
                  "status_counts": count_statuses([(r["status"], 0) for r in flood_rows]),
                  "server_still_up": any(r["status"] == 200 for r in flood_rows),
                  "per_round": flood_rounds},
        "attack_files": files_rows,
        "peak_server_memory_mb": round(mem.peak_mb) if args.server_pid else None,
    }

    save_csv(RESULTS / f"{args.label}_timeline.csv", timeline)
    save_csv(RESULTS / f"{args.label}_flood.csv", flood_rows)
    save_csv(RESULTS / f"{args.label}_attack_files.csv", files_rows)
    (RESULTS / f"{args.label}_summary.json").write_text(json.dumps(summary, indent=2))

    print(json.dumps(summary, indent=2))
    print(f"\nsaved to {RESULTS}")


if __name__ == "__main__":
    main()
