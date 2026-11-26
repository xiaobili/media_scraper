import type { LibraryUpdate } from "@/api/libraries";
import type { Library } from "@/domain/library";

export interface ExclusionsForm {
  extensions: string[];
  dirs: string[];
  keywords: string[];
  globs: string[];
  minSizeMb: number;
}

export const DEFAULT_EXCLUSIONS: ExclusionsForm = {
  extensions: [".mkv", ".mp4", ".avi", ".ts", ".m2ts", ".wmv", ".mov", ".flv", ".webm"],
  dirs: ["@eaDir", "#recycle", "$RECYCLE.BIN", "System Volume Information"],
  keywords: ["sample", "trailer", "预告"],
  globs: [],
  minSizeMb: 50,
};

function listOr(value: unknown, fallback: string[]): string[] {
  return Array.isArray(value) ? value.map(String) : [...fallback];
}

export function exclusionsFromLibrary(value: Library["exclusions"]): ExclusionsForm {
  return {
    extensions: listOr(value.extensions, DEFAULT_EXCLUSIONS.extensions),
    dirs: listOr(value.dirs, DEFAULT_EXCLUSIONS.dirs),
    keywords: listOr(value.keywords, DEFAULT_EXCLUSIONS.keywords),
    globs: listOr(value.globs, DEFAULT_EXCLUSIONS.globs),
    minSizeMb:
      typeof value.min_size_bytes === "number"
        ? Math.round(value.min_size_bytes / 1024 / 1024)
        : DEFAULT_EXCLUSIONS.minSizeMb,
  };
}

function sameList(left: string[], right: string[]): boolean {
  return left.length === right.length && left.every((value, index) => value === right[index]);
}

export function exclusionsPatch(
  form: ExclusionsForm,
): NonNullable<LibraryUpdate["exclusions"]> {
  const patch: NonNullable<LibraryUpdate["exclusions"]> = {};

  if (form.extensions.length > 0 && !sameList(form.extensions, DEFAULT_EXCLUSIONS.extensions)) {
    patch.extensions = form.extensions;
  }
  if (form.dirs.length > 0 && !sameList(form.dirs, DEFAULT_EXCLUSIONS.dirs)) {
    patch.dirs = form.dirs;
  }
  if (form.keywords.length > 0 && !sameList(form.keywords, DEFAULT_EXCLUSIONS.keywords)) {
    patch.keywords = form.keywords;
  }
  if (form.globs.length > 0) patch.globs = form.globs;
  if (form.minSizeMb !== DEFAULT_EXCLUSIONS.minSizeMb) {
    patch.min_size_bytes = form.minSizeMb * 1024 * 1024;
  }

  return patch;
}

export function sameExclusions(left: ExclusionsForm, right: ExclusionsForm): boolean {
  return (
    sameList(left.extensions, right.extensions) &&
    sameList(left.dirs, right.dirs) &&
    sameList(left.keywords, right.keywords) &&
    sameList(left.globs, right.globs) &&
    left.minSizeMb === right.minSizeMb
  );
}
