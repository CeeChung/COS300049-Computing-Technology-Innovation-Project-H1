export const MAX_CHARS = 20_000;
export const MIN_WORDS = 25;

export function countWords(text) {
  const t = text.trim();
  return t === "" ? 0 : t.split(/\s+/).length;
}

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

export const ALLOWED_EXTENSIONS = [".txt", ".md", ".html", ".docx", ".pdf", ".png", ".jpg"];
export const MAX_FILE_BYTES = 2 * 1024 * 1024; // 2 MB

export function getExtension(filename) {
  const dot = filename.lastIndexOf(".");
  return dot === -1 ? "" : filename.slice(dot).toLowerCase();
}

// Returns an error message (string), or null if the file is fine
export function validateFile(file) {
  const ext = getExtension(file.name);
  if (!ALLOWED_EXTENSIONS.includes(ext)) {
    return `${ext === "" ? "This file has no extension" : `${ext} files are not supported`}. Use ${ALLOWED_EXTENSIONS.join(", ")}.`;
  }
  if (file.size === 0) return "This file is empty.";
  if (file.size > MAX_FILE_BYTES) {
    return `File must be 2 MB or smaller. This one is ${(file.size / (1024 * 1024)).toFixed(1)} MB.`;
  }
  return null;
}