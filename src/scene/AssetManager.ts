/**
 * Loads the per-zone GLBs exported by the Blender pipeline.
 *
 * Files live in public/assets/ and are addressed relative to the document base
 * so the Vite `base: "./"` build works from any sub-path. A manifest.json is
 * read when present (it carries byte sizes for progress reporting), but the
 * viewer never depends on it: missing manifest / missing GLB degrades to a
 * labelled procedural placeholder instead of breaking the exhibit.
 */
import { GLTFLoader, type GLTF } from "three/examples/jsm/loaders/GLTFLoader.js";
import type { AssetZoneId } from "../content/spec";
import type { AssetEntry } from "./types";

export const ASSET_ZONE_IDS: AssetZoneId[] = ["airway", "biofilm", "molecular", "pathway", "teaching"];

export interface AssetManifest {
  generatedAt?: string;
  zones?: { id: string; file?: string; bytes?: number; sha256?: string; nodes?: number; triangles?: number }[];
}

export class AssetLoadError extends Error {
  readonly zone: AssetZoneId;
  readonly url: string;
  readonly status: number | null;

  constructor(zone: AssetZoneId, url: string, message: string, status: number | null = null) {
    super(message);
    this.name = "AssetLoadError";
    this.zone = zone;
    this.url = url;
    this.status = status;
  }
}

function createEntry(id: AssetZoneId, file: string): AssetEntry {
  return {
    id,
    file,
    status: "idle",
    loadedBytes: 0,
    totalBytes: null,
    error: null,
    nodes: 0,
    meshes: 0,
    triangles: 0,
    source: "none",
    usedFallback: false,
  };
}

export class AssetManager {
  readonly baseUrl: string;
  private readonly loader = new GLTFLoader();
  private readonly fileNames = new Map<AssetZoneId, string>();
  private readonly entries = new Map<AssetZoneId, AssetEntry>();
  private readonly pending = new Map<AssetZoneId, Promise<GLTF>>();
  private readonly listeners = new Set<() => void>();

  constructor(baseUrl?: string) {
    this.baseUrl = baseUrl ?? new URL("assets/", document.baseURI).href;
    for (const id of ASSET_ZONE_IDS) {
      this.fileNames.set(id, `${id}.glb`);
      this.entries.set(id, createEntry(id, `${id}.glb`));
    }
  }

  subscribe(listener: () => void): () => void {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  private emit(): void {
    for (const listener of this.listeners) listener();
  }

  getEntry(id: AssetZoneId): AssetEntry {
    return this.entries.get(id) as AssetEntry;
  }

  getAllEntries(): Record<AssetZoneId, AssetEntry> {
    const out = {} as Record<AssetZoneId, AssetEntry>;
    for (const id of ASSET_ZONE_IDS) out[id] = this.getEntry(id);
    return out;
  }

  urlFor(id: AssetZoneId): string {
    return new URL(this.fileNames.get(id) ?? `${id}.glb`, this.baseUrl).href;
  }

  /** Optional: read public/assets/manifest.json for file names and byte sizes. */
  async loadManifest(signal?: AbortSignal): Promise<AssetManifest | null> {
    try {
      const response = await fetch(new URL("manifest.json", this.baseUrl).href, {
        signal,
        headers: { Accept: "application/json" },
      });
      if (!response.ok) return null;
      const json = (await response.json()) as AssetManifest;
      if (Array.isArray(json.zones)) {
        for (const zone of json.zones) {
          if (!zone || typeof zone.id !== "string") continue;
          const id = zone.id as AssetZoneId;
          if (!ASSET_ZONE_IDS.includes(id)) continue;
          if (typeof zone.file === "string" && /^[a-z0-9_-]+\.glb$/i.test(zone.file)) {
            this.fileNames.set(id, zone.file);
          }
          const entry = this.entries.get(id) as AssetEntry;
          entry.file = this.fileNames.get(id) as string;
          entry.manifest = {
            bytes: typeof zone.bytes === "number" ? zone.bytes : undefined,
            sha256: typeof zone.sha256 === "string" ? zone.sha256 : undefined,
            nodes: typeof zone.nodes === "number" ? zone.nodes : undefined,
            triangles: typeof zone.triangles === "number" ? zone.triangles : undefined,
          };
          if (typeof zone.bytes === "number") entry.totalBytes = zone.bytes;
        }
      }
      this.emit();
      return json;
    } catch {
      // Manifest is optional metadata; GLBs are loaded by conventional name.
      return null;
    }
  }

  /** Load one zone GLB. Concurrent calls for the same zone share one request. */
  loadZone(id: AssetZoneId, onProgress?: (loaded: number, total: number | null) => void): Promise<GLTF> {
    const existing = this.pending.get(id);
    if (existing) return existing;

    const promise = this.loadZoneInternal(id, onProgress).catch((error: unknown) => {
      this.pending.delete(id);
      throw error;
    });
    this.pending.set(id, promise);
    return promise;
  }

  private async loadZoneInternal(
    id: AssetZoneId,
    onProgress?: (loaded: number, total: number | null) => void,
  ): Promise<GLTF> {
    const entry = this.entries.get(id) as AssetEntry;
    const url = this.urlFor(id);
    entry.status = "loading";
    entry.error = null;
    entry.loadedBytes = 0;
    entry.usedFallback = false;
    this.emit();

    const fail = (message: string, status: number | null): never => {
      entry.status = "error";
      entry.source = "none";
      entry.error = message;
      this.emit();
      throw new AssetLoadError(id, url, message, status);
    };

    let response: Response;
    try {
      response = await fetch(url, { headers: { Accept: "model/gltf-binary, application/octet-stream, */*" } });
    } catch (error) {
      const detail = error instanceof Error ? error.message : String(error);
      return fail(`Could not load ${entry.file} (network error: ${detail}).`, null);
    }
    if (!response.ok) {
      return fail(`Could not load ${entry.file} (HTTP ${response.status}).`, response.status);
    }

    const contentType = (response.headers.get("content-type") ?? "").toLowerCase();
    const headerLength = Number(response.headers.get("content-length"));
    const total = Number.isFinite(headerLength) && headerLength > 0 ? headerLength : entry.totalBytes;
    if (total) entry.totalBytes = total;

    let buffer: ArrayBuffer;
    try {
      if (response.body) {
        const reader = response.body.getReader();
        const chunks: Uint8Array[] = [];
        let received = 0;
        for (;;) {
          const { done, value } = await reader.read();
          if (done) break;
          if (value) {
            chunks.push(value);
            received += value.byteLength;
            entry.loadedBytes = received;
            onProgress?.(received, entry.totalBytes);
            this.emit();
          }
        }
        const merged = new Uint8Array(received);
        let offset = 0;
        for (const chunk of chunks) {
          merged.set(chunk, offset);
          offset += chunk.byteLength;
        }
        buffer = merged.buffer;
      } else {
        buffer = await response.arrayBuffer();
        entry.loadedBytes = buffer.byteLength;
        onProgress?.(buffer.byteLength, entry.totalBytes);
        this.emit();
      }
    } catch (error) {
      const detail = error instanceof Error ? error.message : String(error);
      return fail(`Could not load ${entry.file} (transfer interrupted: ${detail}).`, null);
    }

    // Vite preview / SPA hosts may answer a missing asset with index.html and HTTP 200.
    const head = new Uint8Array(buffer, 0, Math.min(16, buffer.byteLength));
    const headText = String.fromCharCode(...head).trim().toLowerCase();
    if (contentType.includes("text/html") || headText.startsWith("<!do") || headText.startsWith("<html")) {
      return fail(`Could not load ${entry.file} (the server returned an HTML page instead of the GLB; the asset is missing).`, 404);
    }

    let gltf: GLTF;
    try {
      gltf = await this.loader.parseAsync(buffer, new URL(".", url).href);
    } catch (error) {
      const detail = error instanceof Error ? error.message : String(error);
      return fail(`Could not load ${entry.file} (invalid GLB data: ${detail}).`, null);
    }

    let nodes = 0;
    let meshes = 0;
    let triangles = 0;
    gltf.scene.traverse((obj) => {
      nodes += 1;
      const mesh = obj as unknown as { isMesh?: boolean; geometry?: { index?: { count: number } | null; attributes?: { position?: { count: number } } } };
      if (mesh.isMesh && mesh.geometry) {
        meshes += 1;
        const index = mesh.geometry.index;
        const position = mesh.geometry.attributes?.position;
        const count = index ? index.count : position ? position.count : 0;
        triangles += Math.floor(count / 3);
      }
    });
    entry.status = "loaded";
    entry.source = "glb";
    entry.nodes = nodes;
    entry.meshes = meshes;
    entry.triangles = triangles;
    entry.loadedBytes = entry.totalBytes ?? entry.loadedBytes;
    entry.error = null;
    this.emit();
    return gltf;
  }

  /** Record that a placeholder is being displayed for a zone whose GLB failed. */
  markFallback(id: AssetZoneId, error: string | null): void {
    const entry = this.entries.get(id) as AssetEntry;
    entry.status = "fallback";
    entry.source = "placeholder";
    entry.usedFallback = true;
    entry.error = error;
    this.emit();
  }

  /** Reset failed entries so the Retry action can request them again. */
  clearFailure(id: AssetZoneId): void {
    const entry = this.entries.get(id) as AssetEntry;
    if (entry.status === "error" || entry.status === "fallback") {
      entry.status = "idle";
      entry.error = null;
      entry.usedFallback = false;
      entry.source = "none";
      this.pending.delete(id);
    }
  }

  hasPending(id: AssetZoneId): boolean {
    const entry = this.entries.get(id) as AssetEntry;
    return entry.status === "loading" || entry.status === "loaded" || entry.status === "idle";
  }
}
