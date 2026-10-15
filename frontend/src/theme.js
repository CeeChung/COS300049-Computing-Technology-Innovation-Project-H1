import { createTheme } from "@mui/material/styles";

// Colours for DATA only (chart bars, sentence shading, verdict markers)
// Recharts needs plain hex strings, so charts import `colors` directly
export const colors = {
  human: "#2a78d6",     // human-written
  ai: "#eb6834",        // AI-generated
  humanText: "#1f5fb0", // use when blue must be text
  aiText: "#b8420f",    // use when orange must be text
};

const ink = "#1f2933";    // main text
const muted = "#52606d";  // helper text
const line = "#cbd2d9";   // borders, dividers
const page = "#f5f7fa";   // page background
const paper = "#ffffff";  // cards and panels

const theme = createTheme({
  // 8 px spacing scale: theme.spacing(1) = 8px, spacing(2) = 16px, spacing(3) = 24px ...
  spacing: 8,
  shape: { borderRadius: 8 },

  palette: {
    mode: "light",
    primary: { main: ink, contrastText: "#ffffff" },
    secondary: { main: muted },
    error: { main: "#b42318" },
    warning: { main: "#8a5a00" },
    success: { main: "#1b6b3a" },
    text: { primary: ink, secondary: muted },
    background: { default: page, paper },
    divider: line,
    data: colors,
  },

  typography: {
    fontFamily:
      '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif',
    h1: { fontSize: "2rem", fontWeight: 700, lineHeight: 1.25 },
    h2: { fontSize: "1.5rem", fontWeight: 700, lineHeight: 1.3 },
    h3: { fontSize: "1.25rem", fontWeight: 600, lineHeight: 1.35 },
    body1: { fontSize: "1rem", lineHeight: 1.6 },
    body2: { fontSize: "0.875rem", lineHeight: 1.5 },
    button: { textTransform: "none", fontWeight: 600 },
  },

  components: {
    // A visible keyboard focus ring everywhere
    MuiCssBaseline: {
      styleOverrides: {
        ":focus-visible": {
          outline: `3px solid ${ink}`,
          outlineOffset: "2px",
        },
      },
    },
    MuiButtonBase: { defaultProps: { disableRipple: false } },
  },
});

export default theme;
