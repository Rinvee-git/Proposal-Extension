import { defineConfig } from "@playwright/test";
const python = process.env.E2E_PYTHON || "python";
const port = Number(process.env.E2E_PORT || "8107");
export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  timeout: 90000,
  use: {
    baseURL: `http://127.0.0.1:${port}`,
    channel: process.env.E2E_CHANNEL || undefined,
    trace: "retain-on-failure",
  },
  webServer: {
    command: `"${python}" ../scripts/e2e_server.py`,
    url: `http://127.0.0.1:${port}/api/v1/health/ready`,
    reuseExistingServer: false,
    timeout: 60000,
  },
});
