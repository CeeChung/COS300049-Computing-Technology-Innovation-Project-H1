import { Link as RouterLink, NavLink, Route, Routes } from "react-router-dom";
import { Box, Container, Link, Stack, Typography } from "@mui/material";
import Detector from "./pages/Detector";
import About from "./pages/About";
import NotFound from "./pages/NotFound";

// Highlights the current page in the nav and tells screen readers about it.
const navLinkSx = {
  color: "text.primary",
  fontWeight: 600,
  textDecoration: "none",
  px: 1,
  py: 0.5,
  borderBottom: "2px solid transparent",
  "&.active": { borderBottomColor: "text.primary" },
};

export default function App() {
  return (
    <Box sx={{ minHeight: "100vh", bgcolor: "background.default" }}>
      {/* First thing a keyboard user can Tab to: jump past the navigation. */}
      <Link
        href="#main"
        sx={{
          position: "absolute",
          left: 8,
          top: -48,
          bgcolor: "background.paper",
          p: 1,
          zIndex: 10,
          "&:focus": { top: 8 },
        }}
      >
        Skip to main content
      </Link>

      <Box component="header" sx={{ bgcolor: "background.paper", borderBottom: 1, borderColor: "divider" }}>
        <Container maxWidth="lg">
          <Stack direction="row" alignItems="center" justifyContent="space-between" sx={{ py: 2 }}>
            <Typography component={RouterLink} to="/" variant="h3" sx={{ color: "text.primary", textDecoration: "none" }}>
              AI Text Detector
            </Typography>
            <Box component="nav" aria-label="Main">
              <Stack direction="row" spacing={2}>
                <Link component={NavLink} to="/" end sx={navLinkSx}>Detector</Link>
                <Link component={NavLink} to="/about" sx={navLinkSx}>About</Link>
              </Stack>
            </Box>
          </Stack>
        </Container>
      </Box>

      <Container component="main" id="main" tabIndex={-1} maxWidth="lg" sx={{ py: 4 }}>
        <Routes>
          <Route path="/" element={<Detector />} />
          <Route path="/about" element={<About />} />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </Container>
    </Box>
  );
}
