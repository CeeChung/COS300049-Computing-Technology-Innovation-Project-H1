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

Measure it: `python security/dos/make_attack_files.py` then, with the server running,
`python security/dos/dos_probe.py`. A measured run: health stayed at ~2 ms median while a ~1.1 s
OCR job ran, and a 50-request flood was answered or shed with 503 with the server still up.

### Unsafe file upload (Intermediate)

Beyond the size limit: the filename, the declared type and the client's `Content-Type` are all
distrusted (`services/uploads.py`). Uploads are held in memory, never written under the user's
name. Filenames with path separators, `..`, drive letters, control or null characters are
refused (400); only allow-listed extensions are accepted (415); and the bytes must match the
type — magic numbers plus a Pillow `verify()` for images, a structure and zip-slip check for
.docx, a UTF-8 check for text (415).

Measure it: with the server running, `python security/upload/upload_attacks.py` sends the three
required attacks and eight variations; all are refused.

## Recording "before"

Both defences must be shown failing without them and holding with them. An undefended version
does not exist yet: build it on a separate branch (see the team plan), tag it `before-defences`,
record the attack scripts against it, then record them again on `main`.

## Generative AI statement

Parts of this back end were guided with the help of a AI assistant (give us the idea of test, attack and protect), then reviewed, adapted and tested by the team. The
Assignment 2 model and the rest feature code are our own.
