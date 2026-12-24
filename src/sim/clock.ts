/**
 * Deterministic simulation clock for the docking and lytic timelines.
 *
 * The clock is a plain, testable state machine: it never touches
 * `requestAnimationFrame`, `performance.now` or any other browser timer. The
 * render loop calls `update(dtSeconds)` (or the store's `update(dtSeconds)`)
 * with its own frame delta; tests can drive it with exact fixed steps via
 * `tick()` or `update(dtSeconds)`.
 *
 * Progress `u` is a normalised teaching progress in [0, 1], not a measured
 * physical time. `DOCKING_DURATION_SECONDS` and `LYTIC_DURATION_SECONDS`
 * choose how long a full 0 -> 1 sweep takes at 1x.
 */

import { clamp01 } from "./kinematics";

/** Playback speed presets exposed by the UI. */
export const CLOCK_SPEEDS = [0.25, 0.5, 1, 2] as const;

/** One of the supported playback speed presets. */
export type ClockSpeed = (typeof CLOCK_SPEEDS)[number];

export const DEFAULT_SPEED: ClockSpeed = 1;

/** UI step increment in progress units: 48 steps traverse 0 -> 1. */
export const DEFAULT_FRAME_STEP = 1 / 48;

/** Default fixed timestep (seconds) for `SimulationClock.tick()` in tests. */
export const DEFAULT_TICK_SECONDS = 1 / 60;

/** Seconds for a full 0 -> 1 sweep of the docking timeline at 1x. */
export const DOCKING_DURATION_SECONDS = 12;

/** Seconds for a full 0 -> 1 sweep of the lytic teaching timeline at 1x. */
export const LYTIC_DURATION_SECONDS = 12;

/** Type guard for the supported speed presets. */
export function isClockSpeed(value: number): value is ClockSpeed {
  return (CLOCK_SPEEDS as readonly number[]).includes(value);
}

/** Clamp a progress value to [0, 1]. Alias of `clamp01` for timeline APIs. */
export function clampProgress(u: number): number {
  return clamp01(u);
}

/** Result of one pure `advanceProgress` step. */
export interface ProgressAdvance {
  /** New progress, clamped to [0, 1]. */
  readonly u: number;
  /** Requested progress delta for this step before clamping (0 when nothing advanced). */
  readonly deltaU: number;
  /** True when the step reached or passed u = 1. */
  readonly reachedEnd: boolean;
}

/**
 * Pure progress advance used by both `SimulationClock` and the app store.
 *
 * `u` advances by `dtSeconds * speed / durationSeconds`. Invalid or
 * non-positive inputs are a no-op. The result is clamped to 1 and reports
 * `reachedEnd`; callers decide whether to stop or loop.
 */
export function advanceProgress(
  u: number,
  dtSeconds: number,
  speed: number = DEFAULT_SPEED,
  durationSeconds: number = DOCKING_DURATION_SECONDS,
): ProgressAdvance {
  const start = clamp01(u);
  if (
    !Number.isFinite(dtSeconds) ||
    dtSeconds <= 0 ||
    !Number.isFinite(speed) ||
    speed <= 0 ||
    !Number.isFinite(durationSeconds) ||
    durationSeconds <= 0
  ) {
    return { u: start, deltaU: 0, reachedEnd: false };
  }
  const deltaU = (dtSeconds * speed) / durationSeconds;
  const next = start + deltaU;
  if (next >= 1) {
    return { u: 1, deltaU, reachedEnd: true };
  }
  return { u: next, deltaU, reachedEnd: false };
}

/** Plain snapshot of a clock's state. */
export interface ClockState {
  readonly u: number;
  readonly playing: boolean;
  readonly speed: number;
  readonly durationSeconds: number;
  readonly frameStep: number;
  readonly loop: boolean;
}

/** Constructor options for `SimulationClock`. */
export interface SimulationClockOptions {
  /** Initial progress 0..1 (default 0). */
  readonly u?: number;
  /** Initial play state (default false). */
  readonly playing?: boolean;
  /** Positive playback speed multiplier (default 1). */
  readonly speed?: number;
  /** Seconds for a full 0 -> 1 sweep at 1x (default 12). */
  readonly durationSeconds?: number;
  /** Progress increment per step (default 1/48). */
  readonly frameStep?: number;
  /** Wrap from 1 back to 0 instead of pausing at the end (default false). */
  readonly loop?: boolean;
}

function assertPositiveFinite(value: number, name: string): void {
  if (!Number.isFinite(value) || value <= 0) {
    throw new RangeError(`${name} must be a positive finite number (received ${value})`);
  }
}

/**
 * Deterministic timeline clock with play/pause/toggle, fixed-step ticking,
 * frame stepping, reset and speed control.
 *
 * ```ts
 * const clock = new SimulationClock({ durationSeconds: DOCKING_DURATION_SECONDS });
 * clock.play();
 * const u = clock.update(frameDeltaSeconds); // clamped 0..1, auto-pauses at 1
 * ```
 *
 * All mutators return the current `u`.
 */
export class SimulationClock {
  private currentU: number;
  private isPlaying: boolean;
  private currentSpeed: number;
  private duration: number;
  private frame: number;
  private loopEnabled: boolean;

  constructor(options: SimulationClockOptions = {}) {
    const speed = options.speed ?? DEFAULT_SPEED;
    const durationSeconds = options.durationSeconds ?? DOCKING_DURATION_SECONDS;
    const frameStep = options.frameStep ?? DEFAULT_FRAME_STEP;
    assertPositiveFinite(speed, "speed");
    assertPositiveFinite(durationSeconds, "durationSeconds");
    assertPositiveFinite(frameStep, "frameStep");
    this.currentU = clamp01(options.u ?? 0);
    this.isPlaying = options.playing ?? false;
    this.currentSpeed = speed;
    this.duration = durationSeconds;
    this.frame = frameStep;
    this.loopEnabled = options.loop ?? false;
  }

  get u(): number {
    return this.currentU;
  }

  get playing(): boolean {
    return this.isPlaying;
  }

  get speed(): number {
    return this.currentSpeed;
  }

  get durationSeconds(): number {
    return this.duration;
  }

  get frameStep(): number {
    return this.frame;
  }

  get loop(): boolean {
    return this.loopEnabled;
  }

  /** Start playback. At u = 1 (non-looping) playback restarts from 0. */
  play(): number {
    if (this.currentU >= 1 && !this.loopEnabled) {
      this.currentU = 0;
    }
    this.isPlaying = true;
    return this.currentU;
  }

  /** Pause playback without changing u. */
  pause(): number {
    this.isPlaying = false;
    return this.currentU;
  }

  /** Toggle play/pause; same restart-at-end rule as `play()`. */
  toggle(): number {
    return this.isPlaying ? this.pause() : this.play();
  }

  /** Jump to an absolute progress (clamped 0..1). Does not change play state. */
  setU(u: number): number {
    this.currentU = clamp01(u);
    return this.currentU;
  }

  /** Set playback speed (any positive finite multiplier; presets in `CLOCK_SPEEDS`). */
  setSpeed(speed: number): number {
    assertPositiveFinite(speed, "speed");
    this.currentSpeed = speed;
    return this.currentSpeed;
  }

  /** Set how many seconds a full 0 -> 1 sweep takes at 1x. */
  setDurationSeconds(seconds: number): void {
    assertPositiveFinite(seconds, "durationSeconds");
    this.duration = seconds;
  }

  /** Set the progress increment used by `step()` / `stepForward()` / `stepBackward()`. */
  setFrameStep(seconds: number): void {
    assertPositiveFinite(seconds, "frameStep");
    this.frame = seconds;
  }

  /** Enable/disable looping at the end of the timeline. */
  setLoop(loop: boolean): void {
    this.loopEnabled = loop;
  }

  /** Reset to u = 0 and pause. */
  reset(): number {
    this.currentU = 0;
    this.isPlaying = false;
    return this.currentU;
  }

  /**
   * Advance by `dtSeconds` seconds when playing. Clamped to 0..1; reaching 1
   * pauses the clock unless `loop` is enabled. Returns the new `u`.
   */
  update(dtSeconds: number): number {
    if (!this.isPlaying) return this.currentU;
    const advance = advanceProgress(this.currentU, dtSeconds, this.currentSpeed, this.duration);
    if (advance.deltaU === 0) return this.currentU;
    if (advance.reachedEnd) {
      if (this.loopEnabled) {
        this.currentU = (this.currentU + advance.deltaU) % 1;
      } else {
        this.currentU = 1;
        this.isPlaying = false;
      }
      return this.currentU;
    }
    this.currentU = advance.u;
    return this.currentU;
  }

  /**
   * Fixed-step tick for deterministic loops and tests: advances by
   * `dtSeconds` (default 1/60 s) when playing. Returns the new `u`.
   */
  tick(dtSeconds: number = DEFAULT_TICK_SECONDS): number {
    return this.update(dtSeconds);
  }

  /** Pause and move by `frames` progress steps (negative goes backward). */
  step(frames: number): number {
    this.isPlaying = false;
    this.currentU = clamp01(this.currentU + frames * this.frame);
    return this.currentU;
  }

  /** Pause and step forward one frame (default 1/48 of the timeline). */
  stepForward(): number {
    return this.step(1);
  }

  /** Pause and step backward one frame (default 1/48 of the timeline). */
  stepBackward(): number {
    return this.step(-1);
  }

  /** Plain snapshot of the clock's state. */
  getState(): ClockState {
    return {
      u: this.currentU,
      playing: this.isPlaying,
      speed: this.currentSpeed,
      durationSeconds: this.duration,
      frameStep: this.frame,
      loop: this.loopEnabled,
    };
  }
}

/** Create a `SimulationClock`, optionally configured. */
export function createSimulationClock(options?: SimulationClockOptions): SimulationClock {
  return new SimulationClock(options);
}

/** Alias kept for consumers that prefer the shorter name. */
export { SimulationClock as SimClock };
