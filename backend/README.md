# AI-Generated Text Detector — Back End

FastAPI service for Assignment 3. It wraps the Assignment 2
detector: a POST sends text or a file, the back end runs it through the model and returns the
verdict, a confidence range and a score for every sentence as JSON.

## Run it

Needs Python 3.12 and the Tesseract OCR program (`sudo apt install tesseract-ocr`, or the
Windows installer; images and scanned PDFs use it).

```bash
cd backend
python -m venv venv
venv\Scripts\activate            # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
python -m nltk.downloader cmudict
copy .env.example .env           # macOS/Linux: cp .env.example .env
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs for the interactive API, with an example request and response
on every endpoint. The server refuses to start if a model file does not match the SHA-256 in
`.env`, so keep `.env.example` in step when a model is retrained.

Run the tests with `pytest`.

## Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/v1/detect` | Score pasted text (JSON body). |
| POST | `/api/v1/detect/file` | Score an uploaded .txt .md .html .docx .pdf .png .jpg. |
| GET | `/api/v1/model` | Model card: version, test metrics, per-class feature averages, limits. |
| GET | `/api/v1/health` | Liveness and current queue depth; stays fast under load. |

Every error, including unexpected ones, returns the same shape and never a stack trace:

```json
{"error": {"code": "FILE_TOO_LARGE", "message": "Files must be 2 MB or smaller.", "request_id": "7f3c…"}}
```

## Layout

```
app/
  main.py          app factory, lifespan model loading, middleware wiring
  config.py        settings from environment variables
  schemas.py       Pydantic request and response models
  errors.py        the one JSON error format and its handlers
  middleware.py    request id, body-size limit, security headers, catch-all
  routes/          detect.py (text + file), meta.py (model + health)
  services/        predictor.py (runs in a worker), worker_pool.py, uploads.py, integrity.py
  ml/              Assignment 2 code: clean, features, phrases, scoring, input_adapters, limits
models/            final_model.joblib, sentence_model.joblib, phrase_lexicon.json, model_card.json
security/          attack scripts and measurements for the two defences
tests/             pytest suite
```

## Security hygiene (Section 2.3)

- **No input rendered as HTML.** The API returns JSON only; sentence highlighting is the front
  end's job, built from the scores, never from server-built markup.
- **Size limits on the back end.** Text is capped at 20,000 characters by Pydantic; uploads are
  counted while streaming and refused past 2 MB; the JSON body itself is capped in middleware.
- **CORS to our origin only.** `FRONTEND_ORIGIN` from `.env`, never `*`.
- **No secrets in the repo.** `.env` is git-ignored; only `.env.example` is committed.

## Threat model

**Who** — someone who wants AI text judged human-written, and anyone who wants the service down.
**What they want** — a "human" verdict on AI text, or the detector slow or unavailable.
**What they can do** — skip the React form and send requests straight to the API with curl, as
large and as often as they like; they choose every byte of the text or file.

The back end parses PDFs, Word files and images and runs OCR, so one crafted file can cost far
more than it costs to send: **denial of service** applies. We accept seven file types from
anyone: **unsafe file upload** applies. SQL injection and broken access control do not (no
database, no accounts); SSRF does not (the back end never fetches a URL); command injection does
not (no route builds a shell command; Tesseract is called with a fixed argument list).

## The two defences

### Denial of service (Advanced)

1. **Cost caps before the work** (`ml/limits.py`, `ml/input_adapters.py`): PDF page count read
   from the cross-reference table (≤ 20; scans OCR'd ≤ 5), image dimensions checked from the
   header before any pixel is decoded (≤ 12 MP), .docx uncompressed size and ratio checked from
   the zip directory, extracted text capped at 20,000 characters.
2. **Slow work off the event loop** (`services/worker_pool.py`): scoring runs in a pool of 2
   worker processes with a 10-second hard timeout; a stuck job is killed and its worker replaced.
   `/health` never touches the pool.
3. **Admission control**: a non-blocking semaphore allows 2 running + 4 queued jobs; the rest get
   503 with `Retry-After` at once instead of piling up.

Measured before and after (see `security/README.md`, results in `security/dos/results/`):

Measured on our Windows test laptop, 3 rounds each, raw output in `security/dos/results/`:

| 3 rounds each | before (no defence) | after |
|---|---|---|
| `/health` while a 5-page scan is OCR'd | stuck 1.3 to 2.1 s in every round (whole server blocked) | p95 3.2 ms, max 3.6 ms over 39 pings |
| 30-page scanned PDF | accepted, 8.1 s of OCR | 413 in 9 ms |
| 60-page PDF, 16 MP image | accepted | 413 in 12 ms and 8 ms |
| 50 simultaneous checks × 3 | all 150 queued on the event loop | 80 answered, 70 refused with 503 and `Retry-After` at once |

Obvious variations covered: a scan just under the page cap is still bounded by the 10 s job
timeout; a page with a huge declared size is rendered at a reduced scale or refused; a regular
expression that backtracks on crafted text would run in a worker and be killed by the same timeout.

**What it costs.** Genuine documents over the caps (a 25-page PDF, a 6-page scan, a 16 MP photo)
are refused, and the user must split or shrink them. Under load, honest users can get a 503 and
must retry, which is the price of never freezing. Two worker processes each hold their own copy
of the models, so peak memory rose from 718 MB to 1,114 MB on our test laptop, and each job pays a little for being sent to
another process. The 10 s timeout means a slow machine may refuse a dense scan that is within
the page cap; we chose a fixed bound over an unbounded wait.

### Unsafe file upload (Intermediate)

Beyond the size limit: the filename, the declared type and the client's `Content-Type` are all
distrusted (`services/uploads.py`). Uploads are held in memory, never written under the user's
name. Filenames with path separators, `..`, drive letters, control or null characters are
refused (400); only allow-listed extensions are accepted (415); and the bytes must match the
type — magic numbers plus a Pillow `verify()` for images, a structure and zip-slip check for
.docx, a UTF-8 check for text (415).

Measured before and after on our Windows test laptop (results in `security/upload/results/`,
raw curl output from `security/curl_demo.ps1`): the undefended version let 10 of 11 attacks
through. Both `../escaped_upload.txt` and `..\escaped_upload_win.txt` wrote a marker file outside
`uploads/` (Windows treats `\` as a folder separator too), and nine files, including executables
named `.pdf` and `.txt`, were stored under the names we chose. With the defence all 11 are refused
before anything touches the disk, and a normal text file is still accepted.

**What it costs.** Users cannot upload legacy `.doc`, `.rtf`, `.odt` or `.heic` files and must
convert them first. A file with an odd but harmless name, such as one ending in a dot, is refused
rather than renamed. Holding the upload in memory caps it at 2 MB per request, and checking the
bytes adds a few milliseconds before scoring starts.

## Recording "before"

Both defences are shown failing without them and holding with them. The undefended version is
kept as a patch, `security/baseline/undefended.patch`, applied on a separate `before-defences`
branch so `main` never contains it. Step-by-step commands are in `security/README.md`.

## Generative AI statement

Parts of this back end were guided with the help of a AI assistant (give us the idea of test, attack and protect), then reviewed, adapted and tested by the team. The
Assignment 2 model and the rest feature code are our own.
