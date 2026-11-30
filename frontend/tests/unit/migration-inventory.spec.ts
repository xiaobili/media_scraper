import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const MIGRATED = [
  "src/components/media/SeriesRow.vue",
  "src/components/media/ReviewQueue.vue",
  "src/pages/ReviewPage.vue",
  "src/components/media/PosterFrame.vue",
  "src/components/media/ConfidenceMeter.vue",
  "src/components/media/CandidateCard.vue",
  "src/components/media/FileTable.vue",
  "src/components/media/SeasonBlock.vue",
  "src/components/media/ReviewSelectionStrip.vue",
  "src/components/media/CandidatePanel.vue",
  "src/components/media/ReviewStateFilter.vue",
  "src/components/media/SeriesDetailPanel.vue",
  "src/pages/ReviewEntryPage.vue",
  "src/components/plans/PlanSummaryBar.vue",
  "src/components/plans/PlanActionBar.vue",
  "src/components/plans/ConfirmArm.vue",
  "src/pages/PlanDetailPage.vue",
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
