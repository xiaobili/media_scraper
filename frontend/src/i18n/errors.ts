export function translateError(
  t: (key: string) => string,
  code: number,
  fallbackMessage: string,
): string {
  const key = `errors.${code}`;
  const translated = t(key);
  if (translated !== key) return translated;
  return fallbackMessage || t("errors.unknown");
}
