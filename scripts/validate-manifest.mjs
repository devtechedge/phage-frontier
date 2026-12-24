#!/usr/bin/env node
/**
 * Validate public/assets/manifest.json against the files actually on disk.
 *
 * The manifest is written by scripts/blender_task.py export. Browser assets are
 * hashed and size-checked here so a missing or truncated GLB fails CI before a
 * broken viewer reaches production.
 */
import { createHash } from "node:crypto";
import { readFileSync, statSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const ASSETS = resolve(ROOT, "public", "assets");
const MANIFEST = resolve(ASSETS, "manifest.json");

function fail(message) {
  console.error(`MANIFEST INVALID: ${message}`);
  process.exit(1);
}

let manifest;
try {
  manifest = JSON.parse(readFileSync(MANIFEST, "utf8"));
} catch (error) {
  fail(`cannot read ${MANIFEST}: ${error.message}`);
}

if (!manifest.generatedAt || Number.isNaN(Date.parse(manifest.generatedAt))) {
  fail("generatedAt must be an ISO timestamp");
}
if (typeof manifest.sourceSha256 !== "string" || !/^[a-f0-9]{64}$/i.test(manifest.sourceSha256)) {
  fail("sourceSha256 must be a 64-character hexadecimal digest");
}
if (!Array.isArray(manifest.zones) || manifest.zones.length === 0) {
  fail("zones must be a non-empty array");
}

const expectedIds = new Set(["airway", "biofilm", "molecular", "pathway", "teaching"]);
const seen = new Set();
for (const zone of manifest.zones) {
  if (!expectedIds.has(zone.id)) fail(`unexpected zone id: ${zone.id}`);
  if (seen.has(zone.id)) fail(`duplicate zone id: ${zone.id}`);
  seen.add(zone.id);

  if (typeof zone.file !== "string" || !/^[a-z0-9_-]+\.glb$/i.test(zone.file)) {
    fail(`zone ${zone.id} has an invalid GLB filename`);
  }
  const path = resolve(ASSETS, zone.file);
  let size;
  try {
    size = statSync(path).size;
  } catch {
    fail(`zone ${zone.id} points at a missing file: ${zone.file}`);
  }
  if (size !== zone.bytes) fail(`zone ${zone.id} size mismatch: manifest ${zone.bytes}, disk ${size}`);
  if (!Number.isInteger(zone.nodes) || zone.nodes <= 0) fail(`zone ${zone.id} has no nodes`);
  if (!Number.isInteger(zone.triangles) || zone.triangles <= 0) fail(`zone ${zone.id} has no triangles`);

  const digest = createHash("sha256").update(readFileSync(path)).digest("hex");
  if (digest !== String(zone.sha256).toLowerCase()) {
    fail(`zone ${zone.id} sha256 mismatch: manifest ${zone.sha256}, disk ${digest}`);
  }
  console.log(
    `ok ${zone.id.padEnd(9)} ${String(zone.bytes).padStart(10)} bytes  ${String(zone.triangles).padStart(9)} tris  ${String(zone.nodes).padStart(5)} nodes  ${zone.file}`,
  );
}

for (const required of ["airway", "biofilm", "molecular", "pathway"]) {
  if (!seen.has(required)) fail(`required zone missing from manifest: ${required}`);
}

console.log(`MANIFEST VALID (${manifest.zones.length} zones, ${manifest.zones.reduce((n, z) => n + z.bytes, 0)} bytes)`);
