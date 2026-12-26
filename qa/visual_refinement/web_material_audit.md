# Web material fidelity audit (workstream E)

**Scope:** Blender → glTF material/vertex-colour preservation and the Three.js `MeshPhysicalMaterial` upgrade for THE PHAGE FRONTIER.
**Owner:** web-fidelity (task-5).
**Date:** 2026-12-25.
**Runtime:** Three.js 0.186, Vite 7.3.8, system Chrome headless with `--use-angle=d3d11 --ignore-gpu-blocklist --enable-gpu`, 1440×900 @ DPR 1, GPU `ANGLE (Qualcomm, Qualcomm(R) Adreno(TM) X1-45 GPU (0x37314430) Direct3D11 vs_5_0 ps_5_0, D3D11)`.
**Master prompt note:** the master execution prompt file (`phage_frontier_visual_refinement_prompt.txt` under the user's Downloads folder) was not present on this machine; the work follows the task-5 brief and the lead's follow-up messages.

## Superseding note (final export, 2026-12-25 late pass)

This document is task-5's point-in-time audit; the statements below describe
intermediate states that the final refinement pass has since superseded:

- `public/assets/` **was** overwritten by the final export after this audit:
  all five zone GLBs now come from the canonical final blend
  (`f05ba4b4d767120af41a266936ec64078cc7c87c7f1fbffb0ca74cbc35e36bc0`,
  53,124,583 bytes after the post-merge closeout), totalling 49,976,608 bytes /
  4,389,484 triangles.
  `node scripts/validate-manifest.mjs` reports `MANIFEST VALID (5 zones,
  49976608 bytes)`. Authoritative numbers: `docs/QA.md` section 3 and
  `qa/export_manifest.json`.
- The **`COLOR_0` white-sample finding** (section 0, bullet 2) is historical:
  the shipped `biofilm.glb` now carries the real per-rod tints in `COLOR_0`
  (`--vertex-color ACTIVE`, white `baseColorFactor`), as designed in
  section 1.5.
- The **"speckled point cloud" `molecular.glb` finding** (section 1.6 and the
  `candidate/*` captures) is resolved: `blender/model_luz19.py` now builds and
  `Mesh.validate()`-checks every heavy-atom surface mesh, and the final
  `molecular.glb` exports with zero invalid-mesh warnings. The final
  hero/standard portrait and cross-section plates render the capsid solid.
- `pathway.glb` was re-exported after the therapeutic-pathway relayout
  (standing step cards replacing flat tile text); it is 8,539,520 bytes /
  347,908 triangles / 35 nodes in the final manifest.
- The post-merge closeout on `main` refined the envelope cutaway, exploded
  assembly, scale-bar backing plates, receptor-docking framing and mobile
  docking view. See `qa/visual_refinement/final_acceptance.md` (Post-Merge
  Closeout Addendum) and `qa/visual_refinement/critique_cycles.md` Cycle 8.

## 0. Result in one paragraph

- The GLBs have **no textures and no KHR extensions** (`images=0`, `textures=0`, `extensionsUsed=[]` for all five zones). Materials are flattened Principled values.
- The committed `biofilm.glb` already contains `COLOR_0` on the five rod meshes, but **every sample is white (1,1,1,1)**; the real `Col` tints were exported as a second, unused `COLOR_1` attribute. Three.js only reads `COLOR_0`, so the rods rendered flat.
- `scripts/blender_task.py` now exports `export_vertex_color="ACTIVE"` by default (CLI `--vertex-color MATERIAL|ACTIVE|NAME|NONE`, `--vertex-color-name`), detects the `Col`-driven material, writes a white `baseColorFactor` for it (`sourceBaseColor` recorded), and reports `vertexColorMeshes`. A temp-dir test export produces one real `COLOR_0` with **24 distinct rod tints per colony**; only `biofilm.glb` changes (other four zones are byte-identical; all six morph targets survive).
- New `src/scene/materialLibrary.ts` upgrades **every loaded GLB material** to `THREE.MeshPhysicalMaterial`, keyed by material name with `pf_inspect`/`pf_category` refinements, shared across meshes and zones. On the current GLBs: **53 source material instances → 49 shared runtime materials**, 0 unmapped, 5 mesh/COLOR_0 primitives on `M_Bacteria_Rod`. On the rebuilt project blend: **62 → 58**, 0 unmapped, all 10 new biofilm/airway materials mapped.
- Inspection, dimming, the biofilm density slider, docking/morph targets, labels, cameras, themes and the placeholder fallback are preserved (evidence in §4).
- All normal views stay at **60 fps** with **identical draw-call counts** before/after. The worst-case molecular `outer_membrane` inspection (1,440 draw calls/frame) drops from **41.7 fps → 34.5 fps** (−17%); dim clones are stripped of clearcoat/sheen to keep that state interactive. A `reduced` quality tier is selected automatically for software WebGL / low memory / low core counts (or `?materials=reduced`) and measured separately.

## 1. Exporter tests (Blender 5.3.1)

### 1.1 RNA probe of the installed exporter

`bpy.ops.export_scene.gltf.get_rna_type().properties` asked directly from `blender.exe` (build 2026-12-08, hash `6dba84d904e6`):

| Property | Type | Default | Enum items |
|---|---|---|---|
| `export_vertex_color` | ENUM | `MATERIAL` | `MATERIAL`, `ACTIVE`, `NAME`, `NONE` |
| `export_vertex_color_name` | STRING | `Color` | – |
| `export_all_vertex_colors` | BOOLEAN | `True` | – |
| `export_active_vertex_color_when_no_material` | BOOLEAN | `True` | – |
| `export_extras` | BOOLEAN | `False` (script passes `True`) | – |
| `export_morph`, `export_morph_normal` | BOOLEAN | `True`, `True` | – |

### 1.2 What the old `MATERIAL` mode actually did

Command (temp `--out-dir`, `public/assets` untouched):

```
python scripts/blender_task.py export --zones biofilm --vertex-color MATERIAL --out-dir <temp>/export_mat_mode --qa-out <temp>/export_mat_mode/qa.json --no-log
```

Result:

- Five Blender warnings: `WARNING: The active Vertex Color will not be exported, as it is not used in the node tree of the material`.
- `biofilm.glb`: **3,587,504 bytes**, sha256 `6bed54c991fe604d8c2a4adb828b78e445f56e2b0e5e57814715285cdc6eedd5` — **identical to the committed `public/assets/biofilm.glb`**.
- Rod primitive attributes: `COLOR_0` = `UNSIGNED_BYTE`, normalised VEC4, 12,672 verts, **all 255/255/255/255**; `COLOR_1` = `UNSIGNED_SHORT` normalised VEC4, 12,672 verts, the real `Col` tints (R 0.108–0.230, G 0.189–0.329, B 0.162–0.336, A 1.0).
- `M_Bacteria_Rod` `baseColorFactor` = `[0.2, 0.28, 0.25, 1]`, `roughnessFactor` 0.44, `metallicFactor` 0.
- Conclusion: the old export did not lose the data on disk, but it emitted it as `COLOR_1`, which Three.js ignores. The visible `COLOR_0` was the flat white placeholder.

### 1.3 `ACTIVE` / `NAME` modes

```
python scripts/blender_task.py export --zones biofilm --vertex-color ACTIVE --out-dir <temp>/export_active_final --qa-out <temp>/export_active_final/qa.json --no-log
python scripts/blender_task.py export --zones biofilm --vertex-color NAME --vertex-color-name Col --out-dir <temp>/export_name_mode --qa-out <temp>/export_name_mode/qa.json --no-log
```

| Mode | biofilm.glb bytes | sha256 | Blender warnings | Rod attributes | `M_Bacteria_Rod` baseColorFactor |
|---|---|---|---|---|---|
| `MATERIAL` (old default) | 3,587,504 | `6bed54c9…c6eedd5` | 5 | `COLOR_0` white + `COLOR_1` tints | `[0.2, 0.28, 0.25, 1]` |
| `NAME` (`Col`) | 3,333,168 | `d893c25d…aeacab7d0` | 0 | `COLOR_0` only, real tints | `[1, 1, 1, 1]` |
| `ACTIVE` (new default) | 3,333,168 | `d893c25d…aeacab7d0` | 0 | `COLOR_0` only, real tints | `[1, 1, 1, 1]` |

`NAME` and `ACTIVE` produce byte-identical output. `COLOR_0` is `UNSIGNED_SHORT` normalised VEC4, 12,672 verts per colony, with **24 distinct tints per colony** (120 rods across 5 colonies), matching `n_in_col = 24` in `blender/model_bacteria.py`. Per-colony linear ranges are in `qa/visual_refinement/web_materials/exporter/vertex_tint_summary.json`.

Size drops by 254,336 bytes because the redundant white `COLOR_0` + second `COLOR_1` pair is replaced by one `COLOR_0` accessor.

### 1.4 Script changes in `scripts/blender_task.py`

- `export` CLI: `--vertex-color MATERIAL|ACTIVE|NAME|NONE` (default **`ACTIVE`**), `--vertex-color-name` (default `Col`).
- `kwargs["export_vertex_color"] = vertex_color_mode`; `export_vertex_color_name` passed for `NAME`.
- `_material_uses_vertex_tint(mat)`: detects `ShaderNodeAttribute` with `attribute_name == "Col"` whose `Color` output is linked (the `M_Bacteria_Rod` node graph in `blender/materials.py`).
- `_flatten_materials(alpha_overrides, vertex_tint_export)`: for that material, when colour attributes are being exported, flattens `baseColorFactor` to `[1,1,1]` (because glTF multiplies `baseColorFactor × COLOR_0`), records `"vertexTint": true` and `"sourceBaseColor": [0.2, 0.28, 0.25]` in `qa/export_manifest.json`'s material report.
- `_glb_stats()` / zone record: new `vertexColorMeshes` list (`COLOR_0` primitives).
- `EXPORT_ALPHA` now also contains the new hydrated biofilm/airway gels requested by the lead:
  `M_Biofilm_EPS_Sheet: 0.45`, `M_Biofilm_EPS_Socket: 0.60`, `M_Biofilm_EPS_Strand: 0.55`, `M_Biofilm_EPS_Fibril: 0.60`, `M_Airway_Biofilm_EPS_Gel: 0.45`, `M_Mucus_Ridge_Gel: 0.60`
  (existing `M_Mucus_Gel 0.55`, `M_Aerosol_Droplet 0.40`, `M_Biofilm_Matrix 0.42`, `M_Biofilm_Matrix_Concept 0.78`, `M_Periplasmic_Space 0.72`, `M_Plaque_Clear_Zone 0.80` unchanged). Opaque new materials (`M_Biofilm_Substratum_Hydrated`, `M_Cilia_Macro_Illustrative`, `M_Submucosa_CutEdge`, `M_SmoothMuscle_CutEdge`) intentionally have no entry.
- Export manifest notes updated.

### 1.5 Zone hashes: committed `public/assets` vs temp export

All-zone temp export command: `python scripts/blender_task.py export --out-dir <temp>/export_active_all --qa-out <temp>/export_active_all/qa.json --no-log` → `ok=True`, 5.705 s, peak 635.5 MB, 36,211,660 bytes.

| Asset | committed public/assets | temp export with `--vertex-color ACTIVE` | changed? |
|---|---|---|---|
| `airway.glb` | 7,311,508 · `bde5543b…fb97aa` | 7,311,508 · `bde5543b…fb97aa` | no |
| `biofilm.glb` | 3,587,504 · `6bed54c9…c6eedd5` | **3,333,168 · `d893c25d…aeacab7d0`** | **yes** |
| `molecular.glb` | 16,861,996 · `1075f1fe…edf3952` | 16,861,996 · `1075f1fe…edf3952` | no (6 morph meshes preserved) |
| `pathway.glb` | 8,496,932 · `0b86a275…260093c` | 8,496,932 · `0b86a275…260093c` | no |
| `teaching.glb` | 208,056 · `9ae95eb5…101228` | 208,056 · `9ae95eb5…101228` | no |

**The committed `public/assets/` was deliberately not overwritten by task-5** (it is outside the write scope and the lead is doing the final export). The repo's `node scripts/validate-manifest.mjs` still passes for the committed files: `MANIFEST VALID (5 zones, 36465996 bytes)`. Re-running `python scripts/blender_task.py export` on the rebuilt project blend will publish the `COLOR_0` tints and rise the new EPS/mucus alphas.

### 1.6 Validation against the rebuilt project blend

`project/phage_frontier.blend` was rebuilt by the Blender side during this session (51,896,277 bytes, sha256 `890550318539ac37c90ff1d84dc07716e3866daa24d8b7a80973725f50e93324`, mtime 2026-12-25T17:01:36 local). A read-only snapshot was exported to a temp dir with the updated script:

| Asset | bytes | sha256 | materials | COLOR_0 meshes | morph meshes |
|---|---|---|---|---|---|
| `airway.glb` | 12,181,632 | `cf19c42f560d093ffdb82f88bb55e6d5e704902eed0bedf90e5096355b715c32` | 17 | 0 | 0 |
| `biofilm.glb` | 10,702,952 | `e46b77ed19d10496b5611313673ea24e5f04b1e6f31c3792b4287f783522b4e5` | 9 | **5** (`Biofilm_Rods_Colony_0..4_Mesh`) | 0 |
| `molecular.glb` | 17,295,084 | `319d8d8d0358494089f1b1a3cd96f8ea0748f701155876831c72972e465580e6` | 24 | 0 | 6 (`Bind_Pilus`, `Miss_Unbound`) |
| `pathway.glb` | 8,496,932 | `0b86a275ec269484b080f4d7cc51b338c70602eec75ce8ea52318d885260093c` | 8 | 0 | 0 |
| `teaching.glb` | 208,056 | `9ae95eb50ac3ea2db216fb422fe6c6aaa075929b9d1d65ebc11b702e64101228` | 4 | 0 | 0 |

- 56 exported material names, **0 unmapped** against `materialLibrary.ts` (60 spec names incl. 4 library-only).
- All six new translucent gels are exported `BLEND` with the requested alphas (0.45 / 0.60 / 0.55 / 0.60 / 0.45 / 0.60); the four new opaque materials stay `OPAQUE`.
- **Observed issue for the lead (not caused by materialLibrary):** the rebuilt blend's `molecular.glb` export emits 23 Blender warnings `WARNING: Mesh <name> is not valid, and may be exported wrongly` (LUZ19 capsid/portal/adaptor/core/nozzle/crown/gp47/gp48 meshes). In the browser capture with these GLBs (`qa/visual_refinement/web_materials/candidate/`), `03-phage-portrait` and `05-envelope-cross-section` show the LUZ19 capsid/envelope as speckled point clouds, while the same material library renders the committed `molecular.glb` solid (`after/03`, `after/05`). This needs a geometry fix on the Blender side before the final molecular export.

## 2. Runtime material library

**File:** `src/scene/materialLibrary.ts` (new).
**Integration:** `src/scene/ExhibitScene.ts` constructs one `MaterialLibrary` in the constructor (after renderer detection), calls `this.materials.applyToZone(id, content)` inside `ensureZone()` **before** `registerZoneContent()` → `InspectionController.indexGroup()`, reports it from `getExtraInfo().materials`, and disposes it in `dispose()`.

### 2.1 How materials are chosen and shared

- `MATERIAL_SPECS`: name → `MaterialSpec` (`family`, `roughness`, `metalness`, `clearcoat`, `clearcoatRoughness`, `sheen`, `sheenRoughness`, `sheenColor`, `ior`, `specularIntensity`, `envMapIntensity`, `emissive`, `emissiveIntensity`, `transparent`, `depthWrite`, `side`, `fallbackColor`).
- `MATERIAL_OVERRIDES`: optional per-material refinements selected by the mesh's exported `pf_inspect` (resolved through ancestors) or `pf_category` extras. Three materials use it:
  - `M_Flagellum` → `inspect=matrix` = gel EPS strands (`eps-strands` variant); `inspect=pili` = matte flagella (`flagella`).
  - `M_OuterMembrane_Porin` → `inspect=none` = `Airway_Biofilm_TrueScale_Rods` (`airway-rods` variant); `inspect=outer_membrane` = molecular porins.
  - `M_OuterMembrane_LPS` → `inspect=none` = `Susceptibility_Zone_2/3` schematic colonies (`pathway-colony`); `inspect=outer_membrane` = real wet LPS.
- Base colours come from the GLB (`pf_base_color`); the library only changes optical response. `MeshStandardMaterial.prototype.copy.call(physical, source)` copies every standard channel (maps, alpha, side, fog, toneMapped). Physical-only channels are set explicitly (never `MeshPhysicalMaterial.copy()` on a standard source — that dereferences `sheenColor` and throws).
- Cache key: `name | variant | tier | hasVertexColor | source signature (colour/emissive/emissiveIntensity/opacity/transparent/side)`. Identical materials across zones share one `MeshPhysicalMaterial` instance. **Current GLBs:** 53 source instances → 49 runtime materials (46 distinct names + 3 context variants), 1,015 cache reuses, 0 unmapped. **Rebuilt blend:** 62 → 58, 1,020 reuses, 0 unmapped.
- Unknown material names are left untouched (original GLB material) and listed in `getReport().unmapped`; `getExtraInfo().materials` is the live diagnostic.
- No textures or network requests are created; all response is built from material properties.

### 2.2 Vertex colours

- `hasVertexColor = Boolean(mesh.geometry.getAttribute("color"))` per mesh; `material.vertexColors = hasVertexColor`.
- `M_Bacteria_Rod` spec keeps the GLB base colour as-is: with the new export `baseColorFactor` is white and `COLOR_0` supplies the linear tint; with the old committed GLB the base colour stays `(0.2,0.28,0.25)` and the white `COLOR_0` is a no-op (no visual regression). `fallbackColor: "#7b9089"` is applied only if a rod mesh has no `COLOR_0` at all.
- Runtime evidence: `after_vertex` report has `vertexColorMeshes: 5`, `vertexTintedMaterials: ["M_Bacteria_Rod"]`, `M_Bacteria_Rod.vertexColors: true`, `color: "#ffffff"`; `candidate` report identical. Pixel diff `after → after_vertex` on `02-biofilm-surface.png`: **7.32 % of pixels changed by > 8/255**, mean abs diff 1.66, luminance 82.8 → 81.4 (tints only change rod colours; 01/07/09 are 0.00 %).

### 2.3 Quality tiers and fallback

`resolveMaterialQuality({ softwareRenderer, deviceMemoryGb, hardwareConcurrency, search })`:

| Tier | When | Behaviour |
|---|---|---|
| `high` (default) | Hardware WebGL2, `navigator.deviceMemory >= 4` (or unknown), `hardwareConcurrency >= 4` | Full physical layer: roughness, metalness, clearcoat + clearcoatRoughness, sheen + colour + roughness, ior, specularIntensity, envMapIntensity, emissive. |
| `reduced` | Software renderer (`swiftshader`, `llvmpipe`, `softpipe`, `software`, `basic render`), deviceMemory < 4 GB, hardwareConcurrency < 4, or `?materials=reduced` | Still `MeshPhysicalMaterial` (same material graph / inspection clones), but `clearcoat = 0`, `sheen = 0`, `envMapIntensity` clamped to ≤ 1. Roughness, ior, emissive, alpha/depthWrite are kept. |

- Real `KHR_materials_transmission` is **not** enabled in either tier: Three.js would add a second full-scene render pass per frame. Hydrated gels use the exported alpha blend + clearcoat/sheen instead. This is the deliberate reduction and it is listed in `getReport().reductions`.
- Software fallback verified: SwiftShader (`ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (LLVM 10.0.0) …)`) → `tier: "reduced"`, `tierSource: "auto"`, `reasons: ["software WebGL renderer detected"]`, `M_Epithelium_Wet`/`M_Mucus_Gel`/`M_Aerosol_Droplet` clearcoat 0 / sheen 0 / envMapIntensity 1, roughness and alpha preserved, 0 console errors. Raw output: `qa/visual_refinement/web_materials/exporter/auto_tier_swiftshader.json`.
- `?materials=high` and `?materials=reduced` are accepted as QA overrides (`tierSource: "query"`).

### 2.4 Complete mapping table (source Blender material → runtime material properties)

Generated from the live `candidate` browser report (rebuilt-blend material set: 56 names + 2 context variants = 58), followed by the 4 library-only specs. Columns: **Base colour** = final `MeshPhysicalMaterial.color` (sRGB hex; source GLB colour unless noted), **CC** = clearcoat / clearcoatRoughness, **Sheen** = sheen / sheenRoughness / colour, **IOR / Spec** = ior / specularIntensity, **Env** = envMapIntensity, **Emissive** = colour @ intensity, **Alpha** = transparent flag + opacity + depthWrite, **VC** = vertex colours, **Meshes** = mesh count in the candidate capture.

| Material (variant) | Family | Base colour | Rough | Metal | CC | Sheen | IOR / Spec | Env | Emissive | Alpha | VC | Meshes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `M_Accent_Teal` | pathway_board | `#76b1b5` | 0.26 | 0 | 0.58 / 0.14 | 0.12 / 0.55 `#cdeeee` | 1.48 / 1 | 1.42 | - | opaque | - | 4 |
| `M_Accent_Terracotta` | pathway_board | `#d4a289` | 0.32 | 0 | 0.46 / 0.18 | 0.14 / 0.58 `#ffe1d2` | 1.48 / 1 | 1.32 | - | opaque | - | 1 |
| `M_Aerosol_Droplet` | airway_mucus | `#f6fcff` | 0.02 | 0 | 1 / 0.02 | 0.12 / 0.4 `#eefaff` | 1.333 / 1 | 2 | - | alpha 0.4, depthWrite off | - | 1 |
| `M_Agar_Schematic` | pathway_board | `#ddd1b5` | 0.64 | 0 | 0.14 / 0.38 | 0.18 / 0.7 `#f1e6c8` | 1.45 / 0.86 | 1.02 | - | opaque | - | 1 |
| `M_Airway_Biofilm_EPS_Gel` | biofilm_matrix | `#e7f6f1` | 0.12 | 0 | 0.48 / 0.12 | 0.32 / 0.54 `#e6f4ee` | 1.35 / 1 | 1.5 | - | alpha 0.45, depthWrite off | - | 1 |
| `M_Airway_Biofilm_Plaque` | biofilm_rod | `#659081` | 0.36 | 0 | 0.42 / 0.2 | 0.26 / 0.68 `#cfe0c6` | 1.44 / 0.96 | 1.3 | - | opaque | - | 1 |
| `M_Bacteria_Rod` | biofilm_rod | `#ffffff` | 0.44 | 0 | 0.3 / 0.28 | 0.3 / 0.7 `#cfe3cd` | 1.45 / 0.92 | 1.22 | - | opaque | COLOR_0 | 5 |
| `M_Biofilm_EPS_Fibril` | biofilm_matrix_strands | `#eaecd4` | 0.26 | 0 | 0.32 / 0.2 | 0.32 / 0.6 `#eae4ba` | 1.36 / 1 | 1.36 | - | alpha 0.6, depthWrite off | - | 1 |
| `M_Biofilm_EPS_Sheet` | biofilm_matrix | `#dde2c5` | 0.2 | 0 | 0.36 / 0.16 | 0.34 / 0.56 `#e9e3b6` | 1.35 / 1 | 1.42 | - | alpha 0.45, depthWrite off | - | 1 |
| `M_Biofilm_EPS_Socket` | biofilm_matrix | `#c5cead` | 0.3 | 0 | 0.26 / 0.22 | 0.28 / 0.6 `#e2e3bd` | 1.37 / 1 | 1.32 | - | alpha 0.6, depthWrite off | - | 1 |
| `M_Biofilm_EPS_Strand` | biofilm_matrix_strands | `#dfe2c2` | 0.24 | 0 | 0.34 / 0.18 | 0.34 / 0.58 `#e9e3b6` | 1.36 / 1 | 1.38 | - | alpha 0.55, depthWrite off | - | 1 |
| `M_Biofilm_Matrix` | biofilm_matrix | `#d1ddc2` | 0.08 | 0 | 0.52 / 0.1 | 0.34 / 0.55 `#e9e3b6` | 1.34 / 1 | 1.45 | - | alpha 0.42, depthWrite off | - | 3 |
| `M_Biofilm_Substratum_Hydrated` | biofilm_matrix | `#b5a686` | 0.3 | 0 | 0.42 / 0.24 | 0.26 / 0.6 `#e6d7b4` | 1.36 / 0.96 | 1.32 | - | opaque | - | 1 |
| `M_Cilia` | airway_tissue | `#f5eadf` | 0.26 | 0 | 0.46 / 0.18 | 0.38 / 0.64 `#ffe8dc` | 1.42 / 0.98 | 1.36 | - | opaque | - | 8 |
| `M_Cilia_Macro_Illustrative` | airway_tissue | `#f8efe5` | 0.22 | 0 | 0.4 / 0.16 | 0.36 / 0.62 `#ffe8dc` | 1.42 / 0.98 | 1.36 | - | opaque | - | 8 |
| `M_Cytoplasm` | host_cytoplasm | `#bcb19b` | 0.64 | 0 | 0.06 / 0.5 | 0.36 / 0.78 `#dccdaa` | 1.42 / 0.78 | 0.9 | - | opaque | - | 4 |
| `M_DNA_Genome` | virion_genome | `#eaca76` | 0.4 | 0 | 0.24 / 0.3 | 0.2 / 0.68 `#ffe2a8` | 1.47 / 1 | 1.06 | `#f0a63c` @ 0.42 | opaque | - | 2 |
| `M_Epithelium_CutEdge` | airway_tissue | `#d1867c` | 0.5 | 0 | 0.22 / 0.32 | 0.22 / 0.68 `#ffd0c0` | 1.4 / 0.9 | 1.05 | - | opaque | - | 1 |
| `M_Epithelium_Wet` | airway_tissue | `#d6867c` | 0.22 | 0 | 0.74 / 0.08 | 0.3 / 0.58 `#ffd9c8` | 1.4 / 1 | 1.55 | - | opaque | - | 1 |
| `M_Flagellum` (flagella) | biofilm_filament | `#c4b193` | 0.7 | 0 | 0 | 0.28 / 0.82 `#e4e8df` | 1.44 / 0.8 | 0.96 | - | opaque | - | 1 |
| `M_Goblet_Cell` | airway_tissue | `#f3e7d7` | 0.18 | 0 | 0.7 / 0.08 | 0.32 / 0.56 `#ffe8d4` | 1.4 / 1 | 1.6 | - | opaque | - | 1 |
| `M_InnerMembrane` | host_inner_membrane | `#dfd6bc` | 0.2 | 0 | 0.74 / 0.1 | 0.26 / 0.55 `#ffe8c9` | 1.46 / 1 | 1.72 | - | opaque | - | 2 |
| `M_InnerMembrane_CutFace` | host_inner_membrane | `#efe5c8` | 0.5 | 0 | 0.2 / 0.36 | 0.24 / 0.65 `#ffe8c9` | 1.45 / 0.9 | 1.12 | - | opaque | - | 2 |
| `M_LUZ19_Adaptor_gp33` | virion_adaptor | `#e5d7b8` | 0.34 | 0 | 0.34 / 0.24 | 0.18 / 0.64 `#ffe8c4` | 1.48 / 0.98 | 1.38 | - | opaque | - | 15 |
| `M_LUZ19_Capsid_gp32` | virion_capsid | `#b3d3d3` | 0.42 | 0 | 0.22 / 0.34 | 0.36 / 0.68 `#d8ece6` | 1.46 / 0.92 | 1.32 | - | opaque | - | 420 |
| `M_LUZ19_Channel_gp29` | virion_tail_channel | `#90babd` | 0.24 | 0 | 0.36 / 0.18 | 0.16 / 0.58 `#a9e0e6` | 1.47 / 1 | 1.55 | `#062226` @ 0.5 | opaque | - | 6 |
| `M_LUZ19_Core_Cap_gp37` | virion_core | `#d3a08e` | 0.44 | 0 | 0.22 / 0.3 | 0.28 / 0.68 `#f6bca1` | 1.46 / 1 | 1.24 | `#2c120a` @ 0.28 | opaque | - | 8 |
| `M_LUZ19_Core_Middle_gp36` | virion_core | `#e6c2ad` | 0.5 | 0 | 0.16 / 0.34 | 0.28 / 0.7 `#f8c5a6` | 1.45 / 1 | 1.18 | `#2a140b` @ 0.22 | opaque | - | 24 |
| `M_LUZ19_Core_Scaffold_gp35` | virion_core | `#dfb19b` | 0.56 | 0 | 0.12 / 0.38 | 0.26 / 0.72 `#f6c9b0` | 1.44 / 0.86 | 1.14 | - | opaque | - | 16 |
| `M_LUZ19_Crown_gp38` | virion_tail | `#dacab3` | 0.31 | 0 | 0.38 / 0.22 | 0.2 / 0.6 `#ffe7c8` | 1.47 / 1 | 1.42 | - | opaque | - | 18 |
| `M_LUZ19_Decor_gp47` | virion_decoration | `#e5e7d6` | 0.54 | 0 | 0.14 / 0.44 | 0.4 / 0.76 `#fff2da` | 1.45 / 0.9 | 1.2 | - | opaque | - | 120 |
| `M_LUZ19_Decor_gp48` | virion_decoration | `#cee3da` | 0.5 | 0 | 0.16 / 0.42 | 0.42 / 0.74 `#e8f5e6` | 1.45 / 0.9 | 1.24 | - | opaque | - | 241 |
| `M_LUZ19_Fibre_DistalTip` | virion_fibre | `#ddd1bf` | 0.66 | 0 | 0.05 / 0.5 | 0.32 / 0.8 `#f7e8cf` | 1.44 / 0.82 | 1.04 | - | opaque | - | 6 |
| `M_LUZ19_Fibre_Protein` | virion_fibre | `#edebe3` | 0.72 | 0 | 0 | 0.3 / 0.82 `#f4f1e6` | 1.44 / 0.8 | 0.98 | - | opaque | - | 22 |
| `M_LUZ19_Nozzle_gp34` | virion_tail | `#b5cddd` | 0.27 | 0 | 0.46 / 0.18 | 0.18 / 0.58 `#d6e6f5` | 1.48 / 1 | 1.5 | - | opaque | - | 6 |
| `M_LUZ19_Portal_gp30` | virion_portal | `#dfcbaf` | 0.3 | 0 | 0.42 / 0.2 | 0.2 / 0.58 `#ffe0b5` | 1.48 / 1 | 1.45 | - | opaque | - | 12 |
| `M_Mucus_Gel` | airway_mucus | `#d7cead` | 0.05 | 0 | 0.72 / 0.06 | 0.38 / 0.5 `#fff0c9` | 1.36 / 1 | 1.65 | - | alpha 0.55, depthWrite off | - | 1 |
| `M_Mucus_Ridge_Gel` | airway_mucus | `#e2dab8` | 0.06 | 0 | 0.68 / 0.07 | 0.38 / 0.5 `#fff0c9` | 1.36 / 1 | 1.6 | - | alpha 0.6, depthWrite off | - | 1 |
| `M_Neutrophil_Bg` | airway_tissue | `#d4c5c8` | 0.44 | 0 | 0.3 / 0.28 | 0.32 / 0.68 `#eed6da` | 1.4 / 0.92 | 1.1 | - | opaque | - | 2 |
| `M_OuterMembrane_CutFace` | host_outer_membrane | `#c8d4b5` | 0.52 | 0 | 0.16 / 0.4 | 0.2 / 0.7 `#e2ead3` | 1.46 / 0.9 | 1.08 | - | opaque | - | 4 |
| `M_OuterMembrane_LPS` | host_outer_membrane | `#a0af9b` | 0.2 | 0 | 0.82 / 0.1 | 0.2 / 0.58 `#d9e8cf` | 1.47 / 1 | 1.75 | - | opaque | - | 8 |
| `M_OuterMembrane_LPS` (pathway-colony) | pathway_colony | `#a0af9b` | 0.54 | 0 | 0.2 / 0.32 | 0.16 / 0.58 `#d9e8cf` | 1.47 / 0.88 | 1.04 | - | opaque | - | 2 |
| `M_OuterMembrane_Porin` (airway-rods) | airway_rod | `#b3c4ad` | 0.44 | 0 | 0.32 / 0.28 | 0.3 / 0.6 `#cfe3cd` | 1.47 / 0.92 | 1.22 | - | opaque | - | 1 |
| `M_OuterMembrane_Porin` | host_outer_membrane | `#b3c4ad` | 0.3 | 0 | 0.62 / 0.14 | 0.16 / 0.6 `#d9e8cf` | 1.47 / 1 | 1.62 | - | opaque | - | 2 |
| `M_Peptidoglycan` | host_peptidoglycan | `#e7e1cb` | 0.58 | 0 | 0.2 / 0.36 | 0.46 / 0.72 `#f2ead2` | 1.46 / 0.92 | 1.15 | - | opaque | - | 6 |
| `M_Plaque_Alabaster` | pathway_board | `#f1ede5` | 0.42 | 0 | 0.38 / 0.26 | 0.16 / 0.6 `#fff8ea` | 1.48 / 0.98 | 1.24 | - | opaque | - | 15 |
| `M_Plaque_Clear_Zone` | pathway_board | `#efead6` | 0.08 | 0 | 0.8 / 0.08 | 0.14 / 0.5 `#fff7dc` | 1.36 / 1 | 1.6 | - | alpha 0.8, depthWrite off | - | 3 |
| `M_Plinth_Basalt` | pathway_board | `#4b575d` | 0.38 | 0.06 | 0.3 / 0.3 | 0.1 / 0.6 `#aab6b8` | 1.5 / 0.96 | 1.25 | - | opaque | - | 2 |
| `M_Ribosome` | host_cytoplasm | `#ddd8cb` | 0.68 | 0 | 0.05 / 0.5 | 0.26 / 0.8 `#f0e9d4` | 1.44 / 0.78 | 0.9 | - | opaque | - | 1 |
| `M_Secretin_Pore` | host_pilus | `#dac8aa` | 0.32 | 0 | 0.36 / 0.22 | 0.16 / 0.6 `#ffe4bd` | 1.47 / 0.96 | 1.38 | - | opaque | - | 1 |
| `M_SmoothMuscle` | airway_tissue | `#ad6569` | 0.48 | 0 | 0.26 / 0.3 | 0.22 / 0.68 `#ffd3c7` | 1.42 / 0.92 | 1.1 | - | opaque | - | 1 |
| `M_SmoothMuscle_CutEdge` | airway_tissue | `#c87373` | 0.46 | 0 | 0.22 / 0.32 | 0.2 / 0.68 `#ffd3c7` | 1.42 / 0.92 | 1.14 | - | opaque | - | 1 |
| `M_Submucosa` | airway_tissue | `#ddc4ac` | 0.56 | 0 | 0.16 / 0.36 | 0.26 / 0.72 `#f2d5c0` | 1.4 / 0.88 | 1.02 | - | opaque | - | 1 |
| `M_Submucosa_CutEdge` | airway_tissue | `#ecdac5` | 0.46 | 0 | 0.2 / 0.34 | 0.22 / 0.7 `#f6e2cc` | 1.4 / 0.9 | 1.1 | - | opaque | - | 1 |
| `M_Teaching_Phage_Schematic` | teaching_schematic | `#c5dddb` | 0.38 | 0 | 0.3 / 0.28 | 0.28 / 0.68 `#dff0ee` | 1.45 / 0.94 | 1.24 | - | opaque | - | 22 |
| `M_Teaching_Synthesis` | teaching_schematic | `#ecd795` | 0.34 | 0 | 0.34 / 0.24 | 0.22 / 0.62 `#ffe6b0` | 1.46 / 0.96 | 1.32 | `#3a2a0c` @ 0.26 | opaque | - | 28 |
| `M_Text_Ink` | pathway_board | `#55656c` | 0.62 | 0 | 0.08 / 0.5 | 0.06 / 0.7 `#c8d2da` | 1.5 / 0.7 | 0.82 | - | opaque | - | 6 |
| `M_TypeIV_Pilus` | host_pilus | `#c8dfeb` | 0.66 | 0 | 0.05 / 0.5 | 0.3 / 0.8 `#f6efdc` | 1.44 / 0.84 | 0.98 | - | opaque | - | 3 |
| `M_Altered_Pilus_Receptor` | host_pilus | `#c5b1b5` | 0.68 | 0 | 0.04 / 0.5 | 0.26 / 0.8 `#f0dfe2` | 1.44 / 0.82 | 0.95 | - | opaque | - | library only |
| `M_Biofilm_Matrix_Concept` | biofilm_matrix | `#cbd4c5` | 0.1 | 0 | 0.46 / 0.12 | 0.34 / 0.55 `#e9e3b6` | 1.34 / 1 | 1.4 | - | alpha 0.78, depthWrite off | - | library only |
| `M_Periplasmic_Space` | host_cytoplasm | `#cec8b5` | 0.34 | 0 | 0.4 / 0.2 | 0.28 / 0.6 `#f1e8c8` | 1.38 / 1 | 1.25 | - | alpha 0.72, depthWrite off | - | library only |
| `M_ScaleBar_Ivory` | pathway_board | `#f7f6f0` | 0.36 | 0 | 0.24 / 0.3 | 0.12 / 0.6 `#f4f0e2` | 1.46 / 0.92 | 1.06 | `#e6e0cc` @ 0.25 | opaque | - | library only |

Notes:
- The `M_Flagellum (eps-strands)` override (roughness 0.22, clearcoat 0.42/0.16, sheen 0.36, env 1.32) is exercised by the pre-refinement GLBs (`after/report.json`, where `Biofilm_EPS_Strands` still uses `M_Flagellum`); the rebuilt blend uses the dedicated `M_Biofilm_EPS_Strand` / `M_Biofilm_EPS_Fibril` instead, so it is kept for backwards compatibility.
- `M_Airway_Biofilm_Plaque` and `M_Mucus_Gel` keep their existing entries (unchanged behaviour; new colours/roughness from the GLB flow through automatically).
- `M_Bacteria_Rod` shows `#ffffff` in the rebuilt-blend capture because the exporter writes a white baseColorFactor; in the committed-GLB capture it is `#7c9089` (old flattened base colour). Both render correctly with the corresponding `COLOR_0`.

### 2.5 Deliberate physical-response summary

- **Capsid / decoration (protein):** satin, moderate roughness (gp32 0.42, gp48 0.50, gp47 0.54), subtle clearcoat 0.14–0.22 with rough 0.34–0.44, soft sheen 0.36–0.42 in pale teal/cream, no metallic, env 1.20–1.32. No pearl gloss.
- **Portal / adaptor / core / tail:** portal warm and more polished (rough 0.30, cc 0.42, env 1.45); adaptor intermediate (0.34, cc 0.34); core clay/terracotta matte (rough 0.44–0.56, cc 0.12–0.22, faint warm ember 0.22–0.28); nozzle short tail cool steel-blue satin (rough 0.27, cc 0.46, env 1.50); crown warm ivory (0.31, cc 0.38); channel deepest teal with faint cold emission.
- **Fibres:** matte protein, roughness 0.66–0.72, clearcoat 0–0.05, sheen 0.30–0.32, env 0.98–1.04.
- **DNA:** restrained warm amber emission `#f0a63c` @ 0.42, roughness 0.40, clearcoat 0.24/0.30, env 1.06.
- **Outer membrane (wet LPS):** roughness 0.20, clearcoat 0.82/0.10, sheen 0.20, ior 1.47, env 1.75; porins 0.30 / 0.62 / env 1.62; cut face drier 0.52 / 0.16 / env 1.08. Roughness variation is expressed across the membrane complex (LPS vs porin vs cut face) and across the pathway colony variant; per-pixel variation is not possible without UVs/textures.
- **Peptidoglycan:** matte 0.58, low clearcoat 0.20, strong soft sheen 0.46, env 1.15.
- **Inner membrane:** wet 0.20, clearcoat 0.74/0.10, env 1.72, ior 1.46; cut face 0.50 / 0.20 / env 1.12.
- **Cytoplasm / ribosomes:** soft matte (0.64–0.68) with warm sheen, env 0.90.
- **Airway tissue:** wet epithelium 0.22 / cc 0.74 / env 1.55; goblet 0.18 / 0.70 / 1.60; cilia 0.26 / 0.46 / 1.36; macro cilia 0.22 / 0.40 / 1.36; muscle 0.48 / 0.26; cut edges 0.46–0.50 matte.
- **Mucus / EPS gels:** alpha-translucent with clearcoat + sheen (`M_Mucus_Gel` rough 0.05, cc 0.72, env 1.65; `M_Mucus_Ridge_Gel` 0.06 / 0.68 / 1.60; `M_Airway_Biofilm_EPS_Gel` 0.12 / 0.48 / 1.50; EPS sheet/socket/strand/fibril 0.2–0.3 / cc 0.26–0.36). `depthWrite = false`, `transparent = true`.
- **Biofilm rods:** vertex-tinted, roughness 0.44, clearcoat 0.30/0.28, sheen 0.30, env 1.22; `fallbackColor` only when `COLOR_0` is absent.
- **Pathway board:** museum vitrine, not wet: basalt rough 0.38 with metalness 0.06, alabaster 0.42 / cc 0.38, agar 0.64 matte, accents satin, clear-zone plaque alpha 0.80 glass.

### 2.6 Themes / side / depthWrite / alpha

- `side` is preserved from the GLB (all exported materials are `doubleSided: true`, so `DoubleSide` is retained; no material is forced single-sided).
- `transparent` / `opacity` come from the exported GLB alpha for every gel; the library only asserts `transparent: true` + `depthWrite: false` for the translucent gel family. Opaque materials keep `depthWrite: true`.
- The DOM light/dark theme toggle does not change 3D materials (existing behaviour; the light theme is CSS only and was left untouched).
- `scene.environmentIntensity` was raised from **0.32 → 0.48** in `ExhibitScene` so clearcoat/sheen/ior produce a visible specular lobe. This also lifts untextured surfaces slightly (mean screenshot luminance +3–5/255; see §5).

## 3. Preservation checks

- **InspectionController ordering:** `materials.applyToZone()` runs before `inspection.indexGroup()` in `ensureZone()`. `indexGroup` stores the upgraded `MeshPhysicalMaterial` as `record.base`.
- **Highlight / dim / restore** (measured in browser, identical across `before_head`, `after`, `after_vertex`, `reduced`):
  - before: `{ selected: null, highlightedMeshes: 0, dimmedMeshes: 0, available: false }`
  - during `inspect("capsid")`: `{ selected: "capsid", highlightedMeshes: 420, dimmedMeshes: 644, matchedIds: ["capsid"], available: true }` (candidate: 658 dimmed)
  - after `clearInspection()`: `{ selected: null, highlightedMeshes: 0, dimmedMeshes: 0, available: false }`
- **Dim clones** (`InspectionController.dimFor`): clone opacity capped at 0.075, emissive zeroed, depthWrite false, and now clearcoat/sheen zeroed and envMapIntensity ≤ 0.6 so the 1,000+ dimmed molecular meshes do not pay the physical lobes. Highlight clones keep the full physical response and gain the warm emissive `#ffcf8f` at ≥ 0.55.
- **Biofilm density slider** (`setBiofilmDensity(d)`): `opacity = (0.16 + 0.56·d) × scale`, where `scale = authoredOpacity / 0.42` for translucent (authored < 1) materials and `1` for opaque ones. This keeps existing behaviour for `M_Biofilm_Matrix` (0.42 → scale 1) and `M_Flagellum` (1.0 → scale 1, old GLBs), while preserving the new gel hierarchy. Measured at `d = 0.85` (expected base 0.636) on the rebuilt blend:
  - `M_Biofilm_Matrix` 0.636 · `M_Biofilm_EPS_Sheet` 0.681 · `M_Airway_Biofilm_EPS_Gel` 0.681 · `M_Biofilm_EPS_Strand` 0.833 · `M_Biofilm_EPS_Socket` 0.909 · `M_Biofilm_EPS_Fibril` 0.909 (all transparent, depthWrite off)
  - `M_Mucus_Ridge_Gel` stays 0.60 (inspect id null → not part of the matrix slider), `M_Flagellum` flagella stays opaque 1.0.
  - On the committed old GLBs: `M_Biofilm_Matrix` 0.636 and `M_Flagellum` (`eps-strands`) 0.636, `M_Flagellum` (`flagella`) 1.0.
- **Morph targets:** `molecular.glb` still exports 6 morph meshes with `Bind_Pilus`/`Miss_Unbound`; the runtime check in `09-inspection-capsid` and `candidate` reports `fibres: 6`, `morphTargets: ["Bind_Pilus","Miss_Unbound"]`; targeted E2E `boots with real Blender-exported GLBs…` passes.
- **Labels, cameras, docking, lytic, comparison, resistance, exploded, themes, fallback:** unchanged code paths; the full desktop Playwright suite passes (§6). The fallback placeholder materials in `src/scene/fallback.ts` remain `MeshStandardMaterial` and are not upgraded by the library (no name matches); inspection indexes them as before.
- **Test-hook additions:** `getExtraInfo()` now also returns `materials` (`MaterialLibraryReport`) and `renderer` (`{ drawCalls, triangles, lines, points, programs, geometries, textures }`). Existing fields are unchanged and additive only.

## 4. Browser before/after captures

**Harness:** `qa/visual_refinement/holdout/capture_web_materials.mjs` (kept in the repo; launches system Chrome headless with hardware ANGLE/D3D11, 1440×900, DPR 1). For each variant it records 3 fresh loads (ready / all-assets timestamps, resource timings), per-view rAF FPS, frame-time p50/p95, draw calls per frame (instrumented `WebGL2RenderingContext.drawElements/drawArrays*`), screenshot, inspection and density state. `qa/visual_refinement/holdout/audit_glb_materials.mjs` is the GLB inspector.

| Variant | Directory | What it is |
|---|---|---|
| `before_head` | `qa/visual_refinement/web_materials/before_head/` | `git archive HEAD` source built with `bun run --bun build`, served from a temp static server; HEAD `shared/scene_spec.json` (phage_portrait 56 mm, receptor_docking 48 mm). 3 runs, 11 shots. |
| `after` | `…/web_materials/after/` | Material-library build on Vite preview with the committed `public/assets` (biofilm.glb still the old white-COLOR_0 export). |
| `after_vertex` | `…/web_materials/after_vertex/` | Material-library build with a temp `dist` copy where `assets/biofilm.glb` is the temp `--vertex-color ACTIVE` export (COLOR_0 tints). |
| `reduced` | `…/web_materials/reduced/` | Same build with `?materials=reduced`. |
| `candidate` | `…/web_materials/candidate/` | Material-library build with a temp `dist` copy using GLBs exported from the biofilm-airway candidate blend (16:48) — exercises all 10 new materials and the new EPS alphas. |
| `exporter` | `…/web_materials/exporter/` | GLB audits, exporter mode matrix, SwiftShader auto-tier, candidate/project export summaries. |

**Important caveat for comparing images:** `shared/scene_spec.json` was modified by another workstream after the old `dist` was built. The committed `after` build therefore shows the new camera poses for `03-phage-portrait` (85 mm) and `04-receptor-docking` (58 mm), which is why those two views differ strongly from `before_head`; `before_head` vs `after` material differences are clean for all other views. The `after → after_vertex` pair isolates vertex colours (identical build and camera).

Key pixel-diff numbers (`qa/visual_refinement/web_materials/pixel_diff.json`; mean abs diff / max diff / % pixels with any channel diff > 8 / mean luminance):

| View | `before_head → after` (material library) | `after → after_vertex` (COLOR_0) | `before_head → reduced` |
|---|---|---|---|
| 01-airway-overview | 4.13 / 63 / **30.22 %** / 73.8→77.8 | 0.00 / 1 / 0.00 % | 3.84 / 31 / 27.85 % / 73.8→77.5 |
| 02-biofilm-surface | 5.30 / 72 / **30.98 %** / 77.6→82.8 | 1.66 / 87 / **7.32 %** / 82.8→81.4 | 4.23 / 107 / 25.29 % / 77.6→81.7 |
| 03-phage-portrait (camera also changed) | 21.61 / 220 / 40.16 % / 66.4→69.5 | 0.08 / 204 / 0.21 % | 21.40 / 221 / 39.74 % / 66.4→69.3 |
| 04-receptor-docking (camera also changed) | 16.21 / 229 / 20.65 % / 40.5→47.4 | 0.17 / 178 / 0.47 % | 16.12 / 229 / 20.39 % / 40.5→47.2 |
| 05-envelope-cross-section | 3.73 / 115 / **24.88 %** / 61.2→64.9 | 0.06 / 108 / 0.20 % | 3.47 / 79 / 24.07 % / 61.2→64.6 |
| 06-exploded-molecular | 0.62 / 60 / 3.88 % / 26.6→27.2 | 0.04 / 116 / 0.09 % | 0.60 / 85 / 3.70 % / 26.6→27.2 |
| 07-therapeutic-pathway | 4.56 / 70 / **28.03 %** / 62.7→67.2 | 0.00 / 0 / 0.00 % | 3.60 / 35 / 26.03 % / 62.7→66.2 |
| 08-teaching-lifecycle | 2.72 / 81 / **20.58 %** / 52.5→55.0 | 0.03 / 80 / 0.10 % | 2.53 / 82 / 20.43 % / 52.5→55.0 |
| 09-inspection-capsid | 7.31 / 211 / 21.69 % / 41.7→41.4 | 0.00 / 0 / 0.00 % | 7.30 / 211 / 21.63 % / 41.7→41.4 |
| 09b-inspection-outer-membrane | 1.78 / 38 / 11.36 % / 54.4→56.1 | 0.01 / 49 / 0.07 % | 1.82 / 48 / 11.84 % / 54.4→56.2 |
| 09c-inspection-matrix | 1.36 / 27 / 0.46 % / 54.2→55.4 | 0.53 / 49 / 0.00 % / 55.4→54.9 | 1.39 / 51 / 0.13 % / 54.2→55.5 |

Visual inspection of the actual PNGs (read with the image tool):
- `after/01-airway-overview.png` vs `before_head/01-airway-overview.png`: wetter, more saturated rose epithelium with a visible clearcoat highlight along the wall, mucus blanket and macro-cilia read as translucent gel surfaces; the biofilm focus remains legible. Mean luminance +4.0.
- `after/02-biofilm-surface.png` vs `before_head`: rods pick up a satin highlight and the EPS/substratum is more hydrated; `after_vertex/02-biofilm-surface.png` adds the per-rod tint variation (cooler teal vs warmer olive cells) — visible in the upper-left rod cluster.
- `after/05-envelope-cross-section.png`: outer membrane and peptidoglycan are smoother and wetter; capsid stays satin; DNA is warmer. `after/03-phage-portrait.png` (new 85 mm camera) shows a clean satin protein shell without pearl gloss; `after/06-exploded-molecular.png` shows the warm DNA coil and separated portal/adaptor/core.
- `after/07-therapeutic-pathway.png`: alabaster tiles and teal badges gain a soft museum-vitrine sheen; text/ink remains matte. `after/08-teaching-lifecycle.png`: the teaching envelope gains wet highlights; synthesis units read warmer.
- `after/09-inspection-capsid.png`: selected capsid is warm-highlighted (~420 meshes), everything else is nearly invisible; no material errors. `after/09c-inspection-matrix.png`: 3 matrix meshes isolated, EPS strands read as gel strands.
- `candidate/*` (rebuilt blend): `01-airway-overview.png` and `02-biofilm-surface.png` are markedly richer (new geometry + new gels); `09c-inspection-matrix.png` shows the varying-opacity EPS layers. **`candidate/03-phage-portrait.png`, `05-envelope-cross-section.png`, `09-inspection-capsid.png` show the LUZ19 as speckled point clouds** because the candidate molecular GLB's meshes are invalid (see §1.6) — a Blender geometry issue, not a material issue.

## 5. Performance observations

**Production bundle** (`bun run --bun build`, Vite 7.3.8):

| Artifact | HEAD baseline | Material library |
|---|---|---|
| main JS | 168.22 kB (gzip 50.99 kB) | **192.87 kB (gzip 57.04 kB)** |
| three vendor JS | 664.57 kB (gzip 169.58 kB) | 664.58 kB (gzip 169.59 kB) |
| CSS | 55.88 kB | 55.88 kB |

**Load time** (browser `performance.now()` at hook existence / all 5 zones loaded; system Chrome, Vite preview, 3 loads per variant, 1440×900, DPR 1; machine shared with concurrent Blender renders, so cold samples vary):

| Variant | run 1 (cold) ready / all assets | run 2 ready / all | run 3 ready / all |
|---|---|---|---|
| `before_head` (HEAD) | 1,338 / 1,511 ms | 313 / 506 ms | 300 / 505 ms |
| `after` (material library) | 1,688 / 1,944 ms | 336 / 584 ms | 324 / 569 ms |
| `after_vertex` | 1,648 / 1,827 ms | 313 / 502 ms | 309 / 487 ms |
| `reduced` | 1,403 / 1,594 ms | 329 / 556 ms | 332 / 557 ms |

The warm-load cost is essentially unchanged (+20–80 ms, within noise); the cold sample is +350 ms on one run, consistent with the +5.7 kB gzip parse and CPU contention. `after_vertex` is no slower than `after` despite the extra colour data (biofilm.glb is 254 kB *smaller*).

**Per-view FPS / draw calls** (2.5 s rAF measurement after a 1.9 s settle; draw calls per frame from instrumented WebGL2 calls):

| View | Draw calls/frame (all variants) | `before_head` fps | `after` fps | `after_vertex` fps | `reduced` fps |
|---|---|---|---|---|---|
| 01-airway-overview | 25 | 60.3 | 60.3 | 60.2 | 60.1 |
| 02-biofilm-surface | 12 | 60.4 | 60.1 | 60.2 | 60.0 |
| 03-phage-portrait | 693 | 60.3 | 60.3 | 60.1 | 60.3 |
| 04-receptor-docking | 695 | 60.1 | 60.3 | 60.1 | 60.3 |
| 05-envelope-cross-section | 722 | 60.3 | 60.4 | 60.3 | 60.3 |
| 06-exploded-molecular | 671 | 60.2 | 60.2 | 60.2 | 60.1 |
| 07-therapeutic-pathway | 37 | 60.2 | 60.2 | 60.0 | 60.1 |
| 08-teaching-lifecycle | 60 | 60.1 | 60.4 | 60.2 | 60.2 |
| 09-inspection-capsid | 1,066 | 60.2 | 60.2 | 60.3 | 60.4 |
| **09b-inspection-outer-membrane** | **1,440** | **41.7** | **34.5** | **34.6** | **35.2** |
| 09c-inspection-matrix | 19 | 60.3 | 60.2 | 60.1 | 60.1 |

- **Draw calls are identical before/after** for every view; the library does not split meshes or create per-mesh materials. Renderer counters at the end of the capture session (biofilm view): 13 draw calls, 20 programs (high) / 16 (reduced), 133 geometries, 14 textures.
- **60 fps cap** on every ordinary view; the only measured regression is the extreme 1,440-draw-call molecular `outer_membrane` inspection: **41.7 → 34.5 fps (−7.2 fps, −17 %)** at high tier, **35.2 fps** at reduced. Before the dim-clone optimisation it measured 26.2 fps; zeroing clearcoat/sheen on near-invisible dim clones recovered ~8–10 fps. Candidate GLBs (2.72 M molecular tris) measured 36.8–38.8 fps in that state.
- On the rebuilt-blend candidate: `09-inspection-capsid` 50.9–53.7 fps, `09c-inspection-matrix` 50.6–53.1 fps (both ~1,066 / 28 draw calls) because the artist's molecular GLB grew to 2.72 M triangles; all other views 60 fps.
- Memory: the material library creates no textures (only shader programs and material objects); `renderer.textures` is 14 in both the `high` and `reduced` captures (PMREM environment + render targets). Runtime material count is 49 (high, current GLBs) / 58 (candidate) / 49 (reduced) instead of 53 / 62 source instances.

## 6. Exact commands and results

```
# typecheck (final code)
$ bun run --bun typecheck
$ tsc --noEmit && tsc -p tsconfig.test.json --noEmit        # exit 0, no output

# unit tests (final code)
$ bun run --bun test
 ✓ tests/unit/public-api.test.ts (8 tests)
 ✓ tests/unit/scale.test.ts (20 tests)
 ✓ tests/unit/clock.test.ts (27 tests)
 ✓ tests/unit/store.test.ts (34 tests)
 ✓ tests/unit/lytic.test.ts (17 tests)
 ✓ tests/unit/kinematics.test.ts (87 tests)
 Test Files  6 passed (6)
      Tests  193 passed (193)       Duration 1.52s

# production build (final code)
$ bun run --bun build
 ✓ 34 modules transformed.
dist/index.html                         3.58 kB │ gzip:   1.20 kB
dist/static/index-BptL-noF.css        55.88 kB │ gzip:  10.92 kB
dist/static/index-DcvG1ieS.js         192.87 kB │ gzip:  57.04 kB
dist/static/three-vendor-YVVcnPhj.js  664.58 kB │ gzip: 169.59 kB
 ✓ built in 1.24s

# committed asset manifest (public/assets untouched)
$ node scripts/validate-manifest.mjs
ok airway       7311508 bytes     404468 tris     20 nodes  airway.glb
ok biofilm      3587504 bytes     184632 tris     11 nodes  biofilm.glb
ok molecular   16861996 bytes    2018056 tris    927 nodes  molecular.glb
ok pathway      8496932 bytes     348768 tris     35 nodes  pathway.glb
ok teaching      208056 bytes      18080 tris     55 nodes  teaching.glb
MANIFEST VALID (5 zones, 36465996 bytes)

# full desktop E2E against final build (preview on :4173)
$ $env:E2E_BASE_URL='http://localhost:4173'; bun run --bun test:e2e -- --project=desktop-chromium
 11 passed, 1 skipped (mobile-only test), 19.6s

# exporter tests (temp dirs only; see §1)
$ python scripts/blender_task.py export --zones biofilm --vertex-color MATERIAL --out-dir <temp> ...
$ python scripts/blender_task.py export --zones biofilm --vertex-color NAME --vertex-color-name Col --out-dir <temp> ...
$ python scripts/blender_task.py export --zones biofilm --vertex-color ACTIVE --out-dir <temp> ...
$ python scripts/blender_task.py export --out-dir <temp> --qa-out <temp>/qa.json --no-log
  [export] airway: ok=True 7311508 bytes ... mats=12 ext=[]
  [export] biofilm: ok=True 3333168 bytes ... mats=5 ext=[]
  [export] molecular: ok=True 16861996 bytes ... mats=24 ext=[] hidden=203 morph=6
  [export] pathway: ok=True 8496932 bytes ... mats=8 ext=[]
  [export] teaching: ok=True 208056 bytes ... mats=4 ext=[]
  PF_TASK_RESULT {"command": "export", "ok": true, "exitCode": 0, "seconds": 5.705}

# browser captures (examples)
$ node qa/visual_refinement/holdout/capture_web_materials.mjs --label after --base http://localhost:4173 --repeats 3 ...
$ node qa/visual_refinement/holdout/capture_web_materials.mjs --label after_vertex --base http://localhost:4180 --repeats 3 ...
$ node qa/visual_refinement/holdout/capture_web_materials.mjs --label reduced --base 'http://localhost:4173/?materials=reduced' --repeats 3 ...
$ node qa/visual_refinement/holdout/capture_web_materials.mjs --label candidate --base http://localhost:4182 --repeats 1 ...
```

Note: `validate-manifest.mjs` validated the committed (pre-refinement) GLBs, because the confirmed `project/phage_frontier.blend` export was kept in a temp directory (§1.5–1.6).

## 7. Known losses and limitations

1. **No textures, no UVs.** GLBs are exported with `export_texcoords=False`, `export_image_format="NONE"`, and the Blender materials are procedural. Procedural micro-bump, noise-driven roughness variation, subsurface scattering and thin-film effects cannot be represented without textures; they are approximated by per-material roughness/clearcoat/sheen/ior differences. Per-pixel roughness variation on LPS is not implemented.
2. **No real transmission.** Three.js `KHR_materials_transmission` would add a second full-scene pass per frame; hydrated gels use alpha blend + clearcoat/sheen instead (same portable representation the Blender export already chose). `transmission: false` is reported in diagnostics.
3. **`COLOR_0` tints are not yet in `public/assets/biofilm.glb`.** The committed asset is still the old export (white `COLOR_0`, tints hidden in `COLOR_1`). The updated exporter fixes this on the next `python scripts/blender_task.py export`; `after_vertex` proves the runtime path with a temp export. The old GLB still renders correctly (no regression) via its base colour.
4. **Worst-case inspection frame rate.** The 1,440-draw-call molecular `outer_membrane` inspection runs at ~34.5 fps instead of 41.7 fps at high tier (35.2 fps reduced). The cause is the additional clearcoat/sheen shading on highlighted meshes; dim clones are already stripped. Ordinary views are 60 fps.
5. **Candidate molecular geometry.** The rebuilt `project/phage_frontier.blend` (sha `89055031…`) exports 23 invalid LUZ19 meshes and the candidate capture shows speckled point-cloud capsid/envelope. Not caused by the material library; needs a Blender-side fix before the final export.
6. **Load timing variance.** Measurements were taken on the shared laptop while other Blender renders were running; cold samples ranged 1.3–2.7 s before/after. Warm samples are 0.3–0.6 s. The +5.7 kB gzip JS is the only material-library transfer cost.
- `M_OuterMembrane_LPS` is shared across molecular/teaching/pathway (pathway gets the `pathway-colony` variant via `pf_inspect`), so per-zone changes to that material's base colour would produce one runtime material per distinct source signature (cache key includes colour/opacity/emissive signature).
7. **Master prompt file missing.** `phage_frontier_visual_refinement_prompt.txt` in the user's Downloads folder was not found; acceptance criteria are taken from the task-5 brief and the lead's messages.

## 8. Changed paths

- `src/scene/materialLibrary.ts` — **new**: centralised spec table, context overrides, quality tier selection, `MaterialLibrary` class.
- `src/scene/ExhibitScene.ts` — constructs/applies/disposes the library before inspection indexing; raises `scene.environmentIntensity` 0.32 → 0.48; adds `getExtraInfo().materials` and `getExtraInfo().renderer`; density scaling keeps authored gel hierarchy.
- `src/scene/InspectionController.ts` — dim clones strip clearcoat/sheen and clamp envMapIntensity (highlight/restore unchanged).
- `scripts/blender_task.py` — `--vertex-color` / `--vertex-color-name` (default `ACTIVE`), vertex-tint detection, white baseColorFactor for tinted material, `vertexColorMeshes` stats, new `EXPORT_ALPHA` entries, notes.
- `qa/visual_refinement/web_material_audit.md` — this report.
- `qa/visual_refinement/holdout/capture_web_materials.mjs`, `qa/visual_refinement/holdout/audit_glb_materials.mjs` — QA harness/auditor.
- `qa/visual_refinement/web_materials/` — evidence: `before_head/`, `after/`, `after_vertex/`, `reduced/`, `candidate/` (screenshots + `report.json`), `exporter/` (GLB audits, exporter mode matrix, vertex tint summary, SwiftShader tier evidence, candidate/project export summaries), `summary.json`, `pixel_diff.json`.

No changes were made to `public/assets/`, `qa/export_manifest.json`, `blender/model_*.py`, `blender/materials.py`, `src/sim/**`, `src/ui/**`, `src/main.ts`, `src/styles.css`, `index.html`, `shared/**`, `tests/**`, `docs/**`, `README.md` or memory files.
