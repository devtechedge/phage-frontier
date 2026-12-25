import bpy
import json
import math
import pathlib
from mathutils import Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = pathlib.Path(__file__).resolve().parent
data = json.loads((ROOT / "blender" / "data" / "luz19_heavy_atoms.json").read_text(encoding="utf-8"))
proto = data["prototypes"][0]
RADII = {"C": 0.0350, "N": 0.0330, "O": 0.0320, "S": 0.0360, "P": 0.0360}

variants = [
    ("D_r100_res020", 1.0, 0.020, 3, 8000),
    ("E_r092_res022", 0.92, 0.022, 4, 6000),
    ("F_r105_res025", 1.05, 0.025, 4, 5000),
]

for tag, rscale, res, smooth_iters, target in variants:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.render.resolution_x = 420
    scene.render.resolution_y = 420
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    mb = bpy.data.metaballs.new("mb")
    mb.resolution = res
    mb.render_resolution = res
    mb.threshold = 0.6
    for (x, y, z), elem in zip(proto["heavy_atoms_nm"], proto["elements"]):
        el = mb.elements.new()
        el.type = "BALL"
        el.co = (x * 0.1, y * 0.1, z * 0.1)
        el.radius = RADII.get(elem, 0.019) * rscale
        el.stiffness = 2.0
    src = bpy.data.objects.new("src", mb)
    scene.collection.objects.link(src)
    bpy.ops.object.select_all(action="DESELECT")
    src.select_set(True)
    bpy.context.view_layer.objects.active = src
    bpy.ops.object.convert(target="MESH")
    conv = bpy.context.view_layer.objects.active
    sm = conv.modifiers.new("Smooth", "SMOOTH")
    sm.factor = 0.55
    sm.iterations = smooth_iters
    base_tris = sum(len(p.vertices) - 2 for p in conv.data.polygons)
    if target and base_tris > target:
        de = conv.modifiers.new("Decimate", "DECIMATE")
        de.ratio = target / base_tris
    mat = bpy.data.materials.new("Protein")
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.36, 0.58, 0.59, 1)
    bsdf.inputs["Roughness"].default_value = 0.34
    bsdf.inputs["Coat Weight"].default_value = 0.12
    conv.data.materials.append(mat)
    for p in conv.data.polygons:
        p.use_smooth = True

    world = bpy.data.worlds.new("W")
    scene.world = world
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.012, 0.018, 0.022, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0

    def area(name, loc, energy, size):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = size
        ob = bpy.data.objects.new(name, ld)
        ob.location = loc
        scene.collection.objects.link(ob)
        ob.rotation_euler = (Vector((0, 0, 0)) - ob.location).to_track_quat("-Z", "Y").to_euler()

    area("key", (-2.5, -3.5, 3.2), 260, 2.5)
    area("rim", (3.0, 2.2, 2.5), 180, 2.0)
    area("fill", (1.5, -2.0, -2.0), 80, 2.0)
    cd = bpy.data.cameras.new("Cam")
    cam = bpy.data.objects.new("Cam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.location = (1.6, -2.6, 1.4)
    cd.lens = 62
    cd.sensor_fit = "VERTICAL"
    cd.sensor_height = 24.0
    cam.rotation_euler = (Vector((0, 0, 0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(OUT / f"_surface_{tag}.png")
    bpy.ops.render.render(write_still=True)
    print(f"LOOKPROBE {tag} base_tris={base_tris} mats={len(conv.data.materials)}", flush=True)
