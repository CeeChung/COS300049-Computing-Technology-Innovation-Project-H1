# AI-Generated Text Detector — Front End

React 19 + Vite, Material UI for components, Recharts for the two charts. Setup for the whole app
is in the [README at the repository root](../README.md).

## Commands

```bash
npm ci            # install the exact versions in package-lock.json
npm run dev       # http://localhost:5173 (the back end only accepts this origin)
npm test          # Vitest suite
npm run lint      # oxlint
npm run build     # production build in dist/
```

Copy `env.example` to `.env`. Set `VITE_USE_MOCK=true` to run without the back end; the mock
(`src/mocks/mockApi.js`) follows `backend/API.md`. Type `!error:SERVER_BUSY` (or any error code)
into the text box to see an error state.

## Layout

```
img/
  AI detector logo.png   original team logo
  Tab logo.png           original magnifier mark
  logo-header.png        the logo trimmed for the header
  tab-icon.png           the mark on a white tile for the browser tab
src/
  main.jsx               entry: theme, error boundary, router
  App.jsx                header, routes, footer
  theme.js               one theme: colours, type scale, component defaults
  api.js                 every call to the back end: timeout, error mapping, mock switch
  errors.js              API error codes turned into plain-language messages
  validation.js          front-end input checks (the back end repeats them for security)
  verdict.js             verdict labels and the screen-reader sentence
  pages/
    Detector.jsx         input, result, charts and session history
    About.jsx            how it works, accuracy, features, limits (from GET /api/v1/model)
    NotFound.jsx         page for addresses that do not exist
  components/
    InputPanel.jsx       paste or upload, with validation beside each field
    ResultCard.jsx       verdict, score and 95% range
    SentenceText.jsx     the text with each sentence shaded by score
    ErrorBoundary.jsx    fallback page if anything fails while drawing
  charts/
    SentenceChart.jsx    "Which parts look generated?" score per sentence; select a bar to find it
    SessionChart.jsx     "How does this compare with your other checks?" filter and reopen checks
  mocks/mockApi.js       fake back end for development and tests
  __tests__/             Vitest tests (ui.test.jsx renders components in jsdom)
```

## Design decisions

- **Result beside the input** on screens 900px and wider, so the verdict shows without scrolling;
  stacked on a phone.
- **Blue for human, orange for AI.** The pair passes a colour-blind check that green and orange
  failed; every colour also comes with a word, an icon, a shape or an underline.
- **User text is only ever rendered as text.** The highlights are `<span>`s built from the API's
  sentence offsets, never `dangerouslySetInnerHTML`.
- **Icons** are Google Material Icons through `@mui/icons-material` (robot for AI, person for
  human, question mark for uncertain), so a verdict never relies on colour alone.
- **Session history lives in React state in App.jsx**, so it survives moving to About and back.
  Nothing is stored in the browser or sent anywhere.
