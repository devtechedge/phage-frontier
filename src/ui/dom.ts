/** Tiny typed DOM helpers. No framework, no runtime dependencies. */

type Child = Node | string | number | null | undefined | false;

export interface ElOptions {
  className?: string;
  text?: string;
  html?: string;
  attrs?: Record<string, string | number | boolean | null | undefined>;
  dataset?: Record<string, string>;
  on?: { [K in keyof HTMLElementEventMap]?: (event: HTMLElementEventMap[K]) => void };
}

export function el<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  options: ElOptions = {},
  children: Child[] = [],
): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  if (options.className) node.className = options.className;
  if (options.text !== undefined) node.textContent = options.text;
  if (options.html !== undefined) node.innerHTML = options.html;
  if (options.attrs) {
    for (const [name, value] of Object.entries(options.attrs)) {
      if (value === null || value === undefined || value === false) continue;
      node.setAttribute(name, value === true ? "" : String(value));
    }
  }
  if (options.dataset) {
    for (const [name, value] of Object.entries(options.dataset)) node.dataset[name] = value;
  }
  if (options.on) {
    for (const [name, handler] of Object.entries(options.on)) {
      if (handler) node.addEventListener(name, handler as EventListener);
    }
  }
  for (const child of children) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

export function svgIcon(name: string, size = 16): HTMLSpanElement {
  const span = document.createElement("span");
  span.className = "icon";
  span.setAttribute("aria-hidden", "true");
  span.innerHTML = ICONS[name] ?? "";
  const svg = span.firstElementChild;
  if (svg) {
    svg.setAttribute("width", String(size));
    svg.setAttribute("height", String(size));
  }
  return span;
}

/** Inline SVG icons (stroke-based, restrained, no emoji). */
export const ICONS: Record<string, string> = {
  virion: `<svg viewBox="0 0 32 32" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M16 3.5 26.5 9.6v12.2L16 27.8 5.5 21.8V9.6L16 3.5Z" stroke="currentColor" stroke-width="1.3"/><path d="M16 8.2 22.6 12v7.6L16 23.3 9.4 19.6V12L16 8.2Z" stroke="currentColor" stroke-width="1.1" opacity=".7"/><path d="M14.6 27.6v3.2M17.4 27.6v3.2M10.8 25.4l-2.2 2.2M21.2 25.4l2.2 2.2M6 17l-2.6 1.5M26 17l2.6 1.5" stroke="currentColor" stroke-width="1.1" stroke-linecap="round"/><circle cx="16" cy="15.8" r="1.6" fill="currentColor"/></svg>`,
  play: `<svg viewBox="0 0 16 16" fill="currentColor" xmlns="http://www.w3.org/2000/svg"><path d="M4.5 2.8 13 8l-8.5 5.2V2.8Z"/></svg>`,
  pause: `<svg viewBox="0 0 16 16" fill="currentColor" xmlns="http://www.w3.org/2000/svg"><rect x="3.5" y="2.8" width="3.1" height="10.4" rx=".6"/><rect x="9.4" y="2.8" width="3.1" height="10.4" rx=".6"/></svg>`,
  stepBack: `<svg viewBox="0 0 16 16" fill="currentColor" xmlns="http://www.w3.org/2000/svg"><path d="M3.2 3h1.6v10H3.2z"/><path d="M13 3.2 5.8 8 13 12.8V3.2Z"/></svg>`,
  stepForward: `<svg viewBox="0 0 16 16" fill="currentColor" xmlns="http://www.w3.org/2000/svg"><path d="M11.2 3h1.6v10h-1.6z"/><path d="M3 3.2 10.2 8 3 12.8V3.2Z"/></svg>`,
  reset: `<svg viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M3 3.5v9M13 3.5v9" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/><path d="M8.8 4.4 5.4 8l3.4 3.6V4.4Z" fill="currentColor"/></svg>`,
  close: `<svg viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="m3.5 3.5 9 9m0-9-9 9" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>`,
  evidence: `<svg viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M3 2.5h7.2L13 5.3v8.2H3V2.5Z" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/><path d="M10 2.7v2.8h2.8M5.2 8h5.6M5.2 10.4h4" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/></svg>`,
  notes: `<svg viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M3 13.2 3.7 9.7l6.6-6.6 2.6 2.6-6.6 6.6L3 13.2Z" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/><path d="m9.2 4.2 2.6 2.6M3.4 13l2.5-.6" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/></svg>`,
  inspect: `<svg viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg"><circle cx="8" cy="8" r="4.4" stroke="currentColor" stroke-width="1.3"/><path d="M8 1.6v3M8 11.4v3M1.6 8h3M11.4 8h3" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/><circle cx="8" cy="8" r="1.2" fill="currentColor"/></svg>`,
  chevronDown: `<svg viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="m4 6 4 4 4-4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
  chevronUp: `<svg viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="m4 10 4-4 4 4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
  arrowUpRight: `<svg viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M4.5 11.5 11.5 4.5M6 4.5h5.5V10" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
  ruler: `<svg viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg"><rect x="1.8" y="5" width="12.4" height="6" rx="1" stroke="currentColor" stroke-width="1.2"/><path d="M4.4 5v2.2M6.8 5v1.5M9.2 5v2.2M11.6 5v1.5" stroke="currentColor" stroke-width="1.1" stroke-linecap="round"/></svg>`,
  reticle: `<svg viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M8 2v3M8 11v3M2 8h3M11 8h3" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/><circle cx="8" cy="8" r="3" stroke="currentColor" stroke-width="1.3"/></svg>`,
  info: `<svg viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg"><circle cx="8" cy="8" r="6" stroke="currentColor" stroke-width="1.3"/><path d="M8 7.2v4M8 4.7v.6" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/></svg>`,
  sun: `<svg viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg"><circle cx="8" cy="8" r="3" stroke="currentColor" stroke-width="1.3"/><path d="M8 1.2v2M8 12.8v2M1.2 8h2M12.8 8h2M3.2 3.2l1.4 1.4M11.4 11.4l1.4 1.4M12.8 3.2l-1.4 1.4M4.6 11.4l-1.4 1.4" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/></svg>`,
  moon: `<svg viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M13.4 9.7A5.8 5.8 0 0 1 6.3 2.6a5.8 5.8 0 1 0 7.1 7.1Z" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/></svg>`,
};
