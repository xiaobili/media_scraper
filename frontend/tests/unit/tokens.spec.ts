import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const css = readFileSync(resolve(process.cwd(), "src/styles/tokens.css"), "utf8");

type Tokens = Record<string, string>;

function parseBlock(selectorPart: string): Tokens {
  const blocks = [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)];
  const block = blocks.find((match) => match[1]?.includes(selectorPart) ?? false);
  if (!block) throw new Error(`missing token block: ${selectorPart}`);
  const tokens: Tokens = {};
  for (const declaration of (block[2] ?? "").split(";")) {
    const index = declaration.indexOf(":");
    if (index === -1) continue;
    const name = declaration.slice(0, index).trim();
    const value = declaration.slice(index + 1).trim();
    if (name.startsWith("--")) tokens[name] = value;
  }
  return tokens;
}

function luminance(hex: string): number {
  const value = hex.replace("#", "");
  const channels = [0, 2, 4].map(
    (offset) => Number.parseInt(value.slice(offset, offset + 2), 16) / 255,
  );
  const linear = channels.map((channel) =>
    channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4,
  );
  return 0.2126 * linear[0]! + 0.7152 * linear[1]! + 0.0722 * linear[2]!;
}

function contrast(foreground: string, background: string): number {
  const a = luminance(foreground);
  const b = luminance(background);
  const [high, low] = a > b ? [a, b] : [b, a];
  return (high + 0.05) / (low + 0.05);
}

const REQUIRED = [
  "--bg",
  "--surface-1",
  "--surface-2",
  "--line",
  "--text",
  "--text-muted",
  "--text-faint",
  "--accent",
  "--accent-ink",
  "--info",
  "--success",
  "--warning",
  "--danger",
] as const;

const dark = parseBlock(":root");
const light = parseBlock('[data-theme="light"]');

describe.each([
  ["dark", dark],
  ["light", light],
])("%s tokens", (_name, tokens) => {
  it("defines every required color token as a hex value", () => {
    for (const token of REQUIRED) {
      expect(tokens[token], token).toMatch(/^#[0-9a-f]{6}$/i);
    }
  });

  it("keeps body and secondary text at WCAG AA on every surface", () => {
    for (const surface of ["--bg", "--surface-1", "--surface-2"]) {
      expect(
        contrast(tokens["--text"]!, tokens[surface]!),
        `--text on ${surface}`,
      ).toBeGreaterThanOrEqual(4.5);
      expect(
        contrast(tokens["--text-muted"]!, tokens[surface]!),
        `--text-muted on ${surface}`,
      ).toBeGreaterThanOrEqual(4.5);
      expect(
        contrast(tokens["--text-faint"]!, tokens[surface]!),
        `--text-faint on ${surface}`,
      ).toBeGreaterThanOrEqual(4.5);
    }
  });

  it("keeps action and status colors at WCAG AA", () => {
    for (const token of ["--info", "--success", "--warning", "--danger"]) {
      expect(contrast(tokens[token]!, tokens["--bg"]!), `${token} on --bg`).toBeGreaterThanOrEqual(
        4.5,
      );
    }
    expect(
      contrast(tokens["--accent-ink"]!, tokens["--accent"]!),
      "--accent-ink on --accent",
    ).toBeGreaterThanOrEqual(4.5);
  });
});
