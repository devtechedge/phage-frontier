/**
 * Procedural, clearly-labelled placeholder geometry used ONLY when a Blender-exported
 * GLB is missing or fails to load. The production exhibit always renders the GLBs
 * in public/assets/; these placeholders keep every control, inspection mapping and
 * camera preset functional (and honest about their status in the UI) during asset
 * outages or local development.
 *
 * Coordinates are glTF zone-local (Y up): Blender (x, y, z) -> (x, z, -y).
 */
import * as THREE from "three";
import type { AssetZoneId } from "../content/spec";

function std(
  color: string,
  options: { roughness?: number; metalness?: number; opacity?: number; emissive?: string; emissiveIntensity?: number; side?: THREE.Side } = {},
): THREE.MeshStandardMaterial {
  const mat = new THREE.MeshStandardMaterial({
    color: new THREE.Color(color),
    roughness: options.roughness ?? 0.42,
    metalness: options.metalness ?? 0.08,
    transparent: options.opacity !== undefined,
    opacity: options.opacity ?? 1,
    emissive: new THREE.Color(options.emissive ?? "#000000"),
    emissiveIntensity: options.emissiveIntensity ?? 0,
    side: options.side ?? THREE.FrontSide,
    depthWrite: options.opacity === undefined,
  });
  return mat;
}

function mesh(
  name: string,
  geometry: THREE.BufferGeometry,
  material: THREE.Material,
  inspectId?: string,
): THREE.Mesh {
  const m = new THREE.Mesh(geometry, material);
  m.name = name;
  if (inspectId) {
    m.userData.pf_inspect = inspectId;
    m.userData.pf_category = inspectId;
  }
  m.userData.pf_fallback = true;
  return m;
}

function tube(points: THREE.Vector3[], radius: number, segments = 24): THREE.TubeGeometry {
  const curve = new THREE.CatmullRomCurve3(points, false, "catmullrom", 0.5);
  return new THREE.TubeGeometry(curve, segments, radius, 8, false);
}

function buildAirway(): THREE.Group {
  const group = new THREE.Group();
  group.name = "Fallback_Airway";

  // Align the schematic bronchial lumen with the opening camera's line of sight
  // (Blender camera [13.5,-27,13] -> target [-1,0.5,-2.5]) so the fallback reads
  // as looking down an airway rather than at the outside of a tube.
  const camPos = new THREE.Vector3(13.5, 13, 27);
  const camTarget = new THREE.Vector3(-1, -2.5, -0.5);
  const forward = camTarget.clone().sub(camPos).normalize();
  const lumen = new THREE.Group();
  lumen.name = "Fallback_Airway_Environment";
  lumen.userData.pf_role = "human_airway_epithelium_environment";
  lumen.position.copy(camTarget).addScaledVector(forward, 4);
  lumen.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), forward);

  const wallMat = std("#8a6252", { roughness: 0.68, opacity: 0.3, side: THREE.DoubleSide });
  const mucusMat = std("#c7a468", { roughness: 0.32, opacity: 0.12, side: THREE.DoubleSide });
  const ciliaMat = std("#d9cbb0", { roughness: 0.5, opacity: 0.75 });

  const wall = new THREE.Mesh(new THREE.CylinderGeometry(8.6, 8.6, 32, 48, 1, true), wallMat);
  wall.name = "Airway_Epithelium_Fallback";
  lumen.add(wall);

  const mucus = new THREE.Mesh(new THREE.CylinderGeometry(7.4, 7.4, 32, 40, 1, true), mucusMat);
  mucus.name = "Airway_Mucus_Blanket";
  mucus.userData.pf_role = "airway_mucus_environment";
  lumen.add(mucus);

  for (let i = 0; i < 48; i += 1) {
    const a = (i / 48) * Math.PI * 2;
    const y = -14 + (i % 12) * 2.5;
    const c = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 1.6, 5), ciliaMat);
    c.name = `Cilia_Band_${i}`;
    c.userData.pf_role = "human_epithelial_cilia_environment";
    c.position.set(Math.sin(a) * 8.3, y, Math.cos(a) * 8.3);
    c.lookAt(0, y, 0);
    c.rotateX(Math.PI / 2);
    lumen.add(c);
  }
  group.add(lumen);

  const plaque = new THREE.Group();
  plaque.name = "Fallback_Airway_Biofilm";
  plaque.position.copy(camTarget).addScaledVector(forward, 6).add(new THREE.Vector3(-2.4, -2.6, 2.4));
  const epsMat = std("#a7b78c", { roughness: 0.3, opacity: 0.4 });
  const rodMat = std("#86a681", { roughness: 0.42 });
  const eps = new THREE.Mesh(new THREE.IcosahedronGeometry(2.2, 3), epsMat);
  eps.name = "Biofilm_Plaque_EPS_Sheath";
  eps.userData.pf_inspect = "matrix";
  eps.scale.set(1.9, 0.5, 1.3);
  plaque.add(eps);

  for (let i = 0; i < 18; i += 1) {
    const angle = i * 2.399;
    const rad = 0.4 + (i % 5) * 0.4;
    const rod = new THREE.Mesh(new THREE.CapsuleGeometry(0.2, 0.7, 3, 8), rodMat);
    rod.name = `Biofilm_Plaque_Rod_${i}`;
    rod.userData.pf_inspect = "outer_membrane";
    rod.position.set(Math.cos(angle) * rad * 1.5, Math.sin(angle * 1.7) * 0.22, Math.sin(angle) * rad);
    rod.rotation.set(angle * 0.7, angle, angle * 0.4);
    plaque.add(rod);
  }
  group.add(plaque);

  const dropMat = std("#cfe3df", { roughness: 0.15, opacity: 0.32 });
  for (let i = 0; i < 6; i += 1) {
    const drop = new THREE.Mesh(new THREE.SphereGeometry(0.2 + (i % 3) * 0.07, 12, 10), dropMat);
    drop.name = `Nebulised_Microdroplet_${i}`;
    drop.userData.pf_role = "nebulised_microdroplet_carriers_phages_inside_are_subscale";
    drop.position.copy(camTarget).addScaledVector(forward, 10 + i * 2).add(new THREE.Vector3(2.5 + i * 0.9, 1.2 + Math.sin(i) * 1.3, 1.5));
    group.add(drop);
  }
  return group;
}

function buildBiofilm(): THREE.Group {
  const group = new THREE.Group();
  group.name = "Fallback_Biofilm";

  const substratum = mesh(
    "Biofilm_Mucus_Substratum",
    new THREE.BoxGeometry(70, 2, 60),
    std("#6f6350", { roughness: 0.5, opacity: 0.8 }),
  );
  substratum.userData.pf_role = "mucus_substratum";
  substratum.position.set(0, -11, 0);
  group.add(substratum);

  const rodMat = std("#7f9e79", { roughness: 0.42 });
  const rodGeo = new THREE.CapsuleGeometry(3.25, 16, 5, 14);
  const colonies: [number, number, number][] = [
    [-40, -23, 9],
    [8, -29, 11],
    [46, -26, 8],
    [-22, 25, 12],
    [34, 26, 10],
  ];
  colonies.forEach(([cx, cz, cy], ci) => {
    for (let k = 0; k < 12; k += 1) {
      const a = (k / 12) * Math.PI * 2 + ci;
      const rr = 6 + (k % 4) * 3.2;
      const rod = mesh(`Biofilm_Rod_${ci}_${k}`, rodGeo, rodMat, "outer_membrane");
      rod.position.set(cx + Math.cos(a) * rr, cy - 4 + ((k * 7) % 11), cz + Math.sin(a) * rr * 0.85);
      rod.rotation.set((k % 3) * 0.4, a, ((k + ci) % 4) * 0.45);
      group.add(rod);
    }
  });

  const matrixMat = std("#b4c39d", { roughness: 0.25, opacity: 0.24, emissive: "#3d4a35", emissiveIntensity: 0.25 });
  const matrixGeo = new THREE.IcosahedronGeometry(1, 3);
  for (let ci = 0; ci < 5; ci += 1) {
    const [cx, cz, cy] = colonies[ci];
    const dome = mesh(`Biofilm_EPS_Dome_${ci}`, matrixGeo, matrixMat, "matrix");
    dome.position.set(cx, cy + 2, cz);
    dome.scale.set(17, 11, 15);
    group.add(dome);
  }
  const strandMat = std("#d8c9a4", { roughness: 0.4, opacity: 0.7 });
  for (let i = 0; i < 14; i += 1) {
    const a = colonies[i % 5];
    const b = colonies[(i + 1) % 5];
    const strand = mesh(
      `Biofilm_EPS_Strand_${i}`,
      tube(
        [
          new THREE.Vector3(a[0], a[2] + 4, a[1]),
          new THREE.Vector3((a[0] + b[0]) / 2, (a[2] + b[2]) / 2 + 12, (a[1] + b[1]) / 2),
          new THREE.Vector3(b[0], b[2] + 4, b[1]),
        ],
        0.22,
        20,
      ),
      strandMat,
      "matrix",
    );
    group.add(strand);
  }
  return group;
}

function buildMolecularContent(): THREE.Group {
  const content = new THREE.Group();
  content.name = "Fallback_Molecular_Content";

  // --- LUZ19 virion, in molecular-zone units (1 unit = 10 nm) ---
  const root = new THREE.Group();
  root.name = "LUZ19_Root";
  root.userData.pf_category = "luz19_root";
  root.userData.pf_inspect = "capsid";
  // Blender hover origin [-64.5, -9.5, 24.252] -> glTF [-64.5, 24.252, 9.5]
  root.position.set(-64.5, 24.252, 9.5);
  root.rotation.set(-Math.PI / 2, 0, 0);
  content.add(root);

  const capsidMat = std("#8fb4ae", { roughness: 0.3, metalness: 0.12, emissive: "#182826", emissiveIntensity: 0.4 });
  const capsid = mesh("LUZ19_gp32_000", new THREE.IcosahedronGeometry(3.18, 2), capsidMat, "capsid");
  root.add(capsid);

  const decoMat = std("#cfaa7c", { roughness: 0.36 });
  const decoGeo = new THREE.SphereGeometry(0.42, 12, 10);
  for (let i = 0; i < 42; i += 1) {
    const y = 1 - (i / 41) * 2;
    const radius = Math.sqrt(Math.max(0, 1 - y * y));
    const theta = i * 2.399963;
    const deco = mesh(`LUZ19_gp48_${String(i).padStart(3, "0")}`, decoGeo, decoMat, "decoration");
    deco.position.set(Math.cos(theta) * radius * 3.12, y * 3.12, Math.sin(theta) * radius * 3.12);
    root.add(deco);
  }

  const portalMat = std("#b98e65", { roughness: 0.34 });
  const portal = mesh("LUZ19_gp30_000", new THREE.CylinderGeometry(0.95, 0.95, 1.05, 24, 1, true), portalMat, "portal");
  portal.position.y = 2.75;
  root.add(portal);

  const adaptorMat = std("#c79f76", { roughness: 0.36 });
  const adaptor = mesh("LUZ19_gp33_000", new THREE.CylinderGeometry(0.72, 0.62, 0.62, 20), adaptorMat, "adaptor");
  adaptor.position.y = 3.58;
  root.add(adaptor);

  const coreMat = std("#e0cda2", { roughness: 0.3, emissive: "#3a2e1a", emissiveIntensity: 0.35 });
  const core = mesh("LUZ19_gp36_000", new THREE.CylinderGeometry(0.36, 0.32, 1.6, 16), coreMat, "core");
  core.position.y = 1.3;
  root.add(core);

  const nozzleMat = std("#b57e60", { roughness: 0.34 });
  const nozzle = mesh("LUZ19_gp34_000", new THREE.CylinderGeometry(0.58, 0.3, 1.1, 18), nozzleMat, "nozzle");
  nozzle.position.y = 4.45;
  root.add(nozzle);

  const channelMat = std("#edd9af", { roughness: 0.25, emissive: "#4a3a1c", emissiveIntensity: 0.5 });
  const channel = mesh("LUZ19_gp29_000", new THREE.CylinderGeometry(0.12, 0.12, 0.9, 10), channelMat, "channel");
  channel.position.y = 4.6;
  root.add(channel);

  const fibreMat = std("#e7dfd0", { roughness: 0.38 });
  const fibreGeo = tube(
    [new THREE.Vector3(0.55, 4.25, 0), new THREE.Vector3(2.6, 5.4, 0.4), new THREE.Vector3(4.8, 7.0, 0.2), new THREE.Vector3(6.2, 8.9, -0.3)],
    0.17,
    20,
  );
  for (let i = 0; i < 6; i += 1) {
    const fibre = mesh(`LUZ19_Fibre_${i}`, fibreGeo, fibreMat, "fibres");
    fibre.rotation.y = (i / 6) * Math.PI * 2;
    root.add(fibre);
  }

  const dnaMat = std("#d7a768", { roughness: 0.3, emissive: "#5a3f1b", emissiveIntensity: 0.55 });
  const dna = mesh("LUZ19_DNA_Packed", new THREE.TorusKnotGeometry(1.55, 0.12, 96, 8, 2, 3), dnaMat, "dna");
  dna.position.y = -0.35;
  dna.scale.set(1, 0.62, 1);
  root.add(dna);

  const delivery = mesh(
    "LUZ19_DNA_Delivery_Path",
    tube(
      [new THREE.Vector3(0, 4.65, 0), new THREE.Vector3(0, 8.0, 0), new THREE.Vector3(0.5, 11.5, 0.4), new THREE.Vector3(-0.4, 14.5, -0.3)],
      0.1,
      28,
    ),
    dnaMat,
    "dna",
  );
  delivery.visible = false;
  root.add(delivery);

  const channelAssembly = new THREE.Group();
  channelAssembly.name = "Core_Channel_Ejected_Assembly";
  channelAssembly.userData.pf_inspect = "core";
  channelAssembly.userData.pf_category = "core_channel_formed";
  channelAssembly.position.y = 4.92;
  for (let tier = 0; tier < 4; tier += 1) {
    for (let s = 0; s < 6; s += 1) {
      const a = (s / 6) * Math.PI * 2 + tier * 0.3;
      const sub = mesh(`CoreChannel_T${tier}_S${s}`, new THREE.SphereGeometry(0.16, 8, 6), coreMat, "core");
      sub.position.set(Math.cos(a) * (0.7 + tier * 0.12), 0.5 + tier * 0.85, Math.sin(a) * (0.7 + tier * 0.12));
      channelAssembly.add(sub);
    }
  }
  channelAssembly.scale.setScalar(0.02);
  root.add(channelAssembly);

  // --- Hero Gram-negative bacterium: centre at glTF (0, -32.5, 0), long axis X ---
  const envelope = new THREE.Group();
  envelope.name = "Fallback_Molecular_Bacterium";
  content.add(envelope);
  const capsuleGeo = new THREE.CapsuleGeometry(32.5, 196, 10, 28);
  capsuleGeo.rotateZ(Math.PI / 2);
  const omMat = std("#6f9a93", { roughness: 0.35, opacity: 0.2, side: THREE.DoubleSide });
  const om = mesh("Envelope_OuterMembrane_Keep", capsuleGeo, omMat, "outer_membrane");
  om.position.set(0, -32.5, 0);
  envelope.add(om);

  const innerGeo = new THREE.CapsuleGeometry(29.4, 196, 10, 24);
  innerGeo.rotateZ(Math.PI / 2);
  const imMat = std("#9db8ac", { roughness: 0.4, opacity: 0.16, side: THREE.DoubleSide });
  const im = mesh("Envelope_InnerMembrane_Keep", innerGeo, imMat, "inner_membrane");
  im.position.set(0, -32.5, 0);
  envelope.add(im);

  const pgGeo = new THREE.CapsuleGeometry(30.6, 196, 10, 24);
  pgGeo.rotateZ(Math.PI / 2);
  const pgMat = std("#c6ac7d", { roughness: 0.45, opacity: 0.26, side: THREE.DoubleSide });
  const pg = mesh("Envelope_Peptidoglycan_Keep", pgGeo, pgMat, "peptidoglycan");
  pg.position.set(0, -32.5, 0);
  envelope.add(pg);

  const piliMat = std("#d8cdb7", { roughness: 0.4 });
  const pores: [number, number][] = [
    [-80, -7.5],
    [-61, -10],
    [-86, 5],
    [-53, -3.5],
    [80, 6],
    [64, 10],
  ];
  const buildPili = (short: boolean, visible: boolean): THREE.Group => {
    const g = new THREE.Group();
    g.name = short ? "TypeIV_Pili_Reduced" : "TypeIV_Pili_Full";
    g.visible = visible;
    pores.forEach(([bx, by], idx) => {
      const base = new THREE.Vector3(bx, by, Math.sqrt(Math.max(1, 32.5 * 32.5 - by * by)));
      const len = short ? 9 : 30 + (idx % 3) * 5;
      const tip = new THREE.Vector3(base.x - len * 0.4, base.y + len * 0.35, base.z + len * 0.7);
      const mid = new THREE.Vector3((base.x + tip.x) / 2 + 3, (base.y + tip.y) / 2 + 3, (base.z + tip.z) / 2 + 4);
      const p = mesh(`TypeIV_Pilus_${short ? "Short" : "Full"}_${idx}`, tube([base, mid, tip], 0.27, 22), piliMat, "pili");
      g.add(p);
    });
    return g;
  };
  envelope.add(buildPili(false, true));
  envelope.add(buildPili(true, false));

  const ref = mesh("Reference_Bacterium_WholeRod", capsuleGeo, std("#75968f", { roughness: 0.4, opacity: 0.55 }), "outer_membrane");
  ref.userData.pf_role = "scale_reference_companion_bacterium";
  ref.position.set(62, -30, -76);
  ref.rotation.set(0.08, 0.42, -0.05);
  content.add(ref);

  // Illustrative cocktail companion silhouettes, hidden until the comparison toggle is on.
  for (let i = 0; i < 2; i += 1) {
    const comp = new THREE.Group();
    comp.name = `Cocktail_Companion_Virion_${i}_Root`;
    comp.userData.pf_role = "illustrative_cocktail_companion_silhouette";
    comp.position.set(i === 0 ? -30 : -96, i === 0 ? 24 : 28, i === 0 ? -26 : -22);
    comp.rotation.set(0.25 * (i + 1), 0.8 * i, 0.35);
    const body = mesh(
      `Cocktail_Companion_Capsid_${i}`,
      new THREE.IcosahedronGeometry(3.1, 1),
      std(i === 0 ? "#c99c6f" : "#8a9fb0", { roughness: 0.4 }),
    );
    body.userData.pf_role = "illustrative_cocktail_companion_silhouette";
    comp.add(body);
    const tail = mesh(
      `Cocktail_Companion_ShortTail_${i}`,
      new THREE.ConeGeometry(0.8, 2.4, 14),
      std("#b58e6b", { roughness: 0.4 }),
    );
    tail.userData.pf_role = "illustrative_cocktail_companion_silhouette";
    tail.position.y = 4.2;
    comp.add(tail);
    comp.visible = false;
    content.add(comp);
  }

  return content;
}

function buildPathway(): THREE.Group {
  const group = new THREE.Group();
  group.name = "Fallback_Pathway";
  const plinth = mesh("Pathway_Basalt_Plinth", new THREE.BoxGeometry(84, 2.4, 50), std("#2a3233", { roughness: 0.5 }));
  plinth.position.y = -1.2;
  plinth.userData.pf_role = "therapeutic_pathway_display_plinth";
  group.add(plinth);
  const tileMat = std("#c7bfae", { roughness: 0.4 });
  const cardMat = std("#c7bfae", { roughness: 0.4 });
  for (let i = 0; i < 5; i += 1) {
    const tile = mesh(`Pathway_Step_Tile_${i + 1}`, new THREE.BoxGeometry(13.2, 1.4, 12.5), tileMat);
    tile.position.set(-30 + i * 15, 0.7, 9 - 0.00625 * (-30 + i * 15) ** 2);
    group.add(tile);
    // standing label card mirrors the Blender step cards (base on the tile top)
    const card = mesh(`Pathway_Step_Card_${i + 1}`, new THREE.BoxGeometry(11.6, 4.8, 0.8), cardMat);
    card.position.set(-30 + i * 15, 3.8, 9 - 0.00625 * (-30 + i * 15) ** 2 + 2.2);
    group.add(card);
    const strip = mesh(
      `Pathway_Step_Accent_${i + 1}`,
      new THREE.BoxGeometry(11.0, 0.55, 0.26),
      std(i < 4 ? "#5d9a97" : "#c98e70", { roughness: 0.32 }),
    );
    strip.position.set(-30 + i * 15, 5.9, 9 - 0.00625 * (-30 + i * 15) ** 2 + 1.66);
    group.add(strip);
  }
  return group;
}

/** Fallback teaching cell, at the same molecular-local centre as the Blender teaching cell. */
export function buildFallbackTeaching(): THREE.Group {
  const group = new THREE.Group();
  group.name = "Fallback_Teaching_Cell";
  const centre = new THREE.Vector3(165, -32.5, -95);
  const patchMat = std("#7b9c95", { roughness: 0.36, opacity: 0.62, side: THREE.DoubleSide });
  for (let i = 0; i < 4; i += 1) {
    const patch = mesh(`Teach_Envelope_Patch_${i}`, new THREE.SphereGeometry(30, 20, 14), patchMat, "outer_membrane");
    patch.scale.set(3.55, 1, 1);
    const mid = THREE.MathUtils.degToRad([43, 133.5, 223.5, 313.5][i]);
    patch.position.copy(centre).add(new THREE.Vector3(0, Math.cos(mid) * 8, -Math.sin(mid) * 8));
    group.add(patch);
  }
  const synthMat = std("#d9c79c", { roughness: 0.35, emissive: "#4a3a1c", emissiveIntensity: 0.4 });
  for (let i = 0; i < 10; i += 1) {
    const unit = mesh(`Teach_Synth_Unit_${i}`, new THREE.SphereGeometry(1.5, 10, 8), synthMat);
    unit.position.set(centre.x - 60 + i * 13.5, centre.y + Math.sin(i * 1.3) * 10, centre.z + Math.cos(i * 0.9) * 12);
    unit.scale.setScalar(0.001);
    group.add(unit);
  }
  const phageMat = std("#e2d6bf", { roughness: 0.34 });
  for (let i = 0; i < 6; i += 1) {
    const attaching = mesh(`Teach_Attaching_Virion_${i}`, new THREE.IcosahedronGeometry(2.3, 1), phageMat, "capsid");
    attaching.position.set(centre.x - 75 + i * 30, centre.y + 52 + (i % 3) * 6, centre.z + (i % 2 ? 18 : -18));
    group.add(attaching);
  }
  for (let i = 0; i < 10; i += 1) {
    const progeny = mesh(`Teach_Progeny_Virion_${i}`, new THREE.IcosahedronGeometry(2.1, 1), phageMat, "capsid");
    progeny.position.set(centre.x - 55 + (i % 5) * 27, centre.y + ((i * 7) % 19) - 9, centre.z + ((i * 11) % 23) - 11);
    progeny.scale.setScalar(0.001);
    group.add(progeny);
  }
  return group;
}

/** Build the placeholder for a zone. Always tagged so the UI can report the fallback state. */
export function buildFallbackZone(id: AssetZoneId): THREE.Group {
  switch (id) {
    case "airway":
      return buildAirway();
    case "biofilm":
      return buildBiofilm();
    case "molecular":
      return buildMolecularContent();
    case "pathway":
      return buildPathway();
    case "teaching":
      return buildFallbackTeaching();
    default:
      return new THREE.Group();
  }
}
