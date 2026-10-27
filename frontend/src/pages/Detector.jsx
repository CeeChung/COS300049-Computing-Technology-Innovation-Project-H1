import { useEffect, useRef, useState } from "react";
import { Alert, Box, Card, CardContent, LinearProgress, Stack, Typography } from "@mui/material";
import { alpha } from "@mui/material/styles";
import { colors } from "../theme";
import InputPanel from "../components/InputPanel";
import ResultCard from "../components/ResultCard";
import SentenceText from "../components/SentenceText";
import SentenceChart from "../charts/SentenceChart";
import SessionChart from "../charts/SessionChart";
import { detectFile, detectText } from "../api";
import { getErrorMessage } from "../errors";
import { describeResult } from "../verdict";

// The main page: input on the left, result and charts on the right, this session's checks below.

// Visually hidden, but still read out by screen readers
const visuallyHidden = {
  position: "absolute", width: "1px", height: "1px", overflow: "hidden",
  clip: "rect(0 0 0 0)", whiteSpace: "nowrap",
};

// Short name for a check in the session chart: the file name, or the first few words
function labelFor(input) {
  if (input.kind === "file") return input.value.name;
  const words = input.value.trim().split(/\s+/);
  return words.slice(0, 6).join(" ") + (words.length > 6 ? "…" : "");
}

// Placeholder card for the right column before the first check and while one runs
function ResultPlaceholder({ children }) {
  return (
    <Card component="section" aria-labelledby="result-placeholder-heading">
      <CardContent>
        <Stack spacing={1.5}>
          <Typography id="result-placeholder-heading" variant="h2">
            Result
          </Typography>
          {children}
        </Stack>
      </CardContent>
    </Card>
  );
}

export default function Detector({ session }) {
  // Page state
  // Coming back from another page with a check already shown starts on that result
  const [status, setStatus] = useState(session.currentId ? "success" : "idle"); // idle, loading, success, error
  const [error, setError] = useState(null);
  const [inputKind, setInputKind] = useState("text"); // what is being checked, for the loading message
  const [stale, setStale] = useState(false); // input edited since the result was made

  // Session history lives in App, so it survives moving between pages: [{ id, n, kind, label, result }]
  const { checks, setChecks, currentId, setCurrentId } = session;
  const current = checks.find((c) => c.id === currentId) ?? null;
  const result = current?.result ?? null;

  // Sentence picked in the chart or the text, shared by both
  const [selected, setSelected] = useState(null);
  const [scrollTick, setScrollTick] = useState(0); // bumped when the text should scroll to `selected`

  // Refs hold the two things we may need to move keyboard focus to
  const resultHeadingRef = useRef(null);
  const errorRef = useRef(null);

  // Move focus to the new result or error, so keyboard and screen-reader users land on it
  const firstRender = useRef(true); // returning from About should not jump the page
  useEffect(() => {
    if (firstRender.current) {
      firstRender.current = false;
      return;
    }
    if (status === "success") resultHeadingRef.current?.focus();
    if (status === "error") errorRef.current?.focus();
  }, [status, currentId]);

  // Send the input to the API and store the result as a new check
  async function handleSubmit(input) {
    setStatus("loading");
    setInputKind(input.kind);
    setError(null);
    setStale(false);
    setSelected(null);
    try {
      const data =
        input.kind === "file" ? await detectFile(input.value) : await detectText(input.value);
      const id = crypto.randomUUID();
      setChecks((list) => [...list, { id, n: list.length + 1, kind: input.kind, label: labelFor(input), result: data }]);
      setCurrentId(id);
      setStatus("success");
    } catch (err) {
      setError(err);
      setStatus("error");
    }
  }

  // Any edit after a result means the result no longer matches what is on screen
  function handleInputChange() {
    if (status === "success") setStale(true);
  }

  // Reopen an earlier check from the session chart
  function openCheck(id) {
    setCurrentId(id);
    setSelected(null);
    setStale(false);
    setError(null);
    setStatus("success");
  }

  function selectSentence(i, { scroll }) {
    setSelected(i);
    if (scroll) setScrollTick((t) => t + 1);
  }

  // What the live region says right now
  let announcement = "";
  if (status === "loading") announcement = "Checking your text.";
  if (status === "success" && result) announcement = describeResult(result);

  return (
    <Stack spacing={3}>
      {/* Page title */}
      <Box>
        <Typography variant="h1">Check writing for AI</Typography>
        <Typography color="text.secondary" sx={{ mt: 0.5 }}>
          Paste at least 25 words or upload a document. You get a verdict, a confidence range and a
          score for every sentence.
        </Typography>
      </Box>

      <Box role="status" aria-live="polite" aria-atomic="true" sx={visuallyHidden}>
        {announcement}
      </Box>

      {/* Two columns from 900px up, so the answer shows beside the input without scrolling */}
      <Box
        sx={{
          display: "grid",
          gridTemplateColumns: { xs: "1fr", md: "minmax(0, 5fr) minmax(0, 6fr)" },
          gap: 3,
          alignItems: "start",
        }}
      >
        <Box sx={{ position: { md: "sticky" }, top: { md: 96 } }}>
          <InputPanel onSubmit={handleSubmit} onChange={handleInputChange} loading={status === "loading"} />
        </Box>

        <Stack spacing={3}>
          {/* Idle: explain how to read a result */}
          {status === "idle" && (
            <ResultPlaceholder>
              <Typography color="text.secondary">Your result will appear here. How to read it:</Typography>
              <Box component="dl" sx={{ m: 0, "& dt": { fontWeight: 600, mt: 2 }, "& dd": { m: 0, color: "text.secondary" } }}>
                <dt>Verdict and score</dt>
                <dd>
                  Likely AI-generated, Likely human-written or Uncertain, with the probability that the text is AI.
                  Uncertain means the likely range crosses 50%, so it is too close to call.
                </dd>
                <dt>Likely range</dt>
                <dd>Where the true score probably sits. A narrow band far from 50% is a confident call.</dd>
                <dt>Sentence by sentence</dt>
                <dd>
                  <Box component="span" sx={{ bgcolor: alpha(colors.ai, 0.2), textDecoration: "underline", textDecorationColor: colors.ai, px: 0.5 }}>
                    Orange, underlined
                  </Box>{" "}
                  sentences read as AI;{" "}
                  <Box component="span" sx={{ bgcolor: alpha(colors.human, 0.15), px: 0.5 }}>blue</Box> ones read as
                  human. A chart shows the score of every sentence.
                </dd>
                <dt>Best results</dt>
                <dd>100 words or more of continuous prose. Lists, code and very short answers score poorly.</dd>
              </Box>
            </ResultPlaceholder>
          )}

          {/* Loading */}
          {status === "loading" && (
            <ResultPlaceholder>
              <Typography>
                {inputKind === "file"
                  ? "Reading and checking your file. Images and scanned PDFs can take up to a minute."
                  : "Checking your text…"}
              </Typography>
              <LinearProgress
                aria-label="Checking your text"
                sx={{
                  borderRadius: 4,
                  // People who ask their device for less motion get a still bar
                  "@media (prefers-reduced-motion: reduce)": {
                    "& .MuiLinearProgress-bar": { animation: "none", width: "100%", transform: "none" },
                  },
                }}
              />
            </ResultPlaceholder>
          )}

          {/* Error */}
          {status === "error" && (
            <Alert severity="error" role="alert" aria-live="assertive" tabIndex={-1} ref={errorRef}>
              {getErrorMessage(error)}
            </Alert>
          )}

          {/* Success: verdict, sentence chart, highlighted text */}
          {status === "success" && result && (
            <>
              <ResultCard
                result={result}
                headingRef={resultHeadingRef}
                stale={stale}
                checkNumber={checks.length > 1 ? current.n : null}
              />
              <SentenceChart key={currentId} sentences={result.sentences} selected={selected} onSelect={selectSentence} />
              <SentenceText
                scoredText={result.scored_text}
                sentences={result.sentences}
                selected={selected}
                scrollTick={scrollTick}
                onSelect={selectSentence}
              />
            </>
          )}
        </Stack>
      </Box>

      {/* Session comparison, once there is at least one check */}
      {checks.length > 0 && <SessionChart checks={checks} currentId={currentId} onOpen={openCheck} />}
    </Stack>
  );
}
