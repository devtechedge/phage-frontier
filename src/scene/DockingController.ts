/**
 * Binds the deterministic docking state (src/sim) to the molecular GLB nodes.
 *
 * GLB contract (see blender/model_luz19.py and blender/build.py):
 *   - `LUZ19_Root`               : virion root, moved/rotated from originLocal / rotEulerLocal
 *   - `LUZ19_Fibre_0..5`         : six flexible fibres; shape keys Bind_Pilus / Miss_Unbound
 *                                    become glTF morph targets when exported
 *   - `LUZ19_DNA_Packed`         : packaged genome (shrinks as sGenome rises)
 *   - `LUZ19_DNA_Delivery_Path`  : trans-envelope delivery path (grows as sGenome rises)
 *   - `Core_Channel_Ejected_Assembly`: scale grows with sChannel
 *   - `TypeIV_Pili_Full` / `TypeIV_Pili_Reduced`: receptor-reduction scenario swap
 *   - `Cocktail_Companion_Virion_*` : illustrative cocktail silhouettes (comparison toggle)
 *
 * In addition the controller restores the Blender default "cutaway on" look
 * (section wedges and `pf_section_part` objects hidden) and can perform the
 * exploded view at runtime by applying the same per-group offsets that
 * `blender/model_luz19.py` drives with `explode_luz19`.
 *
 * If a node name is missing the corresponding effect is skipped silently and the
 * missing feature is reported through `getInfo()` (never an uncaught error).
 *
 * Coordinate note: the sim works in Blender zone-local coordinates (Z up,
 * 1 unit = 10 nm). GLBs are glTF Y-up: (x, y, z)_gltf = (x, z, -y)_blender.
 * Origin is converted directly; rotations are conjugated by C = Rx(-90 deg):
 *   R_gltf = C * R_blender * C^-1
 * so that the node's orientation matches the Blender scene exactly.
 */
import * as THREE from "three";
import { blenderToThree, SCENE_SPEC } from "../content/spec";
import { computeDockingState } from "../sim/kinematics";
import type { DockingVisualState } from "./types";

const CHANGE_OF_BASIS = new THREE.Quaternion().setFromRotationMatrix(
  new THREE.Matrix4().makeRotationX(-Math.PI / 2),
);
const CHANGE_OF_BASIS_INV = CHANGE_OF_BASIS.clone().invert();

/**
 * Shared Blender explode offsets (shared/scene_spec.json luz19.explodeLocal.offsetsBl),
 * also driven per-subunit in blender/model_luz19.py. Converted to glTF local deltas:
 * Blender (dx, dy, dz) -> glTF (dx, dz, -dy).
 */
const EXPLODE_LOCAL = SCENE_SPEC.luz19.explodeLocal;
const EXPLODE_OFFSETS_GLTF: Record<string, [number, number, number]> = Object.fromEntries(
  Object.entries(EXPLODE_LOCAL?.offsetsBl ?? {}).map(([key, v]) => [key, blenderToThree(v)]),
);

/** Canonical lifted, upright root pose reached at explodeFactor = 1 (matches Blender dock_u = 1 + rootLiftWorldZ). */
function computeExplodeRootPose(): { position: THREE.Vector3; quaternion: THREE.Quaternion } {
  const refU = EXPLODE_LOCAL?.rootReferenceDockU ?? 1.0;
  const liftZ = EXPLODE_LOCAL?.rootLiftWorldZ ?? 0.0;
  const ref = computeDockingState(refU, true, 0.35, false);
  const originBl: [number, number, number] = [
    ref.originLocal[0],
    ref.originLocal[1],
    ref.originLocal[2] + liftZ,
  ];
  const euler = ref.rotEulerLocal;
  const qBl = new THREE.Quaternion().setFromEuler(new THREE.Euler(euler[0], euler[1], euler[2], "XYZ"));
  const qWorld = CHANGE_OF_BASIS.clone().multiply(qBl).multiply(CHANGE_OF_BASIS_INV);
  return { position: new THREE.Vector3(...blenderToThree(originBl)), quaternion: qWorld };
}

const EXPLODE_ROOT_POSE = computeExplodeRootPose();

const NON_EXPLODED_CATEGORIES = new Set(["luz19_root", "core_channel_formed"]);

function clamp01(value: number): number {
  return Math.min(1, Math.max(0, Number.isFinite(value) ? value : 0));
}

function readVec3(value: unknown): [number, number, number] | null {
  if (Array.isArray(value) && value.length >= 3) {
    const nums = [Number(value[0]), Number(value[1]), Number(value[2])];
    if (nums.every((n) => Number.isFinite(n))) return [nums[0], nums[1], nums[2]];
    return null;
  }
  if (typeof value === "string") {
    const parts = value.trim().split(/\s+/).map(Number);
    if (parts.length >= 3 && parts.slice(0, 3).every((n) => Number.isFinite(n))) {
      return [parts[0], parts[1], parts[2]];
    }
  }
  return null;
}

export interface DockingInfo {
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
  explodeNodes: number;
  sectionPartsHidden: number;
}

interface ExplodeNode {
  node: THREE.Object3D;
  base: THREE.Vector3;
  offset: THREE.Vector3;
}

export class DockingController {
  private molecularGroup: THREE.Group | null = null;
  private root: THREE.Object3D | null = null;
  private rootSource: "glb" | "fallback" | "none" = "none";
  private fibres: THREE.Object3D[] = [];
  private dnaPacked: THREE.Object3D | null = null;
  private dnaDelivery: THREE.Object3D | null = null;
  private coreChannel: THREE.Object3D | null = null;
  private piliFull: THREE.Object3D | null = null;
  private piliReduced: THREE.Object3D | null = null;
  private cocktailRoots: THREE.Object3D[] = [];
  private morphTargets: string[] = [];
  private explodeNodes: ExplodeNode[] = [];
  private sectionParts: THREE.Object3D[] = [];
  private explodeTarget = 0;
  private explodeFactor = 0;
  private state: DockingVisualState | null = null;
  private cocktail = false;
  private resistance = false;
  private bound = false;

  /** Bind to a loaded (or fallback) molecular zone group. Call after it is added to the scene. */
  bind(group: THREE.Group): void {
    this.molecularGroup = group;
    this.root = null;
    this.rootSource = "none";
    this.fibres = [];
    this.dnaPacked = null;
    this.dnaDelivery = null;
    this.coreChannel = null;
    this.piliFull = null;
    this.piliReduced = null;
    this.cocktailRoots = [];
    this.morphTargets = [];
    this.explodeNodes = [];
    this.sectionParts = [];
    this.explodeFactor = 0;

    const byName = new Map<string, THREE.Object3D>();
    const companions: THREE.Object3D[] = [];
    const sectionParts: THREE.Object3D[] = [];
    group.traverse((obj) => {
      if (obj === group) return;
      if (obj.name && !byName.has(obj.name)) byName.set(obj.name, obj);
      const role = (obj.userData as Record<string, unknown>).pf_role;
      if (role === "illustrative_cocktail_companion_silhouette") companions.push(obj);
      if (
        obj.userData.pf_section_part === true ||
        /SectionWedge/.test(obj.name) ||
        /_Wedge(?:_|$)/.test(obj.name)
      ) {
        sectionParts.push(obj);
      }
    });

    // Respect the exporter's `pf_default_hidden` extras first (section wedges, delivery path,
    // reduced pili, cocktail silhouettes); the controllers below re-show what a mode needs.
    group.traverse((obj) => {
      if (obj.userData.pf_default_hidden === true) obj.visible = false;
    });

    // Blender opens with cutaway on: the section wedge is hidden to reveal the interior.
    this.sectionParts = sectionParts;
    for (const part of sectionParts) part.visible = false;

    const exactRoot = byName.get("LUZ19_Root") ?? null;
    if (exactRoot) {
      this.root = exactRoot;
      this.rootSource = "glb";
    } else {
      this.root = this.buildRuntimeRoot(group, byName);
      this.rootSource = this.root ? "fallback" : "none";
    }

    for (let i = 0; i < 6; i += 1) {
      const fibre = byName.get(`LUZ19_Fibre_${i}`);
      if (fibre) this.fibres.push(fibre);
    }
    if (this.fibres.length === 0) {
      group.traverse((obj) => {
        if (/^LUZ19_Fibre/i.test(obj.name)) this.fibres.push(obj);
      });
    }

    this.dnaPacked = byName.get("LUZ19_DNA_Packed") ?? null;
    this.dnaDelivery = byName.get("LUZ19_DNA_Delivery_Path") ?? null;
    this.coreChannel = byName.get("Core_Channel_Ejected_Assembly") ?? null;
    this.piliFull = byName.get("TypeIV_Pili_Full") ?? null;
    this.piliReduced = byName.get("TypeIV_Pili_Reduced") ?? null;

    // Cocktail silhouettes: prefer the top-level `*_Root` empties, otherwise every role-tagged node.
    const companionRoots = companions.filter((o) => /_Root$/.test(o.name) || o.parent === group || o.parent === null);
    this.cocktailRoots = companionRoots.length > 0 ? companionRoots : companions;

    this.morphTargets = [];
    for (const fibre of this.fibres) {
      fibre.traverse((mesh) => {
        const m = mesh as THREE.Mesh;
        if (!m.isMesh) return;
        const dict = m.morphTargetDictionary;
        if (dict) {
          for (const key of Object.keys(dict)) {
            if (!this.morphTargets.includes(key)) this.morphTargets.push(key);
          }
        }
      });
    }

    this.collectExplodeNodes(group);

    this.bound = true;
    this.applyOptionalControls();
    this.applyExplode();
    if (this.state) this.apply(this.state);
  }

  private collectExplodeNodes(group: THREE.Group): void {
    group.traverse((obj) => {
      if (obj === group) return;
      const category = typeof obj.userData.pf_category === "string" ? obj.userData.pf_category : null;
      if (!category || NON_EXPLODED_CATEGORIES.has(category)) return;
      const offset = EXPLODE_OFFSETS_GLTF[category];
      if (!offset) return;
      // Move the topmost node carrying this category (e.g. Grp_mcp) rather than every child.
      let parent: THREE.Object3D | null = obj.parent;
      let parentSame = false;
      while (parent && parent !== group && parent.name !== "LUZ19_Root") {
        if (parent.userData.pf_category === category) {
          parentSame = true;
          break;
        }
        parent = parent.parent;
      }
      if (parentSame) return;
      this.explodeNodes.push({
        node: obj,
        base: obj.position.clone(),
        offset: new THREE.Vector3(offset[0], offset[1], offset[2]),
      });
    });
  }

  /**
   * Name-based fallback if the GLB does not contain `LUZ19_Root`: create a pivot
   * and attach the top-level LUZ19_* objects to it, preserving their transforms.
   */
  private buildRuntimeRoot(group: THREE.Group, byName: Map<string, THREE.Object3D>): THREE.Object3D | null {
    const isLuz = (o: THREE.Object3D): boolean => /^LUZ19_/.test(o.name) || o.name === "Core_Channel_Ejected_Assembly";
    const candidates: THREE.Object3D[] = [];
    group.traverse((obj) => {
      if (obj === group || !isLuz(obj)) return;
      let parent: THREE.Object3D | null = obj.parent;
      let nested = false;
      while (parent && parent !== group) {
        if (isLuz(parent)) {
          nested = true;
          break;
        }
        parent = parent.parent;
      }
      if (!nested) candidates.push(obj);
    });
    if (candidates.length === 0) return null;
    const host = candidates[0].parent ?? group;
    const pivot = new THREE.Group();
    pivot.name = "LUZ19_Root";
    pivot.userData.pf_category = "luz19_root";
    pivot.userData.pf_runtimeFallback = true;
    group.updateMatrixWorld(true);
    host.add(pivot);
    pivot.updateMatrixWorld(true);
    for (const candidate of candidates) {
      pivot.attach(candidate);
    }
    pivot.updateMatrixWorld(true);
    byName.set("LUZ19_Root", pivot);
    return pivot;
  }

  private applyOptionalControls(): void {
    if (this.piliFull) this.piliFull.visible = !this.resistance;
    if (this.piliReduced) this.piliReduced.visible = this.resistance;
    for (const comp of this.cocktailRoots) comp.visible = this.cocktail;
  }

  setCocktail(on: boolean): void {
    this.cocktail = on;
    for (const comp of this.cocktailRoots) comp.visible = on;
  }

  setResistance(on: boolean): void {
    this.resistance = on;
    if (this.piliFull) this.piliFull.visible = !on;
    if (this.piliReduced) this.piliReduced.visible = on;
  }

  /** Request the exploded view (animated in `update`). */
  setExploded(on: boolean): void {
    this.explodeTarget = on ? 1 : 0;
  }

  private applyExplode(): void {
    for (const item of this.explodeNodes) {
      item.node.position.copy(item.base).addScaledVector(item.offset, this.explodeFactor);
    }
  }

  /** Per-frame easing of the exploded view. */
  update(dtSeconds: number): void {
    if (this.explodeNodes.length === 0 && this.explodeFactor === 0 && this.explodeTarget === 0) return;
    if (Math.abs(this.explodeFactor - this.explodeTarget) < 0.0005) {
      if (this.explodeFactor !== this.explodeTarget) {
        this.explodeFactor = this.explodeTarget;
        this.applyExplode();
        if (this.state) this.applyVisuals();
      }
      return;
    }
    const alpha = 1 - Math.exp(-Math.max(0, dtSeconds) * 7);
    this.explodeFactor += (this.explodeTarget - this.explodeFactor) * alpha;
    this.applyExplode();
    if (this.state) this.applyVisuals();
  }

  /** Snap the exploded factor immediately (used by deterministic screenshot/test hooks). */
  snapExplodedImmediate(): void {
    this.explodeFactor = this.explodeTarget;
    this.applyExplode();
    if (this.state) this.applyVisuals();
  }

  /** Apply a full docking state to the virion, genome, core channel and fibres. */
  apply(state: DockingVisualState): void {
    this.state = state;
    this.resistance = state.resistance;
    this.applyVisuals();
  }

  private applyVisuals(): void {
    const state = this.state;
    if (!state) return;
    // Weight of exploded assembly override (0 = exact docking state, 1 = canonical exploded assembly).
    // Mirrors the (1-e) terms in the Blender simple-expression drivers in model_luz19.py.
    const e = clamp01(this.explodeFactor);
    const eInv = 1 - e;

    if (this.root) {
      const originBl = readVec3(state.originLocal) ?? [0, 0, 0];
      const eulerBl = readVec3(state.rotEulerLocal) ?? [0, 0, 0];
      const positionWorld = new THREE.Vector3(...blenderToThree(originBl));
      const euler = new THREE.Euler(eulerBl[0], eulerBl[1], eulerBl[2], "XYZ");
      const quaternionBl = new THREE.Quaternion().setFromEuler(euler);
      const quaternionWorld = CHANGE_OF_BASIS.clone().multiply(quaternionBl).multiply(CHANGE_OF_BASIS_INV);
      if (e > 0) {
        positionWorld.lerp(EXPLODE_ROOT_POSE.position, e);
        quaternionWorld.slerp(EXPLODE_ROOT_POSE.quaternion, e);
      }
      this.setWorldTransform(this.root, positionWorld, quaternionWorld);
    }

    // Genome: packed coil condenses while the delivery path grows through the channel;
    // in exploded view (e -> 1) genome stays packed inside the lifted capsid interior and delivery retracts.
    const genome = clamp01(state.sGenome) * eInv;
    if (this.dnaPacked) {
      const scale = 1 - 0.6 * genome;
      this.dnaPacked.scale.setScalar(Math.max(0.35, scale));
      this.dnaPacked.visible = true;
    }
    if (this.dnaDelivery) {
      this.dnaDelivery.visible = genome > 0.015;
      // glTF local Y corresponds to the Blender +Z tail axis.
      this.dnaDelivery.scale.set(1, Math.max(0.06, genome), 1);
    }

    // Ejected core channel (matches rig_controls: scale Z = s, scale X/Y = s * 2.5, in glTF: Y = s).
    const channel = clamp01(state.sChannel) * eInv;
    if (this.coreChannel) {
      this.coreChannel.visible = channel > 0.004;
      const radial = Math.max(0.03, Math.min(1, channel * 2.5));
      this.coreChannel.scale.set(radial, Math.max(0.03, channel), radial);
    }

    // Fibre shape keys: Bind_Pilus = sBind * (1 - driftAway) * (1 - e), Miss_Unbound = driftAway * (1 - e).
    const bindValue = clamp01(state.sBind) * (1 - clamp01(state.driftAway)) * eInv;
    const missValue = clamp01(state.driftAway) * eInv;
    for (const fibre of this.fibres) {
      fibre.traverse((mesh) => {
        const m = mesh as THREE.Mesh;
        if (!m.isMesh) return;
        const dict = m.morphTargetDictionary;
        const influences = m.morphTargetInfluences;
        if (!dict || !influences) return;
        for (const key of Object.keys(dict)) {
          const lower = key.toLowerCase();
          const index = dict[key];
          if (index === undefined || index < 0 || index >= influences.length) continue;
          if (lower.includes("bind")) influences[index] = bindValue;
          else if (lower.includes("miss") || lower.includes("unbound")) influences[index] = missValue;
        }
      });
    }

    this.applyOptionalControls();
  }

  /** Set a node's zone-local (world) transform, converting through a non-identity parent if needed. */
  private setWorldTransform(node: THREE.Object3D, positionWorld: THREE.Vector3, quaternionWorld: THREE.Quaternion): void {
    const parent = node.parent;
    if (parent && parent.type !== "Scene") {
      parent.updateWorldMatrix(true, false);
      const parentInverse = new THREE.Matrix4().copy(parent.matrixWorld).invert();
      const localPosition = positionWorld.clone().applyMatrix4(parentInverse);
      const parentQuat = new THREE.Quaternion();
      parent.getWorldQuaternion(parentQuat);
      const localQuat = quaternionWorld.clone().premultiply(parentQuat.clone().invert());
      node.position.copy(localPosition);
      node.quaternion.copy(localQuat);
    } else {
      node.position.copy(positionWorld);
      node.quaternion.copy(quaternionWorld);
    }
    node.updateMatrix();
    node.updateMatrixWorld(true);
  }

  getInfo(): DockingInfo {
    const pos = new THREE.Vector3();
    const quat = new THREE.Quaternion();
    if (this.root) {
      this.root.getWorldPosition(pos);
      this.root.getWorldQuaternion(quat);
    }
    return {
      rootFound: this.root !== null,
      rootSource: this.rootSource,
      position: this.root ? [pos.x, pos.y, pos.z] : null,
      quaternion: this.root ? [quat.x, quat.y, quat.z, quat.w] : null,
      fibres: this.fibres.length,
      morphTargets: [...this.morphTargets],
      dnaPacked: this.dnaPacked !== null,
      dnaDelivery: this.dnaDelivery !== null,
      coreChannel: this.coreChannel !== null,
      cocktailNodes: this.cocktailRoots.length,
      piliFull: this.piliFull !== null,
      piliReduced: this.piliReduced !== null,
      exploded: this.explodeTarget === 1,
      explodeNodes: this.explodeNodes.length,
      sectionPartsHidden: this.sectionParts.length,
    };
  }

  isBound(): boolean {
    return this.bound && this.molecularGroup !== null;
  }
}
