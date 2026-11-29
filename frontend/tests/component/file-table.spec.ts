import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import FileTable from "@/components/media/FileTable.vue";
import type { MediaFile } from "@/domain/series";
import { i18n } from "@/i18n";

const file: MediaFile = {
  id: 4,
  series_id: 7,
  library_id: 3,
  endpoint_id: 1,
  path: "/tv/Show/Show.S01E01.mkv",
  parent_path: "/tv/Show",
  name: "Show.S01E01.mkv",
  ext: "mkv",
  size_bytes: 1536,
  mtime_ms: 1,
  season_number: 1,
  episode_start: 1,
  episode_end: null,
  episode_title_hint: null,
  quality: null,
  source_tag: null,
  video_codec: null,
  audio_codec: null,
  release_group: null,
  subtitle_language: null,
  version: null,
  parse_state: "parsed",
  parse_confidence: 0.9,
  index_state: "active",
};

describe("FileTable", () => {
  it("renders real rows with size, episode and states", () => {
    const wrapper = mount(FileTable, {
      props: { files: [file] },
      global: { plugins: [i18n] },
    });
    expect(wrapper.get("table").classes()).toEqual(
      expect.arrayContaining(["table", "table-sm"]),
    );
    expect(wrapper.get("[data-testid='file-row-4']").text()).toContain("Show.S01E01.mkv");
    expect(wrapper.text()).toContain("S01E01");
    expect(wrapper.text()).toContain("1.5 KB");
    expect(wrapper.text()).toContain("已解析");
    expect(wrapper.text()).toContain("正常");
    expect(wrapper.text()).not.toContain("null");
  });

  it("shows an honest empty state and no fabricated rows", () => {
    const wrapper = mount(FileTable, {
      props: { files: [] },
      global: { plugins: [i18n] },
    });
    expect(wrapper.findAll("[data-testid^='file-row-']")).toHaveLength(0);
    expect(wrapper.text()).toContain("没有关联的媒体文件");
  });
});
