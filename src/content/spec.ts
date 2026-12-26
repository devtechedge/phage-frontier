/**
 * Typed access to the single source of truth for the exhibit:
 *   shared/scene_spec.json   - zones, cameras, inspection items, scale stops
 *   shared/clinical_evidence.json - clinical copy, caveats, disclaimers
 *
 * Nothing in this file invents scientific copy; every user-visible claim is
 * read from the shared specs (or from the simulator, which is parity-tested
 * against the same data).
 */
import sceneSpecJson from "../../shared/scene_spec.json";
import clinicalEvidenceJson from "../../shared/clinical_evidence.json";

export type ZoneId = "airway" | "biofilm" | "molecular" | "pathway";
export type AssetZoneId = ZoneId | "teaching";

export interface ZoneSpec {
  id: string;
  label: string;
  scaleUnitLabel: string;
  nmPerUnit: number | null;
  worldOriginBl: [number, number, number];
  scaleStopNm: number | null;
  scaleBarPhysicalNm: number | null;
  scaleBarLabel: string;
}

export interface CameraSpec {
  key: string;
  shortcut: string;
  label: string;
  zone: ZoneId;
  lensMm: number;
  pos_bl: [number, number, number];
  target_bl: [number, number, number];
  apertureFstop: number;
  description: string;
}

export interface InspectionItem {
  id: string;
  label: string;
  group: "luz19" | "bacterium" | "biofilm";
  provenance: string;
  summary: string;
  sourceKey: string;
}

export interface ScaleStopSpec {
  id: string;
  label: string;
  unitLabel: string;
  physicalSpanNm: number | null;
  zone: ZoneId;
  cameraKey: string;
  conceptual?: boolean;
}

export interface SceneSpec {
  projectTitle: string;
  subtitle: string;
  seed: number;
  axisConvention: string;
  zones: Record<ZoneId, ZoneSpec>;
  bacterium: {
    species: string;
    widthNm: number;
    lengthNm: number;
    widthRangeNm: number[];
    lengthRangeNm: number[];
    outerMembraneThicknessNm: number;
    periplasmThicknessNm: number;
    peptidoglycanThicknessNm: number;
    innerMembraneThicknessNm: number;
  };
  luz19: {
    family: string;
    subfamily: string;
    genus: string;
    species: string;
    genomeBp: number;
    genomeAccession: string;
    strictlyLytic: boolean;
    hasContractileSheath: boolean;
    tailArchitecture: string;
    fibresCount: number;
    capsidOuterDiameterApproxNm: number;
    tailAssemblyFromAdaptorStartToTipNm: number;
    explodeLocal?: {
      rootLiftWorldZ: number;
      rootReferenceDockU: number;
      offsetsBl: Record<string, [number, number, number]>;
    };
  };
  cameras: CameraSpec[];
  inspectionItems: InspectionItem[];
  scaleStops: ScaleStopSpec[];
  anchors: {
    airway: Record<string, [number, number, number]>;
    molecular: {
      bacteriumCenterlineZ: number;
      bacteriumRadius: number;
      bacteriumHalfLength: number;
      dockingSurfaceContact: [number, number, number];
      polarPilusPores: [number, number][];
      teachingBacteriumCenter: [number, number, number];
    };
  };
}

export interface Citation {
  label: string;
  doi?: string;
  url: string;
}

export interface StructuralModelCard {
  title: string;
  taxonLineage: string;
  notes: string[];
  citations: Citation[];
  accessNote: string;
}

export interface ClinicalTrialCard {
  id: string;
  title: string;
  evidenceStage: string;
  citation: string;
  doi: string;
  url: string;
  pmcid?: string;
  registry: string;
  population: string;
  design: string;
  sampleSize: string;
  phagesUsed: string;
  route: string;
  reportedFindings: string[];
  limitations: string[];
}

export interface GuidelineCard {
  title: string;
  citation: string;
  doi: string;
  url: string;
  pmid: string;
  summary: string;
}

export interface PkPdNote {
  citation: string;
  url: string;
  summary: string;
}

export interface PathwayStep {
  step: number;
  title: string;
  detail: string;
  caveat: string;
}

export interface ClinicalEvidence {
  headlineSeparation: string;
  disclaimer: string;
  structuralModelCard: StructuralModelCard;
  clinicalTrials: ClinicalTrialCard[];
  guidelineCard: GuidelineCard;
  pkpdNote: PkPdNote;
  pathwaySteps: PathwayStep[];
  resistanceCaveat: string;
  biofilmCaveat: string;
  cocktailCaveats: string[];
  compatibilityExplanation: { compatible: string; nonCompatible: string };
  lyticTeachingDisclaimer: string;
  luizedVsGenericNote: string;
}

export const SCENE_SPEC = sceneSpecJson as unknown as SceneSpec;
export const CLINICAL = clinicalEvidenceJson as unknown as ClinicalEvidence;

export const PROJECT_TITLE = SCENE_SPEC.projectTitle;
export const PROJECT_SUBTITLE = SCENE_SPEC.subtitle;

export const ZONES: Record<ZoneId, ZoneSpec> = SCENE_SPEC.zones;
export const ZONE_IDS: ZoneId[] = ["airway", "biofilm", "molecular", "pathway"];

export const CAMERAS: CameraSpec[] = SCENE_SPEC.cameras;

export const CAMERA_BY_KEY: ReadonlyMap<string, CameraSpec> = new Map(
  CAMERAS.map((camera) => [camera.key, camera]),
);

export const INSPECTION_ITEMS: InspectionItem[] = SCENE_SPEC.inspectionItems;

export const INSPECTION_BY_ID: ReadonlyMap<string, InspectionItem> = new Map(
  INSPECTION_ITEMS.map((item) => [item.id, item]),
);

export const INSPECTION_GROUPS: { id: InspectionItem["group"]; label: string; note: string }[] = [
  { id: "luz19", label: "LUZ19 virion", note: "Structural model" },
  { id: "bacterium", label: "Bacterial envelope", note: "P. aeruginosa, 0.65 x 2.2 µm" },
  { id: "biofilm", label: "Biofilm", note: "Extracellular matrix" },
];

/** Scale navigator: the four spec stops plus the schematic clinical pathway stop. */
export const SCALE_STOPS: ScaleStopSpec[] = [
  ...SCENE_SPEC.scaleStops.map((stop) => ({ ...stop, conceptual: false })),
  {
    id: "pathway",
    label: "Pathway",
    unitLabel: "Schematic",
    physicalSpanNm: null,
    zone: "pathway",
    cameraKey: "therapeutic_pathway",
    conceptual: true,
  },
];

/** Preferred camera for each inspection item, and cameras where the item is already legible. */
export interface InspectionViewHint {
  preferredCamera: string;
  suitableCameras: string[];
}

export const INSPECTION_VIEW_HINTS: Record<string, InspectionViewHint> = {
  capsid: {
    preferredCamera: "phage_portrait",
    suitableCameras: ["phage_portrait", "exploded_molecular", "receptor_docking", "envelope_cross_section"],
  },
  decoration: {
    preferredCamera: "phage_portrait",
    suitableCameras: ["phage_portrait", "exploded_molecular", "receptor_docking", "envelope_cross_section"],
  },
  portal: {
    preferredCamera: "exploded_molecular",
    suitableCameras: ["exploded_molecular", "phage_portrait", "receptor_docking", "envelope_cross_section"],
  },
  adaptor: {
    preferredCamera: "exploded_molecular",
    suitableCameras: ["exploded_molecular", "envelope_cross_section", "phage_portrait"],
  },
  core: {
    preferredCamera: "exploded_molecular",
    suitableCameras: ["exploded_molecular", "envelope_cross_section", "receptor_docking"],
  },
  nozzle: {
    preferredCamera: "exploded_molecular",
    suitableCameras: ["exploded_molecular", "envelope_cross_section", "receptor_docking", "phage_portrait"],
  },
  channel: {
    preferredCamera: "exploded_molecular",
    suitableCameras: ["exploded_molecular", "envelope_cross_section", "receptor_docking"],
  },
  fibres: {
    preferredCamera: "receptor_docking",
    suitableCameras: ["receptor_docking", "phage_portrait", "envelope_cross_section", "exploded_molecular"],
  },
  dna: {
    preferredCamera: "exploded_molecular",
    suitableCameras: ["exploded_molecular", "envelope_cross_section", "receptor_docking"],
  },
  pili: {
    preferredCamera: "receptor_docking",
    suitableCameras: ["receptor_docking", "envelope_cross_section", "phage_portrait"],
  },
  outer_membrane: {
    preferredCamera: "envelope_cross_section",
    suitableCameras: ["envelope_cross_section", "receptor_docking", "phage_portrait"],
  },
  peptidoglycan: {
    preferredCamera: "envelope_cross_section",
    suitableCameras: ["envelope_cross_section", "receptor_docking"],
  },
  inner_membrane: {
    preferredCamera: "envelope_cross_section",
    suitableCameras: ["envelope_cross_section", "receptor_docking"],
  },
  matrix: {
    preferredCamera: "biofilm_surface",
    suitableCameras: ["biofilm_surface", "airway_overview"],
  },
};

/**
 * Story beat for each molecular camera: the docking progress at which that
 * camera was framed in the Blender timeline. When a preset is selected and the
 * current `u` is outside `range`, the docking progress moves to `u` so the
 * subject is in frame. Manual scrubbing is never blocked.
 */
export interface CameraBeat {
  u: number;
  range: [number, number];
}

export const CAMERA_BEATS: Record<string, CameraBeat> = {
  phage_portrait: { u: 0.48, range: [0.3, 0.72] },
  receptor_docking: { u: 0.56, range: [0.25, 0.85] },
  envelope_cross_section: { u: 1.0, range: [0.78, 1.0] },
  exploded_molecular: { u: 0.0, range: [0.0, 0.14] },
};

/** Source register for the `sourceKey` values used by inspection items. */
export interface SourceEntry {
  key: string;
  citation: string;
  detail: string;
  url: string;
}

export const SOURCES: Record<string, SourceEntry> = {
  luz19_cryoem: {
    key: "luz19_cryoem",
    citation: "Stefanik Sobotkova et al., Communications Biology, 18 Dec 2026",
    detail: "Cryo-EM / cryo-ET structures of Pseudomonas phage LUZ19 (PDB 9S9B, 9SYS, 28SD, 9S5J, 9SFN, 9SFD, 9S0Y).",
    url: "https://www.nature.com/articles/s42003-026-11479-z",
  },
  luz19_paper_abstract: {
    key: "luz19_paper_abstract",
    citation: "Stefanik Sobotkova et al., Communications Biology, 18 Dec 2026 (abstract)",
    detail: "Abstract-level description of distal-fibre binding to type IV pili, polar attachment and ejected core channel formation.",
    url: "https://www.nature.com/articles/s42003-026-11479-z",
  },
  genbank_luz19: {
    key: "genbank_luz19",
    citation: "GenBank NC_010326.1 (Pseudomonas phage LUZ19, 43,548 bp)",
    detail: "Genome length and accession for the packaged dsDNA model.",
    url: "https://www.ncbi.nlm.nih.gov/nuccore/NC_010326.1",
  },
  gram_neg_envelope: {
    key: "gram_neg_envelope",
    citation: "Established Gram-negative envelope biology",
    detail: "Layered outer membrane, periplasm, peptidoglycan and inner membrane of P. aeruginosa.",
    url: "https://www.nature.com/articles/s42003-026-11479-z",
  },
  cf_biofilm_review: {
    key: "cf_biofilm_review",
    citation: "Phage pharmacokinetics/pharmacodynamics and translation review, Clinical Microbiology Reviews, 2024",
    detail: "Matrix access, receptor availability, host range and resistance are context-dependent; density controls are conceptual.",
    url: "https://pmc.ncbi.nlm.nih.gov/articles/PMC11391690/",
  },
};

export const SOURCE_BY_KEY: ReadonlyMap<string, SourceEntry> = new Map(
  Object.values(SOURCES).map((source) => [source.key, source]),
);

/**
 * Blender local (Z-up) -> three.js glTF (Y-up) conversion used by the exported GLBs:
 *   glTF (x, y, z) = Blender (x, z, -y)
 */
export function blenderToThree(v: readonly [number, number, number]): [number, number, number] {
  return [v[0], v[2], -v[1]];
}

/** three.js vertical FOV in degrees for a Blender camera with a 24 mm vertical sensor. */
export function fovFromLens(lensMm: number): number {
  return (2 * Math.atan(12 / lensMm) * 180) / Math.PI;
}

/** Physical span of the active zone scale bar, in nanometres (null for schematic zones). */
export function scaleBarNmForZone(zone: ZoneId): number | null {
  const spec = ZONES[zone];
  return spec.scaleBarPhysicalNm ?? null;
}
