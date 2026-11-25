export function normalizePosixPath(raw: string): string {
  if (!raw || raw.includes("\0") || raw.includes("\\")) {
    throw new Error("路径包含非法字符");
  }
  if (!raw.startsWith("/")) {
    throw new Error("路径必须是绝对路径");
  }

  const parts: string[] = [];
  for (const part of raw.split("/")) {
    if (part === "" || part === ".") continue;
    if (part === "..") {
      throw new Error("路径不得包含 '..'");
    }
    parts.push(part);
  }
  return parts.length > 0 ? `/${parts.join("/")}` : "/";
}

function isWithin(root: string, path: string): boolean {
  if (root === "/") return true;
  return path === root || path.startsWith(`${root}/`);
}

export function pathOverlaps(first: string, second: string): boolean {
  const left = normalizePosixPath(first);
  const right = normalizePosixPath(second);
  return left === right || isWithin(left, right) || isWithin(right, left);
}
