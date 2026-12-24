/**
 * Generic lytic-cycle teaching sequence.
 *
 * This is the conceptual, clearly-labelled teaching timeline for a generic
 * lytic bacteriophage on a separate schematic host bacterium. It is NOT a
 * time-resolved LUZ19 movie: no timings, burst sizes, progeny counts or
 * efficacy values are presented or implied. The per-stage weights follow the
 * smoothstep ramps baked into `blender/rig_controls.py` (`ly_ads`, `ly_entry`,
 * `ly_synth`, `ly_asm`, `ly_lysis`, `ly_rel`) so the web exhibit matches the
 * Blender timeline exactly.
 */

import { clamp01, smoothstep } from "./kinematics";

/** Exact disclaimer shared with `shared/clinical_evidence.json` (`lyticTeachingDisclaimer`). */
export const LYTIC_DISCLAIMER =
  "Generic lytic-cycle teaching sequence: conceptual model showing adsorption, genome entry, intracellular synthesis, virion assembly and lysis/release on a separate schematic host bacterium. Not a time-resolved LUZ19 movie. Intracellular timing and progeny numbers are illustrative and not presented as measured values.";

export type LyticStageId =
  | "adsorption"
  | "genome_entry"
  | "replication_and_protein_production"
  | "virion_assembly"
  | "lysis_and_release";

/** One stage of the generic lytic teaching cycle. */
export interface LyticStage {
  readonly index: number;
  readonly id: LyticStageId;
  readonly label: string;
  readonly shortLabel: string;
  /** Field on `LyticState` that carries this stage's animation weight. */
  readonly weightKey: "adsorption" | "genomeEntry" | "replication" | "assembly" | "lysis";
  /** Start of the stage's teaching-progress window (u, not time). */
  readonly fromU: number;
  /** End of the stage's teaching-progress window (u, not time). */
  readonly toU: number;
  /** Range over which the stage's smoothstep weight ramps (from rig_controls.py). */
  readonly rampFromU: number;
  readonly rampToU: number;
  readonly description: string;
  readonly provenance: "generic_phage_biology_teaching";
  readonly isLuz19Specific: false;
}

/**
 * Five generic lytic-cycle teaching stages, in order: adsorption, genome
 * entry, intracellular replication and protein production, virion assembly,
 * lysis and progeny release. Every stage is generic phage-biology teaching,
 * not a directly imaged LUZ19 structural event.
 */
export const LYTIC_STAGES: readonly LyticStage[] = Object.freeze([
  Object.freeze({
    index: 0,
    id: "adsorption" as const,
    label: "Adsorption",
    shortLabel: "Adsorption",
    weightKey: "adsorption" as const,
    fromU: 0.0,
    toU: 0.2,
    rampFromU: 0.0,
    rampToU: 0.2,
    description:
      "The virion attaches to the surface of a susceptible bacterial cell. In the separate LUZ19 molecular sequence this corresponds to distal fibre binding to type IV pili followed by polar docking.",
    provenance: "generic_phage_biology_teaching" as const,
    isLuz19Specific: false as const,
  }),
  Object.freeze({
    index: 1,
    id: "genome_entry" as const,
    label: "Genome entry",
    shortLabel: "Genome entry",
    weightKey: "genomeEntry" as const,
    fromU: 0.2,
    toU: 0.38,
    rampFromU: 0.18,
    rampToU: 0.38,
    description:
      "The phage genome enters the bacterial cytoplasm. For LUZ19 this occurs through the trans-envelope core channel described in the molecular docking sequence.",
    provenance: "generic_phage_biology_teaching" as const,
    isLuz19Specific: false as const,
  }),
  Object.freeze({
    index: 2,
    id: "replication_and_protein_production" as const,
    label: "Intracellular replication and protein production",
    shortLabel: "Replication and protein production",
    weightKey: "replication" as const,
    fromU: 0.38,
    toU: 0.64,
    rampFromU: 0.36,
    rampToU: 0.64,
    description:
      "The bacterial host machinery is redirected to replicate the phage genome and produce phage proteins. This is a generic teaching stage; no timing is claimed.",
    provenance: "generic_phage_biology_teaching" as const,
    isLuz19Specific: false as const,
  }),
  Object.freeze({
    index: 3,
    id: "virion_assembly" as const,
    label: "Virion assembly",
    shortLabel: "Virion assembly",
    weightKey: "assembly" as const,
    fromU: 0.64,
    toU: 0.85,
    rampFromU: 0.62,
    rampToU: 0.85,
    description:
      "New virions are assembled from replicated genomes and newly produced structural proteins. Progeny numbers are not specified or presented as measured values.",
    provenance: "generic_phage_biology_teaching" as const,
    isLuz19Specific: false as const,
  }),
  Object.freeze({
    index: 4,
    id: "lysis_and_release" as const,
    label: "Lysis and progeny release",
    shortLabel: "Lysis and release",
    weightKey: "lysis" as const,
    fromU: 0.85,
    toU: 1.0,
    rampFromU: 0.84,
    rampToU: 1.0,
    description:
      "The bacterial cell lyses and progeny virions are released. LUZ19 is strictly lytic and encodes holin gp44 and endolysin gp45 among its lysis genes.",
    provenance: "generic_phage_biology_teaching" as const,
    isLuz19Specific: false as const,
  }),
]);

/** First `u` at which each stage becomes the active teaching stage. */
const LYTIC_STAGE_STARTS: readonly number[] = Object.freeze([0.0, 0.2, 0.38, 0.64, 0.85]);

/** Stage index (0..4) for a teaching-progress value `u`. */
export function lyticStageForU(u: number): number {
  const cl = clamp01(u);
  let index = 0;
  for (let i = 0; i < LYTIC_STAGE_STARTS.length; i++) {
    if (cl >= LYTIC_STAGE_STARTS[i]) index = i;
  }
  return index;
}

/** Return the lytic stage description for a (possibly out-of-range) index. */
export function getLyticStage(index: number): LyticStage {
  const clamped = Number.isFinite(index)
    ? Math.min(LYTIC_STAGES.length - 1, Math.max(0, Math.round(index)))
    : 0;
  return LYTIC_STAGES[clamped];
}

/** Input to `computeLyticState` when passed as an options object. */
export interface LyticInput {
  readonly u: number;
  readonly lyticMode?: boolean;
}

/** State of the generic lytic-cycle teaching sequence at progress `u`. */
export interface LyticState {
  readonly u: number;
  readonly lyticMode: boolean;
  readonly adsorption: number;
  readonly genomeEntry: number;
  readonly replication: number;
  readonly assembly: number;
  readonly lysis: number;
  /** Mirrors `lysis`; corresponds to `ly_rel` in `blender/rig_controls.py`. */
  readonly release: number;
  readonly stageIndex: number;
  readonly stageId: LyticStageId;
  /** Alias of `stageId`, kept for symmetry with `DockingState.phase`. */
  readonly phase: LyticStageId;
  readonly stageLabel: string;
  readonly stageDescription: string;
  /** Weight of the active stage (0..1). */
  readonly stageWeight: number;
  readonly disclaimer: string;
  readonly isConceptualTeachingSequence: true;
}

const LYTIC_WEIGHTS = {
  adsorption: { from: 0.0, to: 0.2 },
  genomeEntry: { from: 0.18, to: 0.38 },
  replication: { from: 0.36, to: 0.64 },
  assembly: { from: 0.62, to: 0.85 },
  lysis: { from: 0.84, to: 1.0 },
} as const;

/**
 * Compute the generic lytic-cycle teaching state for progress `u` in [0, 1].
 *
 * Accepts either `computeLyticState(u, lyticMode?)` or
 * `computeLyticState({ u, lyticMode })`. `lyticMode` defaults to true so a
 * standalone call always describes the teaching sequence; the app store passes
 * its own `lyticMode` toggle through.
 */
export function computeLyticState(input: LyticInput): LyticState;
export function computeLyticState(u: number, lyticMode?: boolean): LyticState;
export function computeLyticState(
  uOrInput: number | LyticInput,
  lyticModeArg = true,
): LyticState {
  let rawU: number;
  let lyticMode: boolean;
  if (typeof uOrInput === "number") {
    rawU = uOrInput;
    lyticMode = lyticModeArg;
  } else {
    rawU = uOrInput.u;
    lyticMode = uOrInput.lyticMode ?? true;
  }

  const u = clamp01(rawU);
  const adsorption = smoothstep(LYTIC_WEIGHTS.adsorption.from, LYTIC_WEIGHTS.adsorption.to, u);
  const genomeEntry = smoothstep(LYTIC_WEIGHTS.genomeEntry.from, LYTIC_WEIGHTS.genomeEntry.to, u);
  const replication = smoothstep(LYTIC_WEIGHTS.replication.from, LYTIC_WEIGHTS.replication.to, u);
  const assembly = smoothstep(LYTIC_WEIGHTS.assembly.from, LYTIC_WEIGHTS.assembly.to, u);
  const lysis = smoothstep(LYTIC_WEIGHTS.lysis.from, LYTIC_WEIGHTS.lysis.to, u);
  const release = lysis;

  const stageIndex = lyticStageForU(u);
  const stage = LYTIC_STAGES[stageIndex];
  const weights = [adsorption, genomeEntry, replication, assembly, lysis];
  const stageWeight = weights[stageIndex];

  return {
    u,
    lyticMode,
    adsorption,
    genomeEntry,
    replication,
    assembly,
    lysis,
    release,
    stageIndex,
    stageId: stage.id,
    phase: stage.id,
    stageLabel: stage.label,
    stageDescription: stage.description,
    stageWeight,
    disclaimer: LYTIC_DISCLAIMER,
    isConceptualTeachingSequence: true,
  };
}
