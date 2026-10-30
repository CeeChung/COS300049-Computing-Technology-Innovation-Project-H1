// Everything about errors lives here so the rest of the app (and the tests)
// can use it without touching the network

export class ApiError extends Error {
  constructor({ code = "UNKNOWN", status = 0, message = "", fields = [], requestId = null, retryAfter = null } = {}) {
    super(message || code);
    this.name = "ApiError";
    this.code = code;             // "FILE_TOO_LARGE" etc. from the back end, or "TIMEOUT" / "NETWORK" made by us
    this.status = status;         // HTTP status, or 0 when there was no response
    this.fields = fields;         // [{ field, message }] for VALIDATION_ERROR
    this.requestId = requestId;   // quote this when reporting a server fault
    this.retryAfter = retryAfter; // seconds, from the Retry-After header (503 only)
  }
}

// Plain-language text for every error code in API.md, plus three of our own
const MESSAGES = {
  // 400
  INVALID_FILENAME: "Rename the file and try again.",
  MISSING_FILENAME: "Rename the file and try again.",
  // 413
  TEXT_TOO_LONG: "That text is too long. Shorten it and try again.",
  FILE_TOO_LARGE: "That file is too large. Choose a smaller file.",
  PAYLOAD_TOO_LARGE: "That request is too large. Try something smaller.",
  PDF_TOO_MANY_PAGES: "That PDF has too many pages. Try a shorter one.",
  PDF_PAGE_TOO_LARGE: "A page in that PDF is too large to read. Try a different file.",
  SCAN_TOO_MANY_PAGES: "That scanned document has too many pages to read. Try fewer pages.",
  IMAGE_TOO_LARGE: "That image is too large. Try a smaller one.",
  DOCX_TOO_LARGE: "That Word file is too large once opened. Try a shorter document.",
  DOCX_TOO_COMPRESSED: "That Word file is too large once unpacked. Try a smaller document.",
  // 415
  UNSUPPORTED_FILE_TYPE: "This file type isn't supported. Use .txt, .md, .html, .docx, .pdf, .png or .jpg.",
  CONTENT_TYPE_MISMATCH: "The file's contents don't match its extension, so it can't be read. Check you chose the right file.",
  UNSAFE_ARCHIVE: "That file can't be opened safely, so it was rejected.",
  NOT_UTF8: "That text file isn't in a readable format. Save it as UTF-8 and try again.",
  // 422
  VALIDATION_ERROR: "Please check your input and try again.",
  INVALID_JSON: "The request could not be read. Please try again.",
  EMPTY_FILE: "That file is empty.",
  UNREADABLE_FILE: "We couldn't read any text from that file. Try a different file.",
  // 404 / 405 / 500
  NOT_FOUND: "Something went wrong on our side.",
  METHOD_NOT_ALLOWED: "Something went wrong on our side.",
  INTERNAL_ERROR: "Something went wrong on our side.",
  // Made by the front end, not the server
  TIMEOUT: "The request took too long. Check your connection and try again.",
  NETWORK: "Can't reach the server. Check that it is running and try again.",
  BAD_RESPONSE: "The server sent a reply we couldn't read. Please try again.",
};

const SERVER_FAULT_CODES = new Set(["NOT_FOUND", "METHOD_NOT_ALLOWED", "INTERNAL_ERROR"]);
const GENERIC = "Something went wrong. Please try again.";

// Turns any ApiError into one sentence that is safe to show a person
export function getErrorMessage(error) {
  const { code, status, message, fields = [], requestId, retryAfter } = error ?? {};

  // 503: busy / timeout / restarted. Say when to retry if the server told us
  if (code === "SERVER_BUSY") {
    const wait = Number.isFinite(retryAfter)
      ? `${retryAfter} second${retryAfter === 1 ? "" : "s"}`
      : "a few seconds";
    return `The detector is busy. Please try again in ${wait}.`;
  }
  if (code === "PROCESSING_TIMEOUT") return "That took too long to process. Try shorter text or a smaller file.";
  if (code === "WORKER_RESTARTED") return "The detector restarted while checking your input. Please try again.";

  // 422 with field messages: show what the back end said about each field
  if (code === "VALIDATION_ERROR" && fields.length > 0) {
    return fields.map((f) => f.message).join(" ");
  }

  // Server faults: generic text plus the reference number to quote
  if (SERVER_FAULT_CODES.has(code)) {
    return requestId
      ? `${MESSAGES[code]} If it keeps happening, quote reference ${requestId}.`
      : MESSAGES[code];
  }

  if (MESSAGES[code]) return MESSAGES[code];

  // Unknown code: fall back on the status, then on the server's own (safe) message
  if (status === 503) return "The detector is busy. Please try again in a few seconds.";
  if (status >= 500) return GENERIC;
  return message || GENERIC;
}

// For showing a message beside the matching form field: { text: "Text must not be empty." }
export function getFieldErrors(error) {
  const out = {};
  for (const f of error?.fields ?? []) {
    if (f?.field && f?.message) out[f.field] = f.message;
  }
  return out;
}
