import { describe, expect, it } from "vitest";
import {
  createSourceFormSchema,
  sourceSchema,
  toSourcePayload,
  type SourceForm,
} from "@/domain/source";

const source = {
  id: 1,
  name: "本地 NAS",
  type: "local",
  base_path: "/srv/media",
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

const form = (patch: Partial<SourceForm> = {}): SourceForm => ({
  name: "OpenList 主",
  type: "openlist",
  base_path: null,
  base_url: "http://127.0.0.1:5244",
  auth_mode: "token",
  username: null,
  token: "secret",
  password: null,
  strm_base_url: null,
  strm_url_template: null,
  ...patch,
});

describe("source schema", () => {
  it("parses a valid source response", () => {
    expect(sourceSchema.parse(source)).toMatchObject({ name: "本地 NAS", writable: true });
  });

  it("rejects a malformed response", () => {
    expect(() => sourceSchema.parse({ ...source, capabilities: null })).toThrow();
  });
});

describe("source form", () => {
  it("requires base_path for local sources", () => {
    const result = createSourceFormSchema({ editing: false }).safeParse(
      form({ type: "local", base_path: "", base_url: null, auth_mode: null, token: null }),
    );
    expect(result.success).toBe(false);
    expect(result.error?.issues[0]?.path).toEqual(["base_path"]);
  });

  it("requires a token only when creating a token-mode OpenList source", () => {
    expect(createSourceFormSchema({ editing: false }).safeParse(form({ token: "" })).success).toBe(
      false,
    );
    expect(createSourceFormSchema({ editing: true }).safeParse(form({ token: "" })).success).toBe(
      true,
    );
  });

  it("rejects parent traversal in base_path", () => {
    const result = createSourceFormSchema({ editing: false }).safeParse(
      form({
        type: "local",
        base_path: "/srv/../etc",
        base_url: null,
        auth_mode: null,
        token: null,
      }),
    );
    expect(result.success).toBe(false);
  });

  it("rejects a non-http OpenList URL", () => {
    const result = createSourceFormSchema({ editing: false }).safeParse(
      form({ base_url: "ftp://x" }),
    );
    expect(result.success).toBe(false);
    expect(result.error?.issues[0]?.path).toEqual(["base_url"]);
  });

  it("requires a new secret when the auth mode changes", () => {
    const result = createSourceFormSchema({ editing: true, originalAuthMode: "token" }).safeParse(
      form({ auth_mode: "password", token: "", username: "admin", password: "" }),
    );
    expect(result.success).toBe(false);
    expect(result.error?.issues.some((issue) => issue.path[0] === "password")).toBe(true);
  });

  it("omits empty secrets from an update payload", () => {
    const payload = toSourcePayload(form({ token: "", password: "" }), {
      ...source,
      type: "openlist",
      base_path: null,
      base_url: "http://127.0.0.1:5244",
      auth_mode: "token",
      username: null,
    } as never);
    expect(payload).not.toHaveProperty("token");
    expect(payload).not.toHaveProperty("password");
  });
});
