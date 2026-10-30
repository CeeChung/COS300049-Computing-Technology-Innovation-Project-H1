// Fake back end for working on the UI without the Python server.
// Turn it on with VITE_USE_MOCK=true in .env. Responses follow backend/API.md.
// Type "!error:CODE" (e.g. "!error:SERVER_BUSY") to see how an error looks.
import { ApiError } from "../errors";

export const mockConfig = { delayMs: 700 }; // tests set this to 0

const MAX_CHARS = 20_000;
const MAX_FILE_BYTES = 2_000_000; // same as the back end
const ACCEPTED = [".txt", ".md", ".html", ".htm", ".docx", ".pdf", ".png", ".jpg", ".jpeg"];
const STATUS = {
  VALIDATION_ERROR: 422, EMPTY_FILE: 422, TEXT_TOO_LONG: 413, FILE_TOO_LARGE: 413,
  UNSUPPORTED_FILE_TYPE: 415, SERVER_BUSY: 503, INTERNAL_ERROR: 500,
};

// Stock phrases that push a sentence towards "AI". Same input, same answer every time.
const AI_MARKERS = [
  "moreover", "furthermore", "additionally", "in conclusion", "important to note", "crucial",
  "pivotal", "foster", "delve", "seamless", "landscape", "overall", "plays a", "balanced", "various",
];

const wait = () => new Promise((resolve) => setTimeout(resolve, mockConfig.delayMs));

function fail(code, extra = {}) {
  return new ApiError({ code, status: STATUS[code] ?? 500, message: code, requestId: "mock0001", ...extra });
}

// Split into sentences, with start/end offsets into the text, like the back end does
function splitSentences(text) {
  const out = [];
  const re = /[^.!?]+[.!?]*/g;
  let m;
  while ((m = re.exec(text))) {
    const lead = m[0].length - m[0].trimStart().length;
    const body = m[0].trim();
    if (!body) continue;
    const start = m.index + lead;
    out.push({ index: out.length, start, end: start + body.length, text: body });
  }
  return out;
}

function scoreSentence(sentence) {
  const s = sentence.toLowerCase();
  const hits = AI_MARKERS.filter((w) => s.includes(w)).length;
  const words = s.split(/\s+/).length;
  const p = 0.25 + hits * 0.3 + Math.min(words, 30) / 150;
  return Math.round(Math.min(0.97, Math.max(0.03, p)) * 100) / 100;
}

function fakeResult(text, source, steps) {
  const sentences = splitSentences(text).map((s) => ({ ...s, probability: scoreSentence(s.text) }));
  const nWords = text.trim() === "" ? 0 : text.trim().split(/\s+/).length;
  const mean = sentences.reduce((sum, s) => sum + s.probability, 0) / Math.max(sentences.length, 1);
  const probability = Math.round(mean * 100) / 100;
  const spread = nWords < 25 ? 0.15 : 0.07; // short texts get a wider range
  const verdict = probability >= 0.6 ? "ai" : probability <= 0.4 ? "human" : "uncertain";
  return {
    verdict,
    probability,
    ci_low: Math.max(0, Math.round((probability - spread) * 100) / 100),
    ci_high: Math.min(1, Math.round((probability + spread) * 100) / 100),
    n_words: nWords,
    n_sentences: sentences.length,
    sentences,
    features: { ttr: 0.8 },
    input: { source, steps },
    warnings: nWords < 25 ? ["fewer than 25 words: score is unreliable"] : [],
    scored_text: text,
    model_version: "mock",
  };
}

export async function detectText(text) {
  await wait();
  if (text.startsWith("!error:")) {
    const code = text.slice(7).trim();
    throw fail(code, code === "SERVER_BUSY" ? { retryAfter: 5 } : {});
  }
  if (text.trim() === "") {
    throw fail("VALIDATION_ERROR", { fields: [{ field: "text", message: "Text must not be empty." }] });
  }
  if (text.length > MAX_CHARS) throw fail("TEXT_TOO_LONG");
  return fakeResult(text, "paste", ["pasted text", "normalise + mask"]);
}

// Sample text for file types the browser cannot read as text without the real back end
const SAMPLE_FILE_TEXT =
  "Moreover, the report highlights a pivotal shift in customer behaviour. Sales rose in the spring. " +
  "Furthermore, it is important to note that various factors play a crucial role in this landscape.";

export async function detectFile(file) {
  await wait();
  const dot = file.name.lastIndexOf(".");
  const ext = dot === -1 ? "" : file.name.slice(dot).toLowerCase();
  if (!ACCEPTED.includes(ext)) throw fail("UNSUPPORTED_FILE_TYPE");
  if (file.size === 0) throw fail("EMPTY_FILE");
  if (file.size > MAX_FILE_BYTES) throw fail("FILE_TOO_LARGE");

  if ([".txt", ".md", ".html", ".htm"].includes(ext)) {
    return fakeResult(await file.text(), "file", ["file text", "normalise + mask"]);
  }
  const step = { ".pdf": "PDF to text", ".docx": "Word to text" }[ext] ?? "Read with OCR";
  return fakeResult(SAMPLE_FILE_TEXT, "file", [step, "normalise + mask"]);
}

// Same shape and numbers as GET /api/v1/model (from backend/models/model_card.json)
const MODEL_FEATURES = [
  {
    "name": "ttr",
    "label": "Type-token ratio",
    "human_mean": 0.60176,
    "ai_mean": 0.50574
  },
  {
    "name": "hapax_ratio",
    "label": "Hapax ratio",
    "human_mean": 0.44026,
    "ai_mean": 0.3285
  },
  {
    "name": "yules_k",
    "label": "Yule's K",
    "human_mean": 125.79467,
    "ai_mean": 152.65465
  },
  {
    "name": "stopword_ratio",
    "label": "Stopword ratio",
    "human_mean": 0.37327,
    "ai_mean": 0.37136
  },
  {
    "name": "mean_word_len",
    "label": "Mean word length",
    "human_mean": 4.43993,
    "ai_mean": 4.78187
  },
  {
    "name": "uppercase_ratio",
    "label": "Uppercase ratio",
    "human_mean": 0.01914,
    "ai_mean": 0.01508
  },
  {
    "name": "n_sentences",
    "label": "Sentence count",
    "human_mean": 12.10788,
    "ai_mean": 11.55097
  },
  {
    "name": "sent_len_mean",
    "label": "Sentence length (mean)",
    "human_mean": 20.43663,
    "ai_mean": 23.90611
  },
  {
    "name": "sent_len_std",
    "label": "Sentence length (std)",
    "human_mean": 8.76719,
    "ai_mean": 8.89285
  },
  {
    "name": "sent_len_cv",
    "label": "Burstiness (CV)",
    "human_mean": 0.44489,
    "ai_mean": 0.35906
  },
  {
    "name": "comma_ratio",
    "label": "Comma ratio",
    "human_mean": 0.007,
    "ai_mean": 0.00912
  },
  {
    "name": "semicolon_ratio",
    "label": "Semicolon ratio",
    "human_mean": 0.00013,
    "ai_mean": 1e-05
  },
  {
    "name": "exclaim_ratio",
    "label": "Exclamation ratio",
    "human_mean": 0.00014,
    "ai_mean": 0.0002
  },
  {
    "name": "question_ratio",
    "label": "Question-mark ratio",
    "human_mean": 0.00034,
    "ai_mean": 0.00015
  },
  {
    "name": "flesch_reading_ease",
    "label": "Flesch reading ease",
    "human_mean": 62.73337,
    "ai_mean": 50.59542
  },
  {
    "name": "gunning_fog",
    "label": "Gunning fog",
    "human_mean": 11.91684,
    "ai_mean": 14.00014
  },
  {
    "name": "smog_index",
    "label": "SMOG index",
    "human_mean": 11.21697,
    "ai_mean": 13.30929
  },
  {
    "name": "avg_syllables_per_word",
    "label": "Syllables per word",
    "human_mean": 1.46201,
    "ai_mean": 1.59581
  },
  {
    "name": "ai_phrase_rate",
    "label": "AI phrase rate (per 100 words)",
    "human_mean": 4.4144,
    "ai_mean": 11.82933
  },
  {
    "name": "human_phrase_rate",
    "label": "Human phrase rate (per 100 words)",
    "human_mean": 15.32813,
    "ai_mean": 6.77509
  }
];

export async function getModelInfo() {
  await wait();
  return {
    name: "XGBoost on 20 style features + LightGBM sentence-window model",
    version: "mock",
    threshold: 0.5,
    test_metrics: { accuracy: 0.9528, precision: 0.9292, recall: 0.9451, f1: 0.9371, roc_auc: 0.9902 },
    features: MODEL_FEATURES,
    limits: { max_text_chars: MAX_CHARS, max_upload_bytes: MAX_FILE_BYTES, pdf_max_pages: 20, ocr_max_pages: 5, image_max_pixels: 12_000_000 },
    accepted_file_types: [...ACCEPTED].sort(), // the real API returns sorted(ALLOWED_EXT)
  };
}

export async function getHealth() {
  return { status: "ok", model_loaded: true, jobs_in_progress: 0, capacity: 6 };
}
