/**
 * Deterministic LUZ19 attachment kinematics.
 *
 * TypeScript port of `blender/docking_kinematics.py`. Every expression keeps
 * the Python evaluation order so results agree with the golden fixture
 * `tests/docking_golden.json` to <= 1e-9.
 *
 * Coordinate convention: molecular-zone local units (1 unit = 10 nm).
 * `originLocal` is the virion origin, `rotEulerLocal` is an XYZ Euler triple
 * in radians (Blender convention, R = Rz @ Ry @ Rx) and `tailDirLocal` is the
 * unit direction of the virion's local +Z axis after that rotation.
 *
 * The model is a deterministic, labelled teaching mechanism: Langmuir-style
 * adsorption saturation drives the gates for pilus binding, polar docking,
 * core-channel formation and genome delivery. It is not a molecular dynamics
 * simulation and claims no measured rates.
 */

export type Vec3 = [number, number, number];

/** Attachment phases emitted by `computeDockingState`, in the order they occur. */
export type DockingPhase =
  | "fibre_search_and_pilus_binding"
  | "polar_surface_docking"
  | "core_channel_formation"
  | "genome_delivery"
  | "non_compatible_no_adsorption"
  | "resistance_docking_blocked";

// ---------------------------------------------------------------------------
// Scalar and vector helpers (exact mirrors of the Python helpers)
// ---------------------------------------------------------------------------

/**
 * Clamp to the closed unit interval [0, 1].
 *
 * Finite and infinite inputs behave exactly like the Python implementation.
 * As a deliberate hardening, NaN returns 0 instead of propagating NaN into the
 * scene.
 */
export function clamp01(x: number): number {
  if (!(x > 0)) return 0;
  return x > 1 ? 1 : x;
}

/** Hermite smoothstep between `a` and `b`, clamped to [0, 1]. */
export function smoothstep(a: number, b: number, x: number): number {
  const t = clamp01((x - a) / (b - a));
  return t * t * (3.0 - 2.0 * t);
}

/** Linear interpolation between `a` and `b` at parameter `t`. */
export function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

function vAdd(a: Vec3, b: Vec3): Vec3 {
  return [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
}

function vSub(a: Vec3, b: Vec3): Vec3 {
  return [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
}

function vScale(a: Vec3, s: number): Vec3 {
  return [a[0] * s, a[1] * s, a[2] * s];
}

function vDot(a: Vec3, b: Vec3): number {
  return a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
}

function vCross(a: Vec3, b: Vec3): Vec3 {
  return [
    a[1] * b[2] - a[2] * b[1],
    a[2] * b[0] - a[0] * b[2],
    a[0] * b[1] - a[1] * b[0],
  ];
}

function vNorm(a: Vec3): Vec3 {
  const n = Math.sqrt(vDot(a, a)) || 1.0;
  return [a[0] / n, a[1] / n, a[2] / n];
}

type Quat = [number, number, number, number];
type Mat3 = [Vec3, Vec3, Vec3];

/** Quaternion rotating unit vector `vFrom` onto unit vector `vTo`. */
function quatBetween(vFrom: Vec3, vTo: Vec3): Quat {
  const a = vNorm(vFrom);
  const b = vNorm(vTo);
  const d = Math.max(-1.0, Math.min(1.0, vDot(a, b)));
  if (d > 0.999999) {
    return [0.0, 0.0, 0.0, 1.0];
  }
  if (d < -0.999999) {
    let axis = vCross([1.0, 0.0, 0.0], a);
    if (Math.sqrt(vDot(axis, axis)) < 1e-6) {
      axis = vCross([0.0, 1.0, 0.0], a);
    }
    const an = vNorm(axis);
    return [an[0], an[1], an[2], 0.0];
  }
  const c = vCross(a, b);
  const q: Quat = [c[0], c[1], c[2], 1.0 + d];
  const n = Math.sqrt(q[0] * q[0] + q[1] * q[1] + q[2] * q[2] + q[3] * q[3]);
  return [q[0] / n, q[1] / n, q[2] / n, q[3] / n];
}

function quatToMat3(q: Quat): Mat3 {
  const [x, y, z, w] = q;
  return [
    [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
    [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
    [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
  ];
}

/** XYZ Euler angles from a rotation matrix, matching Blender's XYZ Euler (R = Rz @ Ry @ Rx). */
function mat3ToEulerXyz(m: Mat3): Vec3 {
  const sy = Math.max(-1.0, Math.min(1.0, -m[2][0]));
  const y = Math.asin(sy);
  const cy = Math.cos(y);
  let x: number;
  let z: number;
  if (Math.abs(cy) > 1e-6) {
    x = Math.atan2(m[2][1], m[2][2]);
    z = Math.atan2(m[1][0], m[0][0]);
  } else {
    x = Math.atan2(-m[1][2], m[1][1]);
    z = 0.0;
  }
  return [x, y, z];
}

// ---------------------------------------------------------------------------
// Geometry of the molecular encounter
// ---------------------------------------------------------------------------

const BACTERIUM_CENTER_Z = -32.5;
const BACTERIUM_RADIUS = 32.5;
/** Half-length of the capsule-shaped bacterium body in molecular-zone units. */
export const BACTERIUM_HALF_LENGTH = 110.0;
const DOCK_CONTACT: Vec3 = [-70.0, -4.0, -0.248];
/** Nozzle tip sits 49.484 nm = 4.9484 local units from the virion origin. */
const NOZZLE_TIP_LOCAL_Z_UNITS = 4.9484;

const LANGMUIR_K = 14.0;
const NON_COMPATIBLE_RECEPTOR_FACTOR = 0.015;
const RESISTANCE_RECEPTOR_FACTOR = 0.18;
const DEFAULT_BIOFILM_DENSITY = 0.35;
const BIOFILM_ACCESSIBILITY_SLOPE = 0.70;
const BIOFILM_ACCESSIBILITY_FLOOR = 0.15;

/**
 * Point and outward normal on the capsule-shaped bacterial surface for
 * molecular-zone coordinates (x, y). Mirrors `surface_point_and_normal`.
 */
export function surfacePointAndNormal(x: number, y: number): [Vec3, Vec3] {
  const cylHalf = BACTERIUM_HALF_LENGTH - BACTERIUM_RADIUS;
  const ax = Math.abs(x);
  if (ax <= cylHalf) {
    const dz = Math.sqrt(Math.max(1.0, BACTERIUM_RADIUS * BACTERIUM_RADIUS - y * y));
    return [
      [x, y, BACTERIUM_CENTER_Z + dz],
      vNorm([0.0, y, dz]),
    ];
  }
  const dx = ax - cylHalf;
  const rr = Math.sqrt(
    Math.max(1.0, BACTERIUM_RADIUS * BACTERIUM_RADIUS - y * y - dx * dx),
  );
  const sx = x >= 0 ? 1.0 : -1.0;
  return [
    [x, y, BACTERIUM_CENTER_Z + rr],
    vNorm([sx * dx, y, rr]),
  ];
}

/** Constants shared with `blender/data/kinematics_constants.json`. */
export interface KinematicsConstants {
  readonly bacteriumCenterZ: number;
  readonly bacteriumRadius: number;
  readonly dockContact: Vec3;
  readonly surfaceNormal: Vec3;
  readonly dTailDock: Vec3;
  readonly nozzleTipLocalZUnits: number;
  readonly pOriginDock: Vec3;
  readonly pOriginHover: Vec3;
  readonly dTailHover: Vec3;
  readonly rotStartEuler: Vec3;
  readonly rotDockEuler: Vec3;
  readonly langmuirK: number;
  readonly nonCompatibleReceptorFactor: number;
  readonly resistanceReceptorFactor: number;
  readonly defaultBiofilmDensity: number;
}

function freezeVec3(v: Vec3): Vec3 {
  Object.freeze(v);
  return v;
}

function buildKinematicsConstants(): KinematicsConstants {
  const surfaceNormal = vNorm(surfacePointAndNormal(DOCK_CONTACT[0], DOCK_CONTACT[1])[1]);
  const dTailDock = vScale(surfaceNormal, -1.0);
  const pOriginDock = vSub(DOCK_CONTACT, vScale(dTailDock, NOZZLE_TIP_LOCAL_Z_UNITS));
  const pOriginHover = vAdd(DOCK_CONTACT, [5.5, -5.5, 24.5]);
  const dTailHover = vNorm([-0.22, 0.06, -0.97]);
  const rotStartEuler = mat3ToEulerXyz(quatToMat3(quatBetween([0.0, 0.0, 1.0], dTailHover)));
  const rotDockEuler = mat3ToEulerXyz(quatToMat3(quatBetween([0.0, 0.0, 1.0], dTailDock)));

  return Object.freeze({
    bacteriumCenterZ: BACTERIUM_CENTER_Z,
    bacteriumRadius: BACTERIUM_RADIUS,
    dockContact: freezeVec3(DOCK_CONTACT.slice() as Vec3),
    surfaceNormal: freezeVec3(surfaceNormal),
    dTailDock: freezeVec3(dTailDock),
    nozzleTipLocalZUnits: NOZZLE_TIP_LOCAL_Z_UNITS,
    pOriginDock: freezeVec3(pOriginDock),
    pOriginHover: freezeVec3(pOriginHover),
    dTailHover: freezeVec3(dTailHover),
    rotStartEuler: freezeVec3(rotStartEuler),
    rotDockEuler: freezeVec3(rotDockEuler),
    langmuirK: LANGMUIR_K,
    nonCompatibleReceptorFactor: NON_COMPATIBLE_RECEPTOR_FACTOR,
    resistanceReceptorFactor: RESISTANCE_RECEPTOR_FACTOR,
    defaultBiofilmDensity: DEFAULT_BIOFILM_DENSITY,
  });
}

/**
 * Frozen copy of the Blender/shared kinematics constants. Derived fields
 * (surface normal, dock origin, Euler start/dock) are recomputed from the
 * same formulas as the Python module and verified against
 * `blender/data/kinematics_constants.json` in the unit tests.
 */
export const KINEMATICS_CONSTANTS: KinematicsConstants = buildKinematicsConstants();

export const DOCKING_DEFAULT_BIOFILM_DENSITY = KINEMATICS_CONSTANTS.defaultBiofilmDensity;

export const DOCKING_RECEPTOR_FACTORS = Object.freeze({
  compatible: 1.0,
  nonCompatible: KINEMATICS_CONSTANTS.nonCompatibleReceptorFactor,
  resistance: KINEMATICS_CONSTANTS.resistanceReceptorFactor,
});

// ---------------------------------------------------------------------------
// Docking state
// ---------------------------------------------------------------------------

/** Input to `computeDockingState` when passed as an options object. */
export interface DockingInput {
  readonly u: number;
  readonly compatible?: boolean;
  readonly biofilmDensity?: number;
  readonly resistance?: boolean;
}

/** Full docking state; field names mirror the Python dict one-for-one. */
export interface DockingState {
  readonly u: number;
  readonly compatible: boolean;
  readonly resistance: boolean;
  readonly biofilmDensity: number;
  readonly contactLevel: number;
  readonly gPilus: number;
  readonly gDock: number;
  readonly sSearch: number;
  readonly sBind: number;
  readonly sDock: number;
  readonly sTetherPartial: number;
  readonly sApproach: number;
  readonly sChannel: number;
  readonly sGenome: number;
  readonly driftAway: number;
  readonly originLocal: Vec3;
  readonly rotEulerLocal: Vec3;
  readonly tailDirLocal: Vec3;
  readonly stageIndex: number;
  readonly phase: DockingPhase;
  readonly stageLabel: string;
  readonly productiveDocking: boolean;
}

/**
 * Receptor availability factor: compatibility and receptor reduction multiply.
 * 1.0 for a compatible isolate without resistance, 0.015 for a non-compatible
 * isolate and 0.18 for the illustrative resistance scenario.
 */
export function receptorFactor(compatible: boolean, resistance: boolean): number {
  return (
    (compatible ? 1.0 : KINEMATICS_CONSTANTS.nonCompatibleReceptorFactor) *
    (resistance ? KINEMATICS_CONSTANTS.resistanceReceptorFactor : 1.0)
  );
}

/**
 * Biofilm accessibility multiplier: max(0.15, 1 - 0.70 * density).
 * Conceptual barrier only: raising matrix density reduces modelled contact
 * accessibility; it is not a predictive diffusion simulation.
 */
export function biofilmAccessibility(biofilmDensity: number): number {
  const d = clamp01(biofilmDensity);
  return Math.max(BIOFILM_ACCESSIBILITY_FLOOR, 1.0 - BIOFILM_ACCESSIBILITY_SLOPE * d);
}

/**
 * Compute the deterministic docking state for progress `u` in [0, 1].
 *
 * Accepts either a `DockingInput` object or the Python-style positional
 * arguments. The model is the exact Langmuir-gated formulation from
 * `blender/docking_kinematics.py`:
 *
 *   x_ads = 14 * receptorFactor * accessibility * u
 *   contactLevel = x_ads / (1 + x_ads)
 *   gPilus = smoothstep(0.12, 0.38, contactLevel)
 *   gDock  = smoothstep(0.72, 0.90, contactLevel)
 *
 * and the `s*` progress gates are smoothsteps in `u` scaled by those two
 * gates. `driftAway` is `(1 - gPilus) * smoothstep(0.55, 1.0, u)`.
 */
export function computeDockingState(input: DockingInput): DockingState;
export function computeDockingState(
  u: number,
  compatible?: boolean,
  biofilmDensity?: number,
  resistance?: boolean,
): DockingState;
export function computeDockingState(
  uOrInput: number | DockingInput,
  compatibleArg = true,
  biofilmDensityArg = DEFAULT_BIOFILM_DENSITY,
  resistanceArg = false,
): DockingState {
  let rawU: number;
  let compatible: boolean;
  let rawBiofilmDensity: number;
  let resistance: boolean;

  if (typeof uOrInput === "number") {
    rawU = uOrInput;
    compatible = compatibleArg;
    rawBiofilmDensity = biofilmDensityArg;
    resistance = resistanceArg;
  } else {
    rawU = uOrInput.u;
    compatible = uOrInput.compatible ?? true;
    rawBiofilmDensity = uOrInput.biofilmDensity ?? DEFAULT_BIOFILM_DENSITY;
    resistance = uOrInput.resistance ?? false;
  }

  const u = clamp01(rawU);
  const d = clamp01(rawBiofilmDensity);

  const rFactor = receptorFactor(compatible, resistance);
  const accessibility = biofilmAccessibility(d);
  const xAds = KINEMATICS_CONSTANTS.langmuirK * rFactor * accessibility * u;
  const contactLevel = xAds / (1.0 + xAds);

  const gPilus = smoothstep(0.12, 0.38, contactLevel);
  const gDock = smoothstep(0.72, 0.90, contactLevel);

  const sSearch = smoothstep(0.0, 0.22, u);
  const sBind = gPilus * smoothstep(0.05, 0.28, u);
  const sTetherPartial = gPilus * (1.0 - gDock) * smoothstep(0.28, 0.52, u) * 0.30;
  const sDock = gDock * smoothstep(0.26, 0.52, u);
  const sApproach = Math.max(sDock, sTetherPartial);
  const sChannel = smoothstep(0.52, 0.74, u) * gDock;
  const sGenome = smoothstep(0.74, 1.0, u) * gDock;
  const driftAway = (1.0 - gPilus) * smoothstep(0.55, 1.0, u);

  // Search wobble decays as the virion commits to the surface.
  const wobAmp = (1.0 - sApproach) * 0.65;
  const wobble: Vec3 = [
    wobAmp * Math.sin(u * Math.PI * 5.2),
    wobAmp * Math.cos(u * Math.PI * 4.1),
    0.4 * wobAmp * Math.sin(u * Math.PI * 6.3),
  ];
  const pSearch = vAdd(KINEMATICS_CONSTANTS.pOriginHover, wobble);
  const pOrigin: Vec3 = [
    lerp(pSearch[0], KINEMATICS_CONSTANTS.pOriginDock[0], sApproach),
    lerp(pSearch[1], KINEMATICS_CONSTANTS.pOriginDock[1], sApproach),
    lerp(pSearch[2], KINEMATICS_CONSTANTS.pOriginDock[2], sApproach),
  ];
  const originLocal: Vec3 = [
    pOrigin[0] + 26.0 * driftAway,
    pOrigin[1] - 30.0 * driftAway,
    pOrigin[2] + 34.0 * driftAway,
  ];

  // Euler XYZ blend from the search pose to the docked pose, with wobble that
  // fades out as the virion approaches.
  const rotEulerLocal: Vec3 = [0.0, 0.0, 0.0];
  for (let i = 0; i < 3; i++) {
    let base =
      KINEMATICS_CONSTANTS.rotStartEuler[i] +
      (KINEMATICS_CONSTANTS.rotDockEuler[i] - KINEMATICS_CONSTANTS.rotStartEuler[i]) *
        sApproach;
    if (i === 0) {
      base += 0.10 * Math.sin(31.0 * u) * (1.0 - sApproach);
    } else if (i === 1) {
      base += 0.12 * Math.cos(24.0 * u) * (1.0 - sApproach);
    } else {
      base += 0.25 * Math.sin(14.0 * u) * (1.0 - sApproach);
    }
    rotEulerLocal[i] = base;
  }

  // Local Z axis direction after the XYZ Euler rotation (third column of Rz*Ry*Rx).
  const cx = Math.cos(rotEulerLocal[0]);
  const sx = Math.sin(rotEulerLocal[0]);
  const cy = Math.cos(rotEulerLocal[1]);
  const sy = Math.sin(rotEulerLocal[1]);
  const cz = Math.cos(rotEulerLocal[2]);
  const sz = Math.sin(rotEulerLocal[2]);
  const tailDirLocal: Vec3 = [
    cz * sy * cx + sz * sx,
    sz * sy * cx - cz * sx,
    cy * cx,
  ];

  // Phase / label logic is identical to the Python implementation, including
  // the precedence of non-productive states over the u-based phases.
  let phase: DockingPhase;
  let stageLabel: string;
  if (!compatible && gDock < 0.05) {
    phase = "non_compatible_no_adsorption";
    stageLabel = "Non-compatible isolate: no productive adsorption";
  } else if (resistance && gDock < 0.05) {
    phase = "resistance_docking_blocked";
    stageLabel = "Receptor reduction: tethered, polar docking blocked";
  } else if (u < 0.26) {
    phase = "fibre_search_and_pilus_binding";
    stageLabel = "Fibre search and type IV pilus binding";
  } else if (u < 0.52) {
    phase = "polar_surface_docking";
    stageLabel = "Docking near polar pilus-polymerisation site";
  } else if (u < 0.74) {
    phase = "core_channel_formation";
    stageLabel = "Ejected core forms envelope channel";
  } else {
    phase = "genome_delivery";
    stageLabel = "Genome delivery through core channel";
  }

  let stageIndex = 0;
  if (u >= 0.14) stageIndex = 1;
  if (u >= 0.28) stageIndex = 2;
  if (u >= 0.52) stageIndex = 3;
  if (u >= 0.74) stageIndex = 4;

  return {
    u,
    compatible,
    resistance,
    biofilmDensity: d,
    contactLevel,
    gPilus,
    gDock,
    sSearch,
    sBind,
    sDock,
    sTetherPartial,
    sApproach,
    sChannel,
    sGenome,
    driftAway,
    originLocal,
    rotEulerLocal,
    tailDirLocal,
    stageIndex,
    phase,
    stageLabel,
    productiveDocking: gDock > 0.95 && sDock > 0.98,
  };
}

// ---------------------------------------------------------------------------
// Fibres
// ---------------------------------------------------------------------------

/** Subset of the docking state that the fibre geometry reads. */
export interface FibreState {
  readonly u: number;
  readonly sBind: number;
  readonly driftAway: number;
}

/** Control points of one fibre: [base, mid1, mid2, tip], all virion-local. */
export type FibreControlPoints = [Vec3, Vec3, Vec3, Vec3];

/**
 * Control points for fibre `index` (0..5). Mirrors `fibre_control_points_local`:
 * a short four-point guide curve from the tail collar to the fibre tip.
 */
export function fibreControlPointsLocal(
  index: number,
  state: FibreState,
): FibreControlPoints {
  const ang = index * (Math.PI / 3.0) + 0.26;
  const ca = Math.cos(ang);
  const sa = Math.sin(ang);

  const base: Vec3 = [1.05 * ca, 1.05 * sa, 3.35];
  const flexPhase = 0.25 * Math.sin(state.u * Math.PI * 6.0 + index * 1.7);
  const sBind = state.sBind;

  const rSearchTip = 5.4;
  const zSearchTip = 0.7 + flexPhase;
  const rBoundTip = 8.8;
  const zBoundTip = -3.8 + flexPhase * 0.6;
  const rTip = lerp(rSearchTip, rBoundTip, sBind) * (1.0 - 0.25 * state.driftAway);
  const zTip = lerp(zSearchTip, zBoundTip, sBind);

  const mid1: Vec3 = [1.95 * ca, 1.95 * sa, 3.15 + 0.25 * Math.sin(flexPhase * 3)];
  const mid2: Vec3 = [
    (rTip * 0.72) * ca,
    (rTip * 0.72) * sa,
    lerp(2.6, 0.2, 0.5 * (1.0 - sBind)) + (zTip - 1.6) * 0.3,
  ];
  const tip: Vec3 = [rTip * ca, rTip * sa, zTip];

  return [base, mid1, mid2, tip];
}

/**
 * Tips of all six flexible fibres in virion-local coordinates.
 * Mirrors `[fibre_control_points_local(i, state)[3] for i in range(6)]`.
 */
export function fibreTipsLocal(state: FibreState): Vec3[] {
  const tips: Vec3[] = [];
  for (let i = 0; i < 6; i++) {
    tips.push(fibreControlPointsLocal(i, state)[3]);
  }
  return tips;
}

// ---------------------------------------------------------------------------
// Internal ejection core
// ---------------------------------------------------------------------------

/**
 * Axial offset in virion local units (10 nm) for a core subunit whose
 * pre-injection centre is at `zPreNm` nm. Mirrors `core_eject_offset_local`:
 * subunits travel from 4.35 (nozzle exit) to 8.60 (inner membrane /
 * cytoplasm interface) in local z, ordered by pre-injection rank.
 */
export function coreEjectOffsetLocal(zPreNm: number): number {
  const zPreUnits = zPreNm / 10.0;
  const rank = clamp01((zPreUnits - 0.5) / 1.7);
  const zTargetUnits = 4.35 + rank * 4.25;
  return zTargetUnits - zPreUnits;
}

// ---------------------------------------------------------------------------
// Stage and phase descriptions for the UI
// ---------------------------------------------------------------------------

/** One of the five `stageIndex` beats (0..4) of the docking animation. */
export interface DockingStage {
  readonly index: number;
  readonly id: string;
  readonly label: string;
  readonly shortLabel: string;
  readonly phase: DockingPhase;
  readonly fromU: number;
  readonly toU: number;
  readonly description: string;
  readonly provenance: string;
}

/** Narrative description of a docking phase, keyed by `state.phase`. */
export interface DockingPhaseInfo {
  readonly phase: DockingPhase;
  /** Exact `stageLabel` emitted by `computeDockingState` (matches Python). */
  readonly label: string;
  readonly shortLabel: string;
  readonly productive: boolean;
  readonly fromU: number | null;
  readonly toU: number | null;
  readonly description: string;
  readonly caveat: string | null;
  readonly provenance: string;
}

/**
 * Five stages indexed by `state.stageIndex` (thresholds 0.14, 0.28, 0.52,
 * 0.74, matching the Python stage index). Together they trace the LUZ19
 * attachment sequence described by the cryo-ET study: distal fibre binding to
 * type IV pili, attachment at the outer membrane near polar type IV pilus
 * polymerisation sites, ejected core proteins forming a trans-envelope
 * channel, and genome delivery.
 */
export const DOCKING_STAGES: readonly DockingStage[] = Object.freeze([
  Object.freeze({
    index: 0,
    id: "fibre_search",
    label: "Fibre search and type IV pilus binding",
    shortLabel: "Fibre search",
    phase: "fibre_search_and_pilus_binding" as const,
    fromU: 0.0,
    toU: 0.14,
    description:
      "The virion hovers near the bacterial surface while its six flexible tail fibres search and flex. Type IV pilus contact has not yet stabilised.",
    provenance: "Cryo-ET attachment sequence (conceptual geometry for fibre shape)",
  }),
  Object.freeze({
    index: 1,
    id: "pilus_binding",
    label: "Type IV pilus binding",
    shortLabel: "Pilus binding",
    phase: "fibre_search_and_pilus_binding" as const,
    fromU: 0.14,
    toU: 0.28,
    description:
      "Distal fibre proteins bind type IV pili first. This initial contact is reversible and does not yet guarantee productive docking; on a non-compatible isolate, fibres search but fail to establish productive adsorption.",
    provenance: "Cryo-ET observation (distal fibre binding to type IV pili)",
  }),
  Object.freeze({
    index: 2,
    id: "polar_docking",
    label: "Polar surface docking",
    shortLabel: "Polar docking",
    phase: "polar_surface_docking" as const,
    fromU: 0.28,
    toU: 0.52,
    description:
      "Following initial pilus binding, the virion attaches to the outer membrane near type IV pilus polymerisation sites at the bacterial pole. The short non-contractile tail stays attached to the cell surface; there is no contractile sheath.",
    provenance: "Cryo-ET observation (attachment near polar pilus-polymerisation sites)",
  }),
  Object.freeze({
    index: 3,
    id: "core_channel",
    label: "Core channel formation",
    shortLabel: "Core channel",
    phase: "core_channel_formation" as const,
    fromU: 0.52,
    toU: 0.74,
    description:
      "Ejected core proteins (gp35, gp36, gp37) form a channel across the bacterial cell envelope. The pre-formed cylindrical core sits inside the head throat before ejection; the channel is a proteinaceous conduit, not a mechanical drill.",
    provenance: "Cryo-ET observation (ejected core forms the trans-envelope channel)",
  }),
  Object.freeze({
    index: 4,
    id: "genome_delivery",
    label: "Genome delivery",
    shortLabel: "Genome delivery",
    phase: "genome_delivery" as const,
    fromU: 0.74,
    toU: 1.0,
    description:
      "The 43,548 bp dsDNA genome (GenBank NC_010326.1) passes through the core channel into the bacterial cytoplasm. Genome delivery terminates in the bacterial cytoplasm, never in a human host cell.",
    provenance: "Cryo-ET observation (genome delivery); packaging is an artistic biophysical visualisation",
  }),
]);

/**
 * Semantic descriptions for every `phase` value, including the non-compatible
 * and receptor-reduction (resistance) states. `label` is the exact
 * `stageLabel` returned by `computeDockingState`.
 */
export const DOCKING_PHASES: Readonly<Record<DockingPhase, DockingPhaseInfo>> = Object.freeze({
  fibre_search_and_pilus_binding: Object.freeze({
    phase: "fibre_search_and_pilus_binding" as const,
    label: "Fibre search and type IV pilus binding",
    shortLabel: "Fibre search and pilus binding",
    productive: true,
    fromU: 0.0,
    toU: 0.26,
    description:
      "Six flexible tail fibres search and flex. Distal fibre proteins bind type IV pili first; this initial receptor engagement is reversible until polar docking. LUZ19 encodes three tail-fibre ORFs (gp39, gp40, gp41).",
    caveat:
      "Atomic fibre coordinates are not in the deposited structure sets used here, so fibre curve shape is a labelled conceptual reconstruction.",
    provenance: "Cryo-ET observation for the attachment sequence; conceptual fibre geometry",
  }),
  polar_surface_docking: Object.freeze({
    phase: "polar_surface_docking" as const,
    label: "Docking near polar pilus-polymerisation site",
    shortLabel: "Polar surface docking",
    productive: true,
    fromU: 0.26,
    toU: 0.52,
    description:
      "After initial pilus binding, the virion attaches to the outer membrane near type IV pilus polymerisation sites at the bacterial poles. The short non-contractile tail stays attached to the cell surface.",
    caveat:
      "Docking requires compatible receptor presentation and access through the biofilm matrix; attachment is isolate-specific.",
    provenance: "Cryo-ET observation (polar outer-membrane attachment at pilus-polymerisation sites)",
  }),
  core_channel_formation: Object.freeze({
    phase: "core_channel_formation" as const,
    label: "Ejected core forms envelope channel",
    shortLabel: "Core channel formation",
    productive: true,
    fromU: 0.52,
    toU: 0.74,
    description:
      "The ejected core, pre-formed from gp35, gp36 and gp37 inside the head throat, forms a channel across the Gram-negative envelope: outer membrane, periplasm, peptidoglycan and inner membrane interface.",
    caveat: "The channel is formed by ejected core proteins, not by a contractile sheath or drill.",
    provenance: "Cryo-ET observation (ejected core proteins form the trans-envelope channel)",
  }),
  genome_delivery: Object.freeze({
    phase: "genome_delivery" as const,
    label: "Genome delivery through core channel",
    shortLabel: "Genome delivery",
    productive: true,
    fromU: 0.74,
    toU: 1.0,
    description:
      "The 43,548 bp double-stranded DNA genome (GenBank NC_010326.1) is delivered through the core channel into the bacterial cytoplasm.",
    caveat:
      "Genome delivery terminates in the bacterial cytoplasm, never in a human host cell. Packaged genome conformation is an artistic biophysical visualisation.",
    provenance: "Cryo-ET observation (genome delivery); packaging is an artistic biophysical visualisation",
  }),
  non_compatible_no_adsorption: Object.freeze({
    phase: "non_compatible_no_adsorption" as const,
    label: "Non-compatible isolate: no productive adsorption",
    shortLabel: "Non-compatible isolate",
    productive: false,
    fromU: null,
    toU: null,
    description:
      "Non-compatible isolate model: receptor presentation for LUZ19 is altered or absent. Fibres search but fail to establish productive adsorption; the virion does not dock its nozzle or deliver its genome.",
    caveat: "One phage does not infect every strain of P. aeruginosa. Host range is isolate-specific.",
    provenance: "Conceptual model scenario (shared/clinical_evidence.json compatibilityExplanation)",
  }),
  resistance_docking_blocked: Object.freeze({
    phase: "resistance_docking_blocked" as const,
    label: "Receptor reduction: tethered, polar docking blocked",
    shortLabel: "Resistance: docking blocked",
    productive: false,
    fromU: null,
    toU: null,
    description:
      "Illustrative receptor-reduction scenario: altered or reduced type IV pilus receptor availability lowers LUZ19 adsorption. The virion can remain tethered by partial fibre contact, but polar docking is blocked and no genome is delivered.",
    caveat:
      "Illustrative scenario: altered or reduced type IV pilus receptor availability lowers LUZ19 adsorption in this model. Loss or modification of pili can reduce twitching motility and biofilm formation in some strains, but fitness trade-offs are strain- and environment-dependent. Phage resistance does NOT universally make bacteria weaker or more sensitive to antibiotics.",
    provenance: "Conceptual model scenario (shared/clinical_evidence.json resistanceCaveat)",
  }),
});

/** Return the stage description for a (possibly out-of-range) `stageIndex`. */
export function getDockingStage(stageIndex: number): DockingStage {
  const index = Number.isFinite(stageIndex)
    ? Math.min(DOCKING_STAGES.length - 1, Math.max(0, Math.round(stageIndex)))
    : 0;
  return DOCKING_STAGES[index];
}

/** Return the description for a `phase` value, falling back to the incompatible model note. */
export function getDockingPhase(phase: DockingPhase): DockingPhaseInfo {
  return DOCKING_PHASES[phase] ?? DOCKING_PHASES.non_compatible_no_adsorption;
}
