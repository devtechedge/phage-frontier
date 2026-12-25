#!/usr/bin/env node
// Audit GLB material / extension / vertex-colour / extras survival.
// Usage: node audit_glb.mjs <dir-or-file> [...]
import { readFileSync, readdirSync, statSync, writeFileSync } from "node:fs";
import { join, basename } from "node:path";

function parseGlb(path) {
  const data = readFileSync(path);
  if (data.readUInt32LE(0) !== 0x46546c67) throw new Error("not GLB: " + path);
  const total = data.readUInt32LE(8);
  let off = 12;
  let json = null;
  let binBytes = 0;
  while (off < data.length) {
    const len = data.readUInt32LE(off);
    const type = data.readUInt32LE(off + 4);
    const chunk = data.subarray(off + 8, off + 8 + len);
    if (type === 0x4e4f534a) json = JSON.parse(chunk.toString("utf8"));
    else if (type === 0x004e4942) binBytes = len;
    off += 8 + len + ((4 - (len % 4)) % 4);
  }
  return { gltf: json, binBytes, totalBytes: data.length };
}

function audit(path) {
  const { gltf, binBytes, totalBytes } = parseGlb(path);
  const out = {
    file: basename(path),
    bytes: totalBytes,
    binBytes,
    generator: gltf.asset?.generator,
    version: gltf.asset?.version,
    extensionsUsed: gltf.extensionsUsed ?? [],
    extensionsRequired: gltf.extensionsRequired ?? [],
    images: (gltf.images ?? []).length,
    textures: (gltf.textures ?? []).length,
    samplers: (gltf.samplers ?? []).length,
    animations: (gltf.animations ?? []).length,
    materials: [],
    primitives: [],
    morphMeshes: [],
    extrasKeys: {},
    materialUsage: {},
  };
  const matName = (i) => gltf.materials?.[i]?.name ?? `<${i}>`;
  for (let i = 0; i < (gltf.materials ?? []).length; i++) {
    const m = gltf.materials[i];
    out.materials.push({
      index: i,
      name: m.name,
      doubleSided: m.doubleSided ?? false,
      alphaMode: m.alphaMode ?? "OPAQUE",
      alphaCutoff: m.alphaCutoff,
      pbr: m.pbrMetallicRoughness,
      emissiveFactor: m.emissiveFactor,
      extensions: m.extensions ? Object.keys(m.extensions) : [],
      extras: m.extras,
    });
  }
  for (let mi = 0; mi < (gltf.meshes ?? []).length; mi++) {
    const mesh = gltf.meshes[mi];
    for (let pi = 0; pi < mesh.primitives.length; pi++) {
      const p = mesh.primitives[pi];
      const attrs = Object.keys(p.attributes ?? {});
      const rec = {
        mesh: mesh.name,
        primitive: pi,
        material: p.material !== undefined ? matName(p.material) : null,
        attributes: attrs,
        hasColor0: attrs.includes("COLOR_0"),
        colorAccessor: p.attributes?.COLOR_0 !== undefined ? gltf.accessors[p.attributes.COLOR_0] : undefined,
        targets: (p.targets ?? []).length,
        targetNames: mesh.extras?.targetNames ?? null,
        mode: p.mode ?? 4,
      };
      out.primitives.push(rec);
      const k = String(rec.material);
      out.materialUsage[k] = (out.materialUsage[k] ?? 0) + 1;
    }
    if ((mesh.primitives ?? []).some((p) => (p.targets ?? []).length > 0)) {
      out.morphMeshes.push({ mesh: mesh.name, targets: mesh.primitives[0].targets.length, targetNames: mesh.extras?.targetNames ?? null });
    }
  }
  const extrasKeys = new Set();
  for (const n of gltf.nodes ?? []) for (const k of Object.keys(n.extras ?? {})) extrasKeys.add(k);
  out.extrasKeys = Object.fromEntries([...extrasKeys].sort().map((k) => [k, 0]));
  for (const n of gltf.nodes ?? []) for (const k of Object.keys(n.extras ?? {})) out.extrasKeys[k]++;
  // node material map for selected inspect/category
  out.nodeMaterialMap = (gltf.nodes ?? [])
    .filter((n) => n.mesh !== undefined)
    .map((n) => {
      const mats = new Set((gltf.meshes[n.mesh].primitives ?? []).map((p) => matName(p.material)));
      return { name: n.name, mats: [...mats], inspect: n.extras?.pf_inspect ?? null, category: n.extras?.pf_category ?? null, mesh: gltf.meshes[n.mesh].name };
    });
  return out;
}

const args = process.argv.slice(2);
const files = [];
for (const a of args) {
  if (statSync(a).isDirectory()) {
    for (const f of readdirSync(a)) if (f.endsWith(".glb")) files.push(join(a, f));
  } else files.push(a);
}
const results = files.map(audit);
for (const r of results) {
  console.log(`\n=== ${r.file} (${r.bytes} bytes, bin ${r.binBytes}) generator=${r.generator}`);
  console.log(`extensionsUsed=${JSON.stringify(r.extensionsUsed)} extensionsRequired=${JSON.stringify(r.extensionsRequired)} images=${r.images} textures=${r.textures} animations=${r.animations}`);
  console.log(`materials=${r.materials.length} primitives=${r.primitives.length} morphMeshes=${JSON.stringify(r.morphMeshes)}`);
  console.log(`extrasKeys=${JSON.stringify(r.extrasKeys)}`);
  console.log("primitives with COLOR_0:", r.primitives.filter((p) => p.hasColor0).map((p) => p.mesh).join(", ") || "(none)");
  for (const m of r.materials) {
    const pbr = m.pbr ?? {};
    console.log(`  mat[${m.index}] ${m.name} base=${JSON.stringify(pbr.baseColorFactor ?? [1, 1, 1, 1])} rough=${pbr.roughnessFactor ?? 1} metal=${pbr.metallicFactor ?? 1} emissive=${JSON.stringify(m.emissiveFactor ?? [0, 0, 0])} alpha=${m.alphaMode}${m.alphaCutoff !== undefined ? " cutoff=" + m.alphaCutoff : ""} ext=${JSON.stringify(m.extensions)} doubleSided=${m.doubleSided}`);
  }
}
if (process.env.AUDIT_JSON) writeFileSync(process.env.AUDIT_JSON, JSON.stringify(results, null, 2));
