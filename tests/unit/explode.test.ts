import { describe, expect, it } from "vitest";
import * as THREE from "three";
import { DockingController } from "../../src/scene/DockingController";
import { blenderToThree, SCENE_SPEC } from "../../src/content/spec";
import { computeDockingState } from "../../src/sim/kinematics";

const GROUPS = [
  "mcp",
  "gp48",
  "gp47",
  "core_cap_gp37",
  "core_middle_gp36",
  "core_scaffold_gp35",
  "portal_gp30",
  "adaptor_gp33",
  "nozzle_gp34",
  "crown_gp38",
  "channel_gp29",
] as const;

function makeSyntheticMolecularGroup(): { group: THREE.Group; fibres: THREE.Mesh[] } {
  const group = new THREE.Group();
  group.name = "Synthetic_Molecular";
  const root = new THREE.Group();
  root.name = "LUZ19_Root";
  root.userData.pf_category = "luz19_root";
  group.add(root);

  for (const g of GROUPS) {
    const ge = new THREE.Group();
    ge.name = `Grp_${g}`;
    ge.userData.pf_category = g;
    root.add(ge);
    for (let i = 0; i < 2; i += 1) {
      const sub = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.2, 0.2), new THREE.MeshBasicMaterial());
      sub.name = `LUZ19_${g}_${i}`;
      sub.position.set(0.3 * (i + 1), 0.1, 1.2);
      sub.userData.pf_category = g;
      ge.add(sub);
    }
  }

  const fibres: THREE.Mesh[] = [];
  for (let i = 0; i < 6; i += 1) {
    const f = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.1, 0.5), new THREE.MeshBasicMaterial());
    f.name = `LUZ19_Fibre_${i}`;
    f.userData.pf_category = "fibres";
    f.morphTargetDictionary = { Bind_Pilus: 0, Miss_Unbound: 1 };
    f.morphTargetInfluences = [0, 0];
    root.add(f);
    fibres.push(f);
  }

  const dnaPacked = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshBasicMaterial());
  dnaPacked.name = "LUZ19_DNA_Packed";
  dnaPacked.userData.pf_category = "dna_packed";
  root.add(dnaPacked);

  const dnaDelivery = new THREE.Mesh(new THREE.BoxGeometry(0.2, 2, 0.2), new THREE.MeshBasicMaterial());
  dnaDelivery.name = "LUZ19_DNA_Delivery_Path";
  dnaDelivery.userData.pf_category = "dna_delivery";
  root.add(dnaDelivery);

  const channel = new THREE.Group();
  channel.name = "Core_Channel_Ejected_Assembly";
  channel.userData.pf_category = "core_channel_formed";
  root.add(channel);

  return { group, fibres };
}

describe("exploded assembly parity between shared spec, Blender drivers and web controller", () => {
  it("publishes shared offsets covering every LUZ19 protein group, genome and fibres", () => {
    const ex = SCENE_SPEC.luz19.explodeLocal;
    expect(ex).toBeDefined();
    if (!ex) return;
    for (const g of GROUPS) {
      expect(ex.offsetsBl[g], g).toBeDefined();
      expect(ex.offsetsBl[g]).toHaveLength(3);
      for (const v of ex.offsetsBl[g]) expect(Number.isFinite(v)).toBe(true);
    }
    expect(ex.offsetsBl.dna_packed).toBeDefined();
    expect(ex.offsetsBl.fibres).toBeDefined();
    expect(ex.rootLiftWorldZ).toBeGreaterThan(0);
    // Capsid groups lift together as one shell; nozzle trio stays a rigid coaxial assembly.
    expect(ex.offsetsBl.gp48).toEqual(ex.offsetsBl.mcp);
    expect(ex.offsetsBl.gp47).toEqual(ex.offsetsBl.mcp);
    expect(ex.offsetsBl.crown_gp38).toEqual(ex.offsetsBl.nozzle_gp34);
    expect(ex.offsetsBl.channel_gp29).toEqual(ex.offsetsBl.nozzle_gp34);
    // Core, portal, adaptor, nozzle and fibres all receive a non-zero separation so the stack never collapses.
    for (const key of ["core_cap_gp37", "core_middle_gp36", "core_scaffold_gp35", "portal_gp30", "adaptor_gp33", "nozzle_gp34", "fibres"]) {
      const o = ex.offsetsBl[key];
      expect(Math.hypot(o[0], o[2]), key).toBeGreaterThan(1.0);
    }
  });

  it("applies exact shared offsets, lifts to canonical root pose, packs genome and restores docking state reversibly", () => {
    const ex = SCENE_SPEC.luz19.explodeLocal!;
    const { group, fibres } = makeSyntheticMolecularGroup();
    const ctrl = new DockingController();
    ctrl.bind(group);

    // 11 Grp nodes + 6 fibre nodes + 1 packed DNA node; Grp subunits are not double-moved.
    expect(ctrl.getInfo().explodeNodes).toBe(18);

    // Post-delivery docking state (channel formed, genome delivered, fibres bound).
    const state = computeDockingState(1.0, true, 0.35, false);
    ctrl.apply(state);

    const root = group.getObjectByName("LUZ19_Root")!;
    const basePos = root.position.clone();
    const dnaDelivery = group.getObjectByName("LUZ19_DNA_Delivery_Path")!;
    const coreChannel = group.getObjectByName("Core_Channel_Ejected_Assembly")!;
    const dnaPacked = group.getObjectByName("LUZ19_DNA_Packed")!;
    expect(dnaDelivery.visible).toBe(true);
    expect(coreChannel.visible).toBe(true);

    ctrl.setExploded(true);
    for (let i = 0; i < 160; i += 1) ctrl.update(0.1);
    ctrl.snapExplodedImmediate();

    for (const g of GROUPS) {
      const ge = group.getObjectByName(`Grp_${g}`)!;
      const expected = blenderToThree(ex.offsetsBl[g]);
      expect(ge.position.x, g).toBeCloseTo(expected[0], 5);
      expect(ge.position.y, g).toBeCloseTo(expected[1], 5);
      expect(ge.position.z, g).toBeCloseTo(expected[2], 5);
    }
    // Subunit local positions inside Grp never shift independently in web (no double offset).
    const firstSub = group.getObjectByName("LUZ19_mcp_0")!;
    expect(firstSub.position.x).toBeCloseTo(0.3, 6);

    // Fibres translate by the shared fibres offset.
    const fExpected = blenderToThree(ex.offsetsBl.fibres);
    for (const f of fibres) {
      expect(f.position.x).toBeCloseTo(fExpected[0], 5);
      expect(f.position.y).toBeCloseTo(fExpected[1], 5);
      expect(f.position.z).toBeCloseTo(fExpected[2], 5);
    }

    // Root lifts by rootLiftWorldZ relative to reference root and levels out.
    const ref = computeDockingState(ex.rootReferenceDockU, true, 0.35, false);
    const expectedRoot = blenderToThree([
      ref.originLocal[0],
      ref.originLocal[1],
      ref.originLocal[2] + ex.rootLiftWorldZ,
    ]);
    expect(root.position.x).toBeCloseTo(expectedRoot[0], 4);
    expect(root.position.y).toBeCloseTo(expectedRoot[1], 4);
    expect(root.position.z).toBeCloseTo(expectedRoot[2], 4);
    expect(root.position.distanceTo(basePos)).toBeGreaterThan(5);

    // Genome packed, delivery and channel hidden, fibre morphs neutral.
    expect(dnaPacked.scale.x).toBeCloseTo(1, 5);
    expect(dnaDelivery.visible).toBe(false);
    expect(coreChannel.visible).toBe(false);
    for (const f of fibres) {
      expect(f.morphTargetInfluences![0]).toBeCloseTo(0, 5);
      expect(f.morphTargetInfluences![1]).toBeCloseTo(0, 5);
    }

    // Reversibility: turning explode off restores exact unexploded docking state.
    ctrl.setExploded(false);
    for (let i = 0; i < 160; i += 1) ctrl.update(0.1);
    ctrl.snapExplodedImmediate();

    expect(root.position.x).toBeCloseTo(basePos.x, 5);
    expect(root.position.y).toBeCloseTo(basePos.y, 5);
    expect(root.position.z).toBeCloseTo(basePos.z, 5);
    for (const g of GROUPS) {
      const ge = group.getObjectByName(`Grp_${g}`)!;
      expect(ge.position.length()).toBeCloseTo(0, 6);
    }
    expect(dnaDelivery.visible).toBe(true);
    expect(coreChannel.visible).toBe(true);
  });
});
