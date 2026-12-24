import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import {
  LYTIC_DISCLAIMER,
  LYTIC_STAGES,
  computeLyticState,
  getLyticStage,
  lyticStageForU,
  type LyticStageId,
  type LyticState,
} from "../../src/sim/index";

const evidencePath = fileURLToPath(new URL("../../shared/clinical_evidence.json", import.meta.url));
const clinicalEvidence = JSON.parse(readFileSync(evidencePath, "utf8")) as {
  lyticTeachingDisclaimer: string;
};

describe("LYTIC_STAGES", () => {
  it("lists the five generic lytic-cycle stages in order", () => {
    expect(LYTIC_STAGES).toHaveLength(5);
    expect(LYTIC_STAGES.map((stage) => stage.index)).toEqual([0, 1, 2, 3, 4]);
    expect(LYTIC_STAGES.map((stage) => stage.id)).toEqual([
      "adsorption",
      "genome_entry",
      "replication_and_protein_production",
      "virion_assembly",
      "lysis_and_release",
    ]);
    expect(LYTIC_STAGES.map((stage) => stage.label)).toEqual([
      "Adsorption",
      "Genome entry",
      "Intracellular replication and protein production",
      "Virion assembly",
      "Lysis and progeny release",
    ]);
  });

  it("covers 0..1 contiguously with matching weight keys and ramp windows", () => {
    expect(LYTIC_STAGES[0].fromU).toBe(0);
    expect(LYTIC_STAGES[LYTIC_STAGES.length - 1].toU).toBe(1);
    expect(LYTIC_STAGES.map((stage) => stage.weightKey)).toEqual([
      "adsorption",
      "genomeEntry",
      "replication",
      "assembly",
      "lysis",
    ]);
    expect(LYTIC_STAGES.map((stage) => [stage.rampFromU, stage.rampToU])).toEqual([
      [0, 0.2],
      [0.18, 0.38],
      [0.36, 0.64],
      [0.62, 0.85],
      [0.84, 1],
    ]);
    for (let i = 0; i < LYTIC_STAGES.length; i++) {
      expect(LYTIC_STAGES[i].toU).toBeGreaterThan(LYTIC_STAGES[i].fromU);
      if (i > 0) expect(LYTIC_STAGES[i].fromU).toBe(LYTIC_STAGES[i - 1].toU);
    }
  });

  it("marks every stage as generic teaching, not LUZ19-specific", () => {
    for (const stage of LYTIC_STAGES) {
      expect(stage.provenance).toBe("generic_phage_biology_teaching");
      expect(stage.isLuz19Specific).toBe(false);
      expect(stage.description.length).toBeGreaterThan(40);
    }
    expect(LYTIC_STAGES[0].description).toMatch(/type IV pili/i);
    expect(LYTIC_STAGES[4].description).toMatch(/strictly lytic/i);
    expect(LYTIC_STAGES[4].description).toMatch(/holin gp44 and endolysin gp45/i);
  });

  it("does not invent timings, burst sizes or progeny counts", () => {
    for (const stage of LYTIC_STAGES) {
      const text = `${stage.label} ${stage.description}`;
      expect(text, stage.id).not.toMatch(
        /\b\d+(?:\.\d+)?\s*(?:ms|s|sec|secs|seconds?|min|mins|minutes?|h|hrs?|hours?|days?)\b/i,
      );
      expect(text, stage.id).not.toMatch(
        /\b\d[\d,]*\s*(?:progeny|virions|phages|pfu|particles)\b/i,
      );
      expect(text, stage.id).not.toMatch(/burst size/i);
    }
    const state = computeLyticState(0.5);
    expect(Object.keys(state)).not.toContain("burstSize");
    expect(Object.keys(state)).not.toContain("progenyCount");
    expect(Object.keys(state)).not.toContain("minutes");
  });
});

describe("LYTIC_DISCLAIMER", () => {
  it("is the exact disclaimer shared with shared/clinical_evidence.json", () => {
    expect(LYTIC_DISCLAIMER).toBe(clinicalEvidence.lyticTeachingDisclaimer);
  });

  it("states that this is a conceptual teaching sequence, not a time-resolved LUZ19 movie", () => {
    expect(LYTIC_DISCLAIMER).toMatch(/conceptual model/i);
    expect(LYTIC_DISCLAIMER).toMatch(/Not a time-resolved LUZ19 movie\./);
    expect(LYTIC_DISCLAIMER).toMatch(/separate schematic host bacterium/i);
    expect(LYTIC_DISCLAIMER).toMatch(/Intracellular timing and progeny numbers are illustrative/i);
  });
});

describe("computeLyticState", () => {
  it("returns zero weights and the adsorption stage at u = 0", () => {
    const state = computeLyticState(0);
    expect(state.u).toBe(0);
    expect(state.adsorption).toBe(0);
    expect(state.genomeEntry).toBe(0);
    expect(state.replication).toBe(0);
    expect(state.assembly).toBe(0);
    expect(state.lysis).toBe(0);
    expect(state.release).toBe(0);
    expect(state.stageIndex).toBe(0);
    expect(state.stageId).toBe("adsorption");
    expect(state.stageLabel).toBe("Adsorption");
    expect(state.isConceptualTeachingSequence).toBe(true);
    expect(state.disclaimer).toBe(LYTIC_DISCLAIMER);
  });

  it("returns full weights and the lysis/release stage at u = 1", () => {
    const state = computeLyticState(1);
    expect(state.u).toBe(1);
    expect(state.adsorption).toBe(1);
    expect(state.genomeEntry).toBe(1);
    expect(state.replication).toBe(1);
    expect(state.assembly).toBe(1);
    expect(state.lysis).toBe(1);
    expect(state.release).toBe(1);
    expect(state.stageIndex).toBe(4);
    expect(state.stageId).toBe("lysis_and_release");
    expect(state.stageLabel).toBe("Lysis and progeny release");
    expect(state.stageWeight).toBe(1);
  });

  it("follows the rig_controls.py smoothstep ramps (midpoints give 0.5)", () => {
    expect(computeLyticState(0.1).adsorption).toBeCloseTo(0.5, 12);
    expect(computeLyticState(0.28).genomeEntry).toBeCloseTo(0.5, 12);
    expect(computeLyticState(0.5).replication).toBeCloseTo(0.5, 12);
    expect(computeLyticState(0.735).assembly).toBeCloseTo(0.5, 12);
    expect(computeLyticState(0.92).lysis).toBeCloseTo(0.5, 12);
    expect(computeLyticState(0.92).release).toBeCloseTo(0.5, 12);
  });

  it("keeps every weight monotonic non-decreasing across a dense sweep", () => {
    let previous = computeLyticState(0);
    for (let i = 1; i <= 200; i++) {
      const state = computeLyticState(i / 200);
      for (const key of [
        "adsorption",
        "genomeEntry",
        "replication",
        "assembly",
        "lysis",
        "release",
      ] as const) {
        expect(state[key], `${key} at u=${i / 200}`).toBeGreaterThanOrEqual(previous[key] - 1e-15);
      }
      expect(state.stageIndex).toBeGreaterThanOrEqual(previous.stageIndex);
      previous = state;
    }
  });

  it("switches stageIndex at 0.20 / 0.38 / 0.64 / 0.85", () => {
    const samples: Array<[number, number, LyticStageId]> = [
      [0, 0, "adsorption"],
      [0.1999, 0, "adsorption"],
      [0.2, 1, "genome_entry"],
      [0.3799, 1, "genome_entry"],
      [0.38, 2, "replication_and_protein_production"],
      [0.6399, 2, "replication_and_protein_production"],
      [0.64, 3, "virion_assembly"],
      [0.8499, 3, "virion_assembly"],
      [0.85, 4, "lysis_and_release"],
      [1, 4, "lysis_and_release"],
    ];
    for (const [u, expectedIndex, expectedId] of samples) {
      const state = computeLyticState(u);
      expect(state.stageIndex, `u=${u}`).toBe(expectedIndex);
      expect(state.stageId, `u=${u}`).toBe(expectedId);
      expect(state.phase, `u=${u}`).toBe(expectedId);
      expect(state.stageLabel, `u=${u}`).toBe(LYTIC_STAGES[expectedIndex].label);
      expect(state.stageDescription, `u=${u}`).toBe(LYTIC_STAGES[expectedIndex].description);
    }
  });

  it("report stageWeight equal to the active stage's weight", () => {
    for (let i = 0; i <= 50; i++) {
      const state = computeLyticState(i / 50);
      const weights: Record<(typeof LYTIC_STAGES)[number]["weightKey"], number> = {
        adsorption: state.adsorption,
        genomeEntry: state.genomeEntry,
        replication: state.replication,
        assembly: state.assembly,
        lysis: state.lysis,
      };
      expect(state.stageWeight).toBe(weights[LYTIC_STAGES[state.stageIndex].weightKey]);
    }
  });

  it("mirrors lysis into release at every sampled u", () => {
    for (let i = 0; i <= 100; i++) {
      const state: LyticState = computeLyticState(i / 100);
      expect(state.release).toBe(state.lysis);
    }
  });

  it("supports the lyticMode flag in positional and object form; defaults to true", () => {
    expect(computeLyticState(0.5).lyticMode).toBe(true);
    expect(computeLyticState(0.5, false).lyticMode).toBe(false);
    expect(computeLyticState(0.5, true).lyticMode).toBe(true);
    expect(computeLyticState({ u: 0.5 }).lyticMode).toBe(true);
    expect(computeLyticState({ u: 0.5, lyticMode: false }).lyticMode).toBe(false);
    expect(computeLyticState({ u: 0.5, lyticMode: true }).lyticMode).toBe(true);
    expect(computeLyticState(0.5, false)).toEqual(computeLyticState({ u: 0.5, lyticMode: false }));
  });

  it("clamps u to [0, 1] and remains deterministic", () => {
    expect(computeLyticState(-2)).toEqual(computeLyticState(0));
    expect(computeLyticState(3)).toEqual(computeLyticState(1));
    expect(computeLyticState(Number.NaN)).toEqual(computeLyticState(0));
    expect(computeLyticState(0.37, false)).toEqual(computeLyticState(0.37, false));
    expect(computeLyticState(0.37, false)).not.toBe(computeLyticState(0.37, false));
  });
});

describe("lyticStageForU / getLyticStage", () => {
  it("maps u to 0..4 monotonically and clamps out-of-range u", () => {
    expect(lyticStageForU(-1)).toBe(0);
    expect(lyticStageForU(0)).toBe(0);
    expect(lyticStageForU(0.19)).toBe(0);
    expect(lyticStageForU(0.2)).toBe(1);
    expect(lyticStageForU(0.37)).toBe(1);
    expect(lyticStageForU(0.38)).toBe(2);
    expect(lyticStageForU(0.63)).toBe(2);
    expect(lyticStageForU(0.64)).toBe(3);
    expect(lyticStageForU(0.84)).toBe(3);
    expect(lyticStageForU(0.85)).toBe(4);
    expect(lyticStageForU(2)).toBe(4);

    let previous = -1;
    for (let i = 0; i <= 100; i++) {
      const index = lyticStageForU(i / 100);
      expect(index).toBeGreaterThanOrEqual(previous);
      previous = index;
    }
  });

  it("clamps stage lookups safely", () => {
    expect(getLyticStage(0)).toBe(LYTIC_STAGES[0]);
    expect(getLyticStage(4)).toBe(LYTIC_STAGES[4]);
    expect(getLyticStage(-2)).toBe(LYTIC_STAGES[0]);
    expect(getLyticStage(20)).toBe(LYTIC_STAGES[4]);
    expect(getLyticStage(Number.NaN)).toBe(LYTIC_STAGES[0]);
  });
});
