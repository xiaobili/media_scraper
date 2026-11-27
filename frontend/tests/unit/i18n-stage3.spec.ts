import { describe, expect, it } from "vitest";
import { i18n } from "@/i18n";

const t = (key: string): string => (i18n.global.te(key) ? i18n.global.t(key) : key);

describe("stage 3 copy", () => {
  it("defines every stage 3 key", () => {
    for (const key of [
      "nav.review",
      "review.title",
      "review.entryTitle",
      "review.queue",
      "review.searchPlaceholder",
      "review.emptyFilterTitle",
      "review.selectSeries",
      "review.parsed",
      "review.matched",
      "review.scrape",
      "review.clearMatch",
      "review.clearMatchTitle",
      "review.ignore",
      "review.unignore",
      "review.candidates",
      "review.candidateSearch",
      "review.candidateEmpty",
      "review.candidateError",
      "review.candidateLock",
      "review.candidateLockAndScrape",
      "review.candidateManual",
      "review.candidateManualId",
      "review.selectionCheckbox",
      "review.selectionTitle",
      "review.selectionCount",
      "review.selectionPlanEligible",
      "review.batchLimit",
      "review.batchAction",
      "review.batchStop",
      "review.batchFailed",
      "review.batchSummary",
      "review.autoMatch",
      "review.autoMatchTitle",
      "review.mobileBack",
      "review.files",
      "review.fileColumns.file",
      "review.fileColumns.size",
      "review.fileColumns.parseState",
      "seriesState.unmatched",
      "seriesState.low_confidence",
      "seriesState.matched",
      "seriesState.locked",
      "seriesState.ignored",
      "confidence.high",
      "parseState.parsed",
      "indexState.active",
      "dashboard.goReview",
      "library.review",
    ]) {
      expect(t(key), key).not.toBe(key);
    }
  });
});
