#!/usr/bin/env node
/**
 * Verify a running production URL with a real headless browser.
 *
 * Usage: node scripts/verify-production.mjs [url]
 * Writes qa/live-production.json and exits non-zero on any hard failure.
 */
import { chromium } from "playwright";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const TARGET = process.argv[2] || process.env.VERIFY_URL || "https://phage-frontier.vercel.app";
const OUT = process.env.VERIFY_OUT ? resolve(process.env.VERIFY_OUT) : resolve(ROOT, "qa", "live-production.json");
mkdirSync(resolve(ROOT, "qa"), { recursive: true });

const software = process.env.E2E_SOFTWARE_GL === "1";
const args = software
  ? ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
  : process.platform === "win32"
    ? ["--use-angle=d3d11", "--ignore-gpu-blocklist", "--enable-gpu"]
    : ["--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"];

const origin = new URL(TARGET).origin;
const consoleErrors = [];
const pageErrors = [];
const failedRequests = [];
const outsideRequests = [];
const requests = [];

const browser = await chromium.launch({
  channel: process.platform === "win32" && !software ? "chrome" : undefined,
  headless: true,
  args,
});
const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
page.on("console", (msg) => {
  if (msg.type() === "error") consoleErrors.push(msg.text());
});
page.on("pageerror", (err) => pageErrors.push(err.message));
page.on("request", (req) => {
  requests.push(req.url());
  try {
    if (new URL(req.url()).origin !== origin) outsideRequests.push(req.url());
  } catch {
    outsideRequests.push(req.url());
  }
});
page.on("requestfailed", (req) => failedRequests.push(`${req.url()} :: ${req.failure()?.errorText}`));

const started = Date.now();
await page.goto(TARGET, { waitUntil: "networkidle", timeout: 120_000 });
await page.waitForFunction(() => window.__PHAGE_FRONTIER__?.ready === true, null, { timeout: 120_000 });
const readyMs = Date.now() - started;
await page.waitForFunction(
  () => {
    const info = window.__PHAGE_FRONTIER__?.sceneInfo?.();
    if (!info) return false;
    return ["airway", "biofilm", "molecular", "pathway", "teaching"].every(
      (id) => info.assets[id]?.status === "loaded" && info.assets[id]?.source === "glb",
    );
  },
  null,
  { timeout: 120_000 },
);
await page.waitForTimeout(1500);

const result = await page.evaluate(() => {
  const hook = window.__PHAGE_FRONTIER__;
  const state = hook.getState();
  const info = hook.sceneInfo();
  const extra = hook.getExtraInfo?.() ?? null;
  return {
    title: document.title,
    ready: hook.ready,
    fallback: hook.fallback,
    phase: state.phase,
    error: state.error,
    theme: document.documentElement.dataset.theme ?? "dark",
    themeToggle: Boolean(document.querySelector('[data-testid="theme-toggle"]')),
    materialTier: extra?.materials?.tier ?? null,
    renderer: extra?.renderer ?? null,
    activeCamera: state.activeCamera,
    activeZone: state.activeZone,
    separationVisible: Boolean(document.querySelector('[data-testid="separation-statement"]')),
    separationText: document.querySelector('[data-testid="separation-statement"]')?.textContent?.trim() ?? "",
    assetStatus: document.querySelector('[data-testid="asset-status"]')?.textContent?.trim() ?? "",
    assets: Object.fromEntries(
      Object.entries(info?.assets ?? {}).map(([id, a]) => [
        id,
        { status: a.status, source: a.source, file: a.file, nodes: a.nodes, triangles: a.triangles },
      ]),
    ),
    luz19: info?.luz19,
    frames: info?.frames,
    fps: info?.fps,
    webglRenderer: info?.webglRenderer,
  };
});

const failures = [];
if (result.error) failures.push(`state.error: ${result.error}`);
if (!result.ready) failures.push("hook not ready");
if (!result.separationVisible) failures.push("separation statement missing");
if (!/not the phage cocktail/i.test(result.separationText)) failures.push("separation text not visible");
if (!result.themeToggle) failures.push("theme toggle missing");
for (const id of ["airway", "biofilm", "molecular", "pathway", "teaching"]) {
  const a = result.assets[id];
  if (!a) failures.push(`missing asset entry: ${id}`);
  else if (a.status !== "loaded" || a.source !== "glb") failures.push(`asset ${id} is ${a.status}/${a.source}`);
}
if (!result.luz19?.rootFound || result.luz19?.rootSource !== "glb") failures.push("LUZ19 root not bound to GLB");
if (consoleErrors.length) failures.push(`console errors: ${consoleErrors.join(" | ")}`);
if (pageErrors.length) failures.push(`page errors: ${pageErrors.join(" | ")}`);
if (failedRequests.length) failures.push(`failed requests: ${failedRequests.join(" | ")}`);
if (outsideRequests.length) failures.push(`outside-origin requests: ${outsideRequests.join(" | ")}`);

const report = {
  verifiedAt: new Date().toISOString(),
  url: TARGET,
  ok: failures.length === 0,
  readyMs,
  failures,
  result,
  consoleErrors,
  pageErrors,
  failedRequests,
  outsideRequests,
  requestCount: requests.length,
};
writeFileSync(OUT, JSON.stringify(report, null, 2));
console.log(JSON.stringify({ ok: report.ok, url: TARGET, readyMs, failures, title: result.title, assetStatus: result.assetStatus }, null, 2));
await browser.close();
process.exit(report.ok ? 0 : 1);
