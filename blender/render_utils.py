"""Cycles CPU rendering helpers with measured settings and atomic safe writes."""
import ctypes
import json
import os
import pathlib
import time
import bpy


class _PMC(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.c_uint32), ("PageFaultCount", ctypes.c_uint32),
        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def process_peak_mb() -> float:
    pmc = _PMC()
    pmc.cb = ctypes.sizeof(_PMC)
    h = ctypes.windll.kernel32.GetCurrentProcess()
    ok = ctypes.windll.psapi.GetProcessMemoryInfo(h, ctypes.byref(pmc), pmc.cb)
    return round(pmc.PeakWorkingSetSize / (1024 * 1024), 1) if ok else -1.0


def setup_compositor_finish(scene, enable=True, strength=0.08, threshold=1.6):
    """Configure non-deprecated Blender 5.3.1 compositor with restrained halation only."""
    for fx in list(scene.compositor_effects):
        scene.compositor_effects.remove(fx)
    if not enable:
        return
    fx = scene.compositor_effects.new("PF_RestrainedFinish")
    tree = bpy.data.node_groups.new("PF_CompositorFinish", "CompositorNodeTree")
    tree.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = tree.nodes.new("CompositorNodeRLayers")
    rl.location = (-320, 0)
    gl = tree.nodes.new("CompositorNodeGlare")
    gl.location = (0, 0)
    gl.inputs["Type"].default_value = "Fog Glow"
    gl.inputs["Threshold"].default_value = threshold
    gl.inputs["Strength"].default_value = strength
    out = tree.nodes.new("NodeGroupOutput")
    out.location = (300, 0)
    tree.links.new(rl.outputs["Image"], gl.inputs["Image"])
    tree.links.new(gl.outputs["Image"], out.inputs["Image"])
    fx.node_group = tree
    fx.enable_for_render = True


def apply_profile(scene, profile_cfg: dict):
    scene.render.engine = profile_cfg["engine"]
    if profile_cfg["engine"] == "CYCLES":
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "NONE"
        prefs.get_devices()
        scene.cycles.device = "CPU"
        scene.cycles.samples = profile_cfg["samples"]
        scene.cycles.use_adaptive_sampling = True
        scene.cycles.adaptive_threshold = profile_cfg["adaptive_threshold"]
        scene.cycles.use_denoising = profile_cfg["denoise"]
        if profile_cfg["denoise"]:
            scene.cycles.denoiser = "OPENIMAGEDENOISE"
        scene.cycles.max_bounces = profile_cfg["max_bounces"]
        scene.cycles.transmission_bounces = profile_cfg["transmission_bounces"]
        scene.cycles.volume_bounces = profile_cfg["volume_bounces"]
        scene.cycles.transparent_max_bounces = 8
        scene.cycles.sample_clamp_indirect = 6.0
        scene.cycles.use_light_tree = True
    scene.render.resolution_x = profile_cfg["width"]
    scene.render.resolution_y = profile_cfg["height"]
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    for cam in bpy.data.cameras:
        cam.dof.use_dof = profile_cfg.get("use_dof", True)


def render_safe_still(scene, camera, out_path: pathlib.Path, profile_cfg: dict) -> dict:
    apply_profile(scene, profile_cfg)
    scene.camera = camera
    out_path = pathlib.Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_name(out_path.stem + ".tmp_render.png")
    scene.render.filepath = str(tmp_path)
    rss_before = process_peak_mb()
    t0 = time.perf_counter()
    bpy.ops.render.render(write_still=True)
    dt = time.perf_counter() - t0
    rss_after = process_peak_mb()
    # Validate pixels nonblank before replacing target
    img = bpy.data.images.load(str(tmp_path))
    px = list(img.pixels)
    stride = max(4, (len(px) // 4 // 20000) * 4)
    samp = px[0::stride]
    mean_v = sum(samp) / max(1, len(samp))
    var_v = sum((v - mean_v) ** 2 for v in samp) / max(1, len(samp))
    std_v = var_v ** 0.5
    bpy.data.images.remove(img)
    ok = os.path.getsize(tmp_path) > 10000 and std_v > 0.01 and 0.005 < mean_v < 0.995
    if ok:
        os.replace(tmp_path, out_path)
    else:
        failed_path = out_path.with_name(out_path.stem + ".failed.png")
        os.replace(tmp_path, failed_path)
    return {
        "output": str(out_path),
        "camera": camera.name,
        "ok": bool(ok),
        "width": profile_cfg["width"],
        "height": profile_cfg["height"],
        "samples": profile_cfg.get("samples"),
        "engine": profile_cfg.get("engine"),
        "render_seconds": round(dt, 3),
        "peak_working_set_mb": rss_after,
        "pixel_mean": round(mean_v, 4),
        "pixel_std": round(std_v, 4),
        "rss_before_mb": rss_before,
    }
