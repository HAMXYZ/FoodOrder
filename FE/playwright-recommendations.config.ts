import { defineConfig } from "@playwright/test"
import { tmpdir } from "node:os"
import { join } from "node:path"

// Separate from live E2E: never reuses an existing application or developer DB.
export default defineConfig({
  testDir: "./tests/isolated", testMatch: "recommendations.spec.ts",
  workers: 1, reporter: "list", timeout: 30_000,
  outputDir: join(tmpdir(), `foodorder-us91-results-${process.pid}`),
  use: { baseURL: "http://127.0.0.1:3109", browserName: "chromium", headless: true,
    viewport: { width: 1440, height: 1000 }, trace: "off", video: "off", screenshot: "off" },
  webServer: { command: "node tests/isolated/serve-recommendations.mjs", url: "http://127.0.0.1:3109",
    reuseExistingServer: false, timeout: 120_000 },
})
