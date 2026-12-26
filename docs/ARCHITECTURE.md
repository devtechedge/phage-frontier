# Architecture

THE PHAGE FRONTIER has two coupled deliverables: a native, reproducible
Blender 5.3.1 production and a static Three.js exhibit that displays the
Blender-exported geometry. Blender is the authoritative source for the model;
the browser is a secondary showcase and never pretends to run Blender.

```
blender/build.py + blender/model_*.py + shared/scene_spec.json
        |
        v
project/phage_frontier.blend  (editable native source)
        |
        +--> scripts/blender_task.py render --> renders/{draft,standard,hero}/...
        |
        +--> scripts/blender_task.py export --> public/assets/{airway,biofilm,molecular,pathway,teaching}.glb
                                      + public/assets/manifest.json
        |
        v
Vite 7 + strict TypeScript + Three.js 0.186
  src/sim/**    deterministic simulation and observable store
  src/scene/**  GLTFLoader, camera rig, inspection, docking, lytic, labels
  src/ui/**     observatory interface and clinical evidence drawer
  src/main.ts   entry point and WebGL fallback
  dist/static/** content-hashed JS/CSS (immutable cache)
  dist/assets/** unhashed GLBs + manifest.json (revalidated)
```

## 1. Blender production

`blender/build.py` regenerates the complete scene from code. It uses the
installed native ARM64 Blender 5.3.1 executable and its bundled Python 3.13 /
NumPy 2.3.4. The modules are:

| Module | Responsibility |
|---|---|
| `blender/config.py` | Paths, quality profiles, named collections, zone origins, unit conversion |
| `blender/materials.py` | Reusable `PF_BioMicroSurface` shader node group and the PBR material library |
| `blender/geometry_utils.py` | Vectorised mesh creation, tube sweeping, revolved shells, instancing matrices |
| `blender/model_luz19.py` | LUZ19 proteins as heavy-atom-derived visual molecular surfaces (from `blender/data/luz19_heavy_atoms.json`, written by `references/structure/extract_heavy_atoms.py`), 780-subunit capsid, portal, adaptor, core, short tail, six morph-target fibres, DNA curves and simple-expression drivers |
| `blender/model_bacteria.py` | Layered Gram-negative envelope, porins, secretins, type IV pili, biofilm neighbourhood and the separate generic lytic teaching cell |
| `blender/model_airway.py` | Cutaway bronchial wall, ciliated bands, goblet cells, mucus blanket, biofilm plaque, aerosol carriers and immune sentinels |
| `blender/model_pathway.py` | Five-step therapeutic pathway display and conceptual susceptibility plate |
| `blender/rig_controls.py` | `PF_Controller` properties, staged simple-expression driver DAG, keyframed 288-frame timeline, camera markers |
| `blender/lighting_cameras.py` | Inverse-square calibrated lights, world, eight cameras, physical scale bars and viewport-only labels |
| `blender/render_utils.py` | Cycles CPU profiles, restrained compositor finish, atomic safe still rendering |

Every scene object is either assigned to a clearly named `PF_*` collection or
parented to one of four `ZoneRoot_<zone>` empties. The zone origins and scales
are:

| Zone | Origin (Blender) | Scale |
|---|---|---|
| Airway | `(0, 0, 0)` | 1 unit = 0.1 mm |
| Biofilm | `(600, 0, 0)` | 1 unit = 100 nm |
| Molecular | `(2000, 0, 0)` | 1 unit = 10 nm |
| Pathway | `(3400, 0, 0)` | Schematic |

`PF_Controller` exposes simple-expression-friendly custom properties:
`dock_u`, `lytic_u`, `compatible`, `resistance`, `biofilm_density`,
`explode_luz19`, `cutaway_luz19`, `envelope_cutaway`, `show_labels`,
`comparison_mode`, `lytic_mode` and `quality_tier`. Staged helper empties
`PF_S1` through `PF_S5` and `PF_Derived` keep every driver expression in the
built-in simple-expression subset, so the `.blend` remains interactive without
enabling Python auto-run.

The 28 protein prototypes stay in the hidden `PF_Templates_Nondestructive`
collection; all 780 capsid subunits and the tail proteins instance those
prototypes. The saved timeline has camera markers at frames 1, 49, 97, 129,
177 and 241, with `dock_u` and `lytic_u` F-curves.

Exploded-view offsets come from one shared block,
`shared/scene_spec.json` `luz19.explodeLocal` (`offsetsBl` per protein group plus
`dna_packed` and `fibres`, `rootLiftWorldZ`, `rootReferenceDockU`). Blender
`model_luz19.py` applies them per subunit through simple-expression `location`
drivers, lifts `LUZ19_Root` by `rootLiftWorldZ * e` and multiplies channel and
delivery growth and fibre morph influences by `(1 - e)`. Web
`DockingController` reads the same `offsetsBl` through `blenderToThree` onto the
top-level `Grp_*`, fibre and `dna_packed` nodes and blends root pose, genome,
channel and morph values by `explodeFactor` in `applyVisuals`, so toggling
explode is reversible in both runtimes from one table.

The bacterial envelope cutaway removes `theta` in `[-80, -14]` degrees of the
kept arc `[-14, 280]` so outer membrane stays intact directly beneath the phage
contact (`theta ~ -7.1` degrees) while a camera sightline into cytoplasm opens
beside the nozzle. Cytoplasm uses a slightly recessed far cut rim
(`cy_keep_start = -2` degrees) so its flat cross-section face is a backdrop
behind the genome delivery coil rather than a solid wall hiding it; the wedge
object carries the exact complementary sector so `envelope_cutaway = 0`
restores a complete interior. Secretin pore machines sit at `theta` 15-35
degrees on the kept membrane arc, and ribosomes are embedded half-proud in the
exposed cytoplasm cut face. Blender render scale bars are drawn at 80 percent
of focal distance (scaled by 0.80 so screen length is unchanged) in front of a
constant dark-slate backing plate for legibility over both tissue and sky.

## 2. Asset export

`scripts/blender_task.py export` opens the saved `.blend` read-only, moves each
`ZoneRoot_<zone>` to the origin in memory only, flattens procedural materials to
glTF Principled values, bakes modifiers/curves on a temporary copy, and exports
per-zone binary glTF with `export_extras=True`. It never saves the modified
session back over the source file. Skin and clone vertex colours are exported as
`COLOR_0` (`--vertex-color ACTIVE`, the default), which is what carries the
per-rod biofilm tints into Three.js; a material that reads the `Col` attribute
is written with a white `baseColorFactor` so `baseColorFactor * COLOR_0` is the
authored tint.

The GLBs are zone-local with glTF's +Y up convention:

```
gltf (x, y, z) = blender (x, z, -y)
```

Every node carries `pf_zone`; custom properties such as `pf_inspect`,
`pf_category`, `pf_gene`, `pf_provenance`, `pf_role`, `pf_section_part` and
`pf_default_hidden` survive as glTF node extras. The six LUZ19 fibres carry
`Bind_Pilus` and `Miss_Unbound` morph targets. `public/assets/manifest.json`
records bytes, SHA-256, node/mesh/triangle counts and material names for each
file; `scripts/validate-manifest.mjs` re-hashes every file against it.

The browser substitutes what glTF cannot carry: procedural shaders, subsurface
scattering, volume haze, depth of field and Blender's driver graph. Inside the
viewer, `src/scene/materialLibrary.ts` upgrades every loaded GLB material to a
shared `THREE.MeshPhysicalMaterial` (per-family roughness, clearcoat, sheen,
IOR and alpha) so the flattened export still reads as wet tissue, protein and
gel; a `reduced` tier drops the expensive lobes on software WebGL or low-memory
devices. `src/sim/**` drives the same deterministic attachment equations as
`blender/docking_kinematics.py`. The **Lab notes** drawer in the exhibit lists
these reductions so the visitor can see what is native Blender-only.

## 3. Web runtime

### Simulation (`src/sim/`)

- `kinematics.ts` is a line-for-line TypeScript port of the Langmuir-gated
  attachment model in `blender/docking_kinematics.py`. It exports
  `computeDockingState`, `fibreTipsLocal`, `KINEMATICS_CONSTANTS`,
  `DOCKING_STAGES` and `DOCKING_PHASES`.
- `lytic.ts` holds the separate generic lytic-cycle teaching sequence and its
  disclaimer.
- `clock.ts` is a framework-free deterministic clock (play/pause, ±1/48 step,
  reset, 0.25x-2x speed, 12-second full traverse matching 288 frames at 24 fps).
- `scale.ts` reads the shared scene specification for the four scale stops,
  eight camera presets and 14 inspection items.
- `store.ts` is a tiny observable state store with pure reducers; the scene and
  UI never mutate each other directly.
- `index.ts` is the public barrel consumed by `src/scene/**` and `src/ui/**`.

The Python generator produced 56 golden docking states (`tests/docking_golden.json`);
Vitest checks every gate, origin, Euler and tail direction at 1e-9 tolerance.

### Scene (`src/scene/`)

| Module | Responsibility |
|---|---|
| `types.ts` | Shared runtime types (`AssetEntry`, `ZoneRuntime`, `SceneInfo`, visual states) |
| `materialLibrary.ts` | Central Blender-material to `MeshPhysicalMaterial` upgrade table and quality tier (`high` / `reduced`) |
| `AssetManager` | Manifest-aware GLTFLoader with progress, error classification, retry and fallback marking |
| `fallback.ts` | Clearly labelled procedural placeholder used only when a GLB is unavailable; never silently substituted |
| `CameraRig` | Perspective camera, damped orbit/zoom/pan via OrbitControls, smooth preset flights with `fov = 2*atan(12/lensMm)` |
| `InspectionController` | Indexes meshes by extras/name, dims non-selected components, highlights only the chosen component, restores materials on clear |
| `DockingController` | Binds LUZ19_Root, fibres, DNA curves, core channel, pili variants and cocktail silhouettes to deterministic state |
| `LyticController` | Animates the separate teaching GLB from the generic lytic weights |
| `LabelsController` | Projects 22 HTML specimen labels into camera space with camera/zone filters and chrome-safe margins |
| `ExhibitScene` | Owns renderer, environment, lights, zone visibility, resize handling, render loop and `SceneInfo` |

### Interface (`src/ui/`, `src/styles.css`)

`app.ts` owns the DOM, binds the store to the scene, and implements the
loading/error/ready phases. `evidenceViews.ts` renders the seven evidence
sections directly from `shared/clinical_evidence.json`; no clinical sentence is
hard-coded a second time. `dom.ts` provides the small DOM/SVG helpers,
`webglFallback.ts` renders the written fallback when WebGL cannot start.
`src/testHook.ts` exposes a non-sensitive `window.__PHAGE_FRONTIER__` read/drive
facade mirroring the same actions as the visible controls.

The interface uses only bundled Space Grotesk and JetBrains Mono fonts from
`public/fonts/`, no external images, no remote scripts and no network calls.
The strict CSP in `vercel.json` allows `script-src 'self'`; the only inline
style use is permitted through `style-src 'unsafe-inline'` for Three.js/HTML
style attributes.

Theme state lives in `localStorage["phage-frontier-theme"]`, is applied by the
same-origin `public/theme-boot.js` before first paint, and is toggled from the
top-right actions cluster. The light palette is cool titanium silver with dark
ink text; the Three.js specimen remains the same studio scene in both themes.
All inner overflow panes reveal their scrollbar thumb only on hover/focus.

### Responsive and fallback contract

- Desktop: camera rail at left, inspection panel at right, control dock at bottom.
- Mobile (<= 900 px): camera rail becomes a horizontal scroll strip, the
  inspector becomes an off-canvas right drawer opened by **Inspect**, and the
  bottom dock becomes vertically scrollable with its control groups in
  horizontal strips. The document itself never overflows horizontally at
  390 x 844.
- Missing GLB: the loading screen enters an explicit error state with **Retry
  loading** and **Continue with schematic placeholder**; choosing the
  placeholder marks every zone as a placeholder in the masthead and Lab notes.
- WebGL unavailable: `renderWebGLFallback` shows a written plate and keeps the
  clinical evidence and notes drawers reachable.

The production cache split is deliberate: Vite writes hashed bundles to
`dist/static/` and `vercel.json` marks only `/static/*` immutable. The unhashed
GLBs and `manifest.json` stay under `/assets/*` with a short revalidating
cache, and missing files under `/static`, `/assets` or `/fonts` return 404.

## 4. Verification and reproducibility

The source is reproducible from the checked-in scripts:

```powershell
bun install
bun run --bun typecheck
bun run --bun test
bun run --bun build
bun run --bun validate:manifest
bun run --bun test:e2e
```

Blender regeneration on the target laptop:

```powershell
python scripts/blender_task.py build
python scripts/blender_task.py validate
python scripts/blender_task.py render --views all --profile standard
python scripts/blender_task.py export
```

Measured results, screenshot inventories and test evidence live in
[QA.md](QA.md), `qa/render_manifest.json`, `qa/scene_validation.json`,
`qa/export_manifest.json` and `docs/screenshots/capture-report.json`.
