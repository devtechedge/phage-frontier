/**
 * Animates the separate, clearly-labelled generic lytic-cycle teaching cell.
 *
 * The Blender teaching cell (blender/model_bacteria.py: build_teaching_cell) uses
 * simple-expression drivers that glTF cannot carry. This controller reproduces
 * the same mapping at runtime from `computeLyticState` weights:
 *
 *   Teach_Attaching_Virion_i : descends to the cell surface with `adsorption`,
 *                                shrinks away with `genomeEntry`
 *   Teach_Synth_Unit_i       : scales with `replication`
 *   Teach_Progeny_Virion_i   : scales with `assembly`, bursts outward with `lysis`
 *   Teach_Envelope_Patch_i   : separates outward with `lysis`
 *
 * The exported teaching.glb was captured with the Blender driver at its end state,
 * so scale and position are recomputed in ABSOLUTE terms here (not multiplied by
 * the exported transform) using the same constants as build_teaching_cell.
 *
 * Every node is optional: missing nodes are ignored and the weights are still
 * reflected in the DOM stage ticker. Conceptual teaching only - never LUZ19 timing.
 */
import type * as THREE from "three";
import type { LyticVisualState } from "./types";

/** Molecular-zone-local glTF centre of the teaching cell: Blender (165, 95, -32.5) -> (x, z, -y). */
const CENTRE_GLTF = { x: 165, y: -32.5, z: -95 };
/** Cell radius in molecular units (same as the hero bacterium). */
const CELL_RADIUS = 32.5;
const PATCH_LYSIS_SEPARATION = 9;
/** Blender mid angles of the four envelope patches (degrees) from build_teaching_cell. */
const PATCH_ANGLES_DEG = [43, 133.5, 223.5, 313.5];
/** Surface height (Blender z) at the ±20 unit lateral offset used by the attaching virions. */
const SURFACE_Z = -32.5 + Math.sqrt(Math.max(10, CELL_RADIUS * CELL_RADIUS - 20 * 20));
const LAND_Z = SURFACE_Z + 2.4;

function clamp01(value: number): number {
  return Math.min(1, Math.max(0, Number.isFinite(value) ? value : 0));
}

export interface LyticInfo {
  bound: boolean;
  teachingNodes: number;
  attaching: number;
  progeny: number;
  synth: number;
  patches: number;
  source: "glb" | "fallback" | "none";
}

interface ProgenyBase {
  position: THREE.Vector3;
}

export class LyticController {
  private group: THREE.Group | null = null;
  private source: "glb" | "fallback" | "none" = "none";
  private attaching: THREE.Object3D[] = [];
  private progeny: THREE.Object3D[] = [];
  private synth: THREE.Object3D[] = [];
  private patches: THREE.Object3D[] = [];
  private progenyBases = new Map<THREE.Object3D, ProgenyBase>();
  private state: LyticVisualState | null = null;

  bind(group: THREE.Group, source: "glb" | "fallback"): void {
    this.group = group;
    this.source = source;
    this.attaching = [];
    this.progeny = [];
    this.synth = [];
    this.patches = [];
    this.progenyBases.clear();

    group.traverse((obj) => {
      if (obj === group) return;
      const name = obj.name || "";
      if (/_Mesh$/.test(name)) return;
      if (/^Teach_Attaching_Virion_\d+/.test(name)) this.attaching.push(obj);
      else if (/^Teach_Progeny_Virion_\d+/.test(name)) this.progeny.push(obj);
      else if (/^Teach_Synth_Unit_\d+/.test(name)) this.synth.push(obj);
      else if (/^Teach_Envelope_Patch_\d+/.test(name)) this.patches.push(obj);
    });

    // Preserve numeric index ordering (Traverse order is already hierarchical,
    // but sort defensively so the per-index constants line up).
    const byIndex = (a: THREE.Object3D, b: THREE.Object3D): number => {
      const ia = Number(/(\d+)$/.exec(a.name)?.[1] ?? 0);
      const ib = Number(/(\d+)$/.exec(b.name)?.[1] ?? 0);
      return ia - ib;
    };
    this.attaching.sort(byIndex);
    this.progeny.sort(byIndex);
    this.synth.sort(byIndex);
    this.patches.sort(byIndex);

    for (const obj of this.progeny) {
      this.progenyBases.set(obj, { position: obj.position.clone() });
    }
    if (this.state) this.apply(this.state);
  }

  apply(state: LyticVisualState): void {
    this.state = state;
    const adsorption = clamp01(state.adsorption);
    const genomeEntry = clamp01(state.genomeEntry);
    const replication = clamp01(state.synthesis);
    const assembly = clamp01(state.assembly);
    const lysis = clamp01(state.lysis);

    // Attaching virions: exact build_teaching_cell positions in glTF space.
    // Blender x = 165 - 75 + i*21; y = 95 + (i%2 ? 20 : -20); z from z_start down to z_land.
    // glTF = (x, z, -y).
    this.attaching.forEach((obj, i) => {
      const x = CENTRE_GLTF.x - 75 + i * 21;
      const yBl = 95 + (i % 2 ? 20 : -20);
      const descent = 31.6 + (i % 3) * 6;
      const y = LAND_Z + descent * (1 - adsorption);
      obj.position.set(x, y, -yBl);
      const scale = Math.max(0.001, 1 - genomeEntry);
      obj.scale.setScalar(scale);
      obj.visible = scale > 0.01;
    });

    this.synth.forEach((obj) => {
      const scale = Math.max(0.001, replication);
      obj.scale.setScalar(scale);
      obj.visible = scale > 0.01;
    });

    this.progeny.forEach((obj) => {
      const base = this.progenyBases.get(obj);
      if (!base) return;
      const scale = Math.max(0.001, assembly);
      obj.scale.setScalar(scale);
      obj.visible = scale > 0.01;
      // Assemble inside the cell, then expand to the exported end positions on lysis.
      // At lysis = 0 the virions sit at 30% of the exported offset from the cell centre.
      const relX = base.position.x - CENTRE_GLTF.x;
      const relY = base.position.y - CENTRE_GLTF.y;
      const relZ = base.position.z - CENTRE_GLTF.z;
      const factor = 0.3 + 0.7 * lysis;
      obj.position.set(CENTRE_GLTF.x + relX * factor, CENTRE_GLTF.y + relY * factor, CENTRE_GLTF.z + relZ * factor);
    });

    this.patches.forEach((obj, i) => {
      const mid = ((PATCH_ANGLES_DEG[i % PATCH_ANGLES_DEG.length] ?? 0) * Math.PI) / 180;
      // Blender outward (0, sin(mid), cos(mid)) -> glTF (0, cos(mid), -sin(mid))
      const sep = PATCH_LYSIS_SEPARATION * lysis;
      obj.position.set(
        CENTRE_GLTF.x,
        CENTRE_GLTF.y + Math.cos(mid) * sep,
        CENTRE_GLTF.z - Math.sin(mid) * sep,
      );
    });
  }

  getInfo(): LyticInfo {
    return {
      bound: this.group !== null,
      teachingNodes: this.attaching.length + this.progeny.length + this.synth.length + this.patches.length,
      attaching: this.attaching.length,
      progeny: this.progeny.length,
      synth: this.synth.length,
      patches: this.patches.length,
      source: this.source,
    };
  }
}
