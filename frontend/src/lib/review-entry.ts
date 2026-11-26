import type { Library } from "@/domain/library";

export const REVIEW_LAST_LIBRARY_KEY = "ms.review.lastLibrary";

function isPositiveInt(value: number): boolean {
  return Number.isInteger(value) && value > 0;
}

export function readLastReviewLibrary(): number | null {
  try {
    const raw = localStorage.getItem(REVIEW_LAST_LIBRARY_KEY);
    if (raw === null) return null;
    const value = Number(raw);
    return isPositiveInt(value) ? value : null;
  } catch {
    return null;
  }
}

export function rememberReviewLibrary(id: number): void {
  if (!isPositiveInt(id)) return;
  try {
    localStorage.setItem(REVIEW_LAST_LIBRARY_KEY, String(id));
  } catch {
    // Storage can be unavailable in private windows; navigation still works.
  }
}

export function resolveReviewEntry(libraries: Library[], lastId: number | null): number | null {
  if (lastId === null) return null;
  return libraries.some((library) => library.id === lastId) ? lastId : null;
}
