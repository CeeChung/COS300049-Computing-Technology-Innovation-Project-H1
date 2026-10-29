import { useEffect, useState } from "react";
import {
  Alert, Box, Button, Card, CardContent, LinearProgress, Stack, Table, TableBody,
  TableCell, TableContainer, TableHead, TableRow, Typography,
} from "@mui/material";
import { getModelInfo } from "../api";
import { getErrorMessage } from "../errors";
import { MIN_WORDS } from "../validation";

const METRIC_LABELS = {
  accuracy: "Accuracy",
  precision: "Precision",
  recall: "Recall",
  f1: "F1 score",
  roc_auc: "ROC AUC",
};

function formatMetric(key, value) {
  if (typeof value !== "number") return String(value);
  if (key === "roc_auc") return value.toFixed(3);
  return value >= 0 && value <= 1 ? `${(value * 100).toFixed(1)}%` : String(value);
}

function formatFeature(value) {
  return typeof value === "number" ? value.toLocaleString("en-US", { maximumSignificantDigits: 3 }) : "n/a";
}

function Section({ id, title, children }) {
  return (
    <Card component="section" aria-labelledby={id}>
      <CardContent>
        <Stack spacing={2}>
          <Typography id={id} variant="h2">
            {title}
          </Typography>
          {children}
        </Stack>
      </CardContent>
    </Card>
  );
}

export default function About() {
  const [status, setStatus] = useState("loading"); // loading, success, error
  const [info, setInfo] = useState(null);
  const [error, setError] = useState(null);
  const [attempt, setAttempt] = useState(0); // bump this to fetch again

  useEffect(() => {
    let cancelled = false; // ignore the answer if the page was closed meanwhile
    getModelInfo()
      .then((data) => {
        if (cancelled) return;
        setInfo(data);
        setStatus("success");
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err);
        setStatus("error");
      });
    return () => {
      cancelled = true;
    };
  }, [attempt]);

  function retry() {
    setStatus("loading");
    setAttempt((n) => n + 1);
  }

  const metrics = Object.entries(info?.test_metrics ?? {});
  const features = Array.isArray(info?.features) ? info.features : [];
  const limits = info?.limits ?? {};
  const fileTypes = info?.accepted_file_types ?? [];

  return (
    <Stack spacing={3}>
      <Typography variant="h1">About</Typography>

      <Section id="read-heading" title="How to read the score">
        <Box component="ul" sx={{ m: 0, pl: 3, "& li": { mb: 1 } }}>
          <li>
            <strong>The big percentage</strong> is the model&rsquo;s estimate that the text was written by AI.
            Near 0% looks human-written. Near 100% looks AI-generated. Around 50% means it cannot tell.
          </li>
          <li>
            <strong>The 95% range</strong> shows how sure the model is. A narrow range means more confidence. A
            wide range means less, and short texts always give wider ranges. The result only says &ldquo;likely
            AI&rdquo; or &ldquo;likely human&rdquo; when the whole range sits on one side of 50%.
          </li>
          <li>
            <strong>&ldquo;Uncertain&rdquo;</strong> means the 95% range crosses the 50% line, so the model cannot
            tell which side the true score is on. It does not mean the text is part human and part AI.
          </li>
          <li>
            <strong>Sentence shading</strong> scores each sentence on its own. Orange and underlined leans AI.
            Blue leans human. One shaded sentence proves nothing by itself.
          </li>
          <li>
            <strong>It is an estimate, not proof.</strong> Formal writing, writing by non-native English speakers
            and very short texts can all be wrongly flagged. Use a result to start a conversation, not to accuse
            anyone.
          </li>
        </Box>
      </Section>

      {status === "loading" && (
        <Box role="status">
          <Typography sx={{ mb: 1 }}>Loading model details&hellip;</Typography>
          <LinearProgress aria-label="Loading model details" />
        </Box>
      )}

      {status === "error" && (
        <Alert
          severity="error"
          action={
            <Button color="inherit" size="small" onClick={retry}>
              Try again
            </Button>
          }
        >
          Could not load the model details. {getErrorMessage(error)}
        </Alert>
      )}

      {status === "success" && (
        <>
          <Section id="model-heading" title="Model card">
            <Stack spacing={0.5}>
              <Typography>
                Model: <strong>{info?.name ?? "not provided"}</strong>
              </Typography>
              <Typography>
                Version: <strong>{info?.version ?? "not provided"}</strong>
              </Typography>
              {typeof info?.threshold === "number" && (
                <Typography>
                  Decision threshold: <strong>{info.threshold}</strong>. A score at or above it leans AI, below it
                  leans human.
                </Typography>
              )}
            </Stack>

            {metrics.length > 0 ? (
              <TableContainer>
                <Table size="small" aria-label="Model accuracy measures">
                  <caption>Measured on texts the model never saw while it was being trained.</caption>
                  <TableHead>
                    <TableRow>
                      <TableCell component="th" scope="col">Measure</TableCell>
                      <TableCell component="th" scope="col" align="right">Score on test data</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {metrics.map(([key, value]) => (
                      <TableRow key={key}>
                        <TableCell component="th" scope="row">{METRIC_LABELS[key] ?? key}</TableCell>
                        <TableCell align="right">{formatMetric(key, value)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </TableContainer>
            ) : (
              <Typography color="text.secondary">No accuracy measures were provided.</Typography>
            )}

            {features.length > 0 && (
              <TableContainer>
                <Table size="small" aria-label="Writing features the model uses">
                  <caption>
                    The average of each style feature across human-written and AI-generated texts in the test data.
                  </caption>
                  <TableHead>
                    <TableRow>
                      <TableCell component="th" scope="col">Feature</TableCell>
                      <TableCell component="th" scope="col" align="right">Human average</TableCell>
                      <TableCell component="th" scope="col" align="right">AI average</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {features.map((f) => (
                      <TableRow key={f.name}>
                        <TableCell component="th" scope="row">{f.label ?? f.name}</TableCell>
                        <TableCell align="right">{formatFeature(f.human_mean)}</TableCell>
                        <TableCell align="right">{formatFeature(f.ai_mean)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </TableContainer>
            )}
          </Section>

          <Section id="limits-heading" title="Limits">
            <Box component="ul" sx={{ m: 0, pl: 3, "& li": { mb: 1 } }}>
              {limits.max_text_chars != null && (
                <li>Pasted text: up to {limits.max_text_chars.toLocaleString("en-US")} characters.</li>
              )}
              {limits.max_upload_bytes != null && (
                <li>Files: up to {Math.round((limits.max_upload_bytes / 1_000_000) * 10) / 10} MB.</li>
              )}
              {limits.pdf_max_pages != null && <li>PDFs: up to {limits.pdf_max_pages} pages.</li>}
              {limits.ocr_max_pages != null && (
                <li>Scanned pages and images are read with OCR: up to {limits.ocr_max_pages} pages.</li>
              )}
              {limits.image_max_pixels != null && (
                <li>Images: up to {Math.round(limits.image_max_pixels / 1_000_000)} megapixels.</li>
              )}
              {fileTypes.length > 0 && <li>Accepted file types: {fileTypes.join(", ")}.</li>}
              <li>Results are unreliable under {MIN_WORDS} words.</li>
              <li>The model estimates how likely text is to be AI-generated. It cannot know who or what wrote it.</li>
            </Box>
          </Section>
        </>
      )}
    </Stack>
  );
}
