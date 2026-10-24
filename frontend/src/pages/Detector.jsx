import { useEffect, useRef, useState } from "react";
import { Alert, Box, LinearProgress, Stack, Typography } from "@mui/material";
import InputPanel from "../components/InputPanel";
import ResultCard from "../components/ResultCard";
import SentenceText from "../components/SentenceText";
import { detectFile, detectText } from "../api";
import { getErrorMessage } from "../errors";
import { describeResult } from "../verdict";

// Visually hidden, but still read out by screen readers
const visuallyHidden = {
  position: "absolute", width: "1px", height: "1px", overflow: "hidden",
  clip: "rect(0 0 0 0)", whiteSpace: "nowrap",
};

export default function Detector() {
  const [status, setStatus] = useState("idle"); // idle, loading, success, error
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  // Refs hold the two things we may need to move keyboard focus to
  const resultHeadingRef = useRef(null);
  const errorRef = useRef(null);

  // Runs after the page has been drawn, but only when `status` has changed
  useEffect(() => {
    if (status === "success") resultHeadingRef.current?.focus();
    if (status === "error") errorRef.current?.focus();
  }, [status]);

  async function handleSubmit(input) {
    setStatus("loading");
    setResult(null);
    setError(null);
    try {
      const data =
        input.kind === "file" ? await detectFile(input.value) : await detectText(input.value);
      setResult(data);
      setStatus("success");
    } catch (err) {
      setError(err);
      setStatus("error");
    }
  }

  // What the live region says right now
  let announcement = "";
  if (status === "loading") announcement = "Checking your text.";
  if (status === "success") announcement = describeResult(result);

  return (
    <Stack spacing={3}>
      <Typography variant="h1">Detector</Typography>

      <Box role="status" aria-live="polite" aria-atomic="true" sx={visuallyHidden}>
        {announcement}
      </Box>

      <InputPanel onSubmit={handleSubmit} loading={status === "loading"} />

      {status === "loading" && (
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
      )}

      {status === "error" && (
        <Alert severity="error" role="alert" aria-live="assertive" tabIndex={-1} ref={errorRef}>
          {getErrorMessage(error)}
        </Alert>
      )}

      {status === "success" && (
        <>
          <ResultCard result={result} headingRef={resultHeadingRef} />
          <SentenceText scoredText={result.scored_text} sentences={result.sentences} />
        </>
      )}
    </Stack>
  );
}
