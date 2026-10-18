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