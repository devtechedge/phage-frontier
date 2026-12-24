/**
 * Small, non-sensitive test hook for automated verification.
 *
 * window.__PHAGE_FRONTIER__ exposes readiness, the current app snapshot and a
 * set of actions mirroring the UI controls. It is a thin façade over the same
 * methods the DOM buttons call, so automated checks exercise real behaviour.
 */
import type { ClockSpeed } from "./sim";
import type { SceneInfo } from "./scene/types";
import type { AppSnapshot, PhageFrontierApp } from "./ui/app";

export interface PhageFrontierActions {
  selectCamera(key: string): Promise<void>;
  selectScaleStop(id: string): Promise<void>;
  inspect(id: string | null): Promise<void>;
  clearInspection(): Promise<void>;
  setDockU(u: number): void;
  play(): void;
  pause(): void;
  togglePlay(): void;
  stepForward(): void;
  stepBackward(): void;
  resetTimeline(): void;
  setMode(mode: "docking" | "lytic"): Promise<void>;
  setCompatible(compatible: boolean): void;
  setResistance(resistance: boolean): void;
  setBiofilmDensity(density: number): void;
  setComparison(comparison: boolean): void;
  setLabels(show: boolean): void;
  setSpeed(speed: ClockSpeed): void;
  setExploded(on: boolean): void;
  openEvidence(sectionId?: string): void;
  closeEvidence(): void;
  openNotes(): void;
  closeNotes(): void;
  returnToStory(): Promise<void>;
  retryAssets(): Promise<void>;
  getSceneInfo(): SceneInfo | null;
}

export interface PhageFrontierHook {
  readonly version: string;
  readonly ready: boolean;
  readonly fallback: boolean;
  readonly state: AppSnapshot | Record<string, unknown>;
  readonly actions: PhageFrontierActions;
  getState(): AppSnapshot | Record<string, unknown>;
  sceneInfo(): SceneInfo | null;
  getExtraInfo(): Record<string, unknown> | null;
  validation(): Record<string, unknown>;
}

declare global {
  interface Window {
    /**
     * Installed by src/main.ts once the exhibit boots. Declared non-optional so
     * TypeScript consumers (tests) can read `window.__PHAGE_FRONTIER__.ready`
     * after a `Boolean(window.__PHAGE_FRONTIER__)` wait; at runtime it is
     * undefined until boot completes.
     */
    __PHAGE_FRONTIER__: PhageFrontierHook;
  }
}

export const HOOK_VERSION = "1.0.0";

export function installTestHook(app: PhageFrontierApp): PhageFrontierHook {
  const actions: PhageFrontierActions = {
    selectCamera: (key) => app.selectCamera(key),
    selectScaleStop: (id) => app.selectScaleStop(id),
    inspect: (id) => app.selectInspect(id),
    clearInspection: () => app.selectInspect(null),
    setDockU: (u) => app.setTimelineU(u),
    play: () => app.play(),
    pause: () => app.pause(),
    togglePlay: () => app.togglePlay(),
    stepForward: () => app.stepForward(),
    stepBackward: () => app.stepBackward(),
    resetTimeline: () => app.resetTimeline(),
    setMode: (mode) => app.setMode(mode),
    setCompatible: (compatible) => app.setCompatible(compatible),
    setResistance: (resistance) => app.setResistance(resistance),
    setBiofilmDensity: (density) => app.setBiofilmDensity(density),
    setComparison: (comparison) => app.setComparison(comparison),
    setLabels: (show) => app.setLabels(show),
    setSpeed: (speed) => app.setSpeed(speed),
    setExploded: (on) => app.setExploded(on),
    openEvidence: (sectionId) => app.openEvidence(sectionId ?? "summary"),
    closeEvidence: () => app.closeEvidence(),
    openNotes: () => app.openNotes(),
    closeNotes: () => app.closeNotes(),
    returnToStory: () => app.returnToStory(),
    retryAssets: () => app.retryFailedAssets(),
    getSceneInfo: () => app.getSceneInfo(),
  };

  const hook: PhageFrontierHook = {
    version: HOOK_VERSION,
    get ready() {
      return app.isReady();
    },
    fallback: false,
    get state() {
      return app.getSnapshot();
    },
    actions,
    getState: () => app.getSnapshot(),
    sceneInfo: () => app.getSceneInfo(),
    getExtraInfo: () => app.getExtraInfo(),
    validation: () => app.getValidationSummary(),
  };

  window.__PHAGE_FRONTIER__ = hook;
  return hook;
}

/** Degraded hook installed when WebGL is unavailable (no 3D scene, evidence still reachable). */
export function installFallbackHook(payload: Record<string, unknown>): void {
  const hook: PhageFrontierHook = {
    version: HOOK_VERSION,
    ready: true,
    fallback: true,
    state: payload,
    actions: {
      selectCamera: async () => undefined,
      selectScaleStop: async () => undefined,
      inspect: async () => undefined,
      clearInspection: async () => undefined,
      setDockU: () => undefined,
      play: () => undefined,
      pause: () => undefined,
      togglePlay: () => undefined,
      stepForward: () => undefined,
      stepBackward: () => undefined,
      resetTimeline: () => undefined,
      setMode: async () => undefined,
      setCompatible: () => undefined,
      setResistance: () => undefined,
      setBiofilmDensity: () => undefined,
      setComparison: () => undefined,
      setLabels: () => undefined,
      setSpeed: () => undefined,
      setExploded: () => undefined,
      openEvidence: () => undefined,
      closeEvidence: () => undefined,
      openNotes: () => undefined,
      closeNotes: () => undefined,
      returnToStory: async () => undefined,
      retryAssets: async () => undefined,
      getSceneInfo: () => null,
    },
    getState: () => payload,
    sceneInfo: () => null,
    getExtraInfo: () => null,
    validation: () => ({ ready: true, fallback: true }),
  };
  window.__PHAGE_FRONTIER__ = hook;
}
