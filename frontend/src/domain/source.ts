import { z } from "zod";
import type { components } from "@/api/schema";

export type SourceCreate = components["schemas"]["SourceCreate"];
export type SourceUpdate = components["schemas"]["SourceUpdate"];

export const capabilitiesSchema = z.looseObject({
  can_list: z.boolean(),
  can_write: z.boolean(),
  can_upload: z.boolean(),
  driver: z.string(),
  checked_at_ms: z.number().int().nullable(),
  reason: z.string().nullable(),
});

export const sourceSchema = z.looseObject({
  id: z.number().int(),
  name: z.string(),
  type: z.enum(["local", "openlist"]),
  base_path: z.string().nullable(),
  base_url: z.string().nullable(),
  auth_mode: z.enum(["token", "password"]).nullable(),
  username: z.string().nullable(),
  capabilities: capabilitiesSchema,
  writable: z.boolean(),
  last_checked_at_ms: z.number().int().nullable(),
  last_error: z.string().nullable(),
  created_at_ms: z.number().int(),
  updated_at_ms: z.number().int(),
  strm_base_url: z.string().nullable().optional(),
  strm_url_template: z.string().nullable().optional(),
});

export type Source = z.infer<typeof sourceSchema>;
export type SourceType = Source["type"];
export type AuthMode = NonNullable<Source["auth_mode"]>;

const sourceFormBaseSchema = z.object({
  name: z.string().trim().min(1, "validation.nameRequired").max(128, "validation.nameTooLong"),
  type: z.enum(["local", "openlist"]),
  base_path: z.string().nullable(),
  base_url: z.string().nullable(),
  auth_mode: z.enum(["token", "password"]).nullable(),
  username: z.string().nullable(),
  token: z.string().nullable(),
  password: z.string().nullable(),
  strm_base_url: z.string().nullable(),
  strm_url_template: z.string().nullable(),
});

export type SourceForm = z.infer<typeof sourceFormBaseSchema>;

function isHttpUrl(value: string): boolean {
  try {
    const url = new URL(value);
    return url.protocol === "http:" || url.protocol === "https:";
  } catch {
    return false;
  }
}

function hasIllegalPathCharacters(value: string): boolean {
  return value.includes("..") || value.includes("\\") || value.includes("\0");
}

export function createSourceFormSchema(options: {
  editing: boolean;
  originalAuthMode?: AuthMode | null | undefined;
}) {
  return sourceFormBaseSchema.superRefine((value, ctx) => {
    if (value.type === "local") {
      if (!value.base_path) {
        ctx.addIssue({
          code: "custom",
          path: ["base_path"],
          message: "validation.pathRequired",
        });
      } else if (!value.base_path.startsWith("/")) {
        ctx.addIssue({
          code: "custom",
          path: ["base_path"],
          message: "validation.pathAbsolute",
        });
      } else if (hasIllegalPathCharacters(value.base_path)) {
        ctx.addIssue({
          code: "custom",
          path: ["base_path"],
          message: "validation.pathIllegal",
        });
      }
      return;
    }

    if (!value.base_url) {
      ctx.addIssue({
        code: "custom",
        path: ["base_url"],
        message: "validation.urlRequired",
      });
    } else if (!isHttpUrl(value.base_url)) {
      ctx.addIssue({
        code: "custom",
        path: ["base_url"],
        message: "validation.urlHttp",
      });
    }

    if (value.strm_base_url && !isHttpUrl(value.strm_base_url)) {
      ctx.addIssue({
        code: "custom",
        path: ["strm_base_url"],
        message: "source.strm.invalidBaseUrl",
      });
    }
    if (value.strm_url_template && !value.strm_url_template.includes("{path}")) {
      ctx.addIssue({
        code: "custom",
        path: ["strm_url_template"],
        message: "source.strm.invalidTemplate",
      });
    }

    if (!value.auth_mode) {
      ctx.addIssue({
        code: "custom",
        path: ["auth_mode"],
        message: "validation.authModeRequired",
      });
      return;
    }

    if (value.auth_mode === "token") {
      const modeChanged =
        options.originalAuthMode !== undefined && options.originalAuthMode !== "token";
      if (!value.token && (!options.editing || modeChanged)) {
        ctx.addIssue({
          code: "custom",
          path: ["token"],
          message: "validation.tokenRequired",
        });
      }
      return;
    }

    if (!value.username) {
      ctx.addIssue({
        code: "custom",
        path: ["username"],
        message: "validation.usernameRequired",
      });
    }
    const modeChanged =
      options.originalAuthMode !== undefined && options.originalAuthMode !== "password";
    if (!value.password && (!options.editing || modeChanged)) {
      ctx.addIssue({
        code: "custom",
        path: ["password"],
        message: "validation.passwordRequired",
      });
    }
  });
}

export function toSourcePayload(values: SourceForm): SourceCreate;
export function toSourcePayload(values: SourceForm, source: Source): SourceUpdate;
export function toSourcePayload(values: SourceForm, source?: Source): SourceCreate | SourceUpdate {
  const name = values.name.trim();

  if (values.type === "local") {
    if (source) return { name, base_path: values.base_path };
    return { name, type: "local", base_path: values.base_path };
  }

  const common = {
    name,
    base_url: values.base_url,
    auth_mode: values.auth_mode,
    username: values.auth_mode === "password" ? values.username : null,
    strm_base_url: values.strm_base_url || "",
    strm_url_template: values.strm_url_template || "",
  };

  if (source) {
    const payload: SourceUpdate = { ...common };
    if (values.token) payload.token = values.token;
    if (values.password) payload.password = values.password;
    return payload;
  }

  const payload: SourceCreate = { ...common, type: "openlist" };
  if (values.token) payload.token = values.token;
  if (values.password) payload.password = values.password;
  return payload;
}
