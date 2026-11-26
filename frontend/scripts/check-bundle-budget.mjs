import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { gzipSync } from "node:zlib";

const dist = resolve(process.cwd(), "dist");
const manifest = JSON.parse(readFileSync(resolve(dist, ".vite/manifest.json"), "utf8"));

// Vite 8 keys the HTML entry as `index.html`; its `file` is the JS entry chunk.
const entry = Object.values(manifest).find((chunk) => chunk.isEntry);
if (!entry) {
  console.error("No entry chunk found in dist/.vite/manifest.json");
  process.exit(1);
}

const initial = new Set();
function collect(chunk) {
  if (!chunk || initial.has(chunk.file)) return;
  initial.add(chunk.file);
  for (const imported of chunk.imports ?? []) collect(manifest[imported]);
}
collect(entry);

const bytes = [...initial].reduce(
  (total, file) => total + gzipSync(readFileSync(resolve(dist, file))).length,
  0,
);
const budget = 250 * 1024;
console.log(`Initial JS gzip: ${(bytes / 1024).toFixed(1)} KB / ${(budget / 1024).toFixed(0)} KB`);
if (bytes > budget) {
  console.error("Bundle budget exceeded");
  process.exit(1);
}

const routeBudgets = [
  ["src/pages/ReviewPage.vue", 80 * 1024, "Review"],
  ["src/pages/PlanDetailPage.vue", 80 * 1024, "Plan detail"],
];
for (const [key, routeBudget, label] of routeBudgets) {
  const chunk = manifest[key];
  if (!chunk) {
    console.error(`Missing manifest entry: ${key}`);
    process.exit(1);
  }
  const routeBytes = gzipSync(readFileSync(resolve(dist, chunk.file))).length;
  console.log(
    `${label} chunk gzip: ${(routeBytes / 1024).toFixed(1)} KB / ${(routeBudget / 1024).toFixed(0)} KB`,
  );
  if (routeBytes > routeBudget) {
    console.error(`${label} chunk budget exceeded`);
    process.exit(1);
  }
}
