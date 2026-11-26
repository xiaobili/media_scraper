import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "tests/e2e",
  timeout: 60_000,
  workers: 1,
  use: { baseURL: "http://127.0.0.1:5173", trace: "retain-on-failure" },
  webServer: [
    {
      command: "node tests/e2e/mock-tmdb.mjs",
      url: "http://127.0.0.1:5246/health",
      reuseExistingServer: !process.env.CI,
    },
    {
      command: "node tests/e2e/mock-openlist.mjs",
      url: "http://127.0.0.1:5244/health",
      reuseExistingServer: !process.env.CI,
    },
    {
      command:
        "node tests/e2e/prepare.mjs && cd ../backend && MS_DATA_DIR=../frontend/tests/e2e/.tmp/data MS_TMDB_API_KEY=e2e-tmdb MS_TMDB_BASE_URL=http://127.0.0.1:5246 MS_TMDB_IMAGE_BASE_URL=http://127.0.0.1:5246/img/ uv run uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8080",
      url: "http://127.0.0.1:8080/healthz",
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: "pnpm dev --host 127.0.0.1 --port 5173",
      url: "http://127.0.0.1:5173",
      reuseExistingServer: !process.env.CI,
    },
  ],
});
