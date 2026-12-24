/**
 * THE PHAGE FRONTIER - entry point.
 *
 * Boots the Three.js exhibit inside the static shell, installs the
 * window.__PHAGE_FRONTIER__ test hook, and degrades gracefully:
 *  - WebGL unavailable -> written fallback view (evidence + notes still work)
 *  - any other fatal error -> explicit error view with reload action
 */
import { PhageFrontierApp, WebGLUnavailableError } from "./ui/app";
import { installFallbackHook, installTestHook } from "./testHook";
import { renderWebGLFallback } from "./ui/webglFallback";
import { el } from "./ui/dom";

function renderFatalError(root: HTMLElement, message: string): void {
  const overlay = document.getElementById("overlay-root") ?? root;
  // Event listener rather than an inline onclick attribute: the production CSP
  // (vercel.json) sets script-src 'self', which blocks inline event handlers.
  const reloadButton = el("button", {
    className: "btn btn--primary",
    attrs: { type: "button", "data-testid": "fatal-reload" },
    text: "Reload exhibit",
  });
  reloadButton.addEventListener("click", () => {
    window.location.reload();
  });
  const panel = el("div", { className: "webgl-fallback", attrs: { role: "alert", "data-testid": "fatal-error" } }, [
    el("div", { className: "webgl-fallback__inner" }, [
      el("span", { className: "micro-label", text: "Specimen plate 01" }),
      el("h1", { className: "webgl-fallback__title", text: "THE PHAGE FRONTIER" }),
      el("div", { className: "webgl-fallback__panel" }, [
        el("h2", { className: "webgl-fallback__heading", text: "The exhibit could not start." }),
        el("p", { className: "webgl-fallback__text", text: message }),
        el("div", { className: "webgl-fallback__actions" }, [reloadButton]),
      ]),
    ]),
  ]);
  overlay.append(panel);
}

async function boot(): Promise<void> {
  const root = document.getElementById("app");
  if (!root) return;
  const app = new PhageFrontierApp(root);
  try {
    await app.init();
    installTestHook(app);
  } catch (error) {
    if (error instanceof WebGLUnavailableError) {
      renderWebGLFallback(root, error.message);
      installFallbackHook({
        ready: true,
        fallback: "webgl",
        error: error.message,
        title: "THE PHAGE FRONTIER",
        evidenceAccessible: true,
      });
    } else {
      const message = error instanceof Error ? error.message : String(error);
      renderFatalError(root, message);
      installFallbackHook({ ready: false, fallback: "fatal", error: message });
    }
  }
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", () => {
    void boot();
  });
} else {
  void boot();
}
