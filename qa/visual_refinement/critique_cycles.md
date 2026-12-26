# Visual Critique and Refinement Cycles - THE PHAGE FRONTIER

All renders below were produced with **Blender 5.3.1** native ARM64
(`6dba84d904e6`) on the target ASUS Vivobook 16, Cycles CPU +
OpenImageDenoise. Profiles: draft 800x450 / 16 spp / no DOF; standard
1280x720 / 36 spp / DOF on; hero 1920x1080 / 64 spp / DOF on.

Baseline backup: sibling `visual_refinement_baseline_backup_20261225`
directory outside the repository. Baseline before images copied into
`renders/before/` for direct comparison.

Final canonical `.blend`: `project/phage_frontier.blend`, 53,079,050 bytes,
SHA-256 `57ae597cdae7a05d7d79311176b8cad9e45e4ff0525902c16f60f1670a70de43`
(built 2026-12-25 22:15 IST). Every one of the 16 entries in
`qa/render_manifest.json` records this `blendSha256`, `ok: true` and the byte
size of the PNG on disk. The final hero and standard plates were rendered from
this build in a single clean pass; earlier intermediate builds mentioned in
Cycles 1-4 were superseded.

## Baseline -> final image map

| View | Baseline (before) | Refined standard | Refined hero (1920x1080) |
|---|---|---|---|
| Airway overview | `renders/before/standard_airway_overview.png`; `renders/before/hero_airway_overview.png` | `renders/standard/airway_overview.png` | `renders/hero/airway_overview.png` |
| Biofilm surface | `renders/before/standard_biofilm_surface.png` | `renders/standard/biofilm_surface.png` | `renders/hero/biofilm_surface.png` |
| Phage portrait | `renders/before/standard_phage_portrait.png`; `renders/before/hero_phage_portrait.png` | `renders/standard/phage_portrait.png` | `renders/hero/phage_portrait.png` |
| Receptor docking | `renders/before/standard_receptor_docking.png` | `renders/standard/receptor_docking.png` | `renders/hero/receptor_docking.png` |
| Envelope cross-section | `renders/before/standard_envelope_cross_section.png` | `renders/standard/envelope_cross_section.png` | `renders/hero/envelope_cross_section.png` |
| Exploded molecular | `renders/before/standard_exploded_molecular.png` | `renders/standard/exploded_molecular.png` | `renders/hero/exploded_molecular.png` |
| Therapeutic pathway | `renders/before/standard_therapeutic_pathway.png` | `renders/standard/therapeutic_pathway.png` | `renders/hero/therapeutic_pathway.png` |
| Teaching lifecycle | `renders/before/standard_teaching_lifecycle.png` | `renders/standard/teaching_lifecycle.png` | `renders/hero/teaching_lifecycle.png` |

## Cycle 1 - LUZ19 surface representation (coherent heavy-atom surface)

**Date:** 2026-12-25.
**Baseline images:** `renders/before/hero_phage_portrait.png`,
`renders/before/standard_phage_portrait.png`,
`renders/before/standard_envelope_cross_section.png`,
`renders/before/standard_exploded_molecular.png`.
**Settings:** hero 1920x1080 / 64 spp; draft 800x450 / 16 spp; Cycles CPU + OIDN.

**Observed defects:**

- The 28 prototypes were built as C-alpha-only metaballs with an element
  radius of 0.39 Blender units. The resulting surface inflated the MCP
  prototype to 1.161 x 1.208 x 1.687 units while the deposited C-alpha extent
  is 0.593 x 1.123 x 0.646 units, producing the pebble/cluster look.
- The capsid read as hundreds of rounded beads and the internal core was
  obscured by the inflated shell.

**Change made:**

- `references/structure/extract_heavy_atoms.py` matches every prototype to its
  deposited chain by Kabsch alignment and writes all non-hydrogen atoms with
  element identities to `blender/data/luz19_heavy_atoms.json`.
- Result: 28/28 prototypes matched; 52,334 heavy atoms; maximum C-alpha fit
  RMSD 0.00005 A. Hydrogen atoms are omitted (some source entries have none).
- `blender/model_luz19.py` builds each prototype from those heavy atoms with
  element-aware radii (`C 0.0322`, `N 0.0304`, `O 0.0294`, `S/P 0.0331`
  units; effective C radius about 1.85 A after the threshold-0.6 metaball
  response), resolution 0.022, 4 smoothing iterations and per-group target
  triangle budgets. The final mesh is passed through `Mesh.validate()` and
  `update(calc_edges=True)` so the glTF exporter receives valid topology.
- The validated instance transforms, 780 capsid copy count and group
  collections are unchanged. The six fibres are distinct morph-target meshes
  with a slender radius profile.

**Result:**

- The MCP prototype is now 1,586 vertices / 3,170 triangles with extent
  0.668 x 0.731 x 1.169 units, matching the deposited heavy-atom envelope
  rather than an inflated metaball. The full virion estimate is 1,880,160
  triangles.
- Final images: `renders/hero/phage_portrait.png`,
  `renders/standard/phage_portrait.png`,
  `renders/hero/envelope_cross_section.png`,
  `docs/screenshots/03-phage-portrait.png`. The capsid is a coherent,
  detailed, solid surface; the cutaway exposes DNA and core; all six fibres
  remain visible and slender.
- Final render times from `qa/render_manifest.json` (final blend `57ae597c`):
  standard `phage_portrait` 23.4 s, `receptor_docking` 19.2 s,
  `envelope_cross_section` 29.3 s; hero `phage_portrait` 99.8 s,
  `receptor_docking` 67.9 s, `envelope_cross_section` 102.3 s.

**Remaining issue:** The surface is still a smoothed, decimated heavy-atom
visual surface rather than a rolling-probe/Msms atomic surface; at extreme
close-up it has a rough crystalline texture. There is no ribbon representation.
The fibres remain conceptual curves (not resolved atomic fibre coordinates), as
stated in the provenance.

**Reviewers:** lead (visual inspection and measurements), independent
`visual-qa` review in `independent_qa_review.md`.

## Cycle 2 - Bacterium and biofilm architecture

**Date:** 2026-12-25.
**Baseline images:** `renders/before/standard_biofilm_surface.png`,
`docs/screenshots/02-biofilm-surface.png` (pre-refinement).
**Refined images:** `renders/standard/biofilm_surface.png`,
`renders/hero/biofilm_surface.png`, `docs/screenshots/02-biofilm-surface.png`.

**Observed defects:** 120 smooth rod capsules; 40 spherical metaball EPS domes;
no open channels; thin filaments were all the same pale line class and could
not be told apart as flagella vs type IV pili; the material read as glossy
plastic pearls.

**Change made (biofilm-airway):**

- 252 instanced rods across five microcolonies, with local alignment domains,
  varied orientation, per-cell length 0.80-1.10x and width 0.90-1.07x around
  the documented 20 x 6.5 unit (2 um x 0.65 um) representative rod.
- All metaball EPS domes were removed. `Biofilm_EPS_Matrix_Domes` now carries
  smooth polar gel skirts, per-colony collars/sockets, torn veils, flattened
  pooled gel caps and four slime-bridge sheets. `Biofilm_EPS_Strands` carries
  tapered hydrated bridges, intra-colony ropes and fine fibrils.
- Dedicated hydrated substratum material, rod outer-membrane bump (scale 20,
  strength 0.85, distance 0.35) and strong per-rod olive/teal vertex tints.
- 10 warm-buff helical flagella (38-52 units long, 0.11-0.19 units diameter)
  and fine cool ice-blue type IV pili (0.052 -> 0.022 radius, 5-12.5 units).
  `Biofilm_Flagella` and `Biofilm_TypeIV_Pili` remain separate objects.

**Result:**

- `biofilm.glb` grew from 184,632 to 532,272 triangles
  (3,587,504 -> 10,702,952 bytes) and now carries one `COLOR_0` attribute on
  each of the five rod-colony meshes with 24 distinct tints per colony.
- Final render: `renders/hero/biofilm_surface.png` (187.3 s, 1920x1080, 64 spp)
  and `renders/standard/biofilm_surface.png` (45.5 s, 1280x720, 36 spp); the
  final manifest is authoritative. The image shows clustered microcolonies, a
  translucent sheet/socket network, visible interstitial spaces, distinct
  warm/buff flagella and fine cool pili.
  The web capture `docs/screenshots/02-biofilm-surface.png` shows the per-rod
  tint variation and translucent EPS.

**Remaining issue:** Individual rods still have smooth hemispherical ends at
extreme close-up; some EPS bridge highlights are silvery; the matrix is a
designed conceptual network, not a simulated diffusion model.

**Reviewers:** biofilm-airway, lead, independent `visual-qa`.

## Cycle 3 - Airway cutaway, mucus and localised plaque

**Date:** 2026-12-25.
**Baseline images:** `renders/before/hero_airway_overview.png`,
`renders/before/standard_airway_overview.png`.
**Refined images:** `renders/hero/airway_overview.png`,
`renders/standard/airway_overview.png`,
`renders/closeups/airway_mucosa.png`.

**Observed defects:** the lumen read as a broad flat cream-brown slab with a
small green plaque; cilia were nearly invisible; the tube ended near the
camera; the top-left was dominated by a dark void.

**Change made (biofilm-airway sub-agent, then rebuilt in the final lead/GLM
pass after the independent review rejected the intermediate close-up):**

- Extended the cutaway from x=-19 to x=-52 units (X_MIN..X_MAX = -52..19, a
  7.1 mm segment; lumen inner radius 10 units = 1.0 mm) so the tube recedes out
  of frame instead of ending in a dark hole. The 0.5 mm scale bar is unchanged
  and exact.
- Enlarged the localised plaque to 4.35 units radius (about 0.87 mm footprint,
  roughly 12% of the 7.1 mm cutaway). The final rebuild drops the earlier
  polygonal base sheet and bead-like ovals: the plaque now sits on a smooth
  polar-grid base that follows the curved wall, with elongated rod-shaped
  cells, nodule clusters and a smooth hydrated polar EPS collar, so the
  close-up reads as rod bacteria in gel rather than beads on a serrated sheet.
- Mucus blanket with thickness variation, five longitudinal mucin ridges, a
  plaque meniscus collar, viscoelastic strands, gel beads and thinned windows
  revealing the epithelium.
- Goblet-cell domes at representative 40 um diameter; three distinct cut wall
  layers (rose epithelium, ivory submucosa, deep crimson muscle) with dedicated
  cut-edge materials.
- Two-level cilia in the same eight `Cilia_Band_*` objects: a dense macro
  fringe explicitly labelled illustrative (`M_Cilia_Macro_Illustrative`, about
  1.8 um diameter x 11-13 um long) plus a fine near-true layer (`M_Cilia`,
  about 0.5 um x 6.8 um). `blender/model_airway.py` documents this scale
  honesty in its module docstring.
- `scripts/render_airway_closeup.py` renders the mucosa at 1280x720 / 36 spp
  with a temporary 60 mm camera 19.5 units from the plaque (f/8); it works on a
  temporary copy and never modifies the canonical `.blend`.

**Result:**

- `airway.glb` grew from 404,468 to 749,388 triangles and 7,311,508 to
  13,249,908 bytes (19 meshes, 16 materials).
- Final hero `renders/hero/airway_overview.png` (443.4 s) and standard
  `renders/standard/airway_overview.png` (100.6 s) show a layered cut wall, a
  larger localised green plaque with EPS strands, wavy hydrated mucus with
  ridges and a readable ciliated lining edge.
- The final mucosa close-up `renders/closeups/airway_mucosa.png` (1280x720,
  36 spp, 123.2 s) shows the plaque cells as elongated rods on a smooth gel
  base; the earlier stair-stepped sheet boundary is gone.

**Remaining issue:** the epithelium is still a relatively broad smooth rose
surface; the overview still has a dark background outside the cutaway at lower
left where the scale bar sits; at very close range the plaque base is a smooth
gel sheet rather than resolved single-cell detail; overview cilia are
explicitly illustrative, not true-scale.

**Reviewers:** biofilm-airway, lead, independent `visual-qa`.

## Cycle 4 - Camera craft and fibre/pili scale

**Date:** 2026-12-25.
**Baseline images:** `renders/before/hero_phage_portrait.png`,
`renders/before/standard_receptor_docking.png`,
`docs/screenshots/04-receptor-docking.png` (pre-refinement).
**Refined images:** `renders/hero/phage_portrait.png`,
`renders/hero/receptor_docking.png`,
`renders/standard/receptor_docking.png`,
`docs/screenshots/04-receptor-docking.png`.

**Observed defects:** the portrait used a 56 mm lens at about 40.8 units with
fibres 0.22-0.27 units in radius; the capsid occupied only a small part of the
frame, fibres read as foreground cables and some were clipped. Receptor docking
used 48 mm with 0.27-unit pili 34-44 units long, crossing the foreground and
obscuring the virion.

**Change made:**

- `shared/scene_spec.json` (final values): `phage_portrait` uses an 85 mm lens
  at `[-43, -62, 31]` targeting `[-69, -4.6, 5.0]`; `receptor_docking` uses a
  72 mm lens at `[-36, -74, 44]` targeting `[-68, -5, 9]`;
  `exploded_molecular` uses 54 mm at `[-40, -84, 44]` targeting `[-66, -4, 24]`
  with view exposure +1.45; `therapeutic_pathway` uses 54 mm at
  `[0, -150, 62]` targeting `[0, 2, 2]`.
- `blender/model_luz19.py`: fibre radii `[0.14, 0.12, 0.10, 0.19]` instead of
  `[0.22, 0.20, 0.17, 0.27]`.
- `blender/model_bacteria.py`: type IV pili radius 0.160 tapering to 0.118
  (3.1 nm to 2.4 nm diameter at 10 nm/unit), length 22-28 units (reduced set
  8-10), swept tangentially away from the dock contact; two pili at secretin
  pores 0 and 1 curve up to the approaching fibre tips at docking state
  `u = 0.52`, so the engagement is visible. Flagella remain a separate warm
  material.
- `src/scene/ExhibitScene.ts`: web-only camera framing nudges (portrait and
  exploded raised slightly, exploded pulled back 12%, receptor docking lowered
  0.15, pathway backing off to 42 mm-equivalent, mobile airway aimed 2.2 units
  lower to lift the plaque above the control sheet). Scientific placement and
  the Blender camera spec are unchanged.

**Result:**

- Final hero portrait shows the complete capsid, portal, short tail and all six
  slender fibres inside the frame; the capsid occupies roughly one third of the
  1080 px height (visual estimate from the plate).
- Final hero receptor-docking shows the virion, six fibres, type IV pili and
  outer membrane; the foreground cables of the baseline are gone and the two
  engaged pili meet the fibre tips.
- Hero timings from the final manifest: `phage_portrait` 99.8 s,
  `receptor_docking` 67.9 s, `exploded_molecular` 28.3 s,
  `therapeutic_pathway` 25.8 s. Standard: 23.4 s, 19.2 s, 9.5 s, 9.8 s.

**Remaining issue:** the docking plate still reads best as an overview rather
than a tight binding close-up, and the capsid surface is a textured molecular
surface rather than atomically resolved detail. The web portrait preset still
has the HTML inspection panel on the right side of the canvas (collapsible);
on a 390 px phone the bottom control sheet covers the lowest part of the
docking fibres.

**Reviewers:** lead, independent `visual-qa`.

## Cycle 5 - Web material fidelity

**Date:** 2026-12-25.
**Baseline captures:** `qa/visual_refinement/web_materials/before_head/`.
**Refined captures:** `qa/visual_refinement/web_materials/after_vertex/`,
`qa/visual_refinement/web_materials/reduced/`,
`docs/screenshots/01..15-*.png`.

**Observed defects:** the old exporter wrote white `COLOR_0` and put the real
biofilm `Col` tints in `COLOR_1`, which Three.js `GLTFLoader` ignores. Every
GLB material was a plain standard material; the browser lost the wet/matte,
protein/gel material hierarchy and looked flatter and paler than Blender.

**Change made (web-fidelity):**

- `scripts/blender_task.py`: `--vertex-color ACTIVE|MATERIAL|NAME|NONE`
  (default `ACTIVE`); detects the `Col`-driven material, sets its glTF base
  colour to white so `baseColorFactor * COLOR_0` is the true per-rod tint, and
  records `vertexTint`, `sourceBaseColor` and `vertexColorMeshes`. Added the
  six new gel alphas to `EXPORT_ALPHA`.
- New `src/scene/materialLibrary.ts`: 60 material specs plus three
  context-sensitive overrides; converts GLB materials to shared
  `MeshPhysicalMaterial` with per-family roughness, clearcoat, sheen, IOR,
  specular intensity, environment intensity, emissive and alpha. Applied
  before `InspectionController.indexGroup()`.
- `ExhibitScene` now uses the library and raises environment intensity from
  0.32 to 0.48. A `reduced` tier disables clearcoat/sheen and clamps
  environment intensity for software WebGL or low-memory/low-core devices.
- `InspectionController` dim clones strip clearcoat/sheen.

**Result:**

- The final biofilm GLB has five `COLOR_0` meshes with 24 distinct tints per
  colony; the final runtime has 58 material contexts on the rebuilt asset set,
  **0 unmapped** materials, and 5 vertex-coloured meshes.
- `web_materials/pixel_diff.json`: `before_head -> after` changed 30.2% of
  airway pixels, 31.0% of biofilm pixels, 24.9% of envelope pixels, 28.0% of
  pathway pixels and 20.6% of teaching pixels by more than 8/255.
  `after -> after_vertex` changed 7.32% of biofilm pixels, with other views
  essentially unchanged.
- Normal views remained at **60.0-60.4 fps**; the worst inspection view
  (outer membrane, 1,440 draw calls) went from **41.7 to 34.5 fps** in the
  high tier and **35.2 fps** in the reduced tier. Final build main JS is
  `index-BqASTk0S.js`, **193.48 kB** (gzip 57.22 kB), up from 168.22 kB
  (gzip 50.99 kB) at baseline.

**Remaining issue:** glTF 2.0 still cannot carry Blender procedural nodes,
micro-bump, SSS, coat or real transmission; the runtime uses physical material
approximations, not textures, and disables the expensive transmission pass.

**Reviewers:** web-fidelity, lead, independent `visual-qa`.

## Cycle 6 - Mesh validity fix after independent QA escalation

**Observed defect:** the first heavy-atom export logged 23 warnings
`Mesh <name> is not valid, and may be exported wrongly` and the browser
rendered the capsid as a sparse point cloud.

**Root cause:** decimating the metaball isosurface left duplicate triangles.
`Mesh.validate()` in the prototype builder now removes them before the mesh is
saved; the exporter no longer emits warnings for any LUZ19 mesh.

**Result:** final `molecular.glb` exports cleanly, and
`docs/screenshots/03-phage-portrait.png` shows a solid capsid. The full
`bun run --bun test:e2e` suite passes (22 passed, 2 skipped; 46.4 s on an idle
laptop after the final build, 4.0 min when run alongside Blender renders).

## Cycle 7 - Final pass after the independent review

**Date:** 2026-12-25 (evening IST).

**Observed defects:** the independent `visual-qa` review in
`independent_qa_review.md` returned **REJECT (5.6/10)** on an intermediate
build. Its blockers were: two "refined" standard plates pixel-identical to
baseline (pathway, teaching), a bead-on-serrated-sheet airway close-up, a tiny
non-engaging receptor-docking frame, web labels/chrome covering the specimen
and clipping fibres, mobile captures hiding the airway subject, and local
Windows paths still in tracked files and PNG metadata.

**Change made:**

- Blender rebuild `57ae597c`: plaque base rebuilt on a smooth polar grid with
  elongated rod cells and a smooth EPS collar (removes the sawtooth sheet);
  airway cutaway extended to 7.1 mm; therapeutic pathway relaid out with
  standing step cards, light tilted captions, a lower legend card and a footer
  on the plinth front (`blender/model_pathway.py`, mirrored in
  `src/scene/fallback.ts`); teaching cell enlarged (20 progeny virions, 28
  larger synthesis units); camera specs and docking kinematics finalised;
  reprojected mesh validation (`Mesh.validate()`) so every heavy-atom surface
  exports cleanly.
- Web: `src/scene/materialLibrary.ts` (60 specs + 3 context overrides,
  `reduced` tier), `showLabels` default **off**, mobile controls start
  collapsed and the long disclaimer moves into the Clinical evidence drawer,
  web-only framing nudges for portrait / exploded / receptor docking /
  pathway / mobile airway, and authored-opacity preservation for the gel
  hierarchy. Bootstrap JS is `index-BqASTk0S.js` 193.48 kB / 57.22 kB gzip.
- Final clean re-render of all 16 plates from `57ae597c` (hero 1,001.0 s total;
  standard 252.9 s total) plus the mucosa close-up, 15 fresh browser captures,
  a new 20-frame film, a regenerated 1280x640 social preview and new export
  manifests (`49,976,428` bytes / `4,390,612` triangles across 5 GLBs).
- Science: BX004-A Author Correction (27 February 2026, DOI
  `10.1038/s41467-026-70146-3`) added to `references/sources.md`,
  `references/claim_ledger.json`, `shared/clinical_evidence.json`,
  `docs/SCIENCE.md`, `ASSET_LICENSES.md` and the evidence drawer.

**Result:** all 16 final plates now differ from baseline; final validation is
52/52, unit tests 193/193, E2E 22 passed + 2 explained skips, manifest valid,
privacy scan re-run and sanitisation applied. The final acceptance verdict and
remaining visual limitations are recorded in `final_acceptance.md`.

**Remaining issues (not hidden):** see `final_acceptance.md` section 5 and
`docs/QA.md` section 8 - stylised-but-honest schematic surfaces remain in the
biofilm EPS, capsid micro-texture, teaching cell and airway epithelium; web
materials are still glTF approximations; `envelope_cross_section` has a
foreground sphere overlapping part of the `20 nm` scale label; mobile docking
hides the lowest fibres behind the control sheet; earlier git history still
contains local path strings.

## Independent QA gate

- `independent_qa_review.md` is the independent `visual-qa` review of the
  **intermediate** build (blend `114ab2fc...`): verdict **REJECT, 5.6/10**.
  It is kept unchanged as the record of that gate.
- `final_acceptance.md` records what changed after that review, a fresh
  reviewer's inspection of the final files (blend `57ae597c...`) and the final
  accept / do-not-accept decision with remaining limitations.


## Cycle 8 - post-merge closeout: cross-section visibility, ordered explode, scale overlays and mobile docking (26 December 2026)

**Context:** PR #1 merged `refine/phage-frontier-visual-quality` into `main` (`b424b22`, CI run `51833357658` green, production deployed). Section 4/6 of `final_acceptance.md` still listed four concrete visual defects. This cycle addressed them directly on `main` without changing LUZ19 stoichiometry, atom positions or docking kinematics.

**Critique of merged baseline (`57ae597c`, inspected from actual PNGs):**
- `envelope_cross_section`: a ribosome sphere sat over the `20 nm` label and right tick; secretin rings and pilus bases sat inside the removed membrane wedge (floating over the cut face); opaque cytoplasm solid fill hid the core channel and delivered genome inside the cell.
- `exploded_molecular`: hover pose with tilted yaw and nozzle-down tail offsets dropped core groups toward the bacterium dome, left fibres stranded mid-stack, and rendered dark and narrow with capsid as a crumbly crescent.
- Web `12-mobile-docking`: virion capsid visible but lowest fibre tips hidden behind the mobile control sheet. Web `06-exploded-molecular` also let the fibre crown overlap the bottom dock.
- Scale bars over light cut tissue had low white-on-cream contrast.

**Changes and revision evidence (inspected from re-rendered PNGs and browser captures):**

| View | Before (Cycle 8 baseline copy) | After (new build) | What changed in pixels |
|---|---|---|---|
| Envelope cross-section (hero) | `renders/before/closeout_hero_envelope_cross_section.png` | `renders/hero/envelope_cross_section.png` | Scale label clean on dark charcoal plate; intact OM under nozzle; no floating pore rings or stray spheres; yellow genome coil clearly delivered into cytoplasm. |
| Exploded LUZ19 (hero) | `renders/before/closeout_hero_exploded_molecular.png` | `renders/hero/exploded_molecular.png` | Ordered diagonal stack (cutaway capsid -> packed DNA spool -> cap/middle/scaffold core rings -> portal -> adaptor -> nozzle + splayed fibre crown) lifted clear of bacterium, brighter and well framed. |
| Receptor docking (hero) | `renders/before/closeout_hero_receptor_docking.png` | `renders/hero/receptor_docking.png` | Pores and pili rooted on kept membrane, scale bar crisp on backing plate, capsid and six fibres intact. |
| Mobile receptor docking (web) | `renders/before/closeout_mobile_12_docking.png` | `docs/screenshots/12-mobile-docking.png` | Capsid and all six fibre tips sit above the control sheet (`u=0.62`), verified in full 390x844 capture. |
| Exploded / cross-section (web) | `renders/before/` baseline from prior captures | `docs/screenshots/06-exploded-molecular.png`, `docs/screenshots/05-envelope-cross-section.png` | Web explode uses shared offsets and root lift and packs genome; fibre crown clears bottom dock; web cross-section at `u=1.0` shows full genome coil above dock. |

**Quantitative verification:** Blender 52/52 validation checks pass; 195/195 unit tests pass (2 new explode parity tests); 5/5 GLBs load from `.glb` (`molecular` 2,740,684 tris); E2E 22 passed + 2 project skips in 45.2 s idle; preview `verify-production` `ok: true` with 0 console/page/request errors; 20 film keyframes (19 distinct, non-blank) encoded to MP4/WebM.

**Still honest limits:** channel segment inside membrane thickness is partly foreshortened behind the kept cut rim; capsid remains a heavy-atom-derived metaball surface (not atomic lattice); biofilm and teaching cell remain stylised schematics; historical git commits before this pass are not rewritten.
