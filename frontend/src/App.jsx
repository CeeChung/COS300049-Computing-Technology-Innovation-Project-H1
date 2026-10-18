import { Link as RouterLink, NavLink, Route, Routes } from "react-router-dom";
import { Box, Container, Link, Stack, Typography } from "@mui/material";
import FindInPageOutlinedIcon from "@mui/icons-material/FindInPageOutlined";
import Detector from "./pages/Detector";
import About from "./pages/About";
import NotFound from "./pages/NotFound";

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

      {/* Sticky header: stays at the top while the page scrolls. */}
      <Box
        component="header"
        sx={{
          position: "sticky",
          top: 0,
          zIndex: 10,
          bgcolor: "rgba(255, 255, 255, 0.92)",
          backdropFilter: "blur(8px)",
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

      <Container component="main" id="main" tabIndex={-1} maxWidth="lg" sx={{ py: 4, flex: 1 }}>
        <Routes>
          <Route path="/" element={<Detector />} />
          <Route path="/about" element={<About />} />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </Container>

      <Box component="footer" sx={{ borderTop: 1, borderColor: "divider", bgcolor: "background.paper", py: 2 }}>
        <Container maxWidth="lg">
          <Typography variant="body2" color="text.secondary">
            Results may be false positives.
          </Typography>
        </Container>
      </Box>
    </Box>
  );
}
