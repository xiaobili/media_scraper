import type { ZodType } from "zod";
import type { components } from "./schema";

export type ErrorResponse = components["schemas"]["ErrorResponse"];

export const NETWORK_ERROR_CODE = -1;
const INTERNAL_ERROR_CODE = 50001;

export class AppError extends Error {
  readonly code: number;
  readonly httpStatus: number;
  readonly detail: unknown;

  constructor(code: number, message: string, httpStatus: number, detail: unknown = null) {
    super(message);
    this.name = "AppError";
    this.code = code;
    this.httpStatus = httpStatus;
    this.detail = detail;
  }
}

interface ApiEnvelope<T> {
  code: number;
  data: T;
}

export interface ApiResult {
  data?: unknown;
  error?: unknown;
  response: Response;
}

function isErrorEnvelope(value: unknown): value is ErrorResponse {
  if (typeof value !== "object" || value === null) return false;
  const candidate = value as { code?: unknown; message?: unknown };
  return typeof candidate.code === "number" && typeof candidate.message === "string";
}

export function normalizeError(error: unknown): AppError {
  if (error instanceof AppError) return error;
  return new AppError(NETWORK_ERROR_CODE, "无法连接服务器", 0, error);
}

export function unwrap<T>(result: ApiResult): T {
  if (result.error !== undefined) {
    if (isErrorEnvelope(result.error)) {
      throw new AppError(
        result.error.code,
        result.error.message,
        result.response.status,
        result.error.detail ?? null,
      );
    }
    throw normalizeError(result.error);
  }

  if (result.data === undefined) {
    throw new AppError(INTERNAL_ERROR_CODE, "服务器返回了空响应", result.response.status);
  }

  const envelope = result.data as ApiEnvelope<T>;
  return envelope.data;
}

export async function request<T>(operation: Promise<ApiResult>): Promise<T> {
  try {
    return unwrap<T>(await operation);
  } catch (error) {
    throw normalizeError(error);
  }
}

export function parseResponse<T>(schema: ZodType<T>, data: unknown): T {
  const result = schema.safeParse(data);
  if (!result.success) {
    throw new AppError(INTERNAL_ERROR_CODE, "服务器返回了无法识别的数据", 200, result.error.issues);
  }
  return result.data;
}
