import { defineConfig } from "@playwright/test";

const backendPort = Number(process.env.E2E_BACKEND_PORT ?? 8080);
const frontendPort = Number(process.env.E2E_FRONTEND_PORT ?? 5173);
const backendUrl = `http://127.0.0.1:${backendPort}`;

export default defineConfig({
  testDir: "tests/e2e",
  snapshotPathTemplate: "tests/e2e/screenshots/{arg}{ext}",
  timeout: 60_000,
  workers: 1,
  use: { baseURL: `http://127.0.0.1:${frontendPort}`, trace: "retain-on-failure" },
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
        `node tests/e2e/prepare.mjs && cd ../backend && MS_DATA_DIR=../frontend/tests/e2e/.tmp/data MS_TMDB_API_KEY=e2e-tmdb MS_TMDB_BASE_URL=http://127.0.0.1:5246 MS_TMDB_IMAGE_BASE_URL=http://127.0.0.1:5246/img/ uv run uvicorn app.main:create_app --factory --host 127.0.0.1 --port ${backendPort}`,
      url: `${backendUrl}/healthz`,
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: `MS_BACKEND_URL=${backendUrl} pnpm dev --host 127.0.0.1 --port ${frontendPort}`,
      url: `http://127.0.0.1:${frontendPort}`,
      reuseExistingServer: !process.env.CI,
    },
  ],
});
