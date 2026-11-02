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

The full threat model, including which section 2.7 risks apply and why the others do not, is in
the [README at the repository root](../README.md#threat-model). In short: the attacker wants AI
text judged human-written, or the service down, and can send anything straight to the API with
curl. That is why the two defences below are denial of service and unsafe file upload.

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

## Advanced security (2.8): detection evasion

**The attack.** An attacker swaps letters for look-alikes from other alphabets (a Cyrillic "а" for a
Latin "a") or hides invisible bidi characters between letters. A reader sees the same text, but the
model's style features change, so AI-written text is judged human. Our users are the people with
the strongest reason to do this: someone submitting AI text as their own.

**How we measured it** (`security/evasion/`, method and commands in its README). 500 AI texts from
the Assignment 2 test split that the live app flags as AI, and 500 human test texts, fixed in
`data/selected.csv`. Every attack at 5, 10, 20 and 40% of characters, each with 5 random seeds, sent
through `POST /api/v1/detect` like any client: 100,000 requests per run. Evasion rate = the share
of caught AI texts judged human once attacked; 95% intervals come from resampling texts 2,000 times.
Before and after use the same texts, seeds and scripts.

| Attack (peak strength) | Before | After |
|---|---|---|
| Cyrillic look-alikes (20%) | **62.8%** (59.3 to 66.2) | **0.0%** (0.0 to 0.0) |
| Greek look-alikes (10%) | **51.3%** (47.7 to 55.1) | **0.0%** |
| Armenian & Cherokee look-alikes (10%) | **47.4%** (43.8 to 51.2) | **0.0%** |
| Bidi control characters (40%) | **90.4%** (88.4 to 92.4) | **0.0%** |
| All mixed (40%) | **66.9%** (63.7 to 70.2) | **0.0%** |
| Zero-width, unusual spaces, fullwidth | 0.0%, undone by the existing NFKC cleaning | 0.0% |
| Paraphrase (word swaps) | 0.4% (0.0 to 1.0) | 0.4% |

Every strength and seed is in `security/evasion/results/comparison.csv` and
`evasion_before_after.png`. The zero-width, unusual-space and fullwidth attacks were already undone
by the existing cleaning before this defence, so their zero counts as existing hygiene, not as
this defence.

**The defence** (`app/ml/clean.py`, inside `normalise_text()`, which every request passes through):
remove every character that draws nothing (format and other default-ignorable characters, which
includes zero-width and bidi controls); turn every Unicode space into a normal space; map
look-alike letters back to Latin with a table generated from the Unicode confusables data
(`app/ml/confusables.py`, 275 letters from 24 scripts, built by `security/evasion/build_confusables.py`),
but only where they disguise English: inside a word that also has Latin letters, or a whole
look-alike word in text that is otherwise Latin. Genuine Russian or Greek words use letters with no
Latin twin, so they are left alone. When 3 or more characters were undone, the response's existing
`warnings` list says so; the API shape does not change. Tests: `tests/test_evasion_defence.py`.

**An obvious variation broke our first version.** The first table covered only Cyrillic and
Greek, the alphabets our attack tool used. We then attacked it with Armenian and Cherokee
look-alikes it had never seen: evasion stayed at 31 to 47%, exactly as without the defence
(`results/after_v1_summary.csv`). We widened the table to every script in the Unicode data and
measured again: 0.0%.

**What it costs** (`results/costs.json`):

| Cost | Measured |
|---|---|
| Genuine text changed | 40 of 17,592 test texts (0.23%), mostly a dropped emoji style marker; **0 verdicts changed** (target was 99.9% unchanged) |
| Warnings on genuine text | 0 of 17,592 test texts |
| Time | plain English skips the new steps: 0.058 ms vs 0.069 ms per text; a heavily attacked text takes 0.83 ms vs 0.24 ms; API median 62 ms vs 64 ms |
| Human texts flagged AI | 3.4% unchanged; under attack the worst case falls from 8.6% to 3.4% |
| Genuine text in other languages and scripts | 50 human-written Wikipedia leads (`collect_multilingual.py`): 30 in 27 other languages, 20 in English, 8 of which quote names in Cyrillic, Greek or Armenian. Warning shown on 4 (8%); text changed on 2 (4%); **0 verdicts changed**. Details below |

What the 4 warnings were: a Hebrew text whose right-to-left marks were removed (the old cleaning
kept them), Persian and Spanish texts whose zero-width characters the old cleaning already removed
(the defence now also warns about them), and the English article on the Greek alphabet, whose 24
genuine Greek letters were rewritten into Latin. The 7 other English texts quoting Cyrillic, Greek
or Armenian names were left untouched, as intended. So a reader of Persian or Hebrew can see a
"hidden characters" warning on genuine text; we accepted that because no verdict changed.

A rare genuine word made only of look-alike letters inside English text (a short Russian word
such as "сор") would be rewritten into Latin letters. We accepted that, because the 17,592-text
check found no case of it changing a verdict.

**What it does not stop.**

- **Paraphrasing.** Rewording keeps every character normal, so no character cleaning can catch it.
  Our simple word swaps did not fool the model, but a language-model paraphraser would be a far
  stronger attack.
- **Look-alikes outside the Unicode list,** such as accented letters, combining marks, or text sent
  as an image.
- **An attacker who uses the warning as feedback.** The warning tells them their trick was seen, so
  they can try another.

## Recording "before"

Both defences are shown failing without them and holding with them. The undefended version is
kept as a patch, `security/baseline/undefended.patch`, committed on the branch `demo/undefended`
so `main` never contains it; the 2.8 one is `security/evasion/no_defence.patch` on
`demo/no-evasion-defence`. Step-by-step commands for both are in the root README
("Test the attacks and defences yourself") and in `security/README.md`.

## Generative AI statement

Parts of this back end were guided with the help of a AI assistant (give us the idea of test, attack and protect), then reviewed, adapted and tested by the team. The
Assignment 2 model and the rest feature code are our own.
