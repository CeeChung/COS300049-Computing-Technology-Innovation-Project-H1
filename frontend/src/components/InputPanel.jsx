
import { useState } from 'react';
import { Card, CardContent, Stack, Tabs, Tab, Box, Button, TextField, Alert } from '@mui/material';
import { MAX_CHARS, validateText } from "../validation";

export default function InputPanel ({ onSubmit, loading = false}){

    const [tab, setTab] = useState("paste");
    const [text, setText] = useState("");
    const { error, warning, words } = validateText(text);
    const [touched, setTouched] = useState(false);

    const showValidation = touched || text.length > 0;
    const showError = showValidation && Boolean(error);
    const showWarning = showValidation && Boolean(warning);

    function handleSubmit(event) {
        event.preventDefault();
        if (tab !== "paste") return;
        setTouched(true);
        if ( error || loading) return;
        onSubmit({kind: "text", value: text});
    }

    return (
        <Card>
            <CardContent>
                <Box component="form" onSubmit={handleSubmit} noValidate>
                    <Stack spacing={2}> 
                        <Tabs
                        value={tab}
                        onChange={(e, newValue) => setTab(newValue)}
                        aria-label="Input type"
                        variant="fullWidth"
                        >

                        <Tab value="paste" label="Paste text" id="tab-paste" aria-controls="panel-paste" />
                        <Tab value="file" label="Upload file" id="tab-file" aria-controls="panel-file" />

                        </Tabs>
                        {tab === "paste" && (
                            <Box role="tabpanel" id="panel-paste" aria-labelledby="tab-paste">
                                <CardContent>
                                    <TextField
                                        label="Text to check"
                                        multiline
                                        minRows={8}
                                        fullWidth
                                        value={text}
                                        onChange={(e) => setText(e.target.value)}
                                        error = {showError}
                                        // Max counter
                                        helperText={
                                            showError
                                            ? error
                                            : `${words} words - ${text.length.toLocaleString("en-US")}
                                        / ${MAX_CHARS.toLocaleString("en-US")} characters`
                                        }
                                    />

                                    {showWarning && (
                                        <Alert severity="warning" role="status">
                                            {warning}
                                        </Alert>
                                    )}

                                </CardContent>
                            </Box>
                        )}
                        {tab === "file" && (
                            <Box role="tabpanel" id="panel-file" aria-labelledby="tab-file">
                                <CardContent>Upload file input</CardContent>
                            </Box>
                        )}
                        <Button type="submit" variant="contained" size="large" disabled={loading}>
                            {loading ? "Checking..." : "Check for AI"}
                        </Button>
                    </Stack>
                </Box>
            </CardContent>
        </Card>
    );
}
