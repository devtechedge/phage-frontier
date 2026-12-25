# Independent Visual QA Review - THE PHAGE FRONTIER Visual Refinement

- **Reviewer:** `visual-qa` (independent; I authored none of the renders, GLBs, Blender scripts, web code or QA docs under review).
- **Date:** 2026-12-25 (Asia/Kolkata).
- **Repository / branch:** `phage-frontier`, branch `refine/phage-frontier-visual-quality`, HEAD `6a0f6aa` plus the uncommitted refinement working tree.
- **Deliverable written:** this file only. No code, render, manifest, GLB or other document was modified.
- **Master prompt:** the original `phage_frontier_visual_refinement_prompt.txt` in the user's Downloads folder is no longer on disk. I reviewed the verbatim excerpts saved by the lead in the workspace parent at `research/phage_frontier_visual_refinement_prompt_excerpts.txt` (sections 3, 12 A-G, 13 and 16). Section numbers below refer to that file.
- **Convention:** every path below is relative to the repository root unless written in full.

---

## 1. Verdict

# REJECT - not accepted as delivered

Overall score: **5.6 / 10**.

The refinement is a real, visible step up on the LUZ19 capsid, the biofilm and the airway plaque, and the Three.js material library is genuine engineering rather than a screenshot trick. It is nevertheless not acceptable yet: two of the eight "refined" standard plates are **pixel-identical to the baseline**, the only airway/mucosa close-up exposes a plaque made of bead-like ovals on a flat green sheet with stair-stepped edges, receptor docking still reads as a tiny hovering virion with no visible engagement, labels and chrome cover the specimen in several web captures (and web `03-phage-portrait` clips three fibres at the top edge), the mobile captures hide the airway subject entirely, and the public working tree still contains local absolute Windows paths in **69 tracked files** and embedded in **all 26 render PNGs**.

| Area | Score (0-10) | Basis |
|---|---:|---|
| LUZ19 surface | **6.5** | Smooth beads/metaballs are gone and the heavy-atom-derived method is documented; but the surface reads as finely crumbed coral/sponge rather than a coherent icosahedral protein assembly, decoration knobs are scattered white flecks, and the DNA is a glossy plastic tube. |
| Biofilm | **6.0** | 252 rods across 5 colonies, real olive/teal/sage variation, visible interstitial channels, thinner strands, warm flagella vs cool pili; but individual rods are still smooth hemispherical-ended capsules, EPS is a few flat glossy puddles instead of an interconnected hydrated network, and the browser version is washed out. |
| Airway | **5.5** | Plaque grew from 15.2% to 20.5% of hero width, near-background area fell from 33.0% to 17.8%, mucus now has ridges/strands/mottling; but it is still a broad flat mucosa sheet rather than a clearly tubular lumen, cilia are a faint fringe, and the close-up shows the plaque as beads on a flat serrated sheet. |
| Cameras / composition | **4.0** | Portrait improved; docking is tiny and empty; exploded is dark and narrow; pathway and teaching were not changed at all; web `03` clips fibres; labels/UI occlude the subject in `01`, `02`, `03`, `04`, `05`, `06`, `07`, `08`, `13`; mobile `11`, `12`, `15` hide the subject. |
| Lighting / materials | **6.0** | Wet rose tissue speculars, restrained palette and no blown highlights in Cycles; but the capsid roughness is not restrained, DNA is plastic-glossy, EPS highlights are silvery/icing-like, and the web biofilm is ~2x brighter than the Blender plate. |
| Web fidelity | **5.5** | Central `materialLibrary.ts`, 53 source material instances -> 49 shared runtime materials, 0 unmapped, real `COLOR_0` on five rod meshes, capsid is solid; but final web biofilm is paler than baseline, pathway/teaching barely changed, no textures/UVs, and UI occlusion remains. |
| Science / evidence | **8.5** | LUZ19-vs-clinical separation is explicit in UI and README; BX004-A author correction (27 Feb 2026) is cited with its scope; no doses or protocols; minor: 3D pathway tile text is illegible. |
| Privacy / QA | **4.0** | Good privacy-scan tooling and zero credentials, but no sanitisation applied; local paths remain in tracked files and PNG metadata; README/docs asset stats are stale; "production" screenshots were captured from `http://localhost:4173`; live deployment evidence is still the baseline. |

What genuinely passes: the no-beads capsid criterion, the documented heavy-atom surface method, hero 1920x1080 Cycles plates for all eight views, 52/52 Blender validation checks, 193/193 unit tests, typecheck, GLB manifest validation, E2E 22 passed + 2 explained skips, render-manifest/blend-SHA consistency, documented critique cycles, and science separation.

---

## 2. What I inspected and how

I opened every required image with the image tool, at full frame, and then re-opened suspect regions as 1.5x-3x crops written to a temp folder outside the repository.

- **Baseline:** 10 images in `renders/before/` (2 hero + 8 standard).
- **Refined Cycles stills:** 8 hero (1920x1080) in `renders/hero/`, 8 standard (1280x720) in `renders/standard/`, 1 close-up `renders/closeups/airway_mucosa.png`.
- **Web production captures:** all 15 in `docs/screenshots/` (`01`-`15`), plus `capture-report.json`.
- **Web evidence:** `qa/visual_refinement/web_materials/before_head/{01,02,03,05,06,07}`, `web_materials/after_vertex/02`, `web_materials/after/03`, plus the full `web_material_audit.md` and `web_materials/summary.json`.
- **Written evidence:** `qa/visual_refinement/{baseline_audit.md,art_direction.md,web_material_audit.md,critique_cycles.md,privacy_scan.md,privacy_scan.json,preview-verification.json}`, `qa/render_manifest.json`, `qa/scene_validation.json`, `qa/export_manifest.json`, `public/assets/manifest.json`, `qa/e2e_final.log`, `qa/e2e_refinement.log`, `qa/render_notes.md`, `README.md`, `docs/QA.md`, `scripts/render_airway_closeup.py`, `scripts/strip_png_metadata.py`.

Measurements I ran myself (Pillow/numpy on the actual files, PowerShell for hashes/metadata, Node for the manifest):

| Check | Command / method | Result |
|---|---|---|
| Blender validation | read `qa/scene_validation.json` | `ok: true`, 52 checks, 0 failed, 0 warnings, blend SHA `114ab2fc5a5c38649e1beb2fcb8d57af6ef0eaacf3781c7db59ca9af07c7f632` |
| Unit tests | `bun run --bun test` in repo root | 6 files, **193 passed**, exit 0 |
| Typecheck | `bun run --bun typecheck` | exit 0 |
| GLB manifest | `node scripts/validate-manifest.mjs` | `MANIFEST VALID (5 zones, 48832936 bytes)` |
| Render manifest | parsed all 16 `entries` in `qa/render_manifest.json` | 8 hero 1920x1080/64 spp, 8 standard 1280x720/36 spp, every `blendSha256` = `114ab2fc...`, `failed: 0` |
| Before/after pixel diff | numpy abs diff on PNG pixels | see section 8 |
| PNG metadata | Pillow `Image.info` | every render PNG still embeds the local `.blend` path (section 8) |
| Local path scan | `git grep -l` for the local Windows profile path / profile-name pattern + untracked scan | 69 tracked files + untracked new files; 0 credential values per `privacy_scan.json` |

Note on method: per section 13, image statistics are used only as supporting evidence; every PASS/PARTIAL/FAIL below is based on what I actually saw in the PNG.

---

## 3. Image-by-image review

Severity legend: **blocker** = violates an explicit master-prompt acceptance item / prohibited shortcut or makes a required deliverable unusable as-is; **major** = clearly visible defect that undermines the shot's purpose; **minor** = noticeable but tolerable; **nit** = polish.

### 3.1 Baseline (`renders/before/`, commit 6a0f6aa) - reference state

These are the "before" images; the defects listed are the pre-refinement state, kept here so the improvement claims can be checked against what the files actually show.

| Image | What I actually saw | Concrete defects | Severity |
|---|---|---|---|
| `renders/before/hero_airway_overview.png` (1920x1080, 1,883,696 B) | Broad smooth brown-cream mucus slab filling the frame; small green bead clump at x 681-972, y 723-850; large dark void top-left; thin cilia dots. | Flat featureless mucus slab; plaque only 292 px wide = **15.2%** of frame width; near-background colour = **33.0%** of whole frame and **69.9%** of top-left quadrant; no visible lumen tube. | baseline major |
| `renders/before/hero_phage_portrait.png` (1920x1080, 1,869,304 B) | Capsid as a cluster of rounded cream/blue pebbles; thick foreground fibre cables crossing the lower/right frame; membrane with ring sockets. | Pebble/CA-metaball look; fibres are foreground cables; capsid ~28% of frame height; no readable capsomer hierarchy. | baseline major |
| `renders/before/standard_airway_overview.png` (1280x720, 868,986 B) | Same slab composition at 720p; tiny bead plaque. | Plaque 195 px = **15.2%** width; near-background **33.0%**; flat slab. | baseline major |
| `renders/before/standard_biofilm_surface.png` (1280x720, 1,015,586 B) | Glossy smooth capsules (olive/sage) piled on a dome; thin white filaments all the same class; no open channels. | Capsule beads; no EPS network; no flagella/pili distinction; mean RGB ~[70,80,72]. | baseline major |
| `renders/before/standard_receptor_docking.png` (1280x720, 805,745 B) | Tiny virion at centre-top; giant pale pili crossing the foreground; large empty membrane. | Virion ~9% of width; foreground cables; docking relationship unreadable. | baseline major |
| `renders/before/standard_envelope_cross_section.png` (1280x720, 943,990 B) | Cut pebble capsid, DNA coil inside, layered rim, sparse cytoplasm, thick foreground fibres. | Pebble capsid; thick fibres crossing right side; sparse cytoplasm. | baseline major |
| `renders/before/standard_exploded_molecular.png` (1280x720, 865,319 B) | Split pebble capsid halves above, DNA coil and tiny stack below, long thick fibre arcs at left; dark. | Dark (mean 63.1/255); left-heavy and sparse; pebble halves; thick cables. | baseline major |
| `renders/before/standard_phage_portrait.png` (1280x720, 884,235 B) | Same pebble capsid and thick cables as the hero at 720p. | Pebbles, cables, small capsid. | baseline major |
| `renders/before/standard_teaching_lifecycle.png` (1280x720, 823,863 B) | Smooth pale capsule cell opened into two halves; sparse amber interior dots; tiny white schematic virions with stalks on the outside. | Smooth capsule; sparse interior; no visible progeny release. | baseline major |
| `renders/before/standard_therapeutic_pathway.png` (1280x720, 779,618 B) | Dark studio board with 5 white tiles, beige susceptibility ellipse and evidence card; tile text tiny/smeared. | Tile labels ~8-10 px and not legible; large flat dark area above the board. | baseline major |

### 3.2 Refined Cycles hero plates (`renders/hero/`, 1920x1080, 64 spp)

| Image | What I actually saw | Concrete defects | Severity |
|---|---|---|---|
| `renders/hero/phage_portrait.png` (1,850,253 B; 95.95 s) | Solid, finely textured pale blue-green intact capsid (~350 px tall, ~32% of height); cream flecks across it; six slender cream fibres; small amber portal collar, blue nozzle and rust tip under the capsid; membrane fills bottom third; `20 nm` scale bar clear. | **Capsid** reads as finely crumbled/porous coral or sponge rather than a coherent icosahedral assembly: no capsomer lattice or subunit hierarchy, outline is ragged, decoration knobs are scattered white flecks, not recognisable gp48/gp47 knobs. **Top-centre fibre tip reaches y=32 px** (3.0% from top edge) - inside frame but not a safe margin. The short front fibre crosses in front of the portal/nozzle at roughly x 950-1060, y 430-630. Membrane-rooted pili use the same chalk material as fibres and compete with the six-fibre count. Tail/portal/core are only ~100 px and hard to read at presentation size. | **major** |
| `renders/hero/airway_overview.png` (2,194,963 B; 791.79 s) | Textured brown/teal mucosa with wavy ridges, gel strands and beads; prominent green plaque with white filaments and a pale serrated halo at x 637-1029, y 689-879; layered pink/ivory/crimson cut edge at lower-left; cilia as a fine pale fringe along the left cut edge. | Still dominated by a broad, flat mucus sheet, not a readable tubular lumen. Plaque cells are glossy round/ovoid beads on a flat green base sheet; the pale rim/halo has visible stair-stepped edges. Cilia are a tiny fringe and are not labelled illustrative in-frame. Dark void still occupies the top-left corner (14.2% of top-left quadrant; 17.8% of frame overall). Plaque sits close to the bottom edge (bottom at y=879 of 1080). | **major** |
| `renders/hero/biofilm_surface.png` (2,262,735 B; 363.09 s) | Five depth-separated microcolonies of olive/sage/teal rods; obvious gaps of brown-olive substratum between the central, right and foreground colonies; thin cool-white pili and warm-buff flagella; cream translucent puddles/sheets at the base; `2 um` scale bar bottom-left. | Individual rods still smooth, fat, hemispherical-ended capsules with a broad plastic-like sheen. EPS reads as glossy flat puddles and a few silvery ribbons (like icing), not an interconnected hydrated matrix with thin-to-thick gradients; no bridging sheets across the main colony. Channels are incidental gaps, not carved fluid channels. Top-left fifth of the frame is flat dark. | **major** |
| `renders/hero/receptor_docking.png` (1,619,301 B; 66.20 s) | Small virion (capsid ~200 px = ~10% of width) floating above a huge smooth pale membrane; thin pili rooted at ring sockets on membrane (left, lower-right, right); dark upper half; `20 nm` scale bar. | **Shot does not read as docking:** virion is not larger than baseline (baseline ~9% width), no fibre tip visibly engages any pilus, pili are far from the fibres, and the virion appears to hover. Subject is tiny against an empty membrane and empty dark upper 40%. `dock_u=0.52` produces no visible contract. | **blocker** |
| `renders/hero/envelope_cross_section.png` (2,013,841 B; 95.42 s) | Cut capsid with crumbly porous rim, yellow DNA coil inside, pink core cluster, blue-teal channel/nozzle, layered envelope bands, several small floating white "cytoplasm" spheres, foreground fibres. | **The `20 nm` scale label is partly covered by a floating white sphere** and the right scale tick is covered (reads "20 nn"); same in the standard plate at 1280x720. Capsid cut rim looks like torn bread/lichen; DNA is a glossy yellow plastic tube; core/tail below is a branching coral-like mass; white spheres are large and featureless. | **major** |
| `renders/hero/exploded_molecular.png` (1,779,657 B; 57.68 s) | Narrow central column: half capsid shell (left crescent), whole-looking capsid half (right), DNA tangle, small portal/tail stack and a few fragments, substratum shard at bottom-left; deep teal flat background; `20 nm` at far left. | Very dark (mean **55.9/255**; manifest `pixelMean 0.1589`). Subject occupies roughly the middle 15-20% of the width, with huge empty areas left and right; lower membrane shard is cut by the bottom edge; capsid halves look like rough rocks and the stack is too small to inspect. Not improved in composition over baseline. | **major** |
| `renders/hero/therapeutic_pathway.png` (1,679,574 B; 67.75 s) | Studio board: title "SPECIALIST BACTERIOPHAGE THERAPY PATHWAY" and separation subtitle are crisp; 5 white step tiles with teal badges; beige susceptibility plate; evidence card; footer captions. | The five tile labels and the evidence-card lines are still tiny and appear doubled/smeared at 1.5x-2x crop ("1 IDENTIFY ISOLATE", "2 MATCH SUSCEPTIBILITY", "3 STRICTLY LYTIC SAFETY REVIEW", "4 ROUTE & FORMULATION", "5 MONITOR RESPONSE"); at presentation size they are not reliably legible. Large flat dark area above the board. Board front edge overlaps the footer disclaimer. The scene content is unchanged from baseline (see section 8). | **major** |
| `renders/hero/teaching_lifecycle.png` (1,787,000 B; 74.55 s) | Smooth pale capsule cell opened into two halves; ~28 amber spheres inside; ~14 white schematic virions with thin stalks outside; dark background. | Still a plain schematic: the cell is a smooth featureless capsule, and despite `lytic_u=0.95` ("Lysis and progeny release") I see no progeny phage being released - the shell is simply an open clam shape with the same dots. No visible improvement over baseline other than resolution. | **major** |

### 3.3 Refined Cycles standard plates (`renders/standard/`, 1280x720, 36 spp)

| Image | What I actually saw | Concrete defects | Severity |
|---|---|---|---|
| `renders/standard/airway_overview.png` (996,366 B; 486.96 s) | Same composition as hero: mottled mucosa, ridges/strands, green plaque with white filaments at x 432-686, y 459-585. | Same defects at 720p: flat sheet, beaded plaque, serrated pale halo, faint cilia, dark top-left corner. Plaque is 255 px = 19.9% width. | **major** |
| `renders/standard/biofilm_surface.png` (1,045,084 B; 204.11 s) | Same as hero at 720p; rods olive/teal, channels visible, thin strands, glossy gel puddles. | Same: smooth capsule rods, icing-like EPS puddles, no bridging sheet; top-left dark. | **major** |
| `renders/standard/phage_portrait.png` (858,303 B; 120.32 s) | Same as hero at 720p: granular solid capsid, six slender fibres, membrane; `20 nm` clear. | Same: crumbly capsid, tight top margin, front fibre over tail, pili same colour. | **major** |
| `renders/standard/receptor_docking.png` (743,530 B; 100.47 s) | Tiny virion over a large pale membrane with thin foreground pili; large empty dark upper half. | Same as hero: ~9% width capsid, no engagement, empty composition. | **blocker** |
| `renders/standard/envelope_cross_section.png` (949,963 B; 122.65 s) | Cut granular capsid, DNA coil, pink core, layered envelope, floating white spheres. | Same as hero: `20 nm` label and right tick covered by a sphere; glossy plastic DNA; coral-like core. | **major** |
| `renders/standard/exploded_molecular.png` (808,984 B; 28.29 s) | Narrow central stack on a flat dark teal field; mean 56.0/255. | Very dark and sparse; subject occupies ~23% of width; no balance. | **major** |
| `renders/standard/therapeutic_pathway.png` (779,618 B; 58.64 s) | Dark board with tiles; text unreadable at 720p. | **Pixel-identical to `renders/before/standard_therapeutic_pathway.png`: 0 pixels changed**, despite a new render at 18:01. The baseline defect was not fixed. | **blocker** |
| `renders/standard/teaching_lifecycle.png` (823,863 B; 62.30 s) | Smooth capsule cell, amber dots, tiny virions. | **Pixel-identical to `renders/before/standard_teaching_lifecycle.png`: 0 pixels changed.** One of the baseline audit's named defects was not addressed at all. | **blocker** |

### 3.4 Airway/mucosa close-up (required by section 13)

| Image | What I actually saw | Concrete defects | Severity |
|---|---|---|---|
| `renders/closeups/airway_mucosa.png` (1280x720, 1,094,706 B, 36 spp, 542.71 s, peak 1354.2 MB; rendered 19:02, log `qa/visual_refinement/airway_closeup_render.log`; camera defined in `scripts/render_airway_closeup.py`: 60 mm lens, 19.5 units from the plaque) | Fills the frame with the plaque seen from ~19.5 units: a flat green sheet, many smooth glossy ovoid "beads" (some slightly elongated) piled on it, pale grey/white sheets with **saw-tooth, stair-stepped edges** around it, flat khaki mucus with thin strands, and a red strip of cut wall at the top-left corner. | This is the most damaging image in the set. The plaque is not a community of recognisable rods: it is blobby ovoid beads on a flat green patch. Both the green base and the pale halo have low-resolution zig-zag / stepped borders (visible as rectangular stair steps ~10-20 px). No cilia are visible. The mucus is a flat uniform khaki sheet. It contradicts the claim that the plaque is a credible biofilm and it is the only airway/mucosa close-up on disk. | **blocker** |

### 3.5 Web captures (`docs/screenshots/`, 1440x900 desktop, 390x844 mobile)

Provenance: `docs/screenshots/capture-report.json` says `capturedAt 2026-12-25T12:47:03.007Z`, **`baseUrl: "http://localhost:4173"`**, `softwareGL: false`; all five GLBs loaded with the final triangle counts (airway 692,838; biofilm 532,272; molecular 2,741,556; pathway 348,768; teaching 18,080). `logs` contains five shader precision `console.warning` lines and no errors.

| Image | What I actually saw | Concrete defects | Severity |
|---|---|---|---|
| `docs/screenshots/01-airway-overview.png` (820,246 B) | Airway plate behind chrome: layered cut edge lower-left, mucus and green plaque at bottom centre (x~400-780, y~560-655), label "P. aeruginosa biofilm focus" at y 607-627. Inspector panel x>=1105; title block y 30-300 over the 3D; bottom dock from y~690. | Roughly half the canvas is covered by HTML chrome; the title/description paragraphs are drawn over the mucus; the plaque is squeezed against the bottom dock; cilia fringe is only a hint. | **major** |
| `docs/screenshots/02-biofilm-surface.png` (868,696 B) | Pale sage/white rods with soft highlights, barely any olive/teal tint variation; thin white and tan strands; faint glossy film at bottom. Three labels over the colony. | Web biofilm is far paler and flatter than the Cycles plate (viewport mean luminance ~153 vs ~77 in the render); EPS is almost invisible; labels "Type IV pili and flagella" (890,226), "EPS matrix (heterogeneous gel)" (548,364) and "P. aeruginosa rods" (960,395) sit on the rods. 1.5x crop shows smooth capsules with no surface microstructure. | **major** |
| `docs/screenshots/03-phage-portrait.png` (709,590 B) | Cutaway capsid with DNA coil and pink core, solid granular surface; membrane below; inspector right; bottom dock. Caption "03 / 05 Docking near polar pilus-polymerisation site" (state `dockingU 0.48`). | **Three fibres are clipped by the top edge of the viewport**: non-background pixel runs at row y=0 in x groups (387-403), (733-745) and (1070-1086); the capsid itself begins at y~34, immediately under the header. Labels "Head decoration (gp47, gp48)" (right edge of capsid), "Short non-contractile tail" (over the capsid core) and "Portal (gp30, dodecamer)" overlay the protein. The "Phage Portrait" preset shows a docking-cutaway state, not an intact portrait. | **blocker** |
| `docs/screenshots/04-receptor-docking.png` (529,747 B) | Small cutaway virion at x~610-760, y~390-520 on the membrane; labels for capsid, head decoration, type IV pili, short non-contractile tail, portal, six flexible fibres and outer membrane; inspector and dock. | Labels directly obscure the subject: "Short non-contractile tail" (x 677-903, y 456-478) lies across the capsid, "Portal (gp30, dodecamer)" (y 523-547) lies across the portal/tail, and "Head decoration (gp47, gp48)" overlaps the right fibre. The virion is ~10% of canvas width and is not shown engaging any pilus. | **blocker** |
| `docs/screenshots/05-envelope-cross-section.png` (772,489 B) | Large solid cutaway capsid with DNA, core, portal and layered envelope; good detail; labels "Portal (gp30, dodecamer)", "Six flexible fibres", "Outer membrane (LPS)", "Peptidoglycan". | "Portal (gp30, dodecamer)" sits over the core stack; "Outer membrane (LPS)" and "Peptidoglycan" labels sit over the membrane layers they name. Capsid surface is solid and legible. | **major** (labels) / good otherwise |
| `docs/screenshots/06-exploded-molecular.png` (467,375 B) | Granular capsid ball at top (x~465-640, y~93-295) overlapping the left text column; DNA coil; fibres; tiny stack; lower components disappear behind the bottom dock at y~690; "Capsid shell (gp32, gp47, gp48)" label at y~660. | The exploded capsid appears as one whole ball rather than the split halves visible in the Cycles plate; the bottom of the stack is hidden behind the control dock; the capsid overlaps the paragraph text; the frame is very dark (mean ~27/255 per the audit). | **major** |
| `docs/screenshots/07-therapeutic-pathway.png` (523,625 B) | Board barely visible behind UI: the top-left paragraph ("...approach in many settings; evidence, access and regulatory status may vary by country and indication.") is printed across the board title "SPECIALIST BACTERIOPHAGE THERAPY PATHWAY"; camera rail and "RETURN TO STORY" cover tile 1; inspector covers tile 5 and the right of the evidence card ("STRUCTURAL MO..." cut at x=1105); tile labels are smeared. | UI occlusion and unreadable board text. Effectively identical to the baseline web capture because `pathway.glb` did not change. | **blocker** |
| `docs/screenshots/08-teaching-lifecycle.png` (553,654 B) | Huge smooth pale capsule cell with amber dots, cut off by the inspector on the right and the dock at the bottom; "Schematic teaching host bacterium" label on the cell; step "05 Lysis and release" at `lyticU 0.95`. | Cell is cropped by the inspector and dock; no progeny phages are visible in frame despite "Lysis and progeny release"; it is the same plain schematic as baseline, only larger. | **major** |
| `docs/screenshots/09-inspection-capsid.png` (639,136 B) | Isolated capsid, everything else dimmed; solid, but very pale/blown-out to near-white; top at y~36; right inspector shows the capsid provenance and sources. | Highlight is over-exposed: the top half of the capsid loses surface detail into a flat white mass; very tight top margin. | **minor** |
| `docs/screenshots/10-clinical-evidence.png` (432,464 B) | Evidence drawer open on right, blurred scene behind; separation statement, model/clinical/trial columns, LUZ19 structural model section, 18 Dec 2026 cryo-EM badge, taxonomy, sources. | Readable and correct. No visual defect. | **nit** (none) |
| `docs/screenshots/11-mobile-airway.png` (390x844) | Mobile dark layout. Header text + buttons take the top ~250 px, camera rail to ~310 px; only a strip of mucus is visible y~333-480; the bottom control sheet starts at y~537 and covers the rest. | **The plaque is not visible at all**; the 3D subject is reduced to a blank mucus strip; bottom sheet is cut off at "Receptor..." at the bottom edge. | **blocker** |
| `docs/screenshots/12-mobile-docking.png` (390x844) | Virion at y~390-440, almost entirely covered by the "Short non-contractile tail" label; "Capsid (gp32, T=7)" above; "Head decoration (gp47, g..." clipped at right edge; control sheet from y~476. | Subject covered by labels and dock; label text clipped horizontally; effectively no usable docking view on mobile. | **blocker** |
| `docs/screenshots/13-light-phage-portrait.png` (704,822 B) | Light theme: solid granular cutaway capsid fully in frame (x~545-860, y~210-500), DNA coil, core, membrane; readable white cards. | "Short non-contractile tail" label sits across the capsid centre; "Portal (gp30, dodecamer)" label sits over the lower capsid/core; bottom caption says "04 / 05 Ejected core forms envelope channel" although the selected camera is Phage Portrait. Otherwise the best web capture of the virion. | **major** (labels) |
| `docs/screenshots/14-light-clinical-evidence.png` (490,483 B) | Light evidence drawer with same content as 10. | Readable; no visual defect. | **nit** (none) |
| `docs/screenshots/15-mobile-light-airway.png` (198,045 B) | Mobile light layout; same as 11: header/buttons/rail, a blank strip of pink-beige mucus y~333-480, control sheet from y~480 to the bottom. | **Plaque not visible**; subject hidden by chrome; bottom sheet clipped ("Receptor..."). | **blocker** |

### 3.6 Web evidence images (before/after material library, supplementary)

| Image | What I actually saw | Concrete defects | Severity |
|---|---|---|---|
| `qa/visual_refinement/web_materials/before_head/01-airway-overview.png` | Baseline web airway: smooth pink/cream tube, tiny plaque, same chrome. | Baseline state (flat pale tube). | baseline major |
| `qa/visual_refinement/web_materials/before_head/02-biofilm-surface.png` | Dark grey-green glossy capsules, many thin white pili lines, no EPS; labels over rods. | Baseline state. | baseline major |
| `qa/visual_refinement/web_materials/before_head/03-phage-portrait.png` | Pebble-cluster capsid, thick cream fibres; cut open. | Baseline state; pebble surface. | baseline major |
| `qa/visual_refinement/web_materials/before_head/05-envelope-cross-section.png` | Pebble capsid with very thick foreground fibres; core visible. | Baseline state. | baseline major |
| `qa/visual_refinement/web_materials/before_head/06-exploded-molecular.png` | Whole pebble capsid ball with long thick diagonal cables crossing the frame. | Baseline state. | baseline major |
| `qa/visual_refinement/web_materials/before_head/07-therapeutic-pathway.png` | Board with same occlusion by paragraph, rail, button and inspector as the final capture. | Baseline state; unchanged after refinement. | baseline major |
| `qa/visual_refinement/web_materials/after_vertex/02-biofilm-surface.png` (779,142 B) | Old biofilm GLB (184,632 tris) with tinted rods (teal/olive variation) and many white pili lines; darker than the final capture. | Demonstrates that rod tints work, but this is not the final asset; the final `docs/screenshots/02` is paler. | evidence |
| `qa/visual_refinement/web_materials/after/03-phage-portrait.png` (724,906 B) | Material library on the old molecular GLB: still pebble cluster, thick fibres; 2,018,056 tris. | Not the final state; superseded by `docs/screenshots/03`. | evidence |

---

## 4. Special attention questions - direct answers

### 4.1 Does the refined LUZ19 capsid read as a coherent protein assembly, or as noisy/crumpled/pebbly?

**Verdict: not pebbly/beads any more, but still noisy/crumpled - PARTIAL (score 6.5/10).**

- At full hero frame the capsid is clearly a solid, finely detailed shell; the baseline's 780-subunit cluster of smooth pebbles is gone. This is a real improvement.
- At 2x crop (`renders/hero/phage_portrait.png` region x 700-1220, y 160-700) it is a mass of irregular, curved, crumb-like shards with pores, like coral or a rough cryo-EM density, with no visible icosahedral facet structure, no capsomer clustering and no clear hierarchy between gp32 shell and gp48/gp47 decoration. The cream decoration appears as small, scattered white bits, not as knob proteins.
- The cut rim in `renders/hero/envelope_cross_section.png` (crop x 560-1080, y 60-700) looks like torn bread/lichen; the interior is better (clearer DNA coil and pink core), but the yellow DNA is a smooth glossy tube.
- In the browser the capsid is **solid, not a point cloud** in every final capture (`03`, `04`, `05`, `06`, `09`, `13`). It is most convincing in `05` and `09`; `09` is blown-out white.
- So: a defensible, documented heavy-atom-derived surface; no longer beads; but it has not yet reached "coherent protein assembly with scale and subunit detail" (section 3). The roughness is not restrained.

### 4.2 Are all six fibres visible and slender, without clipping the capsid/portal?

**Verdict: hero/standard plates mostly yes; web `03` no; portal partly occluded.**

- I traced six fibres attached to the virion in `renders/hero/phage_portrait.png`: two on the left (tips at approx (455,158) and (510,370)), one top-centre (tip at approx (833,32)), two on the right (tips at approx (1273,77) and (1433,247)) and one short front fibre with a blunt tip at approx (1060,433). They are much thinner than baseline and no longer read as cables.
- None of the six hero tips is clipped, but the top-centre tip is only **32 px from the top edge** (3.0% of 1080) - tight, not a safe margin.
- The short front fibre crosses in front of the portal/nozzle region (x~950-1060, y~430-630), partially hiding the tail.
- Membrane-rooted pili are rendered in the same pale chalk material and similar radius, so a viewer counting "six" can easily count the membrane tubes as fibres (visible at approx (110-340, 360-447), (0-393, 700-780) and (1720-1920, 880-920)).
- In `docs/screenshots/03-phage-portrait.png` three fibres run off the top edge at y=0 (x ranges 387-403, 733-745, 1070-1086). In `docs/screenshots/04-receptor-docking.png` labels cover parts of the fibres and capsid. In `docs/screenshots/13-light-phage-portrait.png` the fibre tips are inside the frame but labels cross the capsid.

### 4.3 Is the biofilm convincingly heterogeneous with visible channels and strands, or still smooth capsules?

**Verdict: improved and partly heterogeneous, but still smooth capsules with weak EPS - PARTIAL (6.0/10).**

- Improvements I can see: 252 rods (vs 120), clear olive/teal/sage colour variation, local alignment, multiple depth-separated colonies, visible interstitial gaps of substratum, separate warm-buff flagella and thin cool-white pili, and some translucent gel puddles.
- Still true: each rod is a smooth capsule with hemispherical ends and a broad soft/plastic highlight; 1.6x crop shows the surface as smooth with only a faint speckle. EPS is not an interconnected hydrated network - it is a handful of flat glossy silvery-white puddles and one ribbon, with hard bright edges; there are no thin bridges spanning between colonies. The "fluid channels" are simply gaps where no colony was placed, not readable fluid spaces.
- In the browser: rods are pale sage/white, the tint variation is subtle, EPS is nearly invisible, and the 1.5x crop looks like smooth capsules.
- In the airway plaque (the biofilm presented at close-up) the cells are even less rod-like: `renders/closeups/airway_mucosa.png` shows rounded ovoid beads on a flat green patch.

### 4.4 Is the airway lumen/plaque/mucus readable, with the plaque prominent?

**Verdict: plaque yes in Cycles, lumen only partly, mucus improved but still flat, mobile no - PARTIAL (5.5/10).**

- Plaque: clearly larger and localised - 393 px wide = **20.5%** of the hero frame (baseline 292 px = 15.2%; standard 195 -> 255 px = 15.2% -> 19.9%). It reads as a green colony with white filaments and a pale rim.
- Mucus: now mottled brown/teal with wavy longitudinal ridges, strands and gel beads, and catches wet speculars. But it still fills the frame as a nearly flat sheet; there is no visible thickness gradient or translucent wall to read "hydrated mucus".
- Lumen/wall: the layered cut wall is readable only as a diagonal ribbon at lower-left (rose epithelium / ivory submucosa / crimson muscle). The image does not read as a tubular airway lumen; it reads as a mucosal surface viewed obliquely.
- Dark cutout: the near-background area dropped from 33.0% to 17.8% of the hero frame, and from 69.9% to 14.2% of the top-left quadrant. The remaining dark corner no longer dominates, but is still there.
- Cilia: only a faint pale fringe along the lower-left cut edge; not shown at a labelled illustrative scale in the frame.
- Mobile web (`11`, `15`): the plaque is entirely below the control sheet - hidden.

### 4.5 Are labels/UI obscuring the subject in any web capture?

**Yes - in most of the subject-bearing captures.**

- `01`: title paragraphs over the mucus; inspector covers the right ~23%; dock covers the bottom ~23%; plaque sits just above the dock.
- `02`: three labels drawn over the rod colony; inspector covers the right side.
- `03`: labels over capsid/core/portal; top of capsid at y~34 under the header; three fibres clipped at y=0.
- `04`: "Short non-contractile tail" label across the capsid; "Portal (gp30, dodecamer)" across the tail; "Head decoration" overlapping a fibre.
- `05`: "Portal (gp30, dodecamer)" over the core; "Outer membrane (LPS)" and "Peptidoglycan" over the layers they name.
- `06`: bottom of the exploded stack behind the dock; capsid ball overlaps the left paragraph.
- `07`: paragraph text overlaps the board title; rail + "RETURN TO STORY" cover tile 1; inspector covers tile 5 and part of the evidence card; tile text illegible.
- `08`: cell cropped by inspector and dock; label on the cell.
- `09`: no labels; capsid over-exposed.
- `11`, `12`, `15`: mobile chrome hides the subject; `12` labels cover the virion and one label is clipped at the right edge.
- `13`: "Short non-contractile tail" and "Portal (gp30, dodecamer)" labels over the capsid.
- `10`, `14`: clean (drawer only).

The master prompt's prohibited shortcuts include "accidental foreground occlusion or unreadable labels" and `art_direction.md` says "no labels covering the biological subject at its preset". This is not met.

### 4.6 Is the web viewer material appearance closer to Blender than baseline, and is the capsid solid (not a point cloud)?

**Solid capsid: yes.** Every final capture shows the capsid as a continuous solid surface; no speckled point-cloud artifacts remain in `docs/screenshots/03`, `04`, `05`, `06`, `09`, `13`. The earlier candidate point-cloud issue is resolved.

**Closer to Blender: mixed.**
- Molecular views: yes, visibly closer. The capsid went from smooth pebbles to the same fine granular surface as the Cycles plate; fibres are thinner; `05` is genuinely good. The material library moves 53 source material instances to 49 shared `MeshPhysicalMaterial`s with 0 unmapped and applies 3 context overrides.
- Biofilm: not clearly closer in colour. The final browser biofilm is paler than baseline: viewport crop (x 20-1080, y 330-680) mean luminance **153.3** vs **138.0** in `before_head`, while the Cycles standard plate is **76.9**; i.e. the web-vs-Blender luminance gap widened by ~15 units. The per-rod tint variation is present but subtle; EPS is nearly invisible.
- Pathway / teaching: essentially unchanged from baseline (`pathway.glb` SHA is identical: `0b86a275...`; the teaching GLB is also unchanged at 208,056 bytes / 18,080 tris). The material library reports pixel change on 07/08 in the earlier "after" set, but `07` still has the same UI occlusion and both still look like the baseline.
- Structural limits are real and documented: no textures/UVs, no real transmission, procedural SSS/micro-bump cannot traverse glTF.

---

## 5. Master prompt section 12 checklist (A-G)

### A. Molecular hero - **PARTIAL**

| Criterion | Result | Evidence and reasoning |
|---|---|---|
| Capsid no longer reads as smooth beads / CA metaballs | **PASS** | `renders/hero/phage_portrait.png`, `renders/standard/phage_portrait.png`, `renders/hero/envelope_cross_section.png` vs `renders/before/hero_phage_portrait.png`; 2x crops show a continuous finely textured shell, no individual beads. |
| Documented, defensible full-atom-derived representation | **PASS** | `qa/visual_refinement/critique_cycles.md` Cycle 1: `references/structure/extract_heavy_atoms.py`, `blender/data/luz19_heavy_atoms.json`, 28/28 prototypes, 52,334 heavy atoms, element-aware radii, resolution 0.022, max C-alpha fit RMSD 0.00005 A; `blender/model_luz19.py`. It is honestly described as a heavy-atom visual surface, not a rolling-probe molecular surface. |
| Complete phage fits with safe margins; no clipped capsid/tail/fibre tips | **PARTIAL** | Hero: all six tips inside frame, no clipping, but the top-centre tip is 32 px (3.0%) from the top edge. Web `docs/screenshots/03-phage-portrait.png`: three fibres run off the top edge at y=0. |
| Fibres slender and structurally legible, not foreground cables | **PASS (with caveat)** | Radii reduced to 0.10-0.19 (`critique_cycles.md` Cycle 4); six fibres traceable in `renders/hero/phage_portrait.png`. Caveat: short front fibre crosses the portal/tail; membrane pili share material. |
| Protein materials: visible but restrained topology, roughness, subsurface; no toy/ceramic/pearl | **PARTIAL** | No pearl; matte-satin. But roughness is unrestrained (crumbly coral), decoration knobs are flecks, DNA is glossy plastic, cut rim looks like torn bread; no visible subsurface differentiation at this scale. |
| Short non-contractile tail and portal/core anatomy clear and faithful | **PARTIAL** | Anatomy is present and correct in `renders/hero/phage_portrait.png` (amber portal collar, blue nozzle, rust tip) and `renders/hero/envelope_cross_section.png` (portal, channel, pink core, DNA). But at presentation size in the portrait it is ~100 px, the front fibre crosses it, and the web labels over it do not help. |

### B. Bacterium/biofilm - **PARTIAL**

| Criterion | Result | Evidence and reasoning |
|---|---|---|
| Rods read as P. aeruginosa-like Gram-negative rods, not inflated beads/capsules | **PARTIAL** | `renders/hero/biofilm_surface.png`: elongated rods are recognisable at 2:1-4:1, but many are stubby ovoids and all have smooth hemispherical ends; in `renders/closeups/airway_mucosa.png` they are clearly bead-like ovoids. |
| Bacterial scale coherent with 650 nm x 2.2 um model and visible scale bar | **PASS** | `2 um` scale bar visible in `renders/hero/biofilm_surface.png` and `renders/standard/biofilm_surface.png`; `docs/screenshots/02-biofilm-surface.png` shows 2 um. Rod sizes documented 0.80-1.10x / 0.90-1.07x of 20 x 6.5 units. |
| EPS is interconnected heterogeneous matrix, not metaball blobs | **PARTIAL** | Metaball domes removed, but what replaced them is flat glossy gel puddles/sheets with hard bright edges, not an interconnected network; the 1.6x crop shows a flat white puddle with no bridging. |
| Fluid channels and microcolony variation visible | **PASS (caveat)** | Intercolony gaps visible in `renders/hero/biofilm_surface.png`; five colonies with colour/size variation. Caveat: gaps look like empty substratum rather than fluid channels, and no channel is visible in the web capture. |
| Type IV pili and flagella visually distinguishable; only documented type IV pili used as LUZ19 receptor | **PARTIAL** | Warm-buff longer flagella and cool-white thin pili are present and separate in the Cycles plate; the difference is subtle at presentation size and the web label combines them ("Type IV pili and flagella"). Story text correctly uses type IV pili only. |

### C. Airway - **PARTIAL**

| Criterion | Result | Evidence and reasoning |
|---|---|---|
| Lumen and layered airway wall instantly recognisable | **PARTIAL** | `renders/hero/airway_overview.png`: layered cut edge at lower-left is readable as a wall; the bulk of the frame is a flat sheet, not a tubular lumen. |
| Infection focus prominent enough to understand yet localised | **PASS** | Plaque 15.2% -> 20.5% of hero width, clearly a local green colony with white filaments. (Not visible in mobile web `11`/`15`.) |
| Mucus has hydrated, variable thickness and believable material response | **PARTIAL** | Mucus now has mottled brown/teal colour, ridges, strands, gel beads and wet highlights; still a mostly flat sheet with no readable thickness gradient; close-up is uniform khaki. |
| Cilia shown at a truthful or explicitly labelled illustrative scale | **PARTIAL** | Visible only as a fine pale fringe on the left cut edge; no visible in-frame label that this is illustrative; absent in the close-up; absent in web captures at normal scale. |
| No huge empty wall, huge featureless cream slab or accidental black cutout dominates | **PARTIAL** | Dark background reduced 33.0% -> 17.8% of frame and 69.9% -> 14.2% of top-left quadrant; the void no longer dominates. But the textured mucus sheet still dominates, and it is still a broad slab; top-left dark corner remains. |

### D. Cinematography - **FAIL**

| Criterion | Result | Evidence and reasoning |
|---|---|---|
| Every hero camera has clear subject, clear framing, deliberate focal plane, no accidental cropping/occlusion | **FAIL** | `renders/hero/receptor_docking.png` (virion ~10% width, empty upper half, no engagement); `renders/hero/exploded_molecular.png` (subject ~15-20% width, dark, fragmented); `renders/hero/teaching_lifecycle.png` / `renders/hero/therapeutic_pathway.png` unchanged; web `03` clips three fibres; web labels/UI occlude subject in `01`, `02`, `03`, `04`, `05`, `06`, `07`, `08`, `13`; mobile `11`, `12`, `15` hide it. |
| High-quality 16:9 1920x1080 Cycles CPU hero renders exist for all key plates or documented omission | **PASS** | `qa/render_manifest.json`: 8 hero entries, 1920x1080, 64 spp, CYCLES/CPU, all `ok: true`; `renders/hero/*.png` all 1920x1080. |
| No washed-out, black, corrupted, noisy or denoiser-smeared images | **PARTIAL** | No corruption or noise; but `exploded_molecular` is very dark (mean 55.9/255; manifest pixelMean 0.1589) and web `06` is darker still; web `09` is blown out white. |
| Visual language consistent between shots | **PARTIAL** | Palette is consistent (rose tissue, olive/teal biofilm, chalk-blue protein, amber DNA, warm portal, cool nozzle). But the organic shots now look rough/coral while the pathway/teaching shots remain flat studio schematics; the web biofilm is paler than the render. |

### E. Web fidelity - **PARTIAL**

| Criterion | Result | Evidence and reasoning |
|---|---|---|
| Web materials visibly preserve more of the Blender look via documented means | **PARTIAL** | `src/scene/materialLibrary.ts` (new), 60 specs + 3 context overrides, 53 source instances -> 49 shared `MeshPhysicalMaterial`, 0 unmapped; `COLOR_0` on five rod meshes in the final biofilm GLB; `docs/screenshots/05` and `03` show the granular capsid; `preview-verification.json` records tier `high`. But the final web biofilm is paler than baseline (`02`: 138.0 -> 153.3 viewport luminance; Blender 76.9), EPS is barely visible, and pathway/teaching are unchanged. `web_material_audit.md` still describes the pre-final state (public/assets "not overwritten", COLOR_0 "not yet in public/assets", point-cloud candidate) and is stale relative to the final tree. |
| Web performance acceptable on target Adreno-class browser | **PASS** | `web_material_audit.md` §5: all normal views 60.0-60.4 fps; worst-case `outer_membrane` inspection 41.7 -> 34.5 fps (-17%) at high tier, 35.2 reduced; `preview-verification.json`: 51.8 fps, 533 frames, `ANGLE (Qualcomm Adreno X1-45 ... D3D11)`; main JS 168.22 -> 192.87 kB (gzip 50.99 -> 57.04). |
| All existing camera/navigation/timeline/isolate/resistance/biofilm/inspection/labels/theme/evidence/mobile/fallback behaviours work | **PASS** | `qa/e2e_final.log`: 22 passed, 2 skipped (desktop skips the mobile-only test at line 28; mobile skips the desktop-only orbit test at line 32). `qa/e2e_refinement.log` same. Visual captures show rail, presets, inspector, evidence drawer, light theme, mobile layout present. Caveat: behaviour works while visual framing is poor on mobile. |
| No WebGL context errors, missing GLBs, unhandled console errors or failed asset requests | **PASS** | `docs/screenshots/capture-report.json`: all 5 assets `loaded`, `source: glb`; logs contain only 5 `console.warning` shader precision lines (X4122); no errors. `preview-verification.json`: `consoleErrors: []`, `pageErrors: []`, `failedRequests: []`, `outsideRequests: []`. |

### F. Science / privacy - **PARTIAL (hard fail on the last bullet)**

| Criterion | Result | Evidence and reasoning |
|---|---|---|
| LUZ19 vs BX004-A/personalised study separation explicit in UI and README | **PASS** | `docs/screenshots/10-clinical-evidence.png` and `14-light-clinical-evidence.png` show the separation statement; `README.md` lines 151-154; `shared/clinical_evidence.json` `headlineSeparation`; `preview-verification.json` `separationVisible: true`. |
| BX004-A correction dated 27 February 2026 cited and scope described accurately | **PASS** | `docs/SCIENCE.md` lines 165-190; `references/sources.md` lines 71-89; `shared/clinical_evidence.json` lines 29-37 and 56-62; `references/claim_ledger.json` lines 143-145; `ASSET_LICENSES.md` line 36. States Fig. 2 inclusion error, SCFM-27 -> SCFM-6, Fig. 2b-d/Supplementary Fig. 1/Supplementary Data 4 amended, publisher says results and conclusions not affected. |
| No unsupported mechanistic or efficacy claims | **PASS** | Evidence drawer frames the trial evidence as "Early-stage, exploratory / Small studies do not establish universal efficacy"; disclaimer on the pathway board ("Specialist-led pathway. Not self-service therapy selection. No doses or protocols shown."); no doses, device settings or protocols appear in any inspected image or text. |
| No local absolute Windows paths, user-profile names or credentials in the current public working tree | **FAIL** | 0 credential values (`privacy_scan.json`), but `git grep` finds the local profile path in **69 tracked files**, including `docs/screenshots/capture-report.json`, `qa/render_manifest.json`, `qa/export_manifest.json`, `qa/scene_validation.json` and `qa/blender_logs/*.log`. All **26 render PNGs** (10 before, 8 hero, 8 standard) embed `File = C:\Users\<profile>\<workspace>\...\project\phage_frontier.blend` (plus Date/RenderTime) in PNG text chunks; `scripts/strip_png_metadata.py` exists but has not been applied to the final renders. New untracked QA files also contain paths. History has not been rewritten (`privacy_scan.md` line 19). |

### G. QA - **PASS (with documentation-quality caveats)**

| Criterion | Result | Evidence and reasoning |
|---|---|---|
| Blender validation zero failures, zero unexplained warnings | **PASS** | `qa/visual_refinement/final_validate.log` / `qa/scene_validation.json`: 52 checks, 52 passed, 0 failed, 0 warnings, `ok: true` (blend `114ab2fc...`, 51,901,391 B). |
| All existing automated unit tests pass | **PASS** | Independently ran `bun run --bun test`: 6 files, **193 passed**. `bun run --bun typecheck`: exit 0. |
| Existing E2E tests pass or skips specifically explained | **PASS** | `qa/e2e_final.log`: 22 passed, 2 skipped, 1.4 min; the two skips are the intentional project-specific tests (desktop skips the mobile-only layout test; mobile skips the desktop-only orbit-drag test). Not relabelled as passes. |
| GLB manifest validation passes | **PASS** | Independently ran `node scripts/validate-manifest.mjs`: `MANIFEST VALID (5 zones, 48832936 bytes)`; 48,832,936 B vs baseline 36,465,996 B (+34%). |
| New render manifests match current .blend SHA and current exported GLBs | **PASS** | `qa/render_manifest.json`: 16 entries, every `blendSha256 = 114ab2fc5a5c38649e1beb2fcb8d57af6ef0eaacf3781c7db59ca9af07c7f632`, matching `project/phage_frontier.blend`; entries match file sizes and mtimes. `public/assets/manifest.json` `sourceSha256` is the same. Caveat: `README.md` line 95 and `docs/QA.md` lines 83-140 still quote the baseline totals (2,974,004 tris / 36,465,996 bytes). |
| At least two documented visual critique/refinement cycles after baseline | **PASS** | `qa/visual_refinement/critique_cycles.md` (created 19:04 on 2026-12-25) documents 6 cycles with dates, images, settings, defects, changes, results, remaining issues and reviewers. Caveat: the file was created after the final renders and after my review had begun; it originally referenced a close-up path that was moved into place; `qa/visual_refinement/final_acceptance.md` referenced at its end did not exist when I checked at 19:12. |

Additional section 13 requirement: "The QA agent must inspect at least one airway wide shot, one airway/mucosa close-up, one biofilm close-up, one LUZ19 portrait, one docking view, one envelope cross-section, one therapeutic pathway frame and one mobile browser capture." I inspected all of these (see section 2 and 3).

---

## 6. What visibly improved vs baseline

| Area | Before | After | Improvement |
|---|---|---|---|
| Capsid surface | `renders/before/hero_phage_portrait.png` - cluster of smooth pebbles | `renders/hero/phage_portrait.png` - solid, fine-grained heavy-atom surface | **Yes** (beads gone; still crumbly, no capsomer hierarchy) |
| Fibres | `renders/before/hero_phage_portrait.png` - thick cream cables crossing frame | `renders/hero/phage_portrait.png` - six thin traceable fibres | **Yes** (top margin tight; web 03 clips) |
| Capsid prominence | ~28% of hero height in baseline (visual estimate) | ~32% of hero height, within the 30-45% target at the low end | **Modest** |
| Envelope cross-section | `renders/before/standard_envelope_cross_section.png` - pebble capsid, thick fibres, sparse cytoplasm | `renders/hero/envelope_cross_section.png` - porous cut rim, DNA coil, pink core, layered rim, more cytoplasm; better 720p counterpart | **Yes** (new scale-label collision; plastic DNA) |
| Biofilm | `renders/before/standard_biofilm_surface.png` - 120 glossy capsules, metaball domes, one filament class | `renders/hero/biofilm_surface.png` / `renders/standard/biofilm_surface.png` - 252 rods, per-rod olive/teal variation, channels, warm flagella vs cool pili, gel puddles | **Partial** (rods still capsules; EPS not a network) |
| Airway | `renders/before/hero_airway_overview.png` - flat cream slab, 15.2% plaque, 33.0% near-background | `renders/hero/airway_overview.png` - mottled/ridged mucus with strands, 20.5% plaque, 17.8% near-background | **Partial** (still flat sheet; beaded plaque; close-up exposes defects) |
| Exploded molecular | `renders/before/standard_exploded_molecular.png` - mean 63.1/255, pebble halves, thick cables | `renders/hero/exploded_molecular.png` - granular surface, thinner fibres, but mean 55.9/255 and narrower subject | **Weak / composition not improved** |
| Therapeutic pathway | `renders/before/standard_therapeutic_pathway.png` | `renders/standard/therapeutic_pathway.png` - **0 pixels changed** | **None** |
| Teaching lifecycle | `renders/before/standard_teaching_lifecycle.png` | `renders/standard/teaching_lifecycle.png` - **0 pixels changed**; hero is the same plain schematic at 1920x1080 | **None** |
| Web molecular look | `web_materials/before_head/03-phage-portrait.png` - pebble capsid, thick fibres | `docs/screenshots/03-phage-portrait.png`, `05`, `13` - solid granular capsid, thinner fibres | **Yes** (labels/occlusion and 03 clipping) |
| Web biofilm look | `web_materials/before_head/02-biofilm-surface.png` - dark grey-green capsules + many white pili lines | `docs/screenshots/02-biofilm-surface.png` - more rods, thinner strands, subtle tints; but paler | **Mixed** (paler; EPS still invisible) |

---

## 7. Blockers vs acceptable remaining limitations

### 7.1 Blockers (must be fixed before acceptance)

1. **B1 - Two "refined" standard plates are unchanged.** `renders/standard/therapeutic_pathway.png` and `renders/standard/teaching_lifecycle.png` are pixel-identical to `renders/before/standard_*.png` (0 pixels changed; mean abs diff 0.000), even though the manifest records new 58.6 s / 62.3 s renders at 18:01 / 18:02. The hero versions are the same unchanged scenes at 1920x1080. Master prompt section 3 ("must show visible, measurable improvement") and the baseline audit's defects #5/#6 are unmet for these two shots.
2. **B2 - Airway/mucosa close-up is not acceptable.** `renders/closeups/airway_mucosa.png` shows bead-like ovoid cells on a flat green sheet with saw-tooth/stair-stepped base and halo edges. This is the only close-up of the airway/mucosa required by section 13.
3. **B3 - Receptor docking still fails its purpose.** `renders/hero/receptor_docking.png` and `renders/standard/receptor_docking.png`: virion ~10% of width, huge empty dark/membrane areas, no visible fibre-tip/pilus engagement. `art_direction.md` explicitly asks to show engaged fibre tips at the docked state.
4. **B4 - Web `03-phage-portrait` clips three fibres at the top edge** (`docs/screenshots/03-phage-portrait.png`: non-background pixels at y=0 in x 387-403, 733-745, 1070-1086) and the capsid begins at y~34 under the header. Violates "no clipped ... fibre tips" and "no accidental cropping".
5. **B5 - Labels/UI occlude the biological subject in web captures.** `03`, `04`, `05`, `06`, `07`, `08`, `13` labels over the named structures; `07` paragraph text over the board title, rail/button over tile 1, inspector over tile 5 and evidence card. `art_direction.md`: "no labels covering the biological subject at its preset"; master prompt prohibits "accidental foreground occlusion or unreadable labels".
6. **B6 - Mobile web captures hide the subject.** `docs/screenshots/11-mobile-airway.png` and `15-mobile-light-airway.png`: the plaque is not visible at all; only a blank mucus strip between chrome; the bottom sheet is clipped ("Receptor..."). `12-mobile-docking.png`: labels cover the virion and one label is clipped at the right edge.
7. **B7 - Privacy is not sanitized.** Local absolute Windows paths / profile name remain in 69 tracked files and in PNG text chunks of all 26 render PNGs (including the final hero/standard renders); `scripts/strip_png_metadata.py` exists but was not applied; the privacy scan documents the mapping but did not apply it, and history is untouched. Criterion F's final bullet is a hard fail.
8. **B8 - "Production" web captures are not production.** `docs/screenshots/capture-report.json` says `baseUrl: "http://localhost:4173"` (captured 2026-12-25T12:47:03Z); `qa/live-production.json` (2026-12-24T23:34:31Z) still reports baseline triangle counts (airway 404,468; biofilm 184,632; molecular 2,018,056). There is no evidence the refined build was deployed or verified at the live URL. Either deploy and re-capture from the live URL, or state clearly these are local preview captures and that live production is baseline.
9. **B9 - `web_material_audit.md` is stale and contradicts the final state.** It says `public/assets/` was deliberately not overwritten (line 90), that `COLOR_0` tints are "not yet in `public/assets/biofilm.glb`" (line 402), and that the candidate molecular GLB renders as point clouds (line 404 / §7.5). In the current tree, `public/assets` has been overwritten (48,832,936 B), `biofilm.glb` carries `COLOR_0`, and `docs/screenshots/03/05` are solid. This must be corrected or clearly marked superseded so it is not read as the final audit.

### 7.2 Major but arguably non-blocking (should be fixed, can be accepted with reservations if the above are fixed)

- **M1 - Capsid surface identity.** It is no longer beads, but the fine crumbly/lichen texture has no icosahedral or capsomer structure and the gp48/gp47 decoration knobs are not distinguishable as knobs. A slightly smoother, more regular capsomer-scale relief (and distinct decoration) would satisfy "coherent protein assembly".
- **M2 - Hero portrait top margin.** Top-centre fibre tip at y=32 of 1080 (3.0%) - inside frame, not a safe margin.
- **M3 - `20 nm` scale label occluded** by a floating white cytoplasm sphere in `renders/hero/envelope_cross_section.png` and `renders/standard/envelope_cross_section.png` (reads "20 nn"; right tick hidden).
- **M4 - Exploded molecular** is too dark (mean 55.9/255) and too narrow (subject ~15-20% of frame width); lower stack is hidden behind the web dock in `06`.
- **M5 - Pathway text** remains unreadable at 720p and very small/smeared at 1080p and in the web viewer.
- **M6 - Web biofilm is paler than baseline** and far from the Cycles look; EPS invisible. `web_materials` evidence for the final capture (beyond `capture-report.json`) is missing.
- **M7 - Biofilm rods** remain smooth capsules; EPS remains flat glossy puddles rather than an interconnected hydrated network.
- **M8 - Teaching lifecycle** still has no visible progeny release at `lytic_u=0.95`; the cell is a featureless capsule.
- **M9 - README.md line 95 and docs/QA.md lines 83-140** quote baseline asset totals (2,974,004 triangles / 36,465,996 bytes; molecular 2,018,056 tris; total manifest 36,465,996 bytes) instead of the current 4,333,514 triangles / 48,832,936 bytes.

### 7.3 Acceptable remaining limitations (documented honestly, not blockers by themselves)

- **L1 - glTF cannot carry Blender procedural shaders, SSS, coat, micro-bump or real transmission.** Documented in `web_material_audit.md` §7, `art_direction.md`, `public/assets/manifest.json` notes. The runtime uses `MeshPhysicalMaterial` approximations and alpha blend for gels; `KHR_materials_transmission` is deliberately off for performance.
- **L2 - Capsid surface is a heavy-atom-derived visual surface at resolution 0.022 with 4 smoothing iterations and decimation, not an Msms/rolling-probe atomic surface.** Documented in `critique_cycles.md`; no ribbon representation.
- **L3 - Fibres are conceptual curves** (no deposited atomic fibre coordinates); stated in the UI caption and provenance. Type IV pili are illustrative.
- **L4 - Worst-case inspection frame rate** (1,440 draw calls) drops from 41.7 to 34.5 fps (high tier) / 35.2 (reduced); normal views 60 fps. Documented.
- **L5 - `reduced` material tier** (auto-selected on software WebGL / low memory / <4 cores) disables clearcoat and sheen; documented in `web_material_audit.md` §2.3 and `web_materials/exporter/auto_tier_swiftshader.json`. The final `docs/screenshots` captures are `high` tier (`softwareGL: false`); I did not visually review the `reduced` tier beyond the audit's report and its `reduced/` PNGs listing.
- **L6 - `pathway.glb` and `teaching.glb` are unchanged from baseline** (same SHA / size). This is only acceptable if the team explicitly declares those two views were judged already acceptable and does not claim they were refined. Given the baseline audit named both as defects, I treat this as blocker B1 rather than an acceptable limitation.
- **L7 - No 3D textures or UVs, no per-pixel roughness variation on membranes**; documented.

---

## 8. Additional factual findings and discrepancies

### 8.1 Pixel-level before/after comparison (standard 1280x720 plates)

| View | mean abs diff (0-255) | pixels changed >8/255 | pixels changed >32/255 | mean luminance before -> after |
|---|---:|---:|---:|---|
| airway_overview | 12.254 | 56.801% | 18.343% | 78.77 -> 76.44 |
| biofilm_surface | 31.843 | 89.662% | 52.094% | 74.00 -> 73.14 |
| phage_portrait | 20.427 | 31.364% | 16.447% | 122.00 -> 114.10 |
| receptor_docking | 16.243 | 24.161% | 12.834% | 95.11 -> 100.41 |
| envelope_cross_section | 11.601 | 16.876% | 11.847% | 94.48 -> 89.19 |
| exploded_molecular | 7.485 | 7.403% | 5.785% | 63.06 -> 56.01 |
| therapeutic_pathway | **0.000** | **0.000%** | **0.000%** | 71.11 -> 71.11 |
| teaching_lifecycle | **0.000** | **0.000%** | **0.000%** | 51.63 -> 51.63 |

`renders/standard/therapeutic_pathway.png` and `renders/standard/teaching_lifecycle.png` have different file SHA-256 values from their `renders/before/standard_*` counterparts, but their decoded RGB pixels are identical (0 differing pixels); the byte difference is file encoding/metadata, not image content. This is consistent with the scene for those two views not having been changed.

### 8.2 Hero plate luminance (mean of 0-255 RGB)

airway 76.31, biofilm 73.09, phage_portrait 114.01, receptor_docking 100.36, envelope_cross_section 89.00, exploded_molecular **55.88**, therapeutic_pathway 70.91, teaching_lifecycle 51.61.

### 8.3 Final asset state (independent manifest validation)

- `project/phage_frontier.blend`: 51,901,391 B, SHA-256 `114ab2fc5a5c38649e1beb2fcb8d57af6ef0eaacf3781c7db59ca9af07c7f632`.
- Final GLBs: airway 12,181,632 B / 692,838 tris; biofilm 10,702,952 B / 532,272 tris; molecular 17,243,364 B / 2,741,556 tris; pathway 8,496,932 B / 348,768 tris; teaching 208,056 B / 18,080 tris. **Total 48,832,936 B / 4,333,514 tris** (baseline 36,465,996 B / 2,974,004 tris).
- `qa/render_manifest.json`: hero total 1,624.4 s; standard total 1,191.8 s; all 16 entries `blendSha256 = 114ab2fc...`.
- Close-up `renders/closeups/airway_mucosa.png`: 1280x720, 36 spp, 542.71 s, peak 1354.2 MB (log `qa/visual_refinement/airway_closeup_render.log`).
- `qa/visual_refinement/final_render_hero.log` and `final_render_standard.log` each contain one Cycles startup warning, `WARNING CUEW initialization failed: Error opening the library`; every view still rendered `ok=True` and both runs exited 0 (`DONE views=8 failed=0`). This is an environment/library warning, not an image defect, and it also appears in the baseline logs.

### 8.4 Privacy specifics

- `qa/visual_refinement/privacy_scan.json` (`generatedAt 2026-12-25T16:13:21+05:30`): `privacyHits: 1456`, `filesWithFindings: 83` (73 text, 10 binary), `credentialValueHits: 0`, `credentialNameReferenceHits: 1`, `realCredentialsFound: false`, `history.historyRewritten: false`, `history.sensitivePathStringsInEarlierCommits: true`. It is a diagnosis, not a fix.
- `git grep -l` for the local Windows profile path / profile-name pattern on the current tracked tree: **69 files** (including `docs/screenshots/capture-report.json`, `qa/render_manifest.json`, `qa/export_manifest.json`, `qa/scene_validation.json`, `qa/blockout_renders.json`, `qa/blender_logs/*.log`, `qa/hero_render_batch.log`, `qa/standard_render_batch*.log`).
- PNG text chunks in all 10 baseline + 8 hero + 8 standard PNGs: `File = C:\Users\<profile>\<workspace>\<run>\phage-frontier\project\phage_frontier.blend`, plus Date/Time/Camera/RenderTime. `docs/screenshots/*.png` are clean (no text chunks).
- `scripts/strip_png_metadata.py` (created 17:51) is intended to strip these from `renders/`, `docs/screenshots/`, `qa/visual_refinement/`; its target list includes `renders/`, so it appears not to have been run after the final renders.

### 8.5 Web capture provenance and doc staleness

- `docs/screenshots/capture-report.json`: `capturedAt 2026-12-25T12:47:03.007Z`, `baseUrl http://localhost:4173`; records absolute local `file` paths for all 15 captures (privacy hits). All 5 GLBs loaded.
- `qa/live-production.json`: `verifiedAt 2026-12-24T23:34:31.196Z`, URL `https://phage-frontier.vercel.app`, `assetStatus "AIRWAY.GLB · 404,468 TRIS"` - baseline assets, not refined.
- `qa/visual_refinement/web_materials/summary.json`: generated 11:39Z, labels only `before_head`, `after`, `after_vertex`, `reduced`; it does not include the final docs captures.
- `qa/visual_refinement/web_material_audit.md`: final code claims still mixed with pre-final state (see B9).
- `qa/visual_refinement/critique_cycles.md`: created 19:04; 6 cycles; references `renders/closeups/airway_mucosa.png` (present) and `qa/visual_refinement/final_acceptance.md` (not present at 19:12).
- `README.md` line 95 and `docs/QA.md` lines 83-140: baseline asset totals.

---

## 9. What would change the verdict

The verdict would move to **ACCEPT WITH RESERVATIONS** if, at minimum:

1. B7: `scripts/strip_png_metadata.py` is run on the final PNGs and tracked-file paths are sanitised; `capture-report.json`, `qa/render_manifest.json`, `qa/export_manifest.json`, `qa/scene_validation.json` and logs contain no local profile path (and the scan is re-run after the final renders).
2. B1: either the pathway and teaching scenes are actually refined and re-rendered (with legible tile text and a less featureless teaching cell, or a documented decision that they are intentionally unchanged), and the docs no longer imply they were refined.
3. B2: the airway/mucosa close-up is re-done so the plaque reads as rods in a hydrated matrix, without stair-stepped base/halo edges.
4. B3: receptor docking is re-framed so the virion is a clear primary subject and at least one fibre tip is visibly engaged with a type IV pilus; remove the empty half-frame.
5. B4-B6: web captures are re-taken with the primary subject not clipped, not covered by labels, and visible on mobile; the dark `03` preset should fit all six fibres; the mobile airway should show the plaque.
6. B8: capture from the deployed site (or explicitly label the shots as local preview) and update `web_material_audit.md`/README/docs to the final asset state.

The science/evidence work and the QA infrastructure are strong enough to keep; the capsid surface work is a real improvement worth keeping, with a request to tame the crumbly roughness and differentiate the decoration knobs.
