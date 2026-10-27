import { useState } from "react";
import { Alert, Box, Button, Card, CardContent, FormHelperText, Stack, Tab, Tabs, TextField, Typography } from "@mui/material";
import { ALLOWED_EXTENSIONS, MAX_CHARS, validateFile, validateText } from "../validation";

// The input form: paste text or upload a file. Checks run here first for usability;
// the back end checks everything again, because attackers skip the form.

const visuallyHidden = {
  position: "absolute", width: "1px", height: "1px", overflow: "hidden",
  clip: "rect(0 0 0 0)", whiteSpace: "nowrap",
};

export default function InputPanel({ onSubmit, onChange, loading = false }) {
  // Pasted text and its validation
  const [tab, setTab] = useState("paste");
  const [text, setText] = useState("");
  const [touched, setTouched] = useState(false); // show "empty" errors only after a submit attempt
  const { error, warning, words } = validateText(text);

  const showValidation = touched || text.length > 0;
  const showError = showValidation && Boolean(error);
  const showWarning = showValidation && Boolean(warning);

  // Chosen file and its validation
  const [file, setFile] = useState(null);
  const [fileError, setFileError] = useState(null);

  function handleFileChange(event) {
    const picked = event.target.files[0];
    event.target.value = ""; // lets the user pick the same file again later
    if (!picked) return;
    const problem = validateFile(picked);
    setFileError(problem);
    setFile(problem ? null : picked);
    onChange?.();
  }

  // Submit: block invalid input before anything is sent
  function handleSubmit(event) {
    event.preventDefault();
    if (tab === "file") {
      if (!file) {
        setFileError(fileError ?? "Choose a file to check.");
        return;
      }
      if (loading) return;
      onSubmit({ kind: "file", value: file });
      return;
    }
    setTouched(true);
    if (error || loading) return;
    onSubmit({ kind: "text", value: text });
  }

  return (
    <Card>
      <CardContent>
        <Box component="form" onSubmit={handleSubmit} noValidate>
          <Stack spacing={2}>
            {/* Tabs: paste or upload */}
            <Tabs value={tab} onChange={(e, newValue) => setTab(newValue)} aria-label="Input type" variant="fullWidth">
              <Tab value="paste" label="Paste text" id="tab-paste" aria-controls="panel-paste" />
              <Tab value="file" label="Upload file" id="tab-file" aria-controls="panel-file" />
            </Tabs>

            {/* Paste panel: text box with live word and character count */}
            {tab === "paste" && (
              <Box role="tabpanel" id="panel-paste" aria-labelledby="tab-paste">
                <Stack spacing={2}>
                  <TextField
                    label="Text to check"
                    multiline
                    minRows={12}
                    fullWidth
                    value={text}
                    onChange={(e) => { setText(e.target.value); onChange?.(); }}
                    error={showError}
                    helperText={
                      showError
                        ? error
                        : `${words} words · ${text.length.toLocaleString("en-US")} / ${MAX_CHARS.toLocaleString("en-US")} characters`
                    }
                  />
                  {showWarning && (
                    <Alert severity="warning" role="status">
                      {warning}
                    </Alert>
                  )}
                </Stack>
              </Box>
            )}

            {/* Upload panel: real file input hidden inside a visible button, still keyboard-focusable */}
            {tab === "file" && (
              <Box role="tabpanel" id="panel-file" aria-labelledby="tab-file">
                <Stack spacing={1} alignItems="flex-start">
                  <Button
                    component="label"
                    variant="outlined"
                    role={undefined}
                    tabIndex={-1}
                    sx={{ "&:has(input:focus-visible)": { outline: "3px solid", outlineColor: "primary.main", outlineOffset: 2 } }}
                  >
                    Choose file
                    <Box
                      component="input"
                      type="file"
                      accept={ALLOWED_EXTENSIONS.join(",")}
                      onChange={handleFileChange}
                      aria-describedby={fileError ? "file-help file-error" : "file-help"}
                      aria-invalid={Boolean(fileError)}
                      sx={visuallyHidden}
                    />
                  </Button>
                  <FormHelperText id="file-help">{ALLOWED_EXTENSIONS.join(", ")} · up to 2 MB</FormHelperText>
                  {file && (
                    <Stack direction="row" spacing={1} alignItems="center">
                      <Typography>Selected: {file.name}</Typography>
                      <Button size="small" onClick={() => setFile(null)} aria-label={`Remove ${file.name}`}>
                        Remove
                      </Button>
                    </Stack>
                  )}
                  {fileError && (
                    <FormHelperText id="file-error" error>
                      {fileError}
                    </FormHelperText>
                  )}
                </Stack>
              </Box>
            )}

            {/* Actions */}
            <Stack direction="row" spacing={1}>
              {tab === "paste" && text.length > 0 && (
                <Button variant="text" onClick={() => { setText(""); setTouched(false); onChange?.(); }} disabled={loading}>
                  Clear
                </Button>
              )}
              <Button type="submit" variant="contained" size="large" disabled={loading} sx={{ flex: 1 }}>
                {loading ? "Checking..." : "Check for AI"}
              </Button>
            </Stack>
          </Stack>
        </Box>
      </CardContent>
    </Card>
  );
}
