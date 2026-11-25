import { execFileSync } from "node:child_process";
import { writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const frontendRoot = resolve(here, "..");
const backendRoot = resolve(frontendRoot, "../backend");

const python = `
from app.config import Settings
from app.main import create_app
import json, sys
json.dump(create_app(Settings()).openapi(), sys.stdout, ensure_ascii=False, indent=2)
`;

const output = execFileSync("uv", ["run", "python", "-c", python], {
  cwd: backendRoot,
  encoding: "utf8",
  maxBuffer: 64 * 1024 * 1024,
});

JSON.parse(output);
writeFileSync(resolve(frontendRoot, "openapi.json"), output);
console.log("Wrote openapi.json");
