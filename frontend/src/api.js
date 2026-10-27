// API client: every call to the back end goes through request(), which adds a timeout
// and turns any failure into an ApiError with a code the UI can explain.
import { ApiError } from "./errors";
import * as mock from "./mocks/mockApi";

export const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000/api/v1";
export const USE_MOCK = import.meta.env.VITE_USE_MOCK === "true";

const TEXT_TIMEOUT_MS = 15_000;
const FILE_TIMEOUT_MS = 60_000; // images and scanned PDFs go through OCR, which is slow

// Turn a non-2xx response into an ApiError, using the back end's error shape
function errorFromResponse(res, data) {
  const e = data?.error ?? {};
  const retry = Number.parseInt(res.headers.get("Retry-After"), 10);
  return new ApiError({
    code: e.code ?? `HTTP_${res.status}`,
    status: res.status,
    message: e.message ?? "",
    fields: Array.isArray(e.fields) ? e.fields : [],
    requestId: e.request_id ?? null,
    retryAfter: Number.isNaN(retry) ? null : retry,
  });
}

// The one function every call goes through.
async function request(path, { method = "GET", json, formData, timeoutMs = TEXT_TIMEOUT_MS } = {}) {
  // AbortController lets us cancel a fetch that is taking too long.
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  const init = { method, signal: controller.signal, headers: { Accept: "application/json" } };
  if (json !== undefined) {
    init.headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(json);
  } else if (formData) {
    init.body = formData; // do not set Content-Type: the browser adds the multipart boundary itself
  }

  try {
    const res = await fetch(`${API_URL}${path}`, init);
    const data = await res.json().catch(() => null); // null when the body is not JSON
    if (controller.signal.aborted) throw new ApiError({ code: "TIMEOUT" });
    if (!res.ok) throw errorFromResponse(res, data);
    if (data === null) throw new ApiError({ code: "BAD_RESPONSE", status: res.status });
    return data;
  } catch (err) {
    if (err instanceof ApiError) throw err;
    if (err?.name === "AbortError") throw new ApiError({ code: "TIMEOUT" });
    throw new ApiError({ code: "NETWORK" }); // fetch itself failed: server down, CORS blocked, offline
  } finally {
    clearTimeout(timer);
  }
}

// The four calls the app uses

export function detectText(text, { timeoutMs = TEXT_TIMEOUT_MS } = {}) {
  if (USE_MOCK) return mock.detectText(text);
  return request("/detect", { method: "POST", json: { text }, timeoutMs });
}

export function detectFile(file, { timeoutMs = FILE_TIMEOUT_MS } = {}) {
  if (USE_MOCK) return mock.detectFile(file);
  const formData = new FormData();
  formData.append("file", file); // the field must be named "file"
  return request("/detect/file", { method: "POST", formData, timeoutMs });
}

export function getModelInfo() {
  if (USE_MOCK) return mock.getModelInfo();
  return request("/model");
}

export function getHealth() {
  if (USE_MOCK) return mock.getHealth();
  return request("/health");
}
