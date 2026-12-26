# THE PHAGE FRONTIER - Render and Visual QA Notes

> **Baseline pass note (2026-12-25):** This document records the first build and
> critique cycles. The later visual-refinement pass is documented in
> `qa/visual_refinement/baseline_audit.md`, `art_direction.md`,
> `critique_cycles.md`, `final_acceptance.md` and `docs/QA.md`; where numbers
> differ, the later manifest and QA report are authoritative.

Author: Blender technical artist (task-1). All timings were measured on the target laptop
(ASUS Vivobook 16, Qualcomm Snapdragon X X1-26-100, 8 cores, 16 GB RAM, Windows-on-ARM64) with
**Blender 5.3.1** (`C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`, hash `6dba84d904e6`).
Every render was made with **Cycles CPU + OpenImageDenoise** (the only valid path-traced option;
see `qa/hardware_benchmark.md`). Raw logs are in `qa/blender_logs/task_*.log`; machine-readable
data is in `qa/render_manifest.json`, `qa/scene_validation.json` and `qa/export_manifest.json`.

## 0. Current deliverables at a glance

| Item | Value |
|---|---|
| Editable project | `project/phage_frontier.blend` - **35,130,522 bytes**, sha256 `fd6480ee659e2364965ad19841e4ef367c5c05efda2a28a3115d2e4fea7de8f6` |
| Last known good copy | `qa/last_known_good/phage_frontier_last_good.blend` - identical sha256 `fd6480ee...` |
| Scene validation | `qa/scene_validation.json` - **ok: true, 52/52 checks passed, 0 warnings**, generated 2026-12-24T20:03:52Z (01:33 IST) |
| GLB export | `public/assets/{airway,biofilm,molecular,pathway,teaching}.glb` + `public/assets/manifest.json`; sourceSha256 `fd6480ee...`; `node scripts/validate-manifest.mjs` -> `MANIFEST VALID (5 zones, 36465996 bytes)` |
| Full export evidence | `qa/export_manifest.json` (node names, extras keys, defaultHiddenNodes, morph targets, bounds, materials) |
| Standard plates | `renders/standard/*.png` - 8 distinct camera views at 1280x720, 36 spp, OIDN, DOF, all rendered from final blend `fd6480ee...` |
| Hero plates | `renders/hero/airway_overview.png` (1449.5 s) and `renders/hero/phage_portrait.png` (387.1 s), 1920x1080, 64 spp, final blend `fd6480ee...` |
| Draft pass | `renders/draft/` was removed after supersession; draft timings are recorded below and in `qa/blender_logs/task_render_*.log` |
| Old blockout (before) | `renders/blockout/blockout_*.png` (kept untouched for comparison) |

**Final provenance note:** the earlier standard batch from build `228f2f80...` (01:11-01:22 IST)
was superseded. The lead re-rendered all eight standard plates and both hero plates from the
final blend `fd6480ee...`; every final entry in `qa/render_manifest.json` records that
`blendSha256`. The final measured table lives in `docs/QA.md` section 4 and
`qa/render_manifest.json`. The historical standard table in section 3 below records the
superseded 01:11-01:22 batch, kept as an audit trail of the earlier timing on this laptop.

## 1. Tooling: `scripts/blender_task.py`

One entry point with subcommands `validate`, `render`, `export`, `build`, `info`.

```
# Host Python (system python 3.12) - re-executes Blender and tees the log to qa/blender_logs/
python scripts/blender_task.py validate
python scripts/blender_task.py render --views all --profile standard
python scripts/blender_task.py render --views airway_overview,phage_portrait --profile hero
python scripts/blender_task.py export
python scripts/blender_task.py build

# Directly inside Blender (equivalent; add --python-exit-code 1)
"C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b project/phage_frontier.blend -noaudio ^
    --python-exit-code 1 -P scripts/blender_task.py -- render --views all --profile standard
```

Key options: `--blend PATH`, `--views all|key,key,...`, `--profile draft|standard|hero`,
`--out-dir`, `--tag`, `--width`, `--height`, `--samples`, `--manifest`, `--no-zone-isolation`,
`--zones`, `--qa-out`, `--out` (validate). `scripts/export_glbs.py` is a one-line alias for
`export`. Exit code is 0 only on success; unhandled Blender Python errors exit 1 via
`--python-exit-code 1` and `sys.exit(rc)`.

### Render session behaviour (never saved over the .blend)

* **Atomic output:** `blender/render_utils.py:render_safe_still()` renders to
  `<name>.tmp_render.png`, checks that the PNG is > 10 kB and that pixel std > 0.01 and
  0.005 < mean < 0.995, and only then `os.replace()`s the target. A failed render goes to
  `<name>.failed.png` and can never overwrite a good deliverable. `blender_task.py` adds a
  stricter gate for the manifest (`ok` requires std >= 0.015, 0.012 <= mean <= 0.985 and the file
  on disk) and records both `rendererOk` and `ok`.
* **Per-view controller state** (`VIEW_STATE` in `scripts/blender_task.py`), applied at frame 1
  after detaching the keyed `PF_ControllerAction` (otherwise the action resets `dock_u`/`lytic_u`
  to 0) and after `ctrl.update_tag()` + `view_layer.update()` (custom properties alone do not
  re-evaluate drivers in Blender 5.3):
  | View | PF_Controller state |
  |---|---|
  | `airway_overview` | defaults (`dock_u 0`, `cutaway_luz19 1`, `envelope_cutaway 1`) |
  | `biofilm_surface` | defaults |
  | `phage_portrait` | `dock_u 0.56`, `cutaway_luz19 0`, `envelope_cutaway 0` |
  | `receptor_docking` | `dock_u 0.52`, `cutaway_luz19 0`, `envelope_cutaway 0` |
  | `envelope_cross_section` | `dock_u 0.86` (cutaways on) |
  | `exploded_molecular` | `explode_luz19 1.0` |
  | `therapeutic_pathway` | defaults |
  | `teaching_lifecycle` | `lytic_mode 1`, `lytic_u 0.95` |
* **Per-view exposure** (`VIEW_EXPOSURE`): `exploded_molecular` +1.0 EV, `teaching_lifecycle`
  +0.35 EV; all other views 0 EV. Each manifest entry records `exposure` and `exposureBoostEv`.
* **Timeline marker cameras are detached** during renders (`_suppress_marker_cameras`).
  `rig_controls.create_timeline_markers()` binds `m.camera` at frames 1, 49, 97, 129, 177, 241;
  at frame 1 Blender renders the marker camera even when `scene.camera` was set to another camera.
* **Zone isolation** (`_apply_render_isolation`): each zone lives at its own world origin
  (airway 0, biofilm 600, molecular 2000, pathway 3400); only the active camera's zone is left
  visible (plus `PF_C_Lytic_Teaching_Cell` in the molecular zone). Inactive zones' geometry,
  lights, the airway volume haze and inactive cameras' 3D scale bars are hidden, and any
  `hide_render` driver on hidden objects is muted for that view (F-Curve `.mute`; `Driver` has no
  `.mute` in 5.3). This both saves time (airway draft 64 s -> 33 s; biofilm 49 s -> 21 s) and stops
  cross-zone lights (e.g. `Light_Teaching_*`) from contaminating other views.
* **Teaching view:** all non-teaching molecular objects are hidden (the generic lytic teaching cell
  is a separate conceptual host, matching the web viewer's lytic mode), the 20 nm molecular scale
  bar is hidden (meaningless and clipped for a schematic 2 µm teaching cell), and the teaching cell
  is shown via `lytic_mode = 1`.
* **What the manifest records per entry:** `id`, `cameraKey`, `camera`, `cameraLabel`, `zone`,
  `profile`, `engine`, `device`, `width`, `height`, `samples`, `controllerState`, `exposure`,
  `renderIsolation`, `output` (repo-relative), `outputPath` (absolute), `bytes`, `ok`,
  `rendererOk`, `seconds`, `peakMb`, `rssBeforeMb`, `pixelMean`, `pixelStd`, `command`,
  `blendSha256`, `finishedAt`. The manifest is rewritten atomically after every render so an
  interrupted batch keeps completed evidence. Entries are keyed by `profile:cameraKey` (plus
  `:tag` when `--tag` is used) and merged with earlier entries whose files still exist.
* **Peak MB** is the peak working set of the Blender process (`GetProcessMemoryInfo`,
  `PeakWorkingSetSize`), so it is monotonic across views in one batch.

## 2. Critique / refinement cycles

### Cycle 0 - the render pipeline itself (failure found and fixed)

First draft batch: `render --views all --profile draft` at 800x450 / 16 spp. All eight PNGs were
the same airway image (364,256 bytes, mean 0.4277, std 0.2329). The lead independently reproduced
it and diagnosed **camera-bound timeline markers overriding `scene.camera` at frame 1**.
Evidence: `qa/blender_logs/task_render_20261225_001810.log`; the batch was discarded.

Fix: detach every `timeline_marker.camera` for the duration of a render, restore afterwards
(`_suppress_marker_cameras` / `_restore_marker_cameras`).

### Cycle 1 - first honest draft of all 8 views (800x450, 16 spp)

After the marker fix, every view was re-rendered and inspected with the image tool.

| View | Seconds | Mean | Std | Verdict |
|---|---:|---:|---:|---|
| airway_overview | 64.4 | 0.4277 | 0.2327 | Legible cutaway but flat, brown, cilia invisible |
| biofilm_surface | 48.7 | 0.5433 | 0.2073 | Pale plastic "pearls", overexposed, glossy |
| phage_portrait | 15.5 | 0.3638 | 0.2775 | **No virion in frame** (hover pose z~24 vs camera target z~4.8) |
| receptor_docking | 17.4 | 0.2828 | 0.2526 | Phage small, pili dominate |
| envelope_cross_section | 26.5 | 0.4034 | 0.2422 | **No envelope layers visible**; cutaway wedge was behind frame |
| exploded_molecular | 9.3 | 0.1233 | 0.1588 | Too dark |
| therapeutic_pathway | 10.3 | 0.2515 | 0.2598 | Good: board, 5 tiles, plate, card, disclaimer |
| teaching_lifecycle | 13.6 | 0.1579 | 0.1759 | Wrong place: teaching cell unparented at world x=165 instead of molecular x=2165; at `lytic_u=0.65` lysis is 0 so the cell is a closed capsule |

### Cycle 2 - concrete fixes (materials, geometry, lights, view state)

Every change below was made in `blender/*.py` (or `shared/scene_spec.json` for cameras) and the
.blend was rebuilt with `python scripts/blender_task.py build` (11-21 s, ~0.5 GB peak).

* **Materials (`blender/materials.py`)**
  * Airway: `M_Epithelium_Wet` from `(0.60,0.33,0.27)` to deeper rose `(0.66,0.25,0.22)`,
    roughness 0.30, coat 0.75, micro scale 48, bump 0.28; cut edge `(0.55,0.18,0.16)`;
    submucosa/muscle warmed; cilia lightened to `(0.88,0.74,0.66)`; mucus `(0.80,0.72,0.52)`.
  * New `M_Airway_Biofilm_Plaque` `(0.15,0.25,0.20)` (dark olive-teal bacterial colony) used by
    `Airway_Biofilm_Colony_Mounds`, so the focus reads as bacteria against the warm mucus.
  * Biofilm: `M_Bacteria_Rod` to `(0.20,0.28,0.25)` with roughness 0.44, coat 0.22, stronger
    bump and roughness variation; `M_Biofilm_Matrix` roughness 0.42 (was 0.20), coat 0.10 (was
    0.35), transmission 0.78, roughness variation 0.20; `M_Flagellum` darkened to
    `(0.50,0.54,0.49)`.
  * Molecular: `M_OuterMembrane_LPS` micro scale 8, bump 0.38, roughness 0.30 for a finer wet
    LPS micro-relief; `M_TypeIV_Pilus` slightly warmer/darker `(0.78,0.73,0.63)`, roughness 0.40.
* **Geometry**
  * `blender/model_airway.py`: cilia denser (12 theta rows x 8 sub-theta instead of 9 x 6), longer
    and thicker, plus a dense fringe just inside both longitudinal cut rims; plaque enlarged
    (44 metaball towers, radius 0.60-0.78, spread to r=2.9) with a smaller EPS halo (1.05-1.25)
    and 640 true-scale 2 µm micro-rods (was 520).
  * `blender/model_bacteria.py`: biofilm rod tints deepened to olive/teal (`0.17*lum*warm,
    0.27*lum, 0.24*lum/warm`, luminance 0.70-1.22, warm 0.84-1.14); EPS metaball domes reduced
    from 9 to 8 per colony, radius 8.0-10.5 (was 12.0-15.5), spread 3.5-14.5 (was 5.0-19.0) so
    rods and channels show; flagella tube radius 0.075 (was 0.11).
  * `blender/model_bacteria.py` teaching cell: collection `hide_render = False` (it was True and
    prevented the teaching cell from ever rendering even with `lytic_mode = 1`); existing
    per-object drivers on `lytic_mode` now gate visibility; `pf_role =
    "generic_lytic_teaching_cell"`; 4 envelope patches rearranged to leave a ~60 deg window on
    the camera side (theta 260-321 deg, camera at theta ~296 deg) so the intracellular stage is
    visible; a `Teaching_Cell_Root` empty is parented under `ZoneRoot_molecular` and all 54
    `Teach_*` objects are parented to it (their `(165,95,-32.5)` coordinates are therefore
    molecular-local; world = +2000 x).
  * `blender/model_bacteria.py` molecular envelope: the removable cutaway wedge moved from
    `[-122.5, 237.5]` kept / `[-122.5,-37.5]` removed to **kept `[30, 305]`, removed `[-55, 30]`**,
    i.e. centred on the docking site (`theta ~ -7 deg`, top of the cell). The layered OM
    (0.7 units), periplasm, PG (0.4 units) and IM (0.7 units) and the ejected core channel are
    now in cross-section right under the docked LUZ19. Ribosomes are placed in the visible wedge
    sector (angle -50..25 deg).
  * `blender/model_luz19.py`: the distal fibre tip material (`M_LUZ19_Fibre_DistalTip`) was never
    assigned because the fixed 7.2-unit threshold matched no polygons; it now uses the 84th
    percentile of polygon-centre distance from the fibre base (the furthest ~16% of each fibre is
    the distal tip domain). This material now appears in `molecular.glb` (24 materials).
  * Biofilm / molecular object names and `pf_*` extras unchanged.
* **Lighting (`blender/lighting_cameras.py`)** - 17 lights total:
  * Airway: key 44,000 W (was 52,000) at 99-unit reference, size 20, colour `(1.0,0.93,0.86)`;
    fill 15,000 (was 24,000), size 26, cool `(0.70,0.84,1.0)`; rim 40,000, size 16; lumen bounce
    56,000 (was 90,000), size 9; haze density 0.0006 (was 0.0011).
  * Biofilm: key 56,000 (was 95,000), size 85, warm `(1.0,0.86,0.70)`; fill 17,000 (was 38,000),
    size 90; rim 36,000 (was 65,000), size 60; internal glow 9,000 (was 42,000).
  * Molecular: key 82,000 (was 88,000); rim 62,000 (was 72,000); warm bounce 20,000 (was 24,000);
    **new `Light_Molecular_HoverSoft`** 60,000 -> final 130,000 base (size 50) aimed at the hover
    / exploded region around z~22.
  * Teaching: `Light_Teaching_Key` and `Light_Teaching_Rim` moved to `(175,-35,185)` and
    `(30,210,150)` (local), i.e. above/behind `Cam_teaching_lifecycle`; the existing
    inverse-square energy scaling keeps illumination at the cell while the light objects leave
    the camera frustum.
  * `visible_camera = False` on every created light.
* **Cameras** (`shared/scene_spec.json`, baked into the .blend at build):
  * `airway_overview` changed from pos `(13.5,-27,13)`, target `(-1,0.5,-2.5)`, lens 36 mm to
    **pos `(14.0,-21.0,8.0)`, target `(-3.0,1.0,-5.0)`, lens 32.0 mm**. Tested three variants
    at 800x450 / 16 spp:
    A current `(13.5,-27,13)->(-1,0.5,-2.5)` 36 mm 59.9 s mean 0.3746/std 0.2138;
    B grazing `(20,-16,5)->(-8,3,-4)` 32 mm 56.1 s mean 0.3385/std 0.2222 (too much dark void);
    C closer `(14,-21,8)->(-3,1,-5)` 32 mm 64.9 s mean 0.3760/std 0.2316. **C chosen**: biofilm
    plaque becomes a clear focal point, the layered cut wall edge frames the lower left, less
    empty void, cilia fringe at the wall boundary.
  * All other 7 camera definitions unchanged.
* **View states** (`VIEW_STATE`): `phage_portrait` now `dock_u 0.56, cutaway_luz19 0,
  envelope_cutaway 0` (virion at local z~4.95 instead of hover z~24.25; full intact capsid and
  intact outer membrane); `receptor_docking` `dock_u 0.52, cutaway_luz19 0, envelope_cutaway 0`;
  `envelope_cross_section` `dock_u 0.86`; `exploded_molecular` `explode_luz19 1.0`;
  `teaching_lifecycle` `lytic_mode 1, lytic_u 0.95` (0.65 was tested: lysis is still 0 below
  0.84, so the cell was closed with no visible progeny; at 0.95 the patches separate, synthesis
  units and progeny are visible).

Re-render results after cycle 2 (800x450 draft, and 1280x720 / 16 spp spot checks):
airway 39.1 s mean 0.3748/std 0.2139; biofilm 20.2 s mean 0.2833/std 0.1611;
phage_portrait 30.8 s mean 0.4558/std 0.3009; receptor_docking 12.4 s mean 0.3184/std 0.2805;
envelope_cross_section 15.6 s mean 0.3417/std 0.2743; exploded_molecular 15.6 s mean 0.1911/std
0.1889 (exposure +1.0 EV); therapeutic_pathway 10.3 s mean 0.2515/std 0.2598; teaching_lifecycle
12.9 s mean 0.1647/std 0.1715 (exposure +0.35 EV). All eight images were visually distinct and
inspected with the image tool.

### Cycle 3 - standard 1280x720 plates and teaching streak

The 8 standard plates were rendered in one batch (01:11:26-01:22:25 IST) and inspected with the
image tool. All eight were distinct, in frame and legible. One defect remained: a thin cream
streak at the extreme left edge of `teaching_lifecycle` (about 10 px at 640x360, 20 px at
1280x720). Investigation (only render-session diagnostics, no scene edits):
* hiding `Light_Teaching_Key` removed the streak (but also changed lighting), moving the light
  out of frame did not remove it;
* hiding all meshes did NOT remove it at first because `Teach_*` objects have `hide_render`
  drivers that re-show them; when all `hide_render` drivers were cleared, hiding all meshes
  removed it;
* printing visible objects showed the only non-teaching object still visible during render was
  `TypeIV_Pili_Full`: its `hide_render` driver (`r > 0.5`, the resistance toggle) re-showed it
  after zone isolation. It is a cream/ivory tube, and its distal end crossed the left frame edge.
* **Fix (script only, no rebuild):** in `_apply_render_isolation`, for every object hidden by
  zone isolation, mute its `hide_render` / `hide_viewport` F-Curves for that view and restore
  them before the next view (`fc.mute = True`; note `Driver` has no `.mute` attribute in 5.3).
  Verified: `render --views teaching_lifecycle --profile draft --tag fix4` -> ok True, 7.8 s,
  mean 0.1637, std 0.1743, left-edge bright pixels 0 (was 86), no streak in the image. The
  final blend's teaching-light move remains in the .blend for offline Blender renders.

### Cycle 4 - export validation (not a render cycle)

Per-zone GLB export was implemented and run repeatedly. Bugs found and fixed during the work:
* `export_loglevel` (not `export_log_level`) is the 5.3.1 keyword;
* `render_utils` import inside `cmd_export` required `sys.path` to include `blender/`;
* curve conversion replaced objects while the per-zone object lists still held dead references
  (`ReferenceError: StructRNA of type Object has been removed`) - fixed by storing names first;
* camera-parented 3D scale-bar meshes leaked into `airway.glb` (4 extra nodes) - now excluded
  (`pf_scale_bar` or parent type CAMERA);
* clearcoat extension was emitted for every material because `Coat Roughness` differed from the
  exporter's 0.03 default - now set to 0.03 with weight 0, so `extensionsUsed = []`;
* hidden companion roots were skipped by the exporter because they were hidden; all selected
  objects are now un-hidden in the export session (never saved) and marked
  `pf_default_hidden = true` instead.

## 3. Historical first standard batch (superseded, 1280x720, 36 spp, adaptive 0.05, OIDN, DOF on)

This first batch, rendered from `python scripts/blender_task.py render --views all --profile standard`
starting 2026-12-25 01:11:26 IST (host elapsed 658.7 s), used source blend `228f2f80...`.
It is kept as an audit trail only; the final plates were re-rendered from `fd6480ee...` and
their measured timings are in `docs/QA.md` section 4 and `qa/render_manifest.json`.

| Camera | View state | Seconds | Peak MB | Pixel mean | Pixel std | Bytes | Output |
|---|---|---:|---:|---:|---:|---:|---|
| airway_overview | defaults | 188.595 | 1371.5 | 0.3794 | 0.2313 | 869,074 | `renders/standard/airway_overview.png` |
| biofilm_surface | defaults | 100.020 | 1408.2 | 0.2754 | 0.1530 | 1,015,677 | `renders/standard/biofilm_surface.png` |
| phage_portrait | dock 0.56, cutaway 0, envelope 0 | 76.065 | 1507.5 | 0.4548 | 0.3015 | 884,235 | `renders/standard/phage_portrait.png` |
| receptor_docking | dock 0.52, cutaway 0, envelope 0 | 44.298 | 1508.8 | 0.3440 | 0.3073 | 805,745 | `renders/standard/receptor_docking.png` |
| envelope_cross_section | dock 0.86 | 101.252 | 1508.8 | 0.3683 | 0.3000 | 943,990 | `renders/standard/envelope_cross_section.png` |
| exploded_molecular | explode 1.0, EV +1.0 | 31.654 | 1508.8 | 0.1900 | 0.1881 | 865,319 | `renders/standard/exploded_molecular.png` |
| therapeutic_pathway | defaults | 48.640 | 1508.8 | 0.2501 | 0.2599 | 779,147 | `renders/standard/therapeutic_pathway.png` |
| teaching_lifecycle | lytic_mode 1, lytic_u 0.95, EV +0.35 | 58.744 | 1508.8 | 0.1647 | 0.1717 | 822,510 | `renders/standard/teaching_lifecycle.png` |

Peak process RSS for the whole batch: 1508.8 MB.

## 4. Draft / test render log (all measured)

All draft renders use `--profile draft` = 800x450, Cycles CPU, 16 spp, adaptive 0.08, OIDN on,
DOF off (unless `--width/--height` given).

| When (IST) | Batch | View | Seconds | Mean | Std | Verdict / use |
|---|---|---|---:|---:|---:|---|
| 00:18 | cycle 0 | all 8 | 42.4-75.2 | 0.4277 | 0.2329 | identical airway image - discarded |
| 00:28 | cycle 1 | airway_overview | 64.4 | 0.4277 | 0.2327 | flat/brown baseline |
| 00:28 | cycle 1 | phage_portrait | 15.5 | 0.3638 | 0.2775 | no virion (hover pose) |
| 00:30 | cycle 1 | biofilm_surface | 48.7 | 0.5433 | 0.2073 | pale plastic pearls |
| 00:30 | cycle 1 | receptor_docking | 17.4 | 0.2828 | 0.2526 | phage small |
| 00:30 | cycle 1 | envelope_cross_section | 26.5 | 0.4034 | 0.2422 | no layers visible |
| 00:30 | cycle 1 | exploded_molecular | 9.3 | 0.1233 | 0.1588 | too dark |
| 00:30 | cycle 1 | therapeutic_pathway | 10.3 | 0.2515 | 0.2598 | good baseline |
| 00:30 | cycle 1 | teaching_lifecycle | 13.6 | 0.1579 | 0.1759 | wrong location / closed cell |
| 00:43 | cycle 2 | airway_overview | 32.9 | 0.3774 | 0.2150 | rose tissue + plaque |
| 00:43 | cycle 2 | biofilm_surface | 21.1 | 0.3177 | 0.1548 | deeper olive rods |
| 00:43 | cycle 2 | phage_portrait | 15.5 | 0.4237 | 0.2801 | virion in frame, intact capsid |
| 00:43 | cycle 2 | receptor_docking | 12.4 | 0.3184 | 0.2805 | better framing |
| 00:43 | cycle 2 | envelope_cross_section | 15.6 | 0.3417 | 0.2743 | cutaway envelope + core channel now visible |
| 00:43 | cycle 2 | exploded_molecular | 5.4 | 0.1173 | 0.1587 | still dark |
| 00:43 | cycle 2 | teaching_lifecycle | 7.3 | 0.1391 | 0.1600 | cell visible, low light |
| 00:51 | cycle 2 | airway_overview | 39.1 | 0.3748 | 0.2139 | final plaque/plaque material |
| 00:51 | cycle 2 | biofilm_surface | 20.2 | 0.2833 | 0.1611 | smaller EPS domes |
| 00:51 | cycle 2 | phage_portrait | 30.8 | 0.4558 | 0.3009 | brighter |
| 00:51 | cycle 2 | exploded_molecular | 13.9 | 0.1232 | 0.1757 | brighter light test |
| 00:56 | cycle 2 720p | airway_overview | 161.3 | 0.3748 | 0.2142 | 1280x720 / 16 spp check |
| 00:56 | cycle 2 720p | biofilm_surface | 91.5 | 0.2754 | 0.1532 | 1280x720 / 16 spp check |
| 01:08 | cycle 3 | exploded_molecular | 15.6 | 0.1911 | 0.1889 | EV +1.0 - readable |
| 01:08 | cycle 3 | teaching_lifecycle | 12.9 | 0.1647 | 0.1715 | EV +0.35 - readable |
| 01:29 | cycle 3 | teaching_lifecycle (`lightfix`) | 10.9 | 0.1647 | 0.1715 | streak still present |
| 01:34 | cycle 3 | teaching_lifecycle (`lightfix2`) | 8.5 | 0.1639 | 0.1745 | streak still present |
| 01:40 | cycle 4 | teaching_lifecycle (`fix3`) | 8.0 | 0.1639 | 0.1745 | streak still present (wrong mute attr) |
| 01:41 | cycle 4 | teaching_lifecycle (`fix4`) | 7.8 | 0.1637 | 0.1743 | **streak gone** (0 bright left-edge px) |

Render-cost diagnostics at 480x270 / 8 spp / 16 s airway: baseline 12.0 s; no haze 8.3 s (-31%);
low bounces 11.3 s; no cilia 10.9 s; no denoise 11.5 s; no adaptive 11.2 s. The haze volume is
the biggest single cost; the density was reduced from 0.0011 to 0.0006 rather than removing it.

Build timings: 11.2-20.7 s per rebuild, 467-501 MB peak, final save 35,130,522 bytes.
Export timings: 4.5-8.0 s, 613-632 MB peak, 36,465,996 bytes total across 5 GLBs.

## 5. What improved (before -> after, with evidence)

* **airway_overview:** blockout render was near-black (mean 0.133, std 0.0315). Cycle 1 was a
  flat brown-pink wall (mean 0.4277). Final standard: deeper rose wet epithelium, visible
  layered cut wall edge (epithelium / submucosa / smooth muscle bands), translucent mucus band
  with specular highlights, a clearly darker olive-teal localised biofilm plaque on the mucus,
  and the 0.5 mm physical scale bar. Mean 0.3794, std 0.2313 (1280x720, 36 spp).
* **biofilm_surface:** cycle 1 mean 0.5433 (blown, pale pearls) -> 0.2754 with deeper
  olive/teal rods, smaller and rougher EPS domes, darker flagella, warm key. Still stylised
  capsules, but reads as wet microbial communities on a gel substratum rather than beads.
* **phage_portrait:** cycle 1 showed no virion at all -> now shows the teal icosahedral capsid
  with cream gp48/gp47 decoration knobs, short tail/portal/adaptor core, six cream fibres, the
  intact outer membrane, porins, pili and the 20 nm scale bar (mean 0.4548, std 0.3015).
* **receptor_docking:** intact virion above the membrane with fibres spread toward pili and
  secretin pore rings; dock 0.52 (`s_bind = 1.0`, `s_channel = 0.88`, `s_genome = 0.0`).
* **envelope_cross_section:** cycle 1 showed no envelope layers. After moving the cut wedge over
  the docking site, the standard plate shows the cut-away capsid with yellow DNA coil, the core
  proteins, the ejected core-channel assembly extending through the cut envelope (visible green
  layered OM/PG/IM rims), ribosomes in the exposed cytoplasm, and the yellow DNA delivery strand
  (mean 0.3683, std 0.3000).
* **exploded_molecular:** cycle 1 mean 0.1233 (nearly black) -> 0.1900 with +1.0 EV and the
  hover soft light; capsid halves, DNA coil, portal/adaptor/core/tail stack, fibres, pili and
  envelope edge are readable.
* **therapeutic_pathway:** unchanged and legible: header "SPECIALIST BACTERIOPHAGE THERAPY
  PATHWAY", "LUZ19 = structural model only | Clinical study phages shown separately", five
  numbered step tiles, conceptual susceptibility plate, "STRUCTURAL MODEL / CLINICAL EVIDENCE"
  card, footer "Specialist-led pathway. Not self-service therapy selection. No doses or
  protocols shown."
* **teaching_lifecycle:** cycle 1 was the wrong cell (unparented). Now the separate teaching
  capsule is centred in the molecular frame, with envelope patches split open, golden synthesis
  units inside, progeny virions escaping and attached phages around it (mean 0.1647, std 0.1717
  at 1280x720).

## 6. Known defects and honest limitations

1. **Hero 1920x1080 plates were rendered by the lead after this artist task:** `airway_overview`
   1449.5 s and `phage_portrait` 387.1 s, both from final blend `fd6480ee...`.
2. **All standard plates on disk were re-rendered from final blend `fd6480ee...` by the lead**
   after the initial standard batch; the teaching streak is fixed and the timings are in
   `docs/QA.md` and `qa/render_manifest.json`.
3. **Cilia are deliberately exaggerated for legibility.** A real cilium is ~0.25 µm wide and
   5-10 µm long, which is sub-pixel at a 2 mm lumen overview and points almost straight at the
   camera (foreshortened to dots). Rendered cilia are 2.8 µm wide x 14 µm long; even so they read
   mainly as a fine fringe at the wall boundary in the 1280x720 plates, not as individual hairs.
   The airway epithelium reads mostly through wet specular highlights, colour and the layered cut
   edge.
4. **Biofilm cells are stylised capsules, not molecular-detail rods.** Roughness/bump are
   procedural; vertex tints are subtle at 1280x720. EPS domes are still rounded metaball blobs -
   no true mesh channels were carved; channels exist as gaps between domes/colonies.
5. **DOF is off in draft profile and on in standard/hero** (from `QUALITY_PROFILES`). Exposure
   boosts (+1.0 EV exploded, +0.35 EV teaching) are render-script settings and are recorded in
   each manifest entry; the saved .blend's scene exposure is 0.0.
6. **Haze volume is faint.** `Airway_Lumen_Atmospheric_Haze` density is 0.0006 (from 0.0011) to
   keep contrast and save render time; it is excluded from GLB export (not glTF-representable).
7. **glTF material reduction.** glTF cannot carry procedural Blender shaders: no SSS, coat,
   micro-bump, transmission. Exported materials are flattened Principled baseColor/roughness
   (`pf_base_color`/`pf_roughness`), emission kept on `M_DNA_Genome` (0.12), and
   transmission-only gels get alpha blends (M_Mucus_Gel 0.55, M_Aerosol_Droplet 0.40,
   M_Biofilm_Matrix 0.42, M_Biofilm_Matrix_Concept 0.78, M_Periplasmic_Space 0.72,
   M_Plaque_Clear_Zone 0.80). Vertex colour tints on biofilm rods are not exported as COLOR_0.
8. **The .blend opens at `dock_u = 0` (hover)**; all molecular render states are applied by the
   render command, not saved into the .blend.
9. **Pathway tile text is small** at 1280x720 (it is a 3D display board); the header, subtitle,
   card and footer are legible, the five tile labels are ~8-10 px tall and best read in the web
   UI text or at hero resolution.
10. **Render timings vary** with concurrent load from other agents on the same laptop
    (airway draft measured 32.9-64.4 s across runs).
11. **BlenderMCP addon** prints "BlenderMCP addon registered/unregistered" in every log; it comes
    from the user's Blender environment, not from this project.

## 7. Files written by this task

* `scripts/blender_task.py` - validate / render / export / build / info runner (host + Blender modes)
* `scripts/export_glbs.py` - alias for `blender_task.py export`
* `blender/materials.py`, `blender/model_airway.py`, `blender/model_bacteria.py`,
  `blender/model_luz19.py`, `blender/lighting_cameras.py` - look/geometry/lighting fixes
* `shared/scene_spec.json` - `airway_overview` camera values only
* `project/phage_frontier.blend` - rebuilt editable project; `qa/last_known_good/phage_frontier_last_good.blend` identical copy
* `public/assets/{airway,biofilm,molecular,pathway,teaching}.glb`, `public/assets/manifest.json`
* `qa/scene_validation.json`, `qa/render_manifest.json`, `qa/export_manifest.json`, `qa/render_notes.md`
* `qa/blender_logs/task_*.log` - raw command logs for every build/validate/export/render run
* `renders/standard/*.png` - 8 standard plates (see section 3)

## 8. Reproduce

```powershell
# from the repo root; use the installed Blender 5.3.1
python scripts/blender_task.py build                       # rebuilds project/phage_frontier.blend + last_known_good
python scripts/blender_task.py validate                    # 52/52 checks -> qa/scene_validation.json (exit 0)
python scripts/blender_task.py render --views all --profile standard   # 8 plates -> renders/standard + qa/render_manifest.json
python scripts/blender_task.py render --views airway_overview,phage_portrait,receptor_docking --profile hero  # 1920x1080
python scripts/blender_task.py export                      # GLBs + public/assets/manifest.json + qa/export_manifest.json
node scripts/validate-manifest.mjs                         # MANIFEST VALID (5 zones, 36465996 bytes)
```

Final validation result (`qa/scene_validation.json`, 2026-12-24T20:03:52Z):
`ok: true`, 52 checks passed, 0 failed, 0 warnings; blend sha256
`fd6480ee659e2364965ad19841e4ef367c5c05efda2a28a3115d2e4fea7de8f6`.

Final export result (`qa/export_manifest.json`, 2026-12-24T20:04:00Z):
airway 7,311,508 B / 20 nodes / 19 meshes / 404,468 tris / 12 materials;
biofilm 3,587,504 B / 11 nodes / 10 meshes / 184,632 tris / 5 materials;
molecular 16,861,996 B / 927 nodes / 57 meshes / 2,018,056 tris / 24 materials / 6 morph meshes /
203 default-hidden;
pathway 8,496,932 B / 35 nodes / 34 meshes / 348,768 tris / 8 materials;
teaching 208,056 B / 55 nodes / 7 meshes / 18,080 tris / 4 materials;
total 36,465,996 B; `extensionsUsed: []` for every zone.


## Post-merge closeout renders (2026-12-26, main)

- Canonical `.blend`: `project/phage_frontier.blend`, 53,124,583 bytes, SHA-256 `f05ba4b4d767120af41a266936ec64078cc7c87c7f1fbffb0ca74cbc35e36bc0`.
- GLB export: 5/5 zones, 49,976,608 bytes, 4,389,484 triangles; molecular GLB 17,271,500 B / 2,740,684 tris; `MANIFEST VALID (5 zones, 49,976,608 bytes)`.
- Blender validation: `qa/scene_validation.json` 52/52 checks passed (`ok: true`) with 20 lights (17 base + 3 `explode_luz19`-gated exploded lights whose energy drivers are verified at `explode=0` and `explode=1`).
- All 16 plates (8 hero 1920x1080 64 spp, 8 standard 1280x720 36 spp, Cycles CPU + OIDN) carry `blendSha256 = f05ba4b4...` and `ok: true` in `qa/render_manifest.json`. Sum of final hero per-view times: 951.4 s; standard: 347.5 s.
- Airway mucosa close-up (`renders/closeups/airway_mucosa.png`) re-rendered from the same blend: 127.153 s, peak 1764.2 MB, pixel mean 0.359, std 0.178.
- Render-session lessons recorded: (1) `_merge_render_manifest` previously checked `outputPath` first, so once `privacy_scan.py` replaced `outputPath` with `<REPO>` placeholders a subsequent partial render dropped all previously sanitised entries; it now prefers repo-relative `output` (verified by merge test keeping all 16 entries). (2) Never run Playwright or full-repo byte scans concurrently with Cycles CPU renders on this 8-core laptop; contended views were re-rendered on an idle machine. (3) PNG metadata stripped with `scripts/strip_png_metadata.py` (pixel-identical), `bytes` reconciled from disk and `capture-report.json` SHA-256 recomputed; second strip pass reported `stripped: 0` (idempotent).
