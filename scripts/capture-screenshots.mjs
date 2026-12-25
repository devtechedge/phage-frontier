#!/usr/bin/env node
/**
 * Capture the web exhibit's QA screenshots from a running preview server.
 *
 * Usage:
 *   bun run preview            # in one terminal (http://localhost:4173)
 *   node scripts/capture-screenshots.mjs
 *
 * Optional env:
 *   E2E_BASE_URL   default http://localhost:4173
 *   E2E_SOFTWARE_GL=1  force SwiftShader instead of local Chrome/Adreno
 *   CAPTURE_ONLY=airway_overview,phage_portrait   subset of named states
 *
 * Outputs to docs/screenshots/ and writes docs/screenshots/capture-report.json.
 */
import { chromium } from "playwright";
import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, writeFileSync, existsSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const OUT = resolve(ROOT, "docs", "screenshots");
mkdirSync(OUT, { recursive: true });

const BASE = process.env.E2E_BASE_URL || "http://localhost:4173";
const SOFTWARE = process.env.E2E_SOFTWARE_GL === "1";
const only = new Set(
  (process.env.CAPTURE_ONLY || "")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean),
);
const wanted = (name) => only.size === 0 || only.has(name);

const args = SOFTWARE
  ? ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
  : process.platform === "win32"
    ? ["--use-angle=d3d11", "--ignore-gpu-blocklist", "--enable-gpu"]
    : ["--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"];

const browser = await chromium.launch({
  channel: process.platform === "win32" && !SOFTWARE ? "chrome" : undefined,
  headless: true,
  args,
});

const logs = [];
const records = [];
const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
page.on("console", (msg) => {
  if (msg.type() === "error" || msg.type() === "warning") logs.push(`console.${msg.type()}: ${msg.text()}`);
});
page.on("pageerror", (err) => logs.push(`pageerror: ${err.message}`));
page.on("requestfailed", (req) => logs.push(`requestfailed: ${req.url()} ${req.failure()?.errorText}`));

async function waitForExhibit() {
  await page.waitForFunction(() => Boolean(window.__PHAGE_FRONTIER__), null, { timeout: 60_000 });
  await page.waitForFunction(() => window.__PHAGE_FRONTIER__?.ready === true, null, { timeout: 120_000 });
  await page.waitForFunction(
    () => {
      const info = window.__PHAGE_FRONTIER__.sceneInfo();
      if (!info) return false;
      return ["airway", "biofilm", "molecular", "pathway", "teaching"].every(
        (id) => info.assets[id]?.status === "loaded" && info.assets[id]?.source === "glb",
      );
    },
    null,
    { timeout: 120_000 },
  );
  await page.waitForTimeout(1500);
}

await page.goto(BASE, { waitUntil: "networkidle", timeout: 120_000 });
await waitForExhibit();

// Viewport-specific UI (mobile off-canvas inspector, collapsed controls) is decided at
// boot, so switching between desktop and mobile reloads the page instead of resizing.
let currentViewport = { width: 1440, height: 900 };
async function ensureViewport(viewport) {
  if (viewport.width === currentViewport.width && viewport.height === currentViewport.height) return;
  await page.setViewportSize(viewport);
  await page.reload({ waitUntil: "networkidle", timeout: 120_000 });
  await waitForExhibit();
  currentViewport = viewport;
}

const hookState = await page.evaluate(() => window.__PHAGE_FRONTIER__.getState());
const sceneInfo = await page.evaluate(() => window.__PHAGE_FRONTIER__.sceneInfo());

async function shot(name, prepare, { viewport = { width: 1440, height: 900 }, settle = 1500 } = {}) {
  if (!wanted(name)) return;
  await ensureViewport(viewport);
  if (prepare) await prepare();
  await page.waitForTimeout(settle);
  const file = resolve(OUT, `${name}.png`);
  await page.screenshot({ path: file, fullPage: false });
  const bytes = readFileSync(file);
  records.push({
    name,
    file,
    width: viewport.width,
    height: viewport.height,
    bytes: bytes.length,
    sha256: createHash("sha256").update(bytes).digest("hex"),
    state: await page.evaluate(() => {
      const s = window.__PHAGE_FRONTIER__.getState();
      return {
        theme: document.documentElement.dataset.theme ?? "dark",
        activeCamera: s.activeCamera,
        activeZone: s.activeZone,
        inspectId: s.inspectId,
        dockingU: s.dockingU,
        lyticMode: s.lyticMode,
        lyticU: s.lyticU,
        compatible: s.compatible,
        resistance: s.resistance,
        biofilmDensity: s.biofilmDensity,
      };
    }),
  });
  console.log(`captured ${name} (${bytes.length} bytes)`);
}

const desktop = { width: 1440, height: 900 };
const mobile = { width: 390, height: 844 };

await shot("01-airway-overview", async () => {
  await page.evaluate(() => window.__PHAGE_FRONTIER__.actions.selectCamera("airway_overview"));
});
await shot("02-biofilm-surface", async () => {
  await page.evaluate(() => window.__PHAGE_FRONTIER__.actions.selectCamera("biofilm_surface"));
});
await shot("03-phage-portrait", async () => {
  await page.evaluate(() => window.__PHAGE_FRONTIER__.actions.selectCamera("phage_portrait"));
});
await shot("04-receptor-docking", async () => {
  await page.evaluate(async () => {
    await window.__PHAGE_FRONTIER__.actions.selectCamera("receptor_docking");
    window.__PHAGE_FRONTIER__.actions.setDockU(0.62);
  });
});
await shot("05-envelope-cross-section", async () => {
  await page.evaluate(async () => {
    await window.__PHAGE_FRONTIER__.actions.selectCamera("envelope_cross_section");
    window.__PHAGE_FRONTIER__.actions.setDockU(0.86);
  });
});
await shot("06-exploded-molecular", async () => {
  await page.evaluate(() => window.__PHAGE_FRONTIER__.actions.selectCamera("exploded_molecular"));
});
await shot("07-therapeutic-pathway", async () => {
  await page.evaluate(() => window.__PHAGE_FRONTIER__.actions.selectCamera("therapeutic_pathway"));
});
await shot("08-teaching-lifecycle", async () => {
  await page.evaluate(async () => {
    await window.__PHAGE_FRONTIER__.actions.setMode("lytic");
    window.__PHAGE_FRONTIER__.actions.setDockU(0.95);
  });
});
await shot("09-inspection-capsid", async () => {
  await page.evaluate(async () => {
    await window.__PHAGE_FRONTIER__.actions.selectCamera("phage_portrait");
    await window.__PHAGE_FRONTIER__.actions.inspect("capsid");
  });
});
await shot("10-clinical-evidence", async () => {
  await page.evaluate(async () => {
    await window.__PHAGE_FRONTIER__.actions.selectCamera("phage_portrait");
    await window.__PHAGE_FRONTIER__.actions.clearInspection();
    window.__PHAGE_FRONTIER__.actions.openEvidence("summary");
  });
});
await shot("11-mobile-airway", async () => {
  await page.evaluate(() => window.__PHAGE_FRONTIER__.actions.selectCamera("airway_overview"));
}, { viewport: mobile, settle: 1800 });
await shot("12-mobile-docking", async () => {
  await page.evaluate(async () => {
    await window.__PHAGE_FRONTIER__.actions.selectCamera("receptor_docking");
    window.__PHAGE_FRONTIER__.actions.setDockU(0.62);
  });
}, { viewport: mobile });
await shot("13-light-phage-portrait", async () => {
  await page.getByTestId("theme-toggle").click();
  await page.evaluate(async () => {
    await window.__PHAGE_FRONTIER__.actions.selectCamera("phage_portrait");
    await window.__PHAGE_FRONTIER__.actions.clearInspection();
  });
}, { viewport: desktop });
await shot("14-light-clinical-evidence", async () => {
  await page.evaluate(() => window.__PHAGE_FRONTIER__.actions.openEvidence("summary"));
});
await shot("15-mobile-light-airway", async () => {
  await page.evaluate(() => window.__PHAGE_FRONTIER__.actions.closeEvidence());
  await page.evaluate(() => window.__PHAGE_FRONTIER__.actions.selectCamera("airway_overview"));
}, { viewport: mobile });

const report = {
  capturedAt: new Date().toISOString(),
  baseUrl: BASE,
  softwareGL: SOFTWARE,
  initialPhase: hookState.phase,
  assetNotice: hookState.assetNotice,
  assetStatuses: sceneInfo?.assets,
  logs,
  records,
};
writeFileSync(resolve(OUT, "capture-report.json"), JSON.stringify(report, null, 2));
console.log(`wrote ${records.length} screenshots; ${logs.length} console/page/request notes`);
await browser.close();
