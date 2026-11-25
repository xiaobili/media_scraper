import { NETWORK_ERROR_CODE } from "@/api/normalize";

export function translateError(
  t: (key: string) => string,
  code: number,
  fallbackMessage: string,
): string {
  if (code === NETWORK_ERROR_CODE) return t("errors.network");
  const key = `errors.${code}`;
  const translated = t(key);
  if (translated !== key) return translated;
  return fallbackMessage || t("errors.unknown");
}
