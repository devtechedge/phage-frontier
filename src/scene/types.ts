import type * as THREE from "three";
import type { GLTF } from "three/examples/jsm/loaders/GLTFLoader.js";
import type { AssetZoneId, ZoneId } from "../content/spec";

export type AssetStatus = "idle" | "loading" | "loaded" | "fallback" | "error";

/** Runtime state of one GLB asset (airway, biofilm, molecular, pathway, teaching). */
export interface AssetEntry {
  id: AssetZoneId;
  file: string;
  status: AssetStatus;
  loadedBytes: number;
  totalBytes: number | null;
  error: string | null;
  nodes: number;
  meshes: number;
  triangles: number;
  source: "glb" | "placeholder" | "none";
  usedFallback: boolean;
  manifest?: {
    bytes?: number;
    sha256?: string;
    nodes?: number;
    triangles?: number;
  };
}

/** A zone as it exists in the three.js world. */
export interface ZoneRuntime {
  id: AssetZoneId;
  /** Container added to the three.js scene; visibility toggled by the active zone. */
  group: THREE.Group;
  /** Loaded GLB scene (null when a procedural placeholder was built). */
  gltf: GLTF | null;
  status: "loaded" | "fallback";
  nodes: number;
  meshes: number;
  triangles: number;
  createdFallback: boolean;
  file: string;
}

/** Normalised docking state the renderer consumes (a subset of the sim's DockingState). */
export interface DockingVisualState {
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
  originLocal: [number, number, number];
  rotEulerLocal: [number, number, number];
  stageIndex: number;
  stageLabel: string;
  productiveDocking: boolean;
  phase: string;
}

/** Normalised generic lytic-cycle weights the renderer consumes. */
export interface LyticVisualState {
  u: number;
  stageIndex: number;
  stageLabel: string;
  adsorption: number;
  genomeEntry: number;
  synthesis: number;
  assembly: number;
  lysis: number;
  release: number;
}

export interface ZoneStats {
  id: AssetZoneId;
  status: AssetStatus;
  source: "glb" | "placeholder" | "none";
  file: string;
  nodes: number;
  meshes: number;
  triangles: number;
  error: string | null;
  loadedBytes: number;
  totalBytes: number | null;
}

export interface SceneInfo {
  webgl: boolean;
  webglRenderer: string;
  activeZone: ZoneId;
  visibleZones: string[];
  activeCamera: string;
  cameraPosition: [number, number, number];
  cameraTarget: [number, number, number];
  cameraFov: number;
  cameraDistance: number;
  flying: boolean;
  assets: Record<AssetZoneId, ZoneStats>;
  inspection: {
    selected: string | null;
    highlightedMeshes: number;
    dimmedMeshes: number;
    matchedIds: string[];
    available: boolean;
  };
  luz19: {
    rootFound: boolean;
    rootSource: "glb" | "fallback" | "none";
    position: [number, number, number] | null;
    quaternion: [number, number, number, number] | null;
    fibres: number;
    morphTargets: string[];
    dnaPacked: boolean;
    dnaDelivery: boolean;
    coreChannel: boolean;
    cocktailNodes: number;
    piliFull: boolean;
    piliReduced: boolean;
    exploded: boolean;
  };
  lytic: {
    active: boolean;
    teachingNodes: number;
    teachingSource: "glb" | "fallback" | "none";
    molecularContentHidden: boolean;
  };
  labels: {
    enabled: boolean;
    total: number;
    visible: number;
  };
  frames: number;
  fps: number;
}
