# Quality Assurance and Verification

All results below were measured on the target laptop unless a line explicitly
says otherwise. Raw logs and manifests are in `qa/`. This report covers the
visual-refinement pass on branch `refine/phage-frontier-visual-quality` as well
as the original production baseline.

## 1. Apparatus

- **Laptop:** ASUS Vivobook 16 (`X1607QA_X1607QA`), Qualcomm Snapdragon X
  (`X126100`), 8 cores, 16 GB RAM, Qualcomm Adreno X1-45 integrated graphics,
  driver `31.0.137.0`, Windows-on-ARM64.
- **Blender:** installed native ARM64 `C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`,
  version **5.3.1**, build `6dba84d904e6`, bundled Python 3.13.13, NumPy 2.3.4.
- **Browser:** Google Chrome (installed), headless, ANGLE D3D11 on the Adreno
  X1-45; Playwright 1.66.
- **Bun:** 1.4.4 native ARM64.

The hardware benchmark (`qa/hardware_benchmark.md`, `qa/hardware_benchmark.json`)
is the source for the engine decision. Cycles exposes only the Snapdragon CPU
device; EEVEE on Vulkan was rejected after identical scene renders changed from
pixel mean 0.2862 to 0.6837 (bleached). Cycles CPU with OpenImageDenoise is
used for all path-traced stills. Full per-image baseline critique is in
`qa/visual_refinement/baseline_audit.md`; the art direction is in
`qa/visual_refinement/art_direction.md`; the cycle log is in
`qa/visual_refinement/critique_cycles.md`.

## 2. Blender scene

Commands (final rebuild, 2026-12-25 22:15 IST):

```powershell
python scripts/blender_task.py build
python scripts/blender_task.py validate
```

- Build output: `project/phage_frontier.blend`, **53,079,050 bytes**, SHA-256
  `57ae597cdae7a05d7d79311176b8cad9e45e4ff0525902c16f60f1670a70de43`;
  `qa/last_known_good/phage_frontier_last_good.blend` has the same digest.
  Build time 11.8-13.7 s, peak about 600 MB.
- Scene census (`qa/scene_validation.json`): **1,155 objects** (1,072 meshes,
  28 empties, 8 cameras, 17 lights, 28 template metaballs, 2 curves),
  29 collections, 59 saved materials, 3,418 driver functions across 943
  objects, 165 unique meshes, 2,711,472 unique mesh triangles, 4,166,510
  instanced polygons, 288-frame timeline at 24 fps.
- `qa/scene_validation.json`: **52/52 checks passed, 0 failed, 0 warnings**
  (`ok: true`, generated 2026-12-25T16:45:20Z).
  Checks cover collection hierarchy, all eight camera presets, lens/DOF/scale
  bars, default `PF_Controller` properties, staged simple-expression driver DAG,
  functional propagation (`u=0.7`: `g_dock=0.969`, `s_bind=1.000`,
  `s_channel=0.884`, `s_genome=0`; `u=0.9`: `s_genome=0.670`;
  non-compatible: `g_dock=0`; `lytic_u=0.95`: `lysis=0.768`), required materials,
  finite transforms/vertices, 69 key objects, shape-keyed fibres, teaching
  cell parented inside the molecular zone, embedded guardrail texts and LUZ19
  invariants (`hasContractileSheath: false`, six fibres, 43,548 bp).

### 2a. LUZ19 heavy-atom surface refinement

`references/structure/extract_heavy_atoms.py` matches all 28 C-alpha prototypes
to their exact deposited chains and writes every non-hydrogen atom in the
prototype-local frame to `blender/data/luz19_heavy_atoms.json`.

- Prototypes matched: 28/28; maximum C-alpha fit RMSD **0.00005 A**;
  **52,334 heavy atoms** (C, N, O, S).
- Sources: 9S9B (capsid ASU), 9SYS (portal, adaptor), 28SD (gp35, gp36),
  9SFN (gp37), 9S0Y (gp34, gp38, gp29); all CC0 1.0 wwPDB; archive SHA-256
  values are in `references/structure/cif_sources_manifest.json`.
- Hydrogen treatment: omitted. Some deposited entries contain no hydrogens and
  none were added.
- Surface method: element-aware radii (C 0.0322, N 0.0304, O 0.0294, S/P
  0.0331 Blender units; the threshold-0.6 metaball isosurface lands at about
  0.575x the radius, giving an effective carbon radius of about 1.85 A),
  metaball resolution 0.022 (0.024 for the small gp29 channel), 4 smoothing
  iterations, per-group triangle budgets, then `Mesh.validate()`.
- The 780 capsid subunit transforms, group collections and names are unchanged.
  Six fibres remain separate morph-target meshes (`Bind_Pilus`,
  `Miss_Unbound`).
- This is a **heavy-atom-derived visual molecular surface**, not a rolling-probe
  MSMS/EDTSurf surface and not an electrostatic map. No such executable was
  available on the machine.

### 2b. Biological and camera refinements

- Biofilm: 252 instanced rods in five microcolonies (representative 20 x 6.5
  units = 2 um x 0.65 um); the metaball EPS domes were replaced by gel skirts,
  collars, veils, bridge sheets, strands and fibrils; warm helical flagella are
  distinct from fine cool type IV pili.
- Airway: lumen extended to x=-52..19 units; the localised plaque is larger and
  uses a smooth polar-grid base with elongated rod-shaped cells and a smooth
  polar EPS collar; mucus has thickness variation, ridges, strands and
  meniscus; goblet cells and three cut-edge wall layers are distinct; cilia use
  a dense explicitly illustrative macro fringe (`M_Cilia_Macro_Illustrative`,
  about 1.8 um diameter) plus a fine near-true layer (`M_Cilia`, about 0.5 um).
- Kinematics: fibres now route outward and toward the host (bound tip z 5.2,
  bound radius 8.4; +Z points to host). Two type IV pili curve to the fibre
  tips at `dock_u = 0.52`.
- Cameras (`shared/scene_spec.json`): `phage_portrait` 85 mm at
  `[-43,-62,31]` -> `[-69,-4.6,5.0]`; `receptor_docking` 72 mm at
  `[-36,-74,44]` -> `[-68,-5,9]`; `exploded_molecular` 54 mm at
  `[-40,-84,44]` -> `[-66,-4,24]` with `VIEW_EXPOSURE` 1.45;
  `therapeutic_pathway` 54 mm at `[0,-150,62]` -> `[0,2,2]`.
- Therapeutic pathway: standing step cards replaced flat tile text; light
  tilted plate caption; lower legend card; footer on the plinth front.
  `src/scene/fallback.ts` mirrors the new layout.
- Teaching cell: 20 progeny virions, 28 larger synthesis units, larger mini
  phage.

### 2c. Scene defects found and corrected during production

1. Initial render batch produced identical airway images because timeline
   markers bind cameras and override `scene.camera` at frame 1. The render task
   detaches marker cameras for the session and restores them.
2. The first draft phage portrait showed no virion (hover pose outside frame).
   Portrait state now docks at `u=0.56` with capsid and envelope cutaways off.
3. The teaching cell was created at world x=165 but not parented to the
   molecular zone at x=2000. It is now under `Teaching_Cell_Root` parented to
   `ZoneRoot_molecular`.
4. Envelope cross-sections now cut the wedge at the docking site.
5. A stray `TypeIV_Pili_Full` driver re-showed one pili tube during the teaching
   render; render isolation now mutes hidden objects' visibility F-curves.
6. Early heavy-atom prototype meshes contained duplicate triangles after
   decimation, which produced a speckled point-cloud look in the browser. The
   prototype builder now runs `Mesh.validate()`; the exporter reports zero
   invalid-mesh warnings.
7. Candidate builds no longer overwrite `qa/last_known_good/`; only the
   canonical `project/phage_frontier.blend` output updates the last-known-good
   copy.

## 3. Blender GLB export

```powershell
python scripts/blender_task.py export
node scripts/validate-manifest.mjs
```

Final export (`public/assets/manifest.json`, generated 2026-12-25T16:45:27Z):

| Zone | File | Bytes | Nodes | Meshes | Triangles | Materials |
|---|---|---:|---:|---:|---:|---:|
| airway | `airway.glb` | 13,249,908 | 20 | 19 | 749,388 | 16 |
| biofilm | `biofilm.glb` | 10,702,952 | 11 | 10 | 532,272 | 9 |
| molecular | `molecular.glb` | 17,271,320 | 927 | 57 | 2,741,812 | 24 |
| pathway | `pathway.glb` | 8,539,520 | 35 | 34 | 347,908 | 8 |
| teaching | `teaching.glb` | 212,728 | 55 | 7 | 19,232 | 4 |
| **total** | **5 GLBs** | **49,976,428** | **1,054** | **127** | **4,390,612** | |

Baseline totals were 36,465,996 bytes / 2,974,004 triangles (airway 404,468;
biofilm 184,632; molecular 2,018,056; pathway 348,768; teaching 18,080).
The refined total is +37.0% bytes and +47.6% triangles.

`validate-manifest.mjs` re-hashes every file on disk: **MANIFEST VALID (5 zones,
49,976,428 bytes)**. `molecular.glb` carries six fibre meshes with
`Bind_Pilus` and `Miss_Unbound` morph targets and 203 `pf_default_hidden`
nodes. `biofilm.glb` carries `COLOR_0` on all five rod-colony meshes with real
per-rod tints (24 distinct tints per colony); the exporter default is
`--vertex-color ACTIVE` and the tint material exports a white
`baseColorFactor`. No cameras, lights, animations or templates are exported.
Full per-node evidence: `qa/export_manifest.json`.

## 4. Blender renders

All 16 plates were rendered from the final `.blend` (`57ae597c...`) with
Cycles CPU + OpenImageDenoise on the target laptop. Both hero and standard
images exist for all eight camera presets.

**Hero profile - 1920x1080, 64 spp, adaptive 0.04, OIDN, DOF on**

| Camera | Time (s) | Peak MB | Pixel mean | Pixel std | Output |
|---|---:|---:|---:|---:|---|
| `airway_overview` | 443.4 | 2354.1 | 0.384 | 0.200 | `renders/hero/airway_overview.png` |
| `biofilm_surface` | 187.3 | 2379.3 | 0.280 | 0.151 | `renders/hero/biofilm_surface.png` |
| `phage_portrait` | 99.8 | 2429.2 | 0.410 | 0.315 | `renders/hero/phage_portrait.png` |
| `receptor_docking` | 67.9 | 2430.1 | 0.348 | 0.311 | `renders/hero/receptor_docking.png` |
| `envelope_cross_section` | 102.3 | 2405.8 | 0.332 | 0.303 | `renders/hero/envelope_cross_section.png` |
| `exploded_molecular` | 28.3 | 2406.0 | 0.209 | 0.150 | `renders/hero/exploded_molecular.png` |
| `therapeutic_pathway` | 25.8 | 2372.2 | 0.166 | 0.202 | `renders/hero/therapeutic_pathway.png` |
| `teaching_lifecycle` | 46.2 | 2304.9 | 0.169 | 0.181 | `renders/hero/teaching_lifecycle.png` |

Hero total: **1,001.0 s** (16 min 41 s) spread over separate Blender invocations.

**Standard profile - 1280x720, 36 spp, adaptive 0.05, OIDN, DOF on**

| Camera | Time (s) | Peak MB | Pixel mean | Pixel std | Output |
|---|---:|---:|---:|---:|---|
| `airway_overview` | 100.6 | 1486.4 | 0.385 | 0.201 | `renders/standard/airway_overview.png` |
| `biofilm_surface` | 45.5 | 1438.4 | 0.280 | 0.150 | `renders/standard/biofilm_surface.png` |
| `phage_portrait` | 23.4 | 1474.8 | 0.410 | 0.315 | `renders/standard/phage_portrait.png` |
| `receptor_docking` | 19.2 | 1475.0 | 0.348 | 0.311 | `renders/standard/receptor_docking.png` |
| `envelope_cross_section` | 29.3 | 1451.0 | 0.333 | 0.302 | `renders/standard/envelope_cross_section.png` |
| `exploded_molecular` | 9.5 | 1451.5 | 0.210 | 0.152 | `renders/standard/exploded_molecular.png` |
| `therapeutic_pathway` | 9.8 | 1417.2 | 0.167 | 0.202 | `renders/standard/therapeutic_pathway.png` |
| `teaching_lifecycle` | 15.7 | 1349.6 | 0.169 | 0.181 | `renders/standard/teaching_lifecycle.png` |

Standard total: **252.9 s** (4 min 13 s).

**Airway mucosa close-up:** `renders/closeups/airway_mucosa.png`, 1280x720,
36 spp, 123.2 s, peak 1486.3 MB, pixel mean 0.360, std 0.178. Camera was
created in a temporary copy of the blend (60 mm, plaque point + inward normal
* 19.5 + (4,0,0), f/8); the canonical `.blend` was not modified.

All 16 final entries in `qa/render_manifest.json` carry
`blendSha256 = 57ae597c...` and `ok: true`. Baselines for comparison are in
`renders/before/` (copied from commit `6a0f6aa`). A failed render is written to
`<name>.failed.png` and never overwrites a good deliverable.

## 5. Web build and tests

Commands run from the repo root:

```powershell
bun run --bun typecheck
bun run --bun test
bun run --bun build
bun run validate:manifest
bun run --bun test:e2e
```

- `bun run --bun typecheck` -> `tsc --noEmit && tsc -p tsconfig.test.json --noEmit`,
  exit 0. `tsconfig.json` checks production `src/` only; `tsconfig.test.json`
  checks tests and tooling.
- `bun run --bun test` -> **6 test files, 193 tests passed**, exit 0. Includes
  all 56 golden docking states checked against `tests/docking_golden.json` at
  `1e-9` tolerance and the regenerated fibre tip expectations.
- `bun run --bun build` -> exit 0; emits `dist/index.html`, hashed bundles
  under `dist/static/` (`index-BqASTk0S.js` 193.48 kB, gzip 57.22 kB;
  `three-vendor-YVVcnPhj.js` 664.58 kB, gzip 169.59 kB; CSS 55.96 kB) and
  copies the five GLBs plus `manifest.json` into `dist/assets/`.
- `bun run validate:manifest` -> **MANIFEST VALID (5 zones, 49,976,428 bytes)**.
- `bun audit --production` -> **No vulnerabilities found (checked 1 package)**,
  exit 0. `bun audit` -> **No vulnerabilities found (checked 106 packages)**,
  exit 0.

### Web material fidelity

`src/scene/materialLibrary.ts` maps 60 material specs plus three context
overrides onto shared `THREE.MeshPhysicalMaterial` instances. All materials in
the final GLBs map (0 unmapped). The biofilm rod meshes use `COLOR_0` vertex
tints. A `reduced` tier is selected for software WebGL or low-memory/low-core
devices. Normal views measured 60 fps in the fidelity audit; the worst-case
outer-membrane inspection view measured 34.5 fps high tier / 35.2 fps reduced
(1,440 draw calls). Main JS is +25.26 kB uncompressed (gzip +6.23 kB) over the
baseline bundle. Full evidence:
`qa/visual_refinement/web_material_audit.md` and
`qa/visual_refinement/web_materials/`.

### Playwright end-to-end

Command:

```powershell
$env:E2E_BASE_URL='http://localhost:4173'
bun run --bun test:e2e
```

Final result: **22 passed, 2 skipped, exit 0**. The last run on the final build
took 46.4 s on an idle laptop; an earlier run of the same suite against the same
build took 4.0 min while Blender renders were running concurrently.

- `desktop-chromium`: 11 passed, 1 skipped (mobile-only layout test).
- `mobile-chromium`: 11 passed, 1 skipped (desktop-only orbit/wheel/pan test).
- The two skips are intentional project-specific checks, not failures.
- Playwright tracing is disabled in `playwright.config.ts`; failure screenshots
  and error context remain enabled.
- The full 24-test desktop+mobile suite runs locally; GitHub Actions runs the
  five-test software-WebGL smoke subset (`boots`, deterministic docking,
  generic lytic mode, clinical evidence, missing-GLB fallback) because
  SwiftShader on a 2-core runner takes about 3 minutes per heavy test.

The suite covers real GLB loading, all eight cameras, all four scale stops,
orbit/zoom/pan and re-framing, theme toggling and pre-paint persistence,
overlay scrollbar reveal, inspection isolation, docking
compatibility/resistance/biofilm states, play/pause/step/reset/speed, generic
lytic mode and disclaimer, comparison/labels/exploded toggles, the clinical
evidence drawer (including the BX004-A author correction), the mobile viewport,
and the missing-GLB fallback path.

### Exhibit screenshots and live verification

The 15 screenshots in `docs/screenshots/` and the 20-frame film in `animation/`
were captured from the local production preview of this branch
(`http://localhost:4173`) because the branch is not merged into production
`main`. Each mobile capture reloads at 390x844 so mobile-first UI state is
tested. `docs/screenshots/capture-report.json` records each controller state,
asset status and theme.

- `docs/screenshots/01..15-*.png`: 12 dark-theme and 3 light-theme captures
  at 1440x900 and 390x844.
- `docs/screenshots/social-preview.png` and `public/social-preview.png`: 1280x640,
  696,739 bytes, SHA-256
  `abea4f2018ec1f1721f0b0b435f2ebcbc68123b135a2dec9f13e3f0b1174cf3b`,
  regenerated from the final hero airway plate and byte-identical to each other
  (both re-saved without metadata chunks; pixel content unchanged).
- Film: `animation/keyframes/frame_001..020.png`, `animation/frames_validation.json`
  (20 frames, 19 distinct, no blank frames), `animation/film.json`
  (`phage_frontier_film.mp4` 1,407,995 bytes, H.264, 20 s, 1280x720, 24 fps;
  `.webm` 2,231,453 bytes, VP9).
- `VERIFY_OUT=qa/visual_refinement/preview-verification.json bun scripts/verify-production.mjs http://localhost:4173`:
  **ok: true**, verified 2026-12-25T18:32:56Z, ready in 0.99 s on the final
  build (an earlier run took 5.7 s under concurrent Blender load), all five
  GLBs loaded as `glb` (airway 749,388; biofilm 532,272; molecular 2,741,812;
  pathway 347,908; teaching 19,232 triangles), zero console errors, zero page
  errors, zero failed requests, zero outside-origin requests. Saved to
  `qa/visual_refinement/preview-verification.json`.
- The previous production deployment on `main` (`https://phage-frontier.vercel.app`)
  remains the baseline build until the branch is reviewed and merged.

## 6. Public privacy scan and sanitisation

Tool: `qa/visual_refinement/privacy_scan.py`. It scans every tracked file from
`git ls-files -z` for local Windows absolute paths, the local profile name,
workspace folder name and credential-like values; it never prints or stores
secret values.

- **Credential-like values in tracked files: 0.** No credential incident; no
  revocation needed.
- Credential-name references: 4 (name-only mentions of `VERCEL_TOKEN` in
  `.env.example`, this report and `final_acceptance.md`; no value).
- Baseline findings before sanitisation: **1,400 privacy hits in 82 tracked
  files** (70 text files, 10 PNG files whose `itEXt`/`tEXt` metadata embedded
  the absolute `.blend` path, 1 review, 1 reference-only). Most hits were the
  absolute repository path embedded in render/export/validation manifests and
  Blender logs.
- Sanitisation applied to the current working tree only: 179 text files were
  rewritten with `qa/visual_refinement/privacy_scan.py --apply-sanitization`
  (absolute repository root -> `<REPO>`, local profile/workspace paths ->
  `<MACHINE>`), and PNG text metadata was stripped with
  `scripts/strip_png_metadata.py` (159 PNGs scanned, 82 stripped, every pixel
  verified unchanged; report `qa/visual_refinement/png_metadata_strip.json`).
  `public/social-preview.png` was re-saved the same way. Raw text backups were
  kept outside the repository. After stripping, the byte sizes and SHA-256
  values in `qa/render_manifest.json`, `docs/screenshots/capture-report.json`
  and the `qa/visual_refinement/web_materials/*/report.json` files were
  reconciled against the files on disk.
- Post-sanitisation scan (`qa/visual_refinement/privacy_scan.py`, 486 tracked
  files: 331 text, 155 binary): **privacy hits 0**, **credential-like values
  0**, credential-name references 4 (name-only `VERCEL_TOKEN` mentions, no
  value), PNGs needing metadata strip 0, files needing sanitisation 0, files
  for review 0. Full machine-readable result in
  `qa/visual_refinement/privacy_scan.json` and
  `qa/visual_refinement/privacy_scan.md`.
- **Git history was not rewritten.** Earlier commits on `main` and this branch
  still contain the local path strings (the scan's `history` section lists the
  matching commits). Cleaning history would require a deliberate force-push
  rewrite, which was not authorised here.


## 7. Visual and functional review notes

- Independent review of the intermediate refinement was performed by a
  separate reviewer; its verdict and conditions are in
  `qa/visual_refinement/independent_qa_review.md`, with the refinement cycles
  in `qa/visual_refinement/critique_cycles.md` and the final acceptance report
  in `qa/visual_refinement/final_acceptance.md`.
- The resolved items in that review were: stale render outputs (all 16 now
  re-rendered from the final blend); the airway mucosa close-up (smooth polar
  plaque with elongated rods, no sawtooth edges); receptor docking framing
  (closer 72 mm camera, thinner and shorter pili engaging the fibre tips at
  `dock_u=0.52`); web labels (labels now off by default, mobile dock controls

  collapsed, mobile airway camera lowered to expose the plaque); pathway
  legibility (standing label cards, larger text); exploded framing; privacy
  sanitisation; and stale documentation values.
- Remaining honest limitations are listed in section 8 below and in
  `qa/visual_refinement/final_acceptance.md`.

## 8. Honest limitations

- Browser materials are flattened glTF approximations upgraded by
  `materialLibrary.ts`. Blender's procedural shaders, subsurface scattering,
  volume haze, depth of field and compositor finish are not present in the web
  viewer; no textures were baked.
- The LUZ19 surface is a smoothed, decimated heavy-atom-derived surface, not a
  rolling-probe atomic surface; there is no secondary-structure ribbon view.
- Biofilm rods remain smooth-ended capsules at extreme close-up and EPS is a
  designed geometric network, not a simulation. Cilia are explicitly
  illustrative in the macro airway view.
- In the hero and standard `envelope_cross_section` plates, a foreground
  cytoplasmic sphere partly overlaps the `20 nm` scale-bar label. It is a
  known defect, not hidden.
- The airway mucosa close-up shows stepped/tapered rod ends and a smooth
  epithelium at very close range; it is a diagnostic plate, not a hero still.
- Teaching lifecycle is a schematic: smooth capsule cell with interior
  synthesis units and progeny. It is clearly labelled conceptual in the UI.
- Clinical evidence is early-stage: BX004-A has 9 participants and an
  Author Correction (27 Feb 2026) touching Fig. 2/Supplementary data; Chan et
  al. is uncontrolled compassionate use with concurrent antibiotics. The
  exhibit does not claim universal efficacy or routine standard of care.
- Earlier git history still contains local path strings (see section 6).

## 9. Session provenance

This project was started in a prior agent session that stopped when its daily
credit limit was exhausted at 23:54 IST on 24 December 2026. A later session
recovered the approved implementation prompt from that session's transcript,
fixed the Blender build errors, completed the native build and export pipeline,
built the Three.js exhibit, added the simulation and test suites, and deployed
v1.0.0 at https://phage-frontier.vercel.app. A later
visual-refinement pass (prompt supplied 25 December 2026) produced the
heavy-atom LUZ19 surfaces, biofilm and airway rebuilds, camera and pathway
changes, the web material library, the BX004-A correction and the privacy
hardening documented above. The refinement was continued after a ZCode GLM
5.4 Max session stopped with an insufficient-balance error.
