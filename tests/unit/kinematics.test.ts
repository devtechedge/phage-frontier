import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import {
  BACTERIUM_HALF_LENGTH,
  DOCKING_DEFAULT_BIOFILM_DENSITY,
  DOCKING_PHASES,
  DOCKING_RECEPTOR_FACTORS,
  DOCKING_STAGES,
  KINEMATICS_CONSTANTS,
  biofilmAccessibility,
  clamp01,
  computeDockingState,
  coreEjectOffsetLocal,
  fibreControlPointsLocal,
  fibreTipsLocal,
  getDockingPhase,
  getDockingStage,
  lerp,
  receptorFactor,
  smoothstep,
  surfacePointAndNormal,
  type DockingPhase,
  type DockingState,
  type Vec3,
} from "../../src/sim/index";

// ---------------------------------------------------------------------------
// Golden fixture types
// ---------------------------------------------------------------------------

interface GoldenInput {
  u: number;
  compatible: boolean;
  biofilmDensity: number;
  resistance: boolean;
}

interface GoldenState {
  u: number;
  compatible: boolean;
  resistance: boolean;
  biofilmDensity: number;
  contactLevel: number;
  gPilus: number;
  gDock: number;
  sSearch: number;
  sBind: number;
  sDock: number;
  sTetherPartial: number;
  sApproach: number;
  sChannel: number;
  sGenome: number;
  driftAway: number;
  originLocal: Vec3;
  rotEulerLocal: Vec3;
  tailDirLocal: Vec3;
  stageIndex: number;
  phase: DockingPhase;
  stageLabel: string;
  productiveDocking: boolean;
  fibreTips: Vec3[];
}

interface GoldenCase {
  input: GoldenInput;
  state: GoldenState;
}

const goldenPath = fileURLToPath(new URL("../docking_golden.json", import.meta.url));
const golden = JSON.parse(readFileSync(goldenPath, "utf8")) as GoldenCase[];

const constantsPath = fileURLToPath(
  new URL("../../blender/data/kinematics_constants.json", import.meta.url),
);
const rawConstants = JSON.parse(readFileSync(constantsPath, "utf8")) as Record<
  string,
  number | number[]
>;

const PARITY_TOLERANCE = 1e-9;

const SCALAR_FIELDS = [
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
] as const;

const VECTOR_FIELDS = ["originLocal", "rotEulerLocal", "tailDirLocal"] as const;

function expectClose(actual: number, expected: number, label: string, tolerance = PARITY_TOLERANCE): void {
  expect(Math.abs(actual - expected), `${label}: |${actual} - ${expected}|`).toBeLessThanOrEqual(
    tolerance,
  );
}

function expectVecClose(actual: Vec3, expected: Vec3, label: string, tolerance = PARITY_TOLERANCE): void {
  expect(actual).toHaveLength(3);
  for (let i = 0; i < 3; i++) {
    expectClose(actual[i], expected[i], `${label}[${i}]`, tolerance);
  }
}

// ---------------------------------------------------------------------------
// Golden parity: all 56 entries
// ---------------------------------------------------------------------------

describe("docking kinematics parity with tests/docking_golden.json", () => {
  it("golden fixture covers 56 cases across the full 2x2x2x7 parameter grid", () => {
    expect(golden).toHaveLength(56);
    const us = Array.from(new Set(golden.map((g) => g.input.u))).sort((a, b) => a - b);
    const densities = Array.from(new Set(golden.map((g) => g.input.biofilmDensity))).sort(
      (a, b) => a - b,
    );
    expect(us).toEqual([0.0, 0.1, 0.25, 0.5, 0.65, 0.8, 1.0]);
    expect(densities).toEqual([0.35, 0.95]);
    expect(new Set(golden.map((g) => g.input.compatible))).toEqual(new Set([true, false]));
    expect(new Set(golden.map((g) => g.input.resistance))).toEqual(new Set([false, true]));
  });

  for (const [index, goldenCase] of golden.entries()) {
    const { input, state: expected } = goldenCase;
    const title = `case ${index}: u=${input.u} compatible=${input.compatible} resistance=${input.resistance} biofilmDensity=${input.biofilmDensity}`;

    it(title, () => {
      const actual = computeDockingState(
        input.u,
        input.compatible,
        input.biofilmDensity,
        input.resistance,
      );

      // Exact fields.
      expect(actual.u).toBe(expected.u);
      expect(actual.compatible).toBe(expected.compatible);
      expect(actual.resistance).toBe(expected.resistance);
      expect(actual.biofilmDensity).toBe(expected.biofilmDensity);
      expect(actual.stageIndex).toBe(expected.stageIndex);
      expect(actual.phase).toBe(expected.phase);
      expect(actual.stageLabel).toBe(expected.stageLabel);
      expect(actual.productiveDocking).toBe(expected.productiveDocking);

      // Float fields to 1e-9.
      for (const field of SCALAR_FIELDS) {
        expectClose(actual[field], expected[field], `${title}.${field}`);
      }
      for (const field of VECTOR_FIELDS) {
        expectVecClose(actual[field], expected[field], `${title}.${field}`);
      }

      // Fibre tips are part of the golden record too.
      const tips = fibreTipsLocal(actual);
      expect(tips).toHaveLength(6);
      for (let fibre = 0; fibre < 6; fibre++) {
        expectVecClose(tips[fibre], expected.fibreTips[fibre], `${title}.fibreTips[${fibre}]`);
      }
    });
  }

  it("options-object form returns the same result as positional arguments for all 56 cases", () => {
    for (const goldenCase of golden) {
      const { input } = goldenCase;
      const positional = computeDockingState(
        input.u,
        input.compatible,
        input.biofilmDensity,
        input.resistance,
      );
      const objectForm = computeDockingState({
        u: input.u,
        compatible: input.compatible,
        biofilmDensity: input.biofilmDensity,
        resistance: input.resistance,
      });
      expect(objectForm).toEqual(positional);
    }
  });

  it("golden stage labels all resolve through DOCKING_PHASES", () => {
    for (const goldenCase of golden) {
      const info = DOCKING_PHASES[goldenCase.state.phase];
      expect(info, `phase ${goldenCase.state.phase}`).toBeDefined();
      expect(info.label).toBe(goldenCase.state.stageLabel);
    }
  });
});

// ---------------------------------------------------------------------------
// Headline cases at u = 1
// ---------------------------------------------------------------------------

describe("headline outcomes at u = 1 (biofilmDensity 0.35)", () => {
  it("compatible isolate docks and delivers its genome", () => {
    const s = computeDockingState(1.0, true, 0.35, false);
    expect(s.phase).toBe("genome_delivery");
    expect(s.stageLabel).toBe("Genome delivery through core channel");
    expect(s.stageIndex).toBe(4);
    expect(s.productiveDocking).toBe(true);

    expectClose(s.contactLevel, 0.9135695764909249, "contactLevel");
    expectClose(s.gPilus, 1, "gPilus");
    expectClose(s.gDock, 1, "gDock");
    expectClose(s.sSearch, 1, "sSearch");
    expectClose(s.sBind, 1, "sBind");
    expectClose(s.sDock, 1, "sDock");
    expectClose(s.sTetherPartial, 0, "sTetherPartial");
    expectClose(s.sApproach, 1, "sApproach");
    expectClose(s.sChannel, 1, "sChannel");
    expectClose(s.sGenome, 1, "sGenome");
    expectClose(s.driftAway, 0, "driftAway");

    expectVecClose(s.originLocal, KINEMATICS_CONSTANTS.pOriginDock, "originLocal");
    expectVecClose(s.rotEulerLocal, KINEMATICS_CONSTANTS.rotDockEuler, "rotEulerLocal");
    expectVecClose(s.tailDirLocal, KINEMATICS_CONSTANTS.dTailDock, "tailDirLocal");
  });

  it("non-compatible isolate drifts and delivers no genome", () => {
    const s = computeDockingState(1.0, false, 0.35, false);
    expect(s.phase).toBe("non_compatible_no_adsorption");
    expect(s.stageLabel).toBe("Non-compatible isolate: no productive adsorption");
    expect(s.productiveDocking).toBe(false);
    // stageIndex is purely a function of u, so it still reaches 4; phase overrides the narrative.
    expect(s.stageIndex).toBe(4);

    expect(s.contactLevel).toBeLessThan(0.15);
    expect(s.gPilus).toBeLessThan(0.02);
    expect(s.gDock).toBe(0);
    expect(s.sDock).toBe(0);
    expect(s.sChannel).toBe(0);
    expect(s.sGenome).toBe(0);
    expect(s.driftAway).toBeGreaterThan(0.98);
    expect(s.sApproach).toBeLessThan(0.01);
    expect(s.productiveDocking).toBe(false);
  });

  it("receptor reduction leaves the virion tethered with polar docking blocked and no genome", () => {
    const s = computeDockingState(1.0, true, 0.35, true);
    expect(s.phase).toBe("resistance_docking_blocked");
    expect(s.stageLabel).toBe("Receptor reduction: tethered, polar docking blocked");
    expect(s.productiveDocking).toBe(false);

    expectClose(s.contactLevel, 0.6554812926341901, "contactLevel");
    expectClose(s.gPilus, 1, "gPilus");
    expectClose(s.gDock, 0, "gDock");
    expectClose(s.sTetherPartial, 0.3, "sTetherPartial");
    expectClose(s.sApproach, 0.3, "sApproach");
    expectClose(s.sDock, 0, "sDock");
    expectClose(s.sChannel, 0, "sChannel");
    expectClose(s.sGenome, 0, "sGenome");
    expectClose(s.driftAway, 0, "driftAway");
  });

  it("non-compatible takes precedence over the resistance label when both are set", () => {
    const s = computeDockingState(1.0, false, 0.35, true);
    expect(s.phase).toBe("non_compatible_no_adsorption");
    expect(s.sGenome).toBe(0);
    expect(s.productiveDocking).toBe(false);
  });

  it("productiveDocking flips on near u = 0.74 for a compatible isolate", () => {
    const before = computeDockingState(0.7);
    const after = computeDockingState(0.75);
    expect(before.productiveDocking).toBe(false);
    expect(after.productiveDocking).toBe(true);
    expect(after.gDock).toBeGreaterThan(0.95);
    expect(after.sDock).toBeGreaterThan(0.98);
    expect(before.sGenome).toBe(0);
    expect(after.sGenome).toBeGreaterThan(0);
  });
});

// ---------------------------------------------------------------------------
// Stages and phases (UI metadata)
// ---------------------------------------------------------------------------

describe("DOCKING_STAGES / DOCKING_PHASES", () => {
  it("exposes five stageIndex beats in order, contiguous over 0..1", () => {
    expect(DOCKING_STAGES).toHaveLength(5);
    expect(DOCKING_STAGES.map((stage) => stage.index)).toEqual([0, 1, 2, 3, 4]);
    expect(DOCKING_STAGES.map((stage) => stage.label)).toEqual([
      "Fibre search and type IV pilus binding",
      "Type IV pilus binding",
      "Polar surface docking",
      "Core channel formation",
      "Genome delivery",
    ]);
    expect(DOCKING_STAGES[0].fromU).toBe(0);
    expect(DOCKING_STAGES[DOCKING_STAGES.length - 1].toU).toBe(1);
    for (let i = 0; i < DOCKING_STAGES.length; i++) {
      expect(DOCKING_STAGES[i].toU).toBeGreaterThan(DOCKING_STAGES[i].fromU);
      expect(DOCKING_STAGES[i].phase in DOCKING_PHASES).toBe(true);
      if (i > 0) expect(DOCKING_STAGES[i].fromU).toBe(DOCKING_STAGES[i - 1].toU);
    }
  });

  it("every phase has the exact Python stage label and a productive flag", () => {
    expect(Object.keys(DOCKING_PHASES).sort()).toEqual(
      [
        "core_channel_formation",
        "fibre_search_and_pilus_binding",
        "genome_delivery",
        "non_compatible_no_adsorption",
        "polar_surface_docking",
        "resistance_docking_blocked",
      ].sort(),
    );
    expect(DOCKING_PHASES.fibre_search_and_pilus_binding.label).toBe(
      "Fibre search and type IV pilus binding",
    );
    expect(DOCKING_PHASES.polar_surface_docking.label).toBe(
      "Docking near polar pilus-polymerisation site",
    );
    expect(DOCKING_PHASES.core_channel_formation.label).toBe("Ejected core forms envelope channel");
    expect(DOCKING_PHASES.genome_delivery.label).toBe("Genome delivery through core channel");
    expect(DOCKING_PHASES.non_compatible_no_adsorption.label).toBe(
      "Non-compatible isolate: no productive adsorption",
    );
    expect(DOCKING_PHASES.resistance_docking_blocked.label).toBe(
      "Receptor reduction: tethered, polar docking blocked",
    );
    expect(DOCKING_PHASES.fibre_search_and_pilus_binding.productive).toBe(true);
    expect(DOCKING_PHASES.polar_surface_docking.productive).toBe(true);
    expect(DOCKING_PHASES.core_channel_formation.productive).toBe(true);
    expect(DOCKING_PHASES.genome_delivery.productive).toBe(true);
    expect(DOCKING_PHASES.non_compatible_no_adsorption.productive).toBe(false);
    expect(DOCKING_PHASES.resistance_docking_blocked.productive).toBe(false);
  });

  it("carries the faithful biological wording and caveats for each phase", () => {
    const fibre = DOCKING_PHASES.fibre_search_and_pilus_binding;
    expect(fibre.description).toMatch(/type IV pili/i);
    expect(fibre.description).toMatch(/reversible/i);
    expect(fibre.description).toMatch(/gp39, gp40, gp41/);
    expect(fibre.caveat).toMatch(/conceptual reconstruction/i);

    const polar = DOCKING_PHASES.polar_surface_docking;
    expect(polar.description).toMatch(/outer membrane/i);
    expect(polar.description).toMatch(/pilus polymerisation sites/i);
    expect(polar.description).toMatch(/poles/i);
    expect(polar.description).toMatch(/non-contractile tail/i);

    const channel = DOCKING_PHASES.core_channel_formation;
    expect(channel.description).toMatch(/gp35, gp36 and gp37/);
    expect(channel.description).toMatch(/channel/i);
    expect(channel.caveat).toMatch(/not by a contractile sheath or drill/i);

    const genome = DOCKING_PHASES.genome_delivery;
    expect(genome.description).toMatch(/43,548 bp/);
    expect(genome.description).toMatch(/bacterial cytoplasm/i);
    expect(genome.caveat).toMatch(/never in a human host cell/i);

    const incompatible = DOCKING_PHASES.non_compatible_no_adsorption;
    expect(incompatible.description).toMatch(/receptor presentation for LUZ19 is altered or absent/i);
    expect(incompatible.caveat).toMatch(/One phage does not infect every strain of P\. aeruginosa/i);

    const resistance = DOCKING_PHASES.resistance_docking_blocked;
    expect(resistance.description).toMatch(/type IV pilus receptor availability/i);
    expect(resistance.caveat).toMatch(
      /Phage resistance does NOT universally make bacteria weaker or more sensitive to antibiotics\./,
    );
  });

  it("getDockingStage / getDockingPhase clamp and resolve safely", () => {
    expect(getDockingStage(0)).toBe(DOCKING_STAGES[0]);
    expect(getDockingStage(2)).toBe(DOCKING_STAGES[2]);
    expect(getDockingStage(4)).toBe(DOCKING_STAGES[4]);
    expect(getDockingStage(-3)).toBe(DOCKING_STAGES[0]);
    expect(getDockingStage(99)).toBe(DOCKING_STAGES[4]);
    expect(getDockingStage(Number.NaN)).toBe(DOCKING_STAGES[0]);
    expect(getDockingPhase("genome_delivery")).toBe(DOCKING_PHASES.genome_delivery);
    expect(getDockingPhase("unknown" as DockingPhase)).toBe(
      DOCKING_PHASES.non_compatible_no_adsorption,
    );
  });

  it("stageIndex follows the Python thresholds 0.14 / 0.28 / 0.52 / 0.74", () => {
    expect(computeDockingState(0.0).stageIndex).toBe(0);
    expect(computeDockingState(0.13).stageIndex).toBe(0);
    expect(computeDockingState(0.14).stageIndex).toBe(1);
    expect(computeDockingState(0.27).stageIndex).toBe(1);
    expect(computeDockingState(0.28).stageIndex).toBe(2);
    expect(computeDockingState(0.51).stageIndex).toBe(2);
    expect(computeDockingState(0.52).stageIndex).toBe(3);
    expect(computeDockingState(0.73).stageIndex).toBe(3);
    expect(computeDockingState(0.74).stageIndex).toBe(4);
    expect(computeDockingState(1.0).stageIndex).toBe(4);
  });

  it("phase boundaries match the Python implementation (0.26 / 0.52 / 0.74)", () => {
    expect(computeDockingState(0.25).phase).toBe("fibre_search_and_pilus_binding");
    expect(computeDockingState(0.26).phase).toBe("polar_surface_docking");
    expect(computeDockingState(0.51).phase).toBe("polar_surface_docking");
    expect(computeDockingState(0.52).phase).toBe("core_channel_formation");
    expect(computeDockingState(0.73).phase).toBe("core_channel_formation");
    expect(computeDockingState(0.74).phase).toBe("genome_delivery");
  });
});

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

describe("KINEMATICS_CONSTANTS", () => {
  it("matches blender/data/kinematics_constants.json key-for-key and value-for-value", () => {
    expect(Object.keys(KINEMATICS_CONSTANTS).sort()).toEqual(Object.keys(rawConstants).sort());
    for (const [key, expected] of Object.entries(rawConstants)) {
      const actual = (KINEMATICS_CONSTANTS as unknown as Record<string, number | number[]>)[key];
      if (Array.isArray(expected)) {
        expect(Array.isArray(actual), `${key} should be an array`).toBe(true);
        const actualVec = actual as number[];
        expect(actualVec, key).toHaveLength(expected.length);
        for (let i = 0; i < expected.length; i++) {
          expectClose(actualVec[i], expected[i], `${key}[${i}]`, 1e-12);
        }
      } else {
        expectClose(actual as number, expected, key, 1e-12);
      }
    }
  });

  it("exposes the shared constants and is frozen", () => {
    expect(KINEMATICS_CONSTANTS.bacteriumCenterZ).toBe(-32.5);
    expect(KINEMATICS_CONSTANTS.bacteriumRadius).toBe(32.5);
    expect(KINEMATICS_CONSTANTS.nozzleTipLocalZUnits).toBe(4.9484);
    expect(KINEMATICS_CONSTANTS.langmuirK).toBe(14.0);
    expect(KINEMATICS_CONSTANTS.nonCompatibleReceptorFactor).toBe(0.015);
    expect(KINEMATICS_CONSTANTS.resistanceReceptorFactor).toBe(0.18);
    expect(KINEMATICS_CONSTANTS.defaultBiofilmDensity).toBe(0.35);
    expect(DOCKING_DEFAULT_BIOFILM_DENSITY).toBe(0.35);
    expect(Object.isFrozen(KINEMATICS_CONSTANTS)).toBe(true);
    expect(Object.isFrozen(KINEMATICS_CONSTANTS.pOriginDock)).toBe(true);
    expect(BACTERIUM_HALF_LENGTH).toBe(110.0);
  });

  it("receptor factors multiply compatibility and resistance", () => {
    expect(receptorFactor(true, false)).toBe(1.0);
    expect(receptorFactor(false, false)).toBe(0.015);
    expect(receptorFactor(true, true)).toBe(0.18);
    expect(receptorFactor(false, true)).toBeCloseTo(0.0027, 15);
    expect(DOCKING_RECEPTOR_FACTORS).toEqual({
      compatible: 1.0,
      nonCompatible: 0.015,
      resistance: 0.18,
    });
  });
});

// ---------------------------------------------------------------------------
// Biofilm accessibility monotonicity
// ---------------------------------------------------------------------------

describe("biofilm accessibility", () => {
  it("follows max(0.15, 1 - 0.70 * density) with clamped input", () => {
    expect(biofilmAccessibility(0)).toBeCloseTo(1.0, 12);
    expect(biofilmAccessibility(0.35)).toBeCloseTo(0.755, 12);
    expect(biofilmAccessibility(0.5)).toBeCloseTo(0.65, 12);
    expect(biofilmAccessibility(1)).toBeCloseTo(0.3, 12);
    expect(biofilmAccessibility(-1)).toBeCloseTo(1.0, 12);
    expect(biofilmAccessibility(2)).toBeCloseTo(0.3, 12);
    expect(biofilmAccessibility(Number.NaN)).toBeCloseTo(1.0, 12);
  });

  it("higher matrix density never increases contact, binding, docking, channel or genome gates", () => {
    const densities = Array.from({ length: 101 }, (_, i) => i / 100);
    for (const u of [0.1, 0.25, 0.5, 0.75, 1.0]) {
      for (const compatible of [true, false]) {
        for (const resistance of [false, true]) {
          let previous: DockingState | null = null;
          for (const density of densities) {
            const state = computeDockingState(u, compatible, density, resistance);
            if (previous) {
              const label = `u=${u} compatible=${compatible} resistance=${resistance} density=${density}`;
              expect(state.contactLevel, `${label} contactLevel`).toBeLessThanOrEqual(
                previous.contactLevel + 1e-12,
              );
              expect(state.gPilus, `${label} gPilus`).toBeLessThanOrEqual(previous.gPilus + 1e-12);
              expect(state.gDock, `${label} gDock`).toBeLessThanOrEqual(previous.gDock + 1e-12);
              expect(state.sBind, `${label} sBind`).toBeLessThanOrEqual(previous.sBind + 1e-12);
              expect(state.sDock, `${label} sDock`).toBeLessThanOrEqual(previous.sDock + 1e-12);
              expect(state.sChannel, `${label} sChannel`).toBeLessThanOrEqual(
                previous.sChannel + 1e-12,
              );
              expect(state.sGenome, `${label} sGenome`).toBeLessThanOrEqual(
                previous.sGenome + 1e-12,
              );
              expect(state.driftAway, `${label} driftAway`).toBeGreaterThanOrEqual(
                previous.driftAway - 1e-12,
              );
            }
            previous = state;
          }
        }
      }
    }
  });

  it("a dense matrix can prevent productive docking even for a compatible isolate", () => {
    const open = computeDockingState(1.0, true, 0.35, false);
    const dense = computeDockingState(1.0, true, 0.95, false);
    expect(open.productiveDocking).toBe(true);
    expect(open.sGenome).toBeCloseTo(1, 12);
    expect(dense.productiveDocking).toBe(false);
    expect(dense.gDock).toBeGreaterThan(0.5);
    expect(dense.gDock).toBeLessThan(0.8);
    expect(dense.sGenome).toBeLessThan(0.7);
    // Partial fibre tethering increases as docking fails under the dense matrix.
    expect(open.sTetherPartial).toBe(0);
    expect(dense.sTetherPartial).toBeGreaterThan(0.1);
    expect(dense.sApproach).toBeCloseTo(
      Math.max(dense.sDock, dense.sTetherPartial),
      15,
    );
  });
});

// ---------------------------------------------------------------------------
// Clamp edge cases and scalar helpers
// ---------------------------------------------------------------------------

describe("clamp01, smoothstep and lerp", () => {
  it("clamp01 clamps out-of-range and non-finite values", () => {
    expect(clamp01(-1)).toBe(0);
    expect(clamp01(-0.0001)).toBe(0);
    expect(clamp01(0)).toBe(0);
    expect(clamp01(0.42)).toBe(0.42);
    expect(clamp01(1)).toBe(1);
    expect(clamp01(1.0001)).toBe(1);
    expect(clamp01(2)).toBe(1);
    expect(clamp01(Number.NaN)).toBe(0);
    expect(clamp01(Number.POSITIVE_INFINITY)).toBe(1);
    expect(clamp01(Number.NEGATIVE_INFINITY)).toBe(0);
  });

  it("smoothstep is clamped, symmetric and hits 0 / 0.5 / 1", () => {
    expect(smoothstep(0, 1, -1)).toBe(0);
    expect(smoothstep(0, 1, 0)).toBe(0);
    expect(smoothstep(0, 1, 0.5)).toBe(0.5);
    expect(smoothstep(0, 1, 1)).toBe(1);
    expect(smoothstep(0, 1, 2)).toBe(1);
    for (let i = 0; i <= 10; i++) {
      const x = i / 10;
      expect(smoothstep(0.2, 0.8, x) + smoothstep(0.2, 0.8, 1 - x)).toBeCloseTo(1, 12);
    }
  });

  it("lerp interpolates and extrapolates linearly", () => {
    expect(lerp(2, 10, 0.25)).toBe(4);
    expect(lerp(-1, 1, 0.5)).toBe(0);
    expect(lerp(5, 5, 0.7)).toBe(5);
  });

  it("computeDockingState clamps u and biofilmDensity inputs", () => {
    expect(computeDockingState(-1)).toEqual(computeDockingState(0));
    expect(computeDockingState(2)).toEqual(computeDockingState(1));
    expect(computeDockingState(Number.NaN)).toEqual(computeDockingState(0));
    expect(computeDockingState(0.5, true, -2, false)).toEqual(
      computeDockingState(0.5, true, 0, false),
    );
    expect(computeDockingState(0.5, true, 2, false)).toEqual(
      computeDockingState(0.5, true, 1, false),
    );
    expect(computeDockingState(-1).u).toBe(0);
    expect(computeDockingState(2).u).toBe(1);
    expect(computeDockingState(0.5, true, -2, false).biofilmDensity).toBe(0);
    expect(computeDockingState(0.5, true, 2, false).biofilmDensity).toBe(1);
  });

  it("is deterministic and pure across repeated calls", () => {
    const a = computeDockingState(0.42, false, 0.6, true);
    const b = computeDockingState(0.42, false, 0.6, true);
    expect(a).toEqual(b);
    expect(a).not.toBe(b);
    const copy = computeDockingState(a.u, a.compatible, a.biofilmDensity, a.resistance);
    expect(copy).toEqual(a);
  });
});

// ---------------------------------------------------------------------------
// Surface geometry, fibres and core ejection
// ---------------------------------------------------------------------------

describe("surfacePointAndNormal", () => {
  it("returns the surface point and normal at the dock contact x/y (-70, -4)", () => {
    const [point, normal] = surfacePointAndNormal(-70, -4);
    // The authored dockContact z is the nominal -0.248; the capsule surface at (-70, -4) is computed.
    expect(point[0]).toBe(-70);
    expect(point[1]).toBe(-4);
    expectClose(
      point[2],
      KINEMATICS_CONSTANTS.bacteriumCenterZ +
        Math.sqrt(KINEMATICS_CONSTANTS.bacteriumRadius * KINEMATICS_CONSTANTS.bacteriumRadius - 16),
      "dock point z",
      1e-12,
    );
    expect(point[2]).toBeCloseTo(-0.24709315425972278, 12);
    expectVecClose(normal, KINEMATICS_CONSTANTS.surfaceNormal, "surface normal", 1e-12);
    expect(Math.hypot(normal[0], normal[1], normal[2])).toBeCloseTo(1, 15);
  });

  it("handles the cylindrical body and the polar cap", () => {
    const [top, topNormal] = surfacePointAndNormal(0, 0);
    expect(top).toEqual([0, 0, 0]);
    expect(topNormal).toEqual([0, 0, 1]);

    // Cylindrical body: z = centerZ + sqrt(R^2 - y^2) and the normal lies in the YZ plane.
    const sideY = 20;
    const expectedDz = Math.sqrt(
      KINEMATICS_CONSTANTS.bacteriumRadius * KINEMATICS_CONSTANTS.bacteriumRadius -
        sideY * sideY,
    );
    const [side, sideNormal] = surfacePointAndNormal(0, sideY);
    expect(side[0]).toBe(0);
    expect(side[1]).toBe(sideY);
    expect(side[2]).toBeCloseTo(KINEMATICS_CONSTANTS.bacteriumCenterZ + expectedDz, 12);
    expect(sideNormal[0]).toBe(0);
    expect(sideNormal[1]).toBeCloseTo(sideY / Math.hypot(sideY, expectedDz), 12);
    expect(sideNormal[2]).toBeCloseTo(expectedDz / Math.hypot(sideY, expectedDz), 12);

    // Beyond the cylindrical section the capsule cap is used.
    const capX = BACTERIUM_HALF_LENGTH - KINEMATICS_CONSTANTS.bacteriumRadius + 1;
    const [capPoint, capNormal] = surfacePointAndNormal(capX, 0);
    expect(capPoint[0]).toBe(capX);
    expect(Math.hypot(capNormal[0], capNormal[1], capNormal[2])).toBeCloseTo(1, 15);
    expect(capNormal[0]).toBeGreaterThan(0);

    for (const [x, y] of [
      [-70, -4],
      [0, 0],
      [80, 0],
      [-95, 12],
      [105, -20],
    ]) {
      const [, normal] = surfacePointAndNormal(x, y);
      expect(Math.hypot(normal[0], normal[1], normal[2])).toBeCloseTo(1, 15);
    }
  });
});

describe("fibre geometry", () => {
  it("produces six fibres whose control points match the Python formula", () => {
    const state = computeDockingState(0);
    const tips = fibreTipsLocal(state);
    expect(tips).toHaveLength(6);

    for (let i = 0; i < 6; i++) {
      const points = fibreControlPointsLocal(i, state);
      expect(points).toHaveLength(4);
      const ang = i * (Math.PI / 3) + 0.26;
      const flexPhase = 0.25 * Math.sin(0 * Math.PI * 6 + i * 1.7);

      expectClose(points[0][0], 1.05 * Math.cos(ang), `base[${i}].x`, 1e-12);
      expectClose(points[0][1], 1.05 * Math.sin(ang), `base[${i}].y`, 1e-12);
      expectClose(points[0][2], 3.35, `base[${i}].z`, 1e-12);

      expectClose(points[1][0], 1.95 * Math.cos(ang), `mid1[${i}].x`, 1e-12);
      expectClose(points[1][1], 1.95 * Math.sin(ang), `mid1[${i}].y`, 1e-12);
      expectClose(points[1][2], 3.6 + 0.2 * Math.sin(flexPhase * 3), `mid1[${i}].z`, 1e-12);

      expectClose(points[2][0], 5.6 * 0.72 * Math.cos(ang), `mid2[${i}].x`, 1e-12);
      expectClose(points[2][1], 5.6 * 0.72 * Math.sin(ang), `mid2[${i}].y`, 1e-12);
      const zTipSearch = 4.8 + 0.25 * Math.sin(0 * Math.PI * 6 + i * 1.7) * 0.6;
      expectClose(
        points[2][2],
        zTipSearch - lerp(1.1, 0.9, 0),
        `mid2[${i}].z`,
        1e-12,
      );

      expectClose(points[3][0], 5.6 * Math.cos(ang), `tip[${i}].x`, 1e-12);
      expectClose(points[3][1], 5.6 * Math.sin(ang), `tip[${i}].y`, 1e-12);
      expectClose(points[3][2], zTipSearch, `tip[${i}].z`, 1e-12);
      expect(tips[i]).toEqual(points[3]);
    }
  });

  it("tips spread to the bound radius at full docking and retract on drift", () => {
    const docked = computeDockingState(1.0, true, 0.35, false);
    for (const tip of fibreTipsLocal(docked)) {
      expect(Math.hypot(tip[0], tip[1])).toBeCloseTo(8.4, 12);
      // +Z is from the capsid through the tail toward the host surface: bound tips
      // reach past the tail collar (3.35) toward the outer membrane.
      expect(tip[2]).toBeGreaterThan(3.35);
    }

    const drifted = computeDockingState(1.0, false, 0.35, false);
    expect(drifted.driftAway).toBeGreaterThan(0.98);
    for (const tip of fibreTipsLocal(drifted)) {
      expect(Math.hypot(tip[0], tip[1])).toBeLessThan(5.6);
    }
  });

  it("is deterministic for the same state", () => {
    const state = computeDockingState(0.63, true, 0.5, false);
    expect(fibreTipsLocal(state)).toEqual(fibreTipsLocal(state));
    expect(fibreControlPointsLocal(3, state)).toEqual(fibreControlPointsLocal(3, state));
  });
});

describe("coreEjectOffsetLocal", () => {
  it("maps core subunits from the nozzle exit to the inner-membrane interface", () => {
    expect(coreEjectOffsetLocal(0)).toBeCloseTo(4.35, 12);
    expect(coreEjectOffsetLocal(5)).toBeCloseTo(3.85, 12);
    expect(coreEjectOffsetLocal(10)).toBeCloseTo(4.6, 12);
    expect(coreEjectOffsetLocal(22)).toBeCloseTo(6.4, 12);
    expect(coreEjectOffsetLocal(30)).toBeCloseTo(5.6, 12);

    let previousTarget = -Infinity;
    for (let i = 0; i <= 68; i++) {
      const z = 5 + i * 0.25;
      // Convert the nm pre-injection centre to local units before adding the local-unit offset.
      const targetUnits = z / 10 + coreEjectOffsetLocal(z);
      expect(targetUnits).toBeGreaterThanOrEqual(4.35 - 1e-12);
      expect(targetUnits).toBeLessThanOrEqual(8.6 + 1e-12);
      expect(targetUnits).toBeGreaterThanOrEqual(previousTarget - 1e-12);
      previousTarget = targetUnits;
    }
  });
});
