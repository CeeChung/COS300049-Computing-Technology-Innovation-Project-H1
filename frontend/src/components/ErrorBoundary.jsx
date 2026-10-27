import { Component } from "react";
import { Button, Stack, Typography } from "@mui/material";

// Catches any error thrown while drawing, so the user sees this fallback instead of a blank screen.
// Used twice: around each page in App.jsx (header stays usable) and around the whole app in main.jsx.
// React only supports this as a class component.
export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  componentDidCatch(error, info) {
    // Kept in the browser console for debugging; never shown to the user
    console.error("Unexpected error while drawing the page", error, info.componentStack);
  }

  render() {
    if (!this.state.hasError) return this.props.children;

    // Plain layout so it fits both inside the page area and as the whole screen
    return (
      <Stack spacing={2} alignItems="flex-start" role="alert" sx={{ p: { xs: 2, sm: 4 }, maxWidth: 640 }}>
        <Typography variant="h1">Something went wrong</Typography>
        <Typography>
          This page hit an unexpected problem and could not be shown. Try again, or go back to the detector and
          start a fresh check.
        </Typography>
        <Stack direction="row" spacing={1}>
          <Button variant="contained" onClick={() => window.location.reload()}>
            Try again
          </Button>
          {/* A plain link, not the router: the router may be what broke */}
          <Button variant="outlined" href="/">
            Go to the detector
          </Button>
        </Stack>
      </Stack>
    );
  }
}
