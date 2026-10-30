// Front-end input checks, for usability only. The back end enforces the same limits for security.

export const MAX_CHARS = 20_000;
export const MIN_WORDS = 25;

export function countWords(text) {
  const trimmed = text.trim();
  return trimmed === "" ? 0 : trimmed.split(/\s+/).length;
}

// Returns { error, warning, words }
export function validateText(text) {
  const words = countWords(text);

  if (text.trim().length === 0) {
    return { error: "Enter some text to check.", warning: null, words };
  }
  if (text.length > MAX_CHARS) {
    return {
      error: `Text must be ${MAX_CHARS.toLocaleString("en-US")} characters or fewer. You have ${text.length.toLocaleString("en-US")}.`,
      warning: null,
      words,
    };
  }
  if (words < MIN_WORDS) {
    return {
      error: null,
      warning: `Only ${words} word${words === 1 ? "" : "s"}. Results are unreliable under ${MIN_WORDS} words.`,
      words,
    };
  }
  return { error: null, warning: null, words };
}

// Same list as ALLOWED_EXT on the back end (services/uploads.py)
export const ALLOWED_EXTENSIONS = [".txt", ".md", ".html", ".htm", ".docx", ".pdf", ".png", ".jpg", ".jpeg"];
export const MAX_FILE_BYTES = 2_000_000; // 2 MB, the same number of bytes as MAX_UPLOAD_BYTES on the back end

export function getExtension(filename) {
  const dot = filename.lastIndexOf(".");
  return dot === -1 ? "" : filename.slice(dot).toLowerCase();
}

// Returns an error message (string) or null if the file is fine
export function validateFile(file) {
  const ext = getExtension(file.name);
  if (!ALLOWED_EXTENSIONS.includes(ext)) {
    return `${ext === "" ? "This file has no extension" : `${ext} files are not supported`}. Use ${ALLOWED_EXTENSIONS.join(", ")}.`;
  }
  if (file.size === 0) return "This file is empty.";
  if (file.size > MAX_FILE_BYTES) {
    return `File must be 2 MB or smaller. This one is ${(file.size / 1_000_000).toFixed(1)} MB.`;
  }
  return null;
}
