import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const html = readFileSync(resolve(process.cwd(), "index.html"), "utf8");
const head = html.slice(0, html.indexOf('<script type="module"'));

describe("theme bootstrap", () => {
  it("sets the daisy theme in the document head before the app module runs", () => {
    expect(head).toContain('localStorage.getItem("ms.theme")');
    expect(head).toContain("prefers-color-scheme: dark");
    expect(head).toContain("ms-dark");
    expect(head).toContain("ms-light");
  });
});
