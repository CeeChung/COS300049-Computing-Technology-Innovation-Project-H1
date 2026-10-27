// Verdict codes from the API ("ai", "human", "uncertain") turned into the words users see
export const VERDICT_LABELS = {
  ai: "Likely AI-generated",
  human: "Likely human-written",
  uncertain: "Uncertain",
};

// The sentence a screen reader hears when a result arrives
export function describeResult(result) {
  const label = VERDICT_LABELS[result.verdict] ?? VERDICT_LABELS.uncertain;
  return `Result: ${label}. ${Math.round(result.probability * 100)} percent probability the text is AI-generated.`;
}
