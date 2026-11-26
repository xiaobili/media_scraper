import { mkdirSync, rmSync, truncateSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";

const root = resolve("tests/e2e/.tmp");
const data = resolve(root, "data");
const media = resolve(root, "media");

rmSync(data, { recursive: true, force: true });
rmSync(media, { recursive: true, force: true });
mkdirSync(data, { recursive: true });
mkdirSync(resolve(media, "Show/Season 01"), { recursive: true });
mkdirSync(resolve(media, "Second Show/Season 01"), { recursive: true });
const mediaSize = 51 * 1024 * 1024;
for (const file of [
  "Show/Season 01/Show.S01E01.mkv",
  "Show/Season 01/Show.S01E02.mkv",
  "Second Show/Season 01/Second.Show.S01E01.mkv",
]) {
  const path = resolve(media, file);
  writeFileSync(path, "");
  truncateSync(path, mediaSize);
}
console.log("prepared e2e tmp dirs");
