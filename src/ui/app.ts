/**
 * THE PHAGE FRONTIER - application controller.
 *
 * Wires the framework-free store (src/sim/store.ts) to the Three.js scene
 * (src/scene/ExhibitScene.ts) and the DOM interface. All UI state lives in the
 * store; transient UI-only state (drawers, collapse, loading, explode toggle)
 * lives here.
 */
import {
  CAMERAS,
  CAMERA_BEATS,
  CAMERA_BY_KEY,
  CLINICAL,
  INSPECTION_BY_ID,
  INSPECTION_GROUPS,
  INSPECTION_ITEMS,
  INSPECTION_VIEW_HINTS,
  SCALE_STOPS,
  SCENE_SPEC,
  SOURCES,
  ZONES,
  type AssetZoneId,
  type CameraSpec,
  type InspectionItem,
  type ZoneId,
} from "../content/spec";
import { AssetManager, ASSET_ZONE_IDS } from "../scene/AssetManager";
import { ExhibitScene, WebGLUnavailableError } from "../scene/ExhibitScene";
import type { SceneInfo, ZoneStats } from "../scene/types";
import {
  createAppStore,
  DOCKING_STAGES,
  LYTIC_STAGES,
  selectDockingState,
  selectLyticState,
  type AppState,
  type CameraKey,
  type ClockSpeed,
  type DockingState,
  type LyticState,
} from "../sim";
import { el, svgIcon } from "./dom";
import { buildEvidenceView, buildNotesView, type EvidenceView, type NotesView } from "./evidenceViews";

export type LoadingPhase = "loading" | "error" | "ready";

export interface AppSnapshot extends AppState {
  ready: boolean;
  loading: boolean;
  phase: LoadingPhase;
  error: string | null;
  notesOpen: boolean;
  inspectorCollapsed: boolean;
  explodeManual: boolean;
  exploded: boolean;
  activeStageLabel: string;
  docking: DockingState;
  lytic: LyticState;
  loadingPercent: number;
  loadingStatus: string;
  assetNotice: string | null;
}

interface UiRefs {
  app: HTMLElement;
  canvas: HTMLCanvasElement;
  labelsLayer: HTMLElement;
  uiRoot: HTMLElement;
  overlayRoot: HTMLElement;
  dock: HTMLElement;

  statusZone: HTMLElement;
  statusCamera: HTMLElement;
  statusAsset: HTMLElement;
  btnEvidence: HTMLButtonElement;
  btnNotes: HTMLButtonElement;
  btnTheme: HTMLButtonElement;
  btnInspectMobile: HTMLButtonElement;

  cameraList: HTMLElement;
  btnReturnStory: HTMLButtonElement;

  inspector: HTMLElement;
  btnInspectorCollapse: HTMLButtonElement;
  inspectorBody: HTMLElement;
  inspectCount: HTMLElement;
  inspectList: HTMLElement;
  annotation: HTMLElement;
  annotationLabel: HTMLElement;
  annotationProvenance: HTMLElement;
  annotationSummary: HTMLElement;
  annotationSourceKey: HTMLElement;
  annotationSource: HTMLElement;
  annotationMatch: HTMLElement;
  btnClearInspection: HTMLButtonElement;
  inspectHint: HTMLElement;

  scaleStops: HTMLElement;
  scaleBar: HTMLElement;
  scaleBarLine: HTMLElement;
  scaleBarLabel: HTMLElement;
  scaleUnit: HTMLElement;
  tabDocking: HTMLButtonElement;
  tabLytic: HTMLButtonElement;
  btnReset: HTMLButtonElement;
  btnStepBack: HTMLButtonElement;
  btnPlay: HTMLButtonElement;
  btnPlayLabel: HTMLElement;
  btnStepForward: HTMLButtonElement;
  scrub: HTMLInputElement;
  scrubReadout: HTMLElement;
  scrubLabel: HTMLElement;
  speed: HTMLSelectElement;
  stageIndex: HTMLElement;
  stageLabel: HTMLElement;
  stageBadge: HTMLElement;
  stageList: HTMLElement;
  dockCaveat: HTMLElement;
  btnCompatible: HTMLButtonElement;
  btnIncompatible: HTMLButtonElement;
  toggleResistance: HTMLInputElement;
  biofilmSlider: HTMLInputElement;
  biofilmReadout: HTMLElement;
  btnSingle: HTMLButtonElement;
  btnCocktail: HTMLButtonElement;
  toggleLabels: HTMLInputElement;
  toggleExplode: HTMLInputElement;
  controlsDetails: HTMLDetailsElement;
  btnControlsToggle: HTMLButtonElement;

  backdrop: HTMLElement;
  evidenceDrawer: HTMLElement;
  evidenceBody: HTMLElement;
  btnCloseEvidence: HTMLButtonElement;
  notesDrawer: HTMLElement;
  notesBody: HTMLElement;
  btnCloseNotes: HTMLButtonElement;

  loadingScreen: HTMLElement;
  loadingBar: HTMLElement;
  loadingStatus: HTMLElement;
  loadingPercent: HTMLElement;
  loadingNote: HTMLElement;
  errorPanel: HTMLElement;
  errorMessage: HTMLElement;
  btnRetry: HTMLButtonElement;
  btnFallback: HTMLButtonElement;
}

function byId<T extends HTMLElement>(id: string): T {
  const node = document.getElementById(id);
  if (!node) throw new Error(`Missing required element #${id}`);
  return node as T;
}

function formatMegabytes(bytes: number): string {
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function formatCount(value: number): string {
  return new Intl.NumberFormat("en-US").format(value);
}

function provenanceTone(provenance: string): string {
  const lower = provenance.toLowerCase();
  if (lower.includes("conceptual") || lower.includes("artistic")) return "conceptual";
  if (lower.includes("established")) return "established";
  return "observed";
}

function toDockingVisual(state: DockingState) {
  return {
    u: state.u,
    compatible: state.compatible,
    resistance: state.resistance,
    biofilmDensity: state.biofilmDensity,
    contactLevel: state.contactLevel,
    gPilus: state.gPilus,
    gDock: state.gDock,
    sSearch: state.sSearch,
    sBind: state.sBind,
    sDock: state.sDock,
    sTetherPartial: state.sTetherPartial,
    sApproach: state.sApproach,
    sChannel: state.sChannel,
    sGenome: state.sGenome,
    driftAway: state.driftAway,
    originLocal: state.originLocal,
    rotEulerLocal: state.rotEulerLocal,
    stageIndex: state.stageIndex,
    stageLabel: state.stageLabel,
    productiveDocking: state.productiveDocking,
    phase: state.phase,
  };
}

function toLyticVisual(state: LyticState) {
  return {
    u: state.u,
    stageIndex: state.stageIndex,
    stageLabel: state.stageLabel,
    adsorption: state.adsorption,
    genomeEntry: state.genomeEntry,
    synthesis: state.replication,
    assembly: state.assembly,
    lysis: state.lysis,
    release: state.release,
  };
}

function isTextEntryTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  const tag = target.tagName;
  return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || target.isContentEditable;
}

function isKeyboardControlTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  const tag = target.tagName;
  return tag === "BUTTON" || tag === "A" || tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA" || target.isContentEditable;
}

export class PhageFrontierApp {
  readonly store = createAppStore();
  readonly assets = new AssetManager();
  private scene: ExhibitScene | null = null;

  private els!: UiRefs;
  private evidenceView!: EvidenceView;
  private notesView!: NotesView;

  private ready = false;
  private phase: LoadingPhase = "loading";
  private error: string | null = null;
  private loadingPercent = 0;
  private loadingStatus = "Preparing specimen";

  private notesOpen = false;
  private inspectorCollapsed = false;
  private explodeManual = false;
  private assetNotice: string | null = null;
  private theme: "dark" | "light" = "dark";

  private currentDock: DockingState = selectDockingState(this.store.getState());
  private currentLytic: LyticState = selectLyticState(this.store.getState());

  private evidenceOpen = false;
  private activeDrawer: "evidence" | "notes" | null = null;
  private previouslyFocused: HTMLElement | null = null;

  private lastInspectId: string | null = null;
  private lastAnnotationId: string | null = null;
  private lastMode: "docking" | "lytic" = "docking";
  private lastStageIndex = -1;
  private lastCaveat = "";
  private lastComparison = false;
  private lastResistance = false;
  private lastShowLabels = false;
  private lastBiofilm = 0.35;
  private lastExploded = false;
  private lastEvidenceSection: string | null = null;
  private scrubbing = false;

  private flightToken = 0;

  constructor(private readonly appRoot: HTMLElement) {}

  // ---------------------------------------------------------------------------
  // Boot
  // ---------------------------------------------------------------------------

  async init(): Promise<void> {
    this.buildUi();
    this.theme = document.documentElement.getAttribute("data-theme") === "light" ? "light" : "dark";
    this.syncTheme();
    this.els.app.dataset.pfReady = "false";
    this.showLoadingScreen();

    // Creating the scene may throw WebGLUnavailableError; let the caller handle it.
    this.scene = new ExhibitScene({
      canvas: this.els.canvas,
      labelsContainer: this.els.labelsLayer,
      assets: this.assets,
      onInspectLabel: (inspectId) => {
        void this.selectInspect(inspectId);
      },
    });
    this.scene.setShowLabels(false);

    this.observeDockHeight();
    this.bindEvents();
    this.store.subscribe((state) => {
      this.renderState(state);
    });

    await this.loadInitial();
  }

  private async loadInitial(): Promise<void> {
    this.phase = "loading";
    this.error = null;
    this.els.errorPanel.hidden = true;
    this.els.loadingScreen.hidden = false;
    this.els.loadingScreen.classList.remove("loading--error");
    this.els.loadingScreen.classList.add("loading--active");
    this.setLoading(4, "Reading specimen manifest");
    await this.assets.loadManifest();

    if (!this.scene) return;
    this.setLoading(10, "Loading airway environment");
    try {
      // First zone is required: a genuine failure shows the error panel with Retry
      // and an explicit "continue with placeholder" option instead of a blank screen.
      await this.scene.ensureZone("airway", false);
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      this.showInitialError(message);
      return;
    }

    this.setLoading(92, "Composing the opening view");
    await this.scene.selectCamera("airway_overview", { immediate: true });
    this.applySceneState(this.store.getState());
    this.renderState(this.store.getState());
    this.setLoading(100, "Specimen ready");
    await new Promise<void>((resolve) => requestAnimationFrame(() => resolve()));
    this.finishInit();
  }

  private finishInit(): void {
    if (!this.scene) return;
    this.phase = "ready";
    this.ready = true;
    this.els.loadingScreen.classList.remove("loading--active");
    this.els.loadingScreen.hidden = true;
    this.els.app.dataset.pfReady = "true";
    document.documentElement.dataset.pfReady = "true";
    this.scene.setFrameCallback((dt) => this.onFrame(dt));
    this.scene.start();
    this.assets.subscribe(() => {
      this.updateAssetStatus();
      this.refreshNotesAssets();
    });
    this.assets.subscribe(() => {
      if (this.phase === "loading") this.updateLoadingFromAsset();
    });
    this.updateAssetStatus();
    void this.preloadZones();
  }

  private async preloadZones(): Promise<void> {
    if (!this.scene) return;
    for (const id of ["molecular", "biofilm", "pathway", "teaching"] as AssetZoneId[]) {
      try {
        await this.scene.ensureZone(id, true);
        this.updateAssetStatus();
        this.refreshNotesAssets();
      } catch {
        // Background preload failure is surfaced through asset status, never thrown.
      }
    }
  }

  private updateLoadingFromAsset(): void {
    const entry = this.assets.getEntry("airway");
    if (entry.status !== "loading") return;
    const total = entry.totalBytes;
    const fraction = total && total > 0 ? Math.min(1, entry.loadedBytes / total) : 0.35;
    const detail =
      total && total > 0
        ? `${formatMegabytes(entry.loadedBytes)} / ${formatMegabytes(total)}`
        : entry.loadedBytes > 0
          ? formatMegabytes(entry.loadedBytes)
          : "";
    this.setLoading(12 + fraction * 78, detail ? `Loading airway.glb · ${detail}` : "Loading airway.glb");
  }

  private setLoading(percent: number, status: string): void {
    this.loadingPercent = Math.max(0, Math.min(100, percent));
    this.loadingStatus = status;
    if (!this.els) return;
    this.els.loadingBar.style.width = `${this.loadingPercent}%`;
    this.els.loadingPercent.textContent = `${Math.round(this.loadingPercent)}%`;
    this.els.loadingStatus.textContent = status;
  }

  private showLoadingScreen(): void {
    this.els.loadingScreen.hidden = false;
    this.els.loadingScreen.classList.add("loading--active");
    this.els.errorPanel.hidden = true;
    this.setLoading(0, "Preparing specimen");
  }

  private showInitialError(message: string): void {
    this.phase = "error";
    this.error = message;
    this.els.loadingScreen.classList.add("loading--error");
    this.els.loadingStatus.textContent = "Loading interrupted";
    this.els.errorPanel.hidden = false;
    this.els.errorMessage.textContent = message;
    this.els.btnRetry.focus();
  }

  private async retryInitial(): Promise<void> {
    if (!this.scene) return;
    this.els.errorPanel.hidden = true;
    this.assets.clearFailure("airway");
    await this.loadInitial();
  }

  private async continueWithFallback(): Promise<void> {
    if (!this.scene) return;
    this.els.errorPanel.hidden = true;
    this.phase = "loading";
    await this.scene.ensureZone("airway", true);
    await this.scene.selectCamera("airway_overview", { immediate: true });
    this.applySceneState(this.store.getState());
    this.renderState(this.store.getState());
    this.setLoading(100, "Schematic placeholder ready");
    this.finishInit();
  }

  // ---------------------------------------------------------------------------
  // DOM construction
  // ---------------------------------------------------------------------------

  private buildUi(): void {
    const appRoot = this.appRoot;
    const canvas = byId<HTMLCanvasElement>("scene-canvas");
    const labelsLayer = byId<HTMLElement>("labels-layer");
    const uiRoot = byId<HTMLElement>("ui-root");
    const overlayRoot = byId<HTMLElement>("overlay-root");
    uiRoot.replaceChildren();
    overlayRoot.replaceChildren();

    // ---- Masthead ----
    const masthead = el("header", { className: "masthead", attrs: { "aria-label": "Exhibit title" } }, [
      el("div", { className: "masthead__eyebrow" }, [
        el("span", { className: "masthead__mark" }, [svgIcon("virion", 22)]),
        el("span", { className: "micro-label", text: "Specimen plate 01" }),
        el("span", { className: "masthead__eyebrow-rule", attrs: { "aria-hidden": "true" } }),
        el("span", { className: "micro-label", text: "Molecular microbiology" }),
      ]),
      el("h1", { className: "masthead__title", text: SCENE_SPEC.projectTitle }),
      el("p", { className: "masthead__subtitle", text: SCENE_SPEC.subtitle }),
      el("div", { className: "masthead__meta" }, [
        el("span", { className: "masthead__zone", attrs: { id: "status-zone", "data-testid": "status-zone" } }),
        el("span", { className: "masthead__sep", attrs: { "aria-hidden": "true" }, text: "/" }),
        el("span", { className: "masthead__camera", attrs: { id: "status-camera", "data-testid": "status-camera" } }),
        el("span", { className: "masthead__sep", attrs: { "aria-hidden": "true" }, text: "/" }),
        el("span", { className: "masthead__asset", attrs: { id: "status-asset", "data-testid": "asset-status" } }),
      ]),
      el("div", { className: "statement", attrs: { "data-testid": "separation-statement", "aria-label": "Scientific scope" } }, [
        el("p", { className: "statement__separation" }, [
          el("span", { className: "statement__text", text: CLINICAL.headlineSeparation }),
        ]),
        el("p", { className: "statement__disclaimer", text: CLINICAL.disclaimer }),
      ]),
    ]);

    const btnInspectMobile = el("button", {
      className: "btn btn--ghost btn--inspect-mobile",
      attrs: { type: "button", id: "btn-inspect-mobile", "data-testid": "inspect-toggle-mobile", "aria-controls": "inspector", "aria-expanded": "false" },
    }, [svgIcon("inspect", 15), el("span", { text: "Inspect" })]) as HTMLButtonElement;

    const btnEvidence = el("button", {
      className: "btn btn--primary",
      attrs: { type: "button", id: "btn-evidence", "data-testid": "open-evidence" },
    }, [
      svgIcon("evidence", 15),
      el("span", { className: "btn__text btn__text--long", text: "Clinical evidence" }),
      el("span", { className: "btn__text btn__text--short", text: "Evidence" }),
      el("span", { className: "btn__key", text: "E" }),
    ]) as HTMLButtonElement;

    const btnNotes = el("button", {
      className: "btn",
      attrs: { type: "button", id: "btn-notes", "data-testid": "open-notes" },
    }, [
      svgIcon("notes", 15),
      el("span", { className: "btn__text btn__text--long", text: "Lab notes" }),
      el("span", { className: "btn__text btn__text--short", text: "Notes" }),
    ]) as HTMLButtonElement;

    const btnTheme = el("button", {
      className: "icon-btn theme-toggle",
      attrs: {
        type: "button",
        id: "btn-theme",
        "data-testid": "theme-toggle",
        "aria-label": "Switch to light mode",
        title: "Switch to light mode",
      },
    }, [
      el("span", { className: "theme-toggle__icon theme-toggle__icon--sun" }, [svgIcon("sun", 16)]),
      el("span", { className: "theme-toggle__icon theme-toggle__icon--moon" }, [svgIcon("moon", 16)]),
    ]) as HTMLButtonElement;

    const topActions = el("div", { className: "top-actions" }, [btnInspectMobile, btnEvidence, btnNotes, btnTheme]);

    // ---- Camera rail ----
    const cameraList = el("div", { className: "rail__list", attrs: { id: "camera-list", role: "tablist", "aria-label": "Camera presets", "aria-orientation": "vertical" } });
    CAMERAS.forEach((camera, index) => {
      const button = el("button", {
        className: "cam",
        attrs: {
          type: "button",
          role: "tab",
          "aria-selected": "false",
          "data-camera": camera.key,
          "data-testid": `camera-${camera.key}`,
          title: camera.description,
        },
        dataset: { camera: camera.key },
      }, [
        el("span", { className: "cam__index", text: String(index + 1).padStart(2, "0") }),
        el("span", { className: "cam__body" }, [
          el("span", { className: "cam__label", text: camera.label }),
          el("span", { className: "cam__zone", text: `${ZONES[camera.zone].label} · ${camera.lensMm} mm` }),
        ]),
      ]);
      cameraList.append(button);
    });
    const btnReturnStory = el("button", {
      className: "rail__return",
      attrs: { type: "button", id: "btn-return-story", "data-testid": "return-to-story" },
    }, [svgIcon("reset", 14), el("span", { text: "Return to story" })]) as HTMLButtonElement;
    const cameraRail = el("nav", { className: "camera-rail", attrs: { "aria-label": "Camera sequences" } }, [
      el("div", { className: "rail__heading" }, [
        el("span", { className: "micro-label", text: "Camera sequences" }),
        el("span", { className: "rail__count", text: String(CAMERAS.length).padStart(2, "0") }),
      ]),
      cameraList,
      btnReturnStory,
    ]);

    // ---- Inspector ----
    const inspectCount = el("span", { className: "inspector__count", attrs: { id: "inspect-count" } });
    const btnInspectorCollapse = el("button", {
      className: "icon-btn inspector__collapse",
      attrs: {
        type: "button",
        id: "btn-inspector-collapse",
        "data-testid": "inspector-collapse",
        "aria-expanded": "true",
        "aria-controls": "inspector-body",
        "aria-label": "Collapse inspection panel",
      },
    }, [svgIcon("chevronDown", 15)]) as HTMLButtonElement;

    const inspectList = el("div", { className: "inspect-groups", attrs: { id: "inspect-list" } });
    for (const group of INSPECTION_GROUPS) {
      const items = INSPECTION_ITEMS.filter((item) => item.group === group.id);
      const groupEl = el("div", { className: "inspect-group", dataset: { group: group.id } }, [
        el("div", { className: "inspect-group__head" }, [
          el("span", { className: "micro-label", text: group.label }),
          el("span", { className: "inspect-group__note", text: group.note }),
        ]),
        el("div", { className: "inspect-group__items" }, items.map((item) => this.buildInspectButton(item))),
      ]);
      inspectList.append(groupEl);
    }

    const annotationLabel = el("h2", { className: "annotation__label", attrs: { id: "annotation-label" } });
    const annotationProvenance = el("span", { className: "chip", attrs: { id: "annotation-provenance" } });
    const annotationSummary = el("p", { className: "annotation__summary", attrs: { id: "annotation-summary" } });
    const annotationSourceKey = el("code", { className: "annotation__code", attrs: { id: "annotation-source-key" } });
    const annotationSource = el("span", { attrs: { id: "annotation-source" } });
    const annotationMatch = el("span", { attrs: { id: "annotation-match" } });
    const btnClearInspection = el("button", {
      className: "btn btn--small annotation__clear",
      attrs: { type: "button", id: "btn-clear-inspection", "data-testid": "clear-inspection" },
      text: "Clear selection",
    }) as HTMLButtonElement;
    const annotation = el("div", {
      className: "annotation",
      attrs: { id: "inspect-annotation", "data-testid": "inspection-annotation", "aria-live": "polite" },
    }, [
      el("div", { className: "annotation__head" }, [annotationLabel, annotationProvenance]),
      annotationSummary,
      el("dl", { className: "annotation__meta" }, [
        el("div", { className: "annotation__meta-row" }, [el("dt", { text: "Source key" }), el("dd", {}, [annotationSourceKey])]),
        el("div", { className: "annotation__meta-row" }, [el("dt", { text: "Reference" }), el("dd", {}, [annotationSource])]),
        el("div", { className: "annotation__meta-row" }, [el("dt", { text: "In scene" }), el("dd", {}, [annotationMatch])]),
      ]),
      btnClearInspection,
    ]);
    annotation.hidden = true;

    const inspectHint = el("p", {
      className: "inspector__hint",
      attrs: { id: "inspect-hint" },
      text: "Select a structure to isolate it in the 3D specimen. Every item carries a source-backed annotation, even when a modelled counterpart is not present.",
    });

    const inspectorBody = el("div", { className: "inspector__body", attrs: { id: "inspector-body" } }, [inspectList, annotation, inspectHint]);
    const inspector = el("aside", {
      className: "inspector",
      attrs: { id: "inspector", "data-testid": "inspector", "aria-label": "Inspection" },
    }, [
      el("div", { className: "inspector__head" }, [
        el("div", { className: "inspector__title" }, [
          el("span", { className: "micro-label", text: "Inspection" }),
          inspectCount,
        ]),
        btnInspectorCollapse,
      ]),
      inspectorBody,
    ]);

    // ---- Dock ----
    const scaleStops = el("div", { className: "scale-stops", attrs: { id: "scale-stops", role: "group", "aria-label": "Scale navigator" } });
    for (const stop of SCALE_STOPS) {
      scaleStops.append(
        el("button", {
          className: "scale-stop",
          attrs: {
            type: "button",
            "data-stop": stop.id,
            "data-testid": `scale-stop-${stop.id}`,
            "aria-pressed": "false",
            title: stop.conceptual
              ? "Therapeutic pathway (conceptual schematic)"
              : `${stop.label}: jump to ${stop.unitLabel} scale`,
          },
        }, [
          el("span", { className: "scale-stop__tick", attrs: { "aria-hidden": "true" } }),
          el("span", { className: "scale-stop__label", text: stop.label }),
          el("span", { className: "scale-stop__unit", text: stop.unitLabel }),
        ]),
      );
    }

    const scaleBarLine = el("span", { className: "scale-bar__line", attrs: { id: "scale-bar-line" } });
    const scaleBarLabel = el("span", { className: "scale-bar__label", attrs: { id: "scale-bar-label", "data-testid": "scale-bar-label" } });
    const scaleUnit = el("span", { className: "scale-bar__unit", attrs: { id: "scale-unit", "data-testid": "scale-unit" } });
    const scaleBar = el("div", {
      className: "scale-bar",
      attrs: { id: "scale-bar", "data-testid": "scale-bar", role: "img", "aria-label": "Scale bar" },
    }, [
      el("span", { className: "scale-bar__line-wrap" }, [scaleBarLine]),
      el("span", { className: "scale-bar__text" }, [scaleBarLabel, scaleUnit]),
    ]);

    const scaleRow = el("div", { className: "dock__row dock__row--scale" }, [
      el("span", { className: "micro-label dock__row-label", text: "Scale" }),
      scaleStops,
      scaleBar,
    ]);

    const tabDocking = el("button", {
      className: "mode-tab",
      attrs: { type: "button", role: "tab", id: "tab-docking", "aria-selected": "true", "data-testid": "mode-docking" },
      text: "Receptor docking",
    }) as HTMLButtonElement;
    const tabLytic = el("button", {
      className: "mode-tab",
      attrs: { type: "button", role: "tab", id: "tab-lytic", "aria-selected": "false", "data-testid": "mode-lytic" },
    }, [el("span", { text: "Lytic cycle" }), el("span", { className: "mode-tab__note", text: "conceptual" })]) as HTMLButtonElement;
    const modeTabs = el("div", { className: "mode-tabs", attrs: { role: "tablist", "aria-label": "Sequence" } }, [tabDocking, tabLytic]);

    const btnReset = el("button", { className: "icon-btn", attrs: { type: "button", id: "btn-reset", "data-testid": "timeline-reset", "aria-label": "Reset timeline" } }, [svgIcon("reset", 15)]) as HTMLButtonElement;
    const btnStepBack = el("button", { className: "icon-btn", attrs: { type: "button", id: "btn-step-back", "data-testid": "timeline-step-back", "aria-label": "Step backward" } }, [svgIcon("stepBack", 15)]) as HTMLButtonElement;
    const btnPlayLabel = el("span", { attrs: { id: "btn-play-label" }, text: "Play" });
    const btnPlay = el("button", {
      className: "btn btn--play",
      attrs: { type: "button", id: "btn-play", "data-testid": "timeline-play", "aria-pressed": "false" },
    }, [el("span", { className: "btn__icon", attrs: { id: "btn-play-icon" } }, [svgIcon("play", 14)]), btnPlayLabel]) as HTMLButtonElement;
    const btnStepForward = el("button", { className: "icon-btn", attrs: { type: "button", id: "btn-step-forward", "data-testid": "timeline-step-forward", "aria-label": "Step forward" } }, [svgIcon("stepForward", 15)]) as HTMLButtonElement;

    const scrubLabel = el("span", { className: "sr-only", attrs: { id: "scrub-label" }, text: "Docking progress" });
    const scrub = el("input", {
      className: "scrub__input",
      attrs: {
        type: "range",
        id: "scrub",
        "data-testid": "timeline-scrub",
        min: "0",
        max: "1",
        step: "0.001",
        value: "0",
        "aria-labelledby": "scrub-label",
        "aria-valuetext": "0 percent",
      },
    }) as HTMLInputElement;
    const scrubWrap = el("label", { className: "scrub", attrs: { for: "scrub" } }, [scrubLabel, scrub]);
    const scrubReadout = el("output", {
      className: "readout",
      attrs: { id: "scrub-readout", "data-testid": "timeline-readout", for: "scrub" },
      text: "u 0.000",
    });
    const speed = el("select", {
      className: "speed__select",
      attrs: { id: "speed", "data-testid": "timeline-speed", "aria-label": "Animation speed" },
    }, [
      el("option", { attrs: { value: "0.5" }, text: "0.5×" }),
      el("option", { attrs: { value: "1", selected: true }, text: "1×" }),
      el("option", { attrs: { value: "2" }, text: "2×" }),
    ]) as HTMLSelectElement;
    const speedWrap = el("label", { className: "speed", attrs: { for: "speed" } }, [el("span", { className: "micro-label", text: "Speed" }), speed]);

    const transport = el("div", { className: "transport", attrs: { role: "group", "aria-label": "Timeline transport" } }, [
      btnReset,
      btnStepBack,
      btnPlay,
      btnStepForward,
      scrubWrap,
      scrubReadout,
      speedWrap,
    ]);
    const timelineRow = el("div", { className: "dock__row dock__row--timeline" }, [modeTabs, transport]);

    const stageIndex = el("span", { className: "stage-ticker__index", attrs: { id: "stage-index", "data-testid": "stage-index" } });
    const stageLabel = el("span", { className: "stage-ticker__label", attrs: { id: "stage-label", "data-testid": "stage-label" } });
    const stageBadge = el("span", { className: "stage-ticker__badge", attrs: { id: "stage-badge", "data-testid": "stage-badge" } });
    const stageTicker = el("div", { className: "stage-ticker", attrs: { "aria-live": "polite" } }, [
      stageIndex,
      stageLabel,
      stageBadge,
    ]);
    const stageList = el("ol", { className: "stage-list", attrs: { id: "stage-list", "aria-label": "Stages" } });
    const dockCaveat = el("p", { className: "dock__caveat", attrs: { id: "dock-caveat", "data-testid": "dock-caveat" } });

    const btnCompatible = el("button", { className: "seg", attrs: { type: "button", id: "btn-compatible", "data-testid": "compatible-toggle", "aria-pressed": "true" }, text: "Compatible" }) as HTMLButtonElement;
    const btnIncompatible = el("button", { className: "seg", attrs: { type: "button", id: "btn-incompatible", "data-testid": "incompatible-toggle", "aria-pressed": "false" }, text: "Non-compatible" }) as HTMLButtonElement;
    const toggleResistance = el("input", { attrs: { type: "checkbox", id: "toggle-resistance", "data-testid": "resistance-toggle" } }) as HTMLInputElement;
    const biofilmSlider = el("input", {
      attrs: { type: "range", id: "biofilm-slider", "data-testid": "biofilm-slider", min: "0", max: "1", step: "0.01", value: "0.35", "aria-label": "Biofilm barrier (conceptual density)" },
    }) as HTMLInputElement;
    const biofilmReadout = el("output", { className: "slider-field__readout", attrs: { id: "biofilm-readout", for: "biofilm-slider" }, text: "0.35" });
    const btnSingle = el("button", { className: "seg", attrs: { type: "button", id: "btn-single", "data-testid": "single-toggle", "aria-pressed": "true" }, text: "Single" }) as HTMLButtonElement;
    const btnCocktail = el("button", { className: "seg", attrs: { type: "button", id: "btn-cocktail", "data-testid": "cocktail-toggle", "aria-pressed": "false" }, text: "Cocktail" }) as HTMLButtonElement;
    const toggleLabels = el("input", { attrs: { type: "checkbox", id: "toggle-labels", "data-testid": "labels-toggle" } }) as HTMLInputElement;
    const toggleExplode = el("input", { attrs: { type: "checkbox", id: "toggle-explode", "data-testid": "explode-toggle" } }) as HTMLInputElement;

    const controlsGrid = el("div", { className: "dock__controls", attrs: { id: "dock-controls" } }, [
      el("div", { className: "control-group", attrs: { role: "group", "aria-labelledby": "compat-legend" } }, [
        el("span", { className: "micro-label", attrs: { id: "compat-legend" }, text: "Isolate" }),
        el("div", { className: "segmented" }, [btnCompatible, btnIncompatible]),
      ]),
      el("label", { className: "switch", attrs: { for: "toggle-resistance" } }, [
        toggleResistance,
        el("span", { className: "switch__track", attrs: { "aria-hidden": "true" } }),
        el("span", { className: "switch__text", text: "Receptor reduction" }),
      ]),
      el("label", { className: "slider-field", attrs: { for: "biofilm-slider" } }, [
        el("span", { className: "micro-label", text: "Biofilm barrier" }),
        biofilmSlider,
        biofilmReadout,
      ]),
      el("div", { className: "control-group", attrs: { role: "group", "aria-labelledby": "phage-legend" } }, [
        el("span", { className: "micro-label", attrs: { id: "phage-legend" }, text: "Phages" }),
        el("div", { className: "segmented" }, [btnSingle, btnCocktail]),
      ]),
      el("label", { className: "switch", attrs: { for: "toggle-labels" } }, [
        toggleLabels,
        el("span", { className: "switch__track", attrs: { "aria-hidden": "true" } }),
        el("span", { className: "switch__text", text: "Labels" }),
      ]),
      el("label", { className: "switch", attrs: { for: "toggle-explode" } }, [
        toggleExplode,
        el("span", { className: "switch__track", attrs: { "aria-hidden": "true" } }),
        el("span", { className: "switch__text", text: "Exploded view" }),
      ]),
    ]);

    const btnControlsToggle = el("button", {
      className: "dock__controls-toggle",
      attrs: { type: "button", id: "btn-controls-toggle", "data-testid": "controls-toggle", "aria-expanded": "true", "aria-controls": "dock-controls" },
    }, [svgIcon("chevronDown", 14), el("span", { text: "Controls" })]) as HTMLButtonElement;
    const controlsDetails = el("div", { className: "dock__controls-wrap" }, [btnControlsToggle, controlsGrid]) as unknown as HTMLDetailsElement;
    if (window.matchMedia("(max-width: 900px)").matches) {
      // Give the specimen the larger part of the phone viewport; all six control
      // groups remain one tap away under Controls.
      controlsDetails.classList.add("dock__controls-wrap--collapsed");
      btnControlsToggle.setAttribute("aria-expanded", "false");
    }

    const terminal = el("div", { className: "terminal", attrs: { "aria-hidden": "true" } }, [
      el("span", { className: "terminal__dot" }),
      el("span", { className: "terminal__text", text: "LUZ19 structural model · deterministic src/sim kinematics · self-hosted fonts · no network requests" }),
    ]);

    const dock = el("section", { className: "dock", attrs: { id: "dock", "aria-label": "Exhibit controls" } }, [
      scaleRow,
      timelineRow,
      stageTicker,
      stageList,
      dockCaveat,
      controlsDetails,
      terminal,
    ]);

    uiRoot.append(masthead, topActions, cameraRail, inspector, dock);

    // ---- Drawers ----
    const btnCloseEvidence = el("button", { className: "icon-btn drawer__close", attrs: { type: "button", id: "btn-close-evidence", "data-testid": "close-evidence", "aria-label": "Close clinical evidence" } }, [svgIcon("close", 16)]) as HTMLButtonElement;
    this.evidenceView = buildEvidenceView();
    const evidenceBody = el("div", { className: "drawer__body", attrs: { id: "evidence-body" } }, [this.evidenceView.element]);
    const evidenceDrawer = el("aside", {
      className: "drawer drawer--evidence",
      attrs: {
        id: "evidence-drawer",
        "data-testid": "evidence-drawer",
        role: "dialog",
        "aria-modal": "true",
        "aria-labelledby": "evidence-title",
        "aria-hidden": "true",
      },
    }, [
      el("div", { className: "drawer__inner" }, [
        el("header", { className: "drawer__head" }, [
          el("div", { className: "drawer__heading" }, [
            el("span", { className: "micro-label", text: "Clinical evidence and provenance" }),
            el("h2", { className: "drawer__title", attrs: { id: "evidence-title" }, text: "What is shown, and what the evidence supports" }),
          ]),
          btnCloseEvidence,
        ]),
        evidenceBody,
      ]),
    ]);
    evidenceDrawer.hidden = true;

    const btnCloseNotes = el("button", { className: "icon-btn drawer__close", attrs: { type: "button", id: "btn-close-notes", "data-testid": "close-notes", "aria-label": "Close lab notes" } }, [svgIcon("close", 16)]) as HTMLButtonElement;
    this.notesView = buildNotesView(() => this.assetInfoForNotes());
    const notesBody = el("div", { className: "drawer__body", attrs: { id: "notes-body" } }, [this.notesView.element]);
    const notesDrawer = el("aside", {
      className: "drawer drawer--notes",
      attrs: {
        id: "notes-drawer",
        "data-testid": "notes-drawer",
        role: "dialog",
        "aria-modal": "true",
        "aria-labelledby": "notes-title",
        "aria-hidden": "true",
      },
    }, [
      el("div", { className: "drawer__inner" }, [
        el("header", { className: "drawer__head" }, [
          el("div", { className: "drawer__heading" }, [
            el("span", { className: "micro-label", text: "Lab notes" }),
            el("h2", { className: "drawer__title", attrs: { id: "notes-title" }, text: "How to read this specimen plate" }),
          ]),
          btnCloseNotes,
        ]),
        notesBody,
      ]),
    ]);
    notesDrawer.hidden = true;

    const backdrop = el("div", { className: "drawer-backdrop", attrs: { id: "drawer-backdrop", "aria-hidden": "true" } });
    backdrop.hidden = true;

    // ---- Loading / error ----
    const loadingBar = el("span", { className: "loading__bar", attrs: { id: "loading-bar" } });
    const loadingStatus = el("span", { className: "loading__status", attrs: { id: "loading-status", "data-testid": "loading-status" }, text: "Preparing specimen" });
    const loadingPercent = el("span", { className: "loading__percent", attrs: { id: "loading-percent", "data-testid": "loading-percent" }, text: "0%" });
    const loadingNote = el("p", {
      className: "loading__note",
      attrs: { id: "loading-note" },
      text: "Loading the three.js exhibit and the Blender-exported specimen geometry.",
    });
    const errorMessage = el("p", { className: "error-panel__message", attrs: { id: "error-message", "data-testid": "error-message" } });
    const btnRetry = el("button", { className: "btn btn--primary", attrs: { type: "button", id: "btn-retry", "data-testid": "retry-assets" }, text: "Retry loading" }) as HTMLButtonElement;
    const btnFallback = el("button", { className: "btn", attrs: { type: "button", id: "btn-fallback", "data-testid": "use-fallback" }, text: "Continue with schematic placeholder" }) as HTMLButtonElement;
    const errorPanel = el("div", {
      className: "error-panel",
      attrs: { id: "error-panel", "data-testid": "error-panel", role: "alert" },
    }, [
      el("span", { className: "micro-label", text: "Specimen loading interrupted" }),
      el("h2", { className: "error-panel__title", text: "The 3D specimen could not be loaded." }),
      errorMessage,
      el("div", { className: "error-panel__actions" }, [btnRetry, btnFallback]),
    ]);
    errorPanel.hidden = true;

    const loadingScreen = el("div", {
      className: "loading loading--active",
      attrs: { id: "loading-screen", "data-testid": "loading-screen", role: "status", "aria-live": "polite" },
    }, [
      el("div", { className: "loading__inner" }, [
        el("span", { className: "loading__mark" }, [svgIcon("virion", 46)]),
        el("span", { className: "micro-label", text: "Specimen plate 01 · Molecular microbiology" }),
        el("h1", { className: "loading__title", text: SCENE_SPEC.projectTitle }),
        el("p", { className: "loading__subtitle", text: SCENE_SPEC.subtitle }),
        el("div", { className: "loading__progress" }, [
          el("div", { className: "loading__track", attrs: { role: "progressbar", "aria-valuemin": "0", "aria-valuemax": "100", "aria-valuenow": "0", "aria-label": "Loading progress" } }, [loadingBar]),
          el("div", { className: "loading__meta" }, [loadingStatus, loadingPercent]),
        ]),
        loadingNote,
        errorPanel,
      ]),
    ]);

    overlayRoot.append(backdrop, evidenceDrawer, notesDrawer, loadingScreen);

    this.els = {
      app: appRoot,
      canvas,
      labelsLayer,
      uiRoot,
      overlayRoot,
      dock: byId("dock"),
      statusZone: byId("status-zone"),
      statusCamera: byId("status-camera"),
      statusAsset: byId("status-asset"),
      btnEvidence,
      btnNotes,
      btnTheme,
      btnInspectMobile,
      cameraList,
      btnReturnStory,
      inspector,
      btnInspectorCollapse,
      inspectorBody,
      inspectCount,
      inspectList,
      annotation,
      annotationLabel,
      annotationProvenance,
      annotationSummary,
      annotationSourceKey,
      annotationSource,
      annotationMatch,
      btnClearInspection,
      inspectHint,
      scaleStops,
      scaleBar,
      scaleBarLine,
      scaleBarLabel,
      scaleUnit,
      tabDocking,
      tabLytic,
      btnReset,
      btnStepBack,
      btnPlay,
      btnPlayLabel,
      btnStepForward,
      scrub,
      scrubReadout,
      scrubLabel,
      speed,
      stageIndex,
      stageLabel,
      stageBadge,
      stageList,
      dockCaveat,
      btnCompatible,
      btnIncompatible,
      toggleResistance,
      biofilmSlider,
      biofilmReadout,
      btnSingle,
      btnCocktail,
      toggleLabels,
      toggleExplode,
      controlsDetails,
      btnControlsToggle,
      backdrop,
      evidenceDrawer,
      evidenceBody,
      btnCloseEvidence,
      notesDrawer,
      notesBody,
      btnCloseNotes,
      loadingScreen,
      loadingBar,
      loadingStatus,
      loadingPercent,
      loadingNote,
      errorPanel,
      errorMessage,
      btnRetry,
      btnFallback,
    };
  }

  private buildInspectButton(item: InspectionItem): HTMLButtonElement {
    const tone = provenanceTone(item.provenance);
    return el("button", {
      className: "inspect-item",
      attrs: {
        type: "button",
        "data-inspect": item.id,
        "data-testid": `inspect-${item.id}`,
        "aria-pressed": "false",
        title: `${item.provenance}: ${item.summary}`,
      },
    }, [
      el("span", { className: `inspect-item__dot inspect-item__dot--${tone}`, attrs: { "aria-hidden": "true" } }),
      el("span", { className: "inspect-item__label", text: item.label }),
    ]) as HTMLButtonElement;
  }

  /** Keep the CSS `--dock-h` variable in sync so the fixed inspector never overlaps the dock. */
  private observeDockHeight(): void {
    const apply = (): void => {
      if (!this.els) return;
      const height = this.els.dock.getBoundingClientRect().height;
      if (height > 0) this.els.uiRoot.style.setProperty("--dock-h", `${Math.round(height)}px`);
    };
    apply();
    if (typeof ResizeObserver !== "undefined") {
      const observer = new ResizeObserver(apply);
      observer.observe(this.els.dock);
    }
    window.addEventListener("resize", apply);
  }

  private assetInfoForNotes(): { id: string; status: string; source: string; file: string; nodes: number; triangles: number }[] {
    return ASSET_ZONE_IDS.map((id) => {
      if (!this.scene) {
        return { id, status: "idle", source: "none", file: `${id}.glb`, nodes: 0, triangles: 0 };
      }
      const stats: ZoneStats = this.scene.getZoneStats(id);
      return {
        id,
        status: stats.source === "glb" ? "glb loaded" : stats.status,
        source: stats.source,
        file: stats.file,
        nodes: stats.nodes,
        triangles: stats.triangles,
      };
    });
  }

  private refreshNotesAssets(): void {
    if (!this.notesView) return;
    const refresh = (this.notesView.assetList as HTMLElement & { __refresh?: () => void }).__refresh;
    if (refresh) refresh();
  }

  // ---------------------------------------------------------------------------
  // Events
  // ---------------------------------------------------------------------------

  private bindEvents(): void {
    const els = this.els;

    els.cameraList.addEventListener("click", (event) => {
      const button = (event.target as HTMLElement | null)?.closest<HTMLElement>("[data-camera]");
      if (button?.dataset.camera) void this.selectCamera(button.dataset.camera);
    });

    els.btnReturnStory.addEventListener("click", () => void this.returnToStory());

    els.scaleStops.addEventListener("click", (event) => {
      const button = (event.target as HTMLElement | null)?.closest<HTMLElement>("[data-stop]");
      if (button?.dataset.stop) void this.selectScaleStop(button.dataset.stop);
    });

    els.inspectList.addEventListener("click", (event) => {
      const button = (event.target as HTMLElement | null)?.closest<HTMLElement>("[data-inspect]");
      if (!button?.dataset.inspect) return;
      const id = button.dataset.inspect;
      if (this.store.getState().inspectId === id) this.selectInspect(null);
      else void this.selectInspect(id);
    });

    els.btnClearInspection.addEventListener("click", () => this.selectInspect(null));

    els.btnInspectorCollapse.addEventListener("click", () => this.toggleInspector());
    els.btnInspectMobile.addEventListener("click", () => {
      this.inspectorCollapsed = false;
      this.syncInspector();
      els.inspector.classList.add("inspector--mobile-open");
      els.btnInspectMobile.setAttribute("aria-expanded", "true");
    });

    els.btnEvidence.addEventListener("click", () => this.openEvidence("summary"));
    els.btnNotes.addEventListener("click", () => this.openNotes());
    els.btnTheme.addEventListener("click", () => this.toggleTheme());
    els.btnCloseEvidence.addEventListener("click", () => this.closeEvidence());
    els.btnCloseNotes.addEventListener("click", () => this.closeNotes());
    els.backdrop.addEventListener("click", () => {
      if (this.activeDrawer === "notes") this.closeNotes();
      else this.closeEvidence();
    });

    for (const [sectionId, button] of this.evidenceView.indexButtons) {
      button.addEventListener("click", () => this.scrollEvidenceTo(sectionId));
    }

    els.tabDocking.addEventListener("click", () => this.setMode("docking"));
    els.tabLytic.addEventListener("click", () => this.setMode("lytic"));

    els.btnPlay.addEventListener("click", () => this.togglePlay());
    els.btnStepBack.addEventListener("click", () => this.stepBackward());
    els.btnStepForward.addEventListener("click", () => this.stepForward());
    els.btnReset.addEventListener("click", () => this.resetTimeline());

    els.scrub.addEventListener("input", () => {
      if (this.isPlaying()) this.pause();
      const value = Number(els.scrub.value);
      if (this.store.getState().lyticMode) this.store.setLyticU(value);
      else this.store.setDockingU(value);
    });
    els.scrub.addEventListener("pointerdown", () => {
      this.scrubbing = true;
    });
    window.addEventListener("pointerup", () => {
      this.scrubbing = false;
    });
    els.scrub.addEventListener("keydown", (event) => {
      if (event.key === "ArrowLeft" || event.key === "ArrowRight" || event.key === "Home" || event.key === "End") {
        event.stopPropagation();
      }
    });

    els.speed.addEventListener("change", () => {
      const speed = Number(els.speed.value) as ClockSpeed;
      if (this.store.getState().lyticMode) this.store.setLyticSpeed(speed);
      else this.store.setDockingSpeed(speed);
    });

    els.stageList.addEventListener("click", (event) => {
      const button = (event.target as HTMLElement | null)?.closest<HTMLElement>("[data-stage]");
      if (!button?.dataset.stage) return;
      const index = Number(button.dataset.stage);
      if (this.store.getState().lyticMode) {
        const stage = this.lyticStages()[index];
        if (stage) {
          this.pause();
          this.store.setLyticU(stage.fromU + 0.0005);
        }
      } else {
        const stage = this.dockingStages()[index];
        if (stage) {
          this.pause();
          this.store.setDockingU(stage.fromU + 0.0005);
        }
      }
    });

    els.btnCompatible.addEventListener("click", () => this.store.setCompatible(true));
    els.btnIncompatible.addEventListener("click", () => this.store.setCompatible(false));
    els.toggleResistance.addEventListener("change", () => this.store.setResistance(els.toggleResistance.checked));
    els.biofilmSlider.addEventListener("input", () => this.store.setBiofilmDensity(Number(els.biofilmSlider.value)));
    els.btnSingle.addEventListener("click", () => this.store.setComparisonMode(false));
    els.btnCocktail.addEventListener("click", () => this.store.setComparisonMode(true));
    els.toggleLabels.addEventListener("change", () => this.store.setShowLabels(els.toggleLabels.checked));
    els.toggleExplode.addEventListener("change", () => {
      this.explodeManual = els.toggleExplode.checked;
      this.applySceneState(this.store.getState());
      this.syncExplodeToggle();
    });

    els.btnRetry.addEventListener("click", () => void this.retryInitial());
    els.btnFallback.addEventListener("click", () => void this.continueWithFallback());

    els.btnControlsToggle.addEventListener("click", () => {
      const collapsed = els.controlsDetails.classList.toggle("dock__controls-wrap--collapsed");
      els.btnControlsToggle.setAttribute("aria-expanded", collapsed ? "false" : "true");
    });

    // Mobile inspector close when clicking outside
    els.canvas.addEventListener("pointerdown", () => {
      if (els.inspector.classList.contains("inspector--mobile-open")) {
        els.inspector.classList.remove("inspector--mobile-open");
        els.btnInspectMobile.setAttribute("aria-expanded", "false");
      }
    });

    document.addEventListener("keydown", this.onDocumentKeydown);
  }

  private readonly onDocumentKeydown = (event: KeyboardEvent): void => {
    if (event.key === "Escape") {
      if (this.activeDrawer === "notes") {
        this.closeNotes();
        event.preventDefault();
      } else if (this.activeDrawer === "evidence") {
        this.closeEvidence();
        event.preventDefault();
      } else if (this.store.getState().inspectId) {
        this.selectInspect(null);
        event.preventDefault();
      } else if (this.els.inspector.classList.contains("inspector--mobile-open")) {
        this.els.inspector.classList.remove("inspector--mobile-open");
        this.els.btnInspectMobile.setAttribute("aria-expanded", "false");
      }
      return;
    }

    if (event.key === "Tab" && this.activeDrawer) {
      this.trapFocus(event);
      return;
    }

    if (this.activeDrawer) return;
    if (isTextEntryTarget(event.target)) return;
    if (event.altKey || event.ctrlKey || event.metaKey) return;

    const key = event.key;
    if (/^[1-8]$/.test(key)) {
      const camera = CAMERAS[Number(key) - 1];
      if (camera) {
        event.preventDefault();
        void this.selectCamera(camera.key);
      }
      return;
    }
    const interactive = isKeyboardControlTarget(event.target);
    if (key === " ") {
      if (interactive) return;
      event.preventDefault();
      this.togglePlay();
    } else if (key === "ArrowLeft") {
      if (interactive) return;
      event.preventDefault();
      this.stepBackward();
    } else if (key === "ArrowRight") {
      if (interactive) return;
      event.preventDefault();
      this.stepForward();
    } else if (key === "l" || key === "L") {
      this.store.setShowLabels(!this.store.getState().showLabels);
    } else if (key === "i" || key === "I") {
      this.toggleInspector();
    } else if (key === "e" || key === "E") {
      this.openEvidence("summary");
    } else if (key === "r" || key === "R") {
      void this.returnToStory();
    }
  };

  private trapFocus(event: KeyboardEvent): void {
    const drawer = this.activeDrawer === "notes" ? this.els.notesDrawer : this.els.evidenceDrawer;
    const focusables = Array.from(
      drawer.querySelectorAll<HTMLElement>(
        'a[href], button:not([disabled]), input:not([disabled]), select, textarea, [tabindex]:not([tabindex="-1"])',
      ),
    ).filter((node) => !node.hasAttribute("hidden") && node.offsetParent !== null);
    if (focusables.length === 0) return;
    const first = focusables[0];
    const last = focusables[focusables.length - 1];
    const active = document.activeElement;
    if (event.shiftKey) {
      if (active === first || !drawer.contains(active)) {
        event.preventDefault();
        last.focus();
      }
    } else if (active === last || !drawer.contains(active)) {
      event.preventDefault();
      first.focus();
    }
  }

  // ---------------------------------------------------------------------------
  // Actions (all UI and test-hook mutations go through these)
  // ---------------------------------------------------------------------------

  async selectCamera(key: string): Promise<void> {
    const spec = CAMERA_BY_KEY.get(key);
    if (!spec) return;
    if (key === "teaching_lifecycle") {
      this.store.setLyticMode(true);
    } else if (this.store.getState().lyticMode) {
      this.store.setLyticMode(false);
    }
    this.explodeManual = false;
    this.store.setCamera(key as CameraKey);
    this.applyCameraBeat(key);
    await this.flyToCamera(key);
  }

  /** Move docking progress to the camera's story beat only when the subject would be off-frame. */
  private applyCameraBeat(key: string): void {
    if (this.store.getState().lyticMode) return;
    const beat = CAMERA_BEATS[key];
    if (!beat) return;
    const u = this.store.getState().dockingU;
    if (u < beat.range[0] || u > beat.range[1]) {
      this.store.setDockingU(beat.u);
    }
  }

  async selectScaleStop(stopId: string): Promise<void> {
    const stop = SCALE_STOPS.find((s) => s.id === stopId);
    if (!stop) return;
    await this.selectCamera(stop.cameraKey);
  }

  private async flyToCamera(key: string, durationMs?: number): Promise<void> {
    if (!this.scene) return;
    const token = ++this.flightToken;
    this.assetNotice = null;
    try {
      await this.scene.selectCamera(key, { durationMs });
    } catch (error) {
      this.assetNotice = error instanceof Error ? error.message : String(error);
    }
    if (token === this.flightToken) {
      this.updateAssetStatus();
    }
    this.syncCameraStatus();
  }

  async selectInspect(id: string | null): Promise<void> {
    if (id === null) {
      this.store.setInspect(null);
      return;
    }
    const item = INSPECTION_BY_ID.get(id);
    if (!item) return;
    if (this.store.getState().lyticMode) this.store.setLyticMode(false);
    this.store.setInspect(id);
    const state = this.store.getState();
    const hint = INSPECTION_VIEW_HINTS[id];
    if (hint && !hint.suitableCameras.includes(state.activeCamera)) {
      await this.selectCamera(hint.preferredCamera);
    }
  }

  private syncTheme(): void {
    document.documentElement.setAttribute("data-theme", this.theme);
    document.documentElement.style.colorScheme = this.theme;
    const meta = document.querySelector<HTMLMetaElement>('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", this.theme === "light" ? "#e3e8ee" : "#0f181d");
    const action = this.theme === "dark" ? "Switch to light mode" : "Switch to dark mode";
    this.els.btnTheme.setAttribute("aria-label", action);
    this.els.btnTheme.setAttribute("title", action);
  }

  private toggleTheme(): void {
    this.theme = this.theme === "dark" ? "light" : "dark";
    try {
      window.localStorage.setItem("phage-frontier-theme", this.theme);
    } catch {
      /* Storage can be disabled; the in-memory theme still applies. */
    }
    this.syncTheme();
  }

  toggleInspector(): void {
    this.inspectorCollapsed = !this.inspectorCollapsed;
    this.syncInspector();
    this.els.inspector.classList.remove("inspector--mobile-open");
    this.els.btnInspectMobile.setAttribute("aria-expanded", "false");
  }

  private syncInspector(): void {
    const els = this.els;
    els.inspector.classList.toggle("inspector--collapsed", this.inspectorCollapsed);
    els.btnInspectorCollapse.setAttribute("aria-expanded", this.inspectorCollapsed ? "false" : "true");
    els.btnInspectorCollapse.setAttribute("aria-label", this.inspectorCollapsed ? "Expand inspection panel" : "Collapse inspection panel");
    els.btnInspectorCollapse.replaceChildren(svgIcon(this.inspectorCollapsed ? "chevronUp" : "chevronDown", 15));
    els.inspectorBody.hidden = this.inspectorCollapsed;
  }

  private isPlaying(): boolean {
    const state = this.store.getState();
    return state.lyticMode ? state.lyticPlaying : state.dockingPlaying;
  }

  play(): void {
    const state = this.store.getState();
    if (state.lyticMode) {
      if (state.lyticU >= 1) this.store.setLyticU(0);
      this.store.playLytic();
    } else {
      if (state.dockingU >= 1) this.store.setDockingU(0);
      this.store.playDocking();
    }
  }

  pause(): void {
    if (this.store.getState().lyticMode) this.store.pauseLytic();
    else this.store.pauseDocking();
  }

  togglePlay(): void {
    if (this.isPlaying()) this.pause();
    else this.play();
  }

  stepForward(): void {
    if (this.store.getState().lyticMode) this.store.stepLytic(1);
    else this.store.stepDocking(1);
  }

  stepBackward(): void {
    if (this.store.getState().lyticMode) this.store.stepLytic(-1);
    else this.store.stepDocking(-1);
  }

  resetTimeline(): void {
    if (this.store.getState().lyticMode) this.store.resetLytic();
    else this.store.resetDocking();
  }

  setTimelineU(u: number): void {
    if (this.store.getState().lyticMode) this.store.setLyticU(u);
    else this.store.setDockingU(u);
  }

  setSpeed(speed: ClockSpeed): void {
    if (this.store.getState().lyticMode) this.store.setLyticSpeed(speed);
    else this.store.setDockingSpeed(speed);
  }

  async setMode(mode: "docking" | "lytic"): Promise<void> {
    if (mode === "lytic") {
      this.store.setLyticMode(true);
      if (this.store.getState().activeCamera !== "teaching_lifecycle") {
        await this.selectCamera("teaching_lifecycle");
      }
    } else {
      this.store.setLyticMode(false);
      if (this.store.getState().activeCamera === "teaching_lifecycle") {
        await this.selectCamera("phage_portrait");
      }
    }
  }

  setCompatible(compatible: boolean): void {
    this.store.setCompatible(compatible);
  }

  setResistance(resistance: boolean): void {
    this.store.setResistance(resistance);
  }

  setBiofilmDensity(density: number): void {
    this.store.setBiofilmDensity(density);
  }

  setComparison(comparison: boolean): void {
    this.store.setComparisonMode(comparison);
  }

  setLabels(show: boolean): void {
    this.store.setShowLabels(show);
  }

  setExploded(on: boolean): void {
    this.explodeManual = on;
    this.applySceneState(this.store.getState());
    this.syncExplodeToggle();
  }

  /**
   * "Return to Story": re-frame the active camera preset (or leave the conceptual
   * lytic cell for the phage portrait), clear any inspection isolation and manual
   * exploded toggle. It keeps the visitor on the scale they are exploring rather
   * than teleporting them back to the opening airway shot.
   */
  async returnToStory(): Promise<void> {
    const state = this.store.getState();
    if (state.inspectId) this.store.setInspect(null);
    this.explodeManual = false;
    if (state.lyticMode) {
      this.store.setLyticMode(false);
      if (state.activeCamera === "teaching_lifecycle") {
        this.store.setCamera("phage_portrait" as CameraKey);
        this.applyCameraBeat("phage_portrait");
        await this.flyToCamera("phage_portrait", 1100);
        return;
      }
    }
    await this.flyToCamera(state.activeCamera, 1000);
  }

  openEvidence(sectionId = "summary"): void {
    this.store.setEvidence(sectionId);
    this.scrollEvidenceTo(sectionId);
  }

  closeEvidence(): void {
    this.store.setEvidence(null);
  }

  openNotes(): void {
    this.notesOpen = true;
    this.syncDrawers();
  }

  closeNotes(): void {
    this.notesOpen = false;
    this.syncDrawers();
  }

  async retryFailedAssets(): Promise<void> {
    if (!this.scene) return;
    for (const id of ASSET_ZONE_IDS) {
      const stats = this.scene.getZoneStats(id);
      if (stats.source === "placeholder" || stats.status === "error") {
        await this.scene.reloadZone(id, true);
      }
    }
    this.updateAssetStatus();
    this.refreshNotesAssets();
    // If the active camera's zone just became available, reframe the current view.
    await this.scene.selectCamera(this.store.getState().activeCamera, { durationMs: 700 });
  }

  private syncCameraStatus(): void {
    const camera = CAMERA_BY_KEY.get(this.store.getState().activeCamera);
    if (!camera) return;
    this.els.statusCamera.textContent = `${camera.label} · ${camera.lensMm} mm`;
  }

  private updateAssetStatus(): void {
    if (!this.scene || !this.els) return;
    const zone = this.store.getState().activeZone;
    const stats = this.scene.getZoneStats(zone);
    const els = this.els;
    // Status strings are authored in upper case so the accessible name matches the
    // visual (CSS text-transform) presentation, including for text assertions.
    const fileLabel = stats.file.toUpperCase();
    let text = "";
    let state = "idle";
    if (stats.source === "glb") {
      state = "glb";
      text = `${fileLabel} · ${formatCount(stats.triangles)} TRIS`;
    } else if (stats.source === "placeholder") {
      state = "placeholder";
      text = `${fileLabel} · PLACEHOLDER`;
    } else if (stats.status === "loading") {
      state = "loading";
      text = `LOADING ${fileLabel}`;
    } else {
      state = "idle";
      text = fileLabel;
    }
    if (this.assetNotice) text = this.assetNotice.toUpperCase();
    els.statusAsset.textContent = text;
    els.statusAsset.dataset.assetState = state;
    els.app.dataset.pfAssetState = state;
  }

  // ---------------------------------------------------------------------------
  // State -> DOM + scene
  // ---------------------------------------------------------------------------

  private onFrame(dtSeconds: number): void {
    const state = this.store.getState();
    if (state.dockingPlaying || state.lyticPlaying) {
      this.store.update(dtSeconds);
    }
    this.updateScaleBar();
  }

  private renderState(state: AppState): void {
    this.currentDock = selectDockingState(state);
    this.currentLytic = selectLyticState(state);
    this.applySceneState(state);
    this.renderUi(state);
  }

  private applySceneState(state: AppState): void {
    if (!this.scene) return;
    this.scene.setDockingState(toDockingVisual(this.currentDock));
    this.scene.setLyticState(toLyticVisual(this.currentLytic));
    this.scene.setLyticMode(state.lyticMode);
    if (state.comparisonMode !== this.lastComparison) {
      this.scene.setCocktail(state.comparisonMode);
      this.lastComparison = state.comparisonMode;
    }
    if (state.resistance !== this.lastResistance) {
      this.scene.setResistance(state.resistance);
      this.lastResistance = state.resistance;
    }
    if (state.showLabels !== this.lastShowLabels) {
      this.scene.setShowLabels(state.showLabels);
      this.lastShowLabels = state.showLabels;
    }
    if (state.inspectId !== this.lastInspectId) {
      this.scene.setInspection(state.inspectId);
      this.lastInspectId = state.inspectId;
    }
    if (state.biofilmDensity !== this.lastBiofilm) {
      this.scene.setBiofilmDensity(state.biofilmDensity);
      this.lastBiofilm = state.biofilmDensity;
    }
    const exploded = state.activeCamera === "exploded_molecular" || this.explodeManual;
    if (exploded !== this.lastExploded) {
      this.scene.setExploded(exploded);
      this.lastExploded = exploded;
    }
  }

  private renderUi(state: AppState): void {
    const els = this.els;
    const camera = CAMERA_BY_KEY.get(state.activeCamera);
    const dock = this.currentDock;
    const lytic = this.currentLytic;
    const lyticMode = state.lyticMode;

    // Root data attributes for diagnostics and automated checks.
    els.app.dataset.pfReady = this.ready ? "true" : "false";
    els.app.dataset.pfCamera = state.activeCamera;
    els.app.dataset.pfZone = state.activeZone;
    els.app.dataset.pfMode = lyticMode ? "lytic" : "docking";
    els.app.dataset.pfInspect = state.inspectId ?? "";
    els.app.dataset.pfCompatible = String(state.compatible);
    els.app.dataset.pfResistance = String(state.resistance);
    els.app.dataset.pfComparison = String(state.comparisonMode);
    els.app.dataset.pfLabels = String(state.showLabels);
    els.app.dataset.pfU = (lyticMode ? state.lyticU : state.dockingU).toFixed(4);
    els.app.dataset.pfStage = String(lyticMode ? lytic.stageIndex : dock.stageIndex);

    // Masthead
    els.statusZone.textContent = ZONES[state.activeZone].label;
    if (camera) els.statusCamera.textContent = `${camera.label} · ${camera.lensMm} mm`;
    this.updateAssetStatus();

    // Camera rail
    for (const button of Array.from(els.cameraList.querySelectorAll<HTMLButtonElement>(".cam"))) {
      const active = button.dataset.camera === state.activeCamera;
      button.classList.toggle("cam--active", active);
      button.setAttribute("aria-selected", active ? "true" : "false");
      button.tabIndex = active ? 0 : -1;
    }

    // Scale stops
    const activeStopId = state.activeZone === "pathway" ? "pathway" : state.activeScaleStop;
    for (const button of Array.from(els.scaleStops.querySelectorAll<HTMLButtonElement>(".scale-stop"))) {
      const active = button.dataset.stop === activeStopId;
      button.classList.toggle("scale-stop--active", active);
      button.setAttribute("aria-pressed", active ? "true" : "false");
    }

    // Scale bar text and unit
    const zoneSpec = ZONES[state.activeZone];
    const barNm = zoneSpec.scaleBarPhysicalNm;
    const unitLabel = zoneSpec.scaleUnitLabel.replace(/\s*per unit$/i, "");
    els.scaleBarLabel.textContent = zoneSpec.scaleBarLabel;
    els.scaleUnit.textContent = barNm ? `1 unit = ${unitLabel}` : zoneSpec.scaleUnitLabel;
    els.scaleBar.classList.toggle("scale-bar--conceptual", barNm === null);
    els.scaleBar.setAttribute(
      "aria-label",
      barNm ? `Scale bar: ${zoneSpec.scaleBarLabel} at focal plane` : "Scale: conceptual - not to physical scale",
    );

    // Inspector selection + annotation
    for (const button of Array.from(els.inspectList.querySelectorAll<HTMLButtonElement>(".inspect-item"))) {
      const active = button.dataset.inspect === state.inspectId;
      button.classList.toggle("inspect-item--active", active);
      button.setAttribute("aria-pressed", active ? "true" : "false");
    }
    this.renderAnnotation(state.inspectId);
    els.inspectCount.textContent = `${INSPECTION_ITEMS.length} structures`;

    // Mode tabs and timeline
    const mode: "docking" | "lytic" = lyticMode ? "lytic" : "docking";
    if (mode !== this.lastMode) {
      this.lastMode = mode;
      this.lastStageIndex = -1;
      this.lastCaveat = "";
      this.rebuildStageList();
    }
    els.tabDocking.setAttribute("aria-selected", lyticMode ? "false" : "true");
    els.tabLytic.setAttribute("aria-selected", lyticMode ? "true" : "false");
    els.tabDocking.classList.toggle("mode-tab--active", !lyticMode);
    els.tabLytic.classList.toggle("mode-tab--active", lyticMode);

    const u = lyticMode ? state.lyticU : state.dockingU;
    const playing = lyticMode ? state.lyticPlaying : state.dockingPlaying;
    els.scrubLabel.textContent = lyticMode ? "Lytic teaching progress" : "Docking progress";
    if (!this.scrubbing) els.scrub.value = String(u);
    els.scrub.setAttribute("aria-valuetext", `${Math.round(u * 100)} percent`);
    els.scrub.style.setProperty("--u", `${u * 100}%`);
    els.scrubReadout.textContent = `u ${u.toFixed(3)}`;
    els.btnPlay.setAttribute("aria-pressed", playing ? "true" : "false");
    els.btnPlay.classList.toggle("btn--playing", playing);
    els.btnPlayLabel.textContent = playing ? "Pause" : "Play";
    const playIcon = els.btnPlay.querySelector("#btn-play-icon");
    if (playIcon) playIcon.replaceChildren(svgIcon(playing ? "pause" : "play", 14));
    els.speed.value = String(lyticMode ? state.lyticSpeed : state.dockingSpeed);

    // Stage ticker
    const stageIndex = lyticMode ? lytic.stageIndex : dock.stageIndex;
    const stageLabel = lyticMode ? lytic.stageLabel : dock.stageLabel;
    const stages = lyticMode ? this.lyticStages() : this.dockingStages();
    els.stageIndex.textContent = `${String(stageIndex + 1).padStart(2, "0")} / ${String(stages.length).padStart(2, "0")}`;
    els.stageLabel.textContent = stageLabel;
    if (lyticMode) {
      els.stageBadge.hidden = false;
      els.stageBadge.textContent = "CONCEPTUAL TEACHING SEQUENCE";
      els.stageBadge.className = "stage-ticker__badge stage-ticker__badge--conceptual";
    } else if (dock.productiveDocking) {
      els.stageBadge.hidden = false;
      els.stageBadge.textContent = "PRODUCTIVE DOCKING";
      els.stageBadge.className = "stage-ticker__badge stage-ticker__badge--ok";
    } else if (dock.driftAway > 0.02) {
      els.stageBadge.hidden = false;
      els.stageBadge.textContent = `DRIFT AWAY ${dock.driftAway.toFixed(2)}`;
      els.stageBadge.className = "stage-ticker__badge stage-ticker__badge--blocked";
    } else if (!state.compatible) {
      els.stageBadge.hidden = false;
      els.stageBadge.textContent = "NON-COMPATIBLE ISOLATE";
      els.stageBadge.className = "stage-ticker__badge stage-ticker__badge--blocked";
    } else if (state.resistance) {
      els.stageBadge.hidden = false;
      els.stageBadge.textContent = "RECEPTOR REDUCTION";
      els.stageBadge.className = "stage-ticker__badge stage-ticker__badge--blocked";
    } else {
      els.stageBadge.hidden = true;
      els.stageBadge.textContent = "";
    }

    if (stageIndex !== this.lastStageIndex) {
      this.lastStageIndex = stageIndex;
      for (const chip of Array.from(els.stageList.querySelectorAll<HTMLButtonElement>(".stage-chip"))) {
        const active = Number(chip.dataset.stage) === stageIndex;
        chip.classList.toggle("stage-chip--active", active);
        if (active) chip.setAttribute("aria-current", "step");
        else chip.removeAttribute("aria-current");
      }
    }

    // Caveat line
    const caveat = this.caveatFor(state, dock, lytic);
    if (caveat !== this.lastCaveat) {
      this.lastCaveat = caveat;
      els.dockCaveat.textContent = caveat;
    }
    els.dockCaveat.dataset.caveatKind = lyticMode
      ? "lytic"
      : !state.compatible
        ? "incompatible"
        : state.resistance
          ? "resistance"
          : state.comparisonMode
            ? "cocktail"
            : "docking";

    // Controls
    els.btnCompatible.setAttribute("aria-pressed", state.compatible ? "true" : "false");
    els.btnIncompatible.setAttribute("aria-pressed", state.compatible ? "false" : "true");
    els.btnCompatible.classList.toggle("seg--active", state.compatible);
    els.btnIncompatible.classList.toggle("seg--active", !state.compatible);
    els.toggleResistance.checked = state.resistance;
    els.biofilmSlider.value = String(state.biofilmDensity);
    els.biofilmSlider.style.setProperty("--u", `${state.biofilmDensity * 100}%`);
    els.biofilmReadout.textContent = state.biofilmDensity.toFixed(2);
    els.btnSingle.setAttribute("aria-pressed", state.comparisonMode ? "false" : "true");
    els.btnCocktail.setAttribute("aria-pressed", state.comparisonMode ? "true" : "false");
    els.btnSingle.classList.toggle("seg--active", !state.comparisonMode);
    els.btnCocktail.classList.toggle("seg--active", state.comparisonMode);
    els.toggleLabels.checked = state.showLabels;
    this.syncExplodeToggle();

    // Drawers opened from store state
    this.evidenceOpen = state.clinicalPanelOpen;
    if (state.activeEvidence !== this.lastEvidenceSection) {
      this.lastEvidenceSection = state.activeEvidence;
    }
    this.syncDrawers();
    this.syncInspector();
    if (!this.scene) return;
    this.scene.setShowLabels(state.showLabels);
  }

  private caveatFor(state: AppState, dock: DockingState, lytic: LyticState): string {
    if (state.lyticMode) {
      return `${lytic.stageLabel}: ${lytic.stageDescription} ${CLINICAL.lyticTeachingDisclaimer}`;
    }
    if (!state.compatible) {
      return CLINICAL.compatibilityExplanation.nonCompatible;
    }
    if (state.resistance) {
      return CLINICAL.resistanceCaveat;
    }
    if (state.comparisonMode) {
      return `Illustrative cocktail silhouettes only. ${CLINICAL.cocktailCaveats[0]}`;
    }
    if (state.biofilmDensity >= 0.5) {
      return `${dock.stageLabel}. ${CLINICAL.biofilmCaveat}`;
    }
    const phaseCaveat = this.dockingPhaseCaveat(dock.phase);
    return phaseCaveat ? `${dock.stageLabel}: ${phaseCaveat}` : dock.stageLabel;
  }

  private dockingPhaseCaveat(phase: DockingState["phase"]): string {
    switch (phase) {
      case "fibre_search_and_pilus_binding":
        return "Distal fibre proteins bind type IV pili first; atomic fibre coordinates are not in the deposited sets used here, so fibre curves are a labelled conceptual reconstruction.";
      case "polar_surface_docking":
        return "The tail stays attached near polar pilus-polymerisation sites; docking requires compatible receptors and access through the matrix.";
      case "core_channel_formation":
        return "The channel is formed by ejected core proteins (gp35, gp36, gp37), not by a contractile sheath or a mechanical drill.";
      case "genome_delivery":
        return "Genome delivery terminates in the bacterial cytoplasm, never in a human host cell. Packaged DNA conformation is an artistic biophysical visualisation.";
      case "non_compatible_no_adsorption":
        return CLINICAL.compatibilityExplanation.nonCompatible;
      case "resistance_docking_blocked":
        return CLINICAL.resistanceCaveat;
      default:
        return "";
    }
  }

  private syncExplodeToggle(): void {
    if (!this.els) return;
    const state = this.store.getState();
    const exploded = state.activeCamera === "exploded_molecular" || this.explodeManual;
    this.els.toggleExplode.checked = exploded;
  }

  private renderAnnotation(inspectId: string | null): void {
    const els = this.els;
    if (!inspectId) {
      els.annotation.hidden = true;
      els.inspectHint.hidden = false;
      return;
    }
    const item = INSPECTION_BY_ID.get(inspectId);
    if (!item) {
      els.annotation.hidden = true;
      return;
    }
    els.annotation.hidden = false;
    els.inspectHint.hidden = true;
    if (this.lastAnnotationId !== inspectId) {
      this.lastAnnotationId = inspectId;
      els.inspectorBody.scrollTop = 0;
    }
    els.annotationLabel.textContent = item.label;
    els.annotationProvenance.textContent = item.provenance.toUpperCase();
    els.annotationProvenance.className = `chip chip--${provenanceTone(item.provenance)}`;
    els.annotationSummary.textContent = item.summary;
    els.annotationSourceKey.textContent = item.sourceKey;
    const source = SOURCES[item.sourceKey];
    els.annotationSource.textContent = source ? `${source.citation}. ${source.detail}` : "Source key not found in the register.";
    if (this.scene) {
      const counts = this.scene.getInspectionCounts();
      const count = counts[inspectId] ?? 0;
      els.annotationMatch.textContent = count > 0
        ? `${count} mesh${count === 1 ? "" : "es"} isolated in the loaded specimen`
        : "No modelled counterpart in the loaded specimen - annotation only";
      els.annotationMatch.dataset.match = count > 0 ? "matched" : "unmatched";
    } else {
      els.annotationMatch.textContent = "Scene unavailable";
      els.annotationMatch.dataset.match = "unavailable";
    }
  }

  private dockingStages(): readonly { index: number; label: string; shortLabel: string; fromU: number; toU: number; description: string }[] {
    return DOCKING_STAGES;
  }

  private lyticStages(): readonly { index: number; label: string; shortLabel: string; fromU: number; toU: number; description: string }[] {
    return LYTIC_STAGES;
  }

  private rebuildStageList(): void {
    const lyticMode = this.store.getState().lyticMode;
    const stages = lyticMode ? this.lyticStages() : this.dockingStages();
    this.els.stageList.replaceChildren();
    for (const stage of stages) {
      this.els.stageList.append(
        el("li", { className: "stage-list__item" }, [
          el("button", {
            className: "stage-chip",
            attrs: {
              type: "button",
              "data-stage": String(stage.index),
              "data-testid": `stage-${stage.index}`,
              title: stage.description,
            },
          }, [
            el("span", { className: "stage-chip__num", text: String(stage.index + 1).padStart(2, "0") }),
            el("span", { className: "stage-chip__label", text: stage.shortLabel }),
          ]),
        ]),
      );
    }
  }

  private updateScaleBar(): void {
    if (!this.scene || !this.els) return;
    const state = this.store.getState();
    const zoneSpec = ZONES[state.activeZone];
    const barNm = zoneSpec.scaleBarPhysicalNm;
    if (barNm === null || !zoneSpec.nmPerUnit) {
      this.els.scaleBarLine.style.width = "0px";
      return;
    }
    const metrics = this.scene.getViewMetrics();
    const verticalExtent = 2 * metrics.distance * Math.tan((metrics.fov * Math.PI) / 360);
    if (!(verticalExtent > 0)) return;
    const pixelsPerUnit = metrics.height / verticalExtent;
    const units = barNm / zoneSpec.nmPerUnit;
    const px = Math.min(150, Math.max(12, units * pixelsPerUnit));
    this.els.scaleBarLine.style.width = `${px.toFixed(1)}px`;
  }

  private syncDrawers(): void {
    if (!this.els) return;
    const openEvidence = this.evidenceOpen;
    const openNotes = this.notesOpen;
    const active: "evidence" | "notes" | null = openNotes ? "notes" : openEvidence ? "evidence" : null;
    const changed = active !== this.activeDrawer;
    this.activeDrawer = active;

    this.els.evidenceDrawer.hidden = !openEvidence;
    this.els.evidenceDrawer.setAttribute("aria-hidden", openEvidence ? "false" : "true");
    this.els.notesDrawer.hidden = !openNotes;
    this.els.notesDrawer.setAttribute("aria-hidden", openNotes ? "false" : "true");
    this.els.backdrop.hidden = active === null;

    const inertTargets: HTMLElement[] = [this.els.uiRoot, this.els.labelsLayer];
    for (const target of inertTargets) {
      (target as HTMLElement & { inert: boolean }).inert = active !== null;
    }

    if (changed) {
      if (active) {
        if (document.activeElement instanceof HTMLElement && !this.els.overlayRoot.contains(document.activeElement)) {
          this.previouslyFocused = document.activeElement;
        }
        const close = active === "notes" ? this.els.btnCloseNotes : this.els.btnCloseEvidence;
        requestAnimationFrame(() => close.focus());
      } else if (this.previouslyFocused) {
        this.previouslyFocused.focus();
        this.previouslyFocused = null;
      }
    }
  }

  private scrollEvidenceTo(sectionId: string): void {
    for (const [id, button] of this.evidenceView.indexButtons) {
      button.classList.toggle("evidence-index__btn--active", id === sectionId);
      if (id === sectionId) button.setAttribute("aria-current", "true");
      else button.removeAttribute("aria-current");
    }
    const section = this.evidenceView.sections.get(sectionId);
    if (!section) return;
    requestAnimationFrame(() => {
      if (sectionId === "summary") this.els.evidenceBody.scrollTo({ top: 0, behavior: "smooth" });
      else section.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  }

  // ---------------------------------------------------------------------------
  // Diagnostics / test hook
  // ---------------------------------------------------------------------------

  isReady(): boolean {
    return this.ready;
  }

  getSnapshot(): AppSnapshot {
    const state = this.store.getState();
    return {
      ...state,
      ready: this.ready,
      loading: this.phase === "loading",
      phase: this.phase,
      error: this.error,
      notesOpen: this.notesOpen,
      inspectorCollapsed: this.inspectorCollapsed,
      explodeManual: this.explodeManual,
      exploded: state.activeCamera === "exploded_molecular" || this.explodeManual,
      activeStageLabel: state.lyticMode ? this.currentLytic.stageLabel : this.currentDock.stageLabel,
      docking: this.currentDock,
      lytic: this.currentLytic,
      loadingPercent: this.loadingPercent,
      loadingStatus: this.loadingStatus,
      assetNotice: this.assetNotice,
    };
  }

  getSceneInfo(): SceneInfo | null {
    return this.scene ? this.scene.getInfo() : null;
  }

  getExtraInfo(): Record<string, unknown> | null {
    if (!this.scene) return null;
    return {
      ...this.scene.getExtraInfo(),
      snapshot: {
        phase: this.phase,
        error: this.error,
        loadingPercent: this.loadingPercent,
        loadingStatus: this.loadingStatus,
        ready: this.ready,
        activeDrawer: this.activeDrawer,
        notesOpen: this.notesOpen,
        evidenceOpen: this.evidenceOpen,
        inspectorCollapsed: this.inspectorCollapsed,
      },
    };
  }

  getAssetManager(): AssetManager {
    return this.assets;
  }

  getValidationSummary(): Record<string, unknown> {
    const state = this.store.getState();
    return {
      ready: this.ready,
      phase: this.phase,
      cameraCount: CAMERAS.length,
      inspectionItemCount: INSPECTION_ITEMS.length,
      scaleStops: SCALE_STOPS.map((stop) => stop.id),
      activeCamera: state.activeCamera,
      activeZone: state.activeZone,
      clinicalCards: CLINICAL.clinicalTrials.length,
      pathwaySteps: CLINICAL.pathwaySteps.length,
      hasWebGL: this.scene !== null,
    };
  }
}

export { WebGLUnavailableError };
export const APP_SOURCES = SOURCES;
export const APP_CAMERAS: CameraSpec[] = CAMERAS;
export const APP_DEFAULT_ZONE: ZoneId = "airway";
