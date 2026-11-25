import { describe, expect, it } from "vitest";
import { AppError, NETWORK_ERROR_CODE, normalizeError, unwrap } from "@/api/normalize";
import { shouldRetry } from "@/api/query-client";

describe("unwrap", () => {
  it("returns the data field of a success envelope", () => {
    const result = unwrap<{ ok: boolean }>({
      data: { code: 0, data: { ok: true } },
      response: new Response(null, { status: 200 }),
    });
    expect(result).toEqual({ ok: true });
  });

  it("throws an AppError carrying the business code and HTTP status", () => {
    expect(() =>
      unwrap({
        error: { code: 40101, message: "未登录或会话已失效", detail: null },
        response: new Response(null, { status: 401 }),
      }),
    ).toThrowError(
      expect.objectContaining({ code: 40101, httpStatus: 401, message: "未登录或会话已失效" }),
    );
  });

  it("falls back to 50001 when a response has neither data nor error", () => {
    expect(() => unwrap({ response: new Response(null, { status: 500 }) })).toThrowError(
      expect.objectContaining({ code: 50001, httpStatus: 500 }),
    );
  });
});

describe("normalizeError", () => {
  it("passes AppError through", () => {
    const original = new AppError(40301, "无权限", 403);
    expect(normalizeError(original)).toBe(original);
  });

  it("wraps unknown errors as network errors", () => {
    const error = normalizeError(new TypeError("fetch failed"));
    expect(error.code).toBe(NETWORK_ERROR_CODE);
    expect(error.httpStatus).toBe(0);
  });
});

describe("shouldRetry", () => {
  it("stops after two failures", () => {
    expect(shouldRetry(2, new Error("boom"))).toBe(false);
  });

  it("does not retry client errors", () => {
    expect(shouldRetry(0, new AppError(40401, "资源不存在", 404))).toBe(false);
    expect(shouldRetry(0, new AppError(42901, "限速", 429))).toBe(false);
  });

  it("retries network and server errors", () => {
    expect(shouldRetry(0, new AppError(NETWORK_ERROR_CODE, "网络", 0))).toBe(true);
    expect(shouldRetry(0, new AppError(50001, "服务器", 500))).toBe(true);
  });
});
