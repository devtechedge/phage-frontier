/**
 * Typed helpers for the four scale stops, eight camera presets, four zones and
 * the inspection item list defined in `shared/scene_spec.json`.
 *
 * The JSON is imported directly so the simulation/UI layer cannot drift from
 * the single source of truth used by the Blender build scripts. Everything is
 * validated at module load and the unit tests cross-check the derived values
 * against the raw file.
 */

import rawSceneSpec from "../../shared/scene_spec.json";
import type { Vec3 } from "./kinematics";

// ---------------------------------------------------------------------------
// Identifiers
// ---------------------------------------------------------------------------

export const ZONE_ORDER = ["airway", "biofilm", "molecular", "pathway"] as const;
export type ZoneId = (typeof ZONE_ORDER)[number];

export const SCALE_STOP_ORDER = ["airway", "biofilm", "bacterium", "virion"] as const;
export type ScaleStopId = (typeof SCALE_STOP_ORDER)[number];

export const CAMERA_ORDER = [
  "airway_overview",
  "biofilm_surface",
  "phage_portrait",
  "receptor_docking",
  "envelope_cross_section",
  "exploded_molecular",
  "therapeutic_pathway",
  "teaching_lifecycle",
] as const;
export type CameraKey = (typeof CAMERA_ORDER)[number];

/** Inspection item ids come from `scene_spec.json`; kept as strings for forward compatibility. */
export type InspectionId = string;

export const ZONE_IDS: readonly ZoneId[] = ZONE_ORDER;
export const SCALE_STOP_IDS: readonly ScaleStopId[] = SCALE_STOP_ORDER;
export const CAMERA_KEYS: readonly CameraKey[] = CAMERA_ORDER;

export function isZoneId(value: unknown): value is ZoneId {
  return typeof value === "string" && (ZONE_ORDER as readonly string[]).includes(value);
}

export function isScaleStopId(value: unknown): value is ScaleStopId {
  return typeof value === "string" && (SCALE_STOP_ORDER as readonly string[]).includes(value);
}

export function isCameraKey(value: unknown): value is CameraKey {
  return typeof value === "string" && (CAMERA_ORDER as readonly string[]).includes(value);
}

// ---------------------------------------------------------------------------
// Raw spec shape (only the fields this module consumes)
// ---------------------------------------------------------------------------

interface RawZone {
  id: string;
  label: string;
  scaleUnitLabel: string;
  nmPerUnit: number | null;
  worldOriginBl: number[];
  scaleStopNm: number | null;
  scaleBarPhysicalNm: number | null;
  scaleBarLabel: string;
}

interface RawCamera {
  key: string;
  shortcut: string;
  label: string;
  zone: string;
  lensMm: number;
  pos_bl: number[];
  target_bl: number[];
  apertureFstop: number;
  description: string;
}

interface RawScaleStop {
  id: string;
  label: string;
  unitLabel: string;
  physicalSpanNm: number;
  zone: string;
  cameraKey: string;
}

interface RawInspectionItem {
  id: string;
  label: string;
  group: string;
  provenance: string;
  summary: string;
  sourceKey: string;
}

export interface SceneSpec {
  readonly projectTitle: string;
  readonly subtitle: string;
  readonly seed: number;
  readonly axisConvention: string;
  readonly zones: Readonly<Record<string, RawZone>>;
  readonly bacterium: Readonly<Record<string, unknown>>;
  readonly luz19: Readonly<Record<string, unknown>>;
  readonly cameras: readonly RawCamera[];
  readonly inspectionItems: readonly RawInspectionItem[];
  readonly scaleStops: readonly RawScaleStop[];
  readonly anchors: Readonly<Record<string, unknown>>;
}

/** The parsed `shared/scene_spec.json` document. */
export const SCENE_SPEC: SceneSpec = rawSceneSpec as unknown as SceneSpec;

// ---------------------------------------------------------------------------
// Derived typed definitions
// ---------------------------------------------------------------------------

export interface ZoneDefinition {
  readonly id: ZoneId;
  readonly label: string;
  /** Units of the zone as authored in the spec, e.g. "10 nm per unit". */
  readonly scaleUnitLabel: string;
  /** Nanometres per local unit, or null for the conceptual pathway zone. */
  readonly nmPerUnit: number | null;
  /** Zone origin in Blender world coordinates. */
  readonly worldOriginBl: Vec3;
  readonly scaleStopNm: number | null;
  readonly scaleBarPhysicalNm: number | null;
  readonly scaleBarLabel: string;
}

export interface ScaleStop {
  readonly id: ScaleStopId;
  readonly index: number;
  readonly label: string;
  /** Unit label authored in the spec (e.g. "100 nm", "1 µm", "mm"). */
  readonly unitLabel: string;
  /** Physical span represented by this stop, in nanometres. */
  readonly physicalSpanNm: number;
  /** Human-readable physical span, e.g. "2 mm", "10 µm", "2 µm", "100 nm". */
  readonly physicalSpanLabel: string;
  readonly zone: ZoneId;
  readonly zoneLabel: string;
  /** Camera preset jumped to when this stop is selected. */
  readonly cameraKey: CameraKey;
  readonly description: string;
}

export interface CameraPreset {
  readonly key: CameraKey;
  readonly index: number;
  /** Keyboard shortcut digit ("1".."8"). */
  readonly shortcut: string;
  readonly label: string;
  readonly zone: ZoneId;
  readonly zoneLabel: string;
  readonly lensMm: number;
  /** Vertical field of view in degrees: 2 * atan(12 / lensMm), matching three.js fov. */
  readonly fovDeg: number;
  /** Camera position in Blender-local zone coordinates (Z up). glTF uses (x, z, -y). */
  readonly posBl: Vec3;
  /** Camera target in Blender-local zone coordinates. */
  readonly targetBl: Vec3;
  readonly apertureFstop: number;
  readonly description: string;
  /** Nearest scale stop for this camera, or null for the conceptual pathway. */
  readonly scaleStopId: ScaleStopId | null;
  /** True only for the separate generic lytic-cycle teaching cell. */
  readonly isConceptualTeaching: boolean;
}

export interface InspectionItem {
  readonly id: InspectionId;
  readonly label: string;
  readonly group: string;
  readonly provenance: string;
  readonly summary: string;
  readonly sourceKey: string;
}

function toVec3(values: readonly number[], label: string): Vec3 {
  if (!Array.isArray(values) || values.length < 3) {
    throw new Error(`shared/scene_spec.json: "${label}" must be a 3-number array`);
  }
  return [values[0], values[1], values[2]];
}

/**
 * Vertical field of view (degrees) for a lens when the camera uses
 * `sensor_fit = VERTICAL` with `sensor_height = 24 mm`:
 * `2 * atan(12 / lens_mm)`. Matches the spec's `axisConvention`.
 */
export function cameraFovDeg(lensMm: number): number {
  if (!Number.isFinite(lensMm) || lensMm <= 0) {
    throw new RangeError(`lensMm must be a positive finite number (received ${lensMm})`);
  }
  return (2 * Math.atan(12 / lensMm) * 180) / Math.PI;
}

function trimNumber(value: number): string {
  return Number(value.toFixed(6)).toString();
}

/**
 * Format a physical span in nanometres for the scale readout:
 * >= 0.1 mm -> mm, >= 1 µm -> µm (U+00B5), otherwise nm.
 * `null`/undefined/non-finite -> the conceptual-schematic label.
 */
export function formatPhysicalSpanNm(nm: number | null | undefined): string {
  if (nm === null || nm === undefined || !Number.isFinite(nm) || nm < 0) {
    return "Conceptual - not to physical scale";
  }
  if (nm === 0) return "0 nm";
  if (nm >= 100_000) return `${trimNumber(nm / 1_000_000)} mm`;
  if (nm >= 1_000) return `${trimNumber(nm / 1_000)} \u00b5m`;
  return `${trimNumber(nm)} nm`;
}

// ---------------------------------------------------------------------------
// Zones
// ---------------------------------------------------------------------------

export const ZONES: readonly ZoneDefinition[] = Object.freeze(
  ZONE_ORDER.map((id) => {
    const raw = SCENE_SPEC.zones[id];
    if (!raw) throw new Error(`shared/scene_spec.json is missing zone "${id}"`);
    return Object.freeze({
      id,
      label: raw.label,
      scaleUnitLabel: raw.scaleUnitLabel,
      nmPerUnit: raw.nmPerUnit,
      worldOriginBl: toVec3(raw.worldOriginBl, `zones.${id}.worldOriginBl`),
      scaleStopNm: raw.scaleStopNm,
      scaleBarPhysicalNm: raw.scaleBarPhysicalNm,
      scaleBarLabel: raw.scaleBarLabel,
    });
  }),
);

export const ZONE_BY_ID: Readonly<Record<ZoneId, ZoneDefinition>> = Object.freeze(
  Object.fromEntries(ZONES.map((zone) => [zone.id, zone])) as Record<ZoneId, ZoneDefinition>,
);

/** Look up a zone definition; throws for an unknown id. */
export function getZone(id: ZoneId): ZoneDefinition {
  const zone = ZONE_BY_ID[id];
  if (!zone) throw new RangeError(`Unknown zone id: ${String(id)}`);
  return zone;
}

// ---------------------------------------------------------------------------
// Scale stops
// ---------------------------------------------------------------------------

const SCALE_STOP_DESCRIPTIONS: Readonly<Record<ScaleStopId, string>> = Object.freeze({
  airway:
    "Human airway context: cutaway bronchial lumen with ciliated epithelium, mucus layer and a localised P. aeruginosa biofilm plaque at the 0.1 mm-per-unit zone scale.",
  biofilm:
    "Biofilm neighbourhood: rod-shaped P. aeruginosa cells, pili, flagella and heterogeneous extracellular polymeric matrix with channels.",
  bacterium:
    "Single Gram-negative bacterium: outer membrane, periplasm, peptidoglycan and inner membrane. The separate generic lytic-cycle teaching cell sits at this conceptual scale.",
  virion:
    "One LUZ19 virion: icosahedral capsid, head decoration, portal, adaptor, internal ejection core, short non-contractile tail, nozzle and six flexible fibres.",
});

/**
 * The four scale stops, ordered largest to smallest:
 * airway (2 mm) -> biofilm (10 µm) -> bacterium (2 µm) -> virion (100 nm).
 */
export const SCALE_STOPS: readonly ScaleStop[] = Object.freeze(
  SCALE_STOP_ORDER.map((id, index) => {
    const raw = SCENE_SPEC.scaleStops.find((stop) => stop.id === id);
    if (!raw) throw new Error(`shared/scene_spec.json is missing scale stop "${id}"`);
    if (!isZoneId(raw.zone)) {
      throw new Error(`shared/scene_spec.json: scale stop "${id}" references unknown zone "${raw.zone}"`);
    }
    if (!isCameraKey(raw.cameraKey)) {
      throw new Error(
        `shared/scene_spec.json: scale stop "${id}" references unknown camera "${raw.cameraKey}"`,
      );
    }
    const zone = getZone(raw.zone);
    return Object.freeze({
      id,
      index,
      label: raw.label,
      unitLabel: raw.unitLabel,
      physicalSpanNm: raw.physicalSpanNm,
      physicalSpanLabel: formatPhysicalSpanNm(raw.physicalSpanNm),
      zone: zone.id,
      zoneLabel: zone.label,
      cameraKey: raw.cameraKey,
      description: SCALE_STOP_DESCRIPTIONS[id],
    });
  }),
);

export const SCALE_STOP_BY_ID: Readonly<Record<ScaleStopId, ScaleStop>> = Object.freeze(
  Object.fromEntries(SCALE_STOPS.map((stop) => [stop.id, stop])) as Record<ScaleStopId, ScaleStop>,
);

/** Look up a scale stop; throws for an unknown id. */
export function getScaleStop(id: ScaleStopId): ScaleStop {
  const stop = SCALE_STOP_BY_ID[id];
  if (!stop) throw new RangeError(`Unknown scale stop id: ${String(id)}`);
  return stop;
}

// ---------------------------------------------------------------------------
// Camera presets
// ---------------------------------------------------------------------------

/**
 * Nearest scale stop for each camera. `scene_spec.json` names the canonical
 * camera for each stop (airway_overview, biofilm_surface,
 * envelope_cross_section, phage_portrait); the remaining molecular cameras are
 * mapped to the stop that best matches what they frame.
 */
const CAMERA_SCALE_STOP: Readonly<Record<CameraKey, ScaleStopId | null>> = Object.freeze({
  airway_overview: "airway",
  biofilm_surface: "biofilm",
  phage_portrait: "virion",
  receptor_docking: "virion",
  envelope_cross_section: "bacterium",
  exploded_molecular: "virion",
  therapeutic_pathway: null,
  teaching_lifecycle: "bacterium",
});

/** The eight camera presets from `shared/scene_spec.json`, in shortcut order 1..8. */
export const CAMERA_PRESETS: readonly CameraPreset[] = Object.freeze(
  CAMERA_ORDER.map((key, index) => {
    const raw = SCENE_SPEC.cameras.find((camera) => camera.key === key);
    if (!raw) throw new Error(`shared/scene_spec.json is missing camera preset "${key}"`);
    if (!isZoneId(raw.zone)) {
      throw new Error(`shared/scene_spec.json: camera "${key}" references unknown zone "${raw.zone}"`);
    }
    const zone = getZone(raw.zone);
    return Object.freeze({
      key,
      index,
      shortcut: raw.shortcut,
      label: raw.label,
      zone: zone.id,
      zoneLabel: zone.label,
      lensMm: raw.lensMm,
      fovDeg: cameraFovDeg(raw.lensMm),
      posBl: toVec3(raw.pos_bl, `cameras.${key}.pos_bl`),
      targetBl: toVec3(raw.target_bl, `cameras.${key}.target_bl`),
      apertureFstop: raw.apertureFstop,
      description: raw.description,
      scaleStopId: CAMERA_SCALE_STOP[key],
      isConceptualTeaching: key === "teaching_lifecycle",
    });
  }),
);

export const CAMERA_PRESET_BY_KEY: Readonly<Record<CameraKey, CameraPreset>> = Object.freeze(
  Object.fromEntries(CAMERA_PRESETS.map((preset) => [preset.key, preset])) as Record<
    CameraKey,
    CameraPreset
  >,
);

/** Look up a camera preset; throws for an unknown key. */
export function getCameraPreset(key: CameraKey): CameraPreset {
  const preset = CAMERA_PRESET_BY_KEY[key];
  if (!preset) throw new RangeError(`Unknown camera preset key: ${String(key)}`);
  return preset;
}

// ---------------------------------------------------------------------------
// Inspection items
// ---------------------------------------------------------------------------

/** Inspectable components from `scene_spec.json`, in spec order. */
export const INSPECTION_ITEMS: readonly InspectionItem[] = Object.freeze(
  SCENE_SPEC.inspectionItems.map((item) =>
    Object.freeze({
      id: item.id,
      label: item.label,
      group: item.group,
      provenance: item.provenance,
      summary: item.summary,
      sourceKey: item.sourceKey,
    }),
  ),
);

export const INSPECTION_IDS: readonly InspectionId[] = Object.freeze(
  INSPECTION_ITEMS.map((item) => item.id),
);

/** Look up an inspection item by component id; returns undefined when unknown. */
export function getInspectionItem(id: InspectionId): InspectionItem | undefined {
  return INSPECTION_ITEMS.find((item) => item.id === id);
}
