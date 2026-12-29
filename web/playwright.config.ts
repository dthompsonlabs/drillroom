import { defineConfig, devices } from "@playwright/test";

const PORT = Number(process.env.E2E_PORT ?? 4191);
export default defineConfig({
  testDir: "e2e",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: 0,
  workers: process.env.CI ? 4 : 8,
  reporter: process.env.CI ? "github" : "line",
  use: { actionTimeout: 8000, baseURL: `http://127.0.0.1:${PORT}`, trace: "retain-on-failure" },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1280, height: 800 } } },
    { name: "phone", use: { ...devices["Pixel 7"] }, grep: /@every-size/ },
  ],
  webServer: {
    command: `uv run drillroom --no-browser --port ${PORT}`,
    cwd: "..",
    url: `http://127.0.0.1:${PORT}/api/health`,
    reuseExistingServer: false,
    env: { DRILLROOM_DATA_DIR: `test-results/data-${process.pid}`, DRILLROOM_LMSTUDIO_URL: "http://127.0.0.1:9/v1", DRILLROOM_OLLAMA_URL: "http://127.0.0.1:9/v1" },
  },
});
