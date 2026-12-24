# THE PHAGE FRONTIER

**A Living Journey Through Targeted Bacterial Therapy**

![THE PHAGE FRONTIER - airway overview](renders/hero/airway_overview.png)

[Live exhibit](https://phage-frontier.vercel.app) · [Source on GitHub](https://github.com/devtechedge/phage-frontier)

A scientifically grounded, interactive Blender 5.3.1 and Three.js exhibition on
bacteriophage therapy for bacterial disease. The journey begins in a human
bronchial airway affected by *Pseudomonas aeruginosa*, descends through a
biofilm, and arrives at the molecular contact between the short-tailed phage
**LUZ19** and a Gram-negative bacterial envelope. A separate specialist-led
therapeutic pathway places the mechanism in its honest clinical context.

> **Structural model / clinical evidence:** LUZ19 is used only as the molecular
> structural reference. It was **not** the phage cocktail used in the BX004-A
> trial or in the personalised inhaled studies summarised here.
>
> This is an educational mechanistic model, not medical advice and not a
> treatment recommendation. It deliberately omits doses, nebuliser settings,
> manufacturing steps, culture protocols and genetic-engineering instructions.

## The four-scale journey

| Stop | Scale | What the visitor sees |
|---|---|---|
| **Airway** | 1 Blender unit = 0.1 mm | Cutaway bronchial lumen with ciliated epithelium, goblet cells, mucus blanket, a localised *P. aeruginosa* biofilm plaque, carrier microdroplets and immune sentinels. |
| **Biofilm** | 1 unit = 100 nm | *P. aeruginosa* rod microcolonies in a heterogeneous EPS matrix with interstitial channels, flagella and type IV pili. |
| **Bacterium / virion** | 1 unit = 10 nm | A Gram-negative envelope (outer membrane, periplasm, peptidoglycan, inner membrane), type IV pili, and the LUZ19 virion at true 1:1 relative scale. |
| **Pathway** | Schematic | The five-step specialist-led pathway and a conceptual isolate-susceptibility field, clearly labelled as schematic rather than to physical scale. |

## The hero: LUZ19 from measured cryo-EM geometry

LUZ19 is a short-tailed, strictly lytic *P. aeruginosa* phage in family
**Autoscriptoviridae**, subfamily *Krylovirinae*, genus *Phikmvvirus* (class
*Caudoviricetes*, order *Autographivirales*). The scene uses the 18 December 2026
*Communications Biology* report by Štefánik Sobotková et al. and seven CC0 RCSB
PDB coordinate entries to derive the assembly:

- 420 gp32 + 240 gp48 + 120 gp47 = **780 capsid subunits**; outer diameter
  **63.6-66.8 nm**
- dodecameric **gp30 portal**, dodecameric **gp33 adaptor**
- internal ejection core: octameric **gp36** and **gp35**, tetrameric **gp37**
- short non-contractile tail: hexameric **gp34** nozzle, 18-subunit **gp38**
  crown, hexameric **gp29** channel
- six flexible fibres and a **43,548 bp** dsDNA genome (GenBank `NC_010326.1`)
- **no T4-style contractile sheath and no invented long tail**

The modelled sequence follows the paper: distal fibres bind **type IV pili**,
the virion docks near polar pilus-polymerisation sites, the tail stays attached,
and ejected core proteins form a channel across the bacterial cell wall to
deliver the genome. Human airway cells are surrounding tissue, never phage
hosts.

The full structural, taxonomy and clinical source register, with DOIs and
explicit access limitations, is in [references/sources.md](references/sources.md)
and [docs/SCIENCE.md](docs/SCIENCE.md). Every claim carries a provenance class
in [references/claim_ledger.json](references/claim_ledger.json).

## Controls in the web exhibit

- **Eight camera presets:** Airway Overview, Biofilm Surface, Phage Portrait,
  Receptor Docking, Envelope Cross-section, LUZ19 Exploded and Cutaway,
  Therapeutic Pathway, and Lytic Lifecycle (Conceptual). Number keys 1-8 work
  on desktop.
- **Real orbit, zoom and pan:** drag to orbit, wheel to zoom, right-drag to pan;
  **Return to Story** re-frames the active preset.
- **Scale navigator:** Airway → Biofilm → Bacterium → Virion → Pathway, with a
  live physical scale bar and unit label driven by camera distance and FOV.
- **Inspection mode:** 14 structures (capsid, decoration, portal, adaptor,
  core, nozzle, channel, fibres, DNA, pili, outer membrane, peptidoglycan,
  inner membrane, biofilm matrix). Selecting one isolates and highlights its
  real glTF meshes and shows a source-backed note.
- **Docking timeline:** play, pause, step, reset, speed, scrub, and a stage
  ticker for fibre search, pilus binding, polar docking, core-channel
  formation and genome delivery. The virion pose, DNA and core channel come
  from the same deterministic kinematics as the Blender drivers.
- **Compatible / non-compatible isolate:** a non-compatible isolate fails
  productive adsorption and drifts away; no docking or genome delivery occurs.
- **Receptor reduction (resistance):** the virion remains weakly tethered but
  polar docking and the productive channel are blocked. The caveat states that
  resistance does not universally make bacteria weaker or antibiotic-sensitive.
- **Biofilm barrier:** an illustrative matrix-density control changes modelled
  contact accessibility, labelled as a conceptual visualisation, not a
  predictive diffusion simulation.
- **Single phage / cocktail:** illustrative comparison toggle with the
  caveats that cocktail benefit is indication- and isolate-dependent.
- **Generic lytic-cycle mode:** separate teaching cell and timeline with
  adsorption, genome entry, replication/protein production, assembly, and
  lysis/release. It is explicitly labelled **not a time-resolved LUZ19 movie**.
- **Clinical evidence drawer:** seven sections read verbatim from
  `shared/clinical_evidence.json`: overview and separation, LUZ19 model,
  BX004-A, Chan et al., 2026 guideline and PK/PD, the five-step pathway, and
  caveats.
- **Labels, exploded view, notes and evidence drawers, keyboard shortcuts,
  reduced-motion support, mobile off-canvas inspection, loading progress and
  explicit error/fallback states.**

## Clinical context (short version)

- **BX004-A** (Weiner et al., *Nature Communications*, 1 July 2025, NCT05010577):
  Part 1 of a phase 1b/2a randomised, double-blind, placebo-controlled study;
  **9 adults** with CF randomised (**7 BX004-A, 2 placebo**) alongside standard
  inhaled antibiotics. The three phages are BMX-P1, BMX-P2 and BMX-P3 - none is
  LUZ19. Safety/tolerability were met; exploratory sputum signals varied by day
  and the sample is very small.
- **Personalised nebulised therapy** (Chan et al., *Nature Medicine*, 29 April
  2025): **9 adults** with CF, compassionate use with **no control group**,
  2-3 phage cocktails in 6 and single phage in 3. Reported median sputum burden
  change **10^4 CFU/mL** (P=0.006) and median ppFEV1 **+6 percentage points**
  (P=0.004), with concurrent/recent antibiotics and author-stated limitations.
  LUZ19 was not reported as a therapeutic phage here.
- **Consensus guideline** (Würstle et al., *Nature Medicine*, online 21 Sep 2026):
  AWMF/DGI framework, 20 societies/authorities and 18 international experts,
  over 60 recommendations. Access and regulation vary internationally.

## Blender production

**Verified on the target laptop:** Blender **5.3.1**, build `6dba84d904e6`,
PE machine `0xaa64` (native ARM64), executable
`C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`; bundled Python
3.13.13 and NumPy 2.3.4. Target hardware: ASUS Vivobook 16, Qualcomm Snapdragon
X, Adreno X1-45 integrated graphics, 16 GB RAM.

**Measured engine decision:** Cycles exposes only the Snapdragon CPU device on
this machine; CUDA/OptiX do not provide a GPU. EEVEE on Vulkan produced an
unreliable washed-out second frame (pixel mean 0.286 → 0.684 on an identical
scene), so it was disqualified. **Cycles CPU + OpenImageDenoise** is used for
path-traced stills. In the representative 104,644-triangle benchmark:

| Setting | Result |
|---|---|
| Cycles CPU 960x540, 32 spp, OIDN | 26.06 s, 2,070.3 MB peak |
| Cycles CPU 1920x1080, 64 spp, OIDN | 190.27 s (3 min 10 s) |
| EEVEE OpenGL 960x540, 32 TAA | 25.79 s cold / 11.01 s warm, consistent |
| EEVEE Vulkan 960x540, 32 TAA | 17.0 s (mean 0.2862) then 2.74 s (mean 0.6837, bleached) - rejected |

Full measurements are in [qa/hardware_benchmark.md](qa/hardware_benchmark.md) and
[qa/hardware_benchmark.json](qa/hardware_benchmark.json).

**Final scene:** 1,149 objects, 1,066 mesh objects, 28 non-destructive
metaball/protein templates, 8 cameras, 17 lights, 49 materials, 3370 driver
functions; 52/52 scene validation checks pass. The saved `.blend` is
`project/phage_frontier.blend`; a last-known-good copy is kept under
`qa/last_known_good/`.

### Regeneration commands

```powershell
python scripts/blender_task.py build
python scripts/blender_task.py validate
python scripts/blender_task.py render --views airway_overview,phage_portrait --profile hero
python scripts/blender_task.py render --views biofilm_surface,receptor_docking,envelope_cross_section,exploded_molecular,therapeutic_pathway,teaching_lifecycle --profile standard
python scripts/blender_task.py export
```

The exporter is read-only with respect to the `.blend`; it never overwrites the
native source with its temporary zone-local/material-flattened session.

### Final render evidence

All entries below were rendered from the final `.blend` (`fd6480ee…`) with
Cycles CPU + OIDN; the machine-readable manifest with commands and timestamps
is `qa/render_manifest.json`.

**Hero plates (1920x1080, 64 spp):**

| Camera | Time (s) | Peak MB | Pixel mean | Pixel std | Output |
|---|---:|---:|---:|---:|---|
| `airway_overview` | 1449.5 | 1948.3 | 0.379 | 0.231 | `renders/hero/airway_overview.png` |
| `phage_portrait` | 387.1 | 2054.9 | 0.454 | 0.302 | `renders/hero/phage_portrait.png` |

**Standard plates (1280x720, 36 spp):**

| Camera | Time (s) | Peak MB | Pixel mean | Pixel std | Output |
|---|---:|---:|---:|---:|---|
| `airway_overview` | 508.6 | 1368.4 | 0.380 | 0.232 | `renders/standard/airway_overview.png` |
| `biofilm_surface` | 191.3 | 1298.7 | 0.275 | 0.153 | `renders/standard/biofilm_surface.png` |
| `phage_portrait` | 175.2 | 1368.4 | 0.455 | 0.301 | `renders/standard/phage_portrait.png` |
| `receptor_docking` | 126.0 | 1490.3 | 0.344 | 0.307 | `renders/standard/receptor_docking.png` |
| `envelope_cross_section` | 217.2 | 1504.2 | 0.368 | 0.300 | `renders/standard/envelope_cross_section.png` |
| `exploded_molecular` | 61.9 | 1490.3 | 0.190 | 0.188 | `renders/standard/exploded_molecular.png` |
| `therapeutic_pathway` | 78.9 | 1490.3 | 0.250 | 0.260 | `renders/standard/therapeutic_pathway.png` |
| `teaching_lifecycle` | 85.1 | 1280.6 | 0.164 | 0.174 | `renders/standard/teaching_lifecycle.png` |

The native `.blend` uses full procedural materials, subsurface scattering,
transmission and compositor halation. The browser receives flattened glTF
materials because glTF cannot carry those Blender shaders; the web viewer adds
its own physically motivated lights and environment. Native Blender and
web-runtime outputs are therefore deliberately separate deliverables.

A 19-second storyboard film captured from the live web exhibit is available as
`animation/phage_frontier_film.mp4` (H.264) and `.webm` (VP9), with all 19
source keyframes in `animation/keyframes/` and metadata in `animation/film.json`.

## Web exhibition: run locally

```powershell
bun install
bun run dev            # http://127.0.0.1:5173
# or production build:
bun run --bun build
bun run --bun preview # http://127.0.0.1:4173
```

The viewer is a static, client-only Vite + TypeScript + Three.js 0.186
application. No API keys, backend, analytics, cookies or external runtime
requests are used. Fonts are self-hosted. The manifest-validated Blender exports
are in `public/assets/`.

### Architecture

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the full data flow, module
responsibilities, coordinate conventions and fallback contract.

## Verification snapshot

- **Typecheck:** `bun run --bun typecheck` → exit 0.
- **Unit tests:** `bun run --bun test` → **6 files, 193 tests passed**,
  including all 56 golden LUZ19 docking states at 1e-9 tolerance.
- **Production build:** `bun run --bun build` → exit 0.
- **Asset manifest:** `bun run validate:manifest` → **MANIFEST VALID
  (5 zones, 36,465,996 bytes)**; all five GLB SHA-256 values match disk.
- **End-to-end:** `bun run --bun test:e2e` → **20 passed, 2 skipped (1.5m)**,
  exit 0. The two skips are the desktop-only pointer gesture test on the mobile
  project and the mobile-only layout test on the desktop project.
- **Live exhibit:** [https://phage-frontier.vercel.app](https://phage-frontier.vercel.app)
  returned HTTP 200 with the strict CSP; a real headless Chrome run of
  `scripts/verify-production.mjs` reached ready in **3.06 s** with all five GLBs
  loaded as `glb`, zero console errors, zero page errors, zero failed requests
  and zero outside-origin requests (`qa/live-production.json`).
- **Screenshots:** 12 final 1440x900 / 390x844 captures from the live site in
  `docs/screenshots/`, recorded with asset hashes and controller state in
  `docs/screenshots/capture-report.json`.
- **Film:** 19 storyboard keyframes captured from the live site and encoded to
  `animation/phage_frontier_film.mp4` and `.webm` (19 s, 1280x720).

Detailed evidence is in [docs/QA.md](docs/QA.md) and the `qa/` directory.

## Deliverables map

| Path | Contents |
|---|---|
| `project/` | Editable native Blender project `phage_frontier.blend` and metadata |
| `blender/` | Reproducible procedural modelling, material, rig, lighting and render scripts |
| `renders/` | Draft, standard and hero camera plates (`renders/hero/`, `renders/standard/`, `renders/draft/`, `renders/blockout/`) |
| `animation/` | Deterministic storyboard keyframes and short encoded film |
| `references/` | Source bibliography, claim ledger, overlap audit and LUZ19 structural derivation |
| `assets/` | Asset policy manifest (procedural only; no external textures) |
| `qa/` | Hardware benchmark, logs, validation, render/export manifests, screenshots and test evidence |
| `docs/` | Science, architecture, QA and exhibit screenshots |
| `public/assets/` | Production GLBs and their hashed manifest |
| `src/` | Simulation, scene and interface TypeScript |
| `tests/` | Vitest unit suite and Playwright end-to-end suite |

## Known limitations and honest reductions

- The web showcase is a reduced presentation of the native Blender scene:
  glTF cannot carry Blender's procedural node graphs, subsurface scattering,
  volume haze, depth of field, compositor halation or drivers. The runtime
  replaces the drivers with deterministic TypeScript.
- The `phage_portrait`, `receptor_docking`, `envelope_cross_section` and
  `exploded_molecular` camera presets move the docking timeline to a framing
  beat when the current progress would place the subject outside the frame.
- The fibre curves, packed DNA trajectory and generic lytic-cell sequence are
  conceptual/teaching visualisations, explicitly labelled as such; they are not
  atomistic models.
- The Blender renders on this ARM64 laptop use Cycles CPU; no GPU path tracing
  is available on the Adreno device.
- Clinical evidence is early-stage and heterogeneous. The exhibit shows the
  limitations of each study and does not recommend therapy for any individual.
- View-specific visual notes and additional limitations are recorded in
  `docs/QA.md` and `qa/render_notes.md`.

## Licensing and credits

- Source code, Blender scripts and original procedural geometry: **MIT** (`LICENSE`).
- Cryo-EM coordinates used to derive LUZ19 geometry: wwPDB data under **CC0 1.0**
  (`9S9B`, `9SYS`, `9S5J`, `28SD`, `9SFD`, `9SFN`, `9S0Y`); no atomistic PDB
  files are redistributed. See [ASSET_LICENSES.md](ASSET_LICENSES.md).
- Bundled fonts: Space Grotesk and JetBrains Mono under **SIL OFL 1.1**.
- No downloaded 3D models, stock textures, HDRIs or clinical figures.

Scientific credit belongs to the LUZ19 structural authors (Štefánik Sobotková,
Cieniková, Mironova, Hlavenková and Plevka) and to the clinical study teams
cited in [references/sources.md](references/sources.md).
