"""Rough scale blockout builder: exact relative scale and camera positions before detailed modelling."""
import sys, pathlib, json, math
import bpy
from mathutils import Vector

BLENDER_DIR = pathlib.Path(__file__).resolve().parent
if str(BLENDER_DIR) not in sys.path:
    sys.path.insert(0, str(BLENDER_DIR))

import config as C
from geometry_utils import new_obj, mesh_from_arrays, capsule_profile, revolved_shell_arrays
from render_utils import setup_compositor_finish, render_safe_still


def simple_mat(name, rgb, rough=0.5, trans=0.0, sss=0.0):
    m = bpy.data.materials.new(name)
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Transmission Weight"].default_value = trans
    b.inputs["Subsurface Weight"].default_value = sss
    b.inputs["Subsurface Scale"].default_value = 0.1
    return m


def add_ico(name, loc, scale, col, mat):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    for p in o.data.polygons:
        p.use_smooth = True
    o.data.materials.append(mat)
    for c in list(o.users_collection):
        c.objects.unlink(o)
    col.objects.link(o)
    C.add_to_zone(o, col["zone_id"])
    return o


def add_box(name, loc, scale, col, mat):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    o.data.materials.append(mat)
    for c in list(o.users_collection):
        c.objects.unlink(o)
    col.objects.link(o)
    C.add_to_zone(o, col["zone_id"])
    return o


def build_blockout():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    col_air = bpy.data.collections.new("Blockout_Airway"); scene.collection.children.link(col_air); col_air["zone_id"] = "airway"
    col_bio = bpy.data.collections.new("Blockout_Biofilm"); scene.collection.children.link(col_bio); col_bio["zone_id"] = "biofilm"
    col_mol = bpy.data.collections.new("Blockout_Molecular"); scene.collection.children.link(col_mol); col_mol["zone_id"] = "molecular"
    col_path = bpy.data.collections.new("Blockout_Pathway"); scene.collection.children.link(col_path); col_path["zone_id"] = "pathway"

    m_ep = simple_mat("B_Epi", (0.6, 0.33, 0.27), rough=0.3, sss=0.5)
    m_muc = simple_mat("B_Mucus", (0.78, 0.68, 0.48), rough=0.2, trans=0.5)
    m_bf = simple_mat("B_Biofilm", (0.4, 0.5, 0.36), rough=0.4, sss=0.3)
    m_caps = simple_mat("B_Capsid", (0.45, 0.65, 0.65), rough=0.38, sss=0.2)
    m_tube = simple_mat("B_Nozzle", (0.46, 0.61, 0.72), rough=0.35)
    m_om = simple_mat("B_OM", (0.35, 0.43, 0.33), rough=0.35, sss=0.2)
    m_light = simple_mat("B_Light", (0.85, 0.82, 0.75), rough=0.6)
    m_slate = simple_mat("B_Slate", (0.08, 0.1, 0.12), rough=0.45)

    # Airway blockout: cutaway tube (270 deg kept arc facing away from camera)
    for layer, ro, ri, mat in [(0, 10.8, 10.0, m_ep), (1, 11.2, 10.8, m_light)]:
        prof = [(x, ro) for x in [(-18 + i * 2.0) for i in range(19)]]
        # shift radius per layer via revolved_shell thickness
        prof_inner = [(x, ri) for x in [(-18 + i * 2.0) for i in range(19)]]
        v, f, _ = revolved_shell_arrays(prof, ro - ri, 230, 230 + 260, n_arc=56)
        # shift to centered positions: profile used r_inner = ro - thickness; rebuild with r_outer = ro:
        # revolved_shell uses r_inner_offset = ro - ri, profile r is outer radius so r_inner = ro - (ro-ri) = ri -> correct!
        me = mesh_from_arrays(f"AW_Layer_{layer}", v, f, mat=mat, smooth=True)
        o = new_obj(f"AW_Layer_{layer}", me, col_air)
        o.rotation_euler = (0, 0, 0)
        C.add_to_zone(o, "airway")
    # Mucus pool + biofilm plaque on lower left interior
    add_ico("Mucus_Blanket", (-2, 3.5, -5.5), (14, 6, 3.2), col_air, m_muc)
    add_ico("Biofilm_Plaque", (-3.5, 2.0, -4.8), (3.8, 3.2, 1.4), col_bio if False else col_air, m_bf)
    # Nebulised droplet cluster proxies
    for i in range(14):
        a = i * 2.4
        add_ico(f"Droplet_{i:02d}", (-6 + i * 1.1, -1 + 3.5 * math.sin(a), 4 + 3 * math.cos(a)), (0.25, 0.25, 0.25), col_air, m_muc)

    # Biofilm blockout: rods length 20 units (2 um), radius 3.25 (0.65 um)
    for i in range(30):
        a = i * 1.7
        rx = 32 * math.cos(a) * ((i % 5 + 1) / 5)
        ry = 28 * math.sin(a * 1.3) * ((i % 4 + 1) / 4)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=1, location=(rx, ry, 3 + (i % 4) * 3))
        o = bpy.context.active_object; o.name = f"Rod_{i}"; o.scale = (10, 3.25, 3.25)
        o.rotation_euler = (0.3 * math.sin(i), 0.4 * math.cos(i * 2), a)
        o.data.materials.append(m_bf)
        for c in list(o.users_collection): c.objects.unlink(o)
        col_bio.objects.link(o); C.add_to_zone(o, "biofilm")
    add_ico("Biofilm_EPS", (0, 4, 2), (38, 34, 9), col_bio, m_muc)

    # Molecular blockout: bacterium capsule L=220, R=32.5 centered z=-32.5 so top tangent z=0
    prof = capsule_profile(220.0, 32.5, n_hemi=10, n_cyl=14)
    v, f, midx = revolved_shell_arrays(prof, 0.7, -45, 225, n_arc=56)
    me = mesh_from_arrays("Hero_Bacterium_OM_Blockout", v, f, mat=m_om, smooth=True)
    me.materials.append(simple_mat("B_Cut", (0.6, 0.65, 0.45), rough=0.4))
    me.materials.append(simple_mat("B_Cut2", (0.6, 0.65, 0.45), rough=0.4))
    for p in me.polygons:
        p.material_index = 1 if p.index >= len(f) - 200 else 0
    o = new_obj("Hero_Bacterium_OM_Blockout", me, col_mol, loc=(0, 0, -32.5))
    C.add_to_zone(o, "molecular")

    # LUZ19 hero at docked pose near left pole: contact at (-70, -4, -0.25), capsid center 4.95 units along outward normal
    # Virion local +Z (tail) points down toward membrane (-Z world approx), so capsid center sits ~5 units above contact
    cx, cy, cz = -70.0, -4.0, 4.75
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=3.2, location=(cx, cy, cz))
    cap = bpy.context.active_object; cap.name = "LUZ19_Capsid_Blockout"
    cap.data.materials.append(m_caps)
    for c in list(cap.users_collection): c.objects.unlink(cap)
    col_mol.objects.link(cap); C.add_to_zone(cap, "molecular")

    # Short tail + nozzle (no contractile sheath!) from z = 1.5 down to 0
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.75, depth=2.8, location=(cx, cy, 1.5))
    tl = bpy.context.active_object; tl.name = "LUZ19_ShortTail_Blockout"
    tl.data.materials.append(m_tube)
    for c in list(tl.users_collection): c.objects.unlink(tl)
    col_mol.objects.link(tl); C.add_to_zone(tl, "molecular")

    # Six fibres proxy lines
    for k in range(6):
        a = k * math.pi / 3.0
        dx, dy = math.cos(a), math.sin(a)
        pts = [(cx + 0.8 * dx, cy + 0.8 * dy, 1.9), (cx + 3.5 * dx, cy + 3.5 * dy, 1.2), (cx + 5.5 * dx, cy + 5.5 * dy, -0.2)]
        from geometry_utils import make_tube
        make_tube(f"Fibre_{k}", pts, [0.18, 0.15, 0.12], col_mol, m_caps, sides=8, samples_per_seg=6, parent=bpy.data.objects["ZoneRoot_molecular"])

    # Second bacterium nearby at exact scale for scale reference (x=+40, y=+55)
    v2, f2, _ = revolved_shell_arrays(capsule_profile(220.0, 32.5, 8, 10), 0.7, 0, 360, n_arc=40)
    me2 = mesh_from_arrays("Neighbour_Bacterium_Blockout", v2, f2, mat=m_om, smooth=True)
    o2 = new_obj("Neighbour_Bacterium_Blockout", me2, col_mol, loc=(40, 58, -28))
    o2.rotation_euler = (0, 0, 0.35)
    C.add_to_zone(o2, "molecular")

    # Pathway blockout
    add_box("Pathway_Board", (0, 0, 0), (70, 36, 2), col_path, m_slate)
    for i in range(5):
        add_box(f"Step_Tile_{i}", (-26 + i * 13, 4, 2), (11, 14, 1.5), col_path, m_light)

    # Lights per zone
    for zid, energy in [("airway", 2600), ("biofilm", 90000), ("molecular", 1400), ("pathway", 3000)]:
        root = bpy.data.objects[f"ZoneRoot_{zid}"]
        for nm, off, en, colr, sz in [
            ("Key", (0, -40, 90), energy, (1.0, 0.92, 0.82), 40),
            ("Fill", (60, 30, 60), energy * 0.45, (0.78, 0.88, 1.0), 50),
            ("Rim", (-50, 50, 40), energy * 0.55, (0.85, 0.95, 1.0), 30),
        ]:
            ld = bpy.data.lights.new(f"{zid}_{nm}", "AREA")
            ld.energy = en * (1.0 if zid != "airway" else 1.0)
            ld.color = colr
            ld.size = sz if zid != "molecular" else 14.0
            if zid == "molecular":
                # molecular zone is tiny (tens of units): energies should be modest
                ld.energy = en
            lo = bpy.data.objects.new(f"{zid}_{nm}", ld)
            lo.location = off
            direction = Vector((0, 0, 0)) - Vector(off)
            lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
            scene.collection.objects.link(lo)
            lo.parent = root

    # Cameras from shared spec
    cams = {}
    for cs in C.CAMERAS_SPEC:
        cd = bpy.data.cameras.new(f"Cam_{cs['key']}")
        cd.lens = cs["lensMm"]
        cd.sensor_fit = "VERTICAL"
        cd.sensor_height = 24.0
        cd.clip_start = 0.05
        cd.clip_end = 20000.0
        co = bpy.data.objects.new(f"Cam_{cs['key']}", cd)
        scene.collection.objects.link(co)
        zone = cs["zone"]
        co.parent = bpy.data.objects[f"ZoneRoot_{zone}"]
        co.location = cs["pos_bl"]
        target_local = Vector(cs["target_bl"])
        co.rotation_euler = (target_local - Vector(cs["pos_bl"])).to_track_quat("-Z", "Y").to_euler()
        cd.dof.use_dof = False
        cams[cs["key"]] = co

    # world
    w = bpy.data.worlds.new("W")
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.018, 0.028, 0.035, 1)
    scene.world = w
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    setup_compositor_finish(scene, enable=False)

    out_dir = C.REPO_ROOT / "renders" / "blockout"
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for cs in C.CAMERAS_SPEC:
        cam = cams[cs["key"]]
        cfg = {"engine": "CYCLES", "device": "CPU", "width": 800, "height": 450, "samples": 16, "adaptive_threshold": 0.1, "denoise": True, "max_bounces": 4, "transmission_bounces": 2, "volume_bounces": 0, "use_dof": False}
        # select zone lights only to avoid cross-zone overexposure: move non-active zone collections hide_render
        for zid, root_name in [("airway", "ZoneRoot_airway"), ("biofilm", "ZoneRoot_biofilm"), ("molecular", "ZoneRoot_molecular"), ("pathway", "ZoneRoot_pathway")]:
            zobjs = [o for o in scene.objects if o.parent and o.parent.name == root_name]
            for o in zobjs:
                o.hide_render = (zid != cs["zone"])
            # lights also parented under zone root -> hidden too when not active
        for lo in [o for o in scene.objects if o.type == "LIGHT"]:
            lo.hide_render = not (lo.parent and lo.parent.name == f"ZoneRoot_{cs['zone']}")
        r = render_safe_still(scene, cam, out_dir / f"blockout_{cs['key']}.png", cfg)
        r["camera_key"] = cs["key"]
        results.append(r)
        print("BLOCKOUT_RENDERED", cs["key"], r["render_seconds"], "s ok=", r["ok"])
    (C.QA_DIR / "blockout_renders.json").write_text(json.dumps(results, indent=2), encoding="utf-8")


if __name__ == "__main__":
    build_blockout()
