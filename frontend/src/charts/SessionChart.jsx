import { useState } from "react";
import {
  CartesianGrid, ErrorBar, ReferenceLine, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis,
} from "recharts";
import {
  Box, Button, Card, CardContent, Chip, Stack, Table, TableBody, TableCell, TableHead, TableRow,
  ToggleButton, ToggleButtonGroup, Typography,
} from "@mui/material";
import { colors } from "../theme";
import { VERDICT_LABELS } from "../verdict";

// Chart 2: "How does this result compare with my other checks?"
// Every check from this session (kept in React state only, never stored) as a point with its 95% range.

// One colour and one shape per verdict, so the legend never relies on colour alone
const SERIES = [
  { verdict: "ai", color: colors.ai, shape: "circle" },
  { verdict: "human", color: colors.human, shape: "square" },
  { verdict: "uncertain", color: colors.uncertain, shape: "diamond" },
];

const pct = (p) => Math.round(p * 100);
const hideOnPhone = { display: { xs: "none", sm: "table-cell" } };
// "1px" as a string: in MUI sx a bare 1 means 100%, which made this hidden label stretch the table
const visuallyHidden = { position: "absolute", width: "1px", height: "1px", overflow: "hidden", clip: "rect(0 0 0 0)", whiteSpace: "nowrap" };

function CheckTooltip({ active, payload }) {
  if (!active || !payload?.length) return null;
  const d = payload[0].payload;
  return (
    <Box sx={{ bgcolor: "background.paper", border: 1, borderColor: "divider", borderRadius: 1, p: 1, maxWidth: 260 }}>
      <Typography variant="body2" sx={{ fontWeight: 600 }}>
        Check {d.n}: {d.score}% AI
      </Typography>
      <Typography variant="body2" color="text.secondary">
        {VERDICT_LABELS[d.verdict]} · range {d.low}% to {d.high}%
      </Typography>
      <Typography variant="body2" color="text.secondary">{d.label}</Typography>
    </Box>
  );
}

export default function SessionChart({ checks, currentId, onOpen }) {
  const [kind, setKind] = useState("all"); // all, text, file
  const [verdicts, setVerdicts] = useState(["ai", "human", "uncertain"]);

  // Filter the checks, then shape them for the chart
  const rows = checks
    .filter((c) => (kind === "all" || c.kind === kind) && verdicts.includes(c.result.verdict))
    .map((c) => {
      const score = pct(c.result.probability);
      const low = pct(c.result.ci_low);
      const high = pct(c.result.ci_high);
      // ErrorBar wants the distance below and above the point
      return { id: c.id, n: c.n, label: c.label, kind: c.kind, verdict: c.result.verdict, score, low, high, err: [score - low, high - score] };
    });

  function toggleVerdict(v) {
    setVerdicts((list) => (list.includes(v) ? list.filter((x) => x !== v) : [...list, v]));
  }

  return (
    <Card component="section" aria-labelledby="session-chart-heading">
      <CardContent>
        <Stack spacing={2}>
          {/* Title */}
          <Box>
            <Typography id="session-chart-heading" variant="h2">
              How does this compare with your other checks?
            </Typography>
            <Typography color="text.secondary" sx={{ mt: 0.5 }}>
              Every check from this visit, with its likely range. Select a point or a row to open that result. Nothing
              is saved after you close the page.
            </Typography>
          </Box>

          {/* Filters: input type and verdict, in one row */}
          <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap alignItems="center">
            <ToggleButtonGroup size="small" exclusive value={kind} onChange={(_, v) => v && setKind(v)} aria-label="Input type">
              <ToggleButton value="all">All</ToggleButton>
              <ToggleButton value="text">Pasted text</ToggleButton>
              <ToggleButton value="file">Files</ToggleButton>
            </ToggleButtonGroup>
            {SERIES.map((s) => {
              const on = verdicts.includes(s.verdict);
              return (
                <Chip
                  key={s.verdict}
                  label={VERDICT_LABELS[s.verdict]}
                  onClick={() => toggleVerdict(s.verdict)}
                  variant={on ? "filled" : "outlined"}
                  aria-pressed={on}
                  icon={<Swatch color={s.color} shape={s.shape} />}
                  sx={{ "& .MuiChip-icon": { ml: 1 } }}
                />
              );
            })}
          </Stack>

          {/* The chart */}
          <Box sx={{ height: 240 }} aria-hidden="true">
            {rows.length === 0 ? (
              <Typography color="text.secondary" sx={{ pt: 4, textAlign: "center" }}>
                No checks match these filters.
              </Typography>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <ScatterChart margin={{ top: 8, right: 16, bottom: 20, left: 0 }}>
                  <CartesianGrid vertical={false} stroke="#e5e5e5" />
                  <XAxis
                    type="number"
                    dataKey="n"
                    domain={[0.5, Math.max(checks.length, 1) + 0.5]}
                    allowDecimals={false}
                    ticks={checks.map((c) => c.n)}
                    tickLine={false}
                    tick={{ fontSize: 12 }}
                    label={{ value: "Check number", position: "insideBottom", offset: -12, fontSize: 12 }}
                  />
                  <YAxis
                    type="number"
                    dataKey="score"
                    domain={[0, 100]}
                    ticks={[0, 25, 50, 75, 100]}
                    tickFormatter={(v) => `${v}%`}
                    tickLine={false}
                    axisLine={false}
                    width={60}
                    label={{ value: "AI score", angle: -90, position: "insideLeft", offset: 8, style: { textAnchor: "middle", fontSize: 12 } }}
                    tick={{ fontSize: 12 }}
                  />
                  <Tooltip content={<CheckTooltip />} cursor={false} />
                  <ReferenceLine y={50} stroke="#1f2933" strokeDasharray="4 3" />
                  {SERIES.map((s) => (
                    <Scatter
                      key={s.verdict}
                      name={VERDICT_LABELS[s.verdict]}
                      data={rows.filter((r) => r.verdict === s.verdict)}
                      fill={s.color}
                      shape={s.shape}
                      cursor="pointer"
                      isAnimationActive={false}
                      onClick={(point) => onOpen(point.payload?.id ?? point.id)}
                    >
                      <ErrorBar dataKey="err" direction="y" width={6} stroke={s.color} strokeWidth={2} isAnimationActive={false} />
                    </Scatter>
                  ))}
                </ScatterChart>
              </ResponsiveContainer>
            )}
          </Box>

          {/* The same checks as a table: keyboard and screen-reader access to every point */}
          {rows.length > 0 && (
            <Box sx={{ overflowX: "auto", position: "relative" }}>
              <Table size="small" aria-label="Checks this session" sx={{ "& td, & th": { px: { xs: 1, sm: 2 } } }}>
                <TableHead>
                  <TableRow sx={{ "& th": { color: "text.secondary", fontWeight: 400 } }}>
                    <TableCell component="th">Check</TableCell>
                    <TableCell component="th" sx={hideOnPhone}>Verdict</TableCell>
                    <TableCell component="th" sx={{ textAlign: "right" }}>AI score</TableCell>
                    <TableCell component="th"><Box component="span" sx={visuallyHidden}>Action</Box></TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {[...rows].reverse().map((r) => (
                    <TableRow key={r.id} selected={r.id === currentId}>
                      {/* number and input on one cell; on a phone the verdict joins them as a second line */}
                      <TableCell sx={{ maxWidth: { xs: 150, sm: 260 } }}>
                        <Typography variant="body2" sx={{ fontWeight: 600 }}>Check {r.n}</Typography>
                        <Typography variant="body2" color="text.secondary" sx={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                          {r.label}
                        </Typography>
                        <Typography variant="body2" color="text.secondary" sx={{ display: { xs: "block", sm: "none" } }}>
                          {VERDICT_LABELS[r.verdict]}
                        </Typography>
                      </TableCell>
                      <TableCell sx={{ ...hideOnPhone, whiteSpace: "nowrap" }}>{VERDICT_LABELS[r.verdict]}</TableCell>
                      <TableCell sx={{ textAlign: "right", fontVariantNumeric: "tabular-nums", whiteSpace: "nowrap" }}>
                        {r.score}%
                        <Typography component="span" variant="body2" color="text.secondary" sx={{ display: { xs: "block", sm: "inline" } }}>
                          {" "}({r.low}–{r.high})
                        </Typography>
                      </TableCell>
                      <TableCell sx={{ textAlign: "right" }}>
                        {r.id === currentId ? (
                          <Typography variant="body2" color="text.secondary">Showing</Typography>
                        ) : (
                          <Button size="small" onClick={() => onOpen(r.id)} aria-label={`Open check ${r.n}`}>
                            Open
                          </Button>
                        )}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </Box>
          )}
        </Stack>
      </CardContent>
    </Card>
  );
}

// Small legend mark drawn in the same shape as the chart point
function Swatch({ color, shape }) {
  const common = { width: 10, height: 10, bgcolor: color };
  if (shape === "circle") return <Box sx={{ ...common, borderRadius: "50%" }} />;
  if (shape === "diamond") return <Box sx={{ ...common, transform: "rotate(45deg) scale(0.85)" }} />;
  return <Box sx={common} />;
}
