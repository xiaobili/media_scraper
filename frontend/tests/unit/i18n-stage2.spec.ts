import { describe, expect, it } from "vitest";
import { i18n } from "@/i18n";

const t = (key: string): string => (i18n.global.te(key) ? i18n.global.t(key) : key);

describe("stage 2 copy", () => {
  it("defines every stage 2 key", () => {
    for (const key of [
      "nav.tasks",
      "dashboard.workQueue",
      "dashboard.queueEmpty",
      "dashboard.startScan",
      "dashboard.noSourcesTitle",
      "dashboard.noLibrariesTitle",
      "activity.running",
      "activity.runningProgress",
      "activity.runningAndFailed",
      "activity.failed",
      "activity.taskFinished",
      "activity.badge",
      "task.title",
      "task.emptyTitle",
      "task.detailTitle",
      "task.logs",
      "task.noLogs",
      "task.params",
      "task.result",
      "task.cancel",
      "task.retry",
      "task.filters.status",
      "task.pagination",
      "taskProgress.counts",
      "taskProgress.cancelRequested",
      "duration.seconds",
      "duration.minutes",
      "duration.hours",
      "library.scan",
      "library.scanTitle",
      "library.scanIncremental",
      "library.scanFull",
      "library.scanSubpath",
      "library.scanStarted",
    ]) {
      expect(t(key), key).not.toBe(key);
    }
  });
});
