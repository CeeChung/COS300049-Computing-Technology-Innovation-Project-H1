import { useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Box, Card, CardContent, Slider, Stack, Typography } from "@mui/material";
import { colors } from "../theme";

// Chart 1: "Which parts of this text look generated?"
// One bar per sentence in reading order. Click a bar (or use the arrow keys) to jump to that sentence.

const toPct = (p) => Math.round(p * 100);
const snippet = (text) => (text.length > 80 ? `${text.slice(0, 80)}…` : text);

// Tooltip: sentence number, score and the start of the sentence
function SentenceTooltip({ active, payload }) {
  if (!active || !payload?.length) return null;
  const d = payload[0].payload;
  return (
    <Box sx={{ bgcolor: "background.paper", border: 1, borderColor: "divider", borderRadius: 1, p: 1, maxWidth: 260 }}>
      <Typography variant="body2" sx={{ fontWeight: 600 }}>
        Sentence {d.n}: {d.score}% AI
      </Typography>
      <Typography variant="body2" color="text.secondary">{snippet(d.text)}</Typography>
    </Box>
  );
}

export default function SentenceChart({ sentences, selected, onSelect }) {
  const [minScore, setMinScore] = useState(0);

  // Data: keep each sentence's original index so the text view can find it
  const data = sentences
    .map((s, i) => ({ i, n: i + 1, score: toPct(s.probability), text: s.text }))
    .filter((d) => d.score >= minScore);

  // Keyboard: left/right moves between the visible bars, Enter jumps to the sentence
  function handleKeyDown(event) {
    if (data.length === 0) return;
    const pos = data.findIndex((d) => d.i === selected);
    if (event.key === "ArrowRight" || event.key === "ArrowLeft") {
      event.preventDefault();
      const step = event.key === "ArrowRight" ? 1 : -1;
      const next = pos === -1 ? 0 : Math.min(Math.max(pos + step, 0), data.length - 1);
      onSelect(data[next].i, { scroll: false });
    }
    if ((event.key === "Enter" || event.key === " ") && pos !== -1) {
      event.preventDefault();
      onSelect(data[pos].i, { scroll: true });
    }
  }

  const current = sentences[selected];

  return (
    <Card component="section" aria-labelledby="sentence-chart-heading">
      <CardContent>
        <Stack spacing={2}>
          {/* Title and legend */}
          <Box>
            <Typography id="sentence-chart-heading" variant="h2">
              Which parts look generated?
            </Typography>
            <Typography color="text.secondary" sx={{ mt: 0.5 }}>
              AI score for each sentence, in reading order. Select a bar to find that sentence in the text.
            </Typography>
          </Box>
          <Stack direction="row" spacing={2} flexWrap="wrap" useFlexGap aria-hidden="true">
            <LegendItem color={colors.ai} label="Reads as AI (50% or more)" />
            <LegendItem color={colors.human} label="Reads as human" />
            <Stack direction="row" spacing={1} alignItems="center">
              <Box sx={{ width: 16, borderTop: "2px dashed", borderColor: "text.primary" }} />
              <Typography variant="body2" color="text.secondary">50% line</Typography>
            </Stack>
          </Stack>

          {/* Filter: hide sentences below a chosen score */}
          <Box sx={{ px: 1, maxWidth: 360 }}>
            <Typography id="min-score-label" variant="body2">
              Show sentences scoring at least <strong>{minScore}%</strong>
            </Typography>
            <Slider
              value={minScore}
              onChange={(_, v) => setMinScore(v)}
              step={10}
              min={0}
              max={90}
              marks
              aria-labelledby="min-score-label"
              valueLabelDisplay="auto"
              valueLabelFormat={(v) => `${v}%`}
            />
          </Box>

          {/* The chart: focusable so it works from the keyboard */}
          <Box
            tabIndex={0}
            role="group"
            aria-label={`Sentence scores chart, ${data.length} of ${sentences.length} sentences shown. Use left and right arrow keys to move, Enter to find the sentence in the text.`}
            onKeyDown={handleKeyDown}
            sx={{ height: 240, borderRadius: 1, "&:focus-visible": { outline: "3px solid", outlineColor: "text.primary", outlineOffset: 2 } }}
          >
            {data.length === 0 ? (
              <Typography color="text.secondary" sx={{ pt: 4, textAlign: "center" }}>
                No sentences score {minScore}% or more. Lower the filter to see them.
              </Typography>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data} margin={{ top: 8, right: 8, bottom: 20, left: 0 }} barCategoryGap={2}>
                  <CartesianGrid vertical={false} stroke="#e5e5e5" />
                  <XAxis
                    dataKey="n"
                    tickLine={false}
                    tick={{ fontSize: 12 }}
                    label={{ value: "Sentence", position: "insideBottom", offset: -12, fontSize: 12 }}
                  />
                  <YAxis
                    domain={[0, 100]}
                    ticks={[0, 25, 50, 75, 100]}
                    tickFormatter={(v) => `${v}%`}
                    tickLine={false}
                    axisLine={false}
                    width={60}
                    label={{ value: "AI score", angle: -90, position: "insideLeft", offset: 8, style: { textAnchor: "middle", fontSize: 12 } }}
                    tick={{ fontSize: 12 }}
                  />
                  <Tooltip content={<SentenceTooltip />} cursor={{ fill: "rgba(31, 41, 51, 0.06)" }} />
                  <ReferenceLine y={50} stroke="#1f2933" strokeDasharray="4 3" />
                  <Bar dataKey="score" radius={[4, 4, 0, 0]} maxBarSize={36} isAnimationActive={false} onClick={(d) => onSelect(d.i, { scroll: true })} cursor="pointer">
                    {data.map((d) => (
                      <Cell
                        key={d.i}
                        fill={d.score >= 50 ? colors.ai : colors.human}
                        // the selected bar gets a dark outline so it stands out without changing colour
                        stroke={d.i === selected ? "#1f2933" : "none"}
                        strokeWidth={2}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            )}
          </Box>

          {/* What is selected, read out for screen readers too */}
          <Typography variant="body2" aria-live="polite" sx={{ minHeight: 20 }}>
            {current ? `Sentence ${selected + 1}: ${toPct(current.probability)}% AI — “${snippet(current.text)}”` : ""}
          </Typography>
        </Stack>
      </CardContent>
    </Card>
  );
}

function LegendItem({ color, label }) {
  return (
    <Stack direction="row" spacing={1} alignItems="center">
      <Box sx={{ width: 12, height: 12, borderRadius: "2px", bgcolor: color }} />
      <Typography variant="body2" color="text.secondary">{label}</Typography>
    </Stack>
  );
}
