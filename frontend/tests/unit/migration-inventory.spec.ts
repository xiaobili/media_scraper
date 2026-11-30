import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const MIGRATED = [
  "src/components/media/SeriesRow.vue",
  "src/components/media/ReviewQueue.vue",
  "src/pages/ReviewPage.vue",
] as const;

const LEGACY = /var\(--(?!(ms-|color-))[a-z0-9-]+\)/;

describe.each(MIGRATED)("%s", (file) => {
  const source = readFileSync(resolve(process.cwd(), file), "utf8");

  it("has no scoped style block", () => {
    expect(source).not.toContain("<style");
  });

  it("has no legacy variables", () => {
    expect(source).not.toMatch(LEGACY);
  });
});
