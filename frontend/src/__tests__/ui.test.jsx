// @vitest-environment jsdom
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import App from "../App";
import ErrorBoundary from "../components/ErrorBoundary";
import InputPanel from "../components/InputPanel";
import SentenceText from "../components/SentenceText";
import SentenceChart from "../charts/SentenceChart";

// Component tests: what the user sees and can do, rendered in a fake browser (jsdom)

// jsdom has no ResizeObserver, which Recharts needs
globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} };

afterEach(() => { cleanup(); vi.restoreAllMocks(); });

describe("pages", () => {
  it("shows the not-found page for an unknown address", () => {
    render(<MemoryRouter initialEntries={["/no-such-page"]}><App /></MemoryRouter>);
    expect(screen.getByRole("heading", { name: "Page not found" })).toBeTruthy();
  });

  it("shows a fallback with Try again instead of a blank screen", () => {
    vi.spyOn(console, "error").mockImplementation(() => {}); // React logs the caught error
    const Broken = () => { throw new Error("boom"); };
    render(<ErrorBoundary><Broken /></ErrorBoundary>);
    expect(screen.getByRole("heading", { name: "Something went wrong" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy();
  });
});

describe("input panel", () => {
  it("blocks an empty submit and says why beside the field", () => {
    const onSubmit = vi.fn();
    render(<InputPanel onSubmit={onSubmit} />);
    fireEvent.click(screen.getByRole("button", { name: "Check for AI" }));
    expect(onSubmit).not.toHaveBeenCalled();
    expect(screen.getByText("Enter some text to check.")).toBeTruthy();
  });

  it("warns under 25 words but still lets the user check", () => {
    const onSubmit = vi.fn();
    render(<InputPanel onSubmit={onSubmit} />);
    fireEvent.change(screen.getByLabelText("Text to check"), { target: { value: "only a few words" } });
    expect(screen.getByText(/Only 4 words/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Check for AI" }));
    expect(onSubmit).toHaveBeenCalledWith({ kind: "text", value: "only a few words" });
  });

  it("rejects a file type the back end does not accept", () => {
    const onSubmit = vi.fn();
    const { container } = render(<InputPanel onSubmit={onSubmit} />);
    fireEvent.click(screen.getByRole("tab", { name: "Upload file" }));
    const input = container.querySelector('input[type="file"]');
    fireEvent.change(input, { target: { files: [new File(["MZ"], "setup.exe")] } });
    expect(screen.getByText(/\.exe files are not supported/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Check for AI" }));
    expect(onSubmit).not.toHaveBeenCalled();
  });
});

describe("sentence chart and text", () => {
  const sentences = [
    { index: 0, start: 0, end: 4, text: "One.", probability: 0.2 },
    { index: 1, start: 5, end: 9, text: "Two.", probability: 0.9 },
    { index: 2, start: 10, end: 16, text: "Three.", probability: 0.7 },
  ];

  // The page owns the selected sentence, so the test holds it the same way
  function Harness({ onSelect }) {
    const [selected, setSelected] = useState(null);
    return (
      <SentenceChart
        sentences={sentences}
        selected={selected}
        onSelect={(i, opts) => { setSelected(i); onSelect(i, opts); }}
      />
    );
  }

  it("moves with the arrow keys and jumps to the sentence with Enter", () => {
    const onSelect = vi.fn();
    render(<Harness onSelect={onSelect} />);
    const chart = screen.getByRole("group", { name: /Sentence scores chart/ });
    fireEvent.keyDown(chart, { key: "ArrowRight" });
    fireEvent.keyDown(chart, { key: "ArrowRight" });
    expect(screen.getByText(/Sentence 2: 90% AI/)).toBeTruthy();
    fireEvent.keyDown(chart, { key: "Enter" });
    expect(onSelect).toHaveBeenLastCalledWith(1, { scroll: true });
  });

  it("counts the sentences that read as AI", () => {
    render(<SentenceText scoredText="One. Two. Three." sentences={sentences} />);
    expect(screen.getByText(/2 of 3 sentences read as AI/)).toBeTruthy();
  });
});
