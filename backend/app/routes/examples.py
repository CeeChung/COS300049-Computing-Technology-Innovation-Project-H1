# example payloads shown on /docs

AI_TEXT = ("Artificial intelligence has transformed the way organisations approach decision-making. "
           "By analysing large volumes of data, it enables more accurate predictions and more efficient "
           "processes. However, it is important to ensure that these systems are used responsibly.")

DETECT_REQUEST = {
    "essay": {"summary": "A short AI-style paragraph", "value": {"text": AI_TEXT}},
    "blank": {"summary": "Only spaces (rejected with 422)", "value": {"text": "   "}},
}

DETECT_RESPONSE = {
    "verdict": "ai", "probability": 0.91, "ci_low": 0.84, "ci_high": 0.96,
    "n_words": 41, "n_sentences": 3,
    "sentences": [
        {"index": 0, "start": 0, "end": 87, "probability": 0.88,
         "text": "Artificial intelligence has transformed the way organisations approach decision-making."},
        {"index": 1, "start": 88, "end": 192, "probability": 0.93,
         "text": "By analysing large volumes of data, it enables more accurate predictions and more efficient processes."},
        {"index": 2, "start": 193, "end": 268, "probability": 0.95,
         "text": "However, it is important to ensure that these systems are used responsibly."},
    ],
    "features": {"ttr": 0.83, "sent_len_cv": 0.21, "ai_phrase_rate": 7.3, "human_phrase_rate": 0.0},
    "input": {"source": "paste", "steps": ["pasted text", "normalise + mask"]},
    "warnings": [],
    "scored_text": AI_TEXT,
    "model_version": "0626b01c0294",
}


def err(code: str, message: str, fields: list | None = None) -> dict:
    body = {"code": code, "message": message, "request_id": "3f9c2a7b1d04"}
    if fields:
        body["fields"] = fields
    return {"error": body}


def responses(*codes: int) -> dict:
    catalogue = {
        400: ("Bad filename", err("INVALID_FILENAME", "The filename contains characters or path parts that are not allowed.")),
        413: ("Too large or too costly to process", err("FILE_TOO_LARGE", "Files must be 2 MB or smaller.")),
        415: ("File type not allowed or contents do not match", err("CONTENT_TYPE_MISMATCH", "The file's contents do not match its extension.")),
        422: ("Invalid request", err("VALIDATION_ERROR", "The request is not valid. Check the listed fields.",
                                     [{"field": "text", "message": "Value error, Text must contain at least one non-space character."}])),
        500: ("Unexpected server error", err("INTERNAL_ERROR", "Something went wrong on our side. Please try again.")),
        503: ("Busy, timed out or still starting", err("SERVER_BUSY", "The detector is busy. Please try again in a few seconds.")),
    }
    from ..schemas import ErrorResponse
    return {c: {"model": ErrorResponse, "description": catalogue[c][0],
                "content": {"application/json": {"example": catalogue[c][1]}}} for c in codes}
