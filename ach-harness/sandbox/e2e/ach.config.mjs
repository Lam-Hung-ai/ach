// Cấu hình Playwright cho hidden e2e của ACH (do harness sở hữu, không lấy từ repo candidate).
// Chạy dưới user achrunner, cwd = ~/hidden/frontend; app candidate (backend + frontend) chạy dưới achapp.
// Mọi test đều quay video; host lấy video về làm evidence nghiệm thu.
import { defineConfig, devices } from "@playwright/test";

const size = { width: 1280, height: 720 };

export default defineConfig({
  testDir: process.cwd(),
  testMatch: /.*\.spec\.(ts|mjs|js)$/,
  outputDir: process.env.ACH_E2E_OUT,
  workers: 1,
  fullyParallel: false,
  retries: 0,
  forbidOnly: true,
  timeout: 180_000,
  expect: { timeout: 15_000 },
  reporter: [["list"], ["junit", { outputFile: process.env.ACH_E2E_JUNIT }]],
  projects: [
    {
      name: "chromium",
      use: {
        ...devices["Desktop Chrome"],
        baseURL: process.env.ACH_BASE_URL,
        viewport: size,
        locale: "vi-VN",
        video: { mode: "on", size },
        actionTimeout: 15_000,
        navigationTimeout: 60_000,
      },
    },
  ],
});
