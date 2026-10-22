# Back end API for the front end

Base URL: `http://localhost:8000/api/v1`

The back end only accepts browser requests from `http://localhost:5173` (Vite's default), so run the
front end on that port, or change `FRONTEND_ORIGIN` in `backend/.env` to match. Live docs with
examples: `http://localhost:8000/docs`.

## 1. Check pasted text: `POST /detect`

```json
{ "text": "string, 1-20,000 characters" }
```

## 2. Check a file: `POST /detect/file`

Multipart form data with one field named `file`. Accepted: .txt, .md, .html, .docx, .pdf, .png, .jpg,
up to 2 MB. Images and scanned PDFs are slower because they go through OCR.

## Both return the same result

```json
{
  "verdict": "ai",                  // "ai" | "human" | "uncertain"
  "probability": 0.91,              // headline P(AI), show as %
  "ci_low": 0.84,                   // 95% range bar
  "ci_high": 0.96,
  "n_words": 41,
  "n_sentences": 3,
  "sentences": [
    { "index": 0, "start": 0, "end": 87, "text": "...", "probability": 0.88 }
  ],
  "features": { "ttr": 0.83 },      // 20 style features
  "input": { "source": "paste", "steps": ["pasted text", "normalise + mask"] },
  "warnings": ["fewer than 25 words: score is unreliable"],
  "scored_text": "the cleaned text that was scored",
  "model_version": "0626b01c0294"
}
```

- Sentence `start`/`end` offsets point into `scored_text`, not the user's original input. Build the
  highlighted text from `scored_text` as React `<span>`s. Never use `dangerouslySetInnerHTML`
  (security hygiene rule).
- `sentences` feeds the sentence-score chart. Keep each result in React state for the
  session-comparison chart.
- Show every item in `warnings` under the result.

## What each UI element reads

| UI element | Field |
| --- | --- |
| Verdict (AI / Human / Uncertain) | `verdict` |
| "91% likely AI" | `probability` |
| Confidence range bar | `ci_low`, `ci_high` |
| Highlighted sentences | `sentences` + `scored_text` |
| Sentence score chart | `sentences[].probability` |
| Warnings under the result | `warnings` |
| "Read with OCR" / "PDF to text" | `input.steps` |

## 3. Model info: `GET /model`

Test metrics, and for each feature its `human_mean` and `ai_mean` (chart reference lines or the About
page). Also `limits` and `accepted_file_types`: build front-end validation from these instead of
hard-coding numbers.

## 4. Health: `GET /health`

`{ "status": "ok", "model_loaded": true, "jobs_in_progress": 0, "capacity": 6 }`

## Errors

Every error has the same shape:

```json
{ "error": { "code": "FILE_TOO_LARGE", "message": "Files must be 2 MB or smaller.", "request_id": "3f9c2a7b1d04", "fields": [] } }
```

`message` is safe to show to the user as-is. Use `code` for custom behaviour:

| Status | Codes | What to show |
| --- | --- | --- |
| 400 | `INVALID_FILENAME`, `MISSING_FILENAME` | "Rename the file and try again" |
| 413 | `TEXT_TOO_LONG`, `FILE_TOO_LARGE`, `PAYLOAD_TOO_LARGE`, `PDF_TOO_MANY_PAGES`, `SCAN_TOO_MANY_PAGES`, `IMAGE_TOO_LARGE`, `DOCX_TOO_LARGE`, `DOCX_TOO_COMPRESSED` | "Too large", using `message` |
| 415 | `UNSUPPORTED_FILE_TYPE`, `CONTENT_TYPE_MISMATCH`, `UNSAFE_ARCHIVE`, `NOT_UTF8` | "This file type isn't supported" |
| 422 | `VALIDATION_ERROR` (see `fields[].field` / `message`), `INVALID_JSON`, `EMPTY_FILE`, `UNREADABLE_FILE` | Show the message beside the field |
| 503 | `SERVER_BUSY`, `PROCESSING_TIMEOUT`, `WORKER_RESTARTED` | "Busy, try again in a few seconds" (`Retry-After` header gives the seconds) |
| 404 / 405 / 500 | `NOT_FOUND`, `METHOD_NOT_ALLOWED`, `INTERNAL_ERROR` | Generic error, with `request_id` to quote |

## Running the back end locally

See `backend/README.md`. In short: Python 3.12 venv, `pip install -r requirements.txt`,
`copy .env.example .env`, then `uvicorn app.main:app`.
