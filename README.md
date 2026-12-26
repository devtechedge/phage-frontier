# THE PHAGE FRONTIER

**A Living Journey Through Targeted Bacterial Therapy.**

[![Live Demo](https://img.shields.io/badge/Live%20Demo-phage--frontier.vercel.app-0f766e?style=flat-square)](https://phage-frontier.vercel.app)
[![CI](https://github.com/devtechedge/phage-frontier/actions/workflows/ci.yml/badge.svg)](https://github.com/devtechedge/phage-frontier/actions/workflows/ci.yml)
[![Blender](https://img.shields.io/badge/Blender-5.3.1-f5792a?style=flat-square&logo=blender&logoColor=white)](https://www.blender.org/)
[![Three.js](https://img.shields.io/badge/Three.js-0.186-111111?style=flat-square&logo=three.js&logoColor=white)](https://threejs.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.9-3178c6?style=flat-square&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-2ea44f?style=flat-square)](LICENSE)

An interactive Blender 5.3.1 and Three.js scientific exhibit that travels from a
human airway affected by *Pseudomonas aeruginosa*, through a bacterial biofilm,
to the molecular attachment of the short-tailed bacteriophage **LUZ19**. A
separate specialist-led pathway places the mechanism in its honest clinical
context.

---

## Live Demo

**https://phage-frontier.vercel.app**

> **Status:** Static, client-only showcase. Vercel serves the Vite + Three.js
> bundle and the Blender-exported GLB files only; Blender generation and Cycles
> rendering happen locally on the authoring laptop and never on Vercel. The
> exhibit uses real measured GLB geometry, has no backend, accounts or analytics,
> and is educational only. It is not medical advice and does not include doses,
> nebuliser settings, manufacturing steps or wet-lab protocols.

---

## Screenshots

| Airway overview | LUZ19 portrait and cutaway |
|---|---|
| ![Airway overview](docs/screenshots/01-airway-overview.png) | ![LUZ19 portrait](docs/screenshots/03-phage-portrait.png) |

| Receptor docking | Clinical evidence |
|---|---|
| ![Receptor docking](docs/screenshots/04-receptor-docking.png) | ![Clinical evidence](docs/screenshots/10-clinical-evidence.png) |

More captures: `docs/screenshots/02-biofilm-surface.png`,
`05-envelope-cross-section.png`, `06-exploded-molecular.png`,
`07-therapeutic-pathway.png`, `08-teaching-lifecycle.png`,
`09-inspection-capsid.png`, and the mobile and light-theme views `11` to `15`.
A 20-second storyboard film is in `animation/phage_frontier_film.mp4` and
`.webm`.

> The visual refinement branch `refine/phage-frontier-visual-quality` was
> merged into `main` (PR #1, merge commit `b424b22`, CI green) and is live at
> `https://phage-frontier.vercel.app`. The screenshots and film in this folder
> were captured from the local production build of the matching source; a
> post-merge closeout pass on `main` further refined the envelope cross-section,
> exploded view, scale-bar legibility and mobile receptor-docking framing.

---

## Features

- **Four connected scales:** cutaway human airway (1 Blender unit = 0.1 mm),
  biofilm neighbourhood (100 nm/unit), Gram-negative envelope and LUZ19
  (10 nm/unit), and a schematic therapeutic pathway.
- **Cryo-EM-derived LUZ19:** 780 capsid subunits (420 gp32, 240 gp48, 120
  gp47), dodecameric gp30 portal and gp33 adaptor, internal gp35/gp36/gp37
  core, short non-contractile gp34/gp38/gp29 tail, six flexible fibres and a
  43,548 bp dsDNA genome. No T4-style contractile sheath is modelled. Surfaces
  are a heavy-atom-derived visual molecular surface fitted to 52,334 deposited
  non-hydrogen atoms from CC0 entries; the fibre curves are conceptual.
- **Eight camera presets and a scale navigator:** Airway Overview, Biofilm
  Surface, Phage Portrait, Receptor Docking, Envelope Cross-section, LUZ19
  Exploded and Cutaway, Therapeutic Pathway, and Lytic Lifecycle (Conceptual).
- **Genuine 3D navigation:** damped orbit, wheel/pinch zoom, pan and Return to
  Story, plus a physical scale bar that updates with the camera.
- **Labelled inspection of 14 structures:** capsid, decoration, portal,
  adaptor, core, nozzle, channel, fibres, DNA, pili, outer membrane,
  peptidoglycan, inner membrane and biofilm matrix. Selecting one highlights
  only its real glTF meshes and shows its source-backed provenance.
- **Deterministic docking sequence:** fibres search, bind type IV pili, dock at
  the polar outer membrane, eject core protein to form a channel, and deliver
  the genome. Scrub, play, pause, step, reset and change speed.
- **Isolate-specific behaviour:** compatible vs non-compatible isolate,
  receptor-reduction resistance scenario, and a conceptual biofilm barrier
  slider. Non-compatible virions fail productive adsorption and drift away;
  resistance remains tethered without forming the productive channel.
- **Separate generic lytic-cycle teaching sequence:** adsorption, genome entry,
  intracellular synthesis, assembly, lysis and progeny release, with an
  explicit label that it is not a time-resolved LUZ19 movie.
- **Clinical evidence drawer:** read directly from the shared evidence data:
  BX004-A, the Chan et al. personalised inhaled series, the 2026 consensus
  guideline, PK/PD, the five-step pathway and all stated limitations.
- **Observatory interface:** dark and cool-silver light themes with pre-paint
  persistence, overlay hover-reveal scrollbars, mobile off-canvas inspection,
  keyboard shortcuts, loading progress, explicit error and WebGL fallback.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | Vite 7.3.8, strict TypeScript 5.9, Three.js 0.186 `WebGLRenderer`, no UI framework |
| 3D source | Blender 5.3.1 native ARM64, procedural `bpy`, Cycles CPU + OpenImageDenoise |
| 3D assets | Five zone-local GLBs: 4,389,484 triangles, 49,976,608 bytes, hashed manifest |
| Science data | CC0 RCSB PDB structures `9S9B`, `9SYS`, `9S5J`, `28SD`, `9SFD`, `9SFN`, `9S0Y`; GenBank `NC_010326.1` |
| Simulation | Pure deterministic TypeScript; 56 golden LUZ19 docking states; separate lytic-cycle weights |
| Tests | Vitest 4 (195 unit tests) and Playwright (24 desktop/mobile tests, 22 run + 2 project skips) |
| Hosting | Vercel static deployment, project `devtechedge1/phage-frontier` |
| CI | GitHub Actions, Ubuntu 24.04, Node 22, Bun 1.4.4, software-WebGL smoke subset |

---

## Quick Start

Requires Bun (tested with 1.4.4) and a modern WebGL2-capable browser.

```powershell
bun install
bun run dev
```

Open `http://127.0.0.1:5173`.

Production preview:

```powershell
bun run --bun build
bun run --bun preview
```

Open `http://localhost:4173`.

Checks:

```powershell
bun run --bun typecheck
bun run --bun test
bun run --bun build
bun run validate:manifest
bun run --bun test:e2e
```

Regenerate the native Blender project, exports and renders (requires the
installed Blender 5.3.1 executable):

```powershell
python scripts\blender_task.py build
python scripts\blender_task.py validate
python scripts\blender_task.py export
python scripts\blender_task.py render --views all --profile standard
python scripts\blender_task.py render --views airway_overview,phage_portrait --profile hero
```

The editable project is `project/phage_frontier.blend`.

---

## Science and Evidence Boundaries

- **LUZ19 is the structural model only.** It is not the three-phage cocktail
  BX004-A (BMX-P1, BMX-P2, BMX-P3) and was not reported as a therapeutic phage
  in the personalised inhaled series. The interface repeats this distinction in
  the structural-model card and the clinical-evidence drawer.
- **BX004-A** (Weiner et al., *Nature Communications*, 1 July 2025,
  NCT05010577; **Author Correction published 27 February 2026**, DOI
  `10.1038/s41467-026-70146-3`): Part 1 of a phase 1b/2a randomised,
  double-blind, placebo-controlled study; 9 adults with cystic fibrosis (7
  active, 2 placebo), alongside standard inhaled antibiotics.
  Safety/tolerability endpoints were met; exploratory sputum changes varied and
  the sample is small. The correction states that some samples were incorrectly
  included in the analysis behind Fig. 2 (legend sample size changed from
  SCFM-27 to SCFM-6), that affected coordinates/samples were removed, and that
  the figure, supplementary and source data were updated while the results and
  conclusions were not affected. The exhibit cites the corrected article.
- **Chan et al.** (*Nature Medicine*, 29 April 2025): 9 adults with cystic
  fibrosis, compassionate use, no control group, 2-3 phage cocktails in 6 and
  single phage in 3, with concurrent or recent antibiotics. Reported median
  sputum burden change 10^4 CFU/mL (P=0.006) and median ppFEV1 +6 percentage
  points (P=0.004); limitations are stated in the exhibit.
- **Consensus guideline** (Würstle et al., *Nature Medicine*, online 21 September
  2026): AWMF/DGI framework, 20 societies/authorities and 18 international
  experts, over 60 recommendations.

Full source register, claim ledger and access limitations:
[references/sources.md](references/sources.md),
[references/claim_ledger.json](references/claim_ledger.json) and
[docs/SCIENCE.md](docs/SCIENCE.md).

---

## Project Documentation

- [Architecture and data flow](docs/ARCHITECTURE.md)
- [Science, scale and provenance](docs/SCIENCE.md)
- [Quality assurance and verification](docs/QA.md)
- [Blender render notes](qa/render_notes.md) and
  [visual critique cycles](qa/visual_refinement/critique_cycles.md)
- [Visual refinement acceptance report](qa/visual_refinement/final_acceptance.md)

---

## License

MIT. See [LICENSE](LICENSE). Cryo-EM source coordinates are CC0 1.0; bundled
fonts are SIL OFL 1.1. Third-party asset details are in
[ASSET_LICENSES.md](ASSET_LICENSES.md).
