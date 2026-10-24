import { Box, Card, CardContent, Stack, Typography } from "@mui/material";
import { alpha } from "@mui/material/styles";
import { colors } from "../theme";

// Rebuild the text from scored_text using each sentence's start/end offsets
// The gaps between sentences (spaces, newlines) are kept exactly as they were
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

export default function SentenceText({ scoredText, sentences }) {
  const pieces = buildPieces(scoredText, sentences);

  return (
    <Card component="section" aria-labelledby="sentences-heading">
      <CardContent>
        <Stack spacing={2}>
          <Typography id="sentences-heading" variant="h2">
            Sentence by sentence
          </Typography>

          {/* Legend */}
          <Stack direction="row" spacing={3} flexWrap="wrap" useFlexGap>
            <Typography variant="body2" sx={{ bgcolor: alpha(colors.human, 0.15), px: 0.5 }}>
              Shaded green: reads as human
            </Typography>
            <Typography
              variant="body2"
              sx={{ bgcolor: alpha(colors.ai, 0.2), px: 0.5, textDecoration: "underline", textDecorationColor: colors.ai, textUnderlineOffset: 3 }}
            >
              Shaded orange and underlined: reads as AI
            </Typography>
          </Stack>

          <Typography component="p" sx={{ lineHeight: 2, maxWidth: "70ch", whiteSpace: "pre-wrap" }}>
            {pieces.map((piece, k) => {
              if (piece.type === "gap") return piece.text;
              const p = piece.sentence.probability;
              const isAi = p >= 0.5;
              const strength = 0.1 + Math.abs(p - 0.5) * 0.4; // further from 50% = stronger shade
              return (
                <Box
                  component="span"
                  key={k}
                  id={`sentence-${piece.i}`}
                  data-ai={isAi}
                  sx={{
                    bgcolor: alpha(isAi ? colors.ai : colors.human, strength),
                    textDecoration: isAi ? "underline" : "none",
                    textDecorationColor: colors.ai,
                    textUnderlineOffset: 4,
                    py: 0.25,
                  }}
                >
                  {piece.text}
                  <Box component="span" sx={visuallyHidden}>
                    {` (${Math.round(p * 100)}% AI)`}
                  </Box>
                </Box>
              );
            })}
          </Typography>
        </Stack>
      </CardContent>
    </Card>
  );
}
