import { describe, expect, it } from "vitest";
import { i18n } from "@/i18n";

const t = (key: string): string => (i18n.global.te(key) ? i18n.global.t(key) : key);

describe("stage 1 copy", () => {
  it("defines every stage 1 key", () => {
    for (const key of [
      "nav.libraries",
      "nav.sources",
      "mediaType.tv",
      "mediaType.anime",
      "mediaType.movie",
      "source.title",
      "source.add",
      "source.preflightTitle",
      "source.status.writable",
      "source.status.readOnly",
      "source.status.untested",
      "source.status.error",
      "library.title",
      "library.add",
      "library.stepBasic",
      "library.stepSource",
      "library.stepMetadata",
      "library.stats.series",
      "library.recentTasks",
      "validation.pathAbsolute",
      "taskStatus.failed",
      "planStatus.completed",
      "relative.minutes",
    ]) {
      expect(t(key), key).not.toBe(key);
    }
  });
});
