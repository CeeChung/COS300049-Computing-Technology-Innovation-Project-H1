# Security evidence: before and after

Proof for Section 2.7: each attack works on the undefended version and fails on ours.
The 2.8 detection-evasion work (threat model, attacks, defence, measurements) is in
`evasion/README.md`.
Run everything on your own machine against your own server only.

## What's in here

| Path | What it does |
|---|---|
| `baseline/undefended.patch` | turns the app back into the undefended version (no caps, no worker pool or queue, uploads saved under the user's filename with no checks) |
| `dos/make_attack_files.py` | makes the oversized test files in `dos/files/` (not committed) |
| `dos/dos_probe.py` | heavy-upload responsiveness, flood and oversized-file tests, each repeated 3 times (`--rounds`), writes `dos/results/<label>_*` |
| `dos/plot_results.py` | draws `dos/results/dos_before_after.png` from both runs |
| `upload/upload_attacks.py` | 3 required upload attacks plus 8 variations, writes `upload/results/<label>_*` |
| `curl_demo.ps1` | the same attacks sent with real `curl` commands, printing raw HTTP status lines and headers, for the video |

The undefended version keeps the hygiene layer (2 MB body limit, 20,000 character text limit,
CORS), so the oversized-file upload is refused in both runs. That is expected: it is Section 2.3,
not the 2.7 defence being measured.

## Commands (PowerShell, from the repo root)

Commit or stash your own work first, the patch goes on its own branch.

### 1. Before

```powershell
git switch -c before-defences
git apply --ignore-whitespace backend/security/baseline/undefended.patch
git commit -am "undefended baseline for security evidence"
git tag before-defences

cd backend
python security/dos/make_attack_files.py
uvicorn app.main:app --port 8000
```

Note the number in `Started server process [12345]`. Do not use `--reload`, it starts a second
process and the memory reading would be wrong. In a second terminal, from `backend`:

```powershell
python security/dos/dos_probe.py --label before --server-pid 12345
python security/upload/upload_attacks.py --label before
powershell -ExecutionPolicy Bypass -File security/curl_demo.ps1
```

Stop the server (Ctrl+C) and delete the files the undefended version saved:

```powershell
Remove-Item -Recurse -Force uploads
```

### 2. After

```powershell
cd ..
git switch main
cd backend
uvicorn app.main:app --port 8000
```

Second terminal, with the new pid:

```powershell
python security/dos/dos_probe.py --label after --server-pid 12345
python security/upload/upload_attacks.py --label after
powershell -ExecutionPolicy Bypass -File security/curl_demo.ps1
python security/dos/plot_results.py
```

The result files are untracked when you switch branches, so they come with you to `main`.
Commit `backend/security/dos/results` and `backend/security/upload/results` there.

## What to expect

From our Windows test laptop, 3 rounds each (a slower machine shows bigger "before" delays):

| Test | Before | After |
|---|---|---|
| `/health` while a 5-page scan is OCR'd | one ping per round stuck 1.3 to 2.1 s | 39 pings, p95 3.2 ms, max 3.6 ms |
| 30-page scanned PDF | 200 after 8.1 s of OCR | 413 in 9 ms |
| 60-page PDF / 16 MP image | 200 | 413 |
| 50 simultaneous checks, 3 rounds | 150 × 200, all waiting in line | 80 × 200, 70 × 503 with `Retry-After: 5` |
| upload attacks blocked | 1 of 11, two marker files escaped the folder | 11 of 11, nothing written to disk |

The result CSVs are kept in Git by exceptions in the top-level `.gitignore`, which otherwise
ignores every `*.csv` from Assignment 2.

## Recording the video

The tutor asked for real execution, not charts alone, so record in this order for each defence:

1. `curl_demo.ps1` on the `before-defences` branch: raw `HTTP/1.1 200 OK` for the crafted
   filename, `YES: escaped_upload.txt was written next to the app`, health checks taking
   seconds while the scan runs.
2. The same script on `main`: `400 INVALID_FILENAME`, `415 CONTENT_TYPE_MISMATCH`, health
   checks in milliseconds, `503 retry-after=5` during the flood.
3. Briefly show the code that stops it (`services/uploads.py`, `services/worker_pool.py`,
   `ml/input_adapters.py`).
4. Finish on `dos_before_after.png` and the two upload CSVs as the repeated measurement.

The script deletes the marker file straight after the test.

## If the patch does not apply

`git apply --ignore-whitespace --check backend/security/baseline/undefended.patch` shows which file
differs. The patch only touches `app/main.py`, `app/ml/limits.py` and `app/routes/detect.py`; if
one of those changed on `main`, ask Ted to regenerate the patch.
