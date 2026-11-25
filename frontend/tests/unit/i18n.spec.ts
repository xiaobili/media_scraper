import { describe, expect, it } from "vitest";
import { translateError } from "@/i18n/errors";
import { i18n } from "@/i18n";

const t = (key: string): string => (i18n.global.te(key) ? i18n.global.t(key) : key);

describe("i18n", () => {
  it("loads the Chinese baseline copy", () => {
    expect(t("app.name")).toBe("媒体库整理与刮削");
    expect(t("auth.setupAction")).toBe("创建管理员");
    expect(t("nav.dashboard")).toBe("仪表盘");
  });

  it("defines a message for every backend business error code", () => {
    for (const code of [40001, 40101, 40301, 40401, 40901, 40902, 42201, 42901, 50001, 50002]) {
      expect(t(`errors.${code}`), String(code)).not.toBe(`errors.${code}`);
    }
    expect(t("errors.network")).not.toBe("errors.network");
  });

  it("translates known codes and falls back for unknown ones", () => {
    expect(translateError(t, 40101, "后端消息")).toBe("登录已失效，请重新登录。");
    expect(translateError(t, 99999, "后端消息")).toBe("后端消息");
  });
});
