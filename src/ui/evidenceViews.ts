/**
 * Evidence, provenance and lab-notes views.
 *
 * Every clinical statement is rendered verbatim from shared/clinical_evidence.json.
 * Nothing here adds doses, device settings or recommendations.
 */
import {
  CLINICAL,
  SCENE_SPEC,
  SOURCES,
  type Citation,
  type ClinicalTrialCard,
} from "../content/spec";
import { el, svgIcon } from "./dom";

export interface EvidenceView {
  element: HTMLElement;
  sections: Map<string, HTMLElement>;
  indexButtons: Map<string, HTMLButtonElement>;
}

export const EVIDENCE_SECTIONS: { id: string; label: string }[] = [
  { id: "summary", label: "Overview" },
  { id: "structural", label: "LUZ19 model" },
  { id: "bx004a", label: "BX004-A" },
  { id: "chan2025", label: "Chan et al." },
  { id: "guideline", label: "2026 guideline" },
  { id: "pathway", label: "Pathway" },
  { id: "caveats", label: "Caveats" },
];

function externalLink(label: string, url: string, className = "source-link"): HTMLAnchorElement {
  return el(
    "a",
    {
      className,
      attrs: { href: url, target: "_blank", rel: "noopener noreferrer" },
    },
    [label, svgIcon("arrowUpRight", 13)],
  );
}

function citationLine(citation: Citation): HTMLElement {
  return el("li", { className: "evidence-citation" }, [
    el("span", { className: "evidence-citation__label", text: citation.label }),
    citation.doi ? el("span", { className: "evidence-citation__doi", text: `DOI ${citation.doi}` }) : null,
    externalLink("Open source", citation.url),
  ]);
}

function metaRow(term: string, value: string): HTMLElement {
  return el("div", { className: "meta-row" }, [
    el("dt", { className: "meta-row__term", text: term }),
    el("dd", { className: "meta-row__value", text: value }),
  ]);
}

function bulletList(items: string[], className: string): HTMLUListElement {
  return el(
    "ul",
    { className },
    items.map((item) => el("li", { text: item })),
  );
}

function trialCard(trial: ClinicalTrialCard, sectionId: string): HTMLElement {
  const card = el("section", {
    className: "evidence-card",
    attrs: { id: `evidence-${sectionId}`, "aria-labelledby": `evidence-title-${sectionId}`, tabindex: "-1" },
    dataset: { evidenceSection: sectionId },
  });
  card.append(
    el("div", { className: "evidence-card__eyebrow" }, [
      el("span", { className: "micro-label", text: "Clinical evidence" }),
      el("span", { className: "chip chip--clay", text: trial.evidenceStage }),
    ]),
    el("h3", { className: "evidence-card__title", attrs: { id: `evidence-title-${sectionId}` }, text: trial.title }),
    el("p", { className: "evidence-card__citation" }, [
      el("span", { text: trial.citation }),
      el("span", { className: "evidence-card__doi", text: `DOI ${trial.doi}` }),
      trial.pmcid ? el("span", { className: "evidence-card__pmcid", text: trial.pmcid }) : null,
      externalLink("Open publication", trial.url),
    ]),
    el("dl", { className: "meta-table" }, [
      metaRow("Registry / oversight", trial.registry),
      metaRow("Population", trial.population),
      metaRow("Design", trial.design),
      metaRow("Sample size", trial.sampleSize),
      metaRow("Phages used", trial.phagesUsed),
      metaRow("Route", trial.route),
    ]),
    el("h4", { className: "evidence-card__subhead", text: "Reported findings" }),
    bulletList(trial.reportedFindings, "evidence-list evidence-list--findings"),
    el("h4", { className: "evidence-card__subhead", text: "Limitations" }),
    bulletList(trial.limitations, "evidence-list evidence-list--limits"),
  );
  if (trial.id === "bx004a") {
    card.append(
      el("p", {
        className: "evidence-card__note",
        text: "BX004-A contained BMX-P1, BMX-P2 and BMX-P3. None of these is LUZ19.",
      }),
    );
  } else {
    card.append(
      el("p", {
        className: "evidence-card__note",
        text: "LUZ19 was not reported as the therapeutic phage in this study.",
      }),
    );
  }
  return card;
}

export function buildEvidenceView(): EvidenceView {
  const sections = new Map<string, HTMLElement>();
  const indexButtons = new Map<string, HTMLButtonElement>();
  const root = el("div", { className: "evidence" });

  // Overview / separation
  const overview = el("section", {
    className: "evidence-overview",
    attrs: { id: "evidence-summary", tabindex: "-1" },
    dataset: { evidenceSection: "summary" },
  });
  overview.append(
    el("div", { className: "evidence-callout evidence-callout--separation", dataset: { testid: "evidence-separation" } }, [
      el("span", { className: "evidence-callout__tag", text: "Structural model / clinical evidence" }),
      el("p", { className: "evidence-callout__text", text: CLINICAL.headlineSeparation }),
    ]),
    el("div", { className: "evidence-snapshot" }, [
      el("div", { className: "evidence-snapshot__item" }, [
        el("span", { className: "micro-label", text: "Model subject" }),
        el("strong", { text: "Pseudomonas phage LUZ19" }),
        el("span", { text: "Structural reference only - Autoscriptoviridae, genus Phikmvvirus" }),
      ]),
      el("div", { className: "evidence-snapshot__item" }, [
        el("span", { className: "micro-label", text: "Clinical context" }),
        el("strong", { text: "Inhaled phage approaches in cystic fibrosis" }),
        el("span", { text: "A case-study context, not routine care" }),
      ]),
      el("div", { className: "evidence-snapshot__item" }, [
        el("span", { className: "micro-label", text: "Trial evidence" }),
        el("strong", { text: "Early-stage, exploratory" }),
        el("span", { text: "Small studies do not establish universal efficacy" }),
      ]),
    ]),
    el("p", { className: "evidence-overview__note", text: CLINICAL.disclaimer }),
  );
  sections.set("summary", overview);
  root.append(overview);

  // Structural model
  const structural = CLINICAL.structuralModelCard;
  const structuralSection = el("section", {
    className: "evidence-card",
    attrs: { id: "evidence-structural", "aria-labelledby": "evidence-title-structural", tabindex: "-1" },
    dataset: { evidenceSection: "structural" },
  });
  structuralSection.append(
    el("div", { className: "evidence-card__eyebrow" }, [
      el("span", { className: "micro-label", text: "Structural model" }),
      el("span", { className: "chip chip--teal", text: "18 Dec 2026 cryo-EM / cryo-ET" }),
    ]),
    el("h3", { className: "evidence-card__title", attrs: { id: "evidence-title-structural" }, text: structural.title }),
    el("p", { className: "evidence-card__taxon" }, [
      el("span", { className: "micro-label", text: "Taxonomy" }),
      el("span", { text: structural.taxonLineage }),
    ]),
    el("h4", { className: "evidence-card__subhead", text: "What the structure shows" }),
    bulletList(structural.notes, "evidence-list"),
    el("h4", { className: "evidence-card__subhead", text: "Sources" }),
    el("ul", { className: "evidence-citations" }, structural.citations.map(citationLine)),
    el("p", { className: "evidence-card__note" }, [el("strong", { text: "Access note: " }), structural.accessNote]),
    el("p", { className: "evidence-card__note" }, [
      el("strong", { text: "Simulation separation: " }),
      CLINICAL.luizedVsGenericNote,
    ]),
  );
  sections.set("structural", structuralSection);
  root.append(structuralSection);

  // Clinical trials
  for (const trial of CLINICAL.clinicalTrials) {
    const card = trialCard(trial, trial.id);
    sections.set(trial.id, card);
    root.append(card);
  }

  // Guideline + PK/PD
  const guideline = CLINICAL.guidelineCard;
  const guidelineSection = el("section", {
    className: "evidence-card",
    attrs: { id: "evidence-guideline", "aria-labelledby": "evidence-title-guideline", tabindex: "-1" },
    dataset: { evidenceSection: "guideline" },
  });
  guidelineSection.append(
    el("div", { className: "evidence-card__eyebrow" }, [
      el("span", { className: "micro-label", text: "Consensus guidance" }),
      el("span", { className: "chip chip--teal", text: "Published online 21 Sep 2026" }),
    ]),
    el("h3", { className: "evidence-card__title", attrs: { id: "evidence-title-guideline" }, text: guideline.title }),
    el("p", { className: "evidence-card__citation" }, [
      el("span", { text: guideline.citation }),
      el("span", { className: "evidence-card__doi", text: `DOI ${guideline.doi}` }),
      el("span", { className: "evidence-card__pmcid", text: `PMID ${guideline.pmid}` }),
      externalLink("Open publication", guideline.url),
    ]),
    el("p", { className: "evidence-card__body", text: guideline.summary }),
    el("h4", { className: "evidence-card__subhead", text: "Pharmacokinetics and pharmacodynamics" }),
    el("p", { className: "evidence-card__citation" }, [
      el("span", { text: CLINICAL.pkpdNote.citation }),
      externalLink("Open review", CLINICAL.pkpdNote.url),
    ]),
    el("p", { className: "evidence-card__body", text: CLINICAL.pkpdNote.summary }),
  );
  sections.set("guideline", guidelineSection);
  root.append(guidelineSection);

  // Specialist-led pathway
  const pathwaySection = el("section", {
    className: "evidence-card",
    attrs: { id: "evidence-pathway", "aria-labelledby": "evidence-title-pathway", tabindex: "-1" },
    dataset: { evidenceSection: "pathway" },
  });
  pathwaySection.append(
    el("div", { className: "evidence-card__eyebrow" }, [
      el("span", { className: "micro-label", text: "Specialist-led pathway" }),
      el("span", { className: "chip", text: "Not self-service selection" }),
    ]),
    el("h3", { className: "evidence-card__title", attrs: { id: "evidence-title-pathway" }, text: "Five steps, each with caveats" }),
    el("p", {
      className: "evidence-card__body",
      text: "Phage therapy is a specialist-led process with isolate-specific matching. This exhibit is an educational visualisation and not a treatment selector or a clinical manual.",
    }),
  );
  const stepList = el("ol", { className: "pathway-list" });
  for (const step of CLINICAL.pathwaySteps) {
    stepList.append(
      el("li", { className: "pathway-step" }, [
        el("span", { className: "pathway-step__num", text: String(step.step).padStart(2, "0") }),
        el("div", { className: "pathway-step__body" }, [
          el("h4", { className: "pathway-step__title", text: step.title }),
          el("p", { className: "pathway-step__detail", text: step.detail }),
          el("p", { className: "pathway-step__caveat" }, [el("span", { className: "micro-label", text: "Caveat" }), step.caveat]),
        ]),
      ]),
    );
  }
  pathwaySection.append(stepList);
  sections.set("pathway", pathwaySection);
  root.append(pathwaySection);

  // Caveats
  const caveatsSection = el("section", {
    className: "evidence-card",
    attrs: { id: "evidence-caveats", "aria-labelledby": "evidence-title-caveats", tabindex: "-1" },
    dataset: { evidenceSection: "caveats" },
  });
  caveatsSection.append(
    el("div", { className: "evidence-card__eyebrow" }, [
      el("span", { className: "micro-label", text: "Interpretation limits" }),
    ]),
    el("h3", { className: "evidence-card__title", attrs: { id: "evidence-title-caveats" }, text: "What the controls do and do not mean" }),
  );
  const caveatGroups: { term: string; text: string }[] = [
    { term: "Receptor reduction (resistance)", text: CLINICAL.resistanceCaveat },
    { term: "Biofilm barrier", text: CLINICAL.biofilmCaveat },
    { term: "Compatible isolate", text: CLINICAL.compatibilityExplanation.compatible },
    { term: "Non-compatible isolate", text: CLINICAL.compatibilityExplanation.nonCompatible },
    { term: "Lytic teaching sequence", text: CLINICAL.lyticTeachingDisclaimer },
  ];
  for (const group of caveatGroups) {
    caveatsSection.append(
      el("div", { className: "caveat-block" }, [
        el("h4", { className: "caveat-block__title", text: group.term }),
        el("p", { className: "caveat-block__text", text: group.text }),
      ]),
    );
  }
  caveatsSection.append(
    el("h4", { className: "evidence-card__subhead", text: "Single phage versus cocktail" }),
    bulletList(CLINICAL.cocktailCaveats, "evidence-list"),
    el("div", { className: "evidence-callout evidence-callout--muted", dataset: { testid: "evidence-disclaimer" } }, [
      el("span", { className: "evidence-callout__tag", text: "Disclaimer" }),
      el("p", { className: "evidence-callout__text", text: CLINICAL.disclaimer }),
    ]),
  );
  sections.set("caveats", caveatsSection);
  root.append(caveatsSection);

  // Section index (buttons scroll the drawer body)
  const index = el(
    "nav",
    { className: "evidence-index", attrs: { "aria-label": "Evidence sections" } },
    EVIDENCE_SECTIONS.map((section) => {
      const button = el("button", {
        className: "evidence-index__btn",
        attrs: { type: "button" },
        text: section.label,
      });
      button.dataset.section = section.id;
      indexButtons.set(section.id, button);
      return button;
    }),
  );
  root.prepend(index);

  return { element: root, sections, indexButtons };
}

export interface NotesView {
  element: HTMLElement;
  assetList: HTMLElement;
}

export function buildNotesView(assetInfoProvider: () => { id: string; status: string; source: string; file: string; nodes: number; triangles: number }[]): NotesView {
  const root = el("div", { className: "notes" });

  root.append(
    el("section", { className: "notes-section" }, [
      el("h3", { className: "notes-title", text: "Reading the exhibit" }),
      el("p", {
        className: "notes-text",
        text: "This is a guided scale journey: from a human airway with a localised Pseudomonas aeruginosa biofilm focus, into the biofilm neighbourhood, down to the molecular encounter between Pseudomonas phage LUZ19 and a compatible Gram-negative envelope, and finally to the specialist-led clinical pathway.",
      }),
      el("p", {
        className: "notes-text",
        text: "Drag to orbit, scroll or pinch to zoom, right-drag or two-finger drag to pan. Camera presets fly to the positions and lens settings recorded in shared/scene_spec.json.",
      }),
    ]),
    el("section", { className: "notes-section" }, [
      el("h3", { className: "notes-title", text: "Controls and keyboard" }),
      el("dl", { className: "shortcut-list" }, [
        metaRow("1 - 8", "Camera presets in order"),
        metaRow("Space", "Play / pause the active timeline"),
        metaRow("Left / Right arrows", "Step the active timeline (1/48 of the sequence)"),
        metaRow("L", "Toggle specimen labels"),
        metaRow("I", "Toggle the inspection panel"),
        metaRow("E", "Open clinical evidence"),
        metaRow("Esc", "Clear inspection or close the open panel"),
        metaRow("R", "Return to story (re-frame the active camera preset)"),
      ]),
      el("p", {
        className: "notes-text",
        text: "The stage chips jump to the start of a docking or lytic stage. Selecting a structure in the inspection list isolates it in the 3D scene and shows the source-backed annotation.",
      }),
    ]),
    el("section", { className: "notes-section" }, [
      el("h3", { className: "notes-title", text: "From Blender to the browser" }),
      el("p", {
        className: "notes-text",
        text: "Blender 5.3.1 (project/phage_frontier.blend) is the source of truth. The web exhibit is a static Three.js viewer for the exported GLBs; Blender does not run on the server.",
      }),
      el("h4", { className: "notes-subtitle", text: "What glTF preserves" }),
      el("ul", { className: "notes-list" }, [
        el("li", { text: "Meshes, node hierarchy and names, PBR base colour, roughness, metalness, emission and opacity." }),
        el("li", { text: "True relative geometry per zone: airway 1 unit = 0.1 mm, biofilm 1 unit = 100 nm, molecular 1 unit = 10 nm, pathway schematic." }),
        el("li", { text: "Custom properties as node extras (pf_inspect, pf_category, pf_role, pf_gene, pf_section_part), used for inspection and runtime controls." }),
        el("li", { text: "Fibre shape keys as morph targets (Bind_Pilus, Miss_Unbound)." }),
      ]),
      el("h4", { className: "notes-subtitle", text: "What glTF does not carry (and how the viewer handles it)" }),
      el("ul", { className: "notes-list" }, [
        el("li", { text: "Procedural shader graphs, micro-bump and material node trees: exported as flattened PBR base colour/roughness values; the viewer adds its own hemisphere, key/rim lighting and a local procedural environment." }),
        el("li", { text: "Subsurface scattering, volumetric haze, motion blur and compositor bloom: not reproduced in the static viewer." }),
        el("li", { text: "Camera depth of field and aperture: camera presets reproduce the position, target and lens-derived vertical FOV; aperture is shown as metadata only." }),
        el("li", { text: "Blender's scripted drivers: reproduced at runtime from src/sim (docking kinematics, lytic teaching weights) applied to LUZ19_Root, genome nodes, core channel and teaching-cell nodes." }),
        el("li", { text: "Lighting: replaced with physically sensible hemisphere + key + rim lights and a locally generated RoomEnvironment reflection map (no external HDR)." }),
        el("li", { text: "Geometry Nodes / linked duplicates: baked down into the exported mesh data." }),
      ]),
    ]),
    el("section", { className: "notes-section" }, [
      el("h3", { className: "notes-title", text: "Asset status" }),
      el("p", { className: "notes-text", text: "Each zone is loaded from public/assets/ at runtime. A missing file falls back to a labelled schematic placeholder; the exhibit never pretends a placeholder is the Blender model." }),
      (() => {
        const list = el("ul", { className: "asset-list" });
        return list;
      })(),
    ]),
    el("section", { className: "notes-section" }, [
      el("h3", { className: "notes-title", text: "Sources" }),
      el("ul", { className: "notes-source-list" }, Object.values(SOURCES).map((source) =>
        el("li", { className: "notes-source" }, [
          el("code", { className: "notes-source__key", text: source.key }),
          el("span", { className: "notes-source__citation", text: source.citation }),
          el("span", { className: "notes-source__detail", text: source.detail }),
          externalLink("Open source", source.url),
        ]),
      )),
      el("p", {
        className: "notes-text notes-text--fine",
        text: `Exhibit build: Three.js ${"0.186.0"} · Vite 7 · strict TypeScript · no external network requests · title "${SCENE_SPEC.projectTitle}".`,
      }),
    ]),
  );

  const assetList = root.querySelector(".asset-list") as HTMLElement;
  const refreshAssets = (): void => {
    assetList.replaceChildren(
      ...assetInfoProvider().map((info) =>
        el("li", { className: "asset-row" }, [
          el("span", { className: "asset-row__id", text: info.id }),
          el("span", { className: `asset-row__status asset-row__status--${info.status}`, text: info.status }),
          el("span", { className: "asset-row__detail", text: `${info.source === "glb" ? info.file : "schematic placeholder"} · ${info.nodes} nodes · ${info.triangles} triangles` }),
        ]),
      ),
    );
  };
  refreshAssets();
  (assetList as HTMLElement & { __refresh?: () => void }).__refresh = refreshAssets;

  return { element: root, assetList };
}
