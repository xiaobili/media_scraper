import { mkdirSync, rmSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";

const root = resolve("tests/e2e/.tmp");
const data = resolve(root, "data");
const media = resolve(root, "media");

rmSync(data, { recursive: true, force: true });
rmSync(media, { recursive: true, force: true });
mkdirSync(data, { recursive: true });
mkdirSync(media, { recursive: true });
writeFileSync(resolve(media, "Show.S01E01.mkv"), "mock video");
console.log("prepared e2e tmp dirs");
