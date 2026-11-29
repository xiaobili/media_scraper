import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import CapabilityChips from "@/components/base/CapabilityChips.vue";
import ReadOnlyBadge from "@/components/base/ReadOnlyBadge.vue";
import RelativeTime from "@/components/base/RelativeTime.vue";
import SourceStatus from "@/components/base/SourceStatus.vue";
import StatusBadge from "@/components/base/StatusBadge.vue";
import type { Source } from "@/domain/source";
import { formatDateTime } from "@/lib/format";
import { i18n } from "@/i18n";

const source: Source = {
  id: 1,
  name: "本地",
  type: "local",
  base_path: "/media",
  base_url: null,
  auth_mode: null,
  username: null,
  capabilities: {
    can_list: true,
    can_write: true,
    can_upload: true,
    driver: "local",
    checked_at_ms: 1,
    reason: null,
  },
  writable: true,
  last_checked_at_ms: 1,
  last_error: null,
  created_at_ms: 1,
  updated_at_ms: 1,
};

describe("StatusBadge", () => {
  it("renders text and tone", () => {
    const wrapper = mount(StatusBadge, {
      props: { tone: "success", label: "可写" },
    });
    expect(wrapper.text()).toContain("可写");
    expect(wrapper.get('[data-tone="success"]')).toBeTruthy();
  });

  it("maps every tone to a literal daisyUI badge class", () => {
    const success = mount(StatusBadge, {
      props: { tone: "success", label: "正常" },
    });
    expect(success.classes()).toContain("badge-success");

    const danger = mount(StatusBadge, {
      props: { tone: "danger", label: "失败" },
    });
    expect(danger.classes()).toContain("badge-error");
  });
});

describe("ReadOnlyBadge", () => {
  it("shows writable and read-only with the reason in title", () => {
    const writable = mount(ReadOnlyBadge, {
      props: { writable: true },
      global: { plugins: [i18n] },
    });
    expect(writable.text()).toContain("可写");

    const readOnly = mount(ReadOnlyBadge, {
      props: { writable: false, reason: "驱动只读" },
      global: { plugins: [i18n] },
    });
    expect(readOnly.text()).toContain("只读");
    expect(readOnly.get("[title]").attributes("title")).toContain("驱动只读");
  });
});

describe("CapabilityChips", () => {
  it("renders all capabilities and marks unavailable ones", () => {
    const wrapper = mount(CapabilityChips, {
      props: {
        capabilities: {
          can_list: true,
          can_write: false,
          can_upload: false,
          driver: "openlist",
          checked_at_ms: 1,
          reason: "read-only",
        },
      },
      global: { plugins: [i18n] },
    });

    expect(wrapper.text()).toContain("列出");
    expect(wrapper.text()).toContain("写");
    expect(wrapper.text()).toContain("上传");
    expect(wrapper.text()).toContain("openlist");
    expect(wrapper.findAll('[aria-disabled="true"]')).toHaveLength(2);
    expect(wrapper.findAll(".badge")).toHaveLength(3);
  });
});

describe("SourceStatus", () => {
  it("renders writable, read-only, untested and error states", () => {
    const writable = mount(SourceStatus, {
      props: { source },
      global: { plugins: [i18n] },
    });
    expect(writable.text()).toContain("可写");

    const readOnly = mount(SourceStatus, {
      props: {
        source: {
          ...source,
          writable: false,
          capabilities: { ...source.capabilities, reason: "只读驱动" },
        },
      },
      global: { plugins: [i18n] },
    });
    expect(readOnly.text()).toContain("只读");
    expect(readOnly.text()).toContain("只读驱动");

    const untested = mount(SourceStatus, {
      props: { source: { ...source, writable: false, last_checked_at_ms: null } },
      global: { plugins: [i18n] },
    });
    expect(untested.text()).toContain("未检测");

    const failed = mount(SourceStatus, {
      props: {
        source: {
          ...source,
          writable: false,
          last_error: "连接超时",
          capabilities: { ...source.capabilities, can_list: false },
        },
      },
      global: { plugins: [i18n] },
    });
    expect(failed.text()).toContain("连接失败");
    expect(failed.text()).toContain("连接超时");

    const downgraded = mount(SourceStatus, {
      props: {
        source: {
          ...source,
          writable: true,
          capabilities: { ...source.capabilities, can_write: false },
        },
      },
      global: { plugins: [i18n] },
    });
    expect(downgraded.text()).toContain("只读");
    expect(downgraded.text()).toContain("未通过写入预检");
  });
});

describe("RelativeTime", () => {
  it("renders never, minutes and dates", () => {
    const never = mount(RelativeTime, {
      props: { ms: null },
      global: { plugins: [i18n] },
    });
    expect(never.text()).toContain("从未");

    const minutes = mount(RelativeTime, {
      props: { ms: Date.now() - 5 * 60_000 },
      global: { plugins: [i18n] },
    });
    expect(minutes.text()).toContain("5 分钟前");

    const old = Date.now() - 30 * 86_400_000;
    const date = mount(RelativeTime, { props: { ms: old }, global: { plugins: [i18n] } });
    expect(date.text()).toContain(formatDateTime(old));
  });
});
