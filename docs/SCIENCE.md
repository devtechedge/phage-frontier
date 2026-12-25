# Science, Scale and Provenance

THE PHAGE FRONTIER is an educational visualisation built around one structural
hero, *Pseudomonas* phage LUZ19, and one clearly separated clinical context:
investigational and personalised bacteriophage therapy for chronic *Pseudomonas
aeruginosa* airway infection in cystic fibrosis.

It is not medical advice and it is not a treatment manual. The exhibit deliberately
omits doses, nebuliser settings, manufacturing steps, culture protocols and genetic
engineering procedures.

The structured source register is [references/sources.md](../references/sources.md),
the claim-by-claim provenance ledger is
[references/claim_ledger.json](../references/claim_ledger.json), and the portfolio
overlap audit is [references/overlap_matrix.md](../references/overlap_matrix.md).

## 1. The one distinction that governs every panel

**LUZ19 is the molecular structural model only.** It was not the phage cocktail
used in the BX004-A trial and it was not reported as a therapeutic phage in the
Chan et al. personalised inhaled-therapy series.

| Context | What was actually studied | Phages named |
|---|---|---|
| LUZ19 structure and host attachment | Cryo-EM/cryo-ET of a short-tailed *P. aeruginosa* lytic phage | LUZ19 (family *Autoscriptoviridae*, genus *Phikmvvirus*) |
| BX004-A Part 1 | Randomised, double-blind, placebo-controlled first-in-human study, phase 1b/2a; 9 adults with CF (7 active, 2 placebo) | BMX-P1, BMX-P2, BMX-P3 - none is LUZ19 |
| Personalised nebulised therapy | Compassionate-use series of 9 adults with CF, no control group | 2-3 phage cocktails in 6 patients and single phage in 3; reported phages include OMKO1, TIVP-H6 and LPS-5 - LUZ19 was not reported |

The same sentence appears in the interface's structural-model card and in
`shared/clinical_evidence.json`, so it cannot be lost when the UI changes.

## 2. LUZ19: what was modelled and what is inferred

The structural build follows the 18 December 2026 *Communications Biology*
report by Stefanik Sobotkova et al. (DOI `10.1038/s42003-026-11479-z`) and
the associated CC0 cryo-EM coordinate entries `9S9B`, `9SYS`, `9S5J`, `28SD`,
`9SFD`, `9SFN` and `9S0Y`. The primary source register records exactly what
each entry supports.

### Observed structure

- **Capsid:** icosahedral, 780-meric biological assembly = 420 gp32 major
  capsid proteins + 240 gp48 + 120 gp47 accessory/decoration proteins.
  Derived outer diameter is about 63.6 nm (98th percentile) to 66.8 nm
  (maximum atom extent), with a median gp32 radial distance of 28.42 nm.
- **Portal vertex:** a dodecamer of gp30. It sits at a five-fold vertex and
  its measured Z span in the unified coordinate frame is 20.53-31.23 nm.
- **Adaptor:** a dodecamer of gp33 immediately below the portal, at
  Z 26.98-34.73 nm.
- **Internal ejection core:** pre-formed inside the head lumen, with a
  tetramer of cap protein gp37 (Z 5.30-12.77 nm), an octamer of middle core
  protein gp36 (Z 10.86-21.85 nm) and an octamer of core scaffold gp35
  (Z 15.09-21.95 nm).
- **Short tail:** hexameric gp34 nozzle barrel, an 18-subunit gp38 crown
  collar arranged as six groups of three, and a hexameric gp29 channel.
  The nozzle tip is at Z = 49.484 nm from the capsid centre; the external tail
  from adaptor start to nozzle tip is 22.51 nm.
- **Six flexible fibres:** the three fibre ORFs are gp39, gp40 and gp41.
- **Genome:** 43,548 bp linear double-stranded DNA, GenBank `NC_010326.1`.

### How the visible LUZ19 surface is generated

- The 780 capsid subunits, portal, adaptor, core, tail and channel use the
  deposited heavy-atom coordinates, not only C-alpha points. Every prototype was
  matched back to its deposited chain by Kabsch alignment (maximum C-alpha
  fit RMSD 0.00005 A across all 28 prototypes). The extraction is reproducible
  with `references/structure/extract_heavy_atoms.py`; its data is
  `blender/data/luz19_heavy_atoms.json` (52,334 non-hydrogen atoms).
- Atoms are assigned element-aware, van der Waals-derived radii (C 0.0322,
  N 0.0304, O 0.0294, S/P 0.0331 Blender units; the threshold-0.6 metaball
  isosurface lands at about 0.575x the element radius, giving an effective
  carbon radius of about 1.85 A). Hydrogen atoms are omitted because several
  deposited entries do not contain them; no hydrogens were added.
- Each prototype is converted once and instanced at the validated symmetry
  transforms. Smoothing and decimation use per-group triangle budgets; the
  saved `.blend` mesh is validated after decimation.
- This is a **heavy-atom-derived visual molecular surface**, not an
  electrostatic potential, a solvent-accessible surface computed by MSMS or
  EDTSurf, or an atomistic simulation. No such executable was available in the
  installed environment. The exact deposited coordinate values remain the
  source of the shape.

### What is conceptual or artistic

- Atomic fibre coordinates are not in the seven deposited sets used, so the
  six fibre curves are a labelled conceptual reconstruction.
- The exact packed DNA trajectory inside the capsid is an artistic
  biophysical visualisation, constrained to stay outside the measured core.
- The generic lytic-cycle cell is a separate teaching diagram. Intracellular
  timings and progeny numbers are deliberately not shown as measured values.

### The mechanism that must not be replaced by a T4 story

1. Distal fibre proteins bind **type IV pili** first.
2. The virion attaches to the **outer bacterial membrane near the polar type IV
   pilus polymerisation sites**.
3. The tail remains attached to the bacterial surface while **ejected core
   proteins form a channel across the cell wall**.
4. dsDNA traverses that channel into the bacterial cytoplasm.

LUZ19 is short-tailed and non-contractile. There is **no T4-style contractile
sheath and no invented long tail** anywhere in the Blender or web build.

Human airway epithelial cells, cilia, mucus and immune cells are the
environment. They are never shown as phage hosts.

## 3. Four scales in one scene

Exact 1:1 scale is kept inside each Blender zone; the zones sit at separate
world origins so the scale jump is an explicit, labelled transition.

| Zone | Collection root | Blender units | What it shows |
|---|---|---|---|
| A. Airway | `PF_A_Airway` | 1 unit = 0.1 mm | Cutaway bronchial lumen, ciliated epithelium, goblet cells, mucus blanket, localised *P. aeruginosa* plaque, carrier microdroplets and immune sentinels |
| B. Biofilm | `PF_B_Biofilm` | 1 unit = 100 nm | Heterogeneous bacterial microcolonies in EPS with interstitial channels, flagella and pili |
| C. Molecular encounter | `PF_C_Molecular` | 1 unit = 10 nm | Gram-negative envelope, type IV pili, the 780-subunit LUZ19 capsid, portal, adaptor, internal core, short tail, six fibres and DNA |
| D. Therapeutic pathway | `PF_D_Therapeutic_Pathway` | schematic | Five specialist-led steps and a conceptual susceptibility field |

The heavy-atom-derived protein surfaces are instanced from 28 prototype conformers.
The eight camera presets, scale bars and physical unit labels live in
`shared/scene_spec.json`; cameras use a vertical 24 mm sensor fit so the
Three.js field of view can be derived as `2 * atan(12 / lensMm)`.

*P. aeruginosa* is a Gram-negative rod of about 0.5-0.8 by 1.5-3.0 micrometres.
The model uses 650 nm width by 2200 nm length. The outer membrane, periplasm,
peptidoglycan and inner membrane are represented at a defensible
ultrastructural level, with thicknesses documented as representative model
values rather than LUZ19-specific measurements.

## 4. The deterministic attachment model

The docking sequence is deterministic, not a molecular-dynamics simulation.
The same closed-form equations live in `blender/docking_kinematics.py` and
`src/sim/kinematics.ts`, with 56 golden states generated by the Blender-side
Python and checked by Vitest in the TypeScript implementation.

The model uses a Langmuir-style saturation expression:

```
r_factor = (compatible ? 1 : 0.015) * (resistance ? 0.18 : 1)
accessibility = max(0.15, 1 - 0.70 * biofilmDensity)
x_ads = 14 * r_factor * accessibility * u
contact = x_ads / (1 + x_ads)
```

`g_pilus = smoothstep(0.12, 0.38, contact)` gates initial pilus engagement;
`g_dock = smoothstep(0.72, 0.90, contact)` gates polar docking, channel
formation and genome delivery. At `u = 1`:

- a compatible isolate in the default state docks and delivers its genome;
- a non-compatible isolate fails productive adsorption and drifts away;
- a receptor-reduced resistance scenario remains weakly tethered and never
  forms the productive channel.

This is a conceptual model of *relative* effects. The constants are not measured
LUZ19 rate constants and the biofilm slider is not a predictive diffusion model.

The generic lytic-cycle timeline is separate from the LUZ19 attachment sequence.
It shows adsorption, genome entry, intracellular synthesis, assembly, and
lysis/release as general biology teaching stages, with a visible label saying it
is not a time-resolved LUZ19 movie.

## 5. Clinical evidence, plainly stated

### BX004-A (Weiner et al., *Nature Communications*, 1 July 2025; Author Correction 27 February 2026)

Part 1 of a phase 1b/2a randomised, double-blind, placebo-controlled trial in
adults with cystic fibrosis and chronic *P. aeruginosa* infection. Nine adults
were randomised: seven received the three-phage cocktail BX004-A and two
received placebo vehicle, on top of standard inhaled antibiotics. The primary
safety and tolerability endpoints were met. Exploratory pharmacokinetics
indicated delivery to the lower respiratory tract, and exploratory sputum
density signals varied by time point. With nine participants, efficacy remains
unproven. The cocktail is BMX-P1/BMX-P2/BMX-P3, not LUZ19.

**Author Correction (27 February 2026).** The original article (DOI
`10.1038/s41467-025-60598-4`, published 1 July 2025) has a published Author
Correction: Weiner et al., "Author Correction: Phage therapy with nebulized
cocktail BX004-A for chronic *Pseudomonas aeruginosa* infections in cystic
fibrosis: a randomized first-in-human trial", *Nature Communications*,
published **27 February 2026**, DOI `10.1038/s41467-026-70146-3`, PMID
`41760669`, PMCID `PMC12949002`. The notice states that, in the version
initially published, a number of samples were incorrectly included in the
analysis that led to Fig. 2. In the Fig. 2b-d legend, synthetic CF medium
(SCFM) sample sizes were changed from "SCFM-27" to "SCFM-6." Coordinates in
Fig. 2b-d were removed and the image replaced; in Supplementary Fig. 1, some
coordinates were removed; in Supplementary Data 4, the irrelevant samples were
removed; and Source Data for Fig. 2 and Supplementary Fig. 1 were updated. The
figures, Supplementary and Source Data were amended in the HTML and PDF versions
of the article. The publisher states: **"The changes do not affect the results
or conclusions of the study."** The exhibit therefore reports the correction as
a dated erratum and does not treat it as a change to the trial's conclusions.
The correction notice was read from the publisher-deposited PubMed Central
record `PMC12949002`; `nature.com` returned HTTP 503 to automated fetches on
25 December 2026, and the DOI, date and article number were verified through the
CrossRef DOI API.

### Personalised inhaled phage therapy (Chan et al., *Nature Medicine*, 29 April 2025)

Nine adults with CF (8 women, 1 man; median age 32, range 22-46) received
compassionate-use nebulised phages for multidrug-resistant or pandrug-resistant
*P. aeruginosa*: 2-3 phage cocktails in six patients and single-phage therapy in
three. There was **no control group**, and antibiotics were concurrent in six
patients or recent in three. The authors reported a median sputum bacterial-load
decrease of 10^4 CFU/mL (P=0.006) and a median ppFEV1 increase of 6 percentage
points (P=0.004), together with explicit limitations and a warning that cocktail
superiority has not been established in humans. LUZ19 was not reported as a
therapeutic phage in this study.

### Consensus guideline (Würstle et al., *Nature Medicine*, online 21 September 2026)

Developed under the AWMF framework led by DGI with 20 professional societies,
patient advocacy groups and regulatory authorities plus 18 international
experts; it gives more than 60 recommendations. Access and regulatory
implementation vary by country.

### What the exhibit asks a viewer to take away

- Phage susceptibility is isolate-specific; one phage does not kill every strain.
- The pathway is specialist-led: identify the isolate, test susceptibility,
  select a strictly lytic candidate and review safety, assess formulation and
  route, then monitor response and resistance.
- Phage resistance does not universally make a bacterium weaker or more
  antibiotic-sensitive.
- Small early studies and compassionate-use reports are not proof of universal
  efficacy or routine standard of care.

## 6. Taxonomy

NCBI Taxonomy (`taxid 484896`) gives: Viruses, realm *Duplodnaviria*, kingdom
*Heunggongvirae*, phylum *Uroviricota*, class *Caudoviricetes*, order
*Autographivirales*, family *Autoscriptoviridae*, subfamily *Krylovirinae*,
genus *Phikmvvirus*, species *Phikmvvirus LUZ19*. Myoviridae, Podoviridae and
Siphoviridae were abolished by ICTV in 2023; "podophage" or "phiKMV-like" is
used here only descriptively for short-tail morphology.

## 7. Provenance classes

Every claim in `references/claim_ledger.json` carries one of: observed structure,
established biology, clinical observation, consensus guidance, biophysical model,
conceptual visualisation, artistic visualisation. The inspection notes in the
web exhibit repeat the label for each component so a viewer can tell a cryo-EM
measurement from a diagram.
