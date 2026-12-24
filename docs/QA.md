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
  X1-45; Playwright 1.66.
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

- `bun run --bun typecheck` → `tsc --noEmit && tsc -p tsconfig.test.json --noEmit`,
  exit 0. `tsconfig.json` checks production `src/` only; `tsconfig.test.json`
  checks tests and tool configs.
- `bun run --bun test` → **6 test files, 193 tests passed**, exit 0. This
  includes all 56 golden docking states checked against
  `tests/docking_golden.json` at `1e-9` tolerance and 193 total unit tests
  across kinematics, lytic cycle, clock, scale/camera metadata and store.
- `bun run --bun build` → exit 0; emits `dist/index.html`, hashed CSS/app/Three
  chunks under `dist/static/`, and copies all five GLBs plus `manifest.json`
  under `dist/assets/`.
- `bun run validate:manifest` → **MANIFEST VALID (5 zones, 36,465,996 bytes)**.
- `bun audit --production` → **No vulnerabilities found (checked 1 package)**,
  exit 0. `bun audit` → **No vulnerabilities found (checked 106 packages)**,
  exit 0.

### Playwright end-to-end

Command:

```powershell
bun run --bun test:e2e
```

Final result: **22 passed, 2 skipped, exit 0 (41.6s)**.

- `desktop-chromium`: 11 passed, 1 skipped (mobile-only layout test).
- `mobile-chromium`: 11 passed, 1 skipped (desktop-only orbit/wheel/pan test).
- The two skips are intentional project-specific checks, not failures.
- Playwright tracing is disabled in `playwright.config.ts`; failure screenshots
  and error context remain enabled. This avoids a trace-writer `ENOENT` race
  observed on this Windows-on-ARM64 setup when two suites share
  `test-results/`.
- GitHub Actions CI runs the five-test software-WebGL smoke subset
  (`boots`, deterministic docking, generic lytic mode, clinical evidence,
  missing-GLB fallback) on `desktop-chromium`. The full 24-test desktop+mobile
  suite was run locally on the Adreno target; SwiftShader on a 2-core runner
  takes about 3 minutes per heavy test and timed out on the full interaction
  suite, so CI keeps the paths that complete in software WebGL.

The E2E suite exercises real GLB loading, all eight cameras, all four scale
stops, orbit/zoom/pan and re-framing, theme toggling and prepaint persistence,
overlay scrollbar reveal, inspection isolation, docking
compatibility/resistance/biofilm states, play/pause/step/reset/speed, generic
lytic mode and disclaimer, comparison/labels/exploded toggles, the clinical
evidence drawer, the mobile viewport, and the missing-GLB fallback path.

### Exhibit screenshots and live verification

Live URL: [https://phage-frontier.vercel.app](https://phage-frontier.vercel.app)
(Vercel team `devtechedge1`, project `phage-frontier`,
id `prj_Ofxe5jRRjumKOr2rA7HbHjIImlQN`, git-linked to the public repo,
production branch `main`).

- Live HTTP check after the final deployment: root HTTP 200 (3,576 bytes), title
  `THE PHAGE FRONTIER - A Living Journey Through Targeted Bacterial Therapy`,
  strict CSP present.
- Cache split verified on the live alias:
  - `/static/index-CQ7glyJ7.js` → 200, 168,217 bytes,
    `Cache-Control: public, max-age=31536000, immutable`.
  - `/assets/airway.glb` → 200, 7,311,508 bytes,
    `Cache-Control: public, max-age=3600, stale-while-revalidate=86400`.
  - `/assets/manifest.json` → 200, 44,827 bytes,
    `Cache-Control: public, max-age=3600, stale-while-revalidate=86400`.
  - `/theme-boot.js` → 200, 544 bytes, `public, must-revalidate, max-age=0`;
    `/robots.txt` → 200, 79 bytes; `/social-preview.png` → 200, 549,942 bytes.
  - Missing `/assets/does-not-exist.glb`, `/static/does-not-exist.js` and
    `/fonts/does-not-exist.woff2` all return 404.
- Social preview: `docs/screenshots/social-preview.png` and
  `public/social-preview.png` are 1280x640, 549,942 bytes, SHA-256
  `2A2B67C02CDB9EE7D0EB372995FF1ED5F3BA70250DA41430D071039799317E5F`.
  The live `/social-preview.png` returns the same byte count and digest.
- `bun scripts/verify-production.mjs https://phage-frontier.vercel.app`:
  **ok: true**, ready in **1328 ms**, 17 same-origin requests, all five GLBs
  loaded as `glb`, zero console errors, zero page errors, zero failed requests,
  zero outside-origin requests. Saved to `qa/live-production.json`.
- `bun scripts/capture-screenshots.mjs` with
  `E2E_BASE_URL=https://phage-frontier.vercel.app`: **15 screenshots**
  (1440x900 desktop and 390x844 mobile; 12 dark and 3 light-theme captures)
  saved to `docs/screenshots/`. `docs/screenshots/capture-report.json` records
  all 15 controller/theme states and confirms all five zones are loaded from
  GLB.
- `bun scripts/capture-web-film.mjs` against the live URL captured **20
  storyboard keyframes**; `python scripts/validate_frames.py` passed (20
  frames, 18 distinct, no blank frames), and `python scripts/encode_film.py`
  produced `animation/phage_frontier_film.mp4` (1,435,604 bytes, H.264, 20 s,
  1280x720, 24 fps) and `.webm` (2,202,234 bytes, VP9).
- Vercel project settings read back after the patch: `framework: vite`,
  `nodeVersion: 22.x`, `installCommand: bun install --frozen-lockfile`,
  `buildCommand: bun run --bun build`, `outputDirectory: dist`,
  `ssoProtection: null`,
  `gitProviderOptions: {createDeployments: "enabled", disableRepositoryDispatchEvents: false}`,
  `link: {type: github, repo: phage-frontier, org: devtechedge, productionBranch: main}`.
- GitHub repository readback: public, `devtechedge/phage-frontier`, homepage
  `https://phage-frontier.vercel.app`, About description **337 characters**,
  12 topics, MIT licence, release `v1.0.0`, no open PRs, no duplicate
  `phage-frontier` repo or Vercel project.

Evidence files:

- `docs/screenshots/01..15-*.png`, `docs/screenshots/social-preview.png` and
  `docs/screenshots/capture-report.json`
- `qa/e2e_final.log`
- `qa/live-production.json`
- `animation/storyboard.json`, `animation/frames_validation.json`,
  `animation/film.json`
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
- The light theme was opened in Chrome at 1440x900 and 390x844. Masthead,
  camera rail, inspector, dock, projected labels, evidence drawer and mobile
  dock all switch to the cool-silver surfaces with dark ink text; the 3D
  specimen remains the dark studio render. The theme control is the rightmost
  action, shows the sun in dark mode and the moon in light mode, and its
  `aria-label` changes from "Switch to light mode" to "Switch to dark mode".
  The stored theme is applied by `theme-boot.js` before the app bundle boots.
- Overlay scrollbar CSS was checked in Chrome: `.inspector__body` reports
  `scrollbar-color: rgba(0, 0, 0, 0) rgba(0, 0, 0, 0)` at rest, reveals
  `rgba(240, 233, 219, 0.28)` on hover in dark mode and
  `rgba(12, 38, 43, 0.32)` on hover in light mode. The E2E suite asserts this
  transition.

## 6a. Presentation and hardening audit (Phase A + Phase B)

| Check | Result |
|---|---|
| Root hygiene | Full MIT `LICENSE` at root; package name `phage-frontier`; `.gitignore` excludes env, node_modules, dist, reports and local last-known-good copy |
| About card | 337 characters (330-340 target), homepage = production alias, 12 topics |
| Favicon | `public/favicon.svg`, wired relatively in `index.html` |
| README first visual | Title + pitch, Live Demo → CI → stack → License badges, Live Demo heading + honest static-deploy blockquote, 4 inline screenshots, features, Tech Stack table, Quick Start, License |
| Web chrome | `theme-boot.js` prepaint theme, top-right sun/moon toggle, persisted `localStorage`, cool-silver light palette, overlay hover/focus-reveal scrollbars |
| Social preview | 1280x640 PNG, 549,942 bytes (< 1 MB), mirrored in `public/`, live byte-identical |
| Release | `v1.0.0` exists; final source SHA is reported separately |
| Vercel | Single git-linked project, production alias READY/200, Node 22.x, SSO protection off, git deployments enabled, cache scoped correctly |
| TypeScript | `tsconfig.json` covers `src` only; `tsconfig.test.json` covers tests/tooling; unused `tsconfig.node.json` removed |
| Dependencies | `pngjs` and `@types/pngjs` removed; `bun audit --production` and `bun audit` both clean |
| Dead scripts | `qa:frames` now runs the real `scripts/validate_frames.py` |
| Security | Root `SECURITY.md` control matrix covering auth, authorization, XSS, injection, CORS, secrets, payments, privacy, supply chain and headers |
| CI | Node 22 + Bun 1.4.4; typecheck, unit tests, production audit, build, manifest validation and software-WebGL Playwright smoke |
| Dependabot | Weekly grouped Bun + GitHub Actions updates, majors ignored, no auto-merge |
| Commit journey | 79 commits before the final evidence commit; above the 65-commit minimum |

Re-score after this pass: **9.4/10** for the public first visual and engineering
surface. A 10 still requires genuine stars or a real public backend, which this
static exhibit does not have.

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
- GitHub's social preview upload has no API. The 1280x640 PNG is committed and
  served as `og:image`; uploading it in GitHub Settings → General → Social
  preview remains a manual step unless an authenticated browser session is
  available.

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
