import { describe, it, expect } from "vitest";
import { validateFile, getExtension, MAX_FILE_BYTES } from "../validation";

const f = (name, size = 100) => ({ name, size });

describe("getExtension", () => {
  it("lowercases and takes the last extension", () => {
    expect(getExtension("Essay.PDF")).toBe(".pdf");
    expect(getExtension("a.pdf.exe")).toBe(".exe");
    expect(getExtension("noext")).toBe("");
  });
});

describe("validateFile", () => {
  it.each([".txt", ".md", ".html", ".htm", ".docx", ".pdf", ".png", ".jpg", ".jpeg"])("accepts %s", (ext) => {
    expect(validateFile(f(`file${ext}`))).toBeNull();
  });
  it("accepts uppercase extensions", () => expect(validateFile(f("ESSAY.DOCX"))).toBeNull());
  it("rejects other types", () => expect(validateFile(f("virus.exe"))).toMatch(/\.exe files are not supported/));
  it("rejects double extensions that end badly", () => expect(validateFile(f("report.pdf.exe"))).not.toBeNull());
  it("rejects no extension", () => expect(validateFile(f("README"))).toMatch(/no extension/));
  it("rejects empty files", () => expect(validateFile(f("a.txt", 0))).toBe("This file is empty."));
  it("accepts exactly 2 MB", () => expect(validateFile(f("a.pdf", MAX_FILE_BYTES))).toBeNull());
  it("uses the server's 2,000,000-byte limit, not 2 MiB", () => {
    expect(MAX_FILE_BYTES).toBe(2_000_000);
    expect(validateFile(f("a.pdf", 2_050_000))).toMatch(/2 MB or smaller/); // would have passed with 2 * 1024 * 1024
  });
  it("rejects just over 2 MB", () => expect(validateFile(f("a.pdf", MAX_FILE_BYTES + 1))).toMatch(/2 MB or smaller/));
  it("checks type before size", () => expect(validateFile(f("a.exe", MAX_FILE_BYTES + 1))).toMatch(/not supported/));
});
