"""Master builder for THE PHAGE FRONTIER native Blender 5.3.1 project.

Run headless:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup -noaudio -P blender/build.py -- --out project/phage_frontier.blend

Produces a fully editable .blend with linked cryo-EM-derived protein instances, non-destructive templates,
staged simple-expression drivers (no Python auto-run needed), keyframed timelines, camera cut markers,
interactive custom properties on PF_Controller, and embedded documentation texts.
"""
import argparse
import json
import math
import pathlib
import sys
import time

import bpy
from mathutils import Vector

BLENDER_DIR = pathlib.Path(__file__).resolve().parent
if str(BLENDER_DIR) not in sys.path:
    sys.path.insert(0, str(BLENDER_DIR))

import config as C
from materials import build_material_library
from geometry_utils import mesh_from_arrays, new_obj
from rig_controls import create_controller_and_stages, create_timeline_markers
from model_airway import build_airway
from model_bacteria import build_molecular_bacterium, build_biofilm_zone
from model_luz19 import build_luz19
from model_pathway import build_pathway
from lighting_cameras import build_lighting_and_cameras
from render_utils import apply_profile, setup_compositor_finish, process_peak_mb


def _simple_drv(id_block, data_path, expr, var_specs, index=-1):
    assert len(expr) < 250, f"Expression too long: {expr}"
    fc = id_block.driver_add(data_path, index) if index >= 0 else id_block.driver_add(data_path)
    d = fc.driver
    d.type = "SCRIPTED"
    for vn, id_obj, prop in var_specs:
        v = d.variables.new()
        v.name = vn
        v.type = "SINGLE_PROP"
        v.targets[0].id = id_obj
        v.targets[0].data_path = f'["{prop}"]'
    d.expression = expr
    assert d.is_simple_expression, f"Non-simple driver: {expr}"
    return fc


def _bool_vis_driver(obj, expr, var_specs):
    _simple_drv(obj, "hide_render", expr, var_specs)
    _simple_drv(obj, "hide_viewport", expr, var_specs)


def _pre_create_zone_roots():
    ctrl_col = C.ensure_collection(C.COLLS["controller"])
    for zid in C.ZONES:
        name = f"ZoneRoot_{zid}"
        root = bpy.data.objects.get(name)
        if root is None:
            root = bpy.data.objects.new(name, None)
            root.empty_display_type = "PLAIN_AXES"
            root.empty_display_size = 8.0
            ctrl_col.objects.link(root)
        root.location = C.zone_origin_bl(zid)
        root["zone_id"] = zid
        nm_u = C.ZONES[zid]["nmPerUnit"]
        root["nm_per_unit"] = float(nm_u) if nm_u is not None else -1.0


def _build_companion_virions(mats, cols):
    """Two simplified illustrative companion virion silhouettes for the optional cocktail concept toggle.

    Labelled as illustrative silhouettes only; clinical cocktails are multi-isolate mixtures and are not LUZ19.
    """
    root_col = cols["mol_capsid"]
    drv_col = C.ensure_collection("PF_Comparison_Companion_Silhouettes", cols["molecular"])
    companions = []
    positions = [(-30.0, 26.0, 24.0), (-96.0, 22.0, 28.0)]
    for i, pos in enumerate(positions):
        r_empty = bpy.data.objects.new(f"Cocktail_Companion_Virion_{i}_Root", None)
        r_empty.empty_display_type = "PLAIN_AXES"
        r_empty.empty_display_size = 3.0
        r_empty.location = pos
        r_empty.rotation_euler = (0.25 * (i + 1), -0.35 + 0.5 * i, 0.8 * i)
        r_empty["pf_role"] = "illustrative_cocktail_companion_silhouette"
        drv_col.objects.link(r_empty)
        C.add_to_zone(r_empty, "molecular")

        # Icosahedral capsid radius ~3.2 units (true-scale ~32 nm silhouette)
        import numpy as np
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=3.15, location=(0, 0, 0))
        ico = bpy.context.active_object
        ico_v = np.array([v.co[:] for v in ico.data.vertices], dtype=np.float32)
        ico_f = np.array([tuple(p.vertices) for p in ico.data.polygons], dtype=np.int32)
        # convert quads if any
        from geometry_utils import triangulate_mesh_data
        triangulate_mesh_data(ico.data)
        ico_f = np.array([tuple(p.vertices) for p in ico.data.polygons], dtype=np.int32)
        mesh = mesh_from_arrays(f"Cocktail_Companion_Capsid_{i}_Mesh", ico_v, ico_f, mat=mats["gp48"] if i == 0 else mats["adaptor_gp33"])
        cob = new_obj(f"Cocktail_Companion_Capsid_{i}", mesh, drv_col, parent=r_empty)
        cob["pf_role"] = "illustrative_cocktail_companion_silhouette"

        # short tail cylinder + nozzle cone (NO contractile sheath, short-tailed morphology consistency)
        bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=0.45, radius2=0.85, depth=2.2, location=(0, 0, 0))
        tl = bpy.context.active_object
        triangulate_mesh_data(tl.data)
        tv = np.array([v.co[:] for v in tl.data.vertices], dtype=np.float32)
        # shift local Z of cone from [-1.1,1.1] to [3.3,5.5]
        tv[:, 2] += 4.4
        tl_mesh = mesh_from_arrays(f"Cocktail_Companion_Tail_{i}_Mesh", tv, np.array([tuple(p.vertices) for p in tl.data.polygons], dtype=np.int32), mat=mats["adaptor_gp33"])
        tlb = new_obj(f"Cocktail_Companion_ShortTail_{i}", tl_mesh, drv_col, parent=r_empty)
        tlb["pf_role"] = "illustrative_cocktail_companion_silhouette"

        # 6 simple splayed fibre curves converted to mesh
        from geometry_utils import tube_arrays
        fv_all, ff_all = [], []
        for k in range(6):
            a = k * math.pi / 3.0 + 0.2 * i
            ca, sa = math.cos(a), math.sin(a)
            pts = [(1.1 * ca, 1.1 * sa, 4.2), (3.2 * ca, 3.2 * sa, 5.8), (5.4 * ca, 5.4 * sa, 8.6), (6.4 * ca, 6.4 * sa, 10.8)]
            v1, f1 = tube_arrays(pts, [0.16, 0.14, 0.12, 0.18], sides=8, samples_per_seg=8)
            base = len(fv_all)
            fv_all.extend([tuple(p) for p in v1])
            ff_all.extend([[base + idx for idx in f] for f in f1])
        fmesh = mesh_from_arrays(f"Cocktail_Companion_Fibres_{i}_Mesh", np.array(fv_all, dtype=np.float32), np.array(ff_all, dtype=np.int32), mat=mats["fibre"])
        fb = new_obj(f"Cocktail_Companion_Fibres_{i}", fmesh, drv_col, parent=r_empty)
        fb["pf_role"] = "illustrative_cocktail_companion_silhouette"

        # Remove bpy temp objects left behind (ico, tl originals) that sit at origin in active collection
        for tmp in (ico, tl):
            if tmp and tmp.name in bpy.data.objects:
                m_tmp = tmp.data
                bpy.data.objects.remove(tmp, do_unlink=True)
                if m_tmp and m_tmp.users == 0:
                    bpy.data.meshes.remove(m_tmp)

        companions.append(r_empty)
        # Hide when comparison_mode < 0.5
        for child in [r_empty] + list(r_empty.children_recursive):
            _bool_vis_driver(child, "m < 0.5", [("m", bpy.data.objects["PF_Controller"], "comparison_mode")])
    return companions


def _wire_visibility_controls(ctrl, cols, bact_info, teaching_info):
    # Capsid section wedge: cutaway_luz19 = 1 removes wedge (hide objects)
    for obj in list(cols["mol_capsid_section"].objects):
        _bool_vis_driver(obj, "c > 0.5", [("c", ctrl, "cutaway_luz19")])

    # Bacterial envelope section wedge: envelope_cutaway = 1 removes wedge
    wcol = bpy.data.collections.get("PF_C_Envelope_SectionWedges")
    if wcol is not None:
        for obj in list(wcol.objects):
            _bool_vis_driver(obj, "c > 0.5", [("c", ctrl, "envelope_cutaway")])

    # Resistance receptor-reduction scenario swaps full T4P filaments for reduced pili
    pf = bact_info.get("pili_full")
    ps = bact_info.get("pili_short")
    if pf is not None:
        _bool_vis_driver(pf, "r > 0.5", [("r", ctrl, "resistance")])
    if ps is not None:
        _bool_vis_driver(ps, "r < 0.5", [("r", ctrl, "resistance")])

    # Secretin pores belong to envelope, move out of pili collection so they never hide with pili
    sec = bact_info.get("secretins")
    if sec is not None:
        C.link_obj(sec, cols["mol_bacterium"])

    # Teaching lytic cell visible only when lytic_mode = 1
    tcol = teaching_info["collection"]
    for lc in bpy.context.view_layer.layer_collection.children:
        stack = [lc]
        while stack:
            cur = stack.pop()
            if cur.name == tcol.name:
                cur.exclude = False
                cur.hide_viewport = False
            stack.extend(cur.children)
    for obj in list(tcol.all_objects):
        _bool_vis_driver(obj, "m < 0.5", [("m", ctrl, "lytic_mode")])


def _embed_texts():
    for name, path in [
        ("SCENE_SPEC.json", C.REPO_ROOT / "shared" / "scene_spec.json"),
        ("CLINICAL_EVIDENCE.json", C.REPO_ROOT / "shared" / "clinical_evidence.json"),
        ("SOURCES.md", C.REPO_ROOT / "references" / "sources.md"),
    ]:
        txt = bpy.data.texts.get(name) or bpy.data.texts.new(name)
        txt.clear()
        txt.write(path.read_text(encoding="utf-8"))

    readme = bpy.data.texts.get("README_PHAGE_FRONTIER") or bpy.data.texts.new("README_PHAGE_FRONTIER")
    readme.clear()
    readme.write(
        "THE PHAGE FRONTIER - Native Blender 5.3.1 project\n\n"
        "HOW TO EXPLORE WITHOUT PYTHON AUTO-RUN:\n"
        "1. Select PF_Controller (in collection PF_00_Controller).\n"
        "2. In Object Properties -> Custom Properties (or N-panel > Item > Properties) adjust:\n"
        "   dock_u (0-1 attachment), compatible (1/0 host compatibility), resistance (1/0 receptor reduction),\n"
        "   biofilm_density (0-1 conceptual barrier), explode_luz19 (0-1 exploded view),\n"
        "   cutaway_luz19 (1 = capsid section cut open), envelope_cutaway (1 = bacterial envelope section cut open),\n"
        "   lytic_mode (1 = separate generic lytic teaching cell) and lytic_u (0-1 conceptual sequence),\n"
        "   comparison_mode (1 = illustrative cocktail silhouettes).\n"
        "3. Press Spacebar to play the baked 288-frame timeline with camera cut markers.\n"
        "4. Cameras: Cam_<key> for 8 presets. ZoneRoot_<zone> parents each scale zone at its own metric scale.\n\n"
        "SCIENTIFIC SEPARATION: LUZ19 (Pseudomonas phage LUZ19, Autoscriptoviridae) is the structural model ONLY.\n"
        "It is NOT the phage in the BX004-A trial or in the Chan et al. personalised inhaled therapy reports.\n"
        "No doses, nebulizer settings, manufacturing or wet-lab protocols are included.\n"
    )


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--out", default=str(C.PROJECT_DIR / "phage_frontier.blend"))
    p.add_argument("--quality", default="standard", choices=["draft", "standard", "hero"])
    return p.parse_args(argv)


def main():
    args = parse_args()
    t0 = time.perf_counter()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "Phage_Frontier"
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception as e:
        print("Look fallback:", e)
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.fps = C.FPS

    cols = C.init_collections()
    _pre_create_zone_roots()
    mats = build_material_library()
    ctrl, derived = create_controller_and_stages(cols)
    print(f"[build] controller + materials done ({time.perf_counter() - t0:.1f}s)")

    airway_info = build_airway(mats, cols)
    print(f"[build] airway done ({time.perf_counter() - t0:.1f}s)")
    bio_info = build_biofilm_zone(mats, cols)
    print(f"[build] biofilm done ({time.perf_counter() - t0:.1f}s)")
    bact_info = build_molecular_bacterium(mats, cols)
    print(f"[build] molecular bacterium done ({time.perf_counter() - t0:.1f}s)")
    luz_info = build_luz19(mats, cols)
    print(f"[build] LUZ19 done ({time.perf_counter() - t0:.1f}s, est virion tris {luz_info['total_estimated_tris']})")
    path_info = build_pathway(mats, cols)
    print(f"[build] pathway done ({time.perf_counter() - t0:.1f}s)")
    companions = _build_companion_virions(mats, cols)
    cams = build_lighting_and_cameras(mats, cols)
    create_timeline_markers(scene, cams)
    _wire_visibility_controls(ctrl, cols, bact_info, luz_info and bact_info["teaching"])

    # Default camera = Phage Portrait (hero starting frame for opening .blend)
    scene.camera = cams["phage_portrait"]
    # Set default controller state for opening: capsid cutaway ON (1), envelope cutaway ON (1), exploded 0
    scene.frame_set(1)
    # frame 1 has dock_u key 0.0; set explicit default inspection state at frame 1 with dock_u = 0.28
    # Remove keyframe override surprise by leaving action in place and scrubbing frame 1 default
    ctrl["explode_luz19"] = 0.0
    ctrl["cutaway_luz19"] = 1
    ctrl["envelope_cutaway"] = 1
    bpy.context.view_layer.update()

    apply_profile(scene, C.QUALITY_PROFILES[args.quality])
    setup_compositor_finish(scene, enable=True, strength=0.06, threshold=1.8)

    # Store metadata on scene
    scene["pf_title"] = C.SCENE_SPEC["projectTitle"]
    scene["pf_seed"] = C.SEED
    scene["pf_active_zone_units"] = "Zone A: 1u=0.1mm; Zone B: 1u=100nm; Zone C: 1u=10nm (true 1:1 inside each zone); Zone D: schematic"
    scene["pf_luz19_stoichiometry"] = "capsid 420 gp32 + 240 gp48 + 120 gp47 = 780; portal 12 gp30; adaptor 12 gp33; core 8 gp35 + 8 gp36 + 4 gp37; nozzle 6 gp34 + 18 gp38 + 6 gp29; 6 fibres"
    scene["pf_guardrail"] = "LUZ19 is structural model only, NOT BX004-A. Phages never target human cells here. No protocols/doses."

    # Configure viewport shading for file open
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.shading.type = "MATERIAL"
                area.spaces.active.clip_end = 50000.0

    _embed_texts()

    out_path = pathlib.Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # Atomic save: save to temp file then move over target (never clobber good blend on crash)
    tmp_out = out_path.with_name(out_path.stem + ".tmp.blend")
    bpy.ops.wm.save_as_mainfile(filepath=str(tmp_out), compress=True)
    import os
    os.replace(tmp_out, out_path)

    # Also preserve the last known-good snapshot, but only for the canonical
    # deliverable. Candidate builds (--out elsewhere) must not overwrite it.
    if out_path.resolve() == (C.PROJECT_DIR / "phage_frontier.blend").resolve():
        good_dir = C.QA_DIR / "last_known_good"
        good_dir.mkdir(parents=True, exist_ok=True)
        import shutil
        shutil.copy2(out_path, good_dir / "phage_frontier_last_good.blend")

    tri_total = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH" for _ in [0])
    try:
        public_blend_path = out_path.resolve().relative_to(C.REPO_ROOT.resolve()).as_posix()
    except ValueError:
        public_blend_path = out_path.name
    summary = {
        "blend_path": public_blend_path,
        "size_mb": round(out_path.stat().st_size / (1024 * 1024), 3),
        "build_seconds": round(time.perf_counter() - t0, 2),
        "peak_rss_mb": process_peak_mb(),
        "objects_total": len(bpy.data.objects),
        "mesh_objects": sum(1 for o in bpy.data.objects if o.type == "MESH"),
        "materials": len(bpy.data.materials),
        "cameras": [c.name for c in cams.values()],
        "luz19_total_estimated_tris": luz_info["total_estimated_tris"],
        "luz19_unique_prototypes": luz_info["unique_proto_count"],
        "base_mesh_faces_sum": tri_total,
    }
    (C.QA_DIR / "build_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("[build] SUCCESS " + json.dumps(summary))


if __name__ == "__main__":
    main()
