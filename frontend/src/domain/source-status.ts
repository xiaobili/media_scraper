export interface SourceLike {
  writable: boolean;
  last_checked_at_ms: number | null;
  last_error: string | null;
  capabilities: { can_list: boolean; can_write: boolean; reason: string | null };
}

export type SourceState = "writable" | "readOnly" | "untested" | "error";

export interface SourceStatusResult {
  state: SourceState;
  labelKey: string;
  detail?: string;
}

export function sourceStatus(source: SourceLike): SourceStatusResult {
  if (!source.capabilities.can_list && source.last_error) {
    return {
      state: "error",
      labelKey: "source.status.error",
      detail: source.last_error,
    };
  }
  if (source.writable && source.capabilities.can_write) {
    return { state: "writable", labelKey: "source.status.writable" };
  }
  if (source.last_checked_at_ms === null) {
    return { state: "untested", labelKey: "source.status.untested" };
  }
  const reason = source.capabilities.reason ?? source.last_error;
  return reason
    ? { state: "readOnly", labelKey: "source.status.readOnly", detail: reason }
    : { state: "readOnly", labelKey: "source.status.readOnly" };
}
