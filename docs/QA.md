# Quality Assurance and Verification

All results below were measured on the target laptop unless a line explicitly
says otherwise. Raw logs and manifests are in `qa/`.

## 1. Apparatus

- **Laptop:** ASUS Vivobook 16 (`X1607QA_X1607QA`), Qualcomm Snapdragon X
  (`X126100`), 8 cores, 16 GB RAM, Qualcomm Adreno X1-45 integrated graphics,
  driver `31.0.137.0`, Windows-on-ARM64.
- **Blender:** installed native ARM64 `C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`,
  version **5.3.1**, build `6dba84d904e6`, bundled Python 3.13.13, NumPy 2.3.4.
- **Browser:** Google Chrome (installed), headless, ANGLE D3D11 on the Adreno
  X1-45; Playwright 1.55.
- **Bun:** 1.4.4 native ARM64.

The hardware benchmark (`qa/hardware_benchmark.md`, `qa/hardware_benchmark.json`)
is the source for the engine decision. Cycles exposes only the Snapdragon CPU
device; EEVEE on Vulkan was rejected after identical scene renders changed from
pixel mean 0.2862 to 0.6837 (bleached). Cycles CPU with OpenImageDenoise is
used for all path-traced stills.

## 2. Blender scene

Command (final rebuild):

```powershell
python scripts/blender_task.py build
python scripts/blender_task.py validate
```

- Build output: `project/phage_frontier.blend`, **35,130,522 bytes**, SHA-256
  `fd6480ee659e2364965ad19841e4ef367c5c05efda2a28a3115d2e4fea7de8f6`;
  `qa/last_known_good/phage_frontier_last_good.blend` has the same digest.
- Scene census: **1,149 objects** (1,066 meshes, 28 empties, 8 cameras, 17 lights,
  28 template metaballs, 2 curves), 29 collections, 49 materials, 3370 driver
  functions across 937 objects, 288-frame timeline at 24 fps.
- `qa/scene_validation.json`: **52/52 checks passed, 0 failed, 0 warnings**
  (`ok: true`, generated 2026-12-24T20:03:52Z).
  Checks cover collection hierarchy, all eight camera presets, lens/DOF/scale
  bars, default `PF_Controller` properties, staged simple-expression driver DAG,
  functional propagation (`u=0.7`: `g_dock=0.969`, `s_bind=1.000`,
  `s_channel=0.884`, `s_genome=0`; `u=0.9`: `s_genome=0.670`;
  non-compatible: `g_dock=0`; `lytic_u=0.95`: `lysis=0.768`), required materials,
  finite transforms/vertices, 68 key objects, shape-keyed fibres, embedded
  guardrail texts and LUZ19 invariants (`hasContractileSheath: false`, six
  fibres, 43,548 bp).

### Scene defects found and corrected during production

1. Initial render batch produced eight identical airway images because
   timeline markers bind cameras and override `scene.camera` at frame 1. The
   render task now detaches marker cameras for the session and restores them.
2. The first draft phage portrait showed no virion (hover at local z ~24 vs a
   camera target at z ~4.8). The portrait state now docks at `u=0.56`, with
   capsid and envelope cutaways off.
3. The teaching cell was created at world x=165 but not parented to the
   molecular zone at x=2000. It is now under `Teaching_Cell_Root` parented to
   `ZoneRoot_molecular`; the teaching plate is rendered at `lytic_u=0.95` so
   patches open and progeny are visible.
4. Envelope cross-sections now cut the wedge at the docking site so the
   multilayered OM/periplasm/PG/IM and the ejected core channel are readable.
5. A stray `TypeIV_Pili_Full` driver re-showed one pili tube during the
   teaching render; render isolation now mutes hidden objects' visibility
   F-curves for that session.

The full four-cycle critique/refine log, including draft-vs-revised pixel
statistics and known defects, is in `qa/render_notes.md`.

## 3. Blender GLB export

```powershell
python scripts/blender_task.py export
node scripts/validate-manifest.mjs
```

Final export (`public/assets/manifest.json`, generated 2026-12-24T20:04:00Z):

| Zone | File | Bytes | Nodes | Meshes | Triangles | Materials |
|---|---|---:|---:|---:|---:|---:|
| airway | `airway.glb` | 7,311,508 | 20 | 19 | 404,468 | 12 |
| biofilm | `biofilm.glb` | 3,587,504 | 11 | 10 | 184,632 | 5 |
| molecular | `molecular.glb` | 16,861,996 | 927 | 57 | 2,018,056 | 24 |
| pathway | `pathway.glb` | 8,496,932 | 35 | 34 | 348,768 | 8 |
| teaching | `teaching.glb` | 208,056 | 55 | 7 | 18,080 | 4 |
| **total** | **5 GLBs** | **36,465,996** | **1,048** | **127** | **2,974,004** | |

`validate-manifest.mjs` re-hashes each file on disk: **MANIFEST VALID (5 zones,
36,465,996 bytes)**. `molecular.glb` carries six fibre meshes with
`Bind_Pilus` and `Miss_Unbound` morph targets and 203 `pf_default_hidden`
nodes for the default cutaway/hidden states. No cameras, lights, animations,
or templates are exported. Full per-node evidence: `qa/export_manifest.json`.

## 4. Blender renders

All ten final plates below were rendered from the final `.blend`
(`fd6480ee…`) using Cycles CPU + OpenImageDenoise on the target laptop.

| Profile | Camera | Resolution | Samples | Time (s) | Peak MB | Pixel mean | Pixel std |
|---|---|---|---:|---:|---:|---:|---:|
| hero | `airway_overview` | 1920x1080 | 64 | 1449.5 | 1948.3 | 0.379 | 0.231 |
| hero | `phage_portrait` | 1920x1080 | 64 | 387.1 | 2054.9 | 0.454 | 0.302 |
| standard | `airway_overview` | 1280x720 | 36 | 508.6 | 1368.4 | 0.380 | 0.232 |
| standard | `biofilm_surface` | 1280x720 | 36 | 191.3 | 1298.7 | 0.275 | 0.153 |
| standard | `phage_portrait` | 1280x720 | 36 | 175.2 | 1368.4 | 0.455 | 0.301 |
| standard | `receptor_docking` | 1280x720 | 36 | 126.0 | 1490.3 | 0.344 | 0.307 |
| standard | `envelope_cross_section` | 1280x720 | 36 | 217.2 | 1504.2 | 0.368 | 0.300 |
| standard | `exploded_molecular` | 1280x720 | 36 | 61.9 | 1490.3 | 0.190 | 0.188 |
| standard | `therapeutic_pathway` | 1280x720 | 36 | 78.9 | 1490.3 | 0.250 | 0.260 |
| standard | `teaching_lifecycle` | 1280x720 | 36 | 85.1 | 1280.6 | 0.164 | 0.174 |

Outputs are under `renders/hero/` and `renders/standard/`.

The per-entry timings include the actual measured values in
`qa/render_manifest.json`. Rendering uses Cycles CPU + OIDN; a failed render is
written to `<name>.failed.png` and never overwrites a good deliverable.

## 5. Web build and tests

Commands run from the repo root:

```powershell
bun run --bun typecheck
bun run --bun test
bun run --bun build
bun run validate:manifest
bun run --bun test:e2e
```

- `bun run --bun typecheck` → exit 0.
- `bun run --bun test` → **6 test files, 193 tests passed**, exit 0. This
  includes all 56 golden docking states checked against
  `tests/docking_golden.json` at `1e-9` tolerance and 193 total unit tests
  across kinematics, lytic cycle, clock, scale/camera metadata and store.
- `bun run --bun build` → exit 0; emits `dist/index.html`, CSS, the app chunk,
  the Three.js vendor chunk, and copies all five GLBs plus `manifest.json`.
- `bun run validate:manifest` → **MANIFEST VALID (5 zones, 36,465,996 bytes)**.

### Playwright end-to-end

Command:

```powershell
bun run --bun test:e2e
```

Final result: **20 passed, 2 skipped, exit 0 (1.5m)**.

- `desktop-chromium`: 10 passed, 1 skipped (mobile-only layout test).
- `mobile-chromium`: 10 passed, 1 skipped (desktop-only orbit/wheel/pan test).
- The two skips are intentional project-specific checks, not failures.
- Playwright tracing is disabled in `playwright.config.ts`; failure screenshots
  and error context remain enabled. This avoids a trace-writer `ENOENT` race
  observed on this Windows-on-ARM64 setup when two suites share
  `test-results/`.
- GitHub Actions CI runs the five-test software-WebGL smoke subset
  (`boots`, deterministic docking, generic lytic mode, clinical evidence,
  missing-GLB fallback) on `desktop-chromium`. The full 22-test desktop+mobile
  suite was run locally on the Adreno target; SwiftShader on a 2-core runner
  takes about 3 minutes per heavy test and timed out on the full interaction
  suite, so CI keeps the paths that complete in software WebGL.

The E2E suite exercises real GLB loading, all eight cameras, all four scale
stops, orbit/zoom/pan and re-framing, inspection isolation, docking
compatibility/resistance/biofilm states, play/pause/step/reset/speed, generic
lytic mode and disclaimer, comparison/labels/exploded toggles, the clinical
evidence drawer, the mobile viewport, and the missing-GLB fallback path.

### Exhibit screenshots and live verification

Live URL: [https://phage-frontier.vercel.app](https://phage-frontier.vercel.app)
(Vercel project `devtechedge1/phage-frontier`, ready in 36 s).

- HTTP check: root HTTP 200, title
  `THE PHAGE FRONTIER - A Living Journey Through Targeted Bacterial Therapy`,
  strict CSP present; `/assets/airway.glb` 7,311,508 bytes,
  `/assets/manifest.json` 44,827 bytes, `/theme-boot.js` 544 bytes and
  `/robots.txt` 79 bytes all HTTP 200.
- `bun scripts/verify-production.mjs https://phage-frontier.vercel.app`:
  **ok: true**, ready in **3059 ms**, all five GLBs loaded as `glb`, zero
  console errors, zero page errors, zero failed requests, zero outside-origin
  requests. Saved to `qa/live-production.json`.
- `bun scripts/capture-screenshots.mjs` with
  `E2E_BASE_URL=https://phage-frontier.vercel.app`: **12 screenshots**
  (1440x900 desktop and 390x844 mobile) saved to `docs/screenshots/`.
  `docs/screenshots/capture-report.json` records all 12 controller states and
  confirms all five zones are loaded from GLB.
- `bun scripts/capture-web-film.mjs` against the live URL captured **19
  storyboard keyframes**; `python scripts/encode_film.py` produced
  `animation/phage_frontier_film.mp4` (1,282,203 bytes, H.264, 19 s,
  1280x720, 24 fps) and `.webm` (1,970,907 bytes, VP9).

Evidence files:

- `docs/screenshots/01..12-*.png` and `docs/screenshots/capture-report.json`
- `qa/e2e_final.log`
- `qa/live-production.json`
- `qa/render_manifest.json`, `qa/scene_validation.json`, `qa/export_manifest.json`
- `public/assets/manifest.json`

## 6. Visual and functional review notes

- The real GLB airway, biofilm, molecular (portrait, receptor docking,
  envelope cross-section, exploded) and teaching views were opened in Chrome
  and inspected as screenshots. The phage portrait initially showed the
  membrane and pili without the virion; runtime camera beats now place the
  virion in frame. The teaching view initially showed the generic cell clipped
  and closed; the runtime now uses the exported teaching GLB with the lytic
  controller and the disclaimer.
- The clinical evidence drawer was opened and read; it includes the separation
  statement, both study designs and sample sizes, the guideline, the pathway
  and the disclaimer.
- Mobile at 390x844 has no horizontal document overflow; the camera rail and
  bottom control group scroll horizontally by design, the inspector is
  off-canvas and opened by Inspect, and the evidence drawer is full width.

## 7. Honest limitations

- Browser materials are flattened glTF approximations. Blender's procedural
  shaders, subsurface scattering, volume haze, DOF and compositor finish are
  not present in the web viewer.
- Biofilm rods are stylised capsules and EPS domes are rounded metaball blobs;
  true carved channels are not present. Cilia are exaggerated for legibility at
  millimetre scale.
- The generic lytic cell and the fibre curves are conceptual teaching
  geometry, not atomistic simulations. Exact LUZ19 fibre coordinates were not
  in the deposited structures used; the fibre curves are labelled conceptual.
- Clinical evidence is early-stage: BX004-A has 9 participants; Chan et al. is
  uncontrolled compassionate use with concurrent antibiotics. The exhibit does
  not claim universal efficacy or routine standard of care.
- The Blender hero plates use Cycles CPU because no GPU path-tracing device is
  exposed on this Adreno laptop.

## 8. Session provenance

This project was started in a WorkBuddy AI session (`2d040f7c-fb48-4de5-b76a-f2e1c3c6ad4f`,
title "Generate bacteriophage 3D disease therapy") that stopped when the WorkBuddy
daily credit limit was exhausted at 23:54 IST on 24 December 2026. At that point
the Blender build was failing on the first `NameError` inside
`blender/model_bacteria.py`; no web source existed. The DeepSeek Harness session
recovered the approved implementation prompt from the WorkBuddy transcript,
fixed the remaining Blender build errors, completed the native build, wrote the
validation/export/render pipeline, built the Three.js exhibit from the scaffold,
added the simulation and unit suites, wrote the E2E suite, and produced the
documentation and deployment evidence.
