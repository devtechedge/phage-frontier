# Scientific Sources and Bibliography

Every numeric or structural claim in the exhibit traces to a source key below and is cross-referenced in `references/claim_ledger.json`. Observed structural data, established general biology, clinical observations, conceptual teaching models and artistic visualisations are explicitly separated.

## Primary structural reference: LUZ19

### [luz19_paper_abstract] LUZ19 structure and host attachment

- **Title:** Structure and host attachment of Pseudomonas phage LUZ19
- **Authors:** Anna Štefánik Sobotková, Zuzana Cieniková, Yuliia Mironova, Zuzana Hlavenková, Pavel Plevka
- **Journal / date:** *Communications Biology*, published online **18 December 2026**
- **DOI:** `10.1038/s42003-026-11479-z`
- **URL:** https://www.nature.com/articles/s42003-026-11479-z
- **Facts used (from the official CrossRef metadata and abstract record fetched 24 Dec 2026):**
  - LUZ19 is a lytic *Pseudomonas aeruginosa* bacteriophage of family **Autoscriptoviridae** (short-tailed phages).
  - Capsid includes **head knob** and **head decoration** proteins.
  - **Dodecameric portal complex** enables attachment of a tail and of a cylindrical core.
  - Core constructed from **octamers of middle core proteins** and **core scaffold proteins**, plus a **tetramer of cap proteins**.
  - Tail composed of a **dodecamer of adaptor proteins**, a **hexamer of tail nozzle and tail channel proteins**, and **six flexible fibres**.
  - Attachment sequence: **distal fibre proteins bind type IV pili** first; subsequently LUZ19 **attaches to the outer bacterial membrane near the type IV pili polymerisation sites at the cell poles**; the **tail remains attached** to the cell surface and **ejected core proteins form a channel across the bacterial cell wall** to deliver the genome.
- **Access limitation (stated plainly):** The publisher page `nature.com` returned HTTP 503 to automated fetches from this environment on 24 December 2026. PubMed and Europe PMC searches by DOI and title returned zero indexed records on that date (6 days after publication). The paper's abstract and bibliographic metadata were verified from the **CrossRef DOI API** (returned full JATS abstract and 2026-12-18 publication date). No full-text figure was copied or adapted. Details beyond the abstract were cross-checked against CC0 cryo-EM coordinate models from the LUZ19 structural project (below) and UniProt/NCBI records.

### [luz19_cryoem] CC0 cryo-EM coordinate models used for geometry derivation

From RCSB Protein Data Bank (data licence **CC0 1.0**, verified at https://www.wwpdb.org/about/usage-policies). All list primary citation "Structure of bacteriophage LUZ19 native particle" and are from the LUZ19 structural work by the Plevka group. PDB public release dates span 15 July 2025 to 15 July 2026 in RCSB metadata (note CrossRef work DOIs for these PDB entries also show deposition-related dates; release timestamps from RCSB REST API recorded).

| PDB ID | Title | Resolution | Symmetry / stoichiometry verified | UniProt / gene identity verified |
|---|---|---|---|---|
| `9S9B` | Asymmetric unit of bacteriophage LUZ19 head computed in I4 symmetry | 3.06 A | Biological assembly `oligomeric_details` = **780-meric**, 60 proper rotation operators in `_pdbx_struct_oper_list`; 7 MCP + 4 (81 aa) + 2 (104 aa) chains per ASU -> **420 gp32 + 240 gp48 + 120 gp47 = 780** subunits | MCP = gp32 (`A9J7B7`, 335 aa); 81 aa and 104 aa match LUZ19 `gp48` (`A9J7E5`, 81 aa) and `gp47` (`A9J7E3`, 104 aa) by unique sequence lengths |
| `9SYS` | Special vertex of bacteriophage LUZ19 computed in C1 symmetry | 4.01 A | Contains portal dodecamer (12 chains) + adaptor dodecamer (12 chains) + 15 surrounding gp32 chains; aligned to `9S9B` capsid with **0.919 A CA RMSD** across 4,895 matched CAs | Portal `A9J7B4` = gp30 (510 aa); adaptor `A9J7B9` = gp33 (184 aa); MCP gp32 |
| `9S5J` | Portal and adaptor protein of bacteriophage LUZ19 computed in C12 symmetry | 3.50 A | 12 portal + 12 adaptor chains; cross-check against `9SYS` adaptor **0.254 A RMSD** | Portal gp30 (510 aa), adaptor gp33 (184 aa) |
| `28SD` | Portal - core interface of bacteriophage LUZ19 computed in C4 symmetry | 3.83 A | Contains 12 portal chains + 8 gp35 chains + 8 gp36 chains + 8 short peptide fragments; portal alignment placing core inside head lumen selected (100% of gp36 heavy atoms inside 25.5 nm radius vs 0% for opposite flip) | `A9J7C2` = gp35 (181 aa, octameric core scaffold assignment from octameric count in core interface map), `A9J7C3` = gp36 (898 aa) |
| `9SFD` | Middle core protein of bacteriophage LUZ19 computed in C8 symmetry | 3.49 A | Octamer of middle core protein (8 chains) | `A9J7C3` = gp36 (898 aa); cross-check to `28SD` gp36 **0.414 A CA RMSD** |
| `9SFN` | Cap and middle core protein of bacteriophage LUZ19 computed in C4 symmetry | 3.74 A | 8 gp36 chains + **4 cap chains** (tetramer); aligned via gp36 sequence-matched CA Kabsch **0.905 A RMSD** | `A9J7C3` = gp36 (898 aa); `A9J7C5` = gp37 (1337 aa, tetrameric cap assignment matching CrossRef abstract) |
| `9S0Y` | Bacteriophage LUZ19 tail complex computed in C6 symmetry | 3.56 A | 6 gp34 chains (nozzle barrel), 18 gp38 chains in six groups of three (crown collar), 6 gp29 channel chains (inner pore radius ~1.04 nm) | `A9J7C0` = gp34 (826 aa, PDB label "Tail tubular protein B"); `A9J7C7` = gp38 (251 aa, PDB "Phage particle protein"); `A9J7B2` = gp29 (91 aa, PDB "tail channel protein") |

Downloaded archive SHA-256 checksums: `references/structure/cif_sources_manifest.json`.

### [genbank_luz19] LUZ19 genome and lytic cassette

- NCBI GenBank / RefSeq complete genome: **`NC_010326.1`** (also `AM910651.1`), *Pseudomonas phage LUZ19*, complete genome length **43,548 bp** (verified via NCBI E-utilities `esummary` db=`nuccore`, taxid `484896`, fetched 24 Dec 2026). Corroborated in review Table 1 (`PMC11281547`, 43,548 bp).
- UniProt proteome (organism taxon id `484896`, 54 curated entries fetched as TSV on 24 Dec 2026):
  - `A9J7B4` gp30 Head-tail connector protein (portal): UniProt FUNCTION comment states it forms the portal vertex and multimerizes as a single ring-shaped **homododecamer** around a central channel.
  - `A9J7D7` **gp44 Holin** (66 aa); `A9J7D9` **gp45 Lysozyme** / endolysin (160 aa, EC 3.2.1.17); `A9J7E0` gp46 Rz protein and `A9J7E2` gp46.1 Rz1 protein (lysis spanin components). Establishes canonical lytic lysis machinery.
  - Tail-fibre ORFs: `A9J7C8` **gp39** (152 aa), `A9J7D0` **gp40** (301 aa), `A9J7D2` **gp41** (201 aa) all annotated "Tail fibre protein". Used to ground the existence of three fibre protein components; exact stoichiometry along a single fibre is not given by UniProt and is labelled conceptual in our fibre curves.

### [ncbi_taxonomy_luz19] Current ICTV / NCBI Taxonomy lineage (LUZ19)

- Source: NCBI Taxonomy `efetch` for taxid `484896` and `3424635` (fetched 24 Dec 2026).
- Lineage: Viruses -> realm **Duplodnaviria** -> kingdom Heunggongvirae -> phylum Uroviricota -> class **Caudoviricetes** -> order **Autographivirales** -> family **Autoscriptoviridae** -> subfamily **Krylovirinae** -> genus **Phikmvvirus** -> species **Phikmvvirus LUZ19**.
- Corroborating taxonomy note from review `PMC11281547`: morphology-based families **Myoviridae, Podoviridae and Siphoviridae** (and order Caudovirales) were **abolished in 2023** by the ICTV Bacterial Viruses Subcommittee. Therefore we use Autoscriptoviridae formally and use "short-tailed", "podophage" or "phiKMV-like" only as descriptive morphology terms.

## Clinical evidence sources

### [bx004a] Nebulized three-phage cocktail BX004-A trial

- **Title:** Phage therapy with nebulized cocktail BX004-A for chronic Pseudomonas aeruginosa infections in cystic fibrosis: a randomized first-in-human trial
- **Authors:** Weiner I, Kahan-Hanum M, Buchstab N, et al.
- **Journal / date:** *Nature Communications*, published **1 July 2025**
- **DOI:** `10.1038/s41467-025-60598-4`
- **PMCID / PMID:** `PMC12216271` / `PMID 40593506` (open-access full text XML retrieved via Europe PMC on 24 Dec 2026 and verified complete)
- **Registry:** `NCT05010577`
- **Verified facts used:**
  - Part 1 of a phase 1b/2a randomised, double-blind, placebo-controlled multicentre study.
  - **9 adults** with CF and chronic *P. aeruginosa* infection: **7 randomised to BX004-A and 2 to placebo vehicle**, all alongside standard-of-care inhaled antibiotics (tobramycin, aztreonam or colistin).
  - Three-phage composition and TEM morphology from paper Fig. 1 legend: **BMX-P1** (genus *Bruynoghevirus*, icosahedral head ~55 x 52 nm, short tail ~14 x 11 nm, 44,725 bp genome), **BMX-P2** (genus *Pbunavirus*, head ~71 x 66 nm, long contractile tail ~131 x 18 nm, 65,780 bp genome), **BMX-P3** (genus *Pakpunavirus*, head ~70 x 64 nm, rigid contractile tail ~119 nm, 90,869 bp genome). **None is LUZ19.**
  - Primary endpoints of **safety and tolerability met**; exploratory PK showed efficient delivery to lower respiratory tract; potential reduction in sputum bacterial burden in phage arm on exploratory endpoints, with day-to-day p-value variability (e.g. day 2 p=9e-4, day 8 p=0.486, day 15 p=0.029) and explicit small-sample limitation.
- **Licence handling:** Paper is licensed CC BY-NC-ND 4.0. We use factual summaries only and **reproduce zero figures or adapted images**. Administration PFU doses from the paper are intentionally omitted from our UI and public docs in compliance with the project brief's no-doses rule.
- **Author Correction:** The article has a published Author Correction, recorded under `[bx004a_correction]` below. It corrects sample inclusion and figure/supplementary/source data only; the publisher states the results and conclusions were not affected.

### [bx004a_correction] Author Correction to the BX004-A trial report

- **Title:** Author Correction: Phage therapy with nebulized cocktail BX004-A for chronic Pseudomonas aeruginosa infections in cystic fibrosis: a randomized first-in-human trial
- **Authors:** Weiner I, Kahan-Hanum M, Buchstab N, et al.
- **Journal / date:** *Nature Communications*, published **27 February 2026** (volume 17, article 2057)
- **DOI:** `10.1038/s41467-026-70146-3`
- **URL:** https://www.nature.com/articles/s41467-026-70146-3
- **PMID / PMCID:** `41760669` / `PMC12949002`
- **Corrects:** DOI `10.1038/s41467-025-60598-4`, published online **1 July 2025**
- **Verified facts used (exact correction notice text):**
  - "In the version of the article initially published, a number of samples were incorrectly included in the analysis that led to Fig. 2."
  - In the Fig. 2b-d legend, synthetic CF medium (SCFM) sample sizes were changed from "SCFM-27" to "SCFM-6."
  - "Coordinates in Fig. 2b-d have been removed and the image replaced."
  - "In Supplementary Fig. 1, some coordinates were removed."
  - "In Supplementary Data 4, the irrelevant samples were removed, and Source Data for Fig. 2 and Supplementary Fig. 1 have been updated."
  - "The figures, Supplementary and Source Data have been amended in the HTML and PDF versions of the article."
  - "The changes do not affect the results or conclusions of the study." (publisher's statement)
- **Interpretation in this exhibit:** The correction is shown as a separate, dated correction notice in the BX004-A evidence card. It does not change the trial design, sample size, endpoints or the conclusions summarised by the exhibit. No doses, device settings or wet-lab protocols are taken from it.
- **Access note (verified 25 Dec 2026):** `nature.com` returned HTTP 503 to automated fetches on 25 December 2026. The correction notice text was read from the publisher-deposited PubMed Central record `PMC12949002` (PMID `41760669`). The correction DOI, title, 27 February 2026 publication date, volume 17, article number 2057 and its `update-to` relation to `10.1038/s41467-025-60598-4` were verified through the CrossRef DOI API (`https://api.crossref.org/works/10.1038/s41467-026-70146-3`) and the Europe PMC record. Quotation marks and en dashes in the notice are rendered here with ASCII quotes and hyphens.

### [chan2025] Personalized nebulised inhaled phage therapy in CF

- **Title:** Personalized inhaled bacteriophage therapy for treatment of multidrug-resistant Pseudomonas aeruginosa in cystic fibrosis
- **Authors:** Chan BK, Stanley GL, Kortright KE, et al.
- **Journal / date:** *Nature Medicine*, published online **29 April 2025**
- **DOI:** `10.1038/s41591-025-03678-8`
- **PMCID / PMID:** `PMC12092284` / `PMID 40301561` (open-access full text XML retrieved and verified complete via Europe PMC)
- **Verified facts used:**
  - **9 adults** with CF (**8 women, 1 man**; median age **32** years, range **22-46** years), compassionate treatment for **MDR (7) or PDR (2)** *P. aeruginosa* refractory to standard antibiotics.
  - No control group; concurrent IV antibiotics (n=6) or recently completed antibiotics (n=3); 2- or 3-phage cocktails (n=6) or single phage (n=3). Named therapeutic phages in this study included **OMKO1, TIVP-H6 and LPS-5** (not LUZ19).
  - FDA emergency IND / single-patient IND applications, local IRB approvals, informed consent; phages prepared by Yale Center for Phage Biology and Therapy.
  - Reported endpoints: sputum *P. aeruginosa* CFU/mL fell from median 2.6 x 10^8 to median 2.6 x 10^4 CFU/mL measured 5-18 days post-therapy (median difference **10^4 CFU/mL**, mean difference 10^2 CFU/mL, **P=0.006**); ppFEV1 increased from median 36% to 42% at 21-35 days (median difference **+6 percentage points**, mean +8, **P=0.004**). Authors state trade-offs decreased antibiotic resistance or bacterial virulence. Reported well tolerated (4 outpatients had transient subjective fever/fatigue on days 2-3 resolving without additional treatment).
  - Explicit limitations from authors: compassionate use, **no control group**, heterogeneous regimens, isolate sampling not covering all lung lineages, larger trials needed.
  - Explicit cocktail caveat (discussion): cocktails broaden potential spectrum but are often assumed superior without human proof; intracellular competition, unanticipated selection, stronger adaptive immune responses and cross-resistance are noted potential drawbacks.

### [guideline2026] Consensus guideline for personalized bacteriophage therapy

- **Title:** A consensus-based guideline for personalized bacteriophage therapy
- **Authors:** Würstle S, Lieberknecht-Jouy SC, Düchting A, Lößner H, Ceyssens PJ, Pirnay JP, et al.
- **Journal / date:** *Nature Medicine*, first published online **21 September 2026** (per Europe PMC core record; print issue date not assumed)
- **DOI:** `10.1038/s41591-026-04654-6` | **PMID:** `42768217` | Not open access (`isOpenAccess: N`); verified from official abstract via Europe PMC.
- **Facts used:** Developed under **AWMF** methodological framework under leadership of **DGI** with **20 professional societies, patient advocacy groups and regulatory authorities** and **18 international experts**; provides **over 60 recommendations** on core principles, infrastructure, preparation and quality control, administration and future research. Highlights lack of uniform global processes and the need for quality-assured selection, preparation, administration, monitoring and documentation.

### [pkpd2024] Phage PK/PD review (Clinical Microbiology Reviews, 2024)

- **Title:** Pharmacokinetics and pharmacodynamics of bacteriophage therapy: a review with a focus on multidrug-resistant Gram-negative bacterial infections
- **Journal / date:** *Clinical Microbiology Reviews*, published online **29 July 2024** | **DOI:** `10.1128/cmr.00044-24` | **PMID:** `39072666` | **PMCID:** `PMC11391690`.
- **Access note:** Full text XML endpoint returned HTTP 500 and BioC endpoint reported not in open-access subset; facts are drawn from **official abstract** retrieved via Europe PMC (verified).
- **Facts used:** Phages are self-replicating in the presence of susceptible host bacteria and depend on adsorption rate and immune clearance, so conventional drug PK/PD estimation fails; route, timing, bacterial burden and acquired phage resistance create major translational challenges.

## General biology, biofilm and envelope sources

### [phage_review_pseudomonas] Pseudomonas phages and clinical applications review

- **Source:** Open-access review `PMC11281547` (BioC JSON full text retrieved 24 Dec 2026).
- **Facts used:** *P. aeruginosa* chronic infection and biofilms impair antibiotic efficacy and phagocyte clearance; strictly lytic candidate phages are preferred for therapy and should lack virulence, toxin or resistance genes; **phiKMV and its relatives in genus *Phikmvvirus* have heads of about 60-65 nm diameter and a non-contractile tail with 6 prominent tail spikes** (corroborates LUZ19 genus-level architecture and non-contractile short tail); formal taxonomy change from obsolete Podoviridae/Moviridae/Siphoviridae labels (abolished 2023) to Caudoviricetes families; nebulisation is a preferred route explored for delivering phage formulations to the lung.

### [cf_biofilm_review] Cystic fibrosis *P. aeruginosa* phage therapy review (2026)

- **Title:** Bacteriophage Therapy in Cystic Fibrosis: Emerging Strategies for Managing Chronic Pseudomonas aeruginosa Infections
- **Journal / date:** *Drug Design, Development and Therapy* (2026) | **DOI:** `10.2147/DDDT.S612130` | **PMCID:** `PMC13678428` (BioC JSON full text fetched and verified, 61,016 chars).
- **Facts used:**
  - CFTR dysfunction causes dehydrated airway surface liquid, thick mucus and impaired mucociliary clearance; chronic *P. aeruginosa* colonisation accumulates with age (review reports up to ~70% long-term colonisation over lifetime and ~40-50% prevalence in adults aged 30-45 in cited cohorts - we do not display prevalence percentages in the 3D scene to avoid overloading context, cited here for background only).
  - Biofilm exopolysaccharides **Pel, Psl and alginate** (Pel/Psl important early, alginate dominates mucoid chronic strains), polymicrobial composition, persister cells, receptor types (**LPS, type IV pili, flagella**) and **fitness trade-off caveat**: receptor loss (pilus/LPS alteration) can reduce motility/colonisation/virulence, but **resensitisation to antibiotics is not universal** and compensatory evolution can occur.
  - Depolymerase action is substrate-specific; matrix access can limit phage activity.
  - Endotoxin (LPS) release from rapid lysis can trigger inflammation (cited to explain why phage purification and monitoring matter; visualised at most as a labelled conceptual note, never gore).
  - Strictly lytic phages preferred over temperate phages to avoid prophage-mediated horizontal gene transfer.

### [gram_neg_envelope] Gram-negative envelope architecture and *P. aeruginosa* cell size

- *P. aeruginosa* rod dimensions: **0.5-0.8 µm width by 1.5-3.0 µm length** (standard bacteriological description; e.g. ScienceDirect Topics *Pseudomonas aeruginosa* overview). Our model uses **0.65 µm width x 2.2 µm length** inside that range.
- Layered Gram-negative envelope: outer membrane with LPS outer leaflet and porins (~7 nm model thickness), periplasmic space (~14 nm) containing **peptidoglycan layer** (~4 nm modelled thickness, thin mesh in Gram-negatives) and inner cytoplasmic membrane (~7 nm). Layer thicknesses are representative molecular-scale values (established ultrastructure; thickness varies slightly by strain and growth state, documented as model values rather than LUZ19-specific measurements).

### [bacteriophage_kinetics_biophys] Mass-action adsorption and DNA packing biophysics (general models)

- **Mass-action adsorption**: classical phage adsorption kinetics `dN_free/dt = -k_ads * B * N_free` (established general phage biology; used only as a deterministic conceptual adsorption ODE for control response, not as measured LUZ19 rate constants).
- **DNA packing biophysics**: Purohit PK, Inamdar MM, Grayson PD, Squires TM, Kondev J, Phillips R (2004/2005), "Forces During Bacteriophage DNA Packaging and Ejection", *Biophysical Journal* / arXiv:`q-bio/0406022` (DOI `10.1529/biophysj.104.047134`). Modelled dsDNA spacings **2.5-3.0 nm** at pressures of several tens of atm (ejection inhibition pressures **35-55 atm** predicted for wild-type T4 and related dsDNA phages). Used only as general biophysical context in `docs/SCIENCE.md` for why tight DNA packing stores elastic energy; we do NOT state a measured LUZ19 internal pressure because LUZ19-specific pressure is not reported in our verified sources.
