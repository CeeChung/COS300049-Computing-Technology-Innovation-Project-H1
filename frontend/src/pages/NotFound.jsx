import { Link as RouterLink } from "react-router-dom";
import { Button, Stack, Typography } from "@mui/material";

// Placeholder for F6
export default function NotFound() {
  return (
    <Stack spacing={2} alignItems="flex-start">
      <Typography variant="h1">Page not found</Typography>
      <Typography>That address does not exist.</Typography>
      <Button component={RouterLink} to="/" variant="contained">Go to the detector</Button>
    </Stack>
  );
}
