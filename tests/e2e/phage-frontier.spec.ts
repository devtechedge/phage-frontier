import { expect, test, type Page, type TestInfo } from "@playwright/test";

/**
 * End-to-end checks against the real Blender-exported GLBs.
 *
 * The suite deliberately drives the visible controls for interaction checks and
 * reads the small `window.__PHAGE_FRONTIER__` hook for state that is otherwise
 * internal (active camera, simulation gates, loaded asset provenance).
 */

type HookState = {
  activeCamera: string;
  activeZone: string;
  activeScaleStop: string | null;
  inspectId: string | null;
  dockingU: number;
  dockingPlaying: boolean;
  dockingSpeed: number;
  lyticU: number;
  lyticPlaying: boolean;
  lyticMode: boolean;
  compatible: boolean;
  resistance: boolean;
  biofilmDensity: number;
  showLabels: boolean;
  comparisonMode: boolean;
  exploded: boolean;
  ready: boolean;
  phase: string;
  error: string | null;
  activeStageLabel: string;
  docking: {
    u: number;
    contactLevel: number;
    gPilus: number;
    gDock: number;
    sBind: number;
    sChannel: number;
    sGenome: number;
    sTetherPartial: number;
    driftAway: number;
    originLocal: [number, number, number];
    stageIndex: number;
    phase: string;
    stageLabel: string;
    productiveDocking: boolean;
  };
  lytic: {
    u: number;
    stageIndex: number;
    stageId: string;
    stageLabel: string;
    adsorption: number;
    genomeEntry: number;
    replication: number;
    assembly: number;
    lysis: number;
    release: number;
    disclaimer: string;
  };
};

type AssetInfo = {
  id: string;
  status: string;
  source: string;
  file: string;
  nodes: number;
  triangles: number;
  error: string | null;
};

type SceneInfo = {
  webgl: boolean;
  webglRenderer: string;
  activeZone: string;
  activeCamera: string;
  cameraPosition: [number, number, number];
  cameraTarget: [number, number, number];
  cameraFov: number;
  cameraDistance: number;
  flying: boolean;
  assets: Record<string, AssetInfo>;
  inspection: { selected: string | null; highlightedMeshes: number; dimmedMeshes: number; available: boolean };
  luz19: {
    rootFound: boolean;
    rootSource: string;
    position: [number, number, number] | null;
    fibres: number;
    morphTargets: string[];
    dnaPacked: boolean;
    dnaDelivery: boolean;
    coreChannel: boolean;
    cocktailNodes: number;
    piliFull: boolean;
    piliReduced: boolean;
  };
  lytic: { active: boolean; teachingNodes: number; teachingSource: string; molecularContentHidden: boolean };
  labels: { enabled: boolean; total: number; visible: number };
  frames: number;
  fps: number;
};

const CAMERAS: { key: string; zone: string; scale: string | null }[] = [
  { key: "airway_overview", zone: "airway", scale: "airway" },
  { key: "biofilm_surface", zone: "biofilm", scale: "biofilm" },
  { key: "phage_portrait", zone: "molecular", scale: "virion" },
  { key: "receptor_docking", zone: "molecular", scale: "virion" },
  { key: "envelope_cross_section", zone: "molecular", scale: "bacterium" },
  { key: "exploded_molecular", zone: "molecular", scale: "virion" },
  { key: "therapeutic_pathway", zone: "pathway", scale: null },
  { key: "teaching_lifecycle", zone: "molecular", scale: "bacterium" },
];

const SCALE_STOPS: { id: string; camera: string }[] = [
  { id: "airway", camera: "airway_overview" },
  { id: "biofilm", camera: "biofilm_surface" },
  { id: "bacterium", camera: "envelope_cross_section" },
  { id: "virion", camera: "phage_portrait" },
];

async function state(page: Page): Promise<HookState> {
  return page.evaluate(() => window.__PHAGE_FRONTIER__!.getState() as HookState);
}

async function scene(page: Page): Promise<SceneInfo> {
  const info = await page.evaluate(() => window.__PHAGE_FRONTIER__!.sceneInfo());
  expect(info).not.toBeNull();
  return info as SceneInfo;
}

async function waitReady(page: Page): Promise<{ consoleErrors: string[]; pageErrors: string[] }> {
  const consoleErrors: string[] = [];
  const pageErrors: string[] = [];
  page.on("console", (msg) => {
    if (msg.type() === "error") consoleErrors.push(msg.text());
  });
  page.on("pageerror", (err) => pageErrors.push(err.message));

  await page.goto("/");
  await page.waitForFunction(() => Boolean(window.__PHAGE_FRONTIER__), null, { timeout: 60_000 });
  await page.waitForFunction(() => window.__PHAGE_FRONTIER__?.ready === true, null, { timeout: 120_000 });
  await expect.poll(async () => (await state(page)).phase, { timeout: 60_000 }).toBe("ready");
  // All five GLBs are preloaded; wait until each one reports the real Blender source.
  await expect
    .poll(
      async () => {
        const info = await scene(page);
        return ["airway", "biofilm", "molecular", "pathway", "teaching"].every(
          (id) => info.assets[id]?.status === "loaded" && info.assets[id]?.source === "glb",
        );
      },
      { timeout: 120_000 },
    )
    .toBe(true);
  return { consoleErrors, pageErrors };
}

async function openInspectorOnMobile(page: Page, testInfo: TestInfo): Promise<void> {
  if (testInfo.project.name === "mobile-chromium") {
    await page.getByTestId("inspect-toggle-mobile").click();
    await expect(page.getByTestId("inspector")).toHaveClass(/inspector--mobile-open/);
  }
}

async function closeInspectorOnMobile(page: Page, testInfo: TestInfo): Promise<void> {
  if (testInfo.project.name === "mobile-chromium") {
    // The off-canvas inspector closes when the underlying canvas receives a pointerdown.
    await page.evaluate(() => {
      document.querySelector("#scene-canvas")?.dispatchEvent(new PointerEvent("pointerdown", { bubbles: true }));
    });
    await expect(page.getByTestId("inspector")).not.toHaveClass(/inspector--mobile-open/);
  }
}

async function openControlsOnMobile(page: Page, testInfo: TestInfo): Promise<void> {
  if (testInfo.project.name !== "mobile-chromium") return;
  const toggle = page.getByTestId("controls-toggle");
  if ((await toggle.getAttribute("aria-expanded")) === "false") {
    await toggle.click();
  }
  await expect(toggle).toHaveAttribute("aria-expanded", "true");
}

test.describe("THE PHAGE FRONTIER exhibit", () => {
  test("boots with real Blender-exported GLBs and the evidence separation statement", async ({ page }) => {
    const { consoleErrors, pageErrors } = await waitReady(page);
    const s = await state(page);
    const info = await scene(page);

    expect(s.ready).toBe(true);
    expect(s.error).toBeNull();
    expect(info.webgl).toBe(true);
    expect(info.webglRenderer.length).toBeGreaterThan(0);
    expect(info.frames).toBeGreaterThan(0);
    expect(info.assets.airway.status).toBe("loaded");
    expect(info.assets.airway.source).toBe("glb");
    expect(info.assets.airway.triangles).toBeGreaterThan(100_000);
    expect(info.assets.molecular.triangles).toBeGreaterThan(500_000);
    expect(info.luz19.rootFound).toBe(true);
    expect(info.luz19.rootSource).toBe("glb");
    expect(info.luz19.fibres).toBe(6);
    expect(info.luz19.morphTargets).toContain("Bind_Pilus");
    expect(info.luz19.morphTargets).toContain("Miss_Unbound");
    expect(info.luz19.dnaPacked).toBe(true);
    expect(info.luz19.dnaDelivery).toBe(true);
    expect(info.luz19.coreChannel).toBe(true);

    await expect(page).toHaveTitle(/THE PHAGE FRONTIER/);
    const statement = page.getByTestId("separation-statement");
    await expect(statement).toBeVisible();
    await expect(statement).toContainText("LUZ19 is used only as the molecular structural reference");
    await expect(statement).toContainText("BX004-A");
    await expect(page.getByTestId("asset-status")).toContainText(/airway\.glb/i);
    await expect(page.getByTestId("loading-screen")).toBeHidden();

    expect(pageErrors).toEqual([]);
    expect(consoleErrors).toEqual([]);
  });

  test("all eight camera presets and four scale stops drive the real scene", async ({ page }) => {
    await waitReady(page);

    for (const cam of CAMERAS) {
      await page.getByTestId(`camera-${cam.key}`).click();
      await expect.poll(async () => (await state(page)).activeCamera).toBe(cam.key);
      await expect.poll(async () => (await scene(page)).activeCamera).toBe(cam.key);
      const s = await state(page);
      expect(s.activeZone).toBe(cam.zone);
      if (cam.scale) expect(s.activeScaleStop).toBe(cam.scale);
      const info = await scene(page);
      expect(info.assets[cam.zone].source).toBe("glb");
    }

    for (const stop of SCALE_STOPS) {
      await page.getByTestId(`scale-stop-${stop.id}`).click();
      await expect.poll(async () => (await state(page)).activeCamera).toBe(stop.camera);
      await expect.poll(async () => (await state(page)).activeScaleStop).toBe(stop.id);
    }

    // Return to Story is visible and restores a preset camera pose.
    await page.getByTestId("camera-airway_overview").click();
    await expect(page.getByTestId("return-to-story")).toBeVisible();
    await page.getByTestId("return-to-story").click();
    await expect.poll(async () => (await state(page)).activeCamera).toBe("airway_overview");
  });

  test("orbit drag, wheel zoom and Return to Story work on the WebGL canvas", async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== "desktop-chromium", "desktop pointer gesture check");
    await waitReady(page);
    await page.getByTestId("camera-receptor_docking").click();
    await expect.poll(async () => (await scene(page)).activeCamera).toBe("receptor_docking");
    const before = await scene(page);

    // Use a point on the open canvas away from the label buttons (which sit
    // around the virion in the centre) and away from the chrome overlays.
    const clearX = 980;
    const clearY = 560;
    await page.mouse.move(clearX, clearY);
    await page.mouse.down();
    await page.mouse.move(clearX + 100, clearY + 35, { steps: 12 });
    await page.mouse.up();
    await expect
      .poll(async () => {
        const now = await scene(page);
        return Math.hypot(
          now.cameraPosition[0] - before.cameraPosition[0],
          now.cameraPosition[1] - before.cameraPosition[1],
          now.cameraPosition[2] - before.cameraPosition[2],
        );
      })
      .toBeGreaterThan(0.5);

    const afterOrbit = await scene(page);
    await page.mouse.move(clearX, clearY);
    await page.mouse.wheel(0, -420);
    await expect
      .poll(async () => Math.abs((await scene(page)).cameraDistance - afterOrbit.cameraDistance))
      .toBeGreaterThan(0.05);

    // Right-button drag pans the orbit target.
    const beforePan = await scene(page);
    await page.mouse.move(clearX, clearY);
    await page.mouse.down({ button: "right" });
    await page.mouse.move(clearX + 80, clearY + 40, { steps: 10 });
    await page.mouse.up({ button: "right" });
    await expect
      .poll(async () => {
        const now = await scene(page);
        return Math.hypot(
          now.cameraTarget[0] - beforePan.cameraTarget[0],
          now.cameraTarget[1] - beforePan.cameraTarget[1],
          now.cameraTarget[2] - beforePan.cameraTarget[2],
        );
      })
      .toBeGreaterThan(0.05);

    await page.getByTestId("return-to-story").click();
    await expect.poll(async () => (await scene(page)).flying).toBe(false);
    await expect.poll(async () => (await state(page)).activeCamera).toBe("receptor_docking");
  });

  test("theme toggle switches to the silver light palette and persists before app boot", async ({ page }, testInfo) => {
    await waitReady(page);
    const root = page.locator("html");
    const toggle = page.getByTestId("theme-toggle");

    await expect(root).toHaveAttribute("data-theme", "dark");
    await expect(toggle).toHaveAttribute("aria-label", "Switch to light mode");
    if (testInfo.project.name === "desktop-chromium") {
      const scrollbarAtRest = () =>
        page.evaluate(() => getComputedStyle(document.querySelector(".inspector__body") as HTMLElement).scrollbarColor);
      expect(await scrollbarAtRest()).toBe("rgba(0, 0, 0, 0) rgba(0, 0, 0, 0)");
      await page.hover(".inspector__body");
      await expect.poll(scrollbarAtRest).toContain("240, 233, 219");
      await page.mouse.move(10, 10);
      await expect.poll(scrollbarAtRest).toBe("rgba(0, 0, 0, 0) rgba(0, 0, 0, 0)");
    }
    await toggle.click();
    await expect(root).toHaveAttribute("data-theme", "light");
    await expect(toggle).toHaveAttribute("aria-label", "Switch to dark mode");
    expect(await page.evaluate(() => localStorage.getItem("phage-frontier-theme"))).toBe("light");
    expect(
      await page.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue("--ivory").trim().toLowerCase()),
    ).toBe("#0b1a1e");
    expect(
      await page.evaluate(() => getComputedStyle(document.querySelector(".masthead") as HTMLElement).backgroundImage),
    ).not.toBe("none");
    if (testInfo.project.name === "desktop-chromium") {
      await page.hover(".inspector__body");
      await expect
        .poll(() =>
          page.evaluate(() => getComputedStyle(document.querySelector(".inspector__body") as HTMLElement).scrollbarColor),
        )
        .toContain("12, 38, 43, 0.32");
      await page.mouse.move(10, 10);
    }

    if (testInfo.project.name === "mobile-chromium") {
      const widths = await page.evaluate(() => ({
        doc: document.documentElement.scrollWidth,
        body: document.body.scrollWidth,
        inner: window.innerWidth,
      }));
      expect(widths.doc).toBeLessThanOrEqual(widths.inner + 1);
      expect(widths.body).toBeLessThanOrEqual(widths.inner + 1);
    }

    // The same-origin boot script must apply the stored theme before any app work.
    await page.goto("/", { waitUntil: "domcontentloaded" });
    expect(await page.evaluate(() => document.documentElement.dataset.theme)).toBe("light");
    await page.waitForFunction(() => window.__PHAGE_FRONTIER__?.ready === true, null, { timeout: 120_000 });
    await expect(toggle).toHaveAttribute("aria-label", "Switch to dark mode");
    await toggle.click();
    await expect(root).toHaveAttribute("data-theme", "dark");
    await expect(toggle).toHaveAttribute("aria-label", "Switch to light mode");
  });

  test("inspection isolates one glTF component and shows its provenance note", async ({ page }, testInfo) => {
    await waitReady(page);
    await page.getByTestId("camera-phage_portrait").click();
    await openInspectorOnMobile(page, testInfo);
    await page.getByTestId("inspect-capsid").click();
    await expect.poll(async () => (await state(page)).inspectId).toBe("capsid");

    const info = await scene(page);
    expect(info.inspection.selected).toBe("capsid");
    expect(info.inspection.highlightedMeshes).toBeGreaterThan(0);
    expect(info.inspection.dimmedMeshes).toBeGreaterThan(0);

    const annotation = page.getByTestId("inspection-annotation");
    await expect(annotation).toContainText("Icosahedral capsid (gp32)");
    await expect(annotation).toContainText("OBSERVED STRUCTURE");
    await expect(annotation).toContainText("63.6-66.8 nm");

    await page.getByTestId("clear-inspection").click();
    await expect.poll(async () => (await state(page)).inspectId).toBeNull();
    expect((await scene(page)).inspection.highlightedMeshes).toBe(0);
    await closeInspectorOnMobile(page, testInfo);
  });

  test("docking timeline is deterministic across compatible, incompatible and resistance states", async ({ page }, testInfo) => {
    await waitReady(page);
    await openControlsOnMobile(page, testInfo);
    await page.getByTestId("camera-receptor_docking").click();
    await expect.poll(async () => (await state(page)).activeCamera).toBe("receptor_docking");

    await page.getByTestId("timeline-scrub").fill("1");
    await expect.poll(async () => (await state(page)).dockingU).toBe(1);
    const compatible = await state(page);
    expect(compatible.docking.stageLabel).toBe("Genome delivery through core channel");
    expect(compatible.docking.gDock).toBeCloseTo(1, 6);
    expect(compatible.docking.sChannel).toBeCloseTo(1, 6);
    expect(compatible.docking.sGenome).toBeCloseTo(1, 6);
    expect(compatible.docking.driftAway).toBe(0);
    expect(compatible.docking.productiveDocking).toBe(true);

    await page.getByTestId("incompatible-toggle").click();
    await expect.poll(async () => (await state(page)).compatible).toBe(false);
    await expect.poll(async () => (await state(page)).docking.sGenome).toBe(0);
    const incompatible = await state(page);
    expect(incompatible.docking.stageLabel).toBe("Non-compatible isolate: no productive adsorption");
    expect(incompatible.docking.gDock).toBe(0);
    expect(incompatible.docking.sChannel).toBe(0);
    expect(incompatible.docking.driftAway).toBeGreaterThan(0.9);
    expect(incompatible.docking.productiveDocking).toBe(false);
    await expect(page.getByTestId("stage-label")).toContainText("Non-compatible isolate");

    await page.getByTestId("compatible-toggle").click();
    await page.getByTestId("resistance-toggle").check({ force: true });
    await expect.poll(async () => (await state(page)).resistance).toBe(true);
    await expect.poll(async () => (await state(page)).docking.sGenome).toBe(0);
    const resistance = await state(page);
    expect(resistance.docking.stageLabel).toBe("Receptor reduction: tethered, polar docking blocked");
    expect(resistance.docking.gDock).toBe(0);
    expect(resistance.docking.sTetherPartial).toBeCloseTo(0.3, 6);
    expect(resistance.docking.driftAway).toBe(0);
    expect(resistance.docking.productiveDocking).toBe(false);
    await page.getByTestId("resistance-toggle").uncheck({ force: true });
  });

  test("biofilm barrier lowers modeled contact and transport controls play, pause, step and reset", async ({ page }, testInfo) => {
    await waitReady(page);
    await openControlsOnMobile(page, testInfo);
    await page.getByTestId("camera-receptor_docking").click();
    await page.getByTestId("timeline-scrub").fill("1");
    await expect.poll(async () => (await state(page)).dockingU).toBe(1);
    const defaultContact = (await state(page)).docking.contactLevel;

    await page.getByTestId("biofilm-slider").fill("0.95");
    await expect.poll(async () => (await state(page)).biofilmDensity).toBe(0.95);
    const dense = await state(page);
    expect(dense.docking.contactLevel).toBeLessThan(defaultContact);
    expect(dense.docking.sGenome).toBeLessThan(1);
    await expect(page.getByTestId("dock-caveat")).toContainText("Conceptual illustration only");

    await page.getByTestId("biofilm-slider").fill("0.35");
    await page.getByTestId("timeline-reset").click();
    await expect.poll(async () => (await state(page)).dockingU).toBe(0);
    await page.getByTestId("timeline-play").click();
    await expect.poll(async () => (await state(page)).dockingPlaying).toBe(true);
    await expect.poll(async () => (await state(page)).dockingU, { timeout: 6000 }).toBeGreaterThan(0.05);
    await page.getByTestId("timeline-play").click();
    await expect.poll(async () => (await state(page)).dockingPlaying).toBe(false);
    const paused = (await state(page)).dockingU;
    await page.waitForTimeout(350);
    expect((await state(page)).dockingU).toBeCloseTo(paused, 9);

    await page.getByTestId("timeline-step-forward").click();
    await expect.poll(async () => (await state(page)).dockingU).toBeGreaterThan(paused);
    const stepped = (await state(page)).dockingU;
    await page.getByTestId("timeline-step-back").click();
    await expect.poll(async () => (await state(page)).dockingU).toBeLessThan(stepped);
    await page.getByTestId("timeline-speed").selectOption("2");
    expect((await state(page)).dockingSpeed).toBe(2);
    await page.getByTestId("timeline-reset").click();
    await expect.poll(async () => (await state(page)).dockingU).toBe(0);
  });

  test("generic lytic-cycle mode is separate, labelled conceptual and animates the teaching GLB", async ({ page }) => {
    await waitReady(page);
    await page.getByTestId("mode-lytic").click();
    await expect.poll(async () => (await state(page)).lyticMode).toBe(true);
    await expect.poll(async () => (await state(page)).activeCamera).toBe("teaching_lifecycle");

    const s = await state(page);
    expect(s.lytic.disclaimer).toContain("Not a time-resolved LUZ19 movie");
    const info = await scene(page);
    expect(info.lytic.active).toBe(true);
    expect(info.lytic.teachingSource).toBe("glb");
    expect(info.lytic.teachingNodes).toBeGreaterThan(10);
    expect(info.assets.teaching.source).toBe("glb");
    await expect(page.getByTestId("stage-badge")).toContainText("CONCEPTUAL TEACHING SEQUENCE");

    await page.getByTestId("timeline-scrub").fill("0.95");
    await expect.poll(async () => (await state(page)).lyticU).toBe(0.95);
    const late = await state(page);
    expect(late.lytic.stageLabel).toBe("Lysis and progeny release");
    expect(late.lytic.lysis).toBeGreaterThan(0.6);
    expect(late.lytic.release).toBeGreaterThan(0.6);
    const lateInfo = await scene(page);
    expect(lateInfo.lytic.active).toBe(true);
    expect(lateInfo.lytic.molecularContentHidden).toBe(true);

    await page.getByTestId("mode-docking").click();
    await expect.poll(async () => (await state(page)).lyticMode).toBe(false);
  });

  test("biofilm matrix, comparison, labels and exploded controls update the GLB scene", async ({ page }, testInfo) => {
    await waitReady(page);
    await openControlsOnMobile(page, testInfo);
    await page.getByTestId("camera-receptor_docking").click();
    await expect.poll(async () => (await state(page)).activeCamera).toBe("receptor_docking");

    await page.getByTestId("cocktail-toggle").click();
    await expect.poll(async () => (await state(page)).comparisonMode).toBe(true);
    await expect.poll(async () => (await scene(page)).luz19.cocktailNodes).toBeGreaterThan(0);
    await expect(page.getByTestId("dock-caveat")).toContainText("Illustrative cocktail silhouettes only");
    await page.getByTestId("single-toggle").click();
    await expect.poll(async () => (await state(page)).comparisonMode).toBe(false);

    await page.getByTestId("labels-toggle").uncheck({ force: true });
    await expect.poll(async () => (await state(page)).showLabels).toBe(false);
    expect((await scene(page)).labels.enabled).toBe(false);
    expect((await scene(page)).labels.visible).toBe(0);
    await page.getByTestId("labels-toggle").check({ force: true });
    await expect.poll(async () => (await scene(page)).labels.enabled).toBe(true);

    await page.getByTestId("explode-toggle").check({ force: true });
    await expect.poll(async () => (await state(page)).exploded).toBe(true);
    await page.getByTestId("explode-toggle").uncheck({ force: true });
    await expect.poll(async () => (await state(page)).exploded).toBe(false);

    // Selecting the exploded camera preset should also enable the exploded assembly.
    await page.getByTestId("camera-exploded_molecular").click();
    await expect.poll(async () => (await state(page)).activeCamera).toBe("exploded_molecular");
    await expect.poll(async () => (await state(page)).exploded).toBe(true);
  });

  test("clinical evidence drawer separates LUZ19 from both human studies and names their limits", async ({ page }) => {
    await waitReady(page);
    await page.getByTestId("open-evidence").click();
    const drawer = page.getByTestId("evidence-drawer");
    await expect(drawer).toBeVisible();
    await expect(drawer).toContainText("LUZ19 is used only as the molecular structural reference");
    await expect(drawer).toContainText("It was NOT the phage cocktail used in the BX004-A trial");
    await expect(drawer).toContainText("9 adults randomised: 7 received BX004-A and 2 received placebo");
    await expect(drawer).toContainText("BMX-P1");
    await expect(drawer).toContainText("None of these is LUZ19");
    await expect(drawer).toContainText("There was NO control group");
    await expect(drawer).toContainText("10^4 CFU/mL");
    await expect(drawer).toContainText("6 percentage points");
    await expect(drawer).toContainText("21 September 2026");
    await expect(drawer).toContainText("over 60 recommendations");
    await expect(drawer).toContainText("not medical advice");
    await expect(drawer).toContainText("Not a time-resolved LUZ19 movie");

    await page.getByTestId("close-evidence").click();
    await expect(drawer).toBeHidden();
  });

  test("mobile layout fits the viewport and its drawer, evidence and timeline stay usable", async ({ page }, testInfo) => {
    test.skip(testInfo.project.name !== "mobile-chromium", "mobile viewport check");
    await waitReady(page);

    const overflow = await page.evaluate(() => ({
      doc: document.documentElement.scrollWidth,
      body: document.body.scrollWidth,
      inner: window.innerWidth,
      height: window.innerHeight,
    }));
    expect(overflow.doc).toBeLessThanOrEqual(overflow.inner + 1);
    expect(overflow.body).toBeLessThanOrEqual(overflow.inner + 1);

    // The mobile inspection drawer opens from the Inspect button and can select a structure.
    await openInspectorOnMobile(page, testInfo);
    await page.getByTestId("inspect-fibres").click();
    await expect.poll(async () => (await state(page)).inspectId).toBe("fibres");
    await page.getByTestId("clear-inspection").click();
    await expect.poll(async () => (await state(page)).inspectId).toBeNull();
    await closeInspectorOnMobile(page, testInfo);

    // Timeline play/pause remains reachable at the bottom of the 390x844 viewport.
    await page.getByTestId("timeline-reset").click();
    await page.getByTestId("timeline-play").click();
    await expect.poll(async () => (await state(page)).dockingU, { timeout: 6000 }).toBeGreaterThan(0.04);
    await page.getByTestId("timeline-play").click();

    // The evidence drawer is full width on mobile and closes again.
    await page.getByTestId("open-evidence").click();
    await expect(page.getByTestId("evidence-drawer")).toBeVisible();
    await page.getByTestId("close-evidence").click();
    await expect(page.getByTestId("evidence-drawer")).toBeHidden();
  });

  test("missing GLBs produce an explicit error with a working schematic fallback", async ({ page }) => {
    await page.route("**/assets/*.glb", (route) => route.fulfill({ status: 404, body: "not found" }));
    await page.route("**/assets/manifest.json", (route) => route.fulfill({ status: 404, body: "not found" }));
    await page.goto("/");
    await expect(page.getByTestId("error-panel")).toBeVisible({ timeout: 60_000 });
    await expect(page.getByTestId("error-panel")).toContainText("could not be loaded");
    await expect(page.getByTestId("retry-assets")).toBeVisible();
    await page.getByTestId("use-fallback").click();
    await page.waitForFunction(() => window.__PHAGE_FRONTIER__?.ready === true, null, { timeout: 60_000 });
    await expect.poll(async () => (await state(page)).phase).toBe("ready");
    const info = await scene(page);
    expect(["fallback"]).toContain(info.assets.airway.status);
    expect(info.assets.airway.source).toBe("placeholder");
    await expect(page.getByTestId("asset-status")).toContainText("PLACEHOLDER");
  });
});
