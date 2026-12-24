# Hardware and Blender 5.3.1 Benchmark Report (Measured on Target Laptop)

Measured on **24 December 2026** directly on the user's laptop. Raw machine-readable logs are in `qa/hardware_benchmark.json`, `qa/blender_probe_1.json` to `blender_probe_4.json` and `qa/blender_logs/`. Raw scripts `qa/benchmark_render.py` and `qa/run_benchmarks.py` are included so the benchmark can be re-run.

## 1. Machine identity (CIM / OS queries)

| Property | Measured value |
|---|---|
| Laptop model | ASUSTeK Computer Inc. ASUS Vivobook 16 (`X1607QA_X1607QA`) |
| CPU | Qualcomm Snapdragon X (`X126100`), Oryon cores, 8 cores / 8 logical processors, base listed max clock 2956 MHz, `Architecture = 12` (ARM64) |
| RAM | 15.61 GB usable (16 GB class) |
| GPU | Qualcomm Adreno X1-45 integrated graphics, driver version `31.0.137.0`, display 1920 x 1200 |
| OS architecture | `Arm64` (`RuntimeInformation.OSArchitecture`) |
| Shell host process arch | Note: the tool's PowerShell host ran as `X64` (`ProcArch: X64`); Blender itself was verified native ARM64 |

## 2. Blender 5.3.1 installation and Python verification

- Executable: `C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`
- Version string: **Blender 5.3.1**, build date **2026-12-08**, commit hash `6dba84d904e6`, branch `blender-v5.3-release`.
- PE header machine field read directly from `blender.exe`: `0xaa64` (**ARM64 native binary**, confirmed). Link flags from `--version`: `/MACHINE:ARM64`.
- `platform.machine()` inside Blender Python: **`ARM64`** (64-bit pointers).
- Bundled Python: **Python 3.13.13** (`[MSC v.1944 64 bit (ARM64)]`), executable `C:\Program Files\Blender Foundation\Blender 5.3\5.3\python\bin\python.exe`. Bundled NumPy version: **2.3.4**.

## 3. Render devices and backends

- Render engines valid in 5.3.1: **`CYCLES`**, **`BLENDER_EEVEE`**, **`BLENDER_WORKBENCH`**. `BLENDER_EEVEE_NEXT` raises an enum error (do not use).
- Cycles `compute_device_type` enum values present: `NONE`, `CUDA`, `OPTIX` (HIP/oneAPI/Metal not compiled in). When set to `NONE`, `CUDA` or `OPTIX` and queried via `prefs.get_devices()`, the ONLY returned device is `Snapdragon(R) X - X126100 - Qualcomm(R) Oryon(TM) CPU` (type `CPU`). Startup log reports `CUEW initialization failed: Error opening the library` (no CUDA driver). Conclusion: **Cycles GPU rendering on Adreno is NOT available; Cycles CPU is the path-traced production engine.**
- Cycles denoiser options: ONLY `OPENIMAGEDENOISE` is exposed (`OPTIX` enum absent). OpenImageDenoise on ARM64 CPU was tested in real renders and produced clean non-black output (see visual check below).
- Default startup GPU backend preference in `-b`: `OPENGL`. Tested explicitly with `--gpu-backend opengl` and `--gpu-backend vulkan`.

## 4. Representative scene benchmark

Representative scene built in Blender 5.3.1 from scratch (seed 4217, not the final scene but a stress test of the materials we plan):
- 104,644 triangles in scene.
- Materials: translucent protein shell (Transmission 0.45, IOR 1.48, Subsurface Weight 0.25, Coat Weight 0.6, **Thin Film Thickness 380 nm**), metallic/satin collar, 24 sheath rings, curve-based fibres converted to mesh, wet subsurface bacterial membrane with procedural Noise-to-Bump, 260 instanced porin objects + 140 instanced transmission droplets, inner emissive/SSS coils.
- Lighting: 3 area lights, dark world (0.012, 0.022, 0.035), low-density Principled Volume box (density 0.006, anisotropy 0.3).
- Camera: 50 mm lens, DOF enabled at f/4.0.
- Colour management: `AgX` view transform, `AgX - Medium High Contrast` look, exposure 0.

Each suite ran in an **isolated fresh Blender process** (`-b --factory-startup --python-exit-code 1`). Peak working set measured externally via `psapi.GetProcessMemoryInfo` after process exit.

| Engine / backend | Resolution | Samples / settings | Render time (s) | Pixel mean / std | Peak working set | Verdict |
|---|---|---|---|---|---|---|
| Cycles CPU | 960 x 540 | 32 spp, adaptive 0.05, OIDN denoise on | **26.06** | mean 0.3765, std 0.1862 | 2,070.3 MB (process peak across both Cycles runs) | Clean, deterministic, usable for Standard previews and path-traced stills |
| Cycles CPU | 1920 x 1080 | 64 spp, adaptive 0.05, OIDN denoise on | **190.27** (3 min 10 s) | mean 0.3756, std 0.1864 | 2,070.3 MB | Clean, publication-grade reference quality at ~3.2 min per frame with heavy transmission + volume + DOF. Production hero stills with lighter volumes and bounce caps are faster |
| EEVEE (`--gpu-backend opengl`) | 960 x 540 | 32 TAA samples, raytracing off, first run in process | **25.79** (shader compilation included) | mean 0.2967, std 0.1727 | 3,215.6 MB (process peak across 3 EEVEE renders) | Consistent |
| EEVEE (`--gpu-backend opengl`) | 960 x 540 | 32 TAA samples, raytracing off, second run | **11.01** | mean **0.2967**, std **0.1727** | same process | Identical pixel statistics to run 1 |
| EEVEE (`--gpu-backend opengl`) | 960 x 540 | 32 TAA samples, raytracing on | **18.87** | mean 0.3008, std 0.172 | same process | Works and consistent |
| EEVEE (`--gpu-backend vulkan`) | 960 x 540 | 32 TAA samples, raytracing off, run 1 | **17.01** | mean **0.2862**, std 0.1976 | 1,984.0 MB | First frame looks normal (dark studio render) |
| EEVEE (`--gpu-backend vulkan`) | 960 x 540 | 32 TAA samples, raytracing off, run 2 (identical scene) | **2.74** | mean **0.6837**, std 0.1361 | same process | **FAIL: washed-out milky cyan-white frame** on identical scene |
| EEVEE (`--gpu-backend vulkan`) | 960 x 540 | 32 TAA samples, raytracing on | **5.34** | mean **0.6798**, std 0.1306 | same process | Still washed out |

Visual verification with image inspection tool:
- Cycles 32 spp 540p render (`qa/bench_cycles_32_540p.png`): clean exposure, intact AgX highlights, legible translucent capsid and fibre geometry.
- Vulkan EEVEE run 1 (`qa/bench_eevee_vulkan_run1_ok.png`) vs run 2 (`qa/bench_eevee_vulkan_run2_corrupt.png`): run 1 is a correctly exposed dark-background render; run 2 is severely overexposed with bleached-out background and washed-out materials. Exit code was 0 for all runs, proving that exit codes alone cannot validate renders on this machine.

Additional machine-specific evidence from prior verified sessions in workspace memory (`~/.agents/memory/domains/endplate/` and skill `blender-interactive-3d-pipeline`): Blender 5.3.1 EEVEE on this laptop also produces corrupted frames (red speckles, blackouts, tile artifacts) after roughly **15-45 frames in a single process**. Therefore:

1. **Final hero stills and camera plates:** rendered with **Cycles CPU + OpenImageDenoise**, written to temporary files and atomically renamed only on success, so failed renders never overwrite last known-good outputs.
2. **Vulkan backend is disqualified** for production EEVEE on this driver (`31.0.137.0`). EEVEE fallback, if used, must force `--gpu-backend opengl` and render short PNG still ranges in fresh processes (8-12 frames per process, one job at a time) with frame continuity checks.
3. **Smooth full-length animation film** is produced by deterministic frame-by-frame capture from the live Three.js WebGL runtime in system Chrome (`channel: 'chrome'`, hardware Adreno via ANGLE/D3D11), and Blender's own animation timeline is additionally verified with Cycles-rendered keyframe stills. Both provenance statements are documented in `README.md` and `docs/QA.md`.

## 5. Verified Blender 5.3.1 Python API facts (used by all scripts in this repo)

All probed by executing `bpy` in the installed binary, not from older docs:

- `scene.render.engine`: use `'CYCLES'` or `'BLENDER_EEVEE'` (`'BLENDER_EEVEE_NEXT'` invalid).
- View transforms available by assignment: `'AgX'`, `'Filmic'`, `'Standard'`, `'Khronos PBR Neutral'`, `'Raw'`. AgX look strings require the `'AgX - '` prefix: `'AgX - Medium High Contrast'`, `'AgX - High Contrast'`, `'AgX - Base Contrast'`, `'AgX - Punchy'` (plain `'Medium High Contrast'` raises an enum error).
- `bpy.data.materials.new()` already has `use_nodes == True` by default. Setting `mat.use_nodes = True` works but emits a deprecation warning (slated removal in 6.0); our scripts **never set `use_nodes`**.
- Principled BSDF socket names in 5.3.1 include: `'Base Color'`, `'Metallic'`, `'Roughness'`, `'IOR'`, `'Alpha'`, `'Subsurface Weight'`, `'Subsurface Radius'`, `'Subsurface Scale'`, `'Transmission Weight'`, `'Coat Weight'`, `'Coat Roughness'`, `'Sheen Weight'`, `'Emission Color'`, `'Emission Strength'`, `'Thin Film Thickness'`, `'Thin Film IOR'`. Legacy `'Transmission'` or `'Clearcoat'` names do not exist.
- Compositor: `scene.node_tree` **does not exist** (`hasattr` is False). `scene.compositing_node_group` exists but emits a deprecation warning. The non-deprecated 5.3.1 API is:
  - `fx = scene.compositor_effects.new("Finish")` (`SceneCompositorEffect` with `.node_group` and `.enable_for_render`)
  - Build `CompositorNodeTree` with interface output socket `name="Image", socket_type="NodeSocketColor"` and a `NodeGroupOutput` node.
  - `CompositorNodeGlare` in 5.3.1 uses a **`NodeSocketMenu` input socket named `"Type"`** with string values `'Bloom'`, `'Fog Glow'`, `'Ghosts'`, `'Streaks'`, `'Simple Star'`, `'Sun Beams'`, `'Kernel'` (default is `'Streaks'`, so set `'Fog Glow'` or `'Bloom'` explicitly!). Threshold and Strength are also input sockets (`gl.inputs["Threshold"].default_value`, `gl.inputs["Strength"].default_value`).
- Geometry Nodes modifier input values: `mod["Socket_1"] = value` fails (`id properties not supported`) AND `mod.properties.inputs["Socket_1"].value = value` fails (`IDPropertyGroup` has no `.value` attribute). **Working syntax verified in 5.3.1: `mod.properties.inputs[socket_identifier]["value"] = value`** (each entry is an `IDPropertyGroup` with keys `value`, `type`, `attribute_name`).
- `bpy.ops.mesh.primitive_...` operators exist and work, but scripts prefer `bmesh` mesh construction for reproducibility where convenient; `bm.verts.ensure_lookup_table()` called before indexed access after vertex creation.

## 6. Quality profiles derived from measurements

| Profile | Engine | Resolution | Samples / denoise | Target use and expected time on this laptop |
|---|---|---|---|---|
| Draft | Cycles CPU | 800 x 450 | 16 spp, adaptive 0.08, OIDN on | Rapid layout and critique checks (~10-25 s per still depending on zone complexity) |
| Standard | Cycles CPU | 1280 x 720 | 36 spp, adaptive 0.05, OIDN on | Iterative review and critique loops (~45-90 s per still) |
| Hero | Cycles CPU | 1920 x 1080 | 64 spp, adaptive 0.04, OIDN on (bounce caps max 8, transmission 6, volume 0-1) | Final hero stills (~2-4 min per still, verified by actual render timings logged to `qa/timings.json`) |
| Web live runtime | Three.js 0.186 `WebGLRenderer` (WebGL2) on Adreno via ANGLE/D3D11 | DPR capped 1.75 desktop, 1.25 mobile; `?quality=low` caps DPR at 1 and disables post FX | Real-time interactive | Live visitor experience and deterministic film capture |
