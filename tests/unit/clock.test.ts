import { readdirSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import {
  CLOCK_SPEEDS,
  DEFAULT_FRAME_STEP,
  DEFAULT_SPEED,
  DEFAULT_TICK_SECONDS,
  DOCKING_DURATION_SECONDS,
  LYTIC_DURATION_SECONDS,
  SimClock,
  SimulationClock,
  advanceProgress,
  clampProgress,
  isClockSpeed,
  type ClockState,
} from "../../src/sim/index";

describe("clock constants", () => {
  it("exposes the expected defaults and speed presets", () => {
    expect(CLOCK_SPEEDS).toEqual([0.25, 0.5, 1, 2]);
    expect(DEFAULT_SPEED).toBe(1);
    expect(DEFAULT_FRAME_STEP).toBe(1 / 48);
    expect(DEFAULT_TICK_SECONDS).toBe(1 / 60);
    expect(DOCKING_DURATION_SECONDS).toBe(12);
    expect(LYTIC_DURATION_SECONDS).toBe(12);
    expect(isClockSpeed(0.25)).toBe(true);
    expect(isClockSpeed(0.5)).toBe(true);
    expect(isClockSpeed(1)).toBe(true);
    expect(isClockSpeed(2)).toBe(true);
    expect(isClockSpeed(3)).toBe(false);
    expect(isClockSpeed(0)).toBe(false);
    expect(isClockSpeed(Number.NaN)).toBe(false);
    expect(SimClock).toBe(SimulationClock);
  });

  it("clampProgress clamps to 0..1", () => {
    expect(clampProgress(-1)).toBe(0);
    expect(clampProgress(0.3)).toBe(0.3);
    expect(clampProgress(2)).toBe(1);
    expect(clampProgress(Number.NaN)).toBe(0);
  });
});

describe("SimulationClock construction", () => {
  it("starts paused at u = 0 with 1x speed and 12 s duration by default", () => {
    const clock = new SimulationClock();
    expect(clock.u).toBe(0);
    expect(clock.playing).toBe(false);
    expect(clock.speed).toBe(1);
    expect(clock.durationSeconds).toBe(12);
    expect(clock.frameStep).toBe(1 / 48);
    expect(clock.loop).toBe(false);
    expect(clock.getState()).toEqual({
      u: 0,
      playing: false,
      speed: 1,
      durationSeconds: 12,
      frameStep: 1 / 48,
      loop: false,
    } satisfies ClockState);
  });

  it("accepts options and clamps the initial u", () => {
    const clock = new SimulationClock({
      u: 2,
      playing: true,
      speed: 2,
      durationSeconds: 4,
      frameStep: 0.1,
      loop: true,
    });
    expect(clock.u).toBe(1);
    expect(clock.playing).toBe(true);
    expect(clock.speed).toBe(2);
    expect(clock.durationSeconds).toBe(4);
    expect(clock.frameStep).toBe(0.1);
    expect(clock.loop).toBe(true);

    expect(new SimulationClock({ u: -3 }).u).toBe(0);
  });

  it("rejects non-positive or non-finite speed, duration and frameStep", () => {
    expect(() => new SimulationClock({ speed: 0 })).toThrow(RangeError);
    expect(() => new SimulationClock({ speed: -1 })).toThrow(RangeError);
    expect(() => new SimulationClock({ speed: Number.NaN })).toThrow(RangeError);
    expect(() => new SimulationClock({ durationSeconds: 0 })).toThrow(RangeError);
    expect(() => new SimulationClock({ frameStep: Number.POSITIVE_INFINITY })).toThrow(RangeError);
  });
});

describe("SimulationClock play / pause / toggle / reset", () => {
  it("does not advance while paused", () => {
    const clock = new SimulationClock();
    expect(clock.update(1)).toBe(0);
    expect(clock.update(100)).toBe(0);
    expect(clock.playing).toBe(false);
  });

  it("advances proportionally to dt at 1x (12 s for a full sweep)", () => {
    const clock = new SimulationClock();
    clock.play();
    expect(clock.update(0.5)).toBeCloseTo(0.5 / 12, 15);
    expect(clock.update(5.5)).toBeCloseTo(0.5, 15);
    expect(clock.update(6)).toBe(1);
    expect(clock.playing).toBe(false);
  });

  it("scales update by speed 0.25x, 0.5x, 1x and 2x", () => {
    for (const speed of CLOCK_SPEEDS) {
      const clock = new SimulationClock({ durationSeconds: 12 });
      clock.setSpeed(speed);
      clock.play();
      expect(clock.update(3)).toBeCloseTo((3 * speed) / 12, 15);
    }
  });

  it("clamps at u = 1 and auto-pauses unless looping", () => {
    const clock = new SimulationClock({ playing: true });
    expect(clock.update(1000)).toBe(1);
    expect(clock.playing).toBe(false);
    expect(clock.update(1)).toBe(1);
    expect(clock.playing).toBe(false);
  });

  it("play() at u = 1 restarts from 0", () => {
    const clock = new SimulationClock({ u: 1 });
    expect(clock.play()).toBe(0);
    expect(clock.playing).toBe(true);
    expect(clock.update(6)).toBeCloseTo(0.5, 15);
  });

  it("toggle flips between playing and paused, with the same restart-at-end rule", () => {
    const clock = new SimulationClock({ u: 0.5 });
    expect(clock.toggle()).toBe(0.5);
    expect(clock.playing).toBe(true);
    expect(clock.toggle()).toBe(0.5);
    expect(clock.playing).toBe(false);

    clock.setU(1);
    expect(clock.toggle()).toBe(0);
    expect(clock.playing).toBe(true);
  });

  it("reset returns to 0 and pauses", () => {
    const clock = new SimulationClock({ u: 0.8, playing: true });
    expect(clock.reset()).toBe(0);
    expect(clock.playing).toBe(false);
    expect(clock.u).toBe(0);
  });

  it("setU clamps and does not change the play state", () => {
    const clock = new SimulationClock({ playing: true });
    expect(clock.setU(-0.5)).toBe(0);
    expect(clock.playing).toBe(true);
    expect(clock.setU(0.4)).toBe(0.4);
    expect(clock.playing).toBe(true);
    expect(clock.setU(1.5)).toBe(1);
  });
});

describe("SimulationClock stepping and fixed-step ticking", () => {
  it("stepForward / stepBackward move by 1/48 and pause playback", () => {
    const clock = new SimulationClock({ playing: true });
    expect(clock.stepForward()).toBeCloseTo(1 / 48, 15);
    expect(clock.playing).toBe(false);
    expect(clock.stepForward()).toBeCloseTo(2 / 48, 15);
    expect(clock.stepBackward()).toBeCloseTo(1 / 48, 15);
    expect(clock.playing).toBe(false);
  });

  it("48 forward steps cover 0..1 and steps clamp at the ends", () => {
    const clock = new SimulationClock();
    for (let i = 0; i < 48; i++) clock.stepForward();
    expect(clock.u).toBeCloseTo(1, 12);
    expect(clock.stepForward()).toBe(1);
    expect(clock.step(-99)).toBe(0);
    expect(clock.stepBackward()).toBe(0);
  });

  it("step(frames) accepts custom frame counts", () => {
    const clock = new SimulationClock({ frameStep: 0.05 });
    expect(clock.step(4)).toBeCloseTo(0.2, 12);
    expect(clock.step(-2)).toBeCloseTo(0.1, 12);
    expect(clock.step(0)).toBeCloseTo(0.1, 12);
  });

  it("tick() advances a fixed 1/60 s step while playing and is deterministic", () => {
    const clock = new SimulationClock({ durationSeconds: 2 });
    clock.play();
    for (let i = 0; i < 60; i++) clock.tick();
    expect(clock.u).toBeCloseTo(0.5, 12);

    const other = new SimulationClock({ durationSeconds: 2 });
    other.play();
    for (let i = 0; i < 60; i++) other.update(1 / 60);
    expect(other.u).toBeCloseTo(clock.u, 15);
    expect(other.getState()).toEqual(clock.getState());
  });

  it("tick() is a no-op while paused and accepts a custom dt", () => {
    const clock = new SimulationClock({ durationSeconds: 10 });
    expect(clock.tick()).toBe(0);
    clock.play();
    expect(clock.tick(0.5)).toBeCloseTo(0.05, 15);
  });

  it("loops back to the start when loop is enabled and keeps playing", () => {
    const clock = new SimulationClock({ durationSeconds: 1, loop: true, playing: true });
    expect(clock.update(1.25)).toBeCloseTo(0.25, 12);
    expect(clock.playing).toBe(true);
    expect(clock.update(0.5)).toBeCloseTo(0.75, 12);
    expect(clock.update(0.5)).toBeCloseTo(0.25, 12);
    expect(clock.playing).toBe(true);
    clock.setLoop(false);
    expect(clock.update(2)).toBe(1);
    expect(clock.playing).toBe(false);
  });

  it("two clocks with the same operation sequence stay identical", () => {
    const run = (): ClockState => {
      const clock = new SimulationClock({ durationSeconds: 5 });
      clock.play();
      clock.update(0.4);
      clock.update(0.4);
      clock.stepForward();
      clock.toggle();
      clock.update(1.1);
      return clock.getState();
    };
    expect(run()).toEqual(run());
  });
});

describe("SimulationClock setters", () => {
  it("setSpeed validates and changes future updates", () => {
    const clock = new SimulationClock({ durationSeconds: 12 });
    expect(clock.setSpeed(2)).toBe(2);
    clock.play();
    expect(clock.update(3)).toBeCloseTo(0.5, 15);
    expect(() => clock.setSpeed(0)).toThrow(RangeError);
    expect(() => clock.setSpeed(-2)).toThrow(RangeError);
    expect(() => clock.setSpeed(Number.NaN)).toThrow(RangeError);
    expect(clock.speed).toBe(2);
  });

  it("setDurationSeconds and setFrameStep validate and change future updates / steps", () => {
    const clock = new SimulationClock();
    clock.setDurationSeconds(4);
    expect(clock.durationSeconds).toBe(4);
    clock.play();
    expect(clock.update(2)).toBeCloseTo(0.5, 15);

    clock.setFrameStep(0.1);
    expect(clock.frameStep).toBe(0.1);
    expect(clock.stepForward()).toBeCloseTo(0.6, 15);

    expect(() => clock.setDurationSeconds(0)).toThrow(RangeError);
    expect(() => clock.setFrameStep(-1)).toThrow(RangeError);
  });

  it("getState returns a detached snapshot", () => {
    const clock = new SimulationClock({ u: 0.25, playing: true, speed: 0.5 });
    const snapshot = clock.getState();
    clock.update(1);
    expect(snapshot.u).toBe(0.25);
    expect(clock.u).toBeGreaterThan(0.25);
  });
});

describe("determinism constraints", () => {
  it("src/sim never schedules animation callbacks, wall-clock time or randomness", () => {
    const simDir = fileURLToPath(new URL("../../src/sim", import.meta.url));
    const files = readdirSync(simDir).filter((name) => name.endsWith(".ts"));
    expect(files.length).toBeGreaterThanOrEqual(6);
    for (const file of files) {
      const source = readFileSync(`${simDir}/${file}`, "utf8");
      for (const forbidden of [
        "requestAnimationFrame(",
        "setInterval(",
        "setTimeout(",
        "performance.now(",
        "Date.now(",
        "Math.random(",
      ]) {
        expect(source.includes(forbidden), `${file} must not contain ${forbidden}`).toBe(false);
      }
    }
  });
});

describe("advanceProgress", () => {
  it("returns u, deltaU and reachedEnd for normal steps", () => {
    expect(advanceProgress(0, 6, 1, 12)).toEqual({ u: 0.5, deltaU: 0.5, reachedEnd: false });
    expect(advanceProgress(0.5, 6, 1, 12)).toEqual({ u: 1, deltaU: 0.5, reachedEnd: true });
    expect(advanceProgress(0.9, 6, 1, 12)).toEqual({ u: 1, deltaU: 0.5, reachedEnd: true });
  });

  it("is a no-op for zero, negative or non-finite dt/speed/duration", () => {
    const start = { u: 0.25, deltaU: 0, reachedEnd: false };
    expect(advanceProgress(0.25, 0)).toEqual(start);
    expect(advanceProgress(0.25, -1)).toEqual(start);
    expect(advanceProgress(0.25, Number.NaN)).toEqual(start);
    expect(advanceProgress(0.25, 1, 0)).toEqual(start);
    expect(advanceProgress(0.25, 1, -2)).toEqual(start);
    expect(advanceProgress(0.25, 1, 1, 0)).toEqual(start);
  });

  it("clamps its starting u and never exceeds 1", () => {
    expect(advanceProgress(-1, 1, 1, 12).u).toBeCloseTo(1 / 12, 15);
    expect(advanceProgress(2, 1, 1, 12)).toEqual({
      u: 1,
      deltaU: 1 / 12,
      reachedEnd: true,
    });
  });
});
