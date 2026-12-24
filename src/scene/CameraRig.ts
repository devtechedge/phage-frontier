/**
 * Smooth camera flights between the 8 shared-spec presets.
 *
 * Positions and targets are converted from Blender zone-local coordinates to
 * glTF/three.js coordinates before they reach this class. FOV is the vertical
 * field of view in degrees: fov = 2 * atan(12 / lensMm) for the 24 mm vertical
 * sensor used by the Blender cameras.
 */
import * as THREE from "three";
import type { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";

export interface CameraPose {
  position: THREE.Vector3;
  target: THREE.Vector3;
  fov: number;
}

interface Flight {
  from: CameraPose;
  to: CameraPose;
  start: number;
  duration: number;
  resolve: () => void;
}

function easeInOutCubic(t: number): number {
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}

function easeInOutQuint(t: number): number {
  return t < 0.5 ? 16 * t * t * t * t * t : 1 - Math.pow(-2 * t + 2, 5) / 2;
}

export class CameraRig {
  private readonly camera: THREE.PerspectiveCamera;
  private readonly controls: OrbitControls;
  private flight: Flight | null = null;
  private currentFov: number;

  constructor(camera: THREE.PerspectiveCamera, controls: OrbitControls) {
    this.camera = camera;
    this.controls = controls;
    this.currentFov = camera.fov;
  }

  get isFlying(): boolean {
    return this.flight !== null;
  }

  /** Snap immediately (used for the initial frame and resize reframing). */
  snapTo(pose: CameraPose): void {
    this.cancel();
    this.camera.position.copy(pose.position);
    this.controls.target.copy(pose.target);
    this.camera.fov = pose.fov;
    this.camera.updateProjectionMatrix();
    this.currentFov = pose.fov;
    this.camera.lookAt(pose.target);
    this.controls.update();
  }

  /** Animate to a pose. Resolves when the flight completes or is superseded. */
  flyTo(pose: CameraPose, durationMs = 1500, now = performance.now()): Promise<void> {
    this.cancel();
    if (durationMs <= 0) {
      this.snapTo(pose);
      return Promise.resolve();
    }
    const from: CameraPose = {
      position: this.camera.position.clone(),
      target: this.controls.target.clone(),
      fov: this.camera.fov,
    };
    // If the previous target is wildly far away (another scale zone), start the
    // interpolation from a point near the destination direction instead of
    // sweeping through empty space.
    const fromDistance = from.position.distanceTo(from.target);
    const toDistance = pose.position.distanceTo(pose.target);
    const ratio = fromDistance > 0 && toDistance > 0 ? Math.max(fromDistance / toDistance, toDistance / fromDistance) : 1;
    if (ratio > 6) {
      from.position.copy(pose.position).sub(pose.target).setLength(Math.max(toDistance * 1.35, 0.5)).add(pose.target);
      from.target.copy(pose.target);
    }
    this.controls.enabled = false;
    return new Promise<void>((resolve) => {
      this.flight = {
        from,
        to: {
          position: pose.position.clone(),
          target: pose.target.clone(),
          fov: pose.fov,
        },
        start: now,
        duration: durationMs,
        resolve,
      };
    });
  }

  cancel(): void {
    if (this.flight) {
      const flight = this.flight;
      this.flight = null;
      flight.resolve();
      this.controls.enabled = true;
    }
  }

  /** Advance the flight; called once per rendered frame. */
  update(now: number): void {
    const flight = this.flight;
    if (!flight) return;
    const raw = Math.min(1, Math.max(0, (now - flight.start) / flight.duration));
    const eased = flight.from.position.distanceTo(flight.to.position) > 150 ? easeInOutQuint(raw) : easeInOutCubic(raw);
    this.camera.position.lerpVectors(flight.from.position, flight.to.position, eased);
    this.controls.target.lerpVectors(flight.from.target, flight.to.target, eased);
    const fov = THREE.MathUtils.lerp(flight.from.fov, flight.to.fov, eased);
    if (Math.abs(fov - this.currentFov) > 0.0001) {
      this.camera.fov = fov;
      this.camera.updateProjectionMatrix();
      this.currentFov = fov;
    }
    this.camera.lookAt(this.controls.target);
    if (raw >= 1) {
      this.flight = null;
      this.controls.enabled = true;
      this.controls.update();
      flight.resolve();
    }
  }
}
