import { createTheme } from "@mui/material/styles";

export const colors = {
  human: "#2a78d6",
  ai: "#eb6834",
  humanText: "#1f5fb0",
  aiText: "#b8420f",
  humanTint: "#e8f1fc",
  aiTint: "#fdeee8",
};

const ink = "#1f2933";         // main text
const muted = "#52606d";       // helper text
const line = "#d5dbe1";        // card borders and dividers (decorative only)
const inputBorder = "#6b7785"; // input outlines
const soft = "#eef1f5";        // pale grey for tab bars, chips, hover
const page = "#f5f7fa";        // page background
const paper = "#ffffff";       // cards and panels

const theme = createTheme({
  // 8 px spacing scale: theme.spacing(1) = 8px, spacing(2) = 16px, spacing(3) = 24px ...
  spacing: 8,
  shape: { borderRadius: 12 }, // soft corners; cards go a little rounder (below)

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
    surface: { soft },            // use as bgcolor: "surface.soft"
    data: colors,
  },


  typography: {
    fontFamily:
      '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif',
    h1: { fontSize: "2rem", fontWeight: 700, lineHeight: 1.25, letterSpacing: "-0.01em" },
    h2: { fontSize: "1.5rem", fontWeight: 700, lineHeight: 1.3, letterSpacing: "-0.01em" },
    h3: { fontSize: "1.25rem", fontWeight: 600, lineHeight: 1.35 },
    body1: { fontSize: "1rem", lineHeight: 1.6 },
    body2: { fontSize: "0.875rem", lineHeight: 1.5 },
    button: { textTransform: "none", fontWeight: 600 }, // sentence case, not ALL CAPS
  },

  components: {
    MuiCssBaseline: {
      styleOverrides: {
        ":focus-visible": { outline: `3px solid ${ink}`, outlineOffset: "2px" },
      },
    },

    MuiCard: {
      defaultProps: { variant: "outlined" },
      styleOverrides: { root: { borderRadius: 16, borderColor: line } },
    },

    MuiButton: {
      defaultProps: { disableElevation: true },
      styleOverrides: { root: { borderRadius: 12, paddingInline: 20 } },
    },

    MuiOutlinedInput: {
      styleOverrides: { notchedOutline: { borderColor: inputBorder } },
    },

    MuiTabs: {
      styleOverrides: {
        root: { minHeight: 44, padding: 4, borderRadius: 12, backgroundColor: soft },
        indicator: {
          height: "100%",
          borderRadius: 8,
          backgroundColor: paper,
          boxShadow: "0 1px 2px rgba(31, 41, 51, 0.18)",
          zIndex: 0,
        },
      },
    },
    MuiTab: {
      styleOverrides: {
        root: {
          minHeight: 36,
          borderRadius: 8,
          zIndex: 1, // sit above the white indicator
          color: muted,
          "&.Mui-selected": { color: ink },
        },
      },
    },
  },
});

export default theme;
