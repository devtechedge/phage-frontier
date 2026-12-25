/**
 * Framework-free application store for THE PHAGE FRONTIER.
 *
 * The store is a tiny observable over a pure reducer: `appReducer(state,
 * action)` never mutates its input and returns the same frozen reference when
 * nothing changed. `AppStore` adds `getState`, `subscribe`, `dispatch` and
 * convenience methods for every UI control, plus `update(dtSeconds)` to
 * advance the deterministic docking / lytic timelines from a render loop.
 */

import {
  advanceProgress,
  DEFAULT_FRAME_STEP,
  DEFAULT_SPEED,
  DOCKING_DURATION_SECONDS,
  LYTIC_DURATION_SECONDS,
  isClockSpeed,
  type ClockSpeed,
} from "./clock";
import { clamp01, computeDockingState, type DockingState } from "./kinematics";
import { computeLyticState, type LyticState } from "./lytic";
import {
  getCameraPreset,
  getScaleStop,
  isCameraKey,
  isScaleStopId,
  type CameraKey,
  type ScaleStopId,
  type ZoneId,
} from "./scale";

// ---------------------------------------------------------------------------
// State
// ---------------------------------------------------------------------------

export const QUALITY_PROFILES = ["draft", "standard", "hero"] as const;
export type QualityProfile = (typeof QUALITY_PROFILES)[number];

export function isQualityProfile(value: unknown): value is QualityProfile {
  return typeof value === "string" && (QUALITY_PROFILES as readonly string[]).includes(value);
}

/** Complete application state consumed by the scene and the UI. */
export interface AppState {
  readonly activeZone: ZoneId;
  readonly activeCamera: CameraKey;
  readonly activeScaleStop: ScaleStopId | null;
  readonly inspectId: string | null;
  readonly dockingU: number;
  readonly dockingPlaying: boolean;
  readonly dockingSpeed: ClockSpeed;
  readonly lyticU: number;
  readonly lyticPlaying: boolean;
  readonly lyticMode: boolean;
  readonly lyticSpeed: ClockSpeed;
  readonly compatible: boolean;
  readonly resistance: boolean;
  readonly biofilmDensity: number;
  readonly showLabels: boolean;
  readonly comparisonMode: boolean;
  readonly quality: QualityProfile;
  readonly clinicalPanelOpen: boolean;
  readonly activeEvidence: string | null;
}

const DEFAULT_APP_STATE: AppState = {
  activeZone: "airway",
  activeCamera: "airway_overview",
  activeScaleStop: "airway",
  inspectId: null,
  dockingU: 0,
  dockingPlaying: false,
  dockingSpeed: 1,
  lyticU: 0,
  lyticPlaying: false,
  lyticMode: false,
  lyticSpeed: 1,
  compatible: true,
  resistance: false,
  biofilmDensity: 0.35,
      showLabels: false,
  comparisonMode: false,
  quality: "standard",
  clinicalPanelOpen: false,
  activeEvidence: null,
};

/**
 * Build a frozen initial state, optionally overriding fields. Values are
 * sanitised so a persisted / partial override can never put the simulation
 * out of range. When only `activeCamera` is overridden, the matching zone and
 * scale stop are derived from the camera preset.
 */
export function createInitialAppState(overrides: Partial<AppState> = {}): AppState {
  let next: AppState = { ...DEFAULT_APP_STATE, ...overrides };
  if (
    overrides.activeCamera !== undefined &&
    isCameraKey(overrides.activeCamera) &&
    overrides.activeZone === undefined &&
    overrides.activeScaleStop === undefined
  ) {
    const preset = getCameraPreset(overrides.activeCamera);
    next = { ...next, activeZone: preset.zone, activeScaleStop: preset.scaleStopId };
  }
  return Object.freeze({
    ...next,
    dockingU: clamp01(next.dockingU),
    lyticU: clamp01(next.lyticU),
    dockingSpeed: isClockSpeed(next.dockingSpeed) ? next.dockingSpeed : DEFAULT_SPEED,
    lyticSpeed: isClockSpeed(next.lyticSpeed) ? next.lyticSpeed : DEFAULT_SPEED,
    biofilmDensity: clamp01(next.biofilmDensity),
    quality: isQualityProfile(next.quality) ? next.quality : "standard",
  });
}

/** Initial application state (airway overview, docking and lytic at u = 0). */
export const INITIAL_APP_STATE: AppState = createInitialAppState();

// ---------------------------------------------------------------------------
// Actions and pure reducer
// ---------------------------------------------------------------------------

export type AppAction =
  | { readonly type: "setCamera"; readonly camera: CameraKey }
  | { readonly type: "setScaleStop"; readonly scaleStop: ScaleStopId }
  | { readonly type: "setInspect"; readonly inspectId: string | null }
  | { readonly type: "setDockingU"; readonly u: number }
  | { readonly type: "playDocking" }
  | { readonly type: "pauseDocking" }
  | { readonly type: "toggleDocking" }
  | { readonly type: "stepDocking"; readonly frames?: number }
  | { readonly type: "resetDocking" }
  | { readonly type: "setDockingSpeed"; readonly speed: ClockSpeed }
  | { readonly type: "setLyticU"; readonly u: number }
  | { readonly type: "playLytic" }
  | { readonly type: "pauseLytic" }
  | { readonly type: "toggleLytic" }
  | { readonly type: "stepLytic"; readonly frames?: number }
  | { readonly type: "resetLytic" }
  | { readonly type: "setLyticMode"; readonly enabled: boolean }
  | { readonly type: "setLyticSpeed"; readonly speed: ClockSpeed }
  | { readonly type: "setCompatible"; readonly compatible: boolean }
  | { readonly type: "setResistance"; readonly resistance: boolean }
  | { readonly type: "setBiofilmDensity"; readonly density: number }
  | { readonly type: "setShowLabels"; readonly showLabels: boolean }
  | { readonly type: "setComparisonMode"; readonly comparisonMode: boolean }
  | { readonly type: "setQuality"; readonly quality: QualityProfile }
  | { readonly type: "setEvidence"; readonly evidenceId: string | null }
  | { readonly type: "setClinicalPanelOpen"; readonly open: boolean }
  | { readonly type: "returnToStory" }
  | { readonly type: "tick"; readonly dtSeconds: number };

function freezeState(state: AppState): AppState {
  return Object.freeze(state);
}

function withCamera(state: AppState, camera: CameraKey): AppState {
  if (!isCameraKey(camera)) return state;
  const preset = getCameraPreset(camera);
  if (
    state.activeCamera === preset.key &&
    state.activeZone === preset.zone &&
    state.activeScaleStop === preset.scaleStopId
  ) {
    return state;
  }
  return freezeState({
    ...state,
    activeCamera: preset.key,
    activeZone: preset.zone,
    activeScaleStop: preset.scaleStopId,
  });
}

function withScaleStop(state: AppState, scaleStop: ScaleStopId): AppState {
  if (!isScaleStopId(scaleStop)) return state;
  const stop = getScaleStop(scaleStop);
  if (
    state.activeScaleStop === stop.id &&
    state.activeZone === stop.zone &&
    state.activeCamera === stop.cameraKey
  ) {
    return state;
  }
  return freezeState({
    ...state,
    activeScaleStop: stop.id,
    activeZone: stop.zone,
    activeCamera: stop.cameraKey,
  });
}

function withDockingPlaying(state: AppState, playing: boolean): AppState {
  if (!playing) {
    if (!state.dockingPlaying) return state;
    return freezeState({ ...state, dockingPlaying: false });
  }
  // Pressing play at the end restarts the timeline (same rule as SimulationClock.play).
  const u = state.dockingU >= 1 ? 0 : state.dockingU;
  if (state.dockingPlaying && u === state.dockingU) return state;
  return freezeState({ ...state, dockingU: u, dockingPlaying: true });
}

function withLyticPlaying(state: AppState, playing: boolean): AppState {
  if (!playing) {
    if (!state.lyticPlaying) return state;
    return freezeState({ ...state, lyticPlaying: false });
  }
  const u = state.lyticU >= 1 ? 0 : state.lyticU;
  if (state.lyticPlaying && u === state.lyticU) return state;
  return freezeState({ ...state, lyticU: u, lyticPlaying: true });
}

function withDockingStep(state: AppState, frames: number): AppState {
  const delta = (Number.isFinite(frames) ? frames : 0) * DEFAULT_FRAME_STEP;
  const nextU = clamp01(state.dockingU + delta);
  if (nextU === state.dockingU && !state.dockingPlaying) return state;
  return freezeState({ ...state, dockingU: nextU, dockingPlaying: false });
}

function withLyticStep(state: AppState, frames: number): AppState {
  const delta = (Number.isFinite(frames) ? frames : 0) * DEFAULT_FRAME_STEP;
  const nextU = clamp01(state.lyticU + delta);
  if (nextU === state.lyticU && !state.lyticPlaying) return state;
  return freezeState({ ...state, lyticU: nextU, lyticPlaying: false });
}

/**
 * Pure application reducer. Returns the exact same frozen state reference when
 * an action has no effect (invalid values are ignored, unchanged values are a
 * no-op), so subscribers are only notified on real changes.
 */
export function appReducer(state: AppState, action: AppAction): AppState {
  switch (action.type) {
    case "setCamera":
      return withCamera(state, action.camera);
    case "setScaleStop":
      return withScaleStop(state, action.scaleStop);
    case "setInspect": {
      const inspectId = action.inspectId === null || action.inspectId === "" ? null : action.inspectId;
      if (state.inspectId === inspectId) return state;
      return freezeState({ ...state, inspectId });
    }
    case "setDockingU": {
      const u = clamp01(action.u);
      if (state.dockingU === u) return state;
      return freezeState({ ...state, dockingU: u });
    }
    case "playDocking":
      return withDockingPlaying(state, true);
    case "pauseDocking":
      return withDockingPlaying(state, false);
    case "toggleDocking":
      return withDockingPlaying(state, !state.dockingPlaying);
    case "stepDocking":
      return withDockingStep(state, action.frames ?? 1);
    case "resetDocking": {
      if (state.dockingU === 0 && !state.dockingPlaying) return state;
      return freezeState({ ...state, dockingU: 0, dockingPlaying: false });
    }
    case "setDockingSpeed": {
      if (!isClockSpeed(action.speed) || state.dockingSpeed === action.speed) return state;
      return freezeState({ ...state, dockingSpeed: action.speed });
    }
    case "setLyticU": {
      const u = clamp01(action.u);
      if (state.lyticU === u) return state;
      return freezeState({ ...state, lyticU: u });
    }
    case "playLytic":
      return withLyticPlaying(state, true);
    case "pauseLytic":
      return withLyticPlaying(state, false);
    case "toggleLytic":
      return withLyticPlaying(state, !state.lyticPlaying);
    case "stepLytic":
      return withLyticStep(state, action.frames ?? 1);
    case "resetLytic": {
      if (state.lyticU === 0 && !state.lyticPlaying) return state;
      return freezeState({ ...state, lyticU: 0, lyticPlaying: false });
    }
    case "setLyticMode": {
      if (state.lyticMode === action.enabled) return state;
      return freezeState({ ...state, lyticMode: action.enabled });
    }
    case "setLyticSpeed": {
      if (!isClockSpeed(action.speed) || state.lyticSpeed === action.speed) return state;
      return freezeState({ ...state, lyticSpeed: action.speed });
    }
    case "setCompatible": {
      if (state.compatible === action.compatible) return state;
      return freezeState({ ...state, compatible: action.compatible });
    }
    case "setResistance": {
      if (state.resistance === action.resistance) return state;
      return freezeState({ ...state, resistance: action.resistance });
    }
    case "setBiofilmDensity": {
      const density = clamp01(action.density);
      if (state.biofilmDensity === density) return state;
      return freezeState({ ...state, biofilmDensity: density });
    }
    case "setShowLabels": {
      if (state.showLabels === action.showLabels) return state;
      return freezeState({ ...state, showLabels: action.showLabels });
    }
    case "setComparisonMode": {
      if (state.comparisonMode === action.comparisonMode) return state;
      return freezeState({ ...state, comparisonMode: action.comparisonMode });
    }
    case "setQuality": {
      if (!isQualityProfile(action.quality) || state.quality === action.quality) return state;
      return freezeState({ ...state, quality: action.quality });
    }
    case "setEvidence": {
      const evidenceId =
        action.evidenceId === null || action.evidenceId === "" ? null : action.evidenceId;
      const panelOpen = evidenceId !== null;
      if (state.activeEvidence === evidenceId && state.clinicalPanelOpen === panelOpen) {
        return state;
      }
      return freezeState({
        ...state,
        activeEvidence: evidenceId,
        clinicalPanelOpen: panelOpen,
      });
    }
    case "setClinicalPanelOpen": {
      if (state.clinicalPanelOpen === action.open) return state;
      return freezeState({ ...state, clinicalPanelOpen: action.open });
    }
    case "returnToStory": {
      const next = withCamera(state, "airway_overview");
      if (next.inspectId === null) return next;
      return freezeState({ ...next, inspectId: null });
    }
    case "tick": {
      let next = state;
      if (state.dockingPlaying) {
        const advance = advanceProgress(
          state.dockingU,
          action.dtSeconds,
          state.dockingSpeed,
          DOCKING_DURATION_SECONDS,
        );
        if (advance.deltaU > 0) {
          next = {
            ...next,
            dockingU: advance.u,
            dockingPlaying: advance.reachedEnd ? false : next.dockingPlaying,
          };
        }
      }
      if (state.lyticPlaying) {
        const advance = advanceProgress(
          state.lyticU,
          action.dtSeconds,
          state.lyticSpeed,
          LYTIC_DURATION_SECONDS,
        );
        if (advance.deltaU > 0) {
          next = {
            ...next,
            lyticU: advance.u,
            lyticPlaying: advance.reachedEnd ? false : next.lyticPlaying,
          };
        }
      }
      if (next === state) return state;
      return freezeState(next);
    }
    default: {
      // Exhaustiveness guard: unknown actions return the current state.
      return state;
    }
  }
}

// ---------------------------------------------------------------------------
// Selectors
// ---------------------------------------------------------------------------

/** Docking state derived from the app state (u, compatibility, biofilm density, resistance). */
export function selectDockingState(state: AppState): DockingState {
  return computeDockingState({
    u: state.dockingU,
    compatible: state.compatible,
    biofilmDensity: state.biofilmDensity,
    resistance: state.resistance,
  });
}

/** Generic lytic teaching state derived from the app state. */
export function selectLyticState(state: AppState): LyticState {
  return computeLyticState({ u: state.lyticU, lyticMode: state.lyticMode });
}

// ---------------------------------------------------------------------------
// Observable store
// ---------------------------------------------------------------------------

/** Listener notified with the new frozen state after every effective change. */
export type StoreListener = (state: AppState) => void;

/**
 * Tiny framework-free observable store around `appReducer`.
 *
 * ```ts
 * const store = createAppStore();
 * const unsubscribe = store.subscribe((state) => render(state));
 * store.setCamera("receptor_docking");
 * store.update(frameDeltaSeconds); // advances whichever timeline is playing
 * ```
 */
export class AppStore {
  private state: AppState;
  private readonly listeners = new Set<StoreListener>();

  constructor(initial?: Partial<AppState>) {
    this.state = createInitialAppState(initial);
  }

  /** Current frozen state. */
  getState(): AppState {
    return this.state;
  }

  /**
   * Subscribe to state changes. Returns an unsubscribe function.
   * Listeners are called synchronously, once per effective change.
   */
  subscribe(listener: StoreListener): () => void {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  }

  /** Apply an action; returns the new state (or the same state when unchanged). */
  dispatch(action: AppAction): AppState {
    const next = appReducer(this.state, action);
    if (next === this.state) return this.state;
    this.state = next;
    for (const listener of Array.from(this.listeners)) {
      listener(next);
    }
    return next;
  }

  /** Advance the playing timeline(s) by `dtSeconds` seconds. */
  update(dtSeconds: number): AppState {
    return this.dispatch({ type: "tick", dtSeconds });
  }

  // --- Navigation ---------------------------------------------------------

  setCamera(camera: CameraKey): AppState {
    return this.dispatch({ type: "setCamera", camera });
  }

  setScaleStop(scaleStop: ScaleStopId): AppState {
    return this.dispatch({ type: "setScaleStop", scaleStop });
  }

  setInspect(inspectId: string | null): AppState {
    return this.dispatch({ type: "setInspect", inspectId });
  }

  returnToStory(): AppState {
    return this.dispatch({ type: "returnToStory" });
  }

  // --- Docking timeline --------------------------------------------------

  setDockingU(u: number): AppState {
    return this.dispatch({ type: "setDockingU", u });
  }

  playDocking(): AppState {
    return this.dispatch({ type: "playDocking" });
  }

  pauseDocking(): AppState {
    return this.dispatch({ type: "pauseDocking" });
  }

  toggleDocking(): AppState {
    return this.dispatch({ type: "toggleDocking" });
  }

  /** Step the docking timeline by `frames` frames (default 1 = 1/48 of the timeline). */
  stepDocking(frames = 1): AppState {
    return this.dispatch({ type: "stepDocking", frames });
  }

  stepDockingForward(): AppState {
    return this.stepDocking(1);
  }

  stepDockingBackward(): AppState {
    return this.stepDocking(-1);
  }

  resetDocking(): AppState {
    return this.dispatch({ type: "resetDocking" });
  }

  setDockingSpeed(speed: ClockSpeed): AppState {
    return this.dispatch({ type: "setDockingSpeed", speed });
  }

  // --- Lytic teaching timeline ------------------------------------------

  setLyticU(u: number): AppState {
    return this.dispatch({ type: "setLyticU", u });
  }

  playLytic(): AppState {
    return this.dispatch({ type: "playLytic" });
  }

  pauseLytic(): AppState {
    return this.dispatch({ type: "pauseLytic" });
  }

  /** Toggle playback of the lytic teaching timeline. */
  toggleLytic(): AppState {
    return this.dispatch({ type: "toggleLytic" });
  }

  /** Step the lytic timeline by `frames` frames (default 1 = 1/48 of the timeline). */
  stepLytic(frames = 1): AppState {
    return this.dispatch({ type: "stepLytic", frames });
  }

  stepLyticForward(): AppState {
    return this.stepLytic(1);
  }

  stepLyticBackward(): AppState {
    return this.stepLytic(-1);
  }

  resetLytic(): AppState {
    return this.dispatch({ type: "resetLytic" });
  }

  /** Show/hide the separate generic lytic-cycle teaching cell and timeline. */
  setLyticMode(enabled: boolean): AppState {
    return this.dispatch({ type: "setLyticMode", enabled });
  }

  setLyticSpeed(speed: ClockSpeed): AppState {
    return this.dispatch({ type: "setLyticSpeed", speed });
  }

  // --- Scientific controls ----------------------------------------------

  setCompatible(compatible: boolean): AppState {
    return this.dispatch({ type: "setCompatible", compatible });
  }

  setResistance(resistance: boolean): AppState {
    return this.dispatch({ type: "setResistance", resistance });
  }

  /** Set conceptual biofilm matrix density (clamped 0..1). */
  setBiofilmDensity(density: number): AppState {
    return this.dispatch({ type: "setBiofilmDensity", density });
  }

  // --- Display ------------------------------------------------------------

  setShowLabels(showLabels: boolean): AppState {
    return this.dispatch({ type: "setShowLabels", showLabels });
  }

  setComparisonMode(comparisonMode: boolean): AppState {
    return this.dispatch({ type: "setComparisonMode", comparisonMode });
  }

  setQuality(quality: QualityProfile): AppState {
    return this.dispatch({ type: "setQuality", quality });
  }

  // --- Clinical evidence panel ------------------------------------------

  /** Select an evidence id (opens the panel) or pass null to close it. */
  setEvidence(evidenceId: string | null): AppState {
    return this.dispatch({ type: "setEvidence", evidenceId });
  }

  setClinicalPanelOpen(open: boolean): AppState {
    return this.dispatch({ type: "setClinicalPanelOpen", open });
  }

  // --- Derived convenience ----------------------------------------------

  getDockingState(): DockingState {
    return selectDockingState(this.state);
  }

  getLyticState(): LyticState {
    return selectLyticState(this.state);
  }
}

/** Create an `AppStore`, optionally seeded with partial initial state. */
export function createAppStore(initial?: Partial<AppState>): AppStore {
  return new AppStore(initial);
}
