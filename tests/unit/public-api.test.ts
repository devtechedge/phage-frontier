import { describe, expect, it } from "vitest";
import * as sim from "../../src/sim/index";
import {
  AppStore,
  SimulationClock,
  computeDockingState,
  computeLyticState,
  createAppStore,
  createSimulationClock,
  fibreTipsLocal,
  selectDockingState,
} from "../../src/sim/index";

describe("public simulation API (src/sim/index.ts)", () => {
  it("exports the kinematics API requested for the scene/UI", () => {
    for (const name of [
      "computeDockingState",
      "fibreTipsLocal",
      "fibreControlPointsLocal",
      "coreEjectOffsetLocal",
      "KINEMATICS_CONSTANTS",
      "surfacePointAndNormal",
      "clamp01",
      "smoothstep",
      "lerp",
      "biofilmAccessibility",
      "receptorFactor",
      "DOCKING_STAGES",
      "DOCKING_PHASES",
      "getDockingStage",
      "getDockingPhase",
    ] as const) {
      expect(sim[name], name).toBeDefined();
    }
    expect(typeof sim.computeDockingState).toBe("function");
    expect(typeof sim.fibreTipsLocal).toBe("function");
    expect(typeof sim.fibreControlPointsLocal).toBe("function");
    expect(typeof sim.surfacePointAndNormal).toBe("function");
    expect(typeof sim.clamp01).toBe("function");
    expect(typeof sim.smoothstep).toBe("function");
    expect(typeof sim.lerp).toBe("function");
    expect(Array.isArray(sim.DOCKING_STAGES)).toBe(true);
  });

  it("exports the lytic teaching API", () => {
    expect(typeof sim.computeLyticState).toBe("function");
    expect(typeof sim.getLyticStage).toBe("function");
    expect(typeof sim.lyticStageForU).toBe("function");
    expect(Array.isArray(sim.LYTIC_STAGES)).toBe(true);
    expect(typeof sim.LYTIC_DISCLAIMER).toBe("string");
  });

  it("exports the deterministic clock API", () => {
    expect(typeof sim.SimulationClock).toBe("function");
    expect(typeof sim.createSimulationClock).toBe("function");
    expect(typeof sim.advanceProgress).toBe("function");
    expect(typeof sim.clampProgress).toBe("function");
    expect(Array.isArray(sim.CLOCK_SPEEDS)).toBe(true);
    expect(sim.DEFAULT_FRAME_STEP).toBe(1 / 48);
    const clock = createSimulationClock();
    expect(clock).toBeInstanceOf(SimulationClock);
    expect(clock.getState().playing).toBe(false);
  });

  it("exports the scale / camera metadata API", () => {
    for (const name of [
      "SCENE_SPEC",
      "ZONES",
      "SCALE_STOPS",
      "CAMERA_PRESETS",
      "INSPECTION_ITEMS",
      "INSPECTION_IDS",
      "getScaleStop",
      "getCameraPreset",
      "getZone",
      "getInspectionItem",
      "cameraFovDeg",
      "formatPhysicalSpanNm",
      "isCameraKey",
      "isScaleStopId",
      "isZoneId",
    ] as const) {
      expect(sim[name], name).toBeDefined();
    }
    expect(sim.SCALE_STOPS).toHaveLength(4);
    expect(sim.CAMERA_PRESETS).toHaveLength(8);
  });

  it("exports the app store API with the default factory and pure reducer", () => {
    for (const name of [
      "createAppStore",
      "AppStore",
      "createInitialAppState",
      "INITIAL_APP_STATE",
      "appReducer",
      "selectDockingState",
      "selectLyticState",
    ] as const) {
      expect(sim[name], name).toBeDefined();
    }
    const store = createAppStore();
    expect(store).toBeInstanceOf(AppStore);
    expect(typeof store.getState).toBe("function");
    expect(typeof store.subscribe).toBe("function");
    expect(typeof store.dispatch).toBe("function");
  });

  it("DockingState carries exactly the Python dict's camelCase fields", () => {
    const state = computeDockingState(0.5);
    expect(Object.keys(state).sort()).toEqual(
      [
        "u",
        "compatible",
        "resistance",
        "biofilmDensity",
        "contactLevel",
        "gPilus",
        "gDock",
        "sSearch",
        "sBind",
        "sDock",
        "sTetherPartial",
        "sApproach",
        "sChannel",
        "sGenome",
        "driftAway",
        "originLocal",
        "rotEulerLocal",
        "tailDirLocal",
        "stageIndex",
        "phase",
        "stageLabel",
        "productiveDocking",
      ].sort(),
    );
    expect(Object.keys(state)).not.toContain("fibreTips");
    expect(fibreTipsLocal(state)).toHaveLength(6);
    expect(state.originLocal).toHaveLength(3);
    expect(state.rotEulerLocal).toHaveLength(3);
    expect(state.tailDirLocal).toHaveLength(3);
  });

  it("LyticState exposes the stage weights, stage metadata and disclaimer", () => {
    const state = computeLyticState(0.5);
    expect(Object.keys(state).sort()).toEqual(
      [
        "u",
        "lyticMode",
        "adsorption",
        "genomeEntry",
        "replication",
        "assembly",
        "lysis",
        "release",
        "stageIndex",
        "stageId",
        "phase",
        "stageLabel",
        "stageDescription",
        "stageWeight",
        "disclaimer",
        "isConceptualTeachingSequence",
      ].sort(),
    );
  });

  it("store selectors and clocks compose end-to-end without a DOM", () => {
    const store = createAppStore({ lyticMode: true });
    const clock = createSimulationClock();
    clock.play();
    store.setDockingU(clock.update(3));
    store.playDocking();
    store.update(3);
    expect(store.getState().dockingU).toBeCloseTo(0.5, 15);
    expect(store.getDockingState()).toEqual(selectDockingState(store.getState()));
    expect(store.getLyticState()).toEqual(computeLyticState({ u: 0, lyticMode: true }));
    expect(typeof globalThis.window).toBe("undefined");
  });
});
