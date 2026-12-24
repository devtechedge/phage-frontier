import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import {
  CAMERA_KEYS,
  CAMERA_PRESETS,
  CAMERA_PRESET_BY_KEY,
  INSPECTION_IDS,
  INSPECTION_ITEMS,
  SCALE_STOPS,
  SCALE_STOP_BY_ID,
  SCALE_STOP_IDS,
  SCENE_SPEC,
  ZONES,
  ZONE_BY_ID,
  cameraFovDeg,
  formatPhysicalSpanNm,
  getCameraPreset,
  getInspectionItem,
  getScaleStop,
  getZone,
  isCameraKey,
  isScaleStopId,
  isZoneId,
  type CameraKey,
  type ScaleStopId,
  type ZoneId,
} from "../../src/sim/index";

interface RawSpec {
  projectTitle: string;
  subtitle: string;
  axisConvention: string;
  zones: Record<
    string,
    {
      id: string;
      label: string;
      scaleUnitLabel: string;
      nmPerUnit: number | null;
      worldOriginBl: number[];
      scaleStopNm: number | null;
      scaleBarPhysicalNm: number | null;
      scaleBarLabel: string;
    }
  >;
  cameras: Array<{
    key: string;
    shortcut: string;
    label: string;
    zone: string;
    lensMm: number;
    pos_bl: number[];
    target_bl: number[];
    apertureFstop: number;
    description: string;
  }>;
  scaleStops: Array<{
    id: string;
    label: string;
    unitLabel: string;
    physicalSpanNm: number;
    zone: string;
    cameraKey: string;
  }>;
  inspectionItems: Array<{
    id: string;
    label: string;
    group: string;
    provenance: string;
    summary: string;
    sourceKey: string;
  }>;
}

const specPath = fileURLToPath(new URL("../../shared/scene_spec.json", import.meta.url));
const raw = JSON.parse(readFileSync(specPath, "utf8")) as RawSpec;

describe("zone helpers", () => {
  it("exposes the four zones with their physical unit mapping", () => {
    expect(ZONES).toHaveLength(4);
    expect(ZONES.map((zone) => zone.id)).toEqual(["airway", "biofilm", "molecular", "pathway"]);
    expect(ZONES.map((zone) => zone.nmPerUnit)).toEqual([100000, 100, 10, null]);
    expect(ZONES.map((zone) => zone.scaleBarLabel)).toEqual([
      "0.5 mm",
      "2 µm",
      "20 nm",
      "Conceptual - not to physical scale",
    ]);
    expect(ZONES.map((zone) => zone.worldOriginBl)).toEqual([
      [0, 0, 0],
      [600, 0, 0],
      [2000, 0, 0],
      [3400, 0, 0],
    ]);
  });

  it("matches shared/scene_spec.json zone-by-zone", () => {
    for (const zone of ZONES) {
      const expected = raw.zones[zone.id];
      expect(expected, zone.id).toBeDefined();
      expect(zone.label).toBe(expected.label);
      expect(zone.scaleUnitLabel).toBe(expected.scaleUnitLabel);
      expect(zone.nmPerUnit).toBe(expected.nmPerUnit);
      expect(zone.scaleStopNm).toBe(expected.scaleStopNm);
      expect(zone.scaleBarPhysicalNm).toBe(expected.scaleBarPhysicalNm);
      expect(zone.scaleBarLabel).toBe(expected.scaleBarLabel);
      expect(zone.worldOriginBl).toEqual(expected.worldOriginBl.slice(0, 3));
      expect(ZONE_BY_ID[zone.id]).toBe(zone);
      expect(getZone(zone.id)).toBe(zone);
    }
  });

  it("guards and lookups reject unknown ids", () => {
    expect(isZoneId("airway")).toBe(true);
    expect(isZoneId("molecular")).toBe(true);
    expect(isZoneId("airway_walls")).toBe(false);
    expect(isZoneId(null)).toBe(false);
    expect(() => getZone("nope" as ZoneId)).toThrow(RangeError);
  });
});

describe("scale stops", () => {
  it("exposes exactly four stops ordered from largest to smallest span", () => {
    expect(SCALE_STOPS).toHaveLength(4);
    expect(SCALE_STOP_IDS).toEqual(["airway", "biofilm", "bacterium", "virion"]);
    expect(SCALE_STOPS.map((stop) => stop.id)).toEqual([
      "airway",
      "biofilm",
      "bacterium",
      "virion",
    ]);
    expect(SCALE_STOPS.map((stop) => stop.index)).toEqual([0, 1, 2, 3]);
    expect(SCALE_STOPS.map((stop) => stop.label)).toEqual([
      "Airway",
      "Biofilm",
      "Bacterium",
      "Virion",
    ]);
    expect(SCALE_STOPS.map((stop) => stop.physicalSpanNm)).toEqual([2000000, 10000, 2000, 100]);
    expect(SCALE_STOPS.map((stop) => stop.physicalSpanLabel)).toEqual([
      "2 mm",
      "10 µm",
      "2 µm",
      "100 nm",
    ]);
    for (let i = 1; i < SCALE_STOPS.length; i++) {
      expect(SCALE_STOPS[i].physicalSpanNm).toBeLessThan(SCALE_STOPS[i - 1].physicalSpanNm);
    }
  });

  it("matches shared/scene_spec.json scaleStops one-for-one", () => {
    expect(SCALE_STOPS).toHaveLength(raw.scaleStops.length);
    for (const stop of SCALE_STOPS) {
      const expected = raw.scaleStops.find((candidate) => candidate.id === stop.id);
      expect(expected, stop.id).toBeDefined();
      expect(stop.label).toBe(expected!.label);
      expect(stop.unitLabel).toBe(expected!.unitLabel);
      expect(stop.physicalSpanNm).toBe(expected!.physicalSpanNm);
      expect(stop.zone).toBe(expected!.zone);
      expect(stop.cameraKey).toBe(expected!.cameraKey);
      expect(stop.zoneLabel).toBe(raw.zones[stop.zone].label);
      expect(SCALE_STOP_BY_ID[stop.id]).toBe(stop);
      expect(getScaleStop(stop.id)).toBe(stop);
    }
  });

  it("each stop's camera presets exists, is in the same zone and maps back to the stop", () => {
    for (const stop of SCALE_STOPS) {
      const camera = getCameraPreset(stop.cameraKey);
      expect(camera.zone, stop.id).toBe(stop.zone);
      expect(camera.scaleStopId, stop.id).toBe(stop.id);
    }
  });

  it("guards and lookups reject unknown ids", () => {
    expect(isScaleStopId("airway")).toBe(true);
    expect(isScaleStopId("virion")).toBe(true);
    expect(isScaleStopId("molecule")).toBe(false);
    expect(isScaleStopId(undefined)).toBe(false);
    expect(() => getScaleStop("nope" as ScaleStopId)).toThrow(RangeError);
  });
});

describe("camera presets", () => {
  it("exposes eight presets in shortcut order 1..8", () => {
    expect(CAMERA_PRESETS).toHaveLength(8);
    expect(CAMERA_KEYS).toEqual([
      "airway_overview",
      "biofilm_surface",
      "phage_portrait",
      "receptor_docking",
      "envelope_cross_section",
      "exploded_molecular",
      "therapeutic_pathway",
      "teaching_lifecycle",
    ]);
    expect(CAMERA_PRESETS.map((camera) => camera.shortcut)).toEqual([
      "1",
      "2",
      "3",
      "4",
      "5",
      "6",
      "7",
      "8",
    ]);
    expect(CAMERA_PRESETS.map((camera) => camera.index)).toEqual([0, 1, 2, 3, 4, 5, 6, 7]);
    expect(new Set(CAMERA_PRESETS.map((camera) => camera.key)).size).toBe(8);
    for (const camera of CAMERA_PRESETS) {
      expect(CAMERA_PRESET_BY_KEY[camera.key]).toBe(camera);
      expect(getCameraPreset(camera.key)).toBe(camera);
      expect(camera.zoneLabel).toBe(raw.zones[camera.zone].label);
    }
  });

  it("matches shared/scene_spec.json cameras field-for-field", () => {
    expect(CAMERA_PRESETS).toHaveLength(raw.cameras.length);
    for (const camera of CAMERA_PRESETS) {
      const expected = raw.cameras.find((candidate) => candidate.key === camera.key);
      expect(expected, camera.key).toBeDefined();
      expect(camera.shortcut).toBe(expected!.shortcut);
      expect(camera.label).toBe(expected!.label);
      expect(camera.zone).toBe(expected!.zone);
      expect(camera.lensMm).toBe(expected!.lensMm);
      expect(camera.posBl).toEqual(expected!.pos_bl.slice(0, 3));
      expect(camera.targetBl).toEqual(expected!.target_bl.slice(0, 3));
      expect(camera.apertureFstop).toBe(expected!.apertureFstop);
      expect(camera.description).toBe(expected!.description);
    }
  });

  it("computes vertical fov as 2 * atan(12 / lensMm)", () => {
    expect(cameraFovDeg(12)).toBeCloseTo(90, 12);
    expect(cameraFovDeg(36)).toBeCloseTo(36.86989764584402, 10);
    expect(cameraFovDeg(56)).toBeCloseTo(24.189514154024206, 10);
    expect(cameraFovDeg(24)).toBeCloseTo(53.13010235415598, 10);
    for (const camera of CAMERA_PRESETS) {
      expect(camera.fovDeg).toBeCloseTo(cameraFovDeg(camera.lensMm), 12);
    }
  });

  it("maps the expected cameras to the four scale stops and the pathway to none", () => {
    const mapping: Record<CameraKey, ScaleStopId | null> = {
      airway_overview: "airway",
      biofilm_surface: "biofilm",
      phage_portrait: "virion",
      receptor_docking: "virion",
      envelope_cross_section: "bacterium",
      exploded_molecular: "virion",
      therapeutic_pathway: null,
      teaching_lifecycle: "bacterium",
    };
    for (const camera of CAMERA_PRESETS) {
      expect(camera.scaleStopId, camera.key).toBe(mapping[camera.key]);
    }
  });

  it("marks only the separate teaching cell as conceptual", () => {
    for (const camera of CAMERA_PRESETS) {
      expect(camera.isConceptualTeaching, camera.key).toBe(camera.key === "teaching_lifecycle");
    }
    const teaching = getCameraPreset("teaching_lifecycle");
    expect(teaching.label).toBe("Lytic Lifecycle (Conceptual)");
    expect(teaching.description).toMatch(
      /Conceptual teaching sequence, not a time-resolved LUZ19 movie/,
    );
    expect(teaching.zone).toBe("molecular");
  });

  it("guards and lookups reject unknown keys", () => {
    expect(isCameraKey("airway_overview")).toBe(true);
    expect(isCameraKey("teaching_lifecycle")).toBe(true);
    expect(isCameraKey("unknown_camera")).toBe(false);
    expect(isCameraKey(42)).toBe(false);
    expect(() => getCameraPreset("nope" as CameraKey)).toThrow(RangeError);
  });
});

describe("formatPhysicalSpanNm", () => {
  it("formats mm, µm and nm spans while keeping the spec's micro sign", () => {
    expect(formatPhysicalSpanNm(2000000)).toBe("2 mm");
    expect(formatPhysicalSpanNm(1500000)).toBe("1.5 mm");
    expect(formatPhysicalSpanNm(500000)).toBe("0.5 mm");
    expect(formatPhysicalSpanNm(100000)).toBe("0.1 mm");
    expect(formatPhysicalSpanNm(99999)).toBe("99.999 µm");
    expect(formatPhysicalSpanNm(10000)).toBe("10 µm");
    expect(formatPhysicalSpanNm(2000)).toBe("2 µm");
    expect(formatPhysicalSpanNm(1000)).toBe("1 µm");
    expect(formatPhysicalSpanNm(500)).toBe("500 nm");
    expect(formatPhysicalSpanNm(100)).toBe("100 nm");
    expect(formatPhysicalSpanNm(65)).toBe("65 nm");
    expect(formatPhysicalSpanNm(20)).toBe("20 nm");
    expect(formatPhysicalSpanNm(0)).toBe("0 nm");
    expect(formatPhysicalSpanNm(10000).charCodeAt(3)).toBe(0xb5);
  });

  it("returns the conceptual-schematic label for null / undefined / non-finite", () => {
    const conceptual = "Conceptual - not to physical scale";
    expect(formatPhysicalSpanNm(null)).toBe(conceptual);
    expect(formatPhysicalSpanNm(undefined)).toBe(conceptual);
    expect(formatPhysicalSpanNm(Number.NaN)).toBe(conceptual);
    expect(formatPhysicalSpanNm(Number.POSITIVE_INFINITY)).toBe(conceptual);
    expect(formatPhysicalSpanNm(-5)).toBe(conceptual);
  });

  it("every scale stop label matches the formatter", () => {
    for (const stop of SCALE_STOPS) {
      expect(stop.physicalSpanLabel).toBe(formatPhysicalSpanNm(stop.physicalSpanNm));
    }
  });
});

describe("cameraFovDeg validation", () => {
  it("rejects non-positive or non-finite lens values", () => {
    expect(() => cameraFovDeg(0)).toThrow(RangeError);
    expect(() => cameraFovDeg(-36)).toThrow(RangeError);
    expect(() => cameraFovDeg(Number.NaN)).toThrow(RangeError);
    expect(() => cameraFovDeg(Number.POSITIVE_INFINITY)).toThrow(RangeError);
  });
});

describe("inspection items and scene spec", () => {
  it("exposes all inspection items from shared/scene_spec.json in order", () => {
    expect(INSPECTION_ITEMS).toHaveLength(raw.inspectionItems.length);
    expect(INSPECTION_ITEMS).toHaveLength(14);
    expect(INSPECTION_ITEMS.map((item) => item.id)).toEqual(
      raw.inspectionItems.map((item) => item.id),
    );
    expect(INSPECTION_IDS).toEqual(INSPECTION_ITEMS.map((item) => item.id));
    expect(INSPECTION_IDS).toContain("capsid");
    expect(INSPECTION_IDS).toContain("fibres");
    expect(INSPECTION_IDS).toContain("pili");
    expect(INSPECTION_IDS).toContain("matrix");
  });

  it("getInspectionItem returns the typed item or undefined", () => {
    const capsid = getInspectionItem("capsid");
    expect(capsid).toBeDefined();
    expect(capsid!.label).toBe("Icosahedral capsid (gp32)");
    expect(capsid!.group).toBe("luz19");
    expect(capsid!.provenance).toBe("Observed structure");
    expect(capsid!.summary).toMatch(/63\.6-66\.8 nm/);
    expect(getInspectionItem("does_not_exist")).toBeUndefined();
  });

  it("re-exports the project identity from the spec", () => {
    expect(SCENE_SPEC.projectTitle).toBe("THE PHAGE FRONTIER");
    expect(SCENE_SPEC.subtitle).toBe("A Living Journey Through Targeted Bacterial Therapy");
    expect(SCENE_SPEC.seed).toBe(20261219);
    expect(raw.projectTitle).toBe(SCENE_SPEC.projectTitle);
    expect(raw.subtitle).toBe(SCENE_SPEC.subtitle);
    expect(SCENE_SPEC.axisConvention).toMatch(/sensor_height 24 mm/);
  });
});
