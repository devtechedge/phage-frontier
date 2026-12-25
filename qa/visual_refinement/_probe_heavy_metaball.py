import bpy
import json
import pathlib
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
data = json.loads((ROOT / "blender" / "data" / "luz19_heavy_atoms.json").read_text(encoding="utf-8"))
by_idx = {p["proto_index"]: p for p in data["prototypes"]}

ELEMENT_RADII = {"C": 0.020, "N": 0.0185, "O": 0.018, "S": 0.021, "P": 0.021}

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
col = bpy.data.collections.new("Probe")
scene.collection.children.link(col)

for pi, radius_scale, resolution, dec in [
    (0, 1.0, 0.015, 0.35),
    (0, 1.1, 0.012, 0.25),
    (18, 1.0, 0.015, 0.18),
    (18, 1.0, 0.012, 0.10),
]:
    proto = by_idx[pi]
    t0 = time.perf_counter()
    mb = bpy.data.metaballs.new(f"mb_{pi}_{radius_scale}_{resolution}")
    mb.resolution = resolution
    mb.render_resolution = resolution
    mb.threshold = 0.6
    for (x, y, z), elem in zip(proto["heavy_atoms_nm"], proto["elements"]):
        el = mb.elements.new()
        el.type = "BALL"
        el.co = (x * 0.1, y * 0.1, z * 0.1)
        el.radius = ELEMENT_RADII.get(elem, 0.16) * radius_scale
        el.stiffness = 2.0
    src = bpy.data.objects.new(f"src_{pi}_{radius_scale}_{resolution}", mb)
    col.objects.link(src)
    bpy.ops.object.select_all(action="DESELECT")
    src.select_set(True)
    bpy.context.view_layer.objects.active = src
    t1 = time.perf_counter()
    bpy.ops.object.convert(target="MESH")
    conv = bpy.context.view_layer.objects.active
    nverts = len(conv.data.vertices)
    npolys = len(conv.data.polygons)
    sm = conv.modifiers.new("Smooth", "SMOOTH")
    sm.factor = 0.5
    sm.iterations = 2
    de = conv.modifiers.new("Decimate", "DECIMATE")
    de.ratio = dec
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    ev = conv.evaluated_get(dg)
    final = bpy.data.meshes.new_from_object(ev)
    final.name = f"final_{pi}_{radius_scale}_{resolution}"
    t2 = time.perf_counter()
    print(
        f"PROBE pi={pi} atoms={proto['heavyAtomCount']} rscale={radius_scale} res={resolution} dec={dec} "
        f"build={t1-t0:.2f}s convert={t2-t1:.2f}s verts={nverts} polys={npolys} final_polys={len(final.polygons)}",
        flush=True,
    )
