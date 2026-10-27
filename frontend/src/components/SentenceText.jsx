import { useEffect } from "react";
import { Box, Card, CardContent, Stack, Tooltip, Typography } from "@mui/material";
import { alpha } from "@mui/material/styles";
import { colors } from "../theme";

// The scored text with every sentence shaded by its AI score.
// Built from <span>s only, never dangerouslySetInnerHTML, so user text can never run as HTML.

// Split scored_text into sentence pieces and the gaps between them (offsets come from the back end)
function buildPieces(scoredText, sentences) {
  const pieces = [];
  let cursor = 0;
  sentences.forEach((s, i) => {
    if (s.start < cursor || s.end > scoredText.length) return; // bad offsets: skip, never crash
    if (s.start > cursor) pieces.push({ type: "gap", text: scoredText.slice(cursor, s.start) });
    pieces.push({ type: "sentence", text: scoredText.slice(s.start, s.end), sentence: s, i });
    cursor = s.end;
  });
  if (cursor < scoredText.length) pieces.push({ type: "gap", text: scoredText.slice(cursor) });
  return pieces;
}

const visuallyHidden = {
  position: "absolute", width: "1px", height: "1px", overflow: "hidden",
  clip: "rect(0 0 0 0)", whiteSpace: "nowrap",
};

export default function SentenceText({ scoredText, sentences, selected = null, scrollTick = 0, onSelect }) {
  const pieces = buildPieces(scoredText, sentences);
  const aiCount = sentences.filter((s) => s.probability >= 0.5).length;

  // When the chart asks for it, bring the selected sentence into view
  useEffect(() => {
    if (scrollTick === 0 || selected === null) return;
    document.getElementById(`sentence-${selected}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [scrollTick]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <Card component="section" aria-labelledby="sentences-heading">
      <CardContent>
        <Stack spacing={2}>
          {/* Heading and summary */}
          <Box>
            <Typography id="sentences-heading" variant="h2">
              Sentence by sentence
            </Typography>
            <Typography color="text.secondary" sx={{ mt: 0.5 }}>
              {aiCount} of {sentences.length} sentence{sentences.length === 1 ? "" : "s"} read as AI. Hover a
              sentence to see its score, or click it to find it in the chart.
            </Typography>
          </Box>

          {/* Legend: colour plus underline, so it never relies on colour alone */}
          <Stack direction="row" spacing={3} flexWrap="wrap" useFlexGap>
            <Typography variant="body2" sx={{ bgcolor: alpha(colors.human, 0.15), px: 0.5 }}>
              Blue: reads as human
            </Typography>
            <Typography
              variant="body2"
              sx={{ bgcolor: alpha(colors.ai, 0.2), px: 0.5, textDecoration: "underline", textDecorationColor: colors.ai, textUnderlineOffset: 3 }}
            >
              Orange and underlined: reads as AI
            </Typography>
            <Typography variant="body2" color="text.secondary">
              Darker shade = stronger signal
            </Typography>
          </Stack>

          {/* The text itself */}
          <Typography component="p" sx={{ lineHeight: 2, maxWidth: "70ch", whiteSpace: "pre-wrap" }}>
            {pieces.map((piece, k) => {
              if (piece.type === "gap") return piece.text;
              const p = piece.sentence.probability;
              const isAi = p >= 0.5;
              const strength = 0.1 + Math.abs(p - 0.5) * 0.4; // further from 50% = stronger shade
              const isSelected = piece.i === selected;
              return (
                <Tooltip key={k} title={`${Math.round(p * 100)}% AI`} placement="top" describeChild>
                  <Box
                    component="span"
                    id={`sentence-${piece.i}`}
                    data-ai={isAi}
                    onClick={() => onSelect?.(piece.i, { scroll: false })}
                    sx={{
                      bgcolor: alpha(isAi ? colors.ai : colors.human, strength),
                      textDecoration: isAi ? "underline" : "none",
                      textDecorationColor: colors.ai,
                      textUnderlineOffset: 4,
                      py: 0.25,
                      cursor: "pointer",
                      // the sentence picked in the chart gets a dark outline
                      outline: isSelected ? "2px solid #1f2933" : "none",
                      outlineOffset: 1,
                      borderRadius: "2px",
                    }}
                  >
                    {piece.text}
                    <Box component="span" sx={visuallyHidden}>
                      {` (${Math.round(p * 100)}% AI)`}
                    </Box>
                  </Box>
                </Tooltip>
              );
            })}
          </Typography>
        </Stack>
      </CardContent>
    </Card>
  );
}
