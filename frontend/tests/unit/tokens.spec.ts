import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const css = readFileSync(resolve(process.cwd(), "src/styles/app.css"), "utf8");

type Tokens = Record<string, string>;

function parseDeclarations(body: string): Tokens {
  const tokens: Tokens = {};
  for (const declaration of body.split(";")) {
    const index = declaration.indexOf(":");
    if (index === -1) continue;
    const name = declaration.slice(0, index).trim();
    const value = declaration.slice(index + 1).trim();
    if (name.startsWith("--")) tokens[name] = value;
  }
  return tokens;
}

function themeBlock(name: string): Tokens {
  const blocks = [...css.matchAll(/@plugin\s+"daisyui\/theme"\s*\{([^}]*)\}/g)];
  const body = blocks
    .map((match) => match[1] ?? "")
    .find((block) => block.includes(`name: "${name}"`));
  if (!body) throw new Error(`missing theme: ${name}`);
  return parseDeclarations(body);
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
  "--color-base-100",
  "--color-base-200",
  "--color-base-300",
  "--color-base-content",
  "--color-primary",
  "--color-primary-content",
  "--color-secondary",
  "--color-secondary-content",
  "--color-accent",
  "--color-accent-content",
  "--color-neutral",
  "--color-neutral-content",
  "--color-info",
  "--color-info-content",
  "--color-success",
  "--color-success-content",
  "--color-warning",
  "--color-warning-content",
  "--color-error",
  "--color-error-content",
  "--ms-surface-3",
  "--ms-line",
  "--ms-line-strong",
  "--ms-muted",
  "--ms-faint",
  "--ms-accent-hover",
  "--ms-danger-hover",
  "--ms-focus",
  "--ms-grid",
  "--ms-sprocket",
] as const;

const SURFACES = ["--color-base-100", "--color-base-200", "--color-base-300", "--ms-surface-3"];

describe("legacy aliases", () => {
  it("does not keep the legacy variable alias block", () => {
    expect(css).not.toContain("--bg: var(--color-base-100)");
    expect(css).not.toContain("--radius-2");
  });
});

describe.each([["ms-dark"], ["ms-light"]])("%s", (name) => {
  const tokens = themeBlock(name);

  it("defines every required console token as a hex value", () => {
    for (const token of REQUIRED) {
      expect(tokens[token], token).toMatch(/^#[0-9a-f]{6}$/i);
    }
  });

  it("keeps text and secondary text at WCAG AA on every surface", () => {
    for (const surface of SURFACES) {
      for (const foreground of ["--color-base-content", "--ms-muted", "--ms-faint"]) {
        expect(
          contrast(tokens[foreground]!, tokens[surface]!),
          `${foreground} on ${surface}`,
        ).toBeGreaterThanOrEqual(4.5);
      }
    }
  });

  it("keeps status colors at WCAG AA", () => {
    for (const token of ["--color-info", "--color-success", "--color-warning", "--color-error"]) {
      expect(
        contrast(tokens[token]!, tokens["--color-base-100"]!),
        `${token} on --color-base-100`,
      ).toBeGreaterThanOrEqual(4.5);
    }
    expect(
      contrast(tokens["--color-primary-content"]!, tokens["--color-primary"]!),
      "--color-primary-content on --color-primary",
    ).toBeGreaterThanOrEqual(4.5);
  });
});
