# Portfolio Overlap Audit - THE PHAGE FRONTIER

Audit date: **24 December 2026** (around 22:45 IST). Source: GitHub REST API `users/devtechedge/repos?per_page=100&sort=updated` (2 pages fetched) plus a single GraphQL batch fetch of README introductions for 11 closest repositories.

## Access scope and limitations

- **91 public repositories** were listed and inspected by name, description, language, homepage and push date.
- Authenticated account metadata also reports **7 private repositories** on the account. Private repository contents were not audited for concept overlap; only public repositories were inspected.
- GitHub is the source of truth; this count is dated and will change over time.

## Why the concept is a fresh dimension in the portfolio

THE PHAGE FRONTIER combines:
1. A microbiology and anti-infective therapy subject (*Pseudomonas aeruginosa* airway biofilms and bacteriophage therapy).
2. A specific cryo-EM-derived molecular hero (**LUZ19**, short non-contractile tail, six flexible fibres, family Autoscriptoviridae) with sub-Angstrom assembly verification.
3. A four-scale journey from human airway (millimetre) to biofilm to bacterial envelope to viral protein (nanometre), plus an explicitly separated clinical evidence pathway.

None of those three elements appears in an existing public `devtechedge` project.

## Comparison matrix against relevant public projects

| Repository | Subject and scale | Visual identity | Interaction model | Overlap with THE PHAGE FRONTIER | How this project differs |
|---|---|---|---|---|---|
| `inspira-living-lung` | Human respiratory anatomy (thorax, lungs, 12-generation airway tree, alveolar acinus), organ scale | Vermilion/burgundy anatomy, dark glass UI | Respiratory mechanics simulation, gas exchange, disease maneuvers, endobronchial flythrough | Both touch human lungs/airways | LUZ19 project is about **bacterial infection and phage-bacterium recognition**, not lung mechanics. Airway is a macro contextual environment (cutaway mucosa, mucus, biofilm), not a 5-lobe thorax model; no breathing mechanics ODEs, no FEV1/spirometry loops |
| `endplate-living-synapse` | Neuromuscular junction: axon, bouton, synaptic cleft, endplate folds, sarcomere | Warm 19th-century anatomical paper atlas, oxblood ink, Instrument Serif | Six-stage nerve-muscle causal relay, stimulus rate and myasthenia condition | Both use a human tissue-to-cell scale journey | Different subject (bacterial pathogen vs neuron/muscle), different palette and typography (Space Grotesk + JetBrains Mono observatory with mineral/alabaster panels vs warm paper serif atlas), and receptor range/compatibility dynamics instead of a fixed 6-stage neural relay |
| `peptide_he` (Kallisto Molecular) | 2D peptide research monographs and procurement compliance | Institutional monochrome/serif document atlas | Monograph browsing and jurisdiction gates | Peptide/molecular health adjacency only | Kallisto is a 2D compliance/catalogue app; this is a photorealistic 3D molecular and tissue world |
| `apothecary`, `materia-formulary`, `goodform-health`, `proofshelf`, `vialform` | Supplements, formulas, B2B procurement and evidence card games | Commerce, workbench or card UI | Catalogues, evidence scoring, checkouts, card decks | None beyond biomedical domain words | Zero shared UI, subject or interaction paradigm |
| `healthcare-deep-memory-agents` | Python patient-memory agent simulation | Text/Python lab | Agent memory evaluation | None | Non-visual backend agent project |
| `symbiont` | Bioluminescent deep-sea organism mood/metabolism creature | Dark abyss, bioluminescence, god rays | Mood finite-state machine reacting to camera/mic/tilt | Both involve a "living biological entity" | Creature behaviour toy with mood FSM vs scientific pathogen-host therapy model with explicit evidence boundaries |
| `subq-blender-studio` | AI text-to-Blender production studio (orrery, mushroom grove showcases) | Studio production UI, orange brand accent | Prompt-to-scene generation and render critique pipeline | Uses Blender Python and critique loops as engineering tools only | This is not a text-to-3D generator product and reuses none of its studio scenes, UI or architecture |
| `cyclone-foundry` | Weather engine forging supercell storms on steppe | Brass/weather machinery and storm shaders | Climate dials forging rain, lightning, flywheels | None | Subject and mechanics completely unrelated |
| `ionstorm-air-combat`, `ionstorm-he`, `echo-vault` | First-person combat flight/shooter games | Neon cockpit/sci-fi HUD | Game combat loop, waves, health/shields | None | No combat, health bars, game HUD or cockpit framing |
| `spectral-engine` | Art Deco optical laboratory, glass lenses, prisms, interference | Art Deco brass and glass optics lab | Optical benches and physics experiments | Both care about optical materials | Not a glass prism lab: biological subsurface, wet membrane and translucent EPS materials; no Snell/Cauchy optical instrument benches |
| `pulsar` | Web3 AI-compute token with neutron-star visual | Space/neutron-star dashboard | Staking/compute marketplace UI | None | No Web3, token or neutron-star motifs |
| `the-thirteenth-hour`, `antiphon`, `furnace-nine-glassworks`, `anabatic`, `relay-yard`, `monsoon-shrine-3d`, `pelagic-living-abyss`, `nereid-hadal-frontier-3d`, `aphelion`, `understory`, `escapement` | Clockwork theatre, pipe organ cave, glassworks, soaring, rail yard, shrine, submersibles, solar system, terrarium, watchmaking | Distinct handcrafted 3D worlds | Physics, craft or exploration loops | None of these subjects or visual motifs used | No recycled compositions, palettes, fonts, cameras or mechanics |
