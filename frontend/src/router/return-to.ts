const AUTH_PATHS = new Set(["/login", "/setup", "/unavailable"]);

function hasControlCharacter(value: string): boolean {
  for (const character of value) {
    const code = character.codePointAt(0) ?? 0;
    if (code < 0x20 || code === 0x7f) return true;
  }
  return false;
}

export function safeReturnTo(value: unknown, fallback = "/"): string {
  if (typeof value !== "string") return fallback;
  if (!value.startsWith("/") || value.startsWith("//")) return fallback;
  if (value.includes("\\") || value.includes("://") || hasControlCharacter(value)) {
    return fallback;
  }

  const path = value.split(/[?#]/)[0] ?? "";
  if (AUTH_PATHS.has(path)) return fallback;

  return value;
}
