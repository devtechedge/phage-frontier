/**
 * THE PHAGE FRONTIER - centralised web material library.
 *
 * The Blender materials (blender/materials.py) are procedural Principled node
 * graphs: micro-bump noise, roughness variation, sub-surface scattering,
 * clearcoat and transmission cannot be represented in glTF. The exporter
 * flattens them to baseColor / roughness / emissive (+ alpha blend for gels),
 * which is why the raw GLBs look like uniformly satin plastic in Three.js.
 *
 * This module restores a coherent, physically-motivated response per material
 * family by upgrading every loaded GLB material to `THREE.MeshPhysicalMaterial`,
 * keyed by material name and refined by the node's exported `pf_inspect` /
 * `pf_category` extras. Nothing here is a per-mesh override: every value lives
 * in the tables below, and materials are shared across meshes and zones.
 *
 * Design rules:
 *  - Base colours stay authoritative in the glTF (Blender `pf_base_color`);
 *    only optical response (roughness / metalness / clearcoat / sheen / ior /
 *    emissive / envMapIntensity / transparency) is layered on top.
 *  - Protein stays satin-matte: subtle clearcoat only, soft sheen, never a
 *    pearl / toy gloss.
 *  - Wet host surfaces (LPS, inner membrane, epithelium, mucus) get clearcoat
 *    and a higher environment response; fibrous / gel structures stay matte
 *    or translucent.
 *  - No textures are generated or fetched: the exhibit must remain free of
 *    external texture requests and works from the static GLBs alone.
 *  - Vertex colours: when a mesh carries glTF COLOR_0 (the biofilm rod `Col`
 *    attribute), `vertexColors` is enabled and glTF's `baseColorFactor *
 *    COLOR_0` product yields the per-rod tint. The export pipeline writes a
 *    white baseColorFactor for that material so the tint is not multiplied
 *    twice (scripts/blender_task.py `_flatten_materials`).
 *  - A deterministic quality tier selects how much of the physical layer is
 *    enabled so software/constrained devices keep the exhibit responsive.
 *
 * Applied before InspectionController.indexGroup() so inspection caches see
 * the upgraded materials and highlight/dim clones derive from them.
 */
import * as THREE from "three";
import { resolveInspectId } from "./InspectionController";
import type { AssetZoneId } from "../content/spec";

export type MaterialQualityTier = "high" | "reduced";

export type MaterialFamily =
  | "virion_capsid"
  | "virion_decoration"
  | "virion_portal"
  | "virion_adaptor"
  | "virion_core"
  | "virion_tail"
  | "virion_tail_channel"
  | "virion_fibre"
  | "virion_genome"
  | "host_outer_membrane"
  | "host_peptidoglycan"
  | "host_inner_membrane"
  | "host_cytoplasm"
  | "host_pilus"
  | "airway_tissue"
  | "airway_mucus"
  | "airway_rod"
  | "pathway_colony"
  | "pathway_board"
  | "teaching_schematic"
  | "biofilm_rod"
  | "biofilm_matrix"
  | "biofilm_matrix_strands"
  | "biofilm_filament";

/**
 * The physical description of one material. Every GLB material name that can
 * be exported from the Blender library has an entry (including materials that
 * are only present in the full library / future re-exports).
 */
export interface MaterialSpec {
  family: MaterialFamily;
  /** Base roughness. Mattes are >= 0.55, wet surfaces <= 0.3. */
  roughness: number;
  metalness: number;
  /** Clearcoat weight (0..1). Only applied on the `high` tier. */
  clearcoat?: number;
  clearcoatRoughness?: number;
  /** Sheen weight (0..1). Only applied on the `high` tier. */
  sheen?: number;
  sheenRoughness?: number;
  sheenColor?: string;
  /** Index of refraction for the dielectric specular lobe. */
  ior?: number;
  /** Emissive colour (sRGB hex) and strength. */
  emissive?: string;
  emissiveIntensity?: number;
  /** Multiplier applied to the PMREM environment map. */
  envMapIntensity?: number;
  /** Dielectric specular intensity (0..1). */
  specularIntensity?: number;
  /** Explicit alpha / blend overrides. */
  opacity?: number;
  transparent?: boolean;
  depthWrite?: boolean;
  side?: "front" | "double";
  /** Base colour used when the mesh has no COLOR_0 attribute. */
  fallbackColor?: string;
}

export interface MaterialContext {
  zone: AssetZoneId | "unknown";
  inspectId: string | null;
  category: string | null;
  meshName: string;
}

export interface MaterialSpecOverride {
  /** Applies when resolveInspectId(mesh) equals this value ("none" = no inspect id). */
  whenInspect?: string;
  /** Applies when the mesh / nearest ancestor pf_category equals this value. */
  whenCategory?: string;
  variant: string;
  spec: Partial<MaterialSpec>;
}

/** Source Blender material -> runtime physical response. Keep grouped by family. */
export const MATERIAL_SPECS: Readonly<Record<string, MaterialSpec>> = {
  // ---------------------------------------------------------------------------
  // LUZ19 virion (molecular.glb) - protein, satin not glossy.
  // ---------------------------------------------------------------------------
  M_LUZ19_Capsid_gp32: {
    // 420 gp32 subunits: pale protein shell. Moderate roughness, subtle coat, soft sheen.
    family: "virion_capsid",
    roughness: 0.42,
    metalness: 0,
    clearcoat: 0.22,
    clearcoatRoughness: 0.34,
    sheen: 0.36,
    sheenRoughness: 0.68,
    sheenColor: "#d8ece6",
    ior: 1.46,
    envMapIntensity: 1.32,
    specularIntensity: 0.92,
  },
  M_LUZ19_Decor_gp48: {
    // Head decoration knobs: the palest, softest protein.
    family: "virion_decoration",
    roughness: 0.5,
    metalness: 0,
    clearcoat: 0.16,
    clearcoatRoughness: 0.42,
    sheen: 0.42,
    sheenRoughness: 0.74,
    sheenColor: "#e8f5e6",
    ior: 1.45,
    envMapIntensity: 1.24,
    specularIntensity: 0.9,
  },
  M_LUZ19_Decor_gp47: {
    family: "virion_decoration",
    roughness: 0.54,
    metalness: 0,
    clearcoat: 0.14,
    clearcoatRoughness: 0.44,
    sheen: 0.4,
    sheenRoughness: 0.76,
    sheenColor: "#fff2da",
    ior: 1.45,
    envMapIntensity: 1.2,
    specularIntensity: 0.9,
  },
  M_LUZ19_Portal_gp30: {
    // Dodecameric portal: warmer and noticeably more polished than the capsid.
    family: "virion_portal",
    roughness: 0.3,
    metalness: 0,
    clearcoat: 0.42,
    clearcoatRoughness: 0.2,
    sheen: 0.2,
    sheenRoughness: 0.58,
    sheenColor: "#ffe0b5",
    ior: 1.48,
    envMapIntensity: 1.45,
    specularIntensity: 1,
  },
  M_LUZ19_Adaptor_gp33: {
    family: "virion_adaptor",
    roughness: 0.34,
    metalness: 0,
    clearcoat: 0.34,
    clearcoatRoughness: 0.24,
    sheen: 0.18,
    sheenRoughness: 0.64,
    sheenColor: "#ffe8c4",
    ior: 1.48,
    envMapIntensity: 1.38,
    specularIntensity: 0.98,
  },
  M_LUZ19_Core_Scaffold_gp35: {
    // Internal ejection core: clay/terracotta, matte with a faint warm ember.
    family: "virion_core",
    roughness: 0.56,
    metalness: 0,
    clearcoat: 0.12,
    clearcoatRoughness: 0.38,
    sheen: 0.26,
    sheenRoughness: 0.72,
    sheenColor: "#f6c9b0",
    ior: 1.44,
    envMapIntensity: 1.14,
    specularIntensity: 0.86,
  },
  M_LUZ19_Core_Middle_gp36: {
    family: "virion_core",
    roughness: 0.5,
    metalness: 0,
    clearcoat: 0.16,
    clearcoatRoughness: 0.34,
    sheen: 0.28,
    sheenRoughness: 0.7,
    sheenColor: "#f8c5a6",
    ior: 1.45,
    envMapIntensity: 1.18,
    emissive: "#2a140b",
    emissiveIntensity: 0.22,
  },
  M_LUZ19_Core_Cap_gp37: {
    family: "virion_core",
    roughness: 0.44,
    metalness: 0,
    clearcoat: 0.22,
    clearcoatRoughness: 0.3,
    sheen: 0.28,
    sheenRoughness: 0.68,
    sheenColor: "#f6bca1",
    ior: 1.46,
    envMapIntensity: 1.24,
    emissive: "#2c120a",
    emissiveIntensity: 0.28,
  },
  M_LUZ19_Nozzle_gp34: {
    // Short non-contractile tail: cool steel-blue satin.
    family: "virion_tail",
    roughness: 0.27,
    metalness: 0,
    clearcoat: 0.46,
    clearcoatRoughness: 0.18,
    sheen: 0.18,
    sheenRoughness: 0.58,
    sheenColor: "#d6e6f5",
    ior: 1.48,
    envMapIntensity: 1.5,
    specularIntensity: 1,
  },
  M_LUZ19_Crown_gp38: {
    family: "virion_tail",
    roughness: 0.31,
    metalness: 0,
    clearcoat: 0.38,
    clearcoatRoughness: 0.22,
    sheen: 0.2,
    sheenRoughness: 0.6,
    sheenColor: "#ffe7c8",
    ior: 1.47,
    envMapIntensity: 1.42,
    specularIntensity: 1,
  },
  M_LUZ19_Channel_gp29: {
    // Tail channel: deepest teal, a hint of cold emission to separate it from the crown.
    family: "virion_tail_channel",
    roughness: 0.24,
    metalness: 0,
    clearcoat: 0.36,
    clearcoatRoughness: 0.18,
    sheen: 0.16,
    sheenRoughness: 0.58,
    sheenColor: "#a9e0e6",
    ior: 1.47,
    envMapIntensity: 1.55,
    emissive: "#062226",
    emissiveIntensity: 0.5,
  },
  M_LUZ19_Fibre_Protein: {
    // Slender fibres: matte protein, no gloss so they read as thin filaments.
    family: "virion_fibre",
    roughness: 0.72,
    metalness: 0,
    clearcoat: 0,
    sheen: 0.3,
    sheenRoughness: 0.82,
    sheenColor: "#f4f1e6",
    ior: 1.44,
    envMapIntensity: 0.98,
    specularIntensity: 0.8,
  },
  M_LUZ19_Fibre_DistalTip: {
    family: "virion_fibre",
    roughness: 0.66,
    metalness: 0,
    clearcoat: 0.05,
    clearcoatRoughness: 0.5,
    sheen: 0.32,
    sheenRoughness: 0.8,
    sheenColor: "#f7e8cf",
    ior: 1.44,
    envMapIntensity: 1.04,
    specularIntensity: 0.82,
  },
  M_DNA_Genome: {
    // Packaged dsDNA: restrained warm amber emission, never neon.
    family: "virion_genome",
    roughness: 0.4,
    metalness: 0,
    clearcoat: 0.24,
    clearcoatRoughness: 0.3,
    sheen: 0.2,
    sheenRoughness: 0.68,
    sheenColor: "#ffe2a8",
    ior: 1.47,
    envMapIntensity: 1.06,
    emissive: "#f0a63c",
    emissiveIntensity: 0.42,
  },

  // ---------------------------------------------------------------------------
  // Host Gram-negative envelope (molecular.glb, pathway.glb, teaching.glb)
  // ---------------------------------------------------------------------------
  M_OuterMembrane_LPS: {
    // Wet LPS leaflet: the wettest host surface - strong clearcoat + environment.
    family: "host_outer_membrane",
    roughness: 0.2,
    metalness: 0,
    clearcoat: 0.82,
    clearcoatRoughness: 0.1,
    sheen: 0.2,
    sheenRoughness: 0.58,
    sheenColor: "#d9e8cf",
    ior: 1.47,
    envMapIntensity: 1.75,
    specularIntensity: 1,
  },
  M_OuterMembrane_CutFace: {
    // Raw cut edge of the membrane: drier, matte, no wet gloss.
    family: "host_outer_membrane",
    roughness: 0.52,
    metalness: 0,
    clearcoat: 0.16,
    clearcoatRoughness: 0.4,
    sheen: 0.2,
    sheenRoughness: 0.7,
    sheenColor: "#e2ead3",
    ior: 1.46,
    envMapIntensity: 1.08,
    specularIntensity: 0.9,
  },
  M_OuterMembrane_Porin: {
    // Porin barrels: smoother and crisper than the surrounding bilayer.
    family: "host_outer_membrane",
    roughness: 0.3,
    metalness: 0,
    clearcoat: 0.62,
    clearcoatRoughness: 0.14,
    sheen: 0.16,
    sheenRoughness: 0.6,
    sheenColor: "#d9e8cf",
    ior: 1.47,
    envMapIntensity: 1.62,
    specularIntensity: 1,
  },
  M_Peptidoglycan: {
    // Sacculus: matte mesh with pronounced soft sheen, deliberately not wet.
    family: "host_peptidoglycan",
    roughness: 0.58,
    metalness: 0,
    clearcoat: 0.2,
    clearcoatRoughness: 0.36,
    sheen: 0.46,
    sheenRoughness: 0.72,
    sheenColor: "#f2ead2",
    ior: 1.46,
    envMapIntensity: 1.15,
    specularIntensity: 0.92,
  },
  M_InnerMembrane: {
    // Phospholipid bilayer: smooth, wet, warm - distinct from the LPS leaflet.
    family: "host_inner_membrane",
    roughness: 0.2,
    metalness: 0,
    clearcoat: 0.74,
    clearcoatRoughness: 0.1,
    sheen: 0.26,
    sheenRoughness: 0.55,
    sheenColor: "#ffe8c9",
    ior: 1.46,
    envMapIntensity: 1.72,
    specularIntensity: 1,
  },
  M_InnerMembrane_CutFace: {
    family: "host_inner_membrane",
    roughness: 0.5,
    metalness: 0,
    clearcoat: 0.2,
    clearcoatRoughness: 0.36,
    sheen: 0.24,
    sheenRoughness: 0.65,
    sheenColor: "#ffe8c9",
    ior: 1.45,
    envMapIntensity: 1.12,
    specularIntensity: 0.9,
  },
  M_Cytoplasm: {
    family: "host_cytoplasm",
    roughness: 0.64,
    metalness: 0,
    clearcoat: 0.06,
    clearcoatRoughness: 0.5,
    sheen: 0.36,
    sheenRoughness: 0.78,
    sheenColor: "#dccdaa",
    ior: 1.42,
    envMapIntensity: 0.9,
    specularIntensity: 0.78,
  },
  M_Ribosome: {
    family: "host_cytoplasm",
    roughness: 0.68,
    metalness: 0,
    clearcoat: 0.05,
    clearcoatRoughness: 0.5,
    sheen: 0.26,
    sheenRoughness: 0.8,
    sheenColor: "#f0e9d4",
    ior: 1.44,
    envMapIntensity: 0.9,
    specularIntensity: 0.78,
  },
  M_Periplasmic_Space: {
    family: "host_cytoplasm",
    roughness: 0.3,
    metalness: 0,
    clearcoat: 0.4,
    clearcoatRoughness: 0.2,
    sheen: 0.28,
    sheenRoughness: 0.6,
    sheenColor: "#f1e8c8",
    ior: 1.38,
    envMapIntensity: 1.25,
    transparent: true,
    depthWrite: false,
  },
  M_TypeIV_Pilus: {
    // Slender receptor filaments: matte protein, soft sheen.
    family: "host_pilus",
    roughness: 0.66,
    metalness: 0,
    clearcoat: 0.05,
    clearcoatRoughness: 0.5,
    sheen: 0.3,
    sheenRoughness: 0.8,
    sheenColor: "#f6efdc",
    ior: 1.44,
    envMapIntensity: 0.98,
    specularIntensity: 0.84,
  },
  M_Altered_Pilus_Receptor: {
    family: "host_pilus",
    roughness: 0.68,
    metalness: 0,
    clearcoat: 0.04,
    clearcoatRoughness: 0.5,
    sheen: 0.26,
    sheenRoughness: 0.8,
    sheenColor: "#f0dfe2",
    ior: 1.44,
    envMapIntensity: 0.95,
    specularIntensity: 0.82,
  },
  M_Secretin_Pore: {
    family: "host_pilus",
    roughness: 0.32,
    metalness: 0,
    clearcoat: 0.36,
    clearcoatRoughness: 0.22,
    sheen: 0.16,
    sheenRoughness: 0.6,
    sheenColor: "#ffe4bd",
    ior: 1.47,
    envMapIntensity: 1.38,
    specularIntensity: 0.96,
  },

  // ---------------------------------------------------------------------------
  // Biofilm (biofilm.glb, airway.glb)
  // ---------------------------------------------------------------------------
  M_Bacteria_Rod: {
    // Vertex-tinted rods. COLOR_0 (Blender `Col`, linear) * white baseColorFactor.
    // If a mesh ever lacks COLOR_0, fall back to the Blender pf_base_color olive.
    family: "biofilm_rod",
    roughness: 0.44,
    metalness: 0,
    clearcoat: 0.3,
    clearcoatRoughness: 0.28,
    sheen: 0.3,
    sheenRoughness: 0.7,
    sheenColor: "#cfe3cd",
    ior: 1.45,
    envMapIntensity: 1.22,
    specularIntensity: 0.92,
    fallbackColor: "#7b9089",
  },
  M_Biofilm_Matrix: {
    // Hydrated EPS gel: translucent alpha + low roughness + clearcoat (no transmission pass).
    family: "biofilm_matrix",
    roughness: 0.08,
    metalness: 0,
    clearcoat: 0.52,
    clearcoatRoughness: 0.1,
    sheen: 0.34,
    sheenRoughness: 0.55,
    sheenColor: "#e9e3b6",
    ior: 1.34,
    envMapIntensity: 1.45,
    transparent: true,
    depthWrite: false,
  },
  M_Biofilm_Matrix_Concept: {
    family: "biofilm_matrix",
    roughness: 0.1,
    metalness: 0,
    clearcoat: 0.46,
    clearcoatRoughness: 0.12,
    sheen: 0.34,
    sheenRoughness: 0.55,
    sheenColor: "#e9e3b6",
    ior: 1.34,
    envMapIntensity: 1.4,
    transparent: true,
    depthWrite: false,
  },
  M_Mucus_Gel: {
    // Airway mucus blanket / biofilm substratum: translucent, wet, warm.
    family: "airway_mucus",
    roughness: 0.05,
    metalness: 0,
    clearcoat: 0.72,
    clearcoatRoughness: 0.06,
    sheen: 0.38,
    sheenRoughness: 0.5,
    sheenColor: "#fff0c9",
    ior: 1.36,
    envMapIntensity: 1.65,
    transparent: true,
    depthWrite: false,
  },
  M_Flagellum: {
    // Flagella are matte protein filaments when they carry the pili inspect id;
    // the `matrix` override below turns EPS bridging strands into hydrated strands.
    family: "biofilm_filament",
    roughness: 0.7,
    metalness: 0,
    clearcoat: 0,
    sheen: 0.28,
    sheenRoughness: 0.82,
    sheenColor: "#e4e8df",
    ior: 1.44,
    envMapIntensity: 0.96,
    specularIntensity: 0.8,
  },
  M_Biofilm_EPS_Sheet: {
    // Hydrated EPS sheets between microcolonies: translucent gel, matte-ish with a wet coat.
    family: "biofilm_matrix",
    roughness: 0.2,
    metalness: 0,
    clearcoat: 0.36,
    clearcoatRoughness: 0.16,
    sheen: 0.34,
    sheenRoughness: 0.56,
    sheenColor: "#e9e3b6",
    ior: 1.35,
    envMapIntensity: 1.42,
    transparent: true,
    depthWrite: false,
  },
  M_Biofilm_EPS_Socket: {
    // Denser EPS sockets / collar rims around the colony domes: the least translucent gel.
    family: "biofilm_matrix",
    roughness: 0.3,
    metalness: 0,
    clearcoat: 0.26,
    clearcoatRoughness: 0.22,
    sheen: 0.28,
    sheenRoughness: 0.6,
    sheenColor: "#e2e3bd",
    ior: 1.37,
    envMapIntensity: 1.32,
    transparent: true,
    depthWrite: false,
  },
  M_Biofilm_EPS_Strand: {
    // Viscoelastic EPS strands bridging domes and channels.
    family: "biofilm_matrix_strands",
    roughness: 0.24,
    metalness: 0,
    clearcoat: 0.34,
    clearcoatRoughness: 0.18,
    sheen: 0.34,
    sheenRoughness: 0.58,
    sheenColor: "#e9e3b6",
    ior: 1.36,
    envMapIntensity: 1.38,
    transparent: true,
    depthWrite: false,
  },
  M_Biofilm_EPS_Fibril: {
    // Fine EPS fibrils: the palest, driest translucent strands.
    family: "biofilm_matrix_strands",
    roughness: 0.26,
    metalness: 0,
    clearcoat: 0.32,
    clearcoatRoughness: 0.2,
    sheen: 0.32,
    sheenRoughness: 0.6,
    sheenColor: "#eae4ba",
    ior: 1.36,
    envMapIntensity: 1.36,
    transparent: true,
    depthWrite: false,
  },
  M_Biofilm_Substratum_Hydrated: {
    // Mucus substratum the colonies sit on: wet amber film, opaque per the export.
    family: "biofilm_matrix",
    roughness: 0.3,
    metalness: 0,
    clearcoat: 0.42,
    clearcoatRoughness: 0.24,
    sheen: 0.26,
    sheenRoughness: 0.6,
    sheenColor: "#e6d7b4",
    ior: 1.36,
    envMapIntensity: 1.32,
    specularIntensity: 0.96,
  },

  // ---------------------------------------------------------------------------
  // Airway tissue (airway.glb)
  // ---------------------------------------------------------------------------
  M_Epithelium_Wet: {
    family: "airway_tissue",
    roughness: 0.22,
    metalness: 0,
    clearcoat: 0.74,
    clearcoatRoughness: 0.08,
    sheen: 0.3,
    sheenRoughness: 0.58,
    sheenColor: "#ffd9c8",
    ior: 1.4,
    envMapIntensity: 1.55,
    specularIntensity: 1,
  },
  M_Epithelium_CutEdge: {
    family: "airway_tissue",
    roughness: 0.5,
    metalness: 0,
    clearcoat: 0.22,
    clearcoatRoughness: 0.32,
    sheen: 0.22,
    sheenRoughness: 0.68,
    sheenColor: "#ffd0c0",
    ior: 1.4,
    envMapIntensity: 1.05,
    specularIntensity: 0.9,
  },
  M_Submucosa: {
    family: "airway_tissue",
    roughness: 0.56,
    metalness: 0,
    clearcoat: 0.16,
    clearcoatRoughness: 0.36,
    sheen: 0.26,
    sheenRoughness: 0.72,
    sheenColor: "#f2d5c0",
    ior: 1.4,
    envMapIntensity: 1.02,
    specularIntensity: 0.88,
  },
  M_Submucosa_CutEdge: {
    // Ivory-peach cut face of the submucosa: drier than the wet surface, no coat gloss.
    family: "airway_tissue",
    roughness: 0.46,
    metalness: 0,
    clearcoat: 0.2,
    clearcoatRoughness: 0.34,
    sheen: 0.22,
    sheenRoughness: 0.7,
    sheenColor: "#f6e2cc",
    ior: 1.4,
    envMapIntensity: 1.1,
    specularIntensity: 0.9,
  },
  M_SmoothMuscle: {
    family: "airway_tissue",
    roughness: 0.48,
    metalness: 0,
    clearcoat: 0.26,
    clearcoatRoughness: 0.3,
    sheen: 0.22,
    sheenRoughness: 0.68,
    sheenColor: "#ffd3c7",
    ior: 1.42,
    envMapIntensity: 1.1,
    specularIntensity: 0.92,
  },
  M_SmoothMuscle_CutEdge: {
    // Deep crimson cut face of the smooth-muscle band.
    family: "airway_tissue",
    roughness: 0.46,
    metalness: 0,
    clearcoat: 0.22,
    clearcoatRoughness: 0.32,
    sheen: 0.2,
    sheenRoughness: 0.68,
    sheenColor: "#ffd3c7",
    ior: 1.42,
    envMapIntensity: 1.14,
    specularIntensity: 0.92,
  },
  M_Goblet_Cell: {
    family: "airway_tissue",
    roughness: 0.18,
    metalness: 0,
    clearcoat: 0.7,
    clearcoatRoughness: 0.08,
    sheen: 0.32,
    sheenRoughness: 0.56,
    sheenColor: "#ffe8d4",
    ior: 1.4,
    envMapIntensity: 1.6,
    specularIntensity: 1,
  },
  M_Cilia: {
    family: "airway_tissue",
    roughness: 0.26,
    metalness: 0,
    clearcoat: 0.46,
    clearcoatRoughness: 0.18,
    sheen: 0.38,
    sheenRoughness: 0.64,
    sheenColor: "#ffe8dc",
    ior: 1.42,
    envMapIntensity: 1.36,
    specularIntensity: 0.98,
  },
  M_Cilia_Macro_Illustrative: {
    // Illustrative macro fringe (~2 um thick, explicitly labelled in the UI): slightly
    // wetter and warmer than the true-scale cilia so the two levels read separately.
    family: "airway_tissue",
    roughness: 0.22,
    metalness: 0,
    clearcoat: 0.4,
    clearcoatRoughness: 0.16,
    sheen: 0.36,
    sheenRoughness: 0.62,
    sheenColor: "#ffe8dc",
    ior: 1.42,
    envMapIntensity: 1.36,
    specularIntensity: 0.98,
  },
  M_Neutrophil_Bg: {
    family: "airway_tissue",
    roughness: 0.44,
    metalness: 0,
    clearcoat: 0.3,
    clearcoatRoughness: 0.28,
    sheen: 0.32,
    sheenRoughness: 0.68,
    sheenColor: "#eed6da",
    ior: 1.4,
    envMapIntensity: 1.1,
    specularIntensity: 0.92,
  },
  M_Airway_Biofilm_Plaque: {
    family: "biofilm_rod",
    roughness: 0.36,
    metalness: 0,
    clearcoat: 0.42,
    clearcoatRoughness: 0.2,
    sheen: 0.26,
    sheenRoughness: 0.68,
    sheenColor: "#cfe0c6",
    ior: 1.44,
    envMapIntensity: 1.3,
    specularIntensity: 0.96,
  },
  M_Airway_Biofilm_EPS_Gel: {
    // Cool mint, glassy airway plaque sheath - deliberately distinct from warm mucus.
    family: "biofilm_matrix",
    roughness: 0.12,
    metalness: 0,
    clearcoat: 0.48,
    clearcoatRoughness: 0.12,
    sheen: 0.32,
    sheenRoughness: 0.54,
    sheenColor: "#e6f4ee",
    ior: 1.35,
    envMapIntensity: 1.5,
    transparent: true,
    depthWrite: false,
  },
  M_Mucus_Ridge_Gel: {
    // Raised mucus ridges on the airway blanket: the wettest, glossiest airway gel.
    family: "airway_mucus",
    roughness: 0.06,
    metalness: 0,
    clearcoat: 0.68,
    clearcoatRoughness: 0.07,
    sheen: 0.38,
    sheenRoughness: 0.5,
    sheenColor: "#fff0c9",
    ior: 1.36,
    envMapIntensity: 1.6,
    transparent: true,
    depthWrite: false,
  },
  M_Aerosol_Droplet: {
    // Nebulised carrier droplets: glassy water, not a fog ball.
    family: "airway_mucus",
    roughness: 0.02,
    metalness: 0,
    clearcoat: 1,
    clearcoatRoughness: 0.02,
    sheen: 0.12,
    sheenRoughness: 0.4,
    sheenColor: "#eefaff",
    ior: 1.333,
    envMapIntensity: 2,
    transparent: true,
    depthWrite: false,
  },

  // ---------------------------------------------------------------------------
  // Therapeutic pathway board (pathway.glb) - museum vitrine, not a wet surface.
  // ---------------------------------------------------------------------------
  M_Agar_Schematic: {
    family: "pathway_board",
    roughness: 0.64,
    metalness: 0,
    clearcoat: 0.14,
    clearcoatRoughness: 0.38,
    sheen: 0.18,
    sheenRoughness: 0.7,
    sheenColor: "#f1e6c8",
    ior: 1.45,
    envMapIntensity: 1.02,
    specularIntensity: 0.86,
  },
  M_Plaque_Alabaster: {
    family: "pathway_board",
    roughness: 0.42,
    metalness: 0,
    clearcoat: 0.38,
    clearcoatRoughness: 0.26,
    sheen: 0.16,
    sheenRoughness: 0.6,
    sheenColor: "#fff8ea",
    ior: 1.48,
    envMapIntensity: 1.24,
    specularIntensity: 0.98,
  },
  M_Text_Ink: {
    family: "pathway_board",
    roughness: 0.62,
    metalness: 0,
    clearcoat: 0.08,
    clearcoatRoughness: 0.5,
    sheen: 0.06,
    sheenRoughness: 0.7,
    sheenColor: "#c8d2da",
    ior: 1.5,
    envMapIntensity: 0.82,
    specularIntensity: 0.7,
  },
  M_Plinth_Basalt: {
    family: "pathway_board",
    roughness: 0.38,
    metalness: 0.06,
    clearcoat: 0.3,
    clearcoatRoughness: 0.3,
    sheen: 0.1,
    sheenRoughness: 0.6,
    sheenColor: "#aab6b8",
    ior: 1.5,
    envMapIntensity: 1.25,
    specularIntensity: 0.96,
  },
  M_Accent_Teal: {
    family: "pathway_board",
    roughness: 0.26,
    metalness: 0,
    clearcoat: 0.58,
    clearcoatRoughness: 0.14,
    sheen: 0.12,
    sheenRoughness: 0.55,
    sheenColor: "#cdeeee",
    ior: 1.48,
    envMapIntensity: 1.42,
    specularIntensity: 1,
  },
  M_Accent_Terracotta: {
    family: "pathway_board",
    roughness: 0.32,
    metalness: 0,
    clearcoat: 0.46,
    clearcoatRoughness: 0.18,
    sheen: 0.14,
    sheenRoughness: 0.58,
    sheenColor: "#ffe1d2",
    ior: 1.48,
    envMapIntensity: 1.32,
    specularIntensity: 1,
  },
  M_Plaque_Clear_Zone: {
    family: "pathway_board",
    roughness: 0.08,
    metalness: 0,
    clearcoat: 0.8,
    clearcoatRoughness: 0.08,
    sheen: 0.14,
    sheenRoughness: 0.5,
    sheenColor: "#fff7dc",
    ior: 1.36,
    envMapIntensity: 1.6,
    specularIntensity: 1,
    transparent: true,
    depthWrite: false,
  },

  // ---------------------------------------------------------------------------
  // Teaching cell + library-only materials (teaching.glb, overlays)
  // ---------------------------------------------------------------------------
  M_Teaching_Phage_Schematic: {
    family: "teaching_schematic",
    roughness: 0.38,
    metalness: 0,
    clearcoat: 0.3,
    clearcoatRoughness: 0.28,
    sheen: 0.28,
    sheenRoughness: 0.68,
    sheenColor: "#dff0ee",
    ior: 1.45,
    envMapIntensity: 1.24,
    specularIntensity: 0.94,
  },
  M_Teaching_Synthesis: {
    family: "teaching_schematic",
    roughness: 0.34,
    metalness: 0,
    clearcoat: 0.34,
    clearcoatRoughness: 0.24,
    sheen: 0.22,
    sheenRoughness: 0.62,
    sheenColor: "#ffe6b0",
    ior: 1.46,
    envMapIntensity: 1.32,
    specularIntensity: 0.96,
    emissive: "#3a2a0c",
    emissiveIntensity: 0.26,
  },
  M_ScaleBar_Ivory: {
    family: "pathway_board",
    roughness: 0.36,
    metalness: 0,
    clearcoat: 0.24,
    clearcoatRoughness: 0.3,
    sheen: 0.12,
    sheenRoughness: 0.6,
    sheenColor: "#f4f0e2",
    ior: 1.46,
    envMapIntensity: 1.06,
    specularIntensity: 0.92,
    emissive: "#e6e0cc",
    emissiveIntensity: 0.25,
  },
};

/**
 * Context refinements keyed by material name. They use the exported node extras
 * (`pf_inspect` resolved through ancestors, or `pf_category`) so the *same*
 * Blender material can behave correctly in two anatomical roles.
 */
export const MATERIAL_OVERRIDES: Readonly<Record<string, readonly MaterialSpecOverride[]>> = {
  M_Flagellum: [
    {
      whenInspect: "matrix",
      variant: "eps-strands",
      spec: {
        family: "biofilm_matrix_strands",
        roughness: 0.22,
        clearcoat: 0.42,
        clearcoatRoughness: 0.16,
        sheen: 0.36,
        sheenColor: "#e9e3b6",
        envMapIntensity: 1.32,
        specularIntensity: 0.92,
      },
    },
    {
      whenInspect: "pili",
      variant: "flagella",
      spec: { family: "biofilm_filament" },
    },
  ],
  M_OuterMembrane_Porin: [
    {
      whenInspect: "none",
      variant: "airway-rods",
      spec: {
        // Airway_Biofilm_TrueScale_Rods reuse the porin material at airway scale;
        // render them as rods (matte, slight wet coat), not as molecular porins.
        family: "airway_rod",
        roughness: 0.44,
        clearcoat: 0.32,
        clearcoatRoughness: 0.28,
        sheen: 0.3,
        sheenColor: "#cfe3cd",
        envMapIntensity: 1.22,
        specularIntensity: 0.92,
      },
    },
  ],
  M_OuterMembrane_LPS: [
    {
      whenInspect: "none",
      variant: "pathway-colony",
      spec: {
        // Susceptibility_Zone_* discs on the pathway plate are schematic colonies,
        // not a wet LPS bilayer: keep them matte so the plate reads as a diagram.
        family: "pathway_colony",
        roughness: 0.54,
        clearcoat: 0.2,
        clearcoatRoughness: 0.32,
        sheen: 0.16,
        envMapIntensity: 1.04,
        specularIntensity: 0.88,
      },
    },
  ],
};

export interface ResolvedMaterialSpec {
  spec: MaterialSpec;
  variant: string;
  baseSpec: MaterialSpec;
  overrideApplied: boolean;
}

/** Resolve the physical spec for a source material name plus its node extras. */
export function resolveMaterialSpec(name: string, context: MaterialContext): ResolvedMaterialSpec | null {
  const base = MATERIAL_SPECS[name];
  if (!base) return null;
  const overrides = MATERIAL_OVERRIDES[name];
  if (overrides && overrides.length > 0) {
    const inspectKey = context.inspectId ?? "none";
    const categoryKey = context.category ?? "none";
    for (const override of overrides) {
      const hasSelector = override.whenInspect !== undefined || override.whenCategory !== undefined;
      if (!hasSelector) continue;
      const inspectMatch = override.whenInspect === undefined || override.whenInspect === inspectKey;
      const categoryMatch = override.whenCategory === undefined || override.whenCategory === categoryKey;
      if (inspectMatch && categoryMatch) {
        return { spec: { ...base, ...override.spec }, variant: override.variant, baseSpec: base, overrideApplied: true };
      }
    }
  }
  return { spec: base, variant: "base", baseSpec: base, overrideApplied: false };
}

export interface MaterialQualityInput {
  softwareRenderer: boolean;
  deviceMemoryGb?: number | null;
  hardwareConcurrency?: number | null;
  /** document.location.search, e.g. "?materials=reduced" for QA. */
  search?: string;
}

export interface MaterialQualityDecision {
  tier: MaterialQualityTier;
  tierSource: "auto" | "query";
  softwareRenderer: boolean;
  deviceMemoryGb: number | null;
  hardwareConcurrency: number | null;
  reasons: string[];
  reductions: string[];
}

/**
 * Deterministic quality tier selection.
 *
 *  - `high`    (default on hardware WebGL2): full physical layer - clearcoat, sheen,
 *               sheen colour, per-material ior / specular intensity / envMapIntensity.
 *  - `reduced` (software renderers, < 4 GB device memory, < 4 logical cores, or
 *               `?materials=reduced`): MeshPhysicalMaterial is still used (so the
 *               material graph and inspection clones are identical) but clearcoat
 *               and sheen are switched off and envMapIntensity is clamped to <= 1.
 *  - Real transmission (KHR_materials_transmission) is never enabled in either
 *    tier: it forces a second full-scene render pass per frame. Hydrated gels use
 *    the exported alpha blend with clearcoat/sheen instead.
 */
export function resolveMaterialQuality(input: MaterialQualityInput): MaterialQualityDecision {
  const softwareRenderer = input.softwareRenderer;
  const deviceMemoryGb =
    typeof input.deviceMemoryGb === "number" && Number.isFinite(input.deviceMemoryGb) ? input.deviceMemoryGb : null;
  const hardwareConcurrency =
    typeof input.hardwareConcurrency === "number" && Number.isFinite(input.hardwareConcurrency)
      ? input.hardwareConcurrency
      : null;
  const reasons: string[] = [];
  const search = input.search ?? "";
  const queryTier = /(?:^|[?&])materials=(high|reduced)(?:&|$)/i.exec(search)?.[1]?.toLowerCase() as
    | MaterialQualityTier
    | undefined;

  let tier: MaterialQualityTier;
  let tierSource: "auto" | "query";
  if (queryTier === "high" || queryTier === "reduced") {
    tier = queryTier;
    tierSource = "query";
    reasons.push(`?materials=${queryTier} requested in URL`);
  } else {
    tierSource = "auto";
    if (softwareRenderer) reasons.push("software WebGL renderer detected");
    if (deviceMemoryGb !== null && deviceMemoryGb < 4) reasons.push(`deviceMemory ${deviceMemoryGb} GB < 4 GB`);
    if (hardwareConcurrency !== null && hardwareConcurrency < 4) reasons.push(`hardwareConcurrency ${hardwareConcurrency} < 4`);
    tier = reasons.length > 0 ? "reduced" : "high";
    if (reasons.length === 0) reasons.push("hardware WebGL renderer with sufficient memory and cores");
  }

  const reductions =
    tier === "high"
      ? ["no real transmission pass: hydrated gels use alpha blend + clearcoat/sheen instead of KHR_materials_transmission"]
      : [
          "clearcoat disabled (0)",
          "sheen disabled (0)",
          "envMapIntensity clamped to <= 1",
          "no real transmission pass (alpha blend only)",
        ];
  return { tier, tierSource, softwareRenderer, deviceMemoryGb, hardwareConcurrency, reasons, reductions };
}

interface MaterialRecord {
  key: string;
  name: string;
  family: MaterialFamily;
  variant: string;
  tier: MaterialQualityTier;
  material: THREE.MeshPhysicalMaterial;
  meshes: number;
  zones: Set<string>;
  sourceMaterialUuids: Set<string>;
  vertexColors: boolean;
}

export interface MaterialPropertiesSnapshot {
  color: string;
  roughness: number;
  metalness: number;
  clearcoat: number;
  clearcoatRoughness: number;
  sheen: number;
  sheenRoughness: number;
  sheenColor: string;
  ior: number;
  specularIntensity: number;
  emissive: string;
  emissiveIntensity: number;
  envMapIntensity: number;
  transparent: boolean;
  opacity: number;
  depthWrite: boolean;
  side: "front" | "back" | "double";
  vertexColors: boolean;
}

export interface MaterialReportEntry extends MaterialPropertiesSnapshot {
  name: string;
  family: MaterialFamily;
  variant: string;
  tier: MaterialQualityTier;
  meshes: number;
  zones: string[];
  type: string;
}

export interface ZoneMaterialReport {
  zone: AssetZoneId;
  meshes: number;
  upgradedMeshes: number;
  preservedMeshes: number;
  vertexColorMeshes: number;
  sourceMaterials: string[];
  runtimeMaterials: string[];
  unmapped: string[];
  mappings: { source: string; runtime: string; variant: string; family: string; meshes: number }[];
}

export interface MaterialLibraryReport {
  tier: MaterialQualityTier;
  tierSource: "auto" | "query";
  softwareRenderer: boolean;
  deviceMemoryGb: number | null;
  hardwareConcurrency: number | null;
  reasons: string[];
  reductions: string[];
  transmission: false;
  sourceMaterialInstances: number;
  runtimeMaterialCount: number;
  reusedRuntimeMaterials: number;
  unmapped: string[];
  vertexTintedMaterials: string[];
  vertexColorMeshes: number;
  families: Record<string, number>;
  zones: Record<
    string,
    { meshes: number; upgradedMeshes: number; preservedMeshes: number; vertexColorMeshes: number; runtimeMaterials: string[]; unmapped: string[] }
  >;
  materials: MaterialReportEntry[];
}

const round = (value: number): number => Math.round(value * 1000) / 1000;

function shapeColor(color: THREE.Color): string {
  return `#${color.getHexString()}`;
}

function sideName(side: THREE.Side): "front" | "back" | "double" {
  if (side === THREE.DoubleSide) return "double";
  if (side === THREE.BackSide) return "back";
  return "front";
}

function snapshot(material: THREE.MeshPhysicalMaterial): MaterialPropertiesSnapshot {
  return {
    color: shapeColor(material.color),
    roughness: round(material.roughness),
    metalness: round(material.metalness),
    clearcoat: round(material.clearcoat),
    clearcoatRoughness: round(material.clearcoatRoughness),
    sheen: round(material.sheen),
    sheenRoughness: round(material.sheenRoughness),
    sheenColor: shapeColor(material.sheenColor),
    ior: round(material.ior),
    specularIntensity: round(material.specularIntensity),
    emissive: shapeColor(material.emissive),
    emissiveIntensity: round(material.emissiveIntensity),
    envMapIntensity: round(material.envMapIntensity),
    transparent: material.transparent,
    opacity: round(material.opacity),
    depthWrite: material.depthWrite,
    side: sideName(material.side),
    vertexColors: material.vertexColors,
  };
}

function sourceSignature(material: THREE.Material): string {
  const standard = material as THREE.MeshStandardMaterial;
  const color = standard.color ? standard.color.getHexString() : "none";
  const emissive = standard.emissive ? standard.emissive.getHexString() : "none";
  return `${color}|${emissive}|${typeof standard.emissiveIntensity === "number" ? standard.emissiveIntensity : 0}|${material.opacity.toFixed(3)}|${material.transparent ? "t" : "o"}|${material.side}`;
}

function resolveCategory(obj: THREE.Object3D): string | null {
  let current: THREE.Object3D | null = obj;
  while (current) {
    const value = current.userData?.pf_category;
    if (typeof value === "string" && value.trim().length > 0) return value.trim();
    current = current.parent;
  }
  return null;
}

export interface MaterialLibraryOptions {
  softwareRenderer: boolean;
  deviceMemoryGb?: number | null;
  hardwareConcurrency?: number | null;
  search?: string;
  tier?: MaterialQualityTier;
}

/**
 * Owns every upgraded runtime material. One instance per ExhibitScene; each loaded
 * zone is passed through `applyToZone` before inspection indexes it.
 */
export class MaterialLibrary {
  readonly decision: MaterialQualityDecision;
  readonly tier: MaterialQualityTier;
  private readonly cache = new Map<string, THREE.MeshPhysicalMaterial>();
  private readonly records = new Map<string, MaterialRecord>();
  private readonly zoneReports = new Map<AssetZoneId, ZoneMaterialReport>();
  private readonly sourceMaterialUuids = new Set<string>();
  private readonly unmapped = new Set<string>();
  private readonly vertexTintedMaterials = new Set<string>();
  private reuseCount = 0;
  private vertexColorMeshes = 0;

  constructor(options: MaterialLibraryOptions) {
    this.decision = resolveMaterialQuality({
      softwareRenderer: options.softwareRenderer,
      deviceMemoryGb: options.deviceMemoryGb ?? null,
      hardwareConcurrency: options.hardwareConcurrency ?? null,
      search: options.search ?? "",
    });
    this.tier = options.tier ?? this.decision.tier;
  }

  /**
   * Upgrade every material on a loaded GLB scene in place.
   * MUST run before InspectionController.indexGroup() so inspection caches the
   * upgraded materials (and its dim/highlight clones derive from them).
   */
  applyToZone(zone: AssetZoneId, root: THREE.Object3D): ZoneMaterialReport {
    const report: ZoneMaterialReport = {
      zone,
      meshes: 0,
      upgradedMeshes: 0,
      preservedMeshes: 0,
      vertexColorMeshes: 0,
      sourceMaterials: [],
      runtimeMaterials: [],
      unmapped: [],
      mappings: [],
    };
    const mappingByKey = new Map<string, { source: string; runtime: string; variant: string; family: string; meshes: number }>();
    const sourceNames = new Set<string>();
    const runtimeNames = new Set<string>();
    const unmappedHere = new Set<string>();

    root.traverse((obj) => {
      const mesh = obj as THREE.Mesh;
      if (!mesh.isMesh || !mesh.geometry) return;
      report.meshes += 1;
      const hasVertexColor = Boolean(mesh.geometry.getAttribute("color"));
      if (hasVertexColor) {
        report.vertexColorMeshes += 1;
        this.vertexColorMeshes += 1;
      }
      const context: MaterialContext = {
        zone,
        inspectId: resolveInspectId(mesh),
        category: resolveCategory(mesh),
        meshName: mesh.name,
      };

      let upgradedAny = false;
      let preservedAny = false;
      const upgradeOne = (source: THREE.Material): THREE.Material => {
        const result = this.upgradeMaterial(source, context, hasVertexColor);
        if (result.upgraded) {
          upgradedAny = true;
          sourceNames.add(source.name);
          runtimeNames.add(result.material.name);
          const record = result.record;
          if (record) {
            const mapKey = `${source.name}|${record.variant}`;
            const mapping = mappingByKey.get(mapKey) ?? {
              source: source.name,
              runtime: result.material.name,
              variant: record.variant,
              family: record.family,
              meshes: 0,
            };
            mapping.meshes += 1;
            mappingByKey.set(mapKey, mapping);
          }
        } else {
          preservedAny = true;
          if (source.name) unmappedHere.add(source.name);
          else unmappedHere.add("(unnamed)");
        }
        return result.material;
      };

      if (Array.isArray(mesh.material)) {
        mesh.material = mesh.material.map(upgradeOne);
      } else {
        mesh.material = upgradeOne(mesh.material);
      }
      if (upgradedAny) report.upgradedMeshes += 1;
      if (preservedAny && !upgradedAny) report.preservedMeshes += 1;
    });

    report.sourceMaterials = [...sourceNames].sort();
    report.runtimeMaterials = [...runtimeNames].sort();
    report.unmapped = [...unmappedHere].sort();
    report.mappings = [...mappingByKey.values()].sort(
      (a, b) => a.source.localeCompare(b.source) || a.variant.localeCompare(b.variant),
    );
    this.zoneReports.set(zone, report);
    return report;
  }

  private upgradeMaterial(
    source: THREE.Material,
    context: MaterialContext,
    hasVertexColor: boolean,
  ): { material: THREE.Material; upgraded: boolean; record: MaterialRecord | null } {
    const already = (source.userData as { pfMaterial?: { upgraded?: boolean } } | undefined)?.pfMaterial;
    if (already?.upgraded) {
      return { material: source, upgraded: true, record: null };
    }
    const name = source.name ?? "";
    const resolved = name ? resolveMaterialSpec(name, context) : null;
    if (!resolved) {
      this.unmapped.add(name || "(unnamed)");
      return { material: source, upgraded: false, record: null };
    }

    const key = `${name}|${resolved.variant}|${this.tier}|${hasVertexColor ? "vc" : "plain"}|${sourceSignature(source)}`;
    let material = this.cache.get(key);
    let record = this.records.get(key);
    if (material && record) {
      this.reuseCount += 1;
    } else {
      material = this.createPhysicalMaterial(source, resolved.spec, resolved.variant, hasVertexColor);
      record = {
        key,
        name: material.name,
        family: resolved.spec.family,
        variant: resolved.variant,
        tier: this.tier,
        material,
        meshes: 0,
        zones: new Set<string>(),
        sourceMaterialUuids: new Set<string>(),
        vertexColors: hasVertexColor,
      };
      this.cache.set(key, material);
      this.records.set(key, record);
      if (hasVertexColor) this.vertexTintedMaterials.add(material.name);
    }
    record.meshes += 1;
    record.zones.add(context.zone);
    record.sourceMaterialUuids.add(source.uuid);
    this.sourceMaterialUuids.add(source.uuid);
    return { material, upgraded: true, record };
  }

  private createPhysicalMaterial(
    source: THREE.Material,
    spec: MaterialSpec,
    variant: string,
    hasVertexColor: boolean,
  ): THREE.MeshPhysicalMaterial {
    const high = this.tier === "high";
    // MeshStandardMaterial.copy() carries every standard channel the GLB material
    // actually has (colour, maps, emissive, alpha, side, fog, toneMapped...).
    // MeshPhysicalMaterial.copy() cannot be used here: it dereferences physical-only
    // channels (sheenColor, anisotropy...) that a plain MeshStandardMaterial lacks.
    const material = new THREE.MeshPhysicalMaterial();
    THREE.MeshStandardMaterial.prototype.copy.call(material, source as THREE.MeshStandardMaterial);
    material.name = source.name;
    material.roughness = spec.roughness;
    material.metalness = spec.metalness;
    material.envMapIntensity = high ? (spec.envMapIntensity ?? 1) : Math.min(1, spec.envMapIntensity ?? 1);
    material.ior = spec.ior ?? 1.5;
    material.specularIntensity = spec.specularIntensity ?? 1;
    material.clearcoat = high ? (spec.clearcoat ?? 0) : 0;
    material.clearcoatRoughness = high && (spec.clearcoat ?? 0) > 0 ? (spec.clearcoatRoughness ?? 0.3) : 0;
    material.sheen = high ? (spec.sheen ?? 0) : 0;
    material.sheenRoughness = spec.sheenRoughness ?? 0.7;
    if (spec.sheenColor) material.sheenColor.set(spec.sheenColor);
    if (spec.emissive) {
      material.emissive.set(spec.emissive);
      material.emissiveIntensity = spec.emissiveIntensity ?? 0.2;
    }
    material.vertexColors = hasVertexColor;
    if (!hasVertexColor && spec.fallbackColor) material.color.set(spec.fallbackColor);
    if (spec.transparent !== undefined) material.transparent = spec.transparent;
    if (spec.opacity !== undefined) material.opacity = spec.opacity;
    if (spec.depthWrite !== undefined) material.depthWrite = spec.depthWrite;
    else if (material.transparent) material.depthWrite = false;
    if (spec.side) material.side = spec.side === "double" ? THREE.DoubleSide : THREE.FrontSide;
    material.userData = {
      ...(source.userData ?? {}),
      // Exported alpha of this layer; ExhibitScene.setBiofilmDensity keeps relative
      // gel opacities by scaling off this value instead of flattening every layer.
      pfAuthoredOpacity: source.opacity,
      pfMaterial: {
        upgraded: true,
        family: spec.family,
        variant,
        tier: this.tier,
        sourceMaterial: source.name,
        vertexColors: hasVertexColor,
        authoredOpacity: source.opacity,
      },
    };
    material.needsUpdate = true;
    return material;
  }

  getZoneReport(zone: AssetZoneId): ZoneMaterialReport | undefined {
    return this.zoneReports.get(zone);
  }

  /**
   * Live snapshot of the material library (values are read from the live
   * materials, so runtime mutations such as setBiofilmDensity's opacity are
   * reflected).
   */
  getReport(): MaterialLibraryReport {
    const materials: MaterialReportEntry[] = [...this.records.values()]
      .map((record) => ({
        name: record.name,
        family: record.family,
        variant: record.variant,
        tier: record.tier,
        meshes: record.meshes,
        zones: [...record.zones].sort(),
        type: record.material.type,
        ...snapshot(record.material),
      }))
      .sort((a, b) => a.name.localeCompare(b.name) || a.variant.localeCompare(b.variant));
    const families: Record<string, number> = {};
    for (const entry of materials) families[entry.family] = (families[entry.family] ?? 0) + 1;
    const zones: MaterialLibraryReport["zones"] = {};
    for (const [zone, report] of this.zoneReports) {
      zones[zone] = {
        meshes: report.meshes,
        upgradedMeshes: report.upgradedMeshes,
        preservedMeshes: report.preservedMeshes,
        vertexColorMeshes: report.vertexColorMeshes,
        runtimeMaterials: report.runtimeMaterials,
        unmapped: report.unmapped,
      };
    }
    return {
      tier: this.tier,
      tierSource: this.decision.tierSource,
      softwareRenderer: this.decision.softwareRenderer,
      deviceMemoryGb: this.decision.deviceMemoryGb,
      hardwareConcurrency: this.decision.hardwareConcurrency,
      reasons: this.decision.reasons,
      reductions: this.decision.reductions,
      transmission: false,
      sourceMaterialInstances: this.sourceMaterialUuids.size,
      runtimeMaterialCount: this.cache.size,
      reusedRuntimeMaterials: this.reuseCount,
      unmapped: [...this.unmapped].sort(),
      vertexTintedMaterials: [...this.vertexTintedMaterials].sort(),
      vertexColorMeshes: this.vertexColorMeshes,
      families,
      zones,
      materials,
    };
  }

  dispose(): void {
    for (const material of this.cache.values()) material.dispose();
    this.cache.clear();
    this.records.clear();
    this.zoneReports.clear();
    this.sourceMaterialUuids.clear();
    this.unmapped.clear();
    this.vertexTintedMaterials.clear();
  }
}
