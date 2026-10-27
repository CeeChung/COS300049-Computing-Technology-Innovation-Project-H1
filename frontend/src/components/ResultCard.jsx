import { Alert, Box, Card, CardContent, Stack, Typography } from "@mui/material";
import PersonOutlined from "@mui/icons-material/PersonOutlined";
import SmartToyOutlined from "@mui/icons-material/SmartToyOutlined";
import HelpOutlineOutlined from "@mui/icons-material/HelpOutlineOutlined";
import { colors } from "../theme";
import { VERDICT_LABELS } from "../verdict";

// One lookup table instead of three if/else branches.
// Every verdict gets an icon and a word, so colour is never the only signal
const VERDICTS = {
  ai: { label: VERDICT_LABELS.ai, Icon: SmartToyOutlined, background: colors.aiTint, color: colors.aiText },
  human: { label: VERDICT_LABELS.human, Icon: PersonOutlined, background: colors.humanTint, color: colors.humanText },
  uncertain: { label: VERDICT_LABELS.uncertain, Icon: HelpOutlineOutlined, background: "#eef1f5", color: "#1f2933" },
};

const pct = (p) => `${Math.round(p * 100)}%`;

// Back-end warnings arrive in lower case ("fewer than 25 words: ..."), so start each with a capital
const sentenceCase = (w) => w.charAt(0).toUpperCase() + w.slice(1);

// The verdict card: verdict and score first (largest on screen), then the 95% range, then notes.
// Steps the back end reports, in plain words ("Read with OCR", "PDF to text")
const readAs = (steps = []) => steps.filter((s) => s !== "normalise + mask").join(", ");

export default function ResultCard({ result, headingRef, stale = false, checkNumber = null }) {
  const verdict = VERDICTS[result.verdict] ?? VERDICTS.uncertain;
  const { Icon } = verdict;
  const warnings = result.warnings ?? [];

  return (
    <Card component="section" aria-labelledby="result-heading">
      <CardContent>
        <Stack spacing={3}>
          <Typography id="result-heading" variant="h2" tabIndex={-1} ref={headingRef}>
            {checkNumber ? `Result of check ${checkNumber}` : "Result"}
          </Typography>

          {/* Notice when the input has changed since this check */}
          {stale && (
            <Alert severity="info">
              You changed the input after this check. Choose <strong>Check for AI</strong> again to update the result.
            </Alert>
          )}

          {/* Verdict + percentage: the most prominent element */}
          <Stack
            direction={{ xs: "column", sm: "row" }}
            spacing={2}
            alignItems={{ xs: "flex-start", sm: "center" }}
            justifyContent="space-between"
            sx={{ bgcolor: verdict.background, color: verdict.color, borderRadius: 2, p: 3 }}
          >
            <Stack direction="row" spacing={1.5} alignItems="center">
              <Icon aria-hidden="true" sx={{ fontSize: 40 }} />
              <Typography variant="h2" component="p">
                {verdict.label}
              </Typography>
            </Stack>
            <Box>
              <Typography component="p" sx={{ fontSize: "2.5rem", fontWeight: 700, lineHeight: 1 }}>
                {pct(result.probability)}
              </Typography>
              <Typography component="p" variant="body2">
                probability the text is AI-generated
              </Typography>
            </Box>
          </Stack>

          {/* The 95% range as a bar, with the 50% line and the score marker */}
          <Box>
            <Typography variant="h3" component="h3">
              Likely range: {pct(result.ci_low)} to {pct(result.ci_high)}
            </Typography>
            <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>
              We are 95% sure the true score falls in the shaded band. A band that crosses the 50% line means
              the call is close.
            </Typography>
            <Box aria-hidden="true" sx={{ position: "relative", height: 16, bgcolor: "surface.soft", borderRadius: 8 }}>
              {/* the range */}
              <Box
                data-testid="range-bar"
                sx={{
                  position: "absolute",
                  top: 0,
                  bottom: 0,
                  left: pct(result.ci_low),
                  width: `${Math.max(result.ci_high - result.ci_low, 0.01) * 100}%`,
                  bgcolor: "text.secondary",
                  borderRadius: 8,
                }}
              />
              {/* the 50% reference line */}
              <Box sx={{ position: "absolute", top: -4, bottom: -4, left: "50%", width: 2, bgcolor: "text.primary" }} />
              {/* the score itself */}
              <Box
                sx={{
                  position: "absolute",
                  top: -2,
                  left: pct(result.probability),
                  width: 20,
                  height: 20,
                  ml: "-10px",
                  borderRadius: "50%",
                  bgcolor: "background.paper",
                  border: "3px solid",
                  borderColor: "text.primary",
                }}
              />
            </Box>
            <Stack direction="row" justifyContent="space-between" sx={{ mt: 1 }}>
              <Typography variant="body2" color="text.secondary">0% · human</Typography>
              <Typography variant="body2" color="text.secondary">50%</Typography>
              <Typography variant="body2" color="text.secondary">AI · 100%</Typography>
            </Stack>
          </Box>

          {/* One-line explanation, only for "uncertain" */}
          {result.verdict === "uncertain" && (
            <Typography>
              <strong>Uncertain</strong> means the score sits too close to the middle to call. Treat this as
              &ldquo;no clear answer&rdquo;, not as a mix of human and AI writing.
            </Typography>
          )}

          {/* How the input was read, so OCR or PDF conversion is visible */}
          {readAs(result.input?.steps) && (
            <Typography variant="body2" color="text.secondary">
              {result.n_words?.toLocaleString("en-US")} words · {result.n_sentences} sentences · read as: {readAs(result.input.steps)}
            </Typography>
          )}

          {/* Back-end warnings, e.g. short text or hidden characters removed */}
          {warnings.length > 0 && (
            <Alert severity="warning" role="status">
              <Box component="ul" sx={{ m: 0, pl: 2.5 }}>
                {warnings.map((w, i) => (
                  <li key={i}>{sentenceCase(w)}</li>
                ))}
              </Box>
            </Alert>
          )}
        </Stack>
      </CardContent>
    </Card>
  );
}
