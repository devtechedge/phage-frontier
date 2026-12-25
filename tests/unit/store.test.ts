import { describe, expect, it } from "vitest";
import {
  AppStore,
  DEFAULT_FRAME_STEP,
  INITIAL_APP_STATE,
  appReducer,
  computeDockingState,
  computeLyticState,
  createAppStore,
  createInitialAppState,
  selectDockingState,
  selectLyticState,
  type AppAction,
  type AppState,
  type CameraKey,
  type ClockSpeed,
  type QualityProfile,
  type ScaleStopId,
} from "../../src/sim/index";

describe("initial state", () => {
  it("starts at the airway overview with sensible scientific defaults", () => {
    expect(INITIAL_APP_STATE).toEqual({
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
    });
    expect(Object.isFrozen(INITIAL_APP_STATE)).toBe(true);
  });

  it("createInitialAppState sanitises partial overrides", () => {
    const state = createInitialAppState({
      activeCamera: "phage_portrait",
      dockingU: 7,
      lyticU: -3,
      biofilmDensity: 4,
      dockingSpeed: 3 as ClockSpeed,
      lyticSpeed: 0 as ClockSpeed,
      quality: "ultra" as QualityProfile,
    });
    expect(state.activeCamera).toBe("phage_portrait");
    expect(state.activeZone).toBe("molecular");
    expect(state.activeScaleStop).toBe("virion");
    expect(state.dockingU).toBe(1);
    expect(state.lyticU).toBe(0);
    expect(state.biofilmDensity).toBe(1);
    expect(state.dockingSpeed).toBe(1);
    expect(state.lyticSpeed).toBe(1);
    expect(state.quality).toBe("standard");
    expect(Object.isFrozen(state)).toBe(true);
  });

  it("createInitialAppState keeps explicit zone/scale overrides", () => {
    const state = createInitialAppState({
      activeCamera: "biofilm_surface",
      activeZone: "molecular",
      activeScaleStop: null,
    });
    expect(state.activeZone).toBe("molecular");
    expect(state.activeScaleStop).toBeNull();
  });

  it("each store gets an independent state object", () => {
    const a = createAppStore();
    const b = createAppStore();
    expect(a).toBeInstanceOf(AppStore);
    expect(a.getState()).toEqual(INITIAL_APP_STATE);
    expect(b.getState()).toEqual(INITIAL_APP_STATE);
    expect(a.getState()).not.toBe(b.getState());
      a.setShowLabels(true);
      expect(a.getState().showLabels).toBe(true);
      expect(b.getState().showLabels).toBe(false);
    expect(a.getState()).not.toBe(b.getState());
  });
});

describe("subscriptions and dispatch", () => {
  it("notifies subscribers on real changes only and stops after unsubscribe", () => {
    const store = createAppStore();
    const seen: AppState[] = [];
    const unsubscribe = store.subscribe((state) => seen.push(state));

    store.setShowLabels(true);
    expect(seen).toHaveLength(1);
    expect(seen[0]).toBe(store.getState());
    expect(Object.isFrozen(seen[0])).toBe(true);

    // No-op action: same value, no notification.
    store.setShowLabels(true);
    expect(seen).toHaveLength(1);

    unsubscribe();
    store.setShowLabels(false);
    expect(seen).toHaveLength(1);
    expect(store.getState().showLabels).toBe(false);
  });

  it("supports multiple independent listeners and unsubscribing during dispatch", () => {
    const store = createAppStore();
    const calls: string[] = [];
    const offA = store.subscribe(() => calls.push("A"));
    const offB = store.subscribe(() => calls.push("B"));
    const offC = store.subscribe(() => {
      calls.push("C");
      offC();
    });

    store.setComparisonMode(true);
    expect(calls).toEqual(["A", "B", "C"]);
    calls.length = 0;

    store.setComparisonMode(false);
    expect(calls).toEqual(["A", "B"]);
    offA();
    offB();
    store.setComparisonMode(true);
    expect(calls).toEqual(["A", "B"]);
  });

  it("dispatch returns the new state and ignores unknown actions via the reducer", () => {
    const store = createAppStore();
    const next = store.dispatch({ type: "setQuality", quality: "hero" });
    expect(next).toBe(store.getState());
    expect(next.quality).toBe("hero");

    const before = store.getState();
    const after = store.dispatch({ type: "does_not_exist" } as unknown as AppAction);
    expect(after).toBe(before);
  });

  it("the reducer is pure and never mutates its input", () => {
    const before = createAppStore().getState();
    const snapshot = JSON.parse(JSON.stringify(before)) as AppState;
    const after = appReducer(before, { type: "setCamera", camera: "biofilm_surface" });
    expect(before).toEqual(snapshot);
    expect(before.activeCamera).toBe("airway_overview");
    expect(after.activeCamera).toBe("biofilm_surface");
    expect(after).not.toBe(before);
    expect(Object.isFrozen(after)).toBe(true);

    expect(appReducer(after, { type: "setCamera", camera: "biofilm_surface" })).toBe(after);
    expect(appReducer(after, { type: "setDockingSpeed", speed: 3 as ClockSpeed })).toBe(after);
    expect(appReducer(after, { type: "setQuality", quality: "ultra" as QualityProfile })).toBe(after);
  });
});

describe("camera and scale navigation", () => {
  const cameraTable: Array<[CameraKey, AppState["activeZone"], ScaleStopId | null]> = [
    ["airway_overview", "airway", "airway"],
    ["biofilm_surface", "biofilm", "biofilm"],
    ["phage_portrait", "molecular", "virion"],
    ["receptor_docking", "molecular", "virion"],
    ["envelope_cross_section", "molecular", "bacterium"],
    ["exploded_molecular", "molecular", "virion"],
    ["therapeutic_pathway", "pathway", null],
    ["teaching_lifecycle", "molecular", "bacterium"],
  ];

  it("setCamera updates camera, zone and scale stop together", () => {
    const store = createAppStore();
    for (const [camera, zone, scaleStop] of cameraTable) {
      store.setCamera(camera);
      const state = store.getState();
      expect(state.activeCamera, camera).toBe(camera);
      expect(state.activeZone, camera).toBe(zone);
      expect(state.activeScaleStop, camera).toBe(scaleStop);
    }
  });

  it("setCamera is a no-op when the camera and derived fields already match", () => {
    const store = createAppStore();
    const before = store.getState();
    store.setCamera("airway_overview");
    expect(store.getState()).toBe(before);
    store.setCamera("phage_portrait");
    const after = store.getState();
    store.setCamera("phage_portrait");
    expect(store.getState()).toBe(after);
  });

  it("setScaleStop jumps to the stop's canonical camera and zone", () => {
    const store = createAppStore();
    const table: Array<[ScaleStopId, CameraKey, AppState["activeZone"]]> = [
      ["airway", "airway_overview", "airway"],
      ["biofilm", "biofilm_surface", "biofilm"],
      ["bacterium", "envelope_cross_section", "molecular"],
      ["virion", "phage_portrait", "molecular"],
    ];
    for (const [stop, camera, zone] of table) {
      store.setScaleStop(stop);
      expect(store.getState().activeScaleStop).toBe(stop);
      expect(store.getState().activeCamera).toBe(camera);
      expect(store.getState().activeZone).toBe(zone);
    }
  });

  it("setInspect selects, clears and normalises empty ids", () => {
    const store = createAppStore();
    expect(store.getState().inspectId).toBeNull();
    store.setInspect("capsid");
    expect(store.getState().inspectId).toBe("capsid");
    const selected = store.getState();
    store.setInspect("capsid");
    expect(store.getState()).toBe(selected);
    store.setInspect(null);
    expect(store.getState().inspectId).toBeNull();
    store.setInspect("pili");
    store.setInspect("");
    expect(store.getState().inspectId).toBeNull();
  });

  it("returnToStory resets to the airway overview and clears inspection", () => {
    const store = createAppStore();
    store.setCamera("exploded_molecular");
    store.setInspect("capsid");
    store.returnToStory();
    expect(store.getState().activeCamera).toBe("airway_overview");
    expect(store.getState().activeZone).toBe("airway");
    expect(store.getState().activeScaleStop).toBe("airway");
    expect(store.getState().inspectId).toBeNull();

    const settled = store.getState();
    store.returnToStory();
    expect(store.getState()).toBe(settled);
  });
});

describe("docking timeline", () => {
  it("setDockingU clamps while preserving the play state", () => {
    const store = createAppStore();
    store.setDockingU(0.25);
    expect(store.getState().dockingU).toBe(0.25);
    store.setDockingU(-1);
    expect(store.getState().dockingU).toBe(0);
    store.setDockingU(2);
    expect(store.getState().dockingU).toBe(1);

    store.setDockingU(0.1);
    store.playDocking();
    store.setDockingU(0.4);
    expect(store.getState().dockingPlaying).toBe(true);
  });

  it("updates by dt at the current speed and auto-pauses at u = 1", () => {
    const store = createAppStore();
    store.playDocking();
    expect(store.getState().dockingPlaying).toBe(true);
    store.update(3);
    expect(store.getState().dockingU).toBeCloseTo(0.25, 15);
    store.update(1000);
    expect(store.getState().dockingU).toBe(1);
    expect(store.getState().dockingPlaying).toBe(false);

    const atEnd = store.getState();
    store.update(1);
    expect(store.getState()).toBe(atEnd);
  });

  it("playDocking at u = 1 restarts from 0", () => {
    const store = createAppStore();
    store.setDockingU(1);
    store.playDocking();
    expect(store.getState().dockingU).toBe(0);
    expect(store.getState().dockingPlaying).toBe(true);
  });

  it("pause and toggle control playback", () => {
    const store = createAppStore();
    store.toggleDocking();
    expect(store.getState().dockingPlaying).toBe(true);
    store.update(1);
    const advanced = store.getState().dockingU;
    store.toggleDocking();
    expect(store.getState().dockingPlaying).toBe(false);
    store.update(1);
    expect(store.getState().dockingU).toBe(advanced);
    store.toggleDocking();
    expect(store.getState().dockingPlaying).toBe(true);
    store.pauseDocking();
    expect(store.getState().dockingPlaying).toBe(false);
  });

  it("stepDocking moves by 1/48 frames, clamps and pauses", () => {
    const store = createAppStore();
    store.playDocking();
    store.stepDocking();
    expect(store.getState().dockingU).toBeCloseTo(DEFAULT_FRAME_STEP, 15);
    expect(store.getState().dockingPlaying).toBe(false);

    store.stepDocking(-1);
    expect(store.getState().dockingU).toBe(0);
    store.stepDocking(-5);
    expect(store.getState().dockingU).toBe(0);

    store.stepDocking(48);
    expect(store.getState().dockingU).toBeCloseTo(1, 12);
    store.stepDocking();
    expect(store.getState().dockingU).toBe(1);

    store.setDockingU(0.5);
    store.stepDockingBackward();
    expect(store.getState().dockingU).toBeCloseTo(0.5 - DEFAULT_FRAME_STEP, 15);
    store.stepDockingForward();
    expect(store.getState().dockingU).toBeCloseTo(0.5, 15);
  });

  it("resetDocking returns to 0 and pauses", () => {
    const store = createAppStore();
    store.setDockingU(0.6);
    store.playDocking();
    store.resetDocking();
    expect(store.getState().dockingU).toBe(0);
    expect(store.getState().dockingPlaying).toBe(false);
    const reset = store.getState();
    store.resetDocking();
    expect(store.getState()).toBe(reset);
  });

  it("setDockingSpeed accepts the four presets and changes update rate", () => {
    const store = createAppStore();
    for (const speed of [0.25, 0.5, 1, 2] as const) {
      store.setDockingSpeed(speed);
      expect(store.getState().dockingSpeed).toBe(speed);
    }
    store.setDockingSpeed(2);
    store.playDocking();
    store.update(3);
    expect(store.getState().dockingU).toBeCloseTo(0.5, 15);

    store.setDockingU(0);
    store.setDockingSpeed(0.25);
    store.update(12);
    expect(store.getState().dockingU).toBeCloseTo(0.25, 15);
  });

  it("ignores non-preset speeds and invalid dt", () => {
    const store = createAppStore({ dockingU: 0.2, dockingPlaying: true });
    const before = store.getState();
    expect(store.dispatch({ type: "setDockingSpeed", speed: 3 as ClockSpeed })).toBe(before);
    expect(store.update(Number.NaN)).toBe(before);
    expect(store.update(-1)).toBe(before);
    expect(store.update(0)).toBe(before);
    expect(store.getState().dockingU).toBe(0.2);
    expect(store.getState().dockingPlaying).toBe(true);
  });
});

describe("lytic teaching timeline", () => {
  it("starts hidden at u = 0 and can be toggled on and off", () => {
    const store = createAppStore();
    expect(store.getState().lyticMode).toBe(false);
    expect(store.getState().lyticU).toBe(0);
    expect(store.getState().lyticPlaying).toBe(false);
    store.setLyticMode(true);
    expect(store.getState().lyticMode).toBe(true);
    store.toggleLytic();
    expect(store.getState().lyticPlaying).toBe(true);
    store.setLyticMode(false);
    expect(store.getState().lyticMode).toBe(false);
    // Turning the teaching cell off does not stop the timeline clock.
    expect(store.getState().lyticPlaying).toBe(true);
  });

  it("setLyticU clamps and update advances while playing", () => {
    const store = createAppStore();
    store.setLyticU(0.25);
    expect(store.getState().lyticU).toBe(0.25);
    store.setLyticU(5);
    expect(store.getState().lyticU).toBe(1);
    store.setLyticU(-5);
    expect(store.getState().lyticU).toBe(0);

    store.playLytic();
    store.update(3);
    expect(store.getState().lyticU).toBeCloseTo(0.25, 15);
    store.update(1000);
    expect(store.getState().lyticU).toBe(1);
    expect(store.getState().lyticPlaying).toBe(false);
  });

  it("toggleLytic at u = 1 restarts from 0", () => {
    const store = createAppStore();
    store.setLyticU(1);
    store.toggleLytic();
    expect(store.getState().lyticU).toBe(0);
    expect(store.getState().lyticPlaying).toBe(true);
  });

  it("stepLytic / resetLytic / setLyticSpeed behave like the docking controls", () => {
    const store = createAppStore();
    store.playLytic();
    store.stepLytic();
    expect(store.getState().lyticU).toBeCloseTo(DEFAULT_FRAME_STEP, 15);
    expect(store.getState().lyticPlaying).toBe(false);
    store.stepLytic(-1);
    expect(store.getState().lyticU).toBe(0);

    store.setLyticU(0.5);
    store.resetLytic();
    expect(store.getState().lyticU).toBe(0);
    expect(store.getState().lyticPlaying).toBe(false);

    store.setLyticSpeed(0.5);
    expect(store.getState().lyticSpeed).toBe(0.5);
    store.playLytic();
    store.update(6);
    expect(store.getState().lyticU).toBeCloseTo(0.25, 15);

    store.pauseLytic();
    expect(store.getState().lyticPlaying).toBe(false);
  });

  it("advances docking and lytic timelines independently in the same tick", () => {
    const store = createAppStore();
    store.playDocking();
    store.playLytic();
    store.setDockingSpeed(2);
    store.setLyticSpeed(1);
    store.update(3);
    expect(store.getState().dockingU).toBeCloseTo(0.5, 15);
    expect(store.getState().lyticU).toBeCloseTo(0.25, 15);
  });
});

describe("scientific controls", () => {
  it("setCompatible and setResistance drive the docking selector", () => {
    const store = createAppStore();
    store.setDockingU(1);
    expect(selectDockingState(store.getState()).phase).toBe("genome_delivery");

    store.setCompatible(false);
    expect(store.getState().compatible).toBe(false);
    const nonCompatible = selectDockingState(store.getState());
    expect(nonCompatible.phase).toBe("non_compatible_no_adsorption");
    expect(nonCompatible.sGenome).toBe(0);
    expect(nonCompatible.productiveDocking).toBe(false);

    store.setCompatible(true);
    store.setResistance(true);
    expect(store.getState().resistance).toBe(true);
    const resistant = selectDockingState(store.getState());
    expect(resistant.phase).toBe("resistance_docking_blocked");
    expect(resistant.sTetherPartial).toBeCloseTo(0.3, 12);
    expect(resistant.sGenome).toBe(0);

    store.setResistance(false);
    expect(selectDockingState(store.getState()).phase).toBe("genome_delivery");
  });

  it("setBiofilmDensity clamps, normalises NaN and gates docking access", () => {
    const store = createAppStore();
    store.setBiofilmDensity(0.95);
    expect(store.getState().biofilmDensity).toBe(0.95);
    store.setDockingU(1);
    expect(selectDockingState(store.getState()).productiveDocking).toBe(false);

    store.setBiofilmDensity(-1);
    expect(store.getState().biofilmDensity).toBe(0);
    store.setBiofilmDensity(2);
    expect(store.getState().biofilmDensity).toBe(1);
    expect(selectDockingState(store.getState()).productiveDocking).toBe(false);

    store.setBiofilmDensity(Number.NaN);
    expect(store.getState().biofilmDensity).toBe(0);

    store.setBiofilmDensity(0.35);
    expect(selectDockingState(store.getState()).productiveDocking).toBe(true);
  });

  it("selectors agree with the pure compute functions", () => {
    const store = createAppStore({
      dockingU: 0.63,
      compatible: false,
      resistance: true,
      biofilmDensity: 0.8,
      lyticU: 0.42,
      lyticMode: true,
    });
    const state = store.getState();
    expect(selectDockingState(state)).toEqual(
      computeDockingState(state.dockingU, state.compatible, state.biofilmDensity, state.resistance),
    );
    expect(store.getDockingState()).toEqual(selectDockingState(state));
    expect(selectLyticState(state)).toEqual(
      computeLyticState({ u: state.lyticU, lyticMode: state.lyticMode }),
    );
    expect(store.getLyticState()).toEqual(selectLyticState(state));
    expect(store.getLyticState().lyticMode).toBe(true);
  });
});

describe("display and clinical-evidence state", () => {
  it("setShowLabels / setComparisonMode / setQuality update display state", () => {
    const store = createAppStore();
    store.setShowLabels(false);
    expect(store.getState().showLabels).toBe(false);
    store.setShowLabels(true);
    expect(store.getState().showLabels).toBe(true);

    store.setComparisonMode(true);
    expect(store.getState().comparisonMode).toBe(true);
    store.setComparisonMode(false);
    expect(store.getState().comparisonMode).toBe(false);

    store.setQuality("draft");
    expect(store.getState().quality).toBe("draft");
    store.setQuality("hero");
    expect(store.getState().quality).toBe("hero");

    const hero = store.getState();
    store.setQuality("hero");
    expect(store.getState()).toBe(hero);
  });

  it("setEvidence opens the clinical panel and setEvidence(null) closes it", () => {
    const store = createAppStore();
    expect(store.getState().clinicalPanelOpen).toBe(false);
    expect(store.getState().activeEvidence).toBeNull();

    store.setEvidence("bx004a");
    expect(store.getState().activeEvidence).toBe("bx004a");
    expect(store.getState().clinicalPanelOpen).toBe(true);

    store.setEvidence("chan2025");
    expect(store.getState().activeEvidence).toBe("chan2025");
    expect(store.getState().clinicalPanelOpen).toBe(true);

    store.setEvidence(null);
    expect(store.getState().activeEvidence).toBeNull();
    expect(store.getState().clinicalPanelOpen).toBe(false);

    store.setEvidence("guideline");
    store.setEvidence("");
    expect(store.getState().activeEvidence).toBeNull();
    expect(store.getState().clinicalPanelOpen).toBe(false);
  });

  it("setClinicalPanelOpen toggles the panel without discarding the active evidence", () => {
    const store = createAppStore();
    store.setEvidence("pkpd");
    store.setClinicalPanelOpen(false);
    expect(store.getState().clinicalPanelOpen).toBe(false);
    expect(store.getState().activeEvidence).toBe("pkpd");
    store.setClinicalPanelOpen(true);
    expect(store.getState().clinicalPanelOpen).toBe(true);
    expect(store.getState().activeEvidence).toBe("pkpd");

    const open = store.getState();
    store.setClinicalPanelOpen(true);
    expect(store.getState()).toBe(open);
  });
});

describe("determinism", () => {
  it("two stores fed the same action sequence end in identical states", () => {
    const run = (): AppState => {
      const store = createAppStore();
      store.setCamera("receptor_docking");
      store.setDockingSpeed(2);
      store.playDocking();
      for (let i = 0; i < 120; i++) store.update(1 / 60);
      store.pauseDocking();
      store.stepDocking(2);
      store.setLyticMode(true);
      store.playLytic();
      for (let i = 0; i < 30; i++) store.update(1 / 60);
      store.setCompatible(false);
      store.setResistance(true);
      store.setBiofilmDensity(0.62);
      store.setShowLabels(false);
      store.setComparisonMode(true);
      store.setQuality("hero");
      store.setEvidence("chan2025");
      return store.getState();
    };
    expect(run()).toEqual(run());
  });

  it("fixed-step updates match the closed-form progress", () => {
    const store = createAppStore();
    store.setDockingSpeed(1.5 as ClockSpeed);
    store.playDocking();
    for (let i = 0; i < 48; i++) store.update(1 / 48);
    expect(store.getState().dockingU).toBeCloseTo(1 / 12, 12);
    expect(store.getState().dockingPlaying).toBe(true);
  });
});
