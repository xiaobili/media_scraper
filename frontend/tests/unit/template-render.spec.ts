import { describe, expect, it } from "vitest";
import {
  DEFAULT_TEMPLATES,
  MULTI_EPISODE_TEMPLATES,
  chooseTemplate,
  findUnknownVariables,
  renderTemplate,
  truncateUtf8,
} from "@/lib/template-render";

const base = {
  title: "绝命毒师",
  originalTitle: "Breaking Bad",
  year: 2008,
  season: 1,
  episode: 7,
  episodeEnd: null,
  episodeTitle: "试播集",
  quality: "1080p",
  source: "WEB-DL",
  group: "GROUP",
  ext: ".mkv",
};

describe("template renderer parity", () => {
  it("renders the default tv rename template", () => {
    expect(renderTemplate(DEFAULT_TEMPLATES.rename_in_place.tv, base)).toBe(
      "绝命毒师 - S01E07 - 试播集.mkv",
    );
  });

  it("renders the default movie archive template", () => {
    expect(
      renderTemplate(DEFAULT_TEMPLATES.archive.movie, {
        ...base,
        episode: null,
        episodeTitle: null,
      }),
    ).toBe("绝命毒师 (2008)/绝命毒师 (2008).mkv");
  });

  it("collapses empty values and dangling separators", () => {
    expect(
      renderTemplate("{title} - {quality} - {source}{ext}", {
        ...base,
        quality: null,
        source: null,
      }),
    ).toBe("绝命毒师.mkv");
  });

  it("replaces slash and backslash in values", () => {
    expect(renderTemplate("{title}{ext}", { ...base, title: "A/B\\C" })).toBe(
      "A B C.mkv",
    );
  });

  it("replaces illegal filename characters", () => {
    expect(renderTemplate("{title}{ext}", { ...base, title: 'A:B*C?D"E<F>G|H' })).toBe(
      "A B C D E F G H.mkv",
    );
  });

  it("pads numeric placeholders and leaves non-numeric values alone", () => {
    expect(renderTemplate("S{season:02}E{episode:03}", base)).toBe("S01E007");
    expect(renderTemplate("{episode_title:02}", base)).toBe("试播集");
  });

  it("renders multi-episode defaults with episode_end", () => {
    expect(
      renderTemplate(MULTI_EPISODE_TEMPLATES.rename_in_place, {
        ...base,
        episode: 1,
        episodeEnd: 2,
      }),
    ).toBe("绝命毒师 - S01E01-E02 - 试播集.mkv");
  });

  it("truncates each path segment to 255 UTF-8 bytes without breaking a character", () => {
    const long = "剧".repeat(200);
    const result = renderTemplate("{title}{ext}", { ...base, title: long });
    expect(new TextEncoder().encode(result).length).toBeLessThanOrEqual(255);
    expect(result).toBe("剧".repeat(85));
  });

  it("chooses the custom template, then the media default", () => {
    expect(
      chooseTemplate(
        { rename_in_place: { tv: "{title}{ext}" } },
        "rename_in_place",
        "tv",
        false,
      ),
    ).toBe("{title}{ext}");
    expect(chooseTemplate({}, "rename_in_place", "anime", false)).toBe(
      DEFAULT_TEMPLATES.rename_in_place.anime,
    );
    expect(chooseTemplate({}, "archive", "tv", true)).toBe(
      MULTI_EPISODE_TEMPLATES.archive,
    );
  });

  it("finds unknown variables and truncates UTF-8 safely", () => {
    expect(findUnknownVariables("{title}{bogus}{season:02}")).toEqual(["bogus"]);
    expect(truncateUtf8("剧".repeat(100), 4)).toBe("剧");
  });
});
