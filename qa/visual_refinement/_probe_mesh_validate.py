import bpy
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "blender"))
import config as C
import model_luz19 as M

bpy.ops.wm.read_factory_settings(use_empty=True)
col = bpy.data.collections.new("Tmp")
bpy.context.scene.collection.children.link(col)
heavy = {p["proto_index"]: p for p in C.LUZ19_HEAVY_ATOMS["prototypes"]}[0]
coords = __import__("numpy").asarray(heavy["heavy_atoms_nm"]) * 0.1
mat = bpy.data.materials.new("ProbeMat")
mesh, tris = M._eval_metaball_to_mesh("probe", coords, col, mat, elements=heavy["elements"], target_tris=3200)
print("PROBE_MESH", len(mesh.vertices), len(mesh.polygons), len(mesh.loops), len(mesh.edges), flush=True)
ok = mesh.validate(verbose=True)
print("VALIDATE_CHANGED", ok, flush=True)
ok2 = mesh.validate(verbose=True)
print("VALIDATE_AGAIN", ok2, flush=True)
