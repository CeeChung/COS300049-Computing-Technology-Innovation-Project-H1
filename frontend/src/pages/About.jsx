import { useEffect, useState } from "react";
import { Link as RouterLink } from "react-router-dom";
import {
  Alert, Box, Button, Card, Skeleton, Stack, Table, TableBody, TableCell, TableHead, TableRow, Typography,
} from "@mui/material";
import { getModelInfo } from "../api";
import { getErrorMessage } from "../errors";

// Numbers on this page come from GET /api/v1/model, so they stay in step with the model the API serves

const pct = (x) => `${(x * 100).toFixed(1)}%`;
const per100 = (x) => Math.round(x * 100);

// The features run from Yule's K (about 150) to semicolon ratio (about 0.0001), so pick decimals by size
function formatValue(x) {
  const a = Math.abs(x);
  if (a >= 10) return x.toFixed(1);
  if (a >= 1) return x.toFixed(2);
  if (a === 0) return "0";
  return String(Number(x.toPrecision(2)));
}

// One section of the page: heading and short description on the left, content on the right
function Section({ id, title, description, children }) {
  return (
    <Box
      component="section"
      aria-labelledby={id}
      sx={{
        display: "grid",
        gridTemplateColumns: { xs: "1fr", md: "minmax(0, 1fr) minmax(0, 2fr)" },
        gap: { xs: 2, md: 4 },
        py: 4,
        borderTop: 1,
        borderColor: "divider",
      }}
    >
      <Box>
        <Typography id={id} variant="h2" sx={{ fontSize: "1.25rem" }}>
          {title}
        </Typography>
        {description && (
          <Typography color="text.secondary" sx={{ mt: 1 }}>
            {description}
          </Typography>
        )}
      </Box>
      <Box>{children}</Box>
    </Box>
  );
}

function Metrics({ metrics }) {
  const items = [
    { label: "Accuracy", value: pct(metrics.accuracy), note: `Right on ${per100(metrics.accuracy)} of every 100 test texts.` },
    {
      label: "Precision",
      value: pct(metrics.precision),
      note: `When it says AI, it is right ${per100(metrics.precision)} times in 100. The other ${100 - per100(metrics.precision)} are human writing wrongly flagged.`,
    },
    { label: "Recall", value: pct(metrics.recall), note: `Catches ${per100(metrics.recall)} of every 100 AI-written texts.` },
    { label: "ROC AUC", value: metrics.roc_auc.toFixed(3), note: "How well it ranks AI text above human text. 1.000 is perfect, 0.500 is a coin toss." },
  ];
  return (
    <Card>
      <Box
        component="dl"
        sx={{
          m: 0,
          display: "grid",
          gridTemplateColumns: { xs: "1fr", sm: "1fr 1fr" },
          "& > div": { p: 2.5, borderColor: "divider" },
          "& > div:nth-of-type(n+2)": { borderTop: { xs: 1, sm: 0 }, borderColor: "divider" },
          "& > div:nth-of-type(n+3)": { borderTop: { sm: 1 }, borderColor: "divider" },
          "& > div:nth-of-type(even)": { borderLeft: { sm: 1 }, borderColor: "divider" },
        }}
      >
        {items.map((m) => (
          <div key={m.label}>
            <Typography component="dt" variant="body2" color="text.secondary">
              {m.label}
            </Typography>
            <Typography component="dd" sx={{ m: 0, fontSize: "1.5rem", fontWeight: 600, fontVariantNumeric: "tabular-nums" }}>
              {m.value}
            </Typography>
            <Typography component="dd" variant="body2" sx={{ m: 0, mt: 0.5 }}>
              {m.note}
            </Typography>
          </div>
        ))}
      </Box>
    </Card>
  );
}

// Within 2% of each other counts as no real difference
const sameish = (f) =>
  Math.abs(f.ai_mean - f.human_mean) / Math.max(Math.abs(f.ai_mean), Math.abs(f.human_mean), 1e-9) < 0.02;

// The 20 feature names from the API, in groups a reader can follow. Anything new goes under "Other".
const GROUPS = [
  { title: "Vocabulary", names: ["ttr", "hapax_ratio", "yules_k", "stopword_ratio", "mean_word_len"] },
  { title: "Sentences", names: ["n_sentences", "sent_len_mean", "sent_len_std", "sent_len_cv"] },
  { title: "Punctuation and capitals", names: ["comma_ratio", "semicolon_ratio", "exclaim_ratio", "question_ratio", "uppercase_ratio"] },
  { title: "Readability", names: ["flesch_reading_ease", "gunning_fog", "smog_index", "avg_syllables_per_word"] },
  { title: "Stock phrases", names: ["ai_phrase_rate", "human_phrase_rate"] },
];

function groupFeatures(features) {
  const known = new Set(GROUPS.flatMap((g) => g.names));
  const groups = GROUPS.map((g) => ({
    title: g.title,
    rows: g.names.map((n) => features.find((f) => f.name === n)).filter(Boolean),
  }));
  groups.push({ title: "Other", rows: features.filter((f) => !known.has(f.name)) });
  return groups.filter((g) => g.rows.length > 0);
}

function FeatureTable({ features }) {
  const num = { textAlign: "right", fontVariantNumeric: "tabular-nums", whiteSpace: "nowrap" };
  const hideOnPhone = { display: { xs: "none", sm: "table-cell" } };
  const higherIn = (f) => (sameish(f) ? "About the same" : f.ai_mean > f.human_mean ? "Higher in AI text" : "Higher in human text");

  return (
    <Stack spacing={1.5}>
      <Box sx={{ width: "100%", overflowX: "auto" }}>
        <Table size="small" aria-describedby="features-caption">
          <TableHead>
            <TableRow sx={{ "& th": { color: "text.secondary", fontWeight: 400 } }}>
              <TableCell component="th">Feature</TableCell>
              <TableCell component="th" sx={num}>Human</TableCell>
              <TableCell component="th" sx={num}>AI</TableCell>
              <TableCell component="th" sx={hideOnPhone}>Higher in</TableCell>
            </TableRow>
          </TableHead>
          {groupFeatures(features).map((group) => (
            <TableBody key={group.title}>
              <TableRow>
                <TableCell component="th" scope="rowgroup" colSpan={4} sx={{ fontWeight: 600, pt: 2.5, borderBottom: 0 }}>
                  {group.title}
                </TableCell>
              </TableRow>
              {group.rows.map((f) => (
                <TableRow key={f.name}>
                  <TableCell component="th" scope="row">
                    {f.label}
                    {/* On a phone the "Higher in" column moves under the name */}
                    <Typography variant="body2" color="text.secondary" sx={{ display: { xs: "block", sm: "none" } }}>
                      {higherIn(f)}
                    </Typography>
                  </TableCell>
                  <TableCell sx={num}>{formatValue(f.human_mean)}</TableCell>
                  <TableCell sx={num}>{formatValue(f.ai_mean)}</TableCell>
                  <TableCell sx={hideOnPhone}>{higherIn(f)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          ))}
        </Table>
      </Box>
      <Typography id="features-caption" variant="body2" color="text.secondary">
        Average scores over the held-out test set. No single measure decides the verdict; the model weighs all of them together.
      </Typography>
    </Stack>
  );
}

function Limits({ limits, types }) {
  const mb = (bytes) => `${(bytes / (1024 * 1024)).toFixed(0)} MB`;
  const rows = [
    ["Pasted text", `Up to ${limits.max_text_chars.toLocaleString("en-US")} characters`],
    ["File types", types.join(", ")],
    ["File size", `Up to ${mb(limits.max_upload_bytes)}`],
    ["PDFs", `Up to ${limits.pdf_max_pages} pages`],
    ["Scans and photos", `Up to ${limits.ocr_max_pages} pages, read with OCR (slower)`],
  ];
  return (
    <Stack spacing={3}>
      <Box component="dl" sx={{ m: 0, display: "grid", gridTemplateColumns: { xs: "1fr", sm: "180px 1fr" }, rowGap: 1, columnGap: 2 }}>
        {rows.map(([k, v]) => (
          <Box key={k} sx={{ display: "contents" }}>
            <Typography component="dt" color="text.secondary">{k}</Typography>
            <Typography component="dd" sx={{ m: 0, mb: { xs: 1, sm: 0 } }}>{v}</Typography>
          </Box>
        ))}
      </Box>
      <Box>
        <Typography variant="h3" sx={{ fontSize: "1rem", mb: 1 }}>
          Where it is weaker
        </Typography>
        <Box component="ul" sx={{ m: 0, pl: 2.5, "& li": { mb: 0.75 } }}>
          <li>Short texts. Under 25 words the score is unreliable, and the range is wide.</li>
          <li>AI text that a person has heavily rewritten, or human text run through a grammar tool.</li>
          <li>Lists, code, tables and writing that is not in English.</li>
          <li>Writers whose natural style is very formal and even, who can be flagged as AI.</li>
        </Box>
      </Box>
    </Stack>
  );
}

function LoadingSections() {
  return (
    <Stack spacing={2} aria-hidden="true" sx={{ py: 4, borderTop: 1, borderColor: "divider" }}>
      <Skeleton variant="rounded" height={24} width="40%" animation={false} />
      <Skeleton variant="rounded" height={160} animation={false} />
      <Skeleton variant="rounded" height={240} animation={false} />
    </Stack>
  );
}

export default function About() {
  const [state, setState] = useState({ status: "loading", info: null, error: null });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false; // ignore a reply that arrives after the page is closed
    getModelInfo()
      .then((info) => !cancelled && setState({ status: "success", info, error: null }))
      .catch((error) => !cancelled && setState({ status: "error", info: null, error }));
    return () => { cancelled = true; };
  }, [attempt]);

  function retry() {
    setState({ status: "loading", info: null, error: null });
    setAttempt((n) => n + 1);
  }

  const { status, info, error } = state;

  return (
    <Stack>
      <Box sx={{ pb: 4 }}>
        <Typography variant="h1">About the detector</Typography>
        <Typography color="text.secondary" sx={{ mt: 0.5, maxWidth: "70ch" }}>
          How it decides, how often it is right, and when not to trust it. The score is a statistical estimate, never
          proof on its own.
        </Typography>
        <Button component={RouterLink} to="/" variant="contained" sx={{ mt: 2 }}>
          Check some writing
        </Button>
      </Box>

      <Section
        id="how-heading"
        title="How it works"
        description="Two models read the text. Neither sees who wrote it or where it came from."
      >
        <Box component="ol" sx={{ m: 0, pl: 2.5, "& li": { mb: 1.5 }, maxWidth: "70ch" }}>
          <li>
            <strong>Clean the text.</strong> Files are turned into plain text (with OCR for scans and photos). Hidden
            characters and look-alike letters used to fool detectors are removed, and links, email addresses and IP
            addresses are masked so they cannot sway the score.
          </li>
          <li>
            <strong>Score the whole text.</strong> 20 style measures, such as word variety, sentence rhythm,
            readability and stock phrases, go into a gradient-boosted model that gives the probability the text is AI.
          </li>
          <li>
            <strong>Score each sentence.</strong> A second model reads a small window around every sentence, which
            gives the blue and orange highlights.
          </li>
          <li>
            <strong>Give a range and a verdict.</strong> The 95% range shows how sure the score is. If the whole range
            is at or above {info ? `${Math.round(info.threshold * 100)}%` : "50%"} the verdict is Likely AI; if it is all below, Likely
            human; if it crosses that line, Uncertain.
          </li>
        </Box>
      </Section>

      {status === "loading" && <LoadingSections />}

      {status === "error" && (
        <Box sx={{ py: 4, borderTop: 1, borderColor: "divider" }}>
          <Alert
            severity="error"
            action={<Button color="inherit" size="small" onClick={retry}>Retry</Button>}
          >
            Couldn&rsquo;t load the model details. {getErrorMessage(error)}
          </Alert>
        </Box>
      )}

      {status === "success" && (
        <>
          <Section
            id="accuracy-heading"
            title="How accurate it is"
            description="Measured on a held-out test set of essays and answers the model never saw while training."
          >
            <Metrics metrics={info.test_metrics} />
          </Section>

          <Section
            id="features-heading"
            title="What it looks at"
            description="The style measures behind the overall score, with their average for human and for AI writing."
          >
            <FeatureTable features={info.features} />
          </Section>

          <Section id="limits-heading" title="Limits" description="What the detector accepts, and where its answer is weakest.">
            <Limits limits={info.limits} types={info.accepted_file_types} />
          </Section>

          <Box sx={{ py: 3, borderTop: 1, borderColor: "divider" }}>
            <Typography variant="body2" color="text.secondary">
              Model: {info.name} · version{" "}
              <Box component="code" sx={{ fontFamily: "ui-monospace, Consolas, monospace" }}>{info.version}</Box>
            </Typography>
          </Box>
        </>
      )}
    </Stack>
  );
}
