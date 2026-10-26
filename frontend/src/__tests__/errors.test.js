import { describe, expect, it } from "vitest";
import { ApiError, getErrorMessage, getFieldErrors } from "../errors";

// Every code listed in API.md must give a non-empty message with no raw code in it
const ALL_CODES = [
  "INVALID_FILENAME", "MISSING_FILENAME",
  "TEXT_TOO_LONG", "FILE_TOO_LARGE", "PAYLOAD_TOO_LARGE", "PDF_TOO_MANY_PAGES", "SCAN_TOO_MANY_PAGES",
  "IMAGE_TOO_LARGE", "DOCX_TOO_LARGE", "DOCX_TOO_COMPRESSED",
  "UNSUPPORTED_FILE_TYPE", "CONTENT_TYPE_MISMATCH", "UNSAFE_ARCHIVE", "NOT_UTF8",
  "VALIDATION_ERROR", "INVALID_JSON", "EMPTY_FILE", "UNREADABLE_FILE",
  "SERVER_BUSY", "PROCESSING_TIMEOUT", "WORKER_RESTARTED",
  "NOT_FOUND", "METHOD_NOT_ALLOWED", "INTERNAL_ERROR",
  "TIMEOUT", "NETWORK", "BAD_RESPONSE",
];

describe("getErrorMessage", () => {
  it.each(ALL_CODES)("gives a plain sentence for %s", (code) => {
    const msg = getErrorMessage(new ApiError({ code }));
    expect(msg.length).toBeGreaterThan(5);
    expect(msg).not.toContain(code);
    expect(msg).not.toMatch(/undefined|null/);
  });

  it("uses Retry-After for SERVER_BUSY", () => {
    expect(getErrorMessage(new ApiError({ code: "SERVER_BUSY", retryAfter: 7 }))).toContain("7 seconds");
    expect(getErrorMessage(new ApiError({ code: "SERVER_BUSY", retryAfter: 1 }))).toContain("1 second.");
    expect(getErrorMessage(new ApiError({ code: "SERVER_BUSY" }))).toContain("a few seconds");
  });

  it("shows the field messages for VALIDATION_ERROR", () => {
    const e = new ApiError({ code: "VALIDATION_ERROR", fields: [{ field: "text", message: "Text must not be empty." }] });
    expect(getErrorMessage(e)).toBe("Text must not be empty.");
  });

  it("quotes the request id for server faults only", () => {
    expect(getErrorMessage(new ApiError({ code: "INTERNAL_ERROR", requestId: "abc123" }))).toContain("abc123");
    expect(getErrorMessage(new ApiError({ code: "FILE_TOO_LARGE", requestId: "abc123" }))).not.toContain("abc123");
  });

  it("falls back safely for an unknown code", () => {
    expect(getErrorMessage(new ApiError({ code: "SOMETHING_NEW", status: 500 }))).toMatch(/went wrong/);
    expect(getErrorMessage(new ApiError({ code: "SOMETHING_NEW", status: 503 }))).toMatch(/busy/);
    expect(getErrorMessage(new ApiError({ code: "SOMETHING_NEW", status: 400, message: "Server says hi" }))).toBe("Server says hi");
    expect(getErrorMessage(undefined)).toMatch(/went wrong/);
  });
});

describe("getFieldErrors", () => {
  it("maps field name to message", () => {
    const e = new ApiError({ code: "VALIDATION_ERROR", fields: [{ field: "text", message: "Too short." }] });
    expect(getFieldErrors(e)).toEqual({ text: "Too short." });
    expect(getFieldErrors(new ApiError({ code: "NETWORK" }))).toEqual({});
  });
});
