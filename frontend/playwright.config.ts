import { defineConfig, devices } from "@playwright/test"

/**
 * End-to-end tests run against a locally running backend (uvicorn on :8000 serving the built
 * frontend) with the `fake` speech profile and a seeded database. Phase 2 only.
 *
 *   ECR_SPEECH_PROFILE=fake uv run uvicorn app.main:app --port 8000
 *   npx playwright test
 */
export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  retries: 0,
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://127.0.0.1:8000",
    trace: "retain-on-failure",
    permissions: ["microphone"],
    launchOptions: {
      args: [
        "--use-fake-ui-for-media-stream",
        "--use-fake-device-for-media-stream",
        // Feed a WAV fixture as the microphone (16 kHz mono). Override with E2E_FAKE_MIC.
        `--use-file-for-fake-audio-capture=${process.env.E2E_FAKE_MIC ?? "../backend/tests/fixtures/en-paragraph-kite-1.wav"}`,
      ],
    },
  },
  projects: [
    { name: "mobile-chrome", use: { ...devices["Pixel 7"] } },
    { name: "desktop-chrome", use: { ...devices["Desktop Chrome"] } },
  ],
})
