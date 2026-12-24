import { defineConfig, devices } from "@playwright/test";

const softwareGL = process.env.E2E_SOFTWARE_GL === "1";
const lowQuality = process.env.E2E_LOW_QUALITY === "1";
const isWindows = process.platform === "win32";
const launchArgs = softwareGL
  ? ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
  : isWindows
    ? ["--use-angle=d3d11", "--ignore-gpu-blocklist", "--enable-gpu"]
    : ["--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"];

const useChannel = isWindows && !softwareGL ? "chrome" : undefined;

export default defineConfig({
  testDir: "./tests/e2e",
  // Software WebGL renders the 2M-triangle molecular GLB much more slowly than
  // the Adreno laptop; give the CI smoke tests enough headroom while keeping
  // the local suite snappy.
  timeout: lowQuality ? 300_000 : 90_000,
  expect: { timeout: lowQuality ? 30_000 : 15_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [["list"], ["html", { open: "never" }]],
  use: {
    channel: useChannel,
    launchOptions: { args: launchArgs },
    baseURL: process.env.E2E_BASE_URL || "http://127.0.0.1:4173",
    // Tracing off: on this Windows-on-ARM64 setup the trace writer can fail
    // teardown with ENOENT on its recording files even when every assertion
    // passed. Failure screenshots and error-context.md remain enabled.
    trace: "off",
    screenshot: "only-on-failure",
  },
  projects: [
    { name: "desktop-chromium", use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 } } },
    { name: "mobile-chromium", use: { ...devices["Pixel 7"], viewport: { width: 390, height: 844 } } },
  ],
  webServer: process.env.E2E_BASE_URL
    ? undefined
    : {
        // Force Bun's native runtime on Windows-on-ARM64: the system Node is
        // x64 and cannot load the arm64 Rollup native binary on this laptop.
        // On CI (x64 Linux) this still runs the same Vite preview server.
        command: "bun run --bun preview",
        url: "http://127.0.0.1:4173",
        reuseExistingServer: false,
        timeout: 60_000,
      },
});
