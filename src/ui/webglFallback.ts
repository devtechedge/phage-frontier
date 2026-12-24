/**
 * Graceful WebGL-unavailable view.
 *
 * The 3D specimen cannot be drawn without a WebGL context, so this view states
 * that plainly and keeps the full written clinical evidence and lab notes
 * reachable. No fake canvas, no silent failure.
 */
import { CLINICAL, SCENE_SPEC } from "../content/spec";
import { el, svgIcon } from "./dom";
import { buildEvidenceView, buildNotesView } from "./evidenceViews";

export function renderWebGLFallback(appRoot: HTMLElement, detail: string): void {
  const canvas = document.getElementById("scene-canvas");
  if (canvas) canvas.setAttribute("hidden", "");
  const labels = document.getElementById("labels-layer");
  if (labels) labels.replaceChildren();
  const uiRoot = document.getElementById("ui-root");
  if (uiRoot) uiRoot.replaceChildren();
  const overlayRoot = document.getElementById("overlay-root");
  if (overlayRoot) overlayRoot.replaceChildren();

  appRoot.dataset.pfReady = "true";
  appRoot.dataset.pfFallback = "webgl";
  appRoot.classList.add("app--no-webgl");

  const evidenceView = buildEvidenceView();
  const notesView = buildNotesView(() => []);

  const btnEvidence = el("button", {
    className: "btn btn--primary",
    attrs: { type: "button", id: "btn-evidence", "data-testid": "open-evidence" },
  }, [svgIcon("evidence", 15), el("span", { text: "Clinical evidence" })]) as HTMLButtonElement;
  const btnNotes = el("button", {
    className: "btn",
    attrs: { type: "button", id: "btn-notes", "data-testid": "open-notes" },
  }, [svgIcon("notes", 15), el("span", { text: "Lab notes" })]) as HTMLButtonElement;

  const fallback = el("div", {
    className: "webgl-fallback",
    attrs: { id: "webgl-fallback", "data-testid": "webgl-fallback", role: "alert" },
  }, [
    el("div", { className: "webgl-fallback__inner" }, [
      el("span", { className: "webgl-fallback__mark" }, [svgIcon("virion", 48)]),
      el("span", { className: "micro-label", text: "Specimen plate 01 · Molecular microbiology" }),
      el("h1", { className: "webgl-fallback__title", text: SCENE_SPEC.projectTitle }),
      el("p", { className: "webgl-fallback__subtitle", text: SCENE_SPEC.subtitle }),
      el("div", { className: "webgl-fallback__panel" }, [
        el("h2", { className: "webgl-fallback__heading", text: "The 3D specimen needs WebGL." }),
        el("p", {
          className: "webgl-fallback__text",
          text: "This browser or device could not create a WebGL context, so the interactive 3D scene cannot be drawn. The written clinical evidence, provenance notes and pathway remain available below.",
        }),
        el("p", { className: "webgl-fallback__detail", text: detail }),
        el("ul", { className: "webgl-fallback__list" }, [
          el("li", { text: "Enable hardware acceleration or WebGL in your browser settings, or try a current desktop or mobile browser." }),
          el("li", { text: "On remote desktops or locked-down devices, WebGL may be disabled by policy." }),
          el("li", { text: "The written clinical evidence below does not depend on WebGL." }),
        ]),
        el("div", { className: "webgl-fallback__actions" }, [btnEvidence, btnNotes]),
      ]),
      el("div", { className: "statement statement--static" }, [
        el("p", { className: "statement__separation" }, [
          el("span", { className: "statement__text", text: CLINICAL.headlineSeparation }),
        ]),
        el("p", { className: "statement__disclaimer", text: CLINICAL.disclaimer }),
      ]),
    ]),
  ]);

  const btnCloseEvidence = el("button", { className: "icon-btn drawer__close", attrs: { type: "button", "aria-label": "Close clinical evidence" } }, [svgIcon("close", 16)]) as HTMLButtonElement;
  const evidenceDrawer = el("aside", {
    className: "drawer drawer--evidence",
    attrs: { id: "evidence-drawer", "data-testid": "evidence-drawer", role: "dialog", "aria-modal": "true", "aria-labelledby": "evidence-title", "aria-hidden": "true" },
  }, [
    el("div", { className: "drawer__inner" }, [
      el("header", { className: "drawer__head" }, [
        el("div", { className: "drawer__heading" }, [
          el("span", { className: "micro-label", text: "Clinical evidence and provenance" }),
          el("h2", { className: "drawer__title", attrs: { id: "evidence-title" }, text: "What is shown, and what the evidence supports" }),
        ]),
        btnCloseEvidence,
      ]),
      el("div", { className: "drawer__body", attrs: { id: "evidence-body" } }, [evidenceView.element]),
    ]),
  ]);
  evidenceDrawer.hidden = true;

  const btnCloseNotes = el("button", { className: "icon-btn drawer__close", attrs: { type: "button", "aria-label": "Close lab notes" } }, [svgIcon("close", 16)]) as HTMLButtonElement;
  const notesDrawer = el("aside", {
    className: "drawer drawer--notes",
    attrs: { id: "notes-drawer", "data-testid": "notes-drawer", role: "dialog", "aria-modal": "true", "aria-labelledby": "notes-title", "aria-hidden": "true" },
  }, [
    el("div", { className: "drawer__inner" }, [
      el("header", { className: "drawer__head" }, [
        el("div", { className: "drawer__heading" }, [
          el("span", { className: "micro-label", text: "Lab notes" }),
          el("h2", { className: "drawer__title", attrs: { id: "notes-title" }, text: "How to read this specimen plate" }),
        ]),
        btnCloseNotes,
      ]),
      el("div", { className: "drawer__body", attrs: { id: "notes-body" } }, [notesView.element]),
    ]),
  ]);
  notesDrawer.hidden = true;

  const backdrop = el("div", { className: "drawer-backdrop", attrs: { "aria-hidden": "true" } });
  backdrop.hidden = true;

  const root = document.getElementById("app") ?? appRoot;
  root.append(fallback, backdrop, evidenceDrawer, notesDrawer);

  let open: "evidence" | "notes" | null = null;
  let lastFocus: HTMLElement | null = null;
  const setDrawer = (next: "evidence" | "notes" | null): void => {
    open = next;
    evidenceDrawer.hidden = next !== "evidence";
    evidenceDrawer.setAttribute("aria-hidden", next === "evidence" ? "false" : "true");
    notesDrawer.hidden = next !== "notes";
    notesDrawer.setAttribute("aria-hidden", next === "notes" ? "false" : "true");
    backdrop.hidden = next === null;
    fallback.inert = next !== null;
    if (next) {
      lastFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
      requestAnimationFrame(() => (next === "evidence" ? btnCloseEvidence : btnCloseNotes).focus());
    } else if (lastFocus) {
      lastFocus.focus();
      lastFocus = null;
    }
  };

  btnEvidence.addEventListener("click", () => setDrawer("evidence"));
  btnNotes.addEventListener("click", () => setDrawer("notes"));
  btnCloseEvidence.addEventListener("click", () => setDrawer(null));
  btnCloseNotes.addEventListener("click", () => setDrawer(null));
  backdrop.addEventListener("click", () => setDrawer(null));
  for (const [sectionId, button] of evidenceView.indexButtons) {
    button.addEventListener("click", () => {
      const target = evidenceView.sections.get(sectionId);
      if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  }
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && open) {
      setDrawer(null);
      event.preventDefault();
    }
  });
}
