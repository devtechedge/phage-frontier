/**
 * THE PHAGE FRONTIER - public simulation API.
 *
 * Pure, framework-free TypeScript layer consumed by the Three.js scene and the
 * DOM interface. Nothing here touches the DOM, timers or `requestAnimationFrame`;
 * every function is deterministic.
 *
 * Modules:
 *  - `kinematics.ts` - exact Langmuir-gated LUZ19 docking kinematics ported from
 *    `blender/docking_kinematics.py`, plus stage/phase descriptions and fibre tips.
 *  - `lytic.ts`      - generic lytic-cycle teaching sequence (explicitly NOT a
 *    time-resolved LUZ19 movie; no timings, burst sizes or efficacy values).
 *  - `clock.ts`      - deterministic timeline clock and pure progress advance.
 *  - `scale.ts`      - typed scale stops, camera presets, zones and inspection
 *    items derived from `shared/scene_spec.json`.
 *  - `store.ts`      - `AppState`, pure reducer and the observable `AppStore`.
 *
 * Coordinate / unit conventions:
 *  - `originLocal`, `rotEulerLocal`, `tailDirLocal` and every `Vec3` from
 *    `kinematics.ts` are in molecular-zone local units (1 unit = 10 nm), the
 *    same local space as the exported LUZ19 GLB. `rotEulerLocal` is an XYZ Euler
 *    triple in radians using Blender's convention (R = Rz @ Ry @ Rx);
 *    `tailDirLocal` is the rotated local +Z unit vector.
 *  - Camera `posBl` / `targetBl` are Blender-local zone coordinates (Z up);
 *    glTF positions use (x, z, -y).
 *  - `u` is normalised teaching progress in [0, 1], never a measured time.
 */

export * from "./kinematics";
export * from "./lytic";
export * from "./clock";
export * from "./scale";
export * from "./store";
