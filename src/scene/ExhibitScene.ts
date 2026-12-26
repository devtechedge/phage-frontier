/**
 * THE PHAGE FRONTIER - Three.js exhibit scene.
 *
 * Responsibilities:
 *  - WebGLRenderer (antialias, AgX tone mapping, sRGB output), procedural
 *    RoomEnvironment IBL (no network requests), hemisphere + key/rim lights.
 *  - OrbitControls orbit / zoom / pan with damping, limits and touch support.
 *  - Lazy per-zone GLB loading with progress; procedural placeholder fallback.
 *  - Camera preset flights (positions, targets, lens-derived FOV) from shared spec.
 *  - Zone visibility, inspection isolation, docking state, lytic teaching mode.
 *
 * The DOM/app layer drives this class; it never touches the DOM except through
 * the labels container it is given.
 */
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import type { GLTF } from "three/examples/jsm/loaders/GLTFLoader.js";
import {
  CAMERA_BY_KEY,
  ZONES,
  blenderToThree,
  fovFromLens,
  type AssetZoneId,
  type CameraSpec,
  type ZoneId,
} from "../content/spec";
import { ASSET_ZONE_IDS, AssetManager } from "./AssetManager";
import { CameraRig, type CameraPose } from "./CameraRig";
import { DockingController } from "./DockingController";
import { InspectionController } from "./InspectionController";
import { LabelsController } from "./LabelsController";
import { LyticController } from "./LyticController";
import { buildFallbackZone } from "./fallback";
import { MaterialLibrary } from "./materialLibrary";
import type {
  AssetEntry,
  DockingVisualState,
  LyticVisualState,
  SceneInfo,
  ZoneRuntime,
  ZoneStats,
} from "./types";

export class WebGLUnavailableError extends Error {
  constructor(message = "WebGL is not available in this browser or device.") {
    super(message);
    this.name = "WebGLUnavailableError";
  }
}

export interface ExhibitSceneOptions {
  canvas: HTMLCanvasElement;
  labelsContainer: HTMLElement;
  assets: AssetManager;
  onInspectLabel: (inspectId: string) => void;
  onAssetsChanged?: () => void;
}

const ZONE_CAMERA_DEFAULT: Record<ZoneId, string> = {
  airway: "airway_overview",
  biofilm: "biofilm_surface",
  molecular: "phage_portrait",
  pathway: "therapeutic_pathway",
};

function countSceneNodes(root: THREE.Object3D): { nodes: number; meshes: number; triangles: number } {
  let nodes = 0;
  let meshes = 0;
  let triangles = 0;
  root.traverse((obj) => {
    nodes += 1;
    const mesh = obj as THREE.Mesh;
    if (mesh.isMesh && mesh.geometry) {
      meshes += 1;
      const index = mesh.geometry.index;
      const position = mesh.geometry.attributes.position;
      const count = index ? index.count : position ? position.count : 0;
      triangles += Math.floor(count / 3);
    }
  });
  return { nodes, meshes, triangles };
}

export class ExhibitScene {
  readonly assets: AssetManager;
  private readonly canvas: HTMLCanvasElement;
  private readonly renderer: THREE.WebGLRenderer;
  private readonly scene: THREE.Scene;
  private readonly camera: THREE.PerspectiveCamera;
  private readonly controls: OrbitControls;
  private readonly rig: CameraRig;
  private readonly inspection = new InspectionController();
  private readonly docking = new DockingController();
  private readonly lytic = new LyticController();
  private readonly labels: LabelsController;
  private readonly materials: MaterialLibrary;

  private readonly zoneRuntime = new Map<AssetZoneId, ZoneRuntime>();
  private molecularContent: THREE.Object3D | null = null;

  private currentZone: ZoneId = "airway";
  private activeCameraKey = "airway_overview";
  private lyticMode = false;
  private selectedInspect: string | null = null;
  private dockState: DockingVisualState | null = null;
  private lyticState: LyticVisualState | null = null;

  private width = 1;
  private height = 1;
  private pixelRatio = 1;
  private readonly webglRendererName: string;
  private readonly softwareRenderer: boolean;
  private readonly toneMappingName: string;
  private readonly resizeObserver: ResizeObserver | null = null;

  private rafId: number | null = null;
  private running = false;
  private lastNow = 0;
  private frames = 0;
  private fps = 0;
  private fpsAccum = 0;
  private fpsFrames = 0;
  private userMoved = false;
  private safeTop = 190;
  private safeBottom = 0;
  private onFrame: ((dtSeconds: number) => void) | null = null;
  private readonly onAssetsChanged?: () => void;
  private pendingCamera: string | null = null;
  private flightCounter = 0;

  constructor(options: ExhibitSceneOptions) {
    this.canvas = options.canvas;
    this.assets = options.assets;
    this.onAssetsChanged = options.onAssetsChanged;

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({
        canvas: options.canvas,
        antialias: true,
        alpha: false,
        powerPreference: "high-performance",
        failIfMajorPerformanceCaveat: false,
      });
    } catch {
      throw new WebGLUnavailableError(
        "The browser could not create a WebGL context. Hardware acceleration may be disabled, or WebGL may be unsupported on this device.",
      );
    }
    if (!renderer.getContext()) {
      renderer.dispose();
      throw new WebGLUnavailableError();
    }
    this.renderer = renderer;

    const gl = renderer.getContext();
    let rendererName = "WebGL";
    try {
      const debugInfo = gl.getExtension("WEBGL_debug_renderer_info");
      rendererName = debugInfo
        ? String(gl.getParameter(debugInfo.UNMASKED_RENDERER_WEBGL))
        : String(gl.getParameter(gl.RENDERER));
    } catch {
      rendererName = String(gl.getParameter(gl.RENDERER));
    }
    this.webglRendererName = rendererName;
    this.softwareRenderer = /swiftshader|llvmpipe|softpipe|software|basic render/i.test(rendererName);
    // Centralised material upgrade table (src/scene/materialLibrary.ts). The quality
    // tier is chosen once from the detected renderer / device hints (or ?materials=).
    const nav = navigator as Navigator & { deviceMemory?: number };
    this.materials = new MaterialLibrary({
      softwareRenderer: this.softwareRenderer,
      deviceMemoryGb: typeof nav.deviceMemory === "number" ? nav.deviceMemory : null,
      hardwareConcurrency: typeof nav.hardwareConcurrency === "number" ? nav.hardwareConcurrency : null,
      search: typeof window !== "undefined" ? window.location.search : "",
    });

    renderer.outputColorSpace = THREE.SRGBColorSpace;
    const agx = (THREE as unknown as { AgXToneMapping?: THREE.ToneMapping }).AgXToneMapping;
    renderer.toneMapping = agx ?? THREE.ACESFilmicToneMapping;
    this.toneMappingName = agx !== undefined ? "AgX" : "ACESFilmic";
    renderer.toneMappingExposure = 0.95;
    renderer.setClearColor(0x070d0f, 1);
    renderer.shadowMap.enabled = false;

    this.pixelRatio = Math.min(window.devicePixelRatio || 1, this.softwareRenderer ? 1 : 2);
    renderer.setPixelRatio(this.pixelRatio);
    this.measure();
    renderer.setSize(this.width, this.height, false);

    this.scene = new THREE.Scene();
    this.scene.name = "PhageFrontierScene";
    this.scene.background = new THREE.Color(0x070d0f);
    this.scene.fog = new THREE.FogExp2(0x070d0f, 0.00035);

    this.camera = new THREE.PerspectiveCamera(36.9, this.width / this.height, 0.05, 12000);
    this.camera.name = "ExhibitCamera";

    this.controls = new OrbitControls(this.camera, options.canvas);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.075;
    this.controls.rotateSpeed = 0.55;
    this.controls.zoomSpeed = 0.85;
    this.controls.panSpeed = 0.7;
    this.controls.screenSpacePanning = true;
    this.controls.minDistance = 0.5;
    this.controls.maxDistance = 4000;
    this.controls.minPolarAngle = 0.02;
    this.controls.maxPolarAngle = Math.PI * 0.985;
    this.controls.target.set(0, 0, 0);
    this.controls.touches = { ONE: THREE.TOUCH.ROTATE, TWO: THREE.TOUCH.DOLLY_PAN };
    this.controls.mouseButtons = {
      LEFT: THREE.MOUSE.ROTATE,
      MIDDLE: THREE.MOUSE.DOLLY,
      RIGHT: THREE.MOUSE.PAN,
    };
    this.controls.addEventListener("start", () => {
      this.userMoved = true;
    });

    this.rig = new CameraRig(this.camera, this.controls);

    // Procedural image-based lighting: RoomEnvironment is generated locally, zero network requests.
    try {
      const pmrem = new THREE.PMREMGenerator(renderer);
      const envScene = new RoomEnvironment();
      const envTexture = pmrem.fromScene(envScene, 0.04).texture;
      this.scene.environment = envTexture;
      // Raised from 0.32 when the material library was added: clearcoat / sheen / ior
      // only read when the PMREM environment contributes a visible specular lobe.
      this.scene.environmentIntensity = 0.48;
      pmrem.dispose();
    } catch {
      // Environment map is a refinement; lights below still provide a complete look.
    }

    this.setupLights();

    this.labels = new LabelsController(options.labelsContainer, options.onInspectLabel);

    // Initial pose from the opening camera.
    this.currentZone = "airway";
    this.activeCameraKey = "airway_overview";
    this.rig.snapTo(this.poseForCamera("airway_overview"));
    this.updateControlLimits("airway_overview");
    this.labels.setContext(this.currentZone, this.activeCameraKey, false, null);

    if (typeof ResizeObserver !== "undefined") {
      this.resizeObserver = new ResizeObserver(() => this.handleResize());
      this.resizeObserver.observe(this.canvas.parentElement ?? this.canvas);
    }
    window.addEventListener("resize", this.handleResize);
  }

  private setupLights(): void {
    // Tuned against the exported GLB material base colours with AgX tone mapping.
    const hemisphere = new THREE.HemisphereLight(0xd6e9e5, 0x1c2624, 0.62);
    hemisphere.name = "Exhibit_hemisphere";
    this.scene.add(hemisphere);

    const key = new THREE.DirectionalLight(0xfff1dd, 1.75);
    key.name = "Exhibit_key";
    key.position.set(18, 30, 16);
    this.scene.add(key);

    const rim = new THREE.DirectionalLight(0x9fd2e2, 0.95);
    rim.name = "Exhibit_rim";
    rim.position.set(-20, 14, -24);
    this.scene.add(rim);

    const fill = new THREE.DirectionalLight(0xd7c4a8, 0.3);
    fill.name = "Exhibit_fill";
    fill.position.set(-10, -18, 14);
    this.scene.add(fill);
  }

  private measure(): void {
    const parent = this.canvas.parentElement;
    const w = parent?.clientWidth || window.innerWidth || 1;
    const h = parent?.clientHeight || window.innerHeight || 1;
    this.width = Math.max(1, Math.floor(w));
    this.height = Math.max(1, Math.floor(h));
  }

  /** Compute the vertical band of the viewport not covered by chrome (for scene labels). */
  private measureChrome(): void {
    if (typeof document === "undefined") return;
    const dock = document.getElementById("dock");
    const dockTop = dock ? dock.getBoundingClientRect().top : this.height - 240;
    if (this.width <= 900) {
      const actions = document.querySelector(".top-actions") as HTMLElement | null;
      const rail = document.querySelector(".camera-rail") as HTMLElement | null;
      const chromeBottom = Math.max(
        actions ? actions.getBoundingClientRect().bottom : 0,
        rail ? rail.getBoundingClientRect().bottom : 0,
      );
      this.safeTop = chromeBottom + 8;
    } else {
      this.safeTop = 190;
    }
    this.safeBottom = dockTop - 10;
  }

  private readonly handleResize = (): void => {
    this.measure();
    this.measureChrome();
    this.pixelRatio = Math.min(window.devicePixelRatio || 1, this.softwareRenderer ? 1 : 2);
    this.renderer.setPixelRatio(this.pixelRatio);
    this.renderer.setSize(this.width, this.height, false);
    this.camera.aspect = this.width / this.height;
    this.camera.updateProjectionMatrix();
    if (!this.userMoved && !this.rig.isFlying) {
      this.rig.snapTo(this.poseForCamera(this.activeCameraKey));
    }
  };

  // ---------------------------------------------------------------------------
  // Asset / zone management
  // ---------------------------------------------------------------------------

  getZoneRuntime(id: AssetZoneId): ZoneRuntime | undefined {
    return this.zoneRuntime.get(id);
  }

  isZoneLoaded(id: AssetZoneId): boolean {
    return this.zoneRuntime.has(id);
  }

  /**
   * Load a zone GLB into the scene. If `allowFallback` is true, a missing or broken
   * GLB produces a clearly-labelled procedural placeholder instead of an error.
   */
  async ensureZone(id: AssetZoneId, allowFallback = true): Promise<ZoneRuntime> {
    const existing = this.zoneRuntime.get(id);
    if (existing) return existing;

    const entry = this.assets.getEntry(id);
    const group = new THREE.Group();
    group.name = `Zone_${id}`;

    try {
      const gltf: GLTF = await this.assets.loadZone(id);
      const content = gltf.scene;
      content.name = `${id}_content`;
      // Upgrade the flattened GLB materials BEFORE inspection indexes the group,
      // so InspectionController caches the MeshPhysicalMaterial instances and its
      // highlight/dim clones derive from them.
      this.materials.applyToZone(id, content);
      content.updateMatrixWorld(true);
      group.add(content);
      this.scene.add(group);
      group.updateMatrixWorld(true);
      const counts = countSceneNodes(content);
      const runtime: ZoneRuntime = {
        id,
        group,
        gltf,
        status: "loaded",
        nodes: counts.nodes,
        meshes: counts.meshes,
        triangles: counts.triangles,
        createdFallback: false,
        file: entry.file,
      };
      this.zoneRuntime.set(id, runtime);
      this.registerZoneContent(id, runtime);
      this.onAssetsChanged?.();
      return runtime;
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      if (!allowFallback) throw error;
      const fallback = buildFallbackZone(id);
      group.add(fallback);
      this.scene.add(group);
      group.updateMatrixWorld(true);
      const counts = countSceneNodes(fallback);
      this.assets.markFallback(id, message);
      const runtime: ZoneRuntime = {
        id,
        group,
        gltf: null,
        status: "fallback",
        nodes: counts.nodes,
        meshes: counts.meshes,
        triangles: counts.triangles,
        createdFallback: true,
        file: entry.file,
      };
      this.zoneRuntime.set(id, runtime);
      this.registerZoneContent(id, runtime);
      this.onAssetsChanged?.();
      return runtime;
    }
  }

  /** Remove a placeholder runtime so a retry can load the real GLB. */
  async reloadZone(id: AssetZoneId, allowFallback = true): Promise<ZoneRuntime> {
    const existing = this.zoneRuntime.get(id);
    if (existing) {
      this.scene.remove(existing.group);
      if (id === "molecular") this.molecularContent = null;
      this.zoneRuntime.delete(id);
    }
    this.assets.clearFailure(id);
    return this.ensureZone(id, allowFallback);
  }

  private registerZoneContent(id: AssetZoneId, runtime: ZoneRuntime): void {
    this.inspection.indexGroup(runtime.group);
    if (id === "molecular") {
      const content = runtime.gltf ? runtime.gltf.scene : runtime.group.children[0];
      this.molecularContent = content ?? null;
      this.docking.bind(runtime.group);
      if (this.dockState) this.docking.apply(this.dockState);
    }
    if (id === "teaching") {
      this.lytic.bind(runtime.group, runtime.status === "loaded" ? "glb" : "fallback");
      if (this.lyticState) this.lytic.apply(this.lyticState);
    }
    this.applyVisibility();
    this.applyLabelsContext();
    if (this.selectedInspect) {
      this.inspection.apply(this.selectedInspect);
    }
  }

  private applyVisibility(): void {
    for (const [id, runtime] of this.zoneRuntime) {
      if (id === "teaching") continue;
      runtime.group.visible = id === this.currentZone;
    }
    const teaching = this.zoneRuntime.get("teaching");
    if (teaching) teaching.group.visible = this.currentZone === "molecular" && this.lyticMode;
    if (this.molecularContent) this.molecularContent.visible = !this.lyticMode;
    else if (this.currentZone === "molecular") {
      // Fallback molecular content lives directly under the zone group.
      const molecular = this.zoneRuntime.get("molecular");
      if (molecular) {
        for (const child of molecular.group.children) {
          if (child.name !== "teaching") child.visible = !this.lyticMode;
        }
      }
    }
  }

  private applyLabelsContext(): void {
    this.labels.setContext(this.currentZone, this.activeCameraKey, this.lyticMode, this.selectedInspect);
  }

  // ---------------------------------------------------------------------------
  // Camera
  // ---------------------------------------------------------------------------

  private poseForCamera(key: string): CameraPose {
    const spec: CameraSpec | undefined = CAMERA_BY_KEY.get(key);
    if (!spec) {
      return {
        position: new THREE.Vector3(13.5, 13, 27),
        target: new THREE.Vector3(-1, -2.5, -0.5),
        fov: 36.9,
      };
                 }
                 const target = new THREE.Vector3(...blenderToThree(spec.target_bl));
                 const position = new THREE.Vector3(...blenderToThree(spec.pos_bl));
                 // Keep the complete six-fibre silhouette clear of the fixed masthead on
                 // desktop and the taller mobile stack. Small web-only framing nudges do
                 // not change the scientific placement or the Blender camera spec.
                 if (key === "phage_portrait") {
                   target.y += 0.8;
                   position.y += 0.8;
                 } else if (key === "exploded_molecular") {
                   // Small web-only margin so the uppermost capsid half and the
                   // lowermost channel ring clear the fixed chrome on desktop.
                   position.sub(target).multiplyScalar(1.12).add(target);
                   target.y -= 1.8;
                   position.y -= 1.8;
                 } else if (key === "receptor_docking") {
                   target.y -= 0.15;
                   position.y -= 0.15;
                 } else if (key === "envelope_cross_section") {
                   // Lift the open cutaway and genome delivery coil clear of the bottom control dock.
                   target.y -= 1.4;
                   position.y -= 1.4;
                 } else if (key === "therapeutic_pathway") {
                   // The 54 mm hero lens fills a 16:9 plate edge to edge. On the web
                   // the inspector panel covers the right fifth of the canvas, so back
                   // off to the previous 42 mm-equivalent framing: all five step cards
                   // and the evidence card stay clear of it.
                   position.sub(target).multiplyScalar(54 / 42).add(target);
                 }
                 const aspect = this.width / Math.max(1, this.height);
                 if (aspect < 1) {
                   // Portrait viewports lose horizontal field of view; pull back a little so the
                   // specimen remains framed on phones.
                   let factor = Math.min(1.65, 1 + (1 - aspect) * 0.95);
                   if (key === "therapeutic_pathway") {
                     // The 84-unit display board is wider than the other subjects; it needs a
                     // deeper pull-back or its near corners leave a phone frame.
                     factor = Math.min(2.0, 1 + (1 - aspect) * 1.45);
                   }
                   position.sub(target).multiplyScalar(factor).add(target);
                   if (key === "airway_overview") {
                     // The localised plaque sits on the lower/back wall. In a tall phone frame
                     // the control dock covers the lower third, so aim lower to lift the plaque
                     // into the visible band between the masthead and the dock.
                     target.y -= 2.2;
                     position.y -= 2.2;
                   } else if (key === "receptor_docking") {
                     // On phones the control sheet covers the lower third. Back off a little more
                     // and aim lower so the capsid and all six fibre tips clear the control sheet.
                     const mobileDockFactor = Math.min(2.1, 1 + (1 - aspect) * 1.6);
                     position.sub(target).multiplyScalar(mobileDockFactor / factor).add(target);
                     target.y -= 5.5;
                     position.y -= 5.5;
                   }
                 }
                 return { position, target, fov: fovFromLens(spec.lensMm) };
  }

  private updateControlLimits(key: string): void {
    const pose = this.poseForCamera(key);
    const distance = pose.position.distanceTo(pose.target);
    this.controls.minDistance = Math.max(0.4, distance * 0.08);
    this.controls.maxDistance = Math.max(60, distance * 9);
  }

  getActiveCameraKey(): string {
    return this.activeCameraKey;
  }

  /** Fly to a camera preset. Loads the zone first if needed. */
  async selectCamera(key: string, options: { durationMs?: number; immediate?: boolean } = {}): Promise<void> {
    const spec = CAMERA_BY_KEY.get(key);
    if (!spec) return;
    this.pendingCamera = key;
    await this.ensureZone(spec.zone, true);
    if (this.pendingCamera !== key) return;
    this.pendingCamera = null;

    this.activeCameraKey = key;
    this.currentZone = spec.zone;
    this.userMoved = false;
    this.applyVisibility();
    this.updateControlLimits(key);
    this.docking.setExploded(key === "exploded_molecular");
    this.applyLabelsContext();

    const pose = this.poseForCamera(key);
    const duration = options.immediate ? 0 : (options.durationMs ?? 1500);
    this.flightCounter += 1;
    const flightId = this.flightCounter;
    await this.rig.flyTo(pose, duration);
    if (flightId === this.flightCounter) {
      // Flight completed without being superseded.
      this.controls.update();
    }
  }

  /** Re-snap to the active preset (used when the window is resized before any manual orbit). */
  reframeActiveCamera(): void {
    if (!this.userMoved && !this.rig.isFlying) {
      this.rig.snapTo(this.poseForCamera(this.activeCameraKey));
    }
  }

  // ---------------------------------------------------------------------------
  // State application
  // ---------------------------------------------------------------------------

  setDockingState(state: DockingVisualState): void {
    this.dockState = state;
    this.docking.apply(state);
  }

  setLyticState(state: LyticVisualState): void {
    this.lyticState = state;
    this.lytic.apply(state);
  }

  setLyticMode(on: boolean): void {
    if (this.lyticMode === on) return;
    this.lyticMode = on;
    this.applyVisibility();
    this.applyLabelsContext();
  }

  setCocktail(on: boolean): void {
    this.docking.setCocktail(on);
  }

  setResistance(on: boolean): void {
    this.docking.setResistance(on);
  }

  setExploded(on: boolean): void {
    this.docking.setExploded(on);
  }

  setShowLabels(on: boolean): void {
    this.labels.setEnabled(on);
  }

  /** Adjust opacity of matrix meshes with the conceptual biofilm-barrier slider. */
  setBiofilmDensity(density: number): void {
    const d = Math.min(1, Math.max(0, density));
    const baseMaterials = this.inspection.getBaseMaterialsForInspect("matrix");
    const opacity = 0.16 + 0.56 * d;
    for (const material of baseMaterials) {
      // Keep the exported translucent-gel hierarchy (e.g. EPS sheet 0.45 / socket 0.60)
      // while the slider sets the overall level; materials authored opaque behave exactly
      // as before (scale = 1, opacity = 0.16 + 0.56 * d).
      const authored = typeof material.userData?.pfAuthoredOpacity === "number" ? material.userData.pfAuthoredOpacity : 1;
      const opacityScale = authored < 1 ? authored / 0.42 : 1;
      material.transparent = true;
      material.opacity = Math.min(1, opacity * opacityScale);
      material.depthWrite = false;
      material.needsUpdate = true;
    }
    if (this.selectedInspect) {
      this.inspection.invalidateMaterialCaches();
      this.inspection.apply(this.selectedInspect);
    }
  }

  setInspection(selected: string | null): void {
    this.selectedInspect = selected;
    this.inspection.apply(selected);
    this.applyLabelsContext();
  }

  getInspectionStats() {
    return this.inspection.getStats();
  }

  getInspectionCounts(): Record<string, number> {
    return this.inspection.countByInspectId();
  }

  // ---------------------------------------------------------------------------
  // Render loop
  // ---------------------------------------------------------------------------

  setFrameCallback(callback: ((dtSeconds: number) => void) | null): void {
    this.onFrame = callback;
  }

  start(): void {
    if (this.running) return;
    this.running = true;
    this.lastNow = performance.now();
    const tick = (now: number): void => {
      if (!this.running) return;
      this.rafId = requestAnimationFrame(tick);
      const dt = Math.min(0.1, Math.max(0, (now - this.lastNow) / 1000)) || 1 / 60;
      this.lastNow = now;

      if (this.onFrame) this.onFrame(dt);
      this.rig.update(now);
      this.controls.update();
      this.docking.update(dt);
      if (this.frames === 0 || this.frames % 20 === 0) this.measureChrome();
      this.labels.update(this.camera, this.width, this.height, this.safeTop, this.safeBottom);
      this.renderer.render(this.scene, this.camera);

      this.frames += 1;
      this.fpsAccum += dt;
      this.fpsFrames += 1;
      if (this.fpsAccum >= 0.5) {
        this.fps = this.fpsFrames / this.fpsAccum;
        this.fpsAccum = 0;
        this.fpsFrames = 0;
      }
    };
    this.rafId = requestAnimationFrame(tick);
  }

  stop(): void {
    this.running = false;
    if (this.rafId !== null) {
      cancelAnimationFrame(this.rafId);
      this.rafId = null;
    }
  }

  // ---------------------------------------------------------------------------
  // Diagnostics
  // ---------------------------------------------------------------------------

  getZoneStats(id: AssetZoneId): ZoneStats {
    const runtime = this.zoneRuntime.get(id);
    const entry: AssetEntry = this.assets.getEntry(id);
    return {
      id,
      status: runtime ? (runtime.status === "loaded" ? "loaded" : "fallback") : entry.status,
      source: runtime ? (runtime.status === "loaded" ? "glb" : "placeholder") : entry.source,
      file: entry.file,
      nodes: runtime?.nodes ?? entry.nodes,
      meshes: runtime?.meshes ?? entry.meshes,
      triangles: runtime?.triangles ?? entry.triangles,
      error: entry.error,
      loadedBytes: entry.loadedBytes,
      totalBytes: entry.totalBytes,
    };
  }

  getInfo(): SceneInfo {
    const assets = {} as Record<AssetZoneId, ZoneStats>;
    for (const id of ASSET_ZONE_IDS) assets[id] = this.getZoneStats(id);
    const dockingInfo = this.docking.getInfo();
    const lyticInfo = this.lytic.getInfo();
    const teachingRuntime = this.zoneRuntime.get("teaching");
    const cameraPos = this.camera.position;
    const controlsTarget = this.controls.target;
    return {
      webgl: true,
      webglRenderer: this.webglRendererName,
      activeZone: this.currentZone,
      visibleZones: [...this.zoneRuntime.values()].filter((r) => r.group.visible).map((r) => r.id),
      activeCamera: this.activeCameraKey,
      cameraPosition: [cameraPos.x, cameraPos.y, cameraPos.z],
      cameraTarget: [controlsTarget.x, controlsTarget.y, controlsTarget.z],
      cameraFov: this.camera.fov,
      cameraDistance: cameraPos.distanceTo(controlsTarget),
      flying: this.rig.isFlying,
      assets,
      inspection: {
        selected: this.selectedInspect,
        highlightedMeshes: this.inspection.getStats().highlightedMeshes,
        dimmedMeshes: this.inspection.getStats().dimmedMeshes,
        matchedIds: this.inspection.getStats().matchedIds,
        available: this.inspection.getStats().available,
      },
      luz19: {
        rootFound: dockingInfo.rootFound,
        rootSource: dockingInfo.rootSource,
        position: dockingInfo.position,
        quaternion: dockingInfo.quaternion,
        fibres: dockingInfo.fibres,
        morphTargets: dockingInfo.morphTargets,
        dnaPacked: dockingInfo.dnaPacked,
        dnaDelivery: dockingInfo.dnaDelivery,
        coreChannel: dockingInfo.coreChannel,
        cocktailNodes: dockingInfo.cocktailNodes,
        piliFull: dockingInfo.piliFull,
        piliReduced: dockingInfo.piliReduced,
        exploded: dockingInfo.exploded,
      },
      lytic: {
        active: this.lyticMode,
        teachingNodes: teachingRuntime?.nodes ?? lyticInfo.teachingNodes,
        teachingSource: teachingRuntime ? (teachingRuntime.status === "loaded" ? "glb" : "fallback") : lyticInfo.source,
        molecularContentHidden: this.lyticMode && this.molecularContent !== null,
      },
      labels: this.labels.getStats(),
      frames: this.frames,
      fps: Math.round(this.fps * 10) / 10,
    };
  }

  getExtraInfo() {
    return {
      toneMapping: this.toneMappingName,
      softwareRenderer: this.softwareRenderer,
      pixelRatio: this.pixelRatio,
      size: [this.width, this.height] as [number, number],
      materials: this.materials.getReport(),
      renderer: {
        drawCalls: this.renderer.info.render.calls,
        triangles: this.renderer.info.render.triangles,
        lines: this.renderer.info.render.lines,
        points: this.renderer.info.render.points,
        programs: this.renderer.info.programs?.length ?? 0,
        geometries: this.renderer.info.memory.geometries,
        textures: this.renderer.info.memory.textures,
      },
      docking: this.docking.getInfo(),
      lytic: this.lytic.getInfo(),
      phase: this.dockState?.phase ?? null,
      lyticPhase: this.lyticState?.stageLabel ?? null,
    };
  }

  getCurrentZone(): ZoneId {
    return this.currentZone;
  }

  /** Lightweight per-frame camera metrics used by the HUD scale bar. */
  getViewMetrics(): { width: number; height: number; fov: number; distance: number; aspect: number } {
    return {
      width: this.width,
      height: this.height,
      fov: this.camera.fov,
      distance: this.camera.position.distanceTo(this.controls.target),
      aspect: this.camera.aspect,
    };
  }

  getZoneLabel(zone: ZoneId): string {
    return ZONES[zone].label;
  }

  getDefaultCameraForZone(zone: ZoneId): string {
    return ZONE_CAMERA_DEFAULT[zone];
  }

  dispose(): void {
    this.stop();
    window.removeEventListener("resize", this.handleResize);
    this.resizeObserver?.disconnect();
    this.controls.dispose();
    this.inspection.dispose();
    this.materials.dispose();
    this.renderer.dispose();
  }
}
