"""Gram-negative bacterial envelope, type IV pili, secretins, and biofilm neighbourhood builders."""
import math
import numpy as np
import bpy

import config as C
import docking_kinematics as dk
from geometry_utils import (
    capsule_profile, revolved_shell_arrays, mesh_from_arrays, mesh_with_material_slots, new_obj,
    tube_arrays, batch_replicas_mesh, mat4_from_pos_rot, deterministic_noise3d, catmull_rom_chain,
)


def _torus_arrays(major_r, minor_r, n_u=20, n_v=10):
    verts = []
    for i in range(n_u):
        u = 2 * math.pi * i / n_u
        for j in range(n_v):
            v = 2 * math.pi * j / n_v
            rr = major_r + minor_r * math.cos(v)
            verts.append((rr * math.cos(u), rr * math.sin(u), minor_r * math.sin(v)))
    tris = []
    for i in range(n_u):
        i2 = (i + 1) % n_u
        for j in range(n_v):
            j2 = (j + 1) % n_v
            a, b = i * n_v + j, i2 * n_v + j
            c, d = i2 * n_v + j2, i * n_v + j2
            tris.append([a, b, c]); tris.append([a, c, d])
    return np.asarray(verts, dtype=np.float32), np.asarray(tris, dtype=np.int32)


def _merge_vf(items):
    vs, fs, off = [], [], 0
    for v, f in items:
        if v is None or len(v) == 0:
            continue
        vs.append(np.asarray(v, dtype=np.float32))
        fs.append(np.asarray(f, dtype=np.int32) + off)
        off += len(v)
    if not vs:
        return np.zeros((0, 3), dtype=np.float32), np.zeros((0, 3), dtype=np.int32)
    return np.vstack(vs), np.vstack(fs)


def _basis_matrix(z_dir, up_hint=(0.0, 0.0, 1.0)):
    z = np.asarray(z_dir, dtype=np.float64)
    z = z / np.linalg.norm(z)
    up = np.asarray(up_hint, dtype=np.float64)
    x = np.cross(up, z)
    if np.linalg.norm(x) < 1e-6:
        x = np.cross(np.array([1.0, 0.0, 0.0]), z)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    # columns x, y, z -> rows of R:
    return np.array([[x[0], y[0], z[0]], [x[1], y[1], z[1]], [x[2], y[2], z[2]]])


def build_molecular_bacterium(mats, cols):
    """
    Builds the hero Gram-negative bacterium in Zone C (1 unit = 10 nm).
    Centerline at z = -32.5 so outer membrane top tangent lies at z = 0.
    Cutaway removes camera-facing wedge theta in [-122.5, -37.5] deg (y = r*sin(theta), z = r*cos(theta)).
    """
    col_env = cols["mol_bacterium"]
    wcol = C.ensure_collection("PF_C_Envelope_SectionWedges", C.ensure_collection(C.COLLS["molecular"]))
    L = 220.0
    R = 32.5
    prof_outer = capsule_profile(L, R, n_hemi=16, n_cyl=28)  # outer radius 32.5

    # theta: keep [30, 305] (275 deg), removed wedge [-55, 30] (85 deg).
    # Cycle 2: the removed wedge is centred on the docking site (theta ~ -7 deg, y=-4, top of the cell)
    # so the layered Gram-negative envelope (OM 0.7, periplasm, PG 0.4, IM 0.7) and the ejected core
    # channel are visible in cross-section right under the docked LUZ19.
    keep_start, keep_end = 30.0, 305.0
    w_start, w_end = -55.0, 30.0

    def shell_layer(name_prefix, radius_outer, thickness, mat_outer, mat_inner, mat_cut):
        prof = [(x, radius_outer) for x, _ in prof_outer]
        v_k, f_k, m_k = revolved_shell_arrays(prof, thickness, keep_start, keep_end, n_arc=96)
        me_k = mesh_with_material_slots(f"{name_prefix}_Keep_Mesh", v_k, f_k, [mat_outer, mat_inner, mat_cut], m_k, smooth=True)
        o_k = new_obj(f"{name_prefix}_Keep", me_k, col_env, loc=(0, 0, -32.5))
        o_k["pf_provenance"] = "established_gram_negative_ultrastructure"
        C.add_to_zone(o_k, "molecular")

        v_w, f_w, m_w = revolved_shell_arrays(prof, thickness, w_start, w_end, n_arc=32)
        me_w = mesh_with_material_slots(f"{name_prefix}_Wedge_Mesh", v_w, f_w, [mat_outer, mat_inner, mat_cut], m_w, smooth=True)
        o_w = new_obj(f"{name_prefix}_Wedge", me_w, col_env, loc=(0, 0, -32.5))
        # move into dedicated section wedge collection (bacterium envelope cut wedges)
        wcol = C.ensure_collection("PF_C_Envelope_SectionWedges", C.ensure_collection(C.COLLS["molecular"]))
        for c in list(o_w.users_collection):
            c.objects.unlink(o_w)
        wcol.objects.link(o_w)
        o_w.parent = o_k.parent  # ZoneRoot_molecular
        o_w["pf_inspect"] = None
        return o_k, o_w

    # Outer membrane (7 nm thick): r 31.8..32.5
    om_k, om_w = shell_layer("Envelope_OuterMembrane", 32.5, 0.7, mats["om"], mats["om_cut"], mats["om_cut"])
    om_k["pf_inspect"] = "outer_membrane"
    om_w["pf_inspect"] = "outer_membrane"

    # Peptidoglycan sacculus (~4 nm thick) inside periplasm at r 30.4..30.8
    pg_k, pg_w = shell_layer("Envelope_Peptidoglycan", 30.8, 0.4, mats["pg"], mats["pg"], mats["pg"])
    pg_k["pf_inspect"] = "peptidoglycan"
    pg_w["pf_inspect"] = "peptidoglycan"

    # Inner membrane (7 nm thick): r 29.3..30.0
    im_k, im_w = shell_layer("Envelope_InnerMembrane", 30.0, 0.7, mats["im"], mats["cytoplasm"], mats["im_cut"])
    im_k["pf_inspect"] = "inner_membrane"
    im_w["pf_inspect"] = "inner_membrane"

    # Cytoplasm solid fill inside inner membrane (r <= 29.2) with quarter-wedge removed matching cutaway
    cy_prof = [(x, 29.2) for x, _ in prof_outer]
    v_cy, f_cy, _ = revolved_shell_arrays(cy_prof, 28.9, keep_start, keep_end, n_arc=80)
    # Since inner r max(0.001, r-28.9) is tiny (~0.3 units) -> looks like solid core; make proper closed solid capsule instead:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1.0)
    tmp = bpy.context.active_object
    # Build solid capsule mesh via bmesh-free numpy revolution over full 360 then delete wedge faces via arc:
    v_cs, f_cs, m_cs = revolved_shell_arrays(cy_prof, 0.5, keep_start, keep_end, n_arc=80)
    bpy.data.objects.remove(tmp, do_unlink=True)
    # Use a closed capsule fill using cylinder-like revolve to axis: r_inner=0 profile -> inner rings collapse to axis; simpler use UV sphere scaled and cut via bisect? Keep inner thin core r~0.3 as lumen boundary and fill with inner capsule core:
    # Cleanest: revolve profile from r=0.05..29.2 without inner offset shell: create closed solid capsule via triangle fan to axis endpoints
    solid_prof = capsule_profile(L - 6.6, 29.2, n_hemi=14, n_cyl=24)
    solid_prof = [(x, r) for (x, r) in solid_prof]
    # revolved solid surface of revolution closed at ends with fans to pole points
    n_arc = 72
    thetas = np.linspace(math.radians(keep_start), math.radians(keep_end), n_arc + 1)
    verts = []
    for x, r in solid_prof:
        for t in thetas:
            verts.append((x, r * math.sin(t), r * math.cos(t)))
    tris = []
    np_pts = len(solid_prof)
    nt = len(thetas)
    for i in range(np_pts - 1):
        for j in range(n_arc):
            a0, a1 = i * nt + j, i * nt + j + 1
            b0, b1 = (i + 1) * nt + j, (i + 1) * nt + j + 1
            tris.append([a0, b0, b1]); tris.append([a0, b1, a1])
    # close longitudinal cut faces with planar fan to axis segment at z_local_center (x, 0, 0)
    # Add axis strip points for both cut rims:
    v_arr = np.array(verts, dtype=np.float32)
    extra = []
    for j_end in (0, n_arc):
        # connect rim points along profile to centerline axis
        for i in range(np_pts - 1):
            p0 = v_arr[i * nt + j_end]
            p1 = v_arr[(i + 1) * nt + j_end]
            # center axis point at same x
            c0 = np.array([p0[0], 0.0, 0.0], dtype=np.float32)
            c1 = np.array([p1[0], 0.0, 0.0], dtype=np.float32)
            base = len(v_arr) + len(extra)
            extra.extend([p0, p1, c0, c1])
            # quad p0,p1,c1,c0 -> two tris (oriented for j_end==0 outward -normal)
            if j_end == 0:
                tris.append([base, base + 2, base + 3]); tris.append([base, base + 3, base + 1])
            else:
                tris.append([base, base + 1, base + 3]); tris.append([base, base + 3, base + 2])
    if extra:
        v_arr = np.vstack([v_arr, np.array(extra, dtype=np.float32)])
    # cap axial ends (profile r goes to ~0 at poles already -> near closed)
    me_cy = mesh_with_material_slots("Cytoplasm_Fill_Mesh", v_arr, np.array(tris, dtype=np.int32), [mats["cytoplasm"], mats["periplasm"]], [0] * (len(tris) - 2 * (np_pts - 1)) + [1] * (2 * (np_pts - 1)) if len(tris) >= 2 * (np_pts - 1) else [0] * len(tris))
    # ensure material index list matches polygon count exactly:
    me_cy.polygons.foreach_set("material_index", np.array([0] * len(tris), dtype=np.int32))
    cy_obj = new_obj("Bacterium_Cytoplasm_Interior", me_cy, col_env, loc=(0, 0, -32.5))
    C.add_to_zone(cy_obj, "molecular")
    cy_obj["pf_inspect"] = "inner_membrane"

    # Solid cytoplasm wedge filling the removed sector so envelope_cutaway=0 restores a complete interior
    cy_prof = capsule_profile(220.0 - 2 * 1.7, 29.8, n_hemi=14, n_cyl=24)
    cv_w, cf_w, cm_w = revolved_shell_arrays([(x, 29.8) for x, _ in cy_prof], 29.6, w_start, w_end, n_arc=32)
    me_cyw = mesh_with_material_slots("Cytoplasm_Wedge_Mesh", cv_w, cf_w, [mats["cytoplasm"], mats["cytoplasm"], mats["cytoplasm"]], [0] * len(cf_w), smooth=True)
    cy_w = new_obj("Bacterium_Cytoplasm_SectionWedge", me_cyw, wcol, loc=(0, 0, -32.5))
    cy_w.parent = bpy.data.objects["ZoneRoot_molecular"]

    # Ribosomes scattered inside visible cytoplasm cutaway region (1.8-2.2 units radius ~20 nm diameter)
    rng = np.random.default_rng(20261219)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.85)
    rib_tmp = bpy.context.active_object
    rib_v = np.array([v.co[:] for v in rib_tmp.data.vertices], dtype=np.float32)
    rib_f = np.array([tuple(p.vertices) for p in rib_tmp.data.polygons if len(p.vertices) == 3], dtype=np.int32)
    if len(rib_f) == 0:
        # triangulate
        from geometry_utils import triangulate_mesh_data
        triangulate_mesh_data(rib_tmp.data)
        rib_f = np.array([tuple(p.vertices) for p in rib_tmp.data.polygons], dtype=np.int32)
    bpy.data.objects.remove(rib_tmp, do_unlink=True)
    rib_mats_4 = []
    for _ in range(190):
        rx = rng.uniform(-95, 95)
        # place ribosomes inside the cutaway-visible cytoplasm sector (matches the removed wedge [-55, 30] deg)
        ang = math.radians(rng.uniform(-50.0, 25.0))
        rr = rng.uniform(6.0, 26.5)
        ry = rr * math.sin(ang)
        rz = rr * math.cos(ang)
        s = rng.uniform(0.8, 1.25)
        rib_mats_4.append(mat4_from_pos_rot((rx, ry, rz - 32.5), np.eye(3), (s, s, s * 0.9)))
    rib_obj = batch_replicas_mesh("Cytoplasm_Ribosomes", rib_v, rib_f, rib_mats_4, col_env, mats["ribosome"], parent=bpy.data.objects["ZoneRoot_molecular"])
    rib_obj["pf_inspect"] = "inner_membrane"

    # Porin trimer ring prototypes on outer membrane (visible on kept shell and wedge separately)
    pv_t, pt_t = _torus_arrays(0.22, 0.095, n_u=12, n_v=8)
    # build 3-lobed porin by merging 3 small tori offset at 120 deg -> ~200 tris
    lobes = []
    for k in range(3):
        a = k * 2 * math.pi / 3.0
        M = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
        pts = pv_t @ M.T + np.array([0.13 * math.cos(a), 0.13 * math.sin(a), 0])
        lobes.append((pts, pt_t))
    porin_v, porin_f = _merge_vf(lobes)

    def porins_for_arc(a0_deg, a1_deg, count, target_col, name):
        mats4 = []
        # sample theta only within [a0_deg, a1_deg] wrapped properly (use unwrapped angle from a0 to a1)
        for _ in range(count):
            x = rng.uniform(-100.0, 100.0)
            theta_deg = rng.uniform(a0_deg, a1_deg)
            theta = math.radians(theta_deg)
            # outer surface radius at axial x (account for hemispherical poles)
            cyl_half = 110.0 - 32.5
            ax = abs(x)
            if ax <= cyl_half:
                r_surf = 32.5
                nx, ny, nz = 0.0, math.sin(theta), math.cos(theta)
            else:
                dx = ax - cyl_half
                z_h = math.sqrt(max(1.0, 32.5 ** 2 - dx ** 2))
                r_surf = z_h
                nx = math.copysign(dx, x)
                ny = math.sin(theta) * r_surf
                nz = math.cos(theta) * r_surf
                norm = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
                nx, ny, nz = nx / norm, ny / norm, nz / norm
            px = x
            py = r_surf * math.sin(theta)
            pz = -32.5 + r_surf * math.cos(theta)
            R_basis = _basis_matrix((nx, ny, nz), up_hint=(1, 0, 0))
            mats4.append(mat4_from_pos_rot((px, py, pz - 0.06), R_basis, (1, 1, 1)))
        po = batch_replicas_mesh(name, porin_v, porin_f, mats4, target_col, mats["porin"], parent=bpy.data.objects["ZoneRoot_molecular"])
        po["pf_inspect"] = "outer_membrane"
        return po

    porins_for_arc(keep_start, keep_end, 780, col_env, "OuterMembrane_Porins_Keep")
    wcol = C.ensure_collection("PF_C_Envelope_SectionWedges", C.ensure_collection(C.COLLS["molecular"]))
    porins_for_arc(w_start, w_end, 200, wcol, "OuterMembrane_Porins_Wedge")

    # Secretin pore complexes (type IV pilus machines) at polar polymerisation sites
    sec_v, sec_f = _torus_arrays(0.48, 0.15, n_u=20, n_v=10)
    sec_inner_v, sec_inner_f = _torus_arrays(0.33, 0.06, n_u=18, n_v=8)
    sec_v, sec_f = _merge_vf([(sec_v, sec_f), (sec_inner_v, sec_inner_f)])
    sec_mats = []
    pore_centers = []
    for px, py in [(-80.0, -7.5), (-61.0, -10.0), (-86.0, 5.0), (-53.0, -3.5), (80.0, 6.0), (64.0, 10.0)]:
        sp, sn = dk.surface_point_and_normal(px, py)
        R_s = _basis_matrix(sn)
        sec_mats.append(mat4_from_pos_rot(sp, R_s, (1, 1, 1)))
        pore_centers.append((sp, sn))
    sec_obj = batch_replicas_mesh("T4P_Secretin_Pores", sec_v, sec_f, sec_mats, cols["mol_pili"], mats["secretin"], parent=bpy.data.objects["ZoneRoot_molecular"])
    sec_obj["pf_inspect"] = "pili"

    # Type IV pili filaments from polar secretin pores (full length set) and reduced set (resistance view)
    def build_pili_set(shortened=False):
        col = cols["pili_short"] if shortened else cols["mol_pili"]
        items = []
        for idx, (sp, sn) in enumerate(pore_centers):
            base = np.array(sp)
            nrm = np.array(sn)
            # Pili curve outward with lateral curl; hero pilus index 1 curves through virion fibre reach
            length = (10.0 if shortened else 34.0 + 5.0 * (idx % 3))  # reduced pili stubs ~100 nm, full ~340-440 nm
            pts = [base]
            for k in range(1, 6):
                t = k / 5.0
                spread = 0.18 if shortened else 0.42
                dx = -length * 0.42 * t * t + length * spread * math.sin(t * 2.4 + idx) * t
                dy = -length * 0.22 * t + length * 0.25 * math.cos(t * 2.1 + idx * 1.3) * t
                # blend along outward normal and side directions
                p = base + nrm * (length * t) + np.array([dx, dy, 0.0]) * 0.8
                pts.append(p.tolist())
            v, f = tube_arrays(pts, 0.27, sides=8, samples_per_seg=12)
            items.append((v, f))
        v_all, f_all = _merge_vf(items)
        me = mesh_with_material_slots(f"Pili_Set_{'Reduced' if shortened else 'Full'}_Mesh", v_all, f_all, [mats["pilus"]], None, smooth=True)
        name = "TypeIV_Pili_Reduced" if shortened else "TypeIV_Pili_Full"
        obj = new_obj(name, me, col)
        obj["pf_inspect"] = "pili"
        C.add_to_zone(obj, "molecular")
        return obj

    pili_full = build_pili_set(shortened=False)
    pili_short = build_pili_set(shortened=True)

    # A second complete reference bacterium at true 1:1 scale further back in the field for scale comparison views
    prof2 = capsule_profile(220.0, 32.5, n_hemi=10, n_cyl=18)
    v_b2, f_b2, m_b2 = revolved_shell_arrays(prof2, 0.7, 0, 360, n_arc=44)
    me_b2 = mesh_with_material_slots("Reference_Bacterium_Rod_Mesh", v_b2, f_b2, [mats["om"], mats["om"], mats["om_cut"]], m_b2, smooth=True)
    ref_b = new_obj("Reference_Bacterium_WholeRod", me_b2, col_env, loc=(62.0, 76.0, -30.0))
    ref_b.rotation_euler = (0.08, -0.05, 0.42)
    ref_b["pf_inspect"] = "outer_membrane"
    ref_b["pf_role"] = "scale_reference_companion_bacterium"
    C.add_to_zone(ref_b, "molecular")

    # Neighbouring teaching bacterium for generic lytic-cycle conceptual sequence (same dimensions 0.65 um x 2.2 um)
    teaching_info = build_teaching_cell(mats, cols, center=(165.0, 95.0, -32.5))
    # The teaching cell is built with molecular-zone-local coordinates around (165, 95, -32.5), so it must be
    # parented into Zone C's frame (Cam_teaching_lifecycle is parented to ZoneRoot_molecular and targets local
    # (165, 95, -18)). The root lives in PF_C_Molecular, not in the teaching collection, so the per-object
    # lytic_mode hide drivers only apply to the Teach_* geometry.
    t_root = bpy.data.objects.get("Teaching_Cell_Root")
    if t_root is None:
        t_root = bpy.data.objects.new("Teaching_Cell_Root", None)
        t_root.empty_display_type = "PLAIN_AXES"
        t_root.empty_display_size = 8.0
        t_root["pf_zone"] = "molecular"
        t_root["pf_role"] = "generic_lytic_teaching_cell_root"
        cols["molecular"].objects.link(t_root)
    t_root.parent = bpy.data.objects["ZoneRoot_molecular"]
    t_root.location = (0.0, 0.0, 0.0)
    for o in list(cols["teaching"].all_objects):
        if o.parent is None:
            o.parent = t_root

    return {
        "envelope_keep_objs": [om_k, pg_k, im_k, cy_obj],
        "pili_full": pili_full,
        "pili_short": pili_short,
        "teaching": teaching_info,
        "secretins": sec_obj,
    }


def build_teaching_cell(mats, cols, center=(165.0, 95.0, -32.5)):
    """Separate schematic lytic-cycle teaching bacterium (same 0.65 um x 2.2 um dimensions, generic lifecycle stages)."""
    col = cols["teaching"]
    cx, cy, cz = center
    L, R = 200.0, 32.5

    # Four shell patches around the cell circumference so lysis splits the envelope into arcs cleanly.
    # A ~60 degree window (theta 260..321 deg, facing Cam_teaching_lifecycle at theta ~ -64 deg = 296 deg)
    # is left open so the intracellular synthesis/assembly stage and progeny are visible before lysis.
    patches = []
    arc_ranges = [(321, 396), (38, 110), (112, 184), (186, 260)]
    prof = capsule_profile(L, R, n_hemi=10, n_cyl=14)
    for pi, (a0, a1) in enumerate(arc_ranges):
        v, f, _ = revolved_shell_arrays(prof, 1.1, a0, a1, n_arc=22)
        mid = math.radians((a0 + a1) * 0.5)
        # outward separation direction in YZ plane
        sep_dir = np.array([0.0, math.sin(mid), math.cos(mid)])
        obj = new_obj(f"Teach_Envelope_Patch_{pi}", mesh_with_material_slots(f"Teach_Patch_{pi}_Mesh", v, f, [mats["bacteria"]], None, smooth=True), col, loc=(cx, cy, cz))
        # note: vertex tint absent -> bacteria material expects Col attribute! Use om material (non-vertex-color) for teaching bacterium:
        obj.data.materials.clear()
        obj.data.materials.append(mats["om"])
        # drivers: lysis separation along outward direction
        from model_luz19 import _driver_simple
        derived = bpy.data.objects["PF_Derived"]
        for ax in range(3):
            c0 = [cx, cy, cz][ax]
            off = float(sep_dir[ax]) * 9.0
            _driver_simple(obj, "location", f"{c0:.4f} + s*({off:.4f})", [("s", derived, "lytic_lysis")], index=ax)
        obj["pf_inspect"] = "outer_membrane"
        patches.append(obj)

    # Nucleoid & synthesis pool inside teaching cell
    v_syn = []; f_syn = []
    rng = np.random.default_rng(9911)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.6)
    tmp = bpy.context.active_object
    from geometry_utils import triangulate_mesh_data
    triangulate_mesh_data(tmp.data)
    sv = np.array([p.co[:] for p in tmp.data.vertices])
    sf = np.array([tuple(p.vertices) for p in tmp.data.polygons], dtype=np.int32)
    bpy.data.objects.remove(tmp, do_unlink=True)

    # Precursor proteins inside cell (scale up during synthesis phase)
    prec_items = []
    prec_objs = []
    from model_luz19 import _driver_simple
    derived = bpy.data.objects["PF_Derived"]
    for i in range(28):
        px = cx + rng.uniform(-68, 68)
        py = cy + rng.uniform(-18, 18)
        pz = cz + rng.uniform(-18, 18)
        po = new_obj(f"Teach_Synth_Unit_{i}", bpy.data.meshes.get("TempRibProto") or _unit_icosphere_mesh("Proto_Synth_Unit", 1.5), col, loc=(px, py, pz))
        po.data.materials.clear() if len(po.data.materials) else None
        if len(po.data.materials) == 0:
            po.data.materials.append(mats["teach_synth"])
        for ax in range(3):
            _driver_simple(po, "scale", "max(0.001, s)", [("s", derived, "lytic_synth")], index=ax)
        prec_objs.append(po)

    # Miniature schematic virion mesh (capsid + short tail icon) for assembly and release
    mini_mesh = _mini_phage_mesh("Proto_Teach_MiniPhage", mats["teach_phage"], mats["fibre"])
    # 14 virions that assemble inside and burst outward on lysis
    virions = []
    for i in range(14):
        vx = cx + rng.uniform(-75, 75)
        vy = cy + rng.uniform(-20, 20)
        vz = cz + rng.uniform(-20, 20)
        obj = new_obj(f"Teach_Progeny_Virion_{i}", mini_mesh, col, loc=(vx, vy, vz))
        obj["pf_category"] = "teaching_virion"
        # Assembly: scale from 0 to 1 during assembly stage; Lysis: move outward along radial vector from cell center
        out_dx = (vx - cx) * 0.6
        out_dy = (vy - cy) * 3.2 + (18.0 if i % 2 else -18.0)
        out_dz = (vz - cz) * 3.2 + (22.0 if i % 3 == 0 else -16.0)
        for ax, (p0, dd) in enumerate([(vx, out_dx), (vy, out_dy), (vz, out_dz)]):
            _driver_simple(obj, "location", f"{p0:.4f} + r*({dd:.4f})", [("r", derived, "lytic_release_pos")], index=ax)
        for ax in range(3):
            _driver_simple(obj, "scale", "max(0.001, a)", [("a", derived, "lytic_assembly_scale")], index=ax)
        virions.append(obj)

    # External adsorbing teaching phages outside envelope that land during adsorption stage and fade after genome entry
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=2.4)
    tmp = bpy.context.active_object
    ext_v = np.array([v.co[:] for v in tmp.data.vertices])
    ext_f = np.array([tuple(p.vertices) for p in tmp.data.polygons if len(p.vertices) == 3], dtype=np.int32)
    from geometry_utils import triangulate_mesh_data
    triangulate_mesh_data(tmp.data)
    ext_f = np.array([tuple(p.vertices) for p in tmp.data.polygons], dtype=np.int32)
    bpy.data.objects.remove(tmp, do_unlink=True)
    ext_mesh = bpy.data.meshes.new("Proto_Teach_AttachCapsid")
    ext_mesh.from_pydata(ext_v.tolist(), [], ext_f.tolist())
    ext_mesh.materials.append(mats["teach_phage"])

    for i in range(8):
        x0 = cx - 75 + i * 21.0
        surf_z = cz + math.sqrt(max(10.0, R * R - (20.0 if i % 2 else -20.0) ** 2))
        y0 = cy + (20.0 if i % 2 else -20.0)
        z_start = surf_z + 34.0 + (i % 3) * 6.0
        z_land = surf_z + 2.4
        ob = new_obj(f"Teach_Attaching_Virion_{i}", ext_mesh, col, loc=(x0, y0, z_start))
        _driver_simple(ob, "location", f"{z_start:.4f} + ( {z_land:.4f} - {z_start:.4f} )*a", [("a", derived, "lytic_ads")], index=2)
        for ax in range(3):
            _driver_simple(ob, "scale", "max(0.001, 1.0 - e)", [("e", derived, "lytic_entry")], index=ax)

    # Visibility is gated per object by simple-expression drivers on PF_Controller.lytic_mode
    # (see build.py::_wire_visibility_controls), so the collection itself must stay renderable:
    # setting col.hide_render = True here would keep the teaching cell invisible even when
    # lytic_mode = 1. In the default state (lytic_mode = 0) every Teach_* object is hidden.
    col.hide_render = False
    for vl_col in bpy.context.view_layer.layer_collection.children:
        _set_layer_col_visibility(vl_col, col.name, visible=False)
    for o in col.all_objects:
        if "pf_role" not in o.keys():
            o["pf_role"] = "generic_lytic_teaching_cell"

    return {"collection": col, "center": center, "objects": patches + prec_objs + virions}


def _set_layer_col_visibility(lc, target_name, visible):
    if lc.name == target_name:
        lc.hide_viewport = not visible
        if not visible:
            lc.exclude = False
    for ch in lc.children:
        _set_layer_col_visibility(ch, target_name, visible)


def _unit_icosphere_mesh(name, radius):
    if name in bpy.data.meshes:
        return bpy.data.meshes[name]
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=radius)
    tmp = bpy.context.active_object
    mesh = tmp.data
    mesh.name = name
    bpy.data.objects.remove(tmp, do_unlink=True)
    return mesh


def _mini_phage_mesh(name, mat_body, mat_tail):
    # build schematic capsid icosphere + short nozzle/tail stem (no contractile sheath anywhere)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=2.2)
    tmp = bpy.context.active_object
    from geometry_utils import triangulate_mesh_data
    triangulate_mesh_data(tmp.data)
    v = np.array([p.co[:] for p in tmp.data.vertices], dtype=np.float32)
    f = np.array([tuple(p.vertices) for p in tmp.data.polygons], dtype=np.int32)
    bpy.data.objects.remove(tmp, do_unlink=True)
    # tail nozzle below at z = -2.2..-4.6 (points down -Z? here tail along -Z toward +Y surface via rotation_euler later; simple small tapered cone tube)
    tv, tf = tube_arrays([(0, 0, -2.0), (0, 0, -4.2), (0, 0, -5.0)], [0.8, 0.55, 0.45], sides=8, samples_per_seg=3)
    v_all = np.vstack([v, tv])
    f_all = np.vstack([f, tf + len(v)])
    mesh = mesh_from_arrays(name, v_all, f_all, mat=mat_body, smooth=True)
    mesh.materials.append(mat_tail)
    # assign tail faces to slot 1
    for p in mesh.polygons:
        if p.center.z < -2.2:
            p.material_index = 1
    return mesh


def build_biofilm_zone(mats, cols):
    """Zone B biofilm neighbourhood: 1 unit = 100 nm (0.1 um). Rods 20 units long (2 um), 6.5 units wide (0.65 um)."""
    rng = np.random.default_rng(55120)
    col_rods = cols["biofilm_rods"]
    col_mat = cols["biofilm_matrix"]
    col_app = cols["biofilm_appendages"]

    # Curved mucus/substratum base (soft translucent amber-pearl gel layer)
    # Build thick wavy slab mesh
    nx, ny = 60, 60
    sx, sy = 220.0, 200.0
    verts = []
    for layer_z in (0.0, -7.0):
        for i in range(nx + 1):
            x = -sx / 2 + sx * (i / nx)
            for j in range(ny + 1):
                y = -sy / 2 + sy * (j / ny)
                z = -10.0 + 2.2 * math.sin(x * 0.035) * math.cos(y * 0.04) + float(deterministic_noise3d(x, y, 0.0, freq=0.03, seed=4)) * 1.6 + layer_z
                verts.append((x, y, z))
    tris = []
    stride = ny + 1
    plane_n = (nx + 1) * (ny + 1)
    for i in range(nx):
        for j in range(ny):
            a = i * stride + j; b = (i + 1) * stride + j; c = b + 1; d = a + 1
            tris.append([a, b, c]); tris.append([a, c, d])
            ia, ib, ic, id_ = a + plane_n, b + plane_n, c + plane_n, d + plane_n
            tris.append([ia, ic, ib]); tris.append([ia, id_, ic])
    me_base = mesh_from_arrays("Biofilm_Mucus_Substratum_Mesh", np.array(verts, dtype=np.float32), np.array(tris, dtype=np.int32), mat=mats["mucus"], smooth=True)
    base_obj = new_obj("Biofilm_Mucus_Substratum", me_base, col_mat)
    C.add_to_zone(base_obj, "biofilm")

    # Rod prototype: capsule length 20 (2 um), radius 3.25 (0.65 um) -> ~1,300 tris
    prof = capsule_profile(20.0, 3.25, n_hemi=7, n_cyl=9)
    v_rod, f_rod, _ = revolved_shell_arrays(prof, 3.0, 0, 360, n_arc=22)
    # For solid rod use simple surface of revolution instead of shell (shell inner creates internal overlap):
    # Build solid capsule from profile revolved without inner offset (fan poles):
    v_rod = []
    n_arc = 22
    thetas = np.linspace(0, 2 * math.pi, n_arc, endpoint=False)
    for x, r in prof:
        for t in thetas:
            v_rod.append((x, r * math.sin(t), r * math.cos(t)))
    f_rod = []
    for i in range(len(prof) - 1):
        for j in range(n_arc):
            j2 = (j + 1) % n_arc
            a, b = i * n_arc + j, i * n_arc + j2
            c, d = (i + 1) * n_arc + j2, (i + 1) * n_arc + j
            f_rod.append([a, c, b]); f_rod.append([a, d, c])
    v_rod = np.array(v_rod, dtype=np.float32)
    f_rod = np.array(f_rod, dtype=np.int32)

    # Five microcolony centres with interstitial channels left open between them
    colonies = [(-46, -32, 9), (8, -40, 11), (52, -16, 8), (-24, 34, 12), (34, 36, 10)]
    rod_mats_4 = []
    rod_tints = []
    rod_poses = []

    for ci, (ccx, ccy, cz_off) in enumerate(colonies):
        n_in_col = 24
        for k in range(n_in_col):
            a = rng.uniform(0, 2 * math.pi)
            rr = rng.uniform(2.0, 24.0)
            x = ccx + rr * math.cos(a) + rng.uniform(-3, 3)
            y = ccy + rr * math.sin(a) * 0.85 + rng.uniform(-3, 3)
            # mound height profile: higher near colony centre, sitting on substratum
            mound = max(0.0, 1.0 - (rr / 26.0) ** 2)
            z_base_local = -10.0 + 2.2 * math.sin(x * 0.035) * math.cos(y * 0.04)
            z = z_base_local + 3.6 + mound * (18.0 + 8.0 * rng.uniform(0, 1)) + rng.uniform(0, 5.0)
            # orientation: inner rods more tangled, outer rods tilt radially outward (microcolony structure)
            yaw = a + rng.uniform(-0.8, 0.8) if rr > 12 else rng.uniform(0, 2 * math.pi)
            pitch = rng.uniform(-0.45, 0.45) + (rr / 26.0) * 0.35 * math.sin(a)
            roll = rng.uniform(0, 2 * math.pi)
            # Euler XYZ matrix from yaw around Z, pitch around Y:
            cy_a, sy_a = math.cos(yaw), math.sin(yaw)
            cp_a, sp_a = math.cos(pitch), math.sin(pitch)
            Rz = np.array([[cy_a, -sy_a, 0], [sy_a, cy_a, 0], [0, 0, 1]])
            Ry = np.array([[cp_a, 0, sp_a], [0, 1, 0], [-sp_a, 0, cp_a]])
            R = Rz @ Ry
            sx_s = rng.uniform(0.88, 1.14)
            sz_s = rng.uniform(0.92, 1.08)
            M = np.eye(4)
            M[:3, :3] = R @ np.diag([sx_s, sz_s, sz_s])
            M[:3, 3] = np.array([x, y, z])
            rod_mats_4.append(M)
            # Cycle 2: deeper olive/teal-grey rods with wider per-cell variation so colonies do not
            # read as identical pale pearls against the EPS.
            lum = rng.uniform(0.70, 1.22)
            warm = rng.uniform(0.84, 1.14)
            rod_tints.append([0.17 * lum * warm, 0.27 * lum, 0.24 * lum / warm, 1.0])
            rod_poses.append((x, y, z, yaw, pitch, sx_s))

    # Split into 5 colony meshes (one per colony) for clean draw calls and per-colony materials
    chunk_n = 24
    for ci in range(5):
        mats_sub = rod_mats_4[ci * chunk_n:(ci + 1) * chunk_n]
        tints_sub = rod_tints[ci * chunk_n:(ci + 1) * chunk_n]
        robj = batch_replicas_mesh(f"Biofilm_Rods_Colony_{ci}", v_rod, f_rod, mats_sub, col_rods, mats["bacteria"], parent=bpy.data.objects["ZoneRoot_biofilm"], tints=tints_sub)
        robj["pf_inspect"] = "outer_membrane"
        robj["pf_provenance"] = "established_pseudomonas_biofilm_structure"

    # EPS matrix: metaball domes per microcolony with genuine channels between domes + bridging strands
    mb = bpy.data.metaballs.new("EPS_Matrix_Metaballs")
    mb.resolution = 1.3
    mb.render_resolution = 1.3
    mb.threshold = 0.6
    for ci, (ccx, ccy, cz_off) in enumerate(colonies):
        for k in range(8):
            a = k * 2.4 + ci
            rr = 3.5 + (k % 3) * 5.5
            el = mb.elements.new()
            el.type = "BALL"
            el.co = (ccx + rr * math.cos(a), ccy + rr * math.sin(a) * 0.85, 6.0 + (k % 3) * 3.5)
            el.radius = 8.0 + (k % 2) * 2.5
            el.stiffness = 2.0
    mb_obj = bpy.data.objects.new("EPS_Matrix_Domes", mb)
    col_mat.objects.link(mb_obj)
    bpy.ops.object.select_all(action="DESELECT")
    mb_obj.select_set(True)
    bpy.context.view_layer.objects.active = mb_obj
    bpy.ops.object.convert(target="MESH")
    eps_obj = bpy.context.view_layer.objects.active
    eps_obj.name = "Biofilm_EPS_Matrix_Domes"
    eps_obj.data.materials.append(mats["matrix"])
    sm = eps_obj.modifiers.new("Smooth_EPS", "SMOOTH"); sm.factor = 0.6; sm.iterations = 4
    for p in eps_obj.data.polygons:
        p.use_smooth = True
    eps_obj["pf_inspect"] = "matrix"
    eps_obj["pf_provenance"] = "conceptual_heterogeneous_eps_with_geometric_channels"
    # parent to zone root (convert keeps world coords, which were local around 0,0 so reparent and reset matrix_parent_inverse identity)
    eps_obj.parent = bpy.data.objects["ZoneRoot_biofilm"]
    eps_obj.location = (0, 0, 0)

    # EPS bridging strands spanning channels (polymer fibrils 50-80 nm thick visual scale)
    strand_items = []
    for k in range(36):
        c1 = colonies[k % 5]; c2 = colonies[(k + 1) % 5]
        t = rng.uniform(0.2, 0.8)
        p0 = np.array([c1[0] + rng.uniform(-8, 8), c1[1] + rng.uniform(-8, 8), rng.uniform(2, 14)])
        p3 = np.array([c2[0] + rng.uniform(-8, 8), c2[1] + rng.uniform(-8, 8), rng.uniform(2, 14)])
        p1 = p0 * 0.67 + p3 * 0.33 + np.array([0, 0, 5.0])
        p2 = p0 * 0.33 + p3 * 0.67 + np.array([0, 0, 4.0])
        v, f = tube_arrays([p0, p1, p2, p3], 0.22, sides=6, samples_per_seg=6)
        strand_items.append((v, f))
    vs, fs = _merge_vf(strand_items)
    st_obj = new_obj("Biofilm_EPS_Strands", mesh_with_material_slots("EPS_Strands_Mesh", vs, fs, [mats["flagellum"]], None), col_mat, parent=bpy.data.objects["ZoneRoot_biofilm"])
    st_obj["pf_inspect"] = "matrix"

    # Polar flagella helices on ~14 rods and T4P filaments on ~30 rods
    flag_items = []
    pilus_items = []
    for idx in range(0, len(rod_poses), 8):
        x, y, z, yaw, pitch, _ = rod_poses[idx]
        # flagellum from one pole along rod axis direction (unit vector along local x after Rz*Ry)
        cy_a, sy_a = math.cos(yaw), math.sin(yaw)
        cp_a, sp_a = math.cos(pitch), math.sin(pitch)
        ax_dir = np.array([cp_a * cy_a, cp_a * sy_a, -sp_a])
        start = np.array([x, y, z]) + ax_dir * 10.2
        pts = [start]
        for j in range(1, 32):
            t = j / 31.0
            axial = t * 62.0
            # helical phase around rod axis
            side1 = np.array([-sy_a, cy_a, 0.0])
            side2 = np.cross(ax_dir, side1)
            ph = t * math.pi * 2.0 * 3.0
            off = side1 * (1.5 * math.sin(ph)) + side2 * (1.5 * math.cos(ph) - 1.5)
            p = start + ax_dir * axial + off
            pts.append(p.tolist())
        fv, ff = tube_arrays(pts, 0.075, sides=6, samples_per_seg=2)
        flag_items.append((fv, ff))

    for idx in range(0, len(rod_poses), 3):
        x, y, z, yaw, pitch, _ = rod_poses[idx]
        for side in (-1, 1):
            ca = math.cos(yaw + side * 1.3); sa = math.sin(yaw + side * 1.3)
            p0 = np.array([x, y, z]) + np.array([ca * 5.5, sa * 5.5, 2.0])
            p1 = p0 + np.array([ca * 7.0, sa * 7.0, 4.0])
            p2 = p1 + np.array([ca * 6.0, sa * 6.0 - 3.0, 3.0])
            pv, pf = tube_arrays([p0, p1, p2], 0.05, sides=6, samples_per_seg=6)
            pilus_items.append((pv, pf))

    fv_all, ff_all = _merge_vf(flag_items)
    fl_obj = new_obj("Biofilm_Flagella", mesh_with_material_slots("Biofilm_Flagella_Mesh", fv_all, ff_all, [mats["flagellum"]], None), col_app, parent=bpy.data.objects["ZoneRoot_biofilm"])
    fl_obj["pf_inspect"] = "pili"
    pv_all, pf_all = _merge_vf(pilus_items)
    pi_obj = new_obj("Biofilm_TypeIV_Pili", mesh_with_material_slots("Biofilm_Pili_Mesh", pv_all, pf_all, [mats["pilus"]], None), col_app, parent=bpy.data.objects["ZoneRoot_biofilm"])
    pi_obj["pf_inspect"] = "pili"

    return {"rods_per_colony": 24, "colonies": 5, "rod_length_units": 20.0, "rod_radius_units": 3.25, "eps_obj": eps_obj}
