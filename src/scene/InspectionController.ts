/**
 * Isolation / highlight for inspection mode.
 *
 * Every mesh is mapped to an inspection id from (in order):
 *   1. its own glTF extras `pf_inspect` (exported from Blender custom properties),
 *   2. its own `pf_category` mapped to an inspection id,
 *   3. the nearest ancestor carrying `pf_inspect` / `pf_category`,
 *   4. name-based fallbacks for the known Blender object names.
 *
 * A selected item keeps its material (cloned) and gains a warm emissive tint;
 * every other mesh is dimmed with a shared, cached translucent material clone.
 * Materials are cached per base material so the cost is bounded by the number
 * of distinct materials, not meshes.
 */
import * as THREE from "three";
import { INSPECTION_ITEMS } from "../content/spec";

const HIGHLIGHT_EMISSIVE = "#ffcf8f";
const DIM_OPACITY_CAP = 0.075;

const CATEGORY_TO_INSPECT: Record<string, string> = {
  mcp: "capsid",
  gp48: "decoration",
  gp47: "decoration",
  portal_gp30: "portal",
  adaptor_gp33: "adaptor",
  core_scaffold_gp35: "core",
  core_middle_gp36: "core",
  core_cap_gp37: "core",
  nozzle_gp34: "nozzle",
  crown_gp38: "nozzle",
  channel_gp29: "channel",
  fibres: "fibres",
  dna_packed: "dna",
  dna_delivery: "dna",
  core_channel_formed: "core",
};

const NAME_PATTERNS: [RegExp, string][] = [
  [/^LUZ19_gp32_/i, "capsid"],
  [/^LUZ19_gp48_/i, "decoration"],
  [/^LUZ19_gp47_/i, "decoration"],
  [/^LUZ19_gp30_/i, "portal"],
  [/^LUZ19_gp33_/i, "adaptor"],
  [/^LUZ19_gp35_/i, "core"],
  [/^LUZ19_gp36_/i, "core"],
  [/^LUZ19_gp37_/i, "core"],
  [/^LUZ19_gp34_/i, "nozzle"],
  [/^LUZ19_gp38_/i, "nozzle"],
  [/^LUZ19_gp29_/i, "channel"],
  [/^LUZ19_Fibre/i, "fibres"],
  [/^LUZ19_DNA/i, "dna"],
  [/^CoreChannel_|^Core_Channel/i, "core"],
  [/^TypeIV_Pilus|^TypeIV_Pili|^T4P_Secretin/i, "pili"],
  [/^Envelope_OuterMembrane|^OuterMembrane_Porins/i, "outer_membrane"],
  [/^Envelope_Peptidoglycan/i, "peptidoglycan"],
  [/^Envelope_InnerMembrane|^Bacterium_Cytoplasm|^Cytoplasm_/i, "inner_membrane"],
  [/^Biofilm_Rod|^Reference_Bacterium|^Teach_Envelope/i, "outer_membrane"],
  [/^Biofilm_EPS|^EPS_Matrix|^EPS_Strands|^Biofilm_Plaque_EPS|^Anchor_Airway_Biofilm/i, "matrix"],
  [/^Biofilm_TypeIV|^Biofilm_Flagella/i, "pili"],
];

const KNOWN_INSPECT_IDS = new Set(INSPECTION_ITEMS.map((item) => item.id));

function asInspectString(value: unknown): string | null | undefined {
  if (value === undefined) return undefined;
  if (value === null) return null;
  if (typeof value === "string") {
    const trimmed = value.trim();
    return trimmed.length > 0 ? trimmed : null;
  }
  return undefined;
}

function categoryToInspect(value: unknown): string | null | undefined {
  if (typeof value !== "string") return undefined;
  const mapped = CATEGORY_TO_INSPECT[value];
  return mapped ?? undefined;
}

function nameToInspect(name: string): string | null {
  if (!name) return null;
  for (const [pattern, id] of NAME_PATTERNS) {
    if (pattern.test(name)) return id;
  }
  return null;
}

/** Determine the inspection id for an object (own tags, ancestors, then names). */
export function resolveInspectId(obj: THREE.Object3D): string | null {
  const ownInspect = asInspectString(obj.userData.pf_inspect);
  if (ownInspect !== undefined) return ownInspect;
  const ownCategory = categoryToInspect(obj.userData.pf_category);
  if (ownCategory !== undefined) return ownCategory;

  let parent: THREE.Object3D | null = obj.parent;
  while (parent) {
    const parentInspect = asInspectString(parent.userData.pf_inspect);
    if (parentInspect !== undefined) return parentInspect;
    const parentCategory = categoryToInspect(parent.userData.pf_category);
    if (parentCategory !== undefined) return parentCategory;
    parent = parent.parent;
  }

  let current: THREE.Object3D | null = obj;
  while (current) {
    const byName = nameToInspect(current.name);
    if (byName) return byName;
    current = current.parent;
  }
  return null;
}

export interface InspectionStats {
  selected: string | null;
  highlightedMeshes: number;
  dimmedMeshes: number;
  matchedIds: string[];
  available: boolean;
}

interface MeshRecord {
  base: THREE.Material | THREE.Material[];
  inspectId: string | null;
}

export class InspectionController {
  private readonly records = new Map<THREE.Mesh, MeshRecord>();
  private readonly dimCache = new Map<THREE.Material, THREE.Material>();
  private readonly hiCache = new Map<THREE.Material, THREE.Material>();
  private selected: string | null = null;

  /** Index all meshes of a loaded group. Safe to call once per group. */
  indexGroup(group: THREE.Group): void {
    group.traverse((obj) => {
      const mesh = obj as THREE.Mesh;
      if (!mesh.isMesh) return;
      if (this.records.has(mesh)) return;
      const inspectId = resolveInspectId(mesh);
      this.records.set(mesh, { base: mesh.material, inspectId });
    });
  }

  /** Count meshes mapped to each inspection id (for UI status). */
  countByInspectId(): Record<string, number> {
    const counts: Record<string, number> = {};
    for (const record of this.records.values()) {
      if (!record.inspectId) continue;
      counts[record.inspectId] = (counts[record.inspectId] ?? 0) + 1;
    }
    return counts;
  }

  /** Every distinct base material used by meshes mapped to an inspection id. */
  getBaseMaterialsForInspect(id: string): Set<THREE.Material> {
    const out = new Set<THREE.Material>();
    for (const record of this.records.values()) {
      if (record.inspectId !== id) continue;
      if (Array.isArray(record.base)) {
        for (const material of record.base) out.add(material);
      } else {
        out.add(record.base);
      }
    }
    return out;
  }

  /** Drop cached dim/highlight material clones (e.g. after a base material changed). */
  invalidateMaterialCaches(): void {
    for (const material of this.dimCache.values()) material.dispose();
    for (const material of this.hiCache.values()) material.dispose();
    this.dimCache.clear();
    this.hiCache.clear();
  }

  getSelected(): string | null {
    return this.selected;
  }

  private mapMaterials(base: THREE.Material | THREE.Material[], fn: (m: THREE.Material) => THREE.Material): THREE.Material | THREE.Material[] {
    return Array.isArray(base) ? base.map(fn) : fn(base);
  }

  private highlightFor(base: THREE.Material): THREE.Material {
    const cached = this.hiCache.get(base);
    if (cached) return cached;
    const clone = base.clone();
    const standard = clone as THREE.MeshStandardMaterial;
    if (standard.emissive) {
      standard.emissive = new THREE.Color(HIGHLIGHT_EMISSIVE);
      standard.emissiveIntensity = Math.max(0.55, standard.emissiveIntensity ?? 0);
    }
    clone.name = `${base.name}__pf_highlight`;
    clone.needsUpdate = true;
    this.hiCache.set(base, clone);
    return clone;
  }

  private dimFor(base: THREE.Material): THREE.Material {
    const cached = this.dimCache.get(base);
    if (cached) return cached;
    const clone = base.clone();
    clone.transparent = true;
    clone.opacity = Math.min(DIM_OPACITY_CAP, base.opacity * 0.35 + 0.02);
    clone.depthWrite = false;
    const standard = clone as THREE.MeshStandardMaterial;
    if (standard.emissive) {
      standard.emissive.setRGB(0, 0, 0);
      standard.emissiveIntensity = 0;
    }
    // Dimmed meshes are near-invisible (opacity <= 0.075) yet in the molecular
    // zone they are 1,000+ draw calls. Drop the physical-only clearcoat/sheen
    // lobes on the clones so dimming does not multiply fragment cost.
    const physical = clone as THREE.MeshPhysicalMaterial;
    if (physical.isMeshPhysicalMaterial) {
      physical.clearcoat = 0;
      physical.clearcoatRoughness = 0;
      physical.sheen = 0;
    }
    if ("envMapIntensity" in standard) standard.envMapIntensity = Math.min(0.6, standard.envMapIntensity ?? 1);
    clone.name = `${base.name}__pf_dim`;
    clone.needsUpdate = true;
    this.dimCache.set(base, clone);
    return clone;
  }

  private restoreMaterials(): void {
    for (const [mesh, record] of this.records) {
      if (mesh.material !== record.base) {
        mesh.material = record.base;
      }
    }
  }

  /** Apply (or clear, with null) an inspection selection across all indexed groups. */
  apply(selected: string | null): InspectionStats {
    const normalized = selected && KNOWN_INSPECT_IDS.has(selected) ? selected : selected || null;
    this.selected = normalized;
    this.restoreMaterials();
    const stats: InspectionStats = {
      selected: normalized,
      highlightedMeshes: 0,
      dimmedMeshes: 0,
      matchedIds: [],
      available: false,
    };
    if (!normalized) return stats;
    const matched = new Set<string>();
    for (const [mesh, record] of this.records) {
      if (record.inspectId === normalized) {
        mesh.material = this.mapMaterials(record.base, (m) => this.highlightFor(m));
        stats.highlightedMeshes += 1;
        matched.add(normalized);
      } else {
        mesh.material = this.mapMaterials(record.base, (m) => this.dimFor(m));
        stats.dimmedMeshes += 1;
      }
    }
    stats.matchedIds = [...matched];
    stats.available = stats.highlightedMeshes > 0;
    return stats;
  }

  getStats(): InspectionStats {
    let highlighted = 0;
    let dimmed = 0;
    if (this.selected) {
      for (const [mesh, record] of this.records) {
        if (record.inspectId === this.selected) highlighted += 1;
        else if (mesh.material !== record.base) dimmed += 1;
      }
    }
    return {
      selected: this.selected,
      highlightedMeshes: highlighted,
      dimmedMeshes: dimmed,
      matchedIds: this.selected && highlighted > 0 ? [this.selected] : [],
      available: highlighted > 0,
    };
  }

  dispose(): void {
    this.restoreMaterials();
    for (const m of this.dimCache.values()) m.dispose();
    for (const m of this.hiCache.values()) m.dispose();
    this.dimCache.clear();
    this.hiCache.clear();
    this.records.clear();
  }
}
