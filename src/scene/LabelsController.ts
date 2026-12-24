/**
 * Projected specimen labels: HTML buttons anchored to 3D points in zone-local
 * glTF coordinates. They stay optional (labels toggle), are filtered to the
 * active zone / lytic mode, and become clickable inspection targets.
 */
import * as THREE from "three";
import { blenderToThree, type AssetZoneId, type ZoneId } from "../content/spec";

export interface SceneLabelDef {
  id: string;
  text: string;
  zone: AssetZoneId;
  inspectId?: string;
  /** Anchor in Blender zone-local coordinates (converted to glTF on creation). */
  positionBl: [number, number, number];
  /** Optional camera filter. */
  cameras?: string[];
  lyticOnly?: boolean;
}

export const SCENE_LABELS: SceneLabelDef[] = [
  // Airway context: human tissue and environment, never phage hosts.
  { id: "airway-epithelium", text: "Ciliated epithelium (human tissue)", zone: "airway", positionBl: [-3.5, 4.5, 1.5] },
  { id: "airway-mucus", text: "Mucus layer", zone: "airway", positionBl: [-1.0, -1.0, -8.4] },
  {
    id: "airway-biofilm",
    text: "P. aeruginosa biofilm focus",
    zone: "airway",
    inspectId: "matrix",
    positionBl: [-2.6, -1.6, -8.6],
  },
  { id: "airway-droplets", text: "Nebulised carrier microdroplets", zone: "airway", positionBl: [4.2, 1.8, 5.5] },

  // Biofilm neighbourhood
  {
    id: "biofilm-rods",
    text: "P. aeruginosa rods",
    zone: "biofilm",
    inspectId: "outer_membrane",
    positionBl: [10, 6, 12],
  },
  { id: "biofilm-matrix", text: "EPS matrix (heterogeneous gel)", zone: "biofilm", inspectId: "matrix", positionBl: [-16, 12, 8] },
  { id: "biofilm-channel", text: "Interstitial channels", zone: "biofilm", positionBl: [20, 6, 20] },
  {
    id: "biofilm-pili",
    text: "Type IV pili and flagella",
    zone: "biofilm",
    inspectId: "pili",
    positionBl: [4, 12, 18],
  },

  // Molecular encounter (anchors follow the Blender viewport label positions)
  {
    id: "mol-capsid",
    text: "Capsid (gp32, T=7)",
    zone: "molecular",
    inspectId: "capsid",
    positionBl: [-70, -4, 12],
    cameras: ["phage_portrait", "receptor_docking", "envelope_cross_section"],
  },
  {
    id: "mol-decoration",
    text: "Head decoration (gp47, gp48)",
    zone: "molecular",
    inspectId: "decoration",
    positionBl: [-66.5, -1.5, 9],
    cameras: ["phage_portrait", "receptor_docking"],
  },
  {
    id: "mol-portal",
    text: "Portal (gp30, dodecamer)",
    zone: "molecular",
    inspectId: "portal",
    positionBl: [-70, -4, 2.4],
    cameras: ["phage_portrait", "receptor_docking", "envelope_cross_section"],
  },
  {
    id: "mol-fibres",
    text: "Six flexible fibres",
    zone: "molecular",
    inspectId: "fibres",
    positionBl: [-60, -9, 2],
    cameras: ["phage_portrait", "receptor_docking", "envelope_cross_section"],
  },
  {
    id: "mol-pili",
    text: "Type IV pili (host receptor)",
    zone: "molecular",
    inspectId: "pili",
    positionBl: [-82, -6, 10],
    cameras: ["phage_portrait", "receptor_docking", "envelope_cross_section"],
  },
  {
    id: "mol-om",
    text: "Outer membrane (LPS)",
    zone: "molecular",
    inspectId: "outer_membrane",
    positionBl: [-64, -9, 0],
    cameras: ["receptor_docking", "envelope_cross_section", "phage_portrait"],
  },
  {
    id: "mol-pg",
    text: "Peptidoglycan",
    zone: "molecular",
    inspectId: "peptidoglycan",
    positionBl: [-65, -5, -2.2],
    cameras: ["envelope_cross_section"],
  },
  {
    id: "mol-im",
    text: "Inner membrane",
    zone: "molecular",
    inspectId: "inner_membrane",
    positionBl: [-63, -7, -2.8],
    cameras: ["envelope_cross_section"],
  },
  {
    id: "mol-no-sheath",
    text: "Short non-contractile tail",
    zone: "molecular",
    inspectId: "nozzle",
    positionBl: [-69.5, -4, 6.2],
    cameras: ["phage_portrait", "receptor_docking"],
  },

  // Exploded view
  {
    id: "exp-capsid",
    text: "Capsid shell (gp32, gp47, gp48)",
    zone: "molecular",
    inspectId: "capsid",
    positionBl: [-64, -4, 17],
    cameras: ["exploded_molecular"],
  },
  {
    id: "exp-core",
    text: "Internal ejection core (gp35, gp36, gp37)",
    zone: "molecular",
    inspectId: "core",
    positionBl: [-66, -4, 11.5],
    cameras: ["exploded_molecular"],
  },
  {
    id: "exp-adaptor",
    text: "Adaptor ring (gp33) and portal (gp30)",
    zone: "molecular",
    inspectId: "adaptor",
    positionBl: [-67, -4, 7.5],
    cameras: ["exploded_molecular"],
  },
  {
    id: "exp-nozzle",
    text: "Nozzle (gp34, gp38) and channel (gp29)",
    zone: "molecular",
    inspectId: "nozzle",
    positionBl: [-68, -4, 3.5],
    cameras: ["exploded_molecular"],
  },

  // Separate conceptual teaching cell
  {
    id: "teach-cell",
    text: "Schematic teaching host bacterium",
    zone: "teaching",
    lyticOnly: true,
    positionBl: [165, 95, 8],
    cameras: ["teaching_lifecycle"],
  },
];

export interface LabelStats {
  enabled: boolean;
  total: number;
  visible: number;
}

interface LabelRuntime {
  def: SceneLabelDef;
  element: HTMLButtonElement;
  anchor: THREE.Vector3;
}

export class LabelsController {
  private readonly container: HTMLElement;
  private readonly items: LabelRuntime[] = [];
  private enabled = true;
  private activeZone: ZoneId = "airway";
  private activeCamera = "airway_overview";
  private lyticMode = false;
  private selectedInspect: string | null = null;
  private visibleCount = 0;
  private onSelect: (inspectId: string) => void;

  constructor(container: HTMLElement, onSelect: (inspectId: string) => void) {
    this.container = container;
    this.onSelect = onSelect;
    for (const def of SCENE_LABELS) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "scene-label";
      button.dataset.labelId = def.id;
      if (def.inspectId) button.dataset.inspect = def.inspectId;
      button.innerHTML = `<span class="scene-label__dot" aria-hidden="true"></span><span class="scene-label__text"></span>`;
      const text = button.querySelector(".scene-label__text");
      if (text) text.textContent = def.text;
      button.setAttribute("aria-label", `${def.text}${def.inspectId ? " - inspect structure" : ""}`);
      button.style.display = "none";
      if (def.inspectId) {
        button.addEventListener("click", () => this.onSelect(def.inspectId as string));
      } else {
        button.tabIndex = -1;
      }
      this.container.appendChild(button);
      this.items.push({
        def,
        element: button,
        anchor: new THREE.Vector3(...blenderToThree(def.positionBl)),
      });
    }
  }

  setEnabled(enabled: boolean): void {
    this.enabled = enabled;
    if (!enabled) {
      for (const item of this.items) item.element.style.display = "none";
      this.visibleCount = 0;
    }
  }

  setContext(zone: ZoneId, camera: string, lyticMode: boolean, selectedInspect: string | null): void {
    this.activeZone = zone;
    this.activeCamera = camera;
    this.lyticMode = lyticMode;
    this.selectedInspect = selectedInspect;
  }

  /**
   * Project and position labels; call once per rendered frame.
   * `safeTop` / `safeBottom` keep labels clear of the masthead, camera rail and dock.
   */
  update(camera: THREE.PerspectiveCamera, width: number, height: number, safeTop = 190, safeBottom = height - 300): void {
    if (!this.enabled) {
      this.visibleCount = 0;
      return;
    }
    let visible = 0;
    const v = new THREE.Vector3();
    for (const item of this.items) {
      const def = item.def;
      const zoneMatch =
        def.zone === "teaching" ? this.lyticMode && this.activeZone === "molecular" : def.zone === this.activeZone && !(this.lyticMode && def.zone === "molecular");
      const cameraMatch = !def.cameras || def.cameras.includes(this.activeCamera);
      const inspectMatch = !this.selectedInspect || def.inspectId === this.selectedInspect;
      if (!zoneMatch || !cameraMatch || !inspectMatch) {
        item.element.style.display = "none";
        continue;
      }
      v.copy(item.anchor).project(camera);
      const inFront = v.z > -1 && v.z < 1;
      const x = (v.x * 0.5 + 0.5) * width;
      const y = (-v.y * 0.5 + 0.5) * height;
      const inFrame = inFront && v.x > -0.94 && v.x < 0.94 && v.y > -0.9 && v.y < 0.9;
      // Keep labels clear of the top masthead / mobile rail and the bottom control dock.
      const clearOfChrome = y > safeTop && y < safeBottom;
      if (!inFrame || !clearOfChrome) {
        item.element.style.display = "none";
        continue;
      }
      item.element.style.display = "inline-flex";
      item.element.style.transform = `translate3d(${x.toFixed(1)}px, ${y.toFixed(1)}px, 0)`;
      visible += 1;
    }
    this.visibleCount = visible;
  }

  getStats(): LabelStats {
    return { enabled: this.enabled, total: this.items.length, visible: this.visibleCount };
  }
}
