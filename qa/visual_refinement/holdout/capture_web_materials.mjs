#!/usr/bin/env node
/**
 * Web material-fidelity capture harness (workstream E of the visual refinement).
 *
 * Loads the production preview in system Chrome with hardware ANGLE/D3D11, records
 * load timings, frame times, GPU draw-call counts, the runtime material report exposed
 * by `__PHAGE_FRONTIER__.getExtraInfo().materials`, inspection/density behaviour and
 * a screenshot per camera preset.
 *
 * Usage:
 *   node qa/visual_refinement/holdout/capture_web_materials.mjs \
 *     --label before --base http://localhost:4173 \
 *     [--out qa/visual_refinement/web_materials] \
 *     [--biofilm-glb <path-to-biofilm.glb>] \
 *     [--views all|airway_overview,biofilm_surface] \
 *     [--repeats 3] [--no-shots]
 *
 * --biofilm-glb routes /assets/biofilm.glb to a local file (used to prove the
 * vertex-colour export without rewriting public/assets).
 */
import { chromium } from "playwright";
import { createHash } from "node:crypto";
import { mkdirSync, readFileSync, writeFileSync, statSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..", "..");

function arg(name, fallback = null) {
  const i = process.argv.indexOf("--" + name);
  if (i >= 0 && i + 1 < process.argv.length) return process.argv[i + 1];
  const prefix = "--" + name + "=";
  const hit = process.argv.find((a) => a.startsWith(prefix));
  return hit ? hit.slice(prefix.length) : fallback;
}
function flag(name) {
  return process.argv.includes("--" + name);
}

const LABEL = arg("label", "run");
const BASE = arg("base", "http://localhost:4173");
const OUT = resolve(ROOT, arg("out", "qa/visual_refinement/web_materials"));
const BIOFILM_GLB = arg("biofilm-glb", null);
const REPEATS = Number(arg("repeats", "3"));
const NOTE = arg("note", "");
const NO_SHOTS = flag("no-shots");
const VIEWS_ARG = arg("views", "all");
const SHOT_DIR = resolve(OUT, LABEL);
mkdirSync(SHOT_DIR, { recursive: true });

const ALL_VIEWS = [
  { id: "01-airway-overview", run: async (page) => page.evaluate(() => window.__PHAGE_FRONTIER__.actions.selectCamera("airway_overview")) },
  { id: "02-biofilm-surface", run: async (page) => page.evaluate(() => window.__PHAGE_FRONTIER__.actions.selectCamera("biofilm_surface")) },
  { id: "03-phage-portrait", run: async (page) => page.evaluate(() => window.__PHAGE_FRONTIER__.actions.selectCamera("phage_portrait")) },
  {
    id: "04-receptor-docking",
    run: async (page) =>
      page.evaluate(async () => {
        await window.__PHAGE_FRONTIER__.actions.selectCamera("receptor_docking");
        window.__PHAGE_FRONTIER__.actions.setDockU(0.52);
      }),
  },
  {
    id: "05-envelope-cross-section",
    run: async (page) =>
      page.evaluate(async () => {
        await window.__PHAGE_FRONTIER__.actions.selectCamera("envelope_cross_section");
        window.__PHAGE_FRONTIER__.actions.setDockU(0.86);
      }),
  },
  { id: "06-exploded-molecular", run: async (page) => page.evaluate(() => window.__PHAGE_FRONTIER__.actions.selectCamera("exploded_molecular")) },
  { id: "07-therapeutic-pathway", run: async (page) => page.evaluate(() => window.__PHAGE_FRONTIER__.actions.selectCamera("therapeutic_pathway")) },
  {
    id: "08-teaching-lifecycle",
    run: async (page) =>
      page.evaluate(async () => {
        await window.__PHAGE_FRONTIER__.actions.setMode("lytic");
        window.__PHAGE_FRONTIER__.actions.setDockU(0.95);
      }),
  },
  {
    id: "09-inspection-capsid",
    run: async (page) =>
      page.evaluate(async () => {
        await window.__PHAGE_FRONTIER__.actions.selectCamera("phage_portrait");
        await window.__PHAGE_FRONTIER__.actions.inspect("capsid");
      }),
  },
  {
    // inspect("outer_membrane") is hinted to envelope_cross_section, so this is the
    // heavy 1440-draw-call molecular inspection state (the worst-case frame).
    id: "09b-inspection-outer-membrane",
    run: async (page) =>
      page.evaluate(async () => {
        await window.__PHAGE_FRONTIER__.actions.selectCamera("biofilm_surface");
        await window.__PHAGE_FRONTIER__.actions.inspect("outer_membrane");
      }),
  },
  {
    id: "09c-inspection-matrix",
    run: async (page) =>
      page.evaluate(async () => {
        await window.__PHAGE_FRONTIER__.actions.selectCamera("biofilm_surface");
        await window.__PHAGE_FRONTIER__.actions.inspect("matrix");
      }),
  },
];
const views = VIEWS_ARG === "all" ? ALL_VIEWS : ALL_VIEWS.filter((v) => VIEWS_ARG.split(",").includes(v.id));

const launchArgs =
  process.platform === "win32"
    ? ["--use-angle=d3d11", "--ignore-gpu-blocklist", "--enable-gpu"]
    : ["--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"];
const channel = process.platform === "win32" ? "chrome" : undefined;

const INIT_SCRIPT = `
(() => {
  window.__PF_NAV_T0__ = performance.now();
  const stats = { drawCalls: 0, frames: 0, programs: 0 };
  window.__PF_GL_STATS__ = stats;
  const W = window.WebGL2RenderingContext && window.WebGL2RenderingContext.prototype;
  if (W) {
    for (const fn of ["drawElements", "drawArrays", "drawElementsInstanced", "drawArraysInstanced"]) {
      const orig = W[fn];
      if (!orig) continue;
      W[fn] = function (...args) {
        stats.drawCalls += 1;
        return orig.apply(this, args);
      };
    }
    const cp = W.createProgram;
    if (cp) {
      W.createProgram = function (...args) {
        stats.programs += 1;
        return cp.apply(this, args);
      };
    }
  }
})();
`;

function sha256(buf) {
  return createHash("sha256").update(buf).digest("hex");
}

const browser = await chromium.launch({ channel, headless: true, args: launchArgs });
const runs = [];
let materialReport = null;
let firstPage = null;
let firstLogs = null;
let biofilmRouteInfo = null;

for (let r = 0; r < REPEATS; r += 1) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const page = await context.newPage();
  const logs = [];
  page.on("console", (msg) => {
    if (msg.type() === "error" || msg.type() === "warning") logs.push(`console.${msg.type()}: ${msg.text().slice(0, 600)}`);
  });
  page.on("pageerror", (err) => logs.push(`pageerror: ${err.message}`));
  page.on("requestfailed", (req) => logs.push(`requestfailed: ${req.url()} ${req.failure()?.errorText}`));
  await page.addInitScript(INIT_SCRIPT);
  if (BIOFILM_GLB) {
    const body = readFileSync(BIOFILM_GLB);
    await page.route(/\/assets\/biofilm\.glb(\?.*)?$/, async (route) => {
      await route.fulfill({ status: 200, contentType: "model/gltf-binary", body });
    });
    biofilmRouteInfo = { path: BIOFILM_GLB, bytes: body.length, sha256: sha256(body) };
  }
  const navStart = Date.now();
  await page.goto(BASE, { waitUntil: "domcontentloaded", timeout: 120_000 });
  await page.waitForFunction(() => Boolean(window.__PHAGE_FRONTIER__), null, { timeout: 60_000 });
  const readyMs = await page.evaluate(() => performance.now());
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
    { timeout: 180_000 },
  );
  const allAssetsMs = await page.evaluate(() => performance.now());
  await page.waitForTimeout(1800);
  const info = await page.evaluate(() => window.__PHAGE_FRONTIER__.sceneInfo());
  const extra = await page.evaluate(() => window.__PHAGE_FRONTIER__.getExtraInfo());
  const resources = await page.evaluate(() =>
    performance
      .getEntriesByType("resource")
      .filter((e) => /\.(glb|json|js|css)(\?|$)/.test(e.name))
      .map((e) => ({ name: e.name.replace(location.origin, ""), durationMs: Math.round(e.duration), transferSize: e.transferSize, decodedBodySize: e.decodedBodySize })),
  );
  const fpsMeasure = await page.evaluate(
    () =>
      new Promise((resolve) => {
        const stats = window.__PF_GL_STATS__;
        const startCalls = stats.drawCalls;
        const t0 = performance.now();
        const frameTimes = [];
        let last = t0;
        let frames = 0;
        const tick = (now) => {
          frameTimes.push(now - last);
          last = now;
          frames += 1;
          if (now - t0 < 2500) requestAnimationFrame(tick);
          else {
            const seconds = (now - t0) / 1000;
            frameTimes.shift();
            const sorted = [...frameTimes].sort((a, b) => a - b);
            const pct = (p) => sorted[Math.min(sorted.length - 1, Math.floor(sorted.length * p))];
            resolve({
              seconds,
              frames,
              rafFps: Math.round((frames / seconds) * 10) / 10,
              drawCalls: stats.drawCalls - startCalls,
              drawCallsPerFrame: Math.round(((stats.drawCalls - startCalls) / frames) * 10) / 10,
              frameMsP50: Math.round(pct(0.5) * 100) / 100,
              frameMsP95: Math.round(pct(0.95) * 100) / 100,
              appFps: window.__PHAGE_FRONTIER__.sceneInfo()?.fps ?? null,
              webglRenderer: window.__PHAGE_FRONTIER__.sceneInfo()?.webglRenderer ?? null,
            });
          }
        };
        requestAnimationFrame((now) => {
          last = now;
          tick(now);
        });
      }),
  );
  const run = {
    repeat: r,
    wallMsToGoto: Date.now() - navStart,
    performanceNowAtHook: Math.round(readyMs),
    performanceNowAtAllAssetsLoaded: Math.round(allAssetsMs),
    webglRenderer: info?.webglRenderer ?? null,
    assetStatuses: Object.fromEntries(
      Object.entries(info?.assets ?? {}).map(([k, v]) => [k, { status: v.status, source: v.source, nodes: v.nodes, meshes: v.meshes, triangles: v.triangles, loadedBytes: v.loadedBytes }]),
    ),
    firstFrame: fpsMeasure,
    materialsSummary: extra?.materials
      ? {
          tier: extra.materials.tier,
          tierSource: extra.materials.tierSource,
          softwareRenderer: extra.materials.softwareRenderer,
          sourceMaterialInstances: extra.materials.sourceMaterialInstances,
          runtimeMaterialCount: extra.materials.runtimeMaterialCount,
          reusedRuntimeMaterials: extra.materials.reusedRuntimeMaterials,
          unmapped: extra.materials.unmapped,
          vertexColorMeshes: extra.materials.vertexColorMeshes,
          vertexTintedMaterials: extra.materials.vertexTintedMaterials,
        }
      : null,
    resources,
    logs,
  };
  runs.push(run);
  console.log(
    `[${LABEL}] run ${r + 1}/${REPEATS}: ready=${run.performanceNowAtHook}ms assets=${run.performanceNowAtAllAssetsLoaded}ms renderer=${run.webglRenderer} fps=${fpsMeasure.rafFps} drawCalls/frame=${fpsMeasure.drawCallsPerFrame} tier=${run.materialsSummary?.tier ?? "n/a"}`,
  );
  if (r === 0) {
    materialReport = extra?.materials ?? null;
    firstPage = page;
    firstLogs = logs;
  } else {
    await context.close();
  }
}

const viewsReport = [];
let inspectionReport = null;
let densityReport = null;
let rendererExtra = null;
let hookExtra = null;

if (firstPage && !NO_SHOTS) {
  const page = firstPage;
  for (const view of views) {
    await view.run(page);
    await page.waitForTimeout(1900);
    const file = resolve(SHOT_DIR, `${view.id}.png`);
    const buf = await page.screenshot({ path: file, fullPage: false });
    const perf = await page.evaluate(
      () =>
        new Promise((resolve) => {
          const stats = window.__PF_GL_STATS__;
          const startCalls = stats.drawCalls;
          const t0 = performance.now();
          const frameTimes = [];
          let last = t0;
          let frames = 0;
          const tick = (now) => {
            frameTimes.push(now - last);
            last = now;
            frames += 1;
            if (now - t0 < 2500) requestAnimationFrame(tick);
            else {
              const seconds = (now - t0) / 1000;
              frameTimes.shift();
              const sorted = [...frameTimes].sort((a, b) => a - b);
              const pct = (p) => sorted[Math.min(sorted.length - 1, Math.floor(sorted.length * p))];
              resolve({
                rafFps: Math.round((frames / seconds) * 10) / 10,
                drawCallsPerFrame: Math.round(((stats.drawCalls - startCalls) / frames) * 10) / 10,
                frameMsP50: Math.round(pct(0.5) * 100) / 100,
                frameMsP95: Math.round(pct(0.95) * 100) / 100,
                appFps: window.__PHAGE_FRONTIER__.sceneInfo()?.fps ?? null,
              });
            }
          };
          requestAnimationFrame((now) => {
            last = now;
            tick(now);
          });
        }),
    );
    const info = await page.evaluate(() => window.__PHAGE_FRONTIER__.sceneInfo());
    viewsReport.push({
      id: view.id,
      file: file.replace(ROOT + "\\", "").replace(ROOT + "/", "").replace(/\\/g, "/"),
      bytes: statSync(file).size,
      sha256: sha256(buf),
      perf,
      activeCamera: info?.activeCamera ?? null,
      activeZone: info?.activeZone ?? null,
      camera: info
        ? {
            position: info.cameraPosition.map((v) => Math.round(v * 1000) / 1000),
            target: info.cameraTarget.map((v) => Math.round(v * 1000) / 1000),
            distance: Math.round(info.cameraDistance * 1000) / 1000,
            fov: Math.round(info.cameraFov * 1000) / 1000,
          }
        : null,
      inspection: info?.inspection ?? null,
      labels: info?.labels ?? null,
      luz19: info
        ? { rootFound: info.luz19.rootFound, fibres: info.luz19.fibres, morphTargets: info.luz19.morphTargets }
        : null,
      lytic: info?.lytic ?? null,
    });
    console.log(
      `[${LABEL}] shot ${view.id}: fps=${perf.rafFps} drawCalls/frame=${perf.drawCallsPerFrame} p95=${perf.frameMsP95}ms bytes=${statSync(file).size}`,
    );
  }

  // --- inspection restore / dimming evidence (clean state first) ---
  await page.evaluate(async () => {
    await window.__PHAGE_FRONTIER__.actions.clearInspection();
    await window.__PHAGE_FRONTIER__.actions.selectCamera("phage_portrait");
  });
  await page.waitForTimeout(1600);
  const beforeInspect = await page.evaluate(() => window.__PHAGE_FRONTIER__.sceneInfo()?.inspection ?? null);
  await page.evaluate(() => window.__PHAGE_FRONTIER__.actions.inspect("capsid"));
  await page.waitForTimeout(800);
  const duringInspect = await page.evaluate(() => window.__PHAGE_FRONTIER__.sceneInfo()?.inspection ?? null);
  await page.evaluate(() => window.__PHAGE_FRONTIER__.actions.clearInspection());
  await page.waitForTimeout(800);
  const afterInspect = await page.evaluate(() => window.__PHAGE_FRONTIER__.sceneInfo()?.inspection ?? null);
  inspectionReport = { beforeInspect, duringInspect, afterInspect };

  // --- biofilm density slider evidence on upgraded materials ---
  await page.evaluate(async () => {
    await window.__PHAGE_FRONTIER__.actions.selectCamera("biofilm_surface");
  });
  await page.waitForTimeout(1600);
  await page.evaluate(() => window.__PHAGE_FRONTIER__.actions.setBiofilmDensity(0.85));
  await page.waitForTimeout(600);
  const densityExtra = await page.evaluate(() => window.__PHAGE_FRONTIER__.getExtraInfo());
  densityReport = {
    density: 0.85,
    expectedMatrixOpacity: Math.round((0.16 + 0.56 * 0.85) * 1000) / 1000,
    matrixMaterials: (densityExtra?.materials?.materials ?? [])
      .filter((m) =>
        ["M_Biofilm_Matrix", "M_Biofilm_Matrix_Concept", "M_Flagellum", "M_Biofilm_EPS_Sheet", "M_Biofilm_EPS_Socket", "M_Biofilm_EPS_Strand", "M_Biofilm_EPS_Fibril", "M_Airway_Biofilm_EPS_Gel", "M_Mucus_Ridge_Gel"].includes(m.name),
      )
      .map((m) => ({ name: m.name, variant: m.variant, transparent: m.transparent, opacity: m.opacity, depthWrite: m.depthWrite })),
  };
  await page.evaluate(() => window.__PHAGE_FRONTIER__.actions.setBiofilmDensity(0.35));

  hookExtra = await page.evaluate(() => {
    const x = window.__PHAGE_FRONTIER__.getExtraInfo();
    delete x.materials;
    return x;
  });
  rendererExtra = hookExtra?.renderer ?? null;
  await page.context().close();
}

const report = {
  label: LABEL,
  capturedAt: new Date().toISOString(),
  base: BASE,
  note: NOTE,
  playwright: { channel, headless: true, args: launchArgs, viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 },
  biofilmGlbOverride: biofilmRouteInfo,
  environment: {
    browserVersion: browser.version(),
    hardwareConcurrency: 8,
  },
  runs,
  views: viewsReport,
  inspection: inspectionReport,
  density: densityReport,
  renderer: rendererExtra,
  hookExtraWithoutMaterials: hookExtra,
  materialReport,
  consoleLogsFirstRun: firstLogs,
};
writeFileSync(resolve(SHOT_DIR, "report.json"), JSON.stringify(report, null, 2));
console.log(`[${LABEL}] wrote ${resolve(SHOT_DIR, "report.json")} (${runs.length} runs, ${viewsReport.length} shots)`);
await browser.close();
