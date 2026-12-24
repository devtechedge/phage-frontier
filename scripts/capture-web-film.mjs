#!/usr/bin/env node
/**
 * Capture a deterministic storyboard film from the running web exhibit.
 *
 * Prerequisites: preview server on http://localhost:4173 (or E2E_BASE_URL).
 * Outputs 20 PNG keyframes to animation/keyframes/ plus animation/storyboard.json.
 * Encode with: python scripts/encode_film.py
 */
import { chromium } from "playwright";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const OUT = resolve(ROOT, "animation", "keyframes");
mkdirSync(OUT, { recursive: true });

const BASE = process.env.E2E_BASE_URL || "http://localhost:4173";
const SOFTWARE = process.env.E2E_SOFTWARE_GL === "1";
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
const page = await browser.newPage({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 });
await page.goto(BASE, { waitUntil: "networkidle", timeout: 120_000 });
await page.waitForFunction(() => window.__PHAGE_FRONTIER__?.ready === true, null, { timeout: 120_000 });
await page.waitForTimeout(1500);

const frames = [];
async function capture(label, prepare, settleMs = 1300) {
  if (prepare) await prepare();
  await page.waitForTimeout(settleMs);
  const index = String(frames.length + 1).padStart(3, "0");
  const file = resolve(OUT, `frame_${index}.png`);
  await page.screenshot({ path: file, fullPage: false });
  const state = await page.evaluate(() => {
    const s = window.__PHAGE_FRONTIER__.getState();
    return {
      activeCamera: s.activeCamera,
      activeZone: s.activeZone,
      dockingU: s.dockingU,
      lyticMode: s.lyticMode,
      lyticU: s.lyticU,
      compatible: s.compatible,
      resistance: s.resistance,
      biofilmDensity: s.biofilmDensity,
      inspectId: s.inspectId,
      activeStageLabel: s.activeStageLabel,
    };
  });
  frames.push({ index: frames.length + 1, file: `frame_${index}.png`, label, state });
  console.log(`film frame ${index}: ${label}`);
}

const call = (fn) => page.evaluate(fn);

await capture("Airway overview", () => call(() => window.__PHAGE_FRONTIER__.actions.selectCamera("airway_overview")));
await capture("Airway overview, inspection hint", () => call(() => window.__PHAGE_FRONTIER__.actions.selectCamera("airway_overview")));
await capture("Biofilm surface", () => call(() => window.__PHAGE_FRONTIER__.actions.selectCamera("biofilm_surface")));
await capture("Biofilm surface, closer", () => call(() => window.__PHAGE_FRONTIER__.actions.selectCamera("biofilm_surface")));
await capture("LUZ19 portrait", () => call(() => window.__PHAGE_FRONTIER__.actions.selectCamera("phage_portrait")));
await capture("LUZ19 capsid inspection", async () => {
  await call(() => window.__PHAGE_FRONTIER__.actions.inspect("capsid"));
});
await capture("Docking begins", async () => {
  await call(() => window.__PHAGE_FRONTIER__.actions.clearInspection());
  await call(() => window.__PHAGE_FRONTIER__.actions.selectCamera("receptor_docking"));
  await call(() => window.__PHAGE_FRONTIER__.actions.setDockU(0.0));
});
await capture("Fibre search and pilus binding", () => call(() => window.__PHAGE_FRONTIER__.actions.setDockU(0.28)));
await capture("Polar docking", () => call(() => window.__PHAGE_FRONTIER__.actions.setDockU(0.52)));
await capture("Core channel formation", () => call(() => window.__PHAGE_FRONTIER__.actions.setDockU(0.68)));
await capture("Genome delivery", () => call(() => window.__PHAGE_FRONTIER__.actions.setDockU(0.96)));
await capture("Envelope cross-section", async () => {
  await call(() => window.__PHAGE_FRONTIER__.actions.selectCamera("envelope_cross_section"));
  await call(() => window.__PHAGE_FRONTIER__.actions.setDockU(0.86));
});
await capture("Non-compatible isolate", async () => {
  await call(() => window.__PHAGE_FRONTIER__.actions.selectCamera("receptor_docking"));
  await call(() => window.__PHAGE_FRONTIER__.actions.setDockU(1.0));
  await call(() => window.__PHAGE_FRONTIER__.actions.setCompatible(false));
});
await capture("Receptor reduction (resistance)", async () => {
  await call(() => window.__PHAGE_FRONTIER__.actions.setCompatible(true));
  await call(() => window.__PHAGE_FRONTIER__.actions.setResistance(true));
});
await capture("Reset and exploded LUZ19", async () => {
  await call(() => window.__PHAGE_FRONTIER__.actions.setResistance(false));
  await call(() => window.__PHAGE_FRONTIER__.actions.setDockU(0.56));
  await call(() => window.__PHAGE_FRONTIER__.actions.selectCamera("exploded_molecular"));
  await call(() => window.__PHAGE_FRONTIER__.actions.setExploded(true));
});
await capture("Therapeutic pathway", async () => {
  await call(() => window.__PHAGE_FRONTIER__.actions.setExploded(false));
  await call(() => window.__PHAGE_FRONTIER__.actions.selectCamera("therapeutic_pathway"));
});
await capture("Light theme - LUZ19 portrait", async () => {
  await page.getByTestId("theme-toggle").click();
  await call(() => window.__PHAGE_FRONTIER__.actions.selectCamera("phage_portrait"));
});
await capture("Dark theme restored - clinical evidence", async () => {
  await page.getByTestId("theme-toggle").click();
  await call(() => window.__PHAGE_FRONTIER__.actions.openEvidence("summary"));
});
await capture("Generic lytic-cycle teaching sequence", async () => {
  await call(() => window.__PHAGE_FRONTIER__.actions.closeEvidence());
  await call(() => window.__PHAGE_FRONTIER__.actions.setMode("lytic"));
  await call(() => window.__PHAGE_FRONTIER__.actions.setDockU(0.52));
});
await capture("Lysis and progeny release", () => call(() => window.__PHAGE_FRONTIER__.actions.setDockU(0.95)));

writeFileSync(
  resolve(ROOT, "animation", "storyboard.json"),
  JSON.stringify({ capturedAt: new Date().toISOString(), baseUrl: BASE, frameCount: frames.length, frames }, null, 2),
);
console.log(`wrote ${frames.length} film keyframes and animation/storyboard.json`);
await browser.close();
