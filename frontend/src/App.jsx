import { useState } from "react";
import { Link as RouterLink, NavLink, Route, Routes, useLocation } from "react-router-dom";
import { Box, Container, Link, Stack, Typography } from "@mui/material";
import FindInPageOutlinedIcon from "@mui/icons-material/FindInPageOutlined";
import Detector from "./pages/Detector";
import About from "./pages/About";
import NotFound from "./pages/NotFound";
import ErrorBoundary from "./components/ErrorBoundary";

// App shell: header with navigation, the routed page, and a footer.

// NavLink adds the class "active" to the link for the current page
const navLinkSx = {
  color: "text.primary",
  fontWeight: 600,
  textDecoration: "none",
  px: 1.5,
  py: 0.75,
  borderRadius: 1,
  "&:hover": { bgcolor: "surface.soft" },
  "&.active": { bgcolor: "surface.soft" },
};

export default function App() {
  const location = useLocation();

  // Checks made this session. Kept here so they survive a visit to About and back (never stored)
  const [checks, setChecks] = useState([]);
  const [currentId, setCurrentId] = useState(null);
  const session = { checks, setChecks, currentId, setCurrentId };

  return (
    <Box sx={{ minHeight: "100vh", display: "flex", flexDirection: "column", bgcolor: "background.default" }}>
      {/* First thing a keyboard user can Tab to: jump past the navigation. */}
      <Link
        href="#main"
        sx={{
          position: "absolute",
          left: 8,
          top: -48,
          bgcolor: "background.paper",
          p: 1,
          zIndex: 20,
          "&:focus": { top: 8 },
        }}
      >
        Skip to main content
      </Link>

      {/* Sticky header: stays at the top while the page scrolls */}
      <Box
        component="header"
        sx={{
          position: "sticky",
          top: 0,
          zIndex: 10,
          bgcolor: "background.paper",
          borderBottom: 1,
          borderColor: "divider",
        }}
      >
        <Container maxWidth="lg">
          <Stack direction="row" alignItems="center" justifyContent="space-between" sx={{ py: 1.5 }}>
            <Stack
              component={RouterLink}
              to="/"
              direction="row"
              alignItems="center"
              spacing={1.5}
              sx={{ color: "text.primary", textDecoration: "none" }}
            >
              {/* The icon is decoration only, so it is hidden from screen readers. */}
              <Box
                aria-hidden="true"
                sx={{
                  width: 40,
                  height: 40,
                  borderRadius: 1,
                  bgcolor: "primary.main",
                  color: "primary.contrastText",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                }}
              >
                <FindInPageOutlinedIcon />
              </Box>
              <Box>
                <Typography variant="h3" component="span" sx={{ display: "block", fontSize: "1.125rem", lineHeight: 1.2 }}>
                  AI Text Detector
                </Typography>
                <Typography variant="body2" component="span" color="text.secondary" sx={{ display: { xs: "none", sm: "block" } }}>
                  Is this writing human or AI?
                </Typography>
              </Box>
            </Stack>
            <Box component="nav" aria-label="Main">
              <Stack direction="row" spacing={0.5}>
                <Link component={NavLink} to="/" end sx={navLinkSx}>Detector</Link>
                <Link component={NavLink} to="/about" sx={navLinkSx}>About</Link>
              </Stack>
            </Box>
          </Stack>
        </Container>
      </Box>

      {/* Routes: unknown addresses fall through to the Not found page */}
      <Container component="main" id="main" tabIndex={-1} maxWidth="lg" sx={{ py: 4, flex: 1 }}>
        {/* A crash inside a page shows the fallback but keeps the header; key resets it on navigation */}
        <ErrorBoundary key={location.pathname}>
          <Routes>
            <Route path="/" element={<Detector session={session} />} />
            <Route path="/about" element={<About />} />
            <Route path="*" element={<NotFound />} />
          </Routes>
        </ErrorBoundary>
      </Container>

      {/* Footer: the one caveat every user should see */}
      <Box component="footer" sx={{ borderTop: 1, borderColor: "divider", bgcolor: "background.paper", py: 2 }}>
        <Container maxWidth="lg">
          <Typography variant="body2" color="text.secondary">
            This is a statistical estimate, not proof. It can be wrong in both directions, so never use it as the only evidence of misconduct.
          </Typography>
        </Container>
      </Box>
    </Box>
  );
}
