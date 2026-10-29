import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

// Reload api.js fresh each time so we can change the environment variables
async function loadApi(env = {}) {
  vi.resetModules();
  vi.unstubAllEnvs();
  // Always set these two ourselves, so the tests never depend on our own .env file
  const defaults = { VITE_USE_MOCK: "false", VITE_API_URL: "http://localhost:8000/api/v1" };
  for (const [k, v] of Object.entries({ ...defaults, ...env })) vi.stubEnv(k, v);
  return import("../api");
}

const jsonResponse = (body, status = 200, headers = {}) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json", ...headers } });

afterEach(() => { vi.unstubAllGlobals(); vi.unstubAllEnvs(); });

describe("real API calls", () => {
  let fetchMock;
  beforeEach(() => { fetchMock = vi.fn(); vi.stubGlobal("fetch", fetchMock); });

  it("POSTs pasted text as JSON to /detect", async () => {
    const { detectText } = await loadApi({ VITE_API_URL: "http://api.test/api/v1" });
    fetchMock.mockResolvedValue(jsonResponse({ verdict: "ai" }));
    const result = await detectText("hello world");
    expect(result.verdict).toBe("ai");
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("http://api.test/api/v1/detect");
    expect(init.method).toBe("POST");
    expect(JSON.parse(init.body)).toEqual({ text: "hello world" });
    expect(init.headers["Content-Type"]).toBe("application/json");
  });

  it("sends a file as multipart with the field named 'file' and no manual Content-Type", async () => {
    const { detectFile } = await loadApi();
    fetchMock.mockResolvedValue(jsonResponse({ verdict: "human" }));
    await detectFile(new File(["hi"], "a.txt", { type: "text/plain" }));
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toMatch(/\/detect\/file$/);
    expect(init.body).toBeInstanceOf(FormData);
    expect(init.body.get("file").name).toBe("a.txt");
    expect(init.headers["Content-Type"]).toBeUndefined();
  });

  it("turns the back end's error shape into an ApiError", async () => {
    const { detectText } = await loadApi();
    fetchMock.mockResolvedValue(jsonResponse(
      { error: { code: "SERVER_BUSY", message: "Busy", request_id: "r1", fields: [] } }, 503, { "Retry-After": "4" }));
    await expect(detectText("x")).rejects.toMatchObject({ name: "ApiError", code: "SERVER_BUSY", status: 503, retryAfter: 4, requestId: "r1" });
  });

  it("keeps field messages on a 422", async () => {
    const { detectText } = await loadApi();
    fetchMock.mockResolvedValue(jsonResponse(
      { error: { code: "VALIDATION_ERROR", message: "bad", request_id: "r2", fields: [{ field: "text", message: "Empty." }] } }, 422));
    await expect(detectText("")).rejects.toMatchObject({ code: "VALIDATION_ERROR", fields: [{ field: "text", message: "Empty." }] });
  });

  it("maps a non-JSON error body to HTTP_<status>", async () => {
    const { detectText } = await loadApi();
    fetchMock.mockResolvedValue(new Response("<html>Bad gateway</html>", { status: 502 }));
    await expect(detectText("x")).rejects.toMatchObject({ code: "HTTP_502", status: 502 });
  });

  it("maps a 200 with a broken body to BAD_RESPONSE", async () => {
    const { detectText } = await loadApi();
    fetchMock.mockResolvedValue(new Response("not json", { status: 200 }));
    await expect(detectText("x")).rejects.toMatchObject({ code: "BAD_RESPONSE" });
  });

  it("maps a failed fetch to NETWORK", async () => {
    const { detectText } = await loadApi();
    fetchMock.mockRejectedValue(new TypeError("Failed to fetch"));
    await expect(detectText("x")).rejects.toMatchObject({ code: "NETWORK", status: 0 });
  });

  it("aborts a slow request and reports TIMEOUT", async () => {
    const { detectText } = await loadApi();
    // A fetch that never answers but does obey the abort signal, like the real one.
    fetchMock.mockImplementation((_url, init) => new Promise((_res, rej) => {
      init.signal.addEventListener("abort", () => rej(new DOMException("Aborted", "AbortError")));
    }));
    await expect(detectText("x", { timeoutMs: 20 })).rejects.toMatchObject({ code: "TIMEOUT" });
  });
});

describe("mock API (VITE_USE_MOCK=true)", () => {
  async function loadMock() {
    const api = await loadApi({ VITE_USE_MOCK: "true" });
    const { mockConfig } = await import("../mocks/mockApi");
    mockConfig.delayMs = 0;
    return api;
  }

  it("never calls fetch and matches the API.md result shape", async () => {
    const fetchMock = vi.fn(); vi.stubGlobal("fetch", fetchMock);
    const { detectText } = await loadMock();
    const text = "Moreover, it is important to note that this plays a crucial role. I walked home. Furthermore, a balanced routine fosters well-being.";
    const r = await detectText(text);
    expect(fetchMock).not.toHaveBeenCalled();
    expect(["ai", "human", "uncertain"]).toContain(r.verdict);
    for (const k of ["probability", "ci_low", "ci_high", "n_words", "n_sentences", "sentences", "features", "input", "warnings", "scored_text", "model_version"]) {
      expect(r).toHaveProperty(k);
    }
    expect(r.ci_low).toBeLessThanOrEqual(r.probability);
    expect(r.probability).toBeLessThanOrEqual(r.ci_high);
    expect(r.n_sentences).toBe(r.sentences.length);
    expect(r.sentences.length).toBe(3);
  });

  it("sentence offsets point into scored_text", async () => {
    const { detectText } = await loadMock();
    const r = await detectText("First   sentence here.\n\nSecond one!  Third? Yes.");
    for (const s of r.sentences) expect(r.scored_text.slice(s.start, s.end)).toBe(s.text);
  });

  it("is deterministic and warns under 25 words", async () => {
    const { detectText } = await loadMock();
    const a = await detectText("A short text."); const b = await detectText("A short text.");
    expect(a).toEqual(b);
    expect(a.warnings[0]).toMatch(/25 words/);
  });

  it("rejects empty text (422), over-long text (413) and fake errors", async () => {
    const { detectText } = await loadMock();
    await expect(detectText("   ")).rejects.toMatchObject({ code: "VALIDATION_ERROR", status: 422 });
    await expect(detectText("a".repeat(20_001))).rejects.toMatchObject({ code: "TEXT_TOO_LONG", status: 413 });
    await expect(detectText("!error:SERVER_BUSY")).rejects.toMatchObject({ code: "SERVER_BUSY", status: 503, retryAfter: 5 });
    await expect(detectText("!error:INTERNAL_ERROR")).rejects.toMatchObject({ code: "INTERNAL_ERROR", status: 500 });
  });

  it("checks file type and size, and reads .txt files for real", async () => {
    const { detectFile } = await loadMock();
    await expect(detectFile(new File(["x"], "evil.exe"))).rejects.toMatchObject({ code: "UNSUPPORTED_FILE_TYPE", status: 415 });
    await expect(detectFile(new File([new Uint8Array(2_000_001)], "big.txt"))).rejects.toMatchObject({ code: "FILE_TOO_LARGE", status: 413 });
    await expect(detectFile(new File([], "empty.txt"))).rejects.toMatchObject({ code: "EMPTY_FILE", status: 422 });
    const r = await detectFile(new File(["Honestly my mum just laughed at me."], "note.txt"));
    expect(r.input.source).toBe("file");
    expect(r.scored_text).toBe("Honestly my mum just laughed at me.");
    const pdf = await detectFile(new File(["%PDF"], "doc.pdf"));
    expect(pdf.input.steps).toContain("PDF to text");
  });

  it("getModelInfo has the same shape as the real GET /model", async () => {
    const { getModelInfo } = await loadMock();
    const m = await getModelInfo();
    expect(Object.keys(m).sort()).toEqual(["accepted_file_types", "features", "limits", "name", "test_metrics", "threshold", "version"]);
    expect(m.threshold).toBe(0.5);
    expect(Object.keys(m.limits).sort()).toEqual(["image_max_pixels", "max_text_chars", "max_upload_bytes", "ocr_max_pages", "pdf_max_pages"]);
    expect(m.features.length).toBe(20);
    expect(Object.keys(m.features[0]).sort()).toEqual(["ai_mean", "human_mean", "label", "name"]);
    expect(m.accepted_file_types).toEqual([".docx", ".htm", ".html", ".jpeg", ".jpg", ".md", ".pdf", ".png", ".txt"]);
  });

  it("verdict follows the real rule: whole 95% range on one side of 0.5, otherwise uncertain", async () => {
    const { detectText } = await loadMock();
    const texts = [
      "Moreover, it is crucial to foster a comprehensive understanding. Furthermore, sustained effort will significantly enhance outcomes. Overall, it is essential to cultivate these habits. ".repeat(6),
      "I missed the bus again this morning so I walked to work in the rain and got soaked. My shoes are still wet and I am on my third coffee. Tomorrow I am leaving ten minutes earlier. ".repeat(6),
      "Short note here.",
      "Moreover this is crucial. I walked home.",
    ];
    const seen = new Set();
    for (const t of texts) {
      const r = await detectText(t);
      seen.add(r.verdict);
      expect(r.verdict).toBe(r.ci_low >= 0.5 ? "ai" : r.ci_high < 0.5 ? "human" : "uncertain");
    }
    expect(seen.size).toBeGreaterThanOrEqual(2); // the samples really exercise more than one outcome
  });

  it("accepts .jpeg and .htm like the real server, and refuses 2,000,001 bytes", async () => {
    const { detectFile } = await loadMock();
    expect((await detectFile(new File(["x"], "photo.jpeg"))).input.source).toBeTruthy();
    expect((await detectFile(new File(["<p>hi</p>"], "page.htm"))).input.source).toBeTruthy();
    await expect(detectFile(new File([new Uint8Array(2_000_001)], "big.pdf"))).rejects.toMatchObject({ code: "FILE_TOO_LARGE" });
  });

  it("serves model info and health", async () => {
    const { getModelInfo, getHealth } = await loadMock();
    expect((await getModelInfo()).accepted_file_types).toContain(".pdf");
    expect((await getHealth()).status).toBe("ok");
  });
});
