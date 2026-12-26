"""Builds the hero LUZ19 virion from the verified cryo-EM-derived specification.

1 Blender unit in virion local space = 10 nm. No contractile sheath is modelled (LUZ19 is short-tailed).
Interactive state is driven by simple-expression drivers from PF_Derived so Blender's .blend works
without Python auto-run permissions.
"""
import json
import math
import pathlib
import numpy as np
import bpy
from mathutils import Matrix, Vector

import config as C
from geometry_utils import (
    tube_arrays, mesh_from_arrays, mesh_with_material_slots, new_obj,
    deterministic_noise3d, catmull_rom_chain,
)
import docking_kinematics as dk

GROUP_TO_INSPECT = {
    "mcp": "capsid",
    "gp48": "decoration",
    "gp47": "decoration",
    "portal_gp30": "portal",
    "adaptor_gp33": "adaptor",
    "core_scaffold_gp35": "core",
    "core_middle_gp36": "core",
    "core_cap_gp37": "core",
    "nozzle_gp34": "nozzle",
    "crown_gp38": "nozzle",
    "channel_gp29": "channel",
}

GROUP_TO_MAT = {
    "mcp": "mcp",
    "gp48": "gp48",
    "gp47": "gp47",
    "portal_gp30": "portal_gp30",
    "adaptor_gp33": "adaptor_gp33",
    "core_scaffold_gp35": "core_scaffold_gp35",
    "core_middle_gp36": "core_middle_gp36",
    "core_cap_gp37": "core_cap_gp37",
    "nozzle_gp34": "nozzle_gp34",
    "crown_gp38": "crown_gp38",
    "channel_gp29": "channel_gp29",
}

GROUP_TO_GENE = {
    "mcp": "gp32",
    "gp48": "gp48",
    "gp47": "gp47",
    "portal_gp30": "gp30",
    "adaptor_gp33": "gp33",
    "core_scaffold_gp35": "gp35",
    "core_middle_gp36": "gp36",
    "core_cap_gp37": "gp37",
    "nozzle_gp34": "gp34",
    "crown_gp38": "gp38",
    "channel_gp29": "gp29",
}


ELEMENT_METABALL_RADII = {
    # Blender's threshold-0.6 metaball isosurface lands at ~0.575 x the element
    # radius. These radii therefore give an effective C radius of ~1.85 A
    # (0.0185 units), enough for bonded heavy atoms to merge into one coherent
    # molecular surface instead of a disconnected shell.
    "C": 0.0322,
    "N": 0.0304,
    "O": 0.0294,
    "S": 0.0331,
    "P": 0.0331,
}

# Target triangle budgets per subunit keep the instanced virion within the
# browser budget while giving each subunit far more surface detail than the
# previous CA-only envelopes.
PROTO_TARGET_TRIS = {
    "mcp": 3200,
    "gp48": 900,
    "gp47": 700,
    "portal_gp30": 6000,
    "adaptor_gp33": 3000,
    "core_scaffold_gp35": 2600,
    "core_middle_gp36": 5200,
    "core_cap_gp37": 5200,
    "nozzle_gp34": 4200,
    "crown_gp38": 1800,
    "channel_gp29": 800,
}


def _eval_metaball_to_mesh(proto_id, coords_units, col_tmp, mat, is_small=False, elements=None, target_tris=None):
    """Build one reusable protein surface.

    When `elements` is supplied the coordinates are deposited non-hydrogen atom
    positions and each element gets its own van der Waals-derived metaball
    radius. Otherwise the older C-alpha-only fallback is retained.
    """
    mb = bpy.data.metaballs.new(proto_id + "_MB")
    if elements is not None:
        mb.resolution = 0.024 if is_small else 0.022
    else:
        mb.resolution = 0.042 if is_small else 0.062
    mb.render_resolution = mb.resolution
    mb.threshold = 0.6
    radius = 0.31 if is_small else 0.39
    for idx, co in enumerate(coords_units):
        el = mb.elements.new()
        el.type = "BALL"
        el.co = (float(co[0]), float(co[1]), float(co[2]))
        el.radius = ELEMENT_METABALL_RADII.get(elements[idx], 0.019) if elements is not None else radius
        el.stiffness = 2.0
    src_obj = bpy.data.objects.new(proto_id + "_TemplateSrc", mb)
    col_tmp.objects.link(src_obj)
    # Non-destructive template copy in hidden template collection for user editing
    tmpl_obj = bpy.data.objects.new("Template_" + proto_id, mb.copy())
    C.ensure_collection(C.COLLS["templates"]).objects.link(tmpl_obj)
    tmpl_obj.hide_render = True

    bpy.ops.object.select_all(action="DESELECT")
    src_obj.select_set(True)
    bpy.context.view_layer.objects.active = src_obj
    bpy.ops.object.convert(target="MESH")
    conv = bpy.context.view_layer.objects.active
    # Smooth and decimate non-destructively, evaluate into final shared mesh
    sm = conv.modifiers.new("Smooth_Protein", "SMOOTH")
    sm.factor = 0.60
    sm.iterations = 4
    dec = conv.modifiers.new("Decimate_Protein", "DECIMATE")
    dec.decimate_type = "COLLAPSE"
    if target_tris is not None:
        base_tris = sum(len(p.vertices) - 2 for p in conv.data.polygons)
        dec.ratio = max(0.04, min(0.95, float(target_tris) / max(1.0, float(base_tris))))
    elif is_small:
        dec.ratio = 0.50
    else:
        dec.ratio = 0.34
    conv.data.materials.append(mat)
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    eval_obj = conv.evaluated_get(dg)
    final_mesh = bpy.data.meshes.new_from_object(eval_obj)
    final_mesh.name = proto_id + "_Mesh"
    # Decimating a metaball isosurface can leave duplicate triangles. Validate
    # here so glTF export (and the browser) never receives an invalid mesh.
    final_mesh.validate(verbose=False, clean_customdata=False)
    final_mesh.update(calc_edges=True)
    for p in final_mesh.polygons:
        p.use_smooth = True
    # remove temporary converted object and its metaball source
    src_name = conv.name
    bpy.data.objects.remove(conv, do_unlink=True)
    old_mb = bpy.data.metaballs.get(proto_id + "_MB")
    if old_mb is not None and old_mb.users == 0:
        bpy.data.metaballs.remove(old_mb)
    tri_count = sum(len(p.vertices) - 2 for p in final_mesh.polygons)
    return final_mesh, tri_count


def _driver_simple(target, data_path, expression, var_specs, index=-1):
    """Add simple-expression driver; var_specs list of (var_name, id_obj, prop_name)."""
    if index >= 0:
        fc = target.driver_add(data_path, index)
    else:
        fc = target.driver_add(data_path)
    drv = fc.driver
    drv.type = "SCRIPTED"
    for vname, id_obj, prop in var_specs:
        v = drv.variables.new()
        v.name = vname
        v.type = "SINGLE_PROP"
        v.targets[0].id = id_obj
        v.targets[0].data_path = f'["{prop}"]'
    drv.expression = expression
    return fc


def build_luz19(mats, cols):
    spec = C.LUZ19_SPEC
    m_scale = C.MOLECULAR_NM_TO_UNIT  # nm -> 10-nm units

    # 1. Map prototype index -> group name
    proto_group = {}
    for gname, gdata in spec["groups"].items():
        for inst in gdata["instances"]:
            pi = inst["proto_index"]
            assert pi not in proto_group or proto_group[pi] == gname, f"prototype {pi} reused across groups"
            proto_group[pi] = gname

    # 2. Build prototype meshes once (shared across linked instances)
    col_tmp = bpy.data.collections.new("Temp_ProtoBuild")
    bpy.context.scene.collection.children.link(col_tmp)
    proto_meshes = {}
    proto_tris = {}
    proto_to_gene = {}
    heavy_by_idx = {}
    if getattr(C, "LUZ19_HEAVY_ATOMS", None):
        heavy_by_idx = {p["proto_index"]: p for p in C.LUZ19_HEAVY_ATOMS.get("prototypes", [])}
    for pi, p in enumerate(spec["prototypes"]):
        gname = proto_group.get(pi, "mcp")
        heavy = heavy_by_idx.get(pi)
        if heavy is not None:
            coords = np.asarray(heavy["heavy_atoms_nm"], dtype=np.float64) * m_scale
            elements = heavy["elements"]
            is_small = len(coords) < 130
            mesh, tris = _eval_metaball_to_mesh(
                p["id"] + f"_{pi}", coords, col_tmp, mats[GROUP_TO_MAT[gname]],
                is_small=is_small, elements=elements, target_tris=PROTO_TARGET_TRIS.get(gname, 2000),
            )
        else:
            ca_units = np.asarray(p["ca_local_nm"], dtype=np.float64) * m_scale
            is_small = len(ca_units) < 130
            mesh, tris = _eval_metaball_to_mesh(p["id"] + f"_{pi}", ca_units, col_tmp, mats[GROUP_TO_MAT[gname]], is_small=is_small)
        proto_meshes[pi] = mesh
        proto_tris[pi] = tris
        proto_to_gene[pi] = GROUP_TO_GENE[gname]

    # Remove temp collection shell (already emptied objects)
    bpy.data.collections.remove(col_tmp)

    # 3. Create LUZ19 root empty in molecular zone (capsid center local origin)
    ctrl = bpy.data.objects.get("PF_Controller")
    derived = bpy.data.objects.get("PF_Derived")
    assert ctrl is not None and derived is not None

    col_root = cols["mol_capsid"]
    luz_root = bpy.data.objects.new("LUZ19_Root", None)
    luz_root.empty_display_type = "ARROWS"
    luz_root.empty_display_size = 3.0
    luz_root["pf_category"] = "luz19_root"
    luz_root["pf_inspect"] = "capsid"
    col_root.objects.link(luz_root)
    C.add_to_zone(luz_root, "molecular")

    # Drivers on LUZ19_Root location and rotation_euler from PF_Derived (reading derived props computed from PF_Controller)
    # PF_Derived holds px, py, pz (approach position before wobble is included inside derived) and rx, ry, rz
    lift_z = float(C.SCENE_SPEC["luz19"]["explodeLocal"]["rootLiftWorldZ"])
    for axis_i, prop in enumerate(["px", "py", "pz"]):
        if axis_i == 2:
            _driver_simple(luz_root, "location", f"{prop} + e*{lift_z:.5f}", [(prop, derived, prop), ("e", ctrl, "explode_luz19")], index=axis_i)
        else:
            _driver_simple(luz_root, "location", prop, [(prop, derived, prop)], index=axis_i)
    for axis_i, prop in enumerate(["rx", "ry", "rz"]):
        _driver_simple(luz_root, "rotation_euler", prop, [(prop, derived, prop)], index=axis_i)

    # 4. Place subunit instances into group collections and group empties
    groups_meta = {}
    section_cut_ids = set()
    instances_info = []

    # Group parent empties (for clean collection organisation and inspection)
    grp_parent_map = {}
    for gname in spec["groups"].keys():
        target_col_key = (
            "mol_capsid" if gname in ("mcp", "gp48", "gp47")
            else "mol_portal" if gname in ("portal_gp30", "adaptor_gp33")
            else "mol_core" if gname.startswith("core_")
            else "mol_tail"
        )
        g_empty = bpy.data.objects.new(f"Grp_{gname}", None)
        g_empty.empty_display_size = 1.0
        g_empty.parent = luz_root
        g_empty["pf_category"] = gname
        cols[target_col_key].objects.link(g_empty)
        grp_parent_map[gname] = g_empty

    # Pre-compute explode offsets in virion local units (1 unit = 10 nm)
    offsets_bl = C.SCENE_SPEC["luz19"]["explodeLocal"]["offsetsBl"]

    def explode_offset(gname, pos_units):
        # Shared uniform per-group local offsets (shared/scene_spec.json luz19.explodeLocal.offsetsBl)
        # keep Blender per-subunit drivers and web group-node offsets identical.
        return list(offsets_bl.get(gname, [0.0, 0.0, 0.0]))

    e_var = [("e", ctrl, "explode_luz19")]
    cut_var = [("c", ctrl, "cutaway_luz19")]

    for gname, gdata in spec["groups"].items():
        target_col_key = (
            "mol_capsid" if gname in ("mcp", "gp48", "gp47")
            else "mol_portal" if gname in ("portal_gp30", "adaptor_gp33")
            else "mol_core" if gname.startswith("core_")
            else "mol_tail"
        )
        target_col = cols[target_col_key]
        section_col = cols["mol_capsid_section"]
        g_parent = grp_parent_map[gname]
        gene = GROUP_TO_GENE[gname]
        inspect_id = GROUP_TO_INSPECT[gname]
        objs_in_group = []
        for idx, inst in enumerate(gdata["instances"]):
            pi = inst["proto_index"]
            bx, by, bz = [p * m_scale for p in inst["pos_nm"]]
            # Cutaway removes camera-facing wedge in virion local coordinates: direction (0.6, 0.8) in local XY
            # corresponds to world (+x, -y) for all molecular cameras after dock rotation (-173 deg around X).
            # Only apply cutaway to capsid outer proteins (mcp, gp48, gp47), never to core or nozzle!
            is_section_part = gname in ("mcp", "gp48", "gp47") and (bx * 0.6 + by * 0.8 > 1.5)
            name = f"LUZ19_{gene}_{idx:03d}"
            obj = bpy.data.objects.new(name, proto_meshes[pi])
            obj.parent = g_parent
            obj.location = (bx, by, bz)
            R = Matrix(inst["rot_col"])
            obj.rotation_mode = "QUATERNION"
            obj.rotation_quaternion = R.to_quaternion()
            obj["pf_category"] = gname
            obj["pf_gene"] = gene
            obj["pf_inspect"] = inspect_id
            obj["pf_provenance"] = "cryo_em_derived"
            obj["pf_prototype_index"] = pi
            obj["pf_section_part"] = bool(is_section_part)
            if is_section_part:
                if obj.name not in section_col.objects:
                    section_col.objects.link(obj)
            else:
                target_col.objects.link(obj)
            objs_in_group.append(obj)

            ex, ey, ez = explode_offset(gname, (bx, by, bz))
            _driver_simple(obj, "location", f"{bx:.5f} + e*({ex:.5f})", e_var, index=0)
            _driver_simple(obj, "location", f"{by:.5f} + e*({ey:.5f})", e_var, index=1)
            _driver_simple(obj, "location", f"{bz:.5f} + e*({ez:.5f})", e_var, index=2)


            instances_info.append({
                "name": name, "group": gname, "gene": gene, "proto_index": pi,
                "pos_units": [round(bx, 5), round(by, 5), round(bz, 5)],
                "explode_offset": [ex, ey, ez],
                "section_part": bool(is_section_part),
                "inspect_id": inspect_id,
            })

        groups_meta[gname] = {
            "count": len(objs_in_group),
            "collection": target_col.name,
            "parent": g_parent.name,
            "prototypes_tris_sum": int(sum(proto_tris[p] for p in set(inst["proto_index"] for inst in gdata["instances"]))),
            "estimated_tris": int(sum(proto_tris[inst["proto_index"]] for inst in gdata["instances"])),
        }

    # 5. Post-injection core channel conduit built from real core protein prototype meshes
    # Arranged as ordered ring tiers spanning from nozzle exit (local z = 4.95) across envelope to cytoplasm (local z = 8.5).
    # Scales axially from 0 to 1 via PF_Derived s_channel -> grows out of nozzle across envelope without rigid-body pore clipping.
    col_tail = cols["mol_tail"]
    chan_root = bpy.data.objects.new("Core_Channel_Ejected_Assembly", None)
    chan_root.empty_display_type = "CIRCLE"
    chan_root.empty_display_size = 1.5
    chan_root.parent = luz_root
    # Place assembly origin at nozzle exit so Z scaling elongates channel down across envelope layers
    chan_root.location = (0.0, 0.0, 4.92)
    chan_root["pf_inspect"] = "core"
    chan_root["pf_category"] = "core_channel_formed"
    col_tail.objects.link(chan_root)

    ch_var = [("s", derived, "s_channel"), ("e", ctrl, "explode_luz19")]
    _driver_simple(chan_root, "scale", "max(0.001, min(1.0, s) * (1.0-e))", ch_var, index=2)
    _driver_simple(chan_root, "scale", "min(1.0, max(0.001, s * 2.5 * (1.0-e)))", ch_var, index=0)
    _driver_simple(chan_root, "scale", "min(1.0, max(0.001, s * 2.5 * (1.0-e)))", ch_var, index=1)

    # Pre-ejection internal core shrinks slightly (condenses into tail) as channel forms (reversible with slider)
    core_pre_parent = grp_parent_map["core_middle_gp36"]  # keep positions; scale handled via channel growth visual instead of hiding measured positions

    # Pick prototype indices for core protein types from existing groups
    def first_proto_of(gname):
        return spec["groups"][gname]["instances"][0]["proto_index"]

    pi_gp36 = first_proto_of("core_middle_gp36")
    pi_gp35 = next(inst["proto_index"] for inst in spec["groups"]["core_scaffold_gp35"]["instances"])
    pi_gp37 = first_proto_of("core_cap_gp37")

    # Three concentric/tiered ring tiers inside conduit (local z relative to chan_root from 0.3 to 3.5 units = 3-35 nm below nozzle)
    ring_tiers = [
        (pi_gp36, mats["core_middle_gp36"], 0.45, 1.35, 8),   # z=4.5+... -> outer membrane exit tier
        (pi_gp36, mats["core_middle_gp36"], 1.35, 1.45, 8),   # periplasmic span tier
        (pi_gp35, mats["core_scaffold_gp35"], 2.25, 1.40, 8), # peptidoglycan crossing tier
        (pi_gp37, mats["core_cap_gp37"], 3.05, 1.45, 4),      # inner membrane entry cap tier
    ]
    for tier_i, (pi_t, mat_t, z_rel, ring_r, n_sub) in enumerate(ring_tiers):
        base_mesh = proto_meshes[pi_t]
        # create material-specific copy only if material differs
        if base_mesh.materials[0] != mat_t:
            m_copy = base_mesh.copy()
            m_copy.materials.clear()
            m_copy.materials.append(mat_t)
        else:
            m_copy = base_mesh
        for s in range(n_sub):
            a = s * (2 * math.pi / n_sub) + tier_i * 0.2
            o = bpy.data.objects.new(f"CoreChannel_T{tier_i}_S{s}", m_copy)
            o.parent = chan_root
            o.location = (ring_r * math.cos(a), ring_r * math.sin(a), z_rel)
            o.rotation_euler = (0.0, math.pi * 0.5, a)
            o["pf_category"] = "core_channel_formed"
            o["pf_inspect"] = "core"
            col_tail.objects.link(o)

    # 6. Six flexible tail fibres using shape-keyed mesh tubes with integrated distal tip domain
    # Build two poses: Search_Basis and Bind_Pilus (and Miss_Fail pose) with identical vertex topology.
    col_fib = cols["mol_fibres"]
    st_search = dk.compute_docking_state(0.08, compatible=True, biofilm_density=0.35, resistance=False)
    st_bind_ref = dict(dk.compute_docking_state(0.30, compatible=True, biofilm_density=0.35, resistance=False))
    st_bind_ref["sBind"] = 1.0
    st_bind_ref["u"] = 0.30
    st_miss_ref = dict(dk.compute_docking_state(0.95, compatible=False, biofilm_density=0.35, resistance=False))
    st_miss_ref["driftAway"] = 0.0

    fibre_objs = []
    fibre_radii = [0.14, 0.12, 0.10, 0.19]  # slender fibrous profile; distal tip flares modestly into the receptor-binding domain
    fibre_objs_refs = []
    for fi in range(6):
        pts_s = dk.fibre_control_points_local(fi, st_search)
        pts_b = dk.fibre_control_points_local(fi, st_bind_ref)
        pts_m = dk.fibre_control_points_local(fi, st_miss_ref)
        # add extra spread for miss pose: make fibres splay outward and upward (away from membrane)
        for k in range(len(pts_m)):
            r_mult = 1.15 + 0.05 * k
            pts_m[k] = [pts_m[k][0] * r_mult, pts_m[k][1] * r_mult, pts_m[k][2] + 1.4 * (k / 3.0)]

        v_s, f_s = tube_arrays(pts_s, fibre_radii, sides=10, samples_per_seg=12)
        v_b, f_b = tube_arrays(pts_b, fibre_radii, sides=10, samples_per_seg=12)
        v_m, f_m = tube_arrays(pts_m, fibre_radii, sides=10, samples_per_seg=12)
        assert len(v_s) == len(v_b) == len(v_m)

        mesh = mesh_from_arrays(f"LUZ19_Fibre_{fi}_Mesh", v_s, f_s, mat=mats["fibre"], smooth=True)
        mesh.materials.append(mats["fibre_tip"])
        # assign distal tip material to final ~12% of side faces
        # assign the distal tip material to the furthest ~16% of faces from the base control point
        # (the previous fixed 7.2-unit threshold matched no faces, so the tip material was unused)
        base_pt = np.array(pts_s[0])
        dists = [float(np.linalg.norm(np.array(p.center) - base_pt)) for p in mesh.polygons]
        tip_thr = float(np.percentile(dists, 84.0)) if dists else 0.0
        for p, dist_v in zip(mesh.polygons, dists):
            if dist_v > tip_thr:
                p.material_index = 1

        f_obj = new_obj(f"LUZ19_Fibre_{fi}", mesh, col_fib, parent=luz_root)
        f_obj["pf_category"] = "fibres"
        f_obj["pf_inspect"] = "fibres"
        f_obj["pf_provenance"] = "conceptual_curve_geometry_on_documented_architecture"

        sk_basis = f_obj.shape_key_add(name="Basis")
        sk_bind = f_obj.shape_key_add(name="Bind_Pilus")
        for i, co in enumerate(v_b):
            sk_bind.data[i].co = (float(co[0]), float(co[1]), float(co[2]))
        sk_miss = f_obj.shape_key_add(name="Miss_Unbound")
        for i, co in enumerate(v_m):
            sk_miss.data[i].co = (float(co[0]), float(co[1]), float(co[2]))

        # Drivers on shape key values: Bind_Pilus = s_bind * (1 - drift), Miss_Unbound = drift_away
        kb = f_obj.data.shape_keys
        _driver_simple(kb, 'key_blocks["Bind_Pilus"].value', "b * (1.0 - d) * (1.0 - e)", [("b", derived, "s_bind"), ("d", derived, "drift_away"), ("e", ctrl, "explode_luz19")])
        _driver_simple(kb, 'key_blocks["Miss_Unbound"].value', "d * (1.0 - e)", [("d", derived, "drift_away"), ("e", ctrl, "explode_luz19")])
        fx_o, fy_o, fz_o = offsets_bl["fibres"]
        for ax_i, comp in enumerate((fx_o, fy_o, fz_o)):
            if abs(comp) > 1e-9:
                _driver_simple(f_obj, "location", f"e*({comp:.5f})", e_var, index=ax_i)

        # Animate subtle searching sway on rotation_euler.z (small local angle around fibre base direction) via simple sin driver on u
        _driver_simple(f_obj, "rotation_euler", f"0.05 * sin({u_var_expr()})", [("u", ctrl, "dock_u")], index=2)
        fibre_objs_refs.append(f_obj)

    # 7. Packaged dsDNA genome coil (43,548 bp, artistic biophysical packing constrained outside measured core)
    col_dna = cols["mol_genome"]
    # Generate smooth dense irregular Lissajous spool inside oblate ellipsoid below internal core (z in [-2.25, +0.36] units)
    n_pts = 780
    path = []
    for i in range(n_pts):
        t = i / float(n_pts - 1)
        a1 = t * math.pi * 2.0 * 19.0
        a2 = t * math.pi * 2.0 * 13.0 + 0.7
        a3 = t * math.pi * 2.0 * 7.0 + 1.9
        # envelope radius modulated smoothly so spool fills cavity irregularly, radius <= 2.05 units, z <= 0.34 units (< core cap bottom 0.53 units)
        r_env = 1.75 * (0.78 + 0.18 * math.sin(a3 * 0.7) + 0.04 * math.sin(a1))
        x = r_env * math.sin(a1) * math.cos(a2 * 0.31)
        y = r_env * math.sin(a1) * math.sin(a2 * 0.31)
        z = -1.05 + 1.28 * math.sin(a2) + 0.12 * math.sin(a1 * 0.5)
        z = max(-2.22, min(0.32, z))
        rr = math.hypot(x, y)
        if rr > 2.05:
            x *= 2.05 / rr
            y *= 2.05 / rr
        path.append((x, y, z))

    # Use POLY spline through densely sampled smooth points for predictable curve length and bevel factor
    dna_curve = bpy.data.curves.new("LUZ19_DNA_Packed_Curve", type="CURVE")
    dna_curve.dimensions = "3D"
    dna_curve.resolution_u = 1
    dna_curve.bevel_depth = 0.082  # 0.82 nm radius -> ~1.65 nm visual strand (B-DNA ~2 nm diameter)
    dna_curve.bevel_resolution = 2
    dna_curve.use_fill_caps = True
    sp = dna_curve.splines.new("POLY")
    sp.points.add(len(path) - 1)
    flat_co = []
    for p in path:
        flat_co.extend([p[0], p[1], p[2], 1.0])
    sp.points.foreach_set("co", flat_co)
    dna_curve.materials.append(mats["dna"])
    dna_obj = bpy.data.objects.new("LUZ19_DNA_Packed", dna_curve)
    dna_obj.parent = luz_root
    dna_obj["pf_category"] = "dna_packed"
    dna_obj["pf_inspect"] = "dna"
    dna_obj["pf_provenance"] = "artistic_biophysical_visualisation_43548bp"
    col_dna.objects.link(dna_obj)
    _driver_simple(dna_curve, "bevel_factor_end", "max(0.06, 1.0 - 0.94 * g * (1.0 - e))", [("g", derived, "s_genome"), ("e", ctrl, "explode_luz19")])
    ddx, ddy, ddz = offsets_bl["dna_packed"]
    for ax_i, comp in enumerate((ddx, ddy, ddz)):
        if abs(comp) > 1e-9:
            _driver_simple(dna_obj, "location", f"e*({comp:.5f})", e_var, index=ax_i)

    # DNA delivery path: from tail bore exit (local z=4.65) through core channel (to z~8.4) and coiling in cytoplasm (z 8.4..16.5)
    deliv_pts = [(0.0, 0.0, 4.65), (0.0, 0.0, 6.2), (0.0, 0.0, 8.2)]
    for j in range(90):
        t = j / 89.0
        a = t * math.pi * 2.0 * 3.2
        rr = 2.2 * math.sin(math.pi * min(1.0, t * 1.3)) * (0.75 + 0.25 * math.cos(3 * a))
        deliv_pts.append((rr * math.cos(a), rr * math.sin(a), 8.4 + t * 7.4))
    # resample with Catmull-Rom for smooth curve
    deliv_smooth = catmull_rom_chain(deliv_pts, samples_per_seg=4)
    dc2 = bpy.data.curves.new("LUZ19_DNA_Delivery_Curve", type="CURVE")
    dc2.dimensions = "3D"
    dc2.resolution_u = 1
    dc2.bevel_depth = 0.085
    dc2.bevel_resolution = 2
    dc2.use_fill_caps = True
    sp2 = dc2.splines.new("POLY")
    sp2.points.add(len(deliv_smooth) - 1)
    sp2.points.foreach_set("co", [v for p in deliv_smooth for v in (float(p[0]), float(p[1]), float(p[2]), 1.0)])
    dc2.materials.append(mats["dna"])
    deliv_obj = bpy.data.objects.new("LUZ19_DNA_Delivery_Path", dc2)
    deliv_obj.parent = luz_root
    deliv_obj["pf_category"] = "dna_delivery"
    deliv_obj["pf_inspect"] = "dna"
    col_dna.objects.link(deliv_obj)
    _driver_simple(dc2, "bevel_factor_end", "max(0.0, min(1.0, g)) * (1.0 - e)", [("g", derived, "s_genome"), ("e", ctrl, "explode_luz19")])

    # Cutaway helper: for non-compatible or resistance, prevent core channel visibility? s_channel is already gated by g_dock = 0 -> stays 0!
    return {
        "root": luz_root,
        "fibres": fibre_objs_refs,
        "dna_packed": dna_obj,
        "dna_delivery": deliv_obj,
        "core_channel_root": chan_root,
        "groups_meta": groups_meta,
        "instances_info": instances_info,
        "proto_meshes": proto_meshes,
        "total_estimated_tris": sum(g["estimated_tris"] for g in groups_meta.values()),
        "unique_proto_count": len(proto_meshes),
    }


def u_var_expr():
    return "u * 37.0"
