# Visual Refinement Baseline Audit

Audited: 2026-12-25, on branch `refine/phage-frontier-visual-quality`, before
any visual-refinement edits.

Baseline commit: `6a0f6aa3dc7bc13fd4b834b68229c7c6fdf82104` (`main`).
Baseline backup: the sibling `visual_refinement_baseline_backup_20261225`
directory outside the repository (86.9 MB: `.blend`, five GLBs, manifests, hero
+ standard renders, 15 web screenshots).

## 1. Baseline source state

| Item | Measured value |
|---|---|
| Native Blender source | `project/phage_frontier.blend` |
| Blend bytes | 35,130,522 |
| Blend SHA-256 | `fd6480ee659e2364965ad19841e4ef367c5c05efda2a28a3115d2e4fea7de8f6` |
| Blender | 5.3.1, build `6dba84d904e6`, native ARM64, bundled Python 3.13.13 / NumPy 2.3.4 |
| Renderer | Cycles CPU + OpenImageDenoise; no Adreno GPU compute device exposed |
| Render manifest | 10 entries, every entry records `blendSha256 = fd6480ee...` (no stale render mismatch) |
| GLBs | 5 zones, 36,465,996 bytes, 2,974,004 triangles, manifest valid |
| Web capture | `docs/screenshots/capture-report.json`, live `https://phage-frontier.vercel.app`, 15 shots at 1440x900 / 390x844 |

## 2. Image-by-image critique of the baseline renders

The PNGs were opened with the image tool and inspected directly.

### `renders/hero/airway_overview.png` - 1920x1080, 64 spp, 1449.5 s, 1948.3 MB, 1,883,696 bytes

Strong: tissue rose/wet colour is attractive, the layered wall edge and
translucent mucus catch credible speculars, and the 0.5 mm scale bar is clear.

Defects: the mucus wall dominates as a large smooth brown-cream slab; the
infection focus is an undersized green clump (roughly 12% of image width);
top-left is a large black void; the cilia fringe reads as tiny dots rather than
a ciliated lining. It is a clean illustration but not a convincing living airway
cutaway.

### `renders/hero/phage_portrait.png` - 1920x1080, 64 spp, 387.1 s, 2054.9 MB, 1,869,304 bytes

Strong: the 780-subunit icosahedral capsid, decoration knobs, short tail and
six fibres are all present; the cream/ice palette is restrained and the intact
membrane context is readable.

Defects: the capsid reads as a cluster of rounded pebbles because each of the
28 prototypes is a smoothed CA-only metaball shell. The fibres are thick
foreground cables, several cross the lower frame and compete with the capsid.
The capsid occupies only about a quarter of the image height. The portal,
adaptor, core and nozzle are too small to inspect.

### `renders/standard/biofilm_surface.png` - 1280x720, 36 spp, 191.3 s, 1298.7 MB, 1,015,586 bytes

Strong: five depth-separated colonies, a curved substratum, and a clear dark
background; the olive/teal shift differentiates it from a generic medical
illustration.

Defects: the rods are inflated glossy capsules; EPS is mostly rounded metaball
domes plus thin cream noodles. The image lacks open fluid channels, matrix
thickness gradients and hydrated sheets/bridges. Flagella and type IV pili are
the same pale thin line class and are not semantically distinguishable. It
reads as a stylised gel model, not a heterogeneous biofilm.

### `renders/standard/receptor_docking.png` - 1280x720, 36 spp, 126.0 s, 1490.3 MB, 805,745 bytes

Strong: the virion sits above the bacterial surface with fibres splayed and
secretin/pilus structures below.

Defects: the virion is small; giant pale pili cross the foreground like cables
and obscure the docking region. The capsid surface is still pebbly, and the
relationship between individual fibre tips and the engaged pili is hard to
read at presentation size.

### `renders/standard/envelope_cross_section.png` - 1280x720, 36 spp, 217.2 s, 1504.2 MB, 943,990 bytes

Strong: this is the best baseline molecular plate. The cut capsid, DNA coil,
core stack, layered envelope rim (green OM, pale periplasm/PG, inner rim) and
core channel/DNA strand are all legible, and the scale bar is unobtrusive.

Defects: the capsid still has the CA-metaball pebble look; several foreground
fibres are thick and cross the right side; the exposed cytoplasm is sparse.

### `renders/standard/exploded_molecular.png` - 1280x720, 36 spp, 61.9 s, 1490.3 MB, 865,319 bytes

Strong: the exploded concept reads immediately: split capsid halves, DNA coil,
portal/adaptor/core/tail stack, and projecting fibres.

Defects: the frame is dark (pixel mean 0.190) with a large empty lower-left
region; the capsid halves read like sponge or coral; fibres are thick cables.
Only the left half of the plate carries the subject.

### `renders/standard/therapeutic_pathway.png` - 1280x720, 36 spp, 78.9 s, 1490.3 MB, 779,618 bytes

Strong: the five-step board, conceptual susceptibility plate, model-vs-evidence
card and disclaimer are all present and correctly separated. No doses or
protocols appear.

Defects: the step-tile text is only about 8-10 px at 720p, the board has a
large flat dark area above it, and the live web inspector panel covers the
right-hand tiles unless collapsed. Lighting is flat compared with the organic
zones.

### `renders/standard/teaching_lifecycle.png` - 1280x720, 36 spp, 85.1 s, 1280.6 MB, 823,863 bytes

Strong: the separate teaching cell is clearly separated from LUZ19, the envelope
opens into two halves, and small progeny/phages are visible around it with the
explicit conceptual framing in the UI.

Defects: the cell surface is a smooth pale capsule; the interior is sparse dots;
the image is a schematic rather than a richly informative teaching cell. It is
acceptable as a conceptual diagram but weak as a hero still.

## 3. Web screenshot baseline (15 captures, all real GLBs)

| Capture | Size | Bytes | Theme | Camera |
|---|---:|---:|---|---|
| 01-airway-overview | 1440x900 | 641,568 | dark | airway_overview |
| 02-biofilm-surface | 1440x900 | 759,584 | dark | biofilm_surface |
| 03-phage-portrait | 1440x900 | 757,267 | dark | phage_portrait |
| 04-receptor-docking | 1440x900 | 586,406 | dark | receptor_docking |
| 05-envelope-cross-section | 1440x900 | 757,285 | dark | envelope_cross_section |
| 06-exploded-molecular | 1440x900 | 514,853 | dark | exploded_molecular |
| 07-therapeutic-pathway | 1440x900 | 513,807 | dark | therapeutic_pathway |
| 08-teaching-lifecycle | 1440x900 | 541,418 | dark | teaching_lifecycle |
| 09-inspection-capsid | 1440x900 | 648,383 | dark | phage_portrait |
| 10-clinical-evidence | 1440x900 | 457,158 | dark | phage_portrait |
| 11-mobile-airway | 390x844 | 228,711 | dark | airway_overview |
| 12-mobile-docking | 390x844 | 207,817 | dark | receptor_docking |
| 13-light-phage-portrait | 1440x900 | 723,737 | light | phage_portrait |
| 14-light-clinical-evidence | 1440x900 | 510,836 | light | phage_portrait |
| 15-mobile-light-airway | 390x844 | 192,265 | light | airway_overview |

The web app is functional and well-composed at the shell level: masthead,
camera rail, inspector, evidence drawer and light/dark theme all work, and all
five GLBs load from real Blender exports. The weakness is material fidelity:
compared with the Cycles renders the web objects are chalky and pale, with no
micro-surface response, no subsurface warmth, and no per-rod biofilm tint.
Biofilm rods and pili merge into smooth pale shapes; the airway is a pink tube;
the phage capsid reads as a lumpy pale sphere. The right inspector covers part
of the pathway board, and some projected labels sit over the virion at the
receptor-docking preset.

## 4. Baseline Ergonomic and Functional Evidence

- Unit suite: 6 files / 193 tests passed.
- E2E: 24 tests, 22 passed + 2 project skips, 41.6 s on the Adreno laptop.
- Blender validation: 52/52 checks, 0 warnings.
- Manifest validation: MANIFEST VALID (5 zones, 36,465,996 bytes).
- Dependency audits: zero vulnerabilities.

## 5. Strong points that must be preserved

- The verified LUZ19 stoichiometry and spatial assembly: 420 gp32 + 240 gp48 +
  120 gp47 = 780 capsid subunits; 12 gp30 portal; 12 gp33 adaptor; 8 gp35 +
  8 gp36 + 4 gp37 core; 6 gp34 + 18 gp38 + 6 gp29 short tail; six fibres;
  43,548 bp dsDNA. No T4 contractile sheath.
- The scientific evidence separation: LUZ19 is the structural model only, not
  the phage used in BX004-A or the Chan et al. personalised series; human cells
  are never hosts; no doses or wet-lab protocols.
- The observatory UI, evidence drawer, deterministic docking, separate lytic
  teaching sequence, scale navigator, inspection, theme support and mobile
  layout.
- The reproducible Blender task runner, atomic safe renders, GLB manifest and
  hash validation, 193 unit tests and CI smoke.

## 6. Concrete defects to fix

### Camera / framing

1. `phage_portrait`: capsid too small and foreground fibres too dominant;
   increase lens/reduce perspective distortion, thin fibres, and frame the full
   capsid + short tail + all six fibre trajectories.
2. `receptor_docking`: virion too small, giant pili cross the foreground; thin
   and shorten the pili, reframe on the virion/pilus interface.
3. `airway_overview`: plaque too small, flat mucus slab and large empty void;
   enlarge and localise the infection focus, add mucus variation, improve
   ciliary fringe and cutaway readability.
4. `exploded_molecular`: too dark and left-heavy; shift/reframe and preserve the
   readable component stack.
5. `therapeutic_pathway`: tile text is too small; web inspector occludes the
   board at the desktop preset.
6. `teaching_lifecycle`: too plain; keep conceptual but improve cell, interior
   and progeny readability.

### Geometry and materials

1. LUZ19 prototypes use CA-only metaballs with oversized radii. Replace with
   deposited heavy-atom-derived protein surfaces (element-aware radii) while
   preserving the instance transforms and group mapping.
2. Biofilm rods are smooth capsules and EPS is rounded metaball domes; replace
   with varied rods, an interconnected hydrated EPS network, sheets/strands and
   open channels; separate pili from flagella.
3. Airway mucus is a flat slab and cilia are mostly invisible at macro scale;
   add thickness variation, hydrated material response and a believable
   localised plaque.

### Browser vs Blender

1. glTF cannot carry Blender procedural node graphs, SSS, coat, micro-bump,
   haze, DOF or drivers; the runtime currently uses the flattened export only.
2. Biofilm `Col` vertex tints are not exported.
3. No runtime material library to differentiate protein, membrane, mucus, EPS,
   DNA and rod surfaces.
4. All five GLBs preload quickly on this laptop; the initial 2.97M-triangle
   total must remain bounded while fidelity is raised.

### Performance constraints

- 16 GB RAM, Adreno X1-45, 2-core Vercel/CI software WebGL. Cycles CPU is the
  only path-traced renderer and is slow: baseline standard airway 508.6 s,
  hero airway 1449.5 s, hero phage portrait 387.1 s. Keep prototype meshes
  shared/instanced and bound new triangle counts.
- EEVEE Vulkan is disqualified (bleached frames); EEVEE OpenGL is preview-only.

## 7. Baseline verdict

The baseline is a working, scientifically disciplined exhibit, but it does not
meet the requested visual standard: the LUZ19 capsid reads as pebbly
CA-metaballs, the biofilm reads as glossy capsules in metaball gel, the airway
is mostly a flat mucus slab with a tiny infection focus, and the web viewer
loses most of the Blender material character. The refinement must improve the
actual surface representations and material response, not merely hue or
saturation.
