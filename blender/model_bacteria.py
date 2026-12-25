"""Gram-negative bacterial envelope, type IV pili, secretins, and biofilm neighbourhood builders."""
import math
import numpy as np
import bpy

import config as C
import docking_kinematics as dk
from geometry_utils import (
    capsule_profile, revolved_shell_arrays, mesh_from_arrays, mesh_with_material_slots, new_obj,
    tube_arrays, batch_replicas_mesh, mat4_from_pos_rot,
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

    # Type IV pili filaments from polar secretin pores (full length set) and reduced set (resistance view).
    # At 1 unit = 10 nm: radius 0.155 units = 1.55 nm radius / 3.1 nm diameter at the base, tapering to
    # 2.4 nm. That is at the fine end of the 5-8 nm T4P filament range and keeps the pili reading as
    # delicate filaments instead of foreground cables. Length 22-28 units = 220-280 nm for the full set,
    # 8-10 units for the reduced resistance-view stubs. Each pilus sweeps tangentially AWAY from the
    # LUZ19 docking contact (docking_kinematics.DOCK_CONTACT = -70, -4) so it never crosses the virion.
    dock_xy = np.array([-70.0, -4.0])

    # Fibre tips in the docking state (u = 0.52, the Receptor Docking camera beat).
    # Two type IV pili reach toward these tips so the fibre-to-pilus contact is
    # visible in the native render and in the exported GLB.
    _dock_state = dk.compute_docking_state(0.52, compatible=True, biofilm_density=0.35, resistance=False)
    _fibre_tips = {fi: np.array(dk.fibre_tip_world(fi, _dock_state), dtype=np.float64) for fi in range(6)}
    engaged_targets = {0: _fibre_tips[3], 1: _fibre_tips[1]}

    def build_pili_set(shortened=False):
        col = cols["pili_short"] if shortened else cols["mol_pili"]
        items = []
        for idx, (sp, sn) in enumerate(pore_centers):
            base = np.array(sp)
            nrm = np.array(sn)
            length = (8.0 + 0.5 * (idx % 3)) if shortened else (22.0 + 3.0 * (idx % 3))
            # orthonormal tangent frame on the bacterial surface
            ref = np.array([0.0, 0.0, 1.0])
            t1 = np.cross(ref, nrm)
            if np.linalg.norm(t1) < 1e-5:
                t1 = np.array([1.0, 0.0, 0.0])
            t1 = t1 / np.linalg.norm(t1)
            t2 = np.cross(nrm, t1)
            # direction away from the docking site, projected into the tangent plane
            away = np.array([base[0] - dock_xy[0], base[1] - dock_xy[1], 0.0])
            away = away - nrm * np.dot(away, nrm)
            if np.linalg.norm(away) < 3.0:
                away = t1 * (1.0 if idx % 2 == 0 else -1.0) * 0.7 + t2 * 0.7
            away = away / np.linalg.norm(away)
            side = np.cross(nrm, away)
            if (not shortened) and idx in engaged_targets:
                # Curved pilus from its secretin pore up to the approaching fibre tip.
                target = engaged_targets[idx]
                span = target - base
                dist = float(np.linalg.norm(span))
                n_steps = 14
                pts = []
                for k in range(n_steps + 1):
                    t = k / float(n_steps)
                    bow = 0.22 * dist * math.sin(math.pi * t)
                    p = base + span * t + nrm * bow + side * (0.10 * dist * math.sin(math.pi * t) ** 2)
                    pts.append(p.tolist())
                radii = [0.160 - 0.042 * (k / float(n_steps)) for k in range(n_steps + 1)]
                v, f = tube_arrays(pts, radii, sides=8, samples_per_seg=4)
                items.append((v, f))
                continue
            pts = [base.tolist()]
            for k in range(1, 7):
                t = k / 6.0
                lift = length * (0.09 * t + 0.10 * math.sin(math.pi * t))
                sweep = length * (0.86 * t ** 1.12)
                sway = length * (0.13 * math.sin(2.1 * t + idx * 0.8) * t)
                p = base + nrm * lift + away * sweep + side * sway
                pts.append(p.tolist())
            radii = [0.160, 0.160, 0.155, 0.150, 0.142, 0.132, 0.118]
            v, f = tube_arrays(pts, radii, sides=8, samples_per_seg=8)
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
            _driver_simple(po, "scale", "max(0.001, s*1.3)", [("s", derived, "lytic_synth")], index=ax)
        prec_objs.append(po)

    # Miniature schematic virion mesh (capsid + short tail icon) for assembly and release
    mini_mesh = _mini_phage_mesh("Proto_Teach_MiniPhage", mats["teach_phage"], mats["fibre"])
    # 14 virions that assemble inside and burst outward on lysis
    virions = []
    for i in range(20):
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
            _driver_simple(obj, "scale", "max(0.001, a*1.35)", [("a", derived, "lytic_assembly_scale")], index=ax)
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
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=2.8)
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


# ---------------------------------------------------------------------------
# Zone B biofilm neighbourhood (1 unit = 100 nm = 0.1 um)
# ---------------------------------------------------------------------------
# Five microcolonies at the original centres so the composition and depth ordering are preserved.
# (centre x, centre y, colony radius, colony height, base rod count, phase)
BIOFILM_COLONIES = [
    (-46.0, -32.0, 21.0, 22.0, 48, 0.3),
    (8.0, -40.0, 19.0, 23.0, 52, 1.7),
    (52.0, -16.0, 20.0, 24.0, 48, 2.9),
    (-24.0, 34.0, 20.0, 21.0, 50, 4.1),
    (34.0, 36.0, 19.0, 19.0, 44, 5.3),
]

# Centre of the open fluid channel kept free of rods so the matrix and substratum read clearly.
BIOFILM_CHANNEL_XY = (0.0, 10.0)

# Horizontal direction across the biofilm_surface camera view (camera right vector in the XY plane).
# Rod packets are partly aligned near it so their long axes read as rods rather than foreshortened beans.
BIOFILM_CROSS_VIEW_XY = (0.894, 0.447)


def _noise_grid(X, Y, freq, seed, z=0.0):
    """Vectorised twin of geometry_utils.deterministic_noise3d (same formula, numpy inputs)."""
    s1 = np.sin(X * 1.7 * freq + seed * 1.1) * np.cos(Y * 1.3 * freq - seed * 0.7)
    s2 = np.sin(Y * 2.3 * freq + z * 1.9 * freq + seed * 2.3) * 0.6
    s3 = np.cos(z * 3.1 * freq - X * 2.7 * freq + seed * 0.4) * 0.4
    s4 = np.sin((X + Y + z) * 5.3 * freq + seed * 3.7) * 0.22
    return (s1 + s2 + s3 + s4) / 2.2


def _biofilm_substratum_z(x, y):
    """Height of the hydrated mucin substratum; shared by the slab, EPS film and rod placement."""
    return (
        -10.0
        + 2.2 * np.sin(x * 0.035) * np.cos(y * 0.04)
        + _noise_grid(x, y, 0.03, 4) * 1.6
        + 0.18 * np.sin(x * 0.72 + y * 0.51)
        + 0.12 * np.sin(y * 0.93 - x * 0.38 + 1.3)
    )


class _MeshAccum:
    """Accumulate triangle chunks (with per-triangle material indices) for one multi-material object."""

    def __init__(self):
        self._v = []
        self._f = []
        self._m = []
        self._off = 0

    def add(self, verts, tris, mids):
        if verts is None or len(verts) == 0 or len(tris) == 0:
            return
        self._v.append(np.asarray(verts, dtype=np.float32))
        self._f.append(np.asarray(tris, dtype=np.int32) + self._off)
        self._m.append(np.asarray(mids, dtype=np.int32))
        self._off += len(verts)

    def build(self, name, mats, col, parent):
        if not self._v:
            return None
        verts = np.vstack(self._v)
        tris = np.vstack(self._f)
        # geometry_utils.mesh_with_material_slots tests the truthiness of mat_indices, which is
        # ambiguous for numpy arrays: pass a plain list.
        mids = np.concatenate(self._m).tolist()
        me = mesh_with_material_slots(name + "_Mesh", verts, tris, mats, mids, smooth=True)
        return new_obj(name, me, col, parent=parent)

    def tri_count(self):
        return int(sum(len(f) for f in self._f))


def _sheet_arrays_grid(P_top, P_bot, present, top_mat=0, bot_mat=0, rim_mat=0, wrap0=False):
    """Closed thin gel sheet from two (n0, n1, 3) point grids plus a per-quad visibility mask.

    Returns (verts, tris, material_indices): top surface, bottom surface and rim walls around every
    hole / torn edge, so the sheet reads as a hydrated volume of varying thickness, not a card.
    wrap0=True treats the first grid axis as periodic (polar sheets) and omits the seam rim.
    """
    n0, n1 = P_top.shape[0], P_top.shape[1]
    verts = np.vstack([P_top.reshape(-1, 3), P_bot.reshape(-1, 3)]).astype(np.float32)
    off = n0 * n1
    tris = []
    mids = []
    top_arr = np.ndim(top_mat) > 0
    bot_arr = np.ndim(bot_mat) > 0
    rim_arr = np.ndim(rim_mat) > 0
    for i in range(n0 - 1):
        for j in range(n1 - 1):
            if not present[i, j]:
                continue
            a = i * n1 + j
            b = (i + 1) * n1 + j
            c = b + 1
            d = a + 1
            tm = int(top_mat[i, j]) if top_arr else int(top_mat)
            bm = int(bot_mat[i, j]) if bot_arr else int(bot_mat)
            rm = int(rim_mat[i, j]) if rim_arr else int(rim_mat)
            tris.append((a, b, c)); mids.append(tm)
            tris.append((a, c, d)); mids.append(tm)
            tris.append((off + a, off + c, off + b)); mids.append(bm)
            tris.append((off + a, off + d, off + c)); mids.append(bm)
            if not wrap0 and (i == 0 or not present[i - 1, j]):
                tris.append((a, d, off + d)); mids.append(rm)
                tris.append((a, off + d, off + a)); mids.append(rm)
            if not wrap0 and (i == n0 - 2 or not present[i + 1, j]):
                tris.append((b, off + b, off + c)); mids.append(rm)
                tris.append((b, off + c, c)); mids.append(rm)
            if j == 0 or not present[i, j - 1]:
                tris.append((a, off + a, off + b)); mids.append(rm)
                tris.append((a, off + b, b)); mids.append(rm)
            if j == n1 - 2 or not present[i, j + 1]:
                tris.append((d, c, off + c)); mids.append(rm)
                tris.append((d, off + c, off + d)); mids.append(rm)
    return verts, np.asarray(tris, dtype=np.int32), np.asarray(mids, dtype=np.int32)


def _sheet_arrays_height(xs, ys, z_top, z_bot, present, top_mat=0, bot_mat=0, rim_mat=0):
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    P_top = np.stack([X, Y, z_top], axis=-1)
    P_bot = np.stack([X, Y, z_bot], axis=-1)
    return _sheet_arrays_grid(P_top, P_bot, present, top_mat, bot_mat, rim_mat)


def _basis_from_axis(axis):
    """Rotation matrix whose first column is the rod long axis (local X -> axis)."""
    z = np.asarray(axis, dtype=np.float64)
    z = z / (np.linalg.norm(z) or 1.0)
    ref = np.array([0.0, 0.0, 1.0]) if abs(z[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    u = np.cross(ref, z)
    u = u / (np.linalg.norm(u) or 1.0)
    v = np.cross(z, u)
    return np.stack([z, u, v], axis=1)


def _biofilm_eps_skirt(acc, mat_idx, cx, cy, R, phase, seed_off):
    """Smooth lobed basal gel skirt around one microcolony.

    A polar sheet (no stair-stepped mask edges): thickness fades to a thin hydrated film at the outer
    edge and low-frequency windows thin it further so the wet substratum shows through.
    """
    n_t, n_r = 96, 16
    ts = np.linspace(0.0, 2.0 * math.pi, n_t + 1)
    rs = np.linspace(0.0, 1.0, n_r + 1)
    T, RH = np.meshgrid(ts, rs, indexing="ij")
    R_skirt = R * (1.20 + 0.16 * np.sin(3.0 * T + phase * 1.3) + 0.08 * np.sin(5.0 * T - phase) + 0.06 * np.sin(7.0 * T + 0.5))
    X = cx + R_skirt * RH * np.cos(T)
    Y = cy + R_skirt * RH * np.sin(T) * 0.94
    Zsub = _biofilm_substratum_z(X, Y)
    n1 = _noise_grid(X, Y, 0.075, 21 + seed_off)
    n2 = _noise_grid(X, Y, 0.19, 5 + seed_off)
    edge = np.clip(1.0 - RH, 0.0, 1.0) ** 0.55
    window = np.clip((n1 + 0.50) / 0.70, 0.10, 1.0)
    thick = 0.045 + edge * window * (0.34 + 0.36 * np.clip(0.5 + 0.5 * n2, 0.0, 1.0))
    z_bot = Zsub + 0.05
    z_top = z_bot + thick
    top_mat = np.where(thick > 0.42, mat_idx["matrix"], mat_idx["eps_sheet"])
    top_mat = np.where(thick > 0.62, mat_idx["eps_socket"], top_mat)
    bot_mat = np.full(X.shape, mat_idx["eps_sheet"])
    rim_mat = np.full(X.shape, mat_idx["eps_sheet"])
    v, f, m = _sheet_arrays_grid(np.stack([X, Y, z_top], -1), np.stack([X, Y, z_bot], -1),
                                  np.ones((n_t, n_r), dtype=bool), top_mat, bot_mat, rim_mat, wrap0=True)
    acc.add(v, f, m)


def _biofilm_slime_raft(acc, mat_idx, cx, cy, rx, ry, phase, seed_off):
    """Small isolated slime raft drifting in an open channel (thin, smooth edge, uneven thickness)."""
    n_t, n_r = 64, 8
    ts = np.linspace(0.0, 2.0 * math.pi, n_t + 1)
    rs = np.linspace(0.0, 1.0, n_r + 1)
    T, RH = np.meshgrid(ts, rs, indexing="ij")
    Rr = 1.0 + 0.20 * np.sin(3.0 * T + phase) + 0.10 * np.sin(5.0 * T - phase * 0.6)
    X = cx + rx * Rr * RH * np.cos(T) + 0.8 * np.sin(T * 2.0 + phase)
    Y = cy + ry * Rr * RH * np.sin(T) + 0.6 * np.cos(T * 1.5 + phase)
    Zsub = _biofilm_substratum_z(X, Y)
    n1 = _noise_grid(X, Y, 0.16, 31 + seed_off)
    thick = 0.040 + np.clip(1.0 - RH, 0.0, 1.0) ** 0.6 * (0.16 + 0.22 * np.clip(0.5 + 0.5 * n1, 0.0, 1.0))
    z_bot = Zsub + 0.05
    z_top = z_bot + thick
    top_mat = np.where(thick > 0.26, mat_idx["matrix"], mat_idx["eps_sheet"])
    bot_mat = np.full(X.shape, mat_idx["eps_sheet"])
    rim_mat = np.full(X.shape, mat_idx["eps_sheet"])
    v, f, m = _sheet_arrays_grid(np.stack([X, Y, z_top], -1), np.stack([X, Y, z_bot], -1),
                                  np.ones((n_t, n_r), dtype=bool), top_mat, bot_mat, rim_mat, wrap0=True)
    acc.add(v, f, m)


def _biofilm_colony_collar(acc, mat_idx, cx, cy, R, H, phase, seed_off):
    """Irregular, torn gel collar / socket hugging one microcolony (open at the core, raised at the rim)."""
    n_t, n_r = 96, 18
    ts = np.linspace(0.0, 2.0 * math.pi, n_t + 1)
    rs = np.linspace(0.0, 1.0, n_r + 1)
    T, RH = np.meshgrid(ts, rs, indexing="ij")
    R_col = R * (1.02 + 0.22 * np.sin(3.0 * T + phase) + 0.12 * np.sin(5.0 * T + 2.3 * phase) + 0.08 * np.sin(2.0 * T - 1.1))
    X = cx + R_col * RH * np.cos(T)
    Y = cy + R_col * RH * np.sin(T) * 0.94
    Zsub = _biofilm_substratum_z(X, Y)
    hn = _noise_grid(X, Y, 0.11, 11 + seed_off)
    hm = _noise_grid(X, Y, 0.21, 17 + seed_off)
    h_frac = 0.20 + 0.28 * (0.5 + 0.5 * np.sin(2.0 * T + phase * 1.7 + 0.8))
    lift = 0.45 + 0.30 * (0.5 + 0.5 * hm)
    z_top = Zsub + lift + H * h_frac * RH ** 1.45 + 0.5 * hn * RH
    # gel is thin and nearly clear at the torn rim, thicker and denser inside each lobe
    thick = 0.07 + 0.42 * (1.0 - 0.45 * RH) * np.clip((hn + 0.65) / 0.9, 0.12, 1.0) * (0.55 + 0.45 * np.clip(0.5 + 0.5 * hm, 0.0, 1.0))
    z_bot = z_top - thick
    top_mat = np.where(hn > 0.05, mat_idx["matrix"], mat_idx["eps_sheet"])
    top_mat = np.where(thick > 0.40, mat_idx["eps_socket"], top_mat)
    bot_mat = np.full(X.shape, mat_idx["eps_sheet"])
    rim_mat = np.full(X.shape, mat_idx["eps_socket"])
    v, f, m = _sheet_arrays_grid(np.stack([X, Y, z_top], -1), np.stack([X, Y, z_bot], -1),
                                  np.ones((n_t, n_r), dtype=bool), top_mat, bot_mat, rim_mat, wrap0=True)
    acc.add(v, f, m)


def _biofilm_gel_cap(acc, mat_idx, cx, cy, cz, rx, ry, rz, phase):
    """Small irregular pooled gel lens on a dense cluster core (replaces the old spherical domes)."""
    nu, nv = 20, 10
    us = np.linspace(0.0, 2.0 * math.pi, nu, endpoint=False)
    vs = np.linspace(0.0, math.pi, nv + 1)
    verts = []
    for v in vs:
        for u in us:
            wob = 1.0 + 0.18 * math.sin(3.0 * u + phase) * math.sin(v) + 0.10 * math.cos(4.0 * u - 2.0 * v + phase * 1.3)
            px = rx * math.sin(v) * math.cos(u) * wob
            py = ry * math.sin(v) * math.sin(u) * wob
            pz = rz * math.cos(v) * (1.0 + 0.12 * math.sin(2.0 * u + phase))
            verts.append((cx + px, cy + py, cz + pz))
    tris = []
    mids = []
    for j in range(nv):
        for i in range(nu):
            i2 = (i + 1) % nu
            a = j * nu + i
            b = j * nu + i2
            c = (j + 1) * nu + i2
            d = (j + 1) * nu + i
            if j == 0:
                tris.append((a, c, d)); mids.append(mat_idx)
            elif j == nv - 1:
                tris.append((a, c, b)); mids.append(mat_idx)
            else:
                tris.append((a, c, b)); mids.append(mat_idx)
                tris.append((a, d, c)); mids.append(mat_idx)
    acc.add(np.asarray(verts, dtype=np.float32), np.asarray(tris, dtype=np.int32), np.asarray(mids, dtype=np.int32))


def _biofilm_eps_veil(acc, mat_idx, cx, cy, R, H, phase, seed_off):
    """Loose, torn hydrated gel veil draped over the upper half of a microcolony.

    Only patchy windows are present, so rods stay visible through and around the sheet while the
    matrix reads as a hydrated web over the cluster instead of a base-only puddle.
    """
    n_t, n_r = 72, 12
    ts = np.linspace(0.0, 2.0 * math.pi, n_t + 1)
    rs = np.linspace(0.32, 1.02, n_r + 1)
    T, RH = np.meshgrid(ts, rs, indexing="ij")
    R_veil = R * (0.92 + 0.14 * np.sin(3.0 * T + phase * 1.7) + 0.08 * np.sin(4.0 * T - phase))
    X = cx + R_veil * RH * np.cos(T)
    Y = cy + R_veil * RH * np.sin(T) * 0.94
    Zsub = _biofilm_substratum_z(X, Y)
    hn = _noise_grid(X, Y, 0.12, 41 + seed_off)
    hm = _noise_grid(X, Y, 0.24, 47 + seed_off)
    cover = (hn + 0.32 * np.sin(3.0 * T + phase)) > 0.24
    cover &= hm > -0.28
    z_top = Zsub + H * (0.36 + 0.34 * (0.5 + 0.5 * np.sin(2.0 * T + phase)) * (1.0 - 0.25 * RH)) + 0.55 * hn
    thick = 0.07 + 0.10 * np.clip(0.5 + 0.5 * hn, 0.0, 1.0)
    z_bot = z_top - thick
    top_mat = np.full(X.shape, mat_idx["eps_sheet"])
    bot_mat = np.full(X.shape, mat_idx["eps_sheet"])
    rim_mat = np.full(X.shape, mat_idx["eps_socket"])
    v, f, m = _sheet_arrays_grid(np.stack([X, Y, z_top], -1), np.stack([X, Y, z_bot], -1),
                                  cover, top_mat, bot_mat, rim_mat, wrap0=True)
    acc.add(v, f, m)


def _biofilm_bridge_sheet(acc, mat_idx, p0, p1, width, arch, thick, phase, seed):
    """Translucent hydrated slime sheet slung between two colonies across an open channel."""
    p0 = np.asarray(p0, dtype=np.float64)
    p1 = np.asarray(p1, dtype=np.float64)
    d = p1 - p0
    length = float(np.linalg.norm(d))
    if length < 1e-3:
        return
    dv = d / length
    lat = np.cross(dv, np.array([0.0, 0.0, 1.0]))
    if np.linalg.norm(lat) < 1e-4:
        lat = np.array([0.0, 1.0, 0.0])
    lat = lat / np.linalg.norm(lat)
    up = np.cross(lat, dv)
    up = up / np.linalg.norm(up)
    nt, ns = 36, 12
    ts = np.linspace(0.0, 1.0, nt + 1)
    ss = np.linspace(-0.5, 0.5, ns + 1)
    T, S = np.meshgrid(ts, ss, indexing="ij")
    wob = _noise_grid(T * length, S * width, 0.11, 31 + seed)
    wob2 = _noise_grid(T * length, S * width, 0.23, 5 + seed)
    centre = p0[None, None, :] + d[None, None, :] * T[..., None]
    centre[..., 2] += arch * np.sin(np.pi * T) + 0.7 * wob
    w_eff = width * (0.50 + 0.50 * np.sin(np.pi * np.clip(T, 0.0, 1.0)) ** 0.6) * (0.82 + 0.26 * np.sin(2.7 * T + phase))
    P_bot = centre + lat[None, None, :] * (S * w_eff)[..., None] + up[None, None, :] * (0.4 * wob2)[..., None]
    # taper smoothly to a thin edge (no hard, stair-stepped sheet outline)
    edge = np.sin(np.pi * np.clip(T, 0.0, 1.0)) ** 0.45 * np.sin(np.pi * (S + 0.5)) ** 0.55
    thickness = thick * edge * (0.65 + 0.35 * (0.5 + 0.5 * wob2))
    P_top = P_bot + up[None, None, :] * thickness[..., None]
    present = np.ones((nt, ns), dtype=bool)
    top_mat = np.where(wob2 > 0.0, mat_idx["matrix"], mat_idx["eps_sheet"])
    bot_mat = np.full(T.shape, mat_idx["eps_sheet"])
    rim_mat = np.full(T.shape, mat_idx["eps_socket"])
    v, f, m = _sheet_arrays_grid(P_top, P_bot, present, top_mat, bot_mat, rim_mat)
    acc.add(v, f, m)


def _biofilm_add_tube(acc, mat_idx, ctrl, radii, sides=7, samples=8):
    v, f = tube_arrays(ctrl, radii, sides=sides, samples_per_seg=samples)
    acc.add(v, f, np.full(len(f), mat_idx, dtype=np.int32))


def build_biofilm_zone(mats, cols):
    """Zone B biofilm neighbourhood: 1 unit = 100 nm (0.1 um).

    P. aeruginosa rod dimensions are preserved: 20 units long (2 um) x 6.5 units wide (0.65 um),
    in five microcolonies (same centres / depth order as before). The EPS matrix is no longer a set
    of uniform metaball domes: it is a torn hydrated network of basal film, per-colony gel
    sockets/collars with variable thickness and opacity, small pooled gel caps, tapered viscoelastic
    strands, fine fibrils and slime bridge sheets spanning open fluid channels. Rods stay visible
    through and above the matrix. Flagella (warm, thick, long, helical) and type IV pili (cool,
    fine, short, polar) use different materials and dimensions.
    """
    rng = np.random.default_rng(55120)
    col_rods = cols["biofilm_rods"]
    col_mat = cols["biofilm_matrix"]
    col_app = cols["biofilm_appendages"]
    root = bpy.data.objects["ZoneRoot_biofilm"]

    # ---- Substratum: curved hydrated mucin gel floor -------------------------------------
    nx, ny = 180, 180
    sx, sy = 460.0, 440.0
    verts = []
    for layer_z in (0.0, -7.0):
        for i in range(nx + 1):
            x = -sx / 2 + sx * (i / nx)
            for j in range(ny + 1):
                y = -sy / 2 + sy * (j / ny)
                z = float(_biofilm_substratum_z(x, y)) + layer_z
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
    me_base = mesh_from_arrays("Biofilm_Mucus_Substratum_Mesh", np.array(verts, dtype=np.float32), np.array(tris, dtype=np.int32), mat=mats["biofilm_substratum"], smooth=True)
    base_obj = new_obj("Biofilm_Mucus_Substratum", me_base, col_mat)
    base_obj["pf_role"] = "hydrated_mucin_substratum"
    C.add_to_zone(base_obj, "biofilm")

    # ---- Rod prototype: capsule length 20 (2 um), radius 3.25 (0.65 um) -------------------
    prof = capsule_profile(20.0, 3.25, n_hemi=7, n_cyl=9)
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

    # ---- Rod placement: heterogeneous packets, local alignment domains, varied tilt ---------
    colonies = BIOFILM_COLONIES
    rod_mats_4 = []
    rod_tints = []
    rod_poses = []   # (x, y, z, axis(3), length_scale, colony_index)
    for ci, (ccx, ccy, R, H, n_rods, phase) in enumerate(colonies):
        n_sub = 4
        sub_centres = []
        domain_axes = []
        away_ang = math.atan2(ccy - BIOFILM_CHANNEL_XY[1], ccx - BIOFILM_CHANNEL_XY[0])
        cross_ang = math.atan2(BIOFILM_CROSS_VIEW_XY[1], BIOFILM_CROSS_VIEW_XY[0])
        for si in range(n_sub):
            sa = phase + si * 2.0 * math.pi / n_sub + float(rng.uniform(-0.25, 0.25))
            sr = R * float(rng.uniform(0.34, 0.58))
            sub_centres.append((ccx + sr * math.cos(sa), ccy + sr * math.sin(sa) * 0.9))
            # alternate between camera-aware cross-view alignment and free in-plane orientation;
            # pitch is kept shallow so most cells lie along the substratum like a real microcolony
            if si != 2:
                da = cross_ang + float(rng.uniform(-0.78, 0.78))
            else:
                da = float(rng.uniform(0.0, 2.0 * math.pi))
            dp = float(rng.uniform(-0.20, 0.24))
            domain_axes.append(np.array([math.cos(da) * math.cos(dp), math.sin(da) * math.cos(dp), math.sin(dp)]))
        for k in range(n_rods + 2):
            if k >= n_rods:
                # a couple of scout rods at the colony margin, on the side away from the open channel
                a = away_ang + float(rng.uniform(-1.2, 1.2))
                rr = R * float(rng.uniform(1.00, 1.22))
                x = ccx + rr * math.cos(a)
                y = ccy + rr * math.sin(a) * 0.9
                z = float(_biofilm_substratum_z(x, y)) + float(rng.uniform(3.4, 6.5))
                radial = np.array([math.cos(a), math.sin(a), 0.0])
                axis = radial * 0.55 + np.array([float(rng.normal(0, 0.75)), float(rng.normal(0, 0.75)), float(rng.uniform(-0.2, 0.35))])
            else:
                sub_i = k % n_sub
                scx, scy = sub_centres[sub_i]
                rr = R
                for _ in range(8):
                    x = scx + float(rng.normal(0.0, R * 0.30))
                    y = scy + float(rng.normal(0.0, R * 0.30)) * 0.92
                    rr = math.hypot(x - ccx, (y - ccy) / 0.92)
                    if rr <= R * 0.98:
                        break
                # keep the open fluid channel clear: pull rods back toward their colony if they stray in
                cd = math.hypot(x - BIOFILM_CHANNEL_XY[0], y - BIOFILM_CHANNEL_XY[1])
                if cd < 11.0:
                    t_pull = np.array([ccx, ccy]) - np.array([x, y])
                    n_pull = np.linalg.norm(t_pull)
                    if n_pull > 1e-6:
                        x, y = x + t_pull[0] / n_pull * (11.0 - cd), y + t_pull[1] / n_pull * (11.0 - cd)
                rr = min(math.hypot(x - ccx, (y - ccy) / 0.92), R * 0.98)
                # Low at the colony rim (cells touch the substratum) and rising to the microcolony dome
                mound = max(0.0, 1.0 - (rr / R) ** 2) ** 1.5
                z = float(_biofilm_substratum_z(x, y)) + 3.1 + mound * H * float(rng.uniform(0.55, 1.02)) + float(rng.uniform(0.0, 2.6))
                radial = np.array([x - ccx, y - ccy, 0.0])
                rn = np.linalg.norm(radial)
                radial = radial / rn if rn > 1e-6 else np.array([1.0, 0.0, 0.0])
                jitter = rng.normal(0.0, 0.24, 3)
                if rr > R * 0.86:
                    # outer rods fan outward, leaning off the mound
                    axis = domain_axes[sub_i] * 0.55 + radial * 0.80 + np.array([0.0, 0.0, float(rng.uniform(-0.15, 0.25))]) + jitter * 0.5
                else:
                    axis = domain_axes[sub_i] + jitter
                if float(rng.uniform()) < 0.10:
                    axis = rng.normal(0.0, 1.0, 3)  # occasional upright / crossed rod
            axis = axis / (np.linalg.norm(axis) or 1.0)
            R_basis = _basis_from_axis(axis)
            # length: ~80% around the documented 20 units (2 um), ~20% shorter/younger cells 16.0-18.8 units
            sx_s = float(rng.uniform(0.80, 0.94)) if float(rng.uniform()) < 0.20 else float(rng.uniform(0.90, 1.10))
            sd_s = float(rng.uniform(0.90, 1.07))  # width 5.85-6.96 units around the documented 6.5
            M = np.eye(4)
            M[:3, :3] = R_basis @ np.diag([sx_s, sd_s, sd_s])
            M[:3, 3] = np.array([x, y, z])
            rod_mats_4.append(M)
            # per-cell colour variation: warm olive -> cool teal, plus brightness spread
            lum = float(rng.uniform(0.70, 1.30))
            hue = float(rng.uniform(-1.0, 1.0))
            rod_tints.append([
                float(np.clip(0.165 * lum * (1.0 + 0.12 * hue), 0.02, 1.0)),
                float(np.clip(0.275 * lum * (1.0 - 0.02 * abs(hue)), 0.02, 1.0)),
                float(np.clip(0.235 * lum * (1.0 - 0.16 * hue), 0.02, 1.0)),
                1.0,
            ])
            rod_poses.append((x, y, z, axis, sx_s, ci))

    colony_rods = [[] for _ in range(5)]
    colony_tints = [[] for _ in range(5)]
    for M, tint, pose in zip(rod_mats_4, rod_tints, rod_poses):
        ci = pose[5]
        colony_rods[ci].append(M)
        colony_tints[ci].append(tint)
    for ci in range(5):
        robj = batch_replicas_mesh(f"Biofilm_Rods_Colony_{ci}", v_rod, f_rod, colony_rods[ci], col_rods, mats["bacteria"], parent=root, tints=colony_tints[ci])
        robj["pf_inspect"] = "outer_membrane"
        robj["pf_provenance"] = "established_pseudomonas_biofilm_structure"
        robj["pf_rod_count"] = len(colony_rods[ci])
        robj["pf_rod_dimensions"] = "representative 20 x 6.5 units (2.0 um x 0.65 um); per-cell variation length 0.80-1.10, width 0.90-1.07"

    # ---- EPS matrix object: gel skirts + collars/sockets + torn veils + pooled gel caps + bridge sheets
    eps_mats = [mats["matrix"], mats["eps_sheet"], mats["eps_socket"]]
    eps_idx = {"matrix": 0, "eps_sheet": 1, "eps_socket": 2}
    eps = _MeshAccum()
    for ci, (ccx, ccy, R, H, n_rods, phase) in enumerate(colonies):
        _biofilm_eps_skirt(eps, eps_idx, ccx, ccy, R, phase, ci * 3 + 1)
        _biofilm_colony_collar(eps, eps_idx, ccx, ccy, R, H, phase, ci * 3 + 1)
        _biofilm_eps_veil(eps, eps_idx, ccx, ccy, R, H, phase, ci * 3 + 1)
        # one small pooled gel lens on the dense core of each colony (flattened, never a dome)
        a = phase + 0.4
        gx = ccx + R * 0.24 * math.cos(a)
        gy = ccy + R * 0.22 * math.sin(a)
        gz = float(_biofilm_substratum_z(gx, gy)) + H * 0.58
        _biofilm_gel_cap(eps, eps_idx["matrix"], gx, gy, gz,
                          R * float(rng.uniform(0.30, 0.38)), R * float(rng.uniform(0.24, 0.30)),
                          float(rng.uniform(1.3, 2.0)), phase)
    # isolated slime rafts drifting in the open channel
    for rx, ry, r_x, r_y, ph in [(-6.0, 8.0, 6.0, 3.8, 0.4), (17.0, 20.0, 5.0, 3.4, 1.9), (-20.0, 0.0, 4.6, 3.2, 3.1)]:
        _biofilm_slime_raft(eps, eps_idx, rx, ry, r_x, r_y, ph, int(round(ph * 10)))
    bridge_defs = [
        # (colony A, colony B, z fraction A, z fraction B, width, arch, thickness, phase)
        (3, 4, 0.42, 0.36, 7.0, 5.0, 0.55, 1.1),
        (0, 3, 0.34, 0.30, 4.2, 3.0, 0.40, 2.3),
        (4, 2, 0.30, 0.34, 4.4, 3.2, 0.42, 3.7),
        (0, 1, 0.30, 0.38, 3.6, 2.2, 0.36, 4.9),
    ]
    for ia, ib, fa, fb, width, arch, thick, ph in bridge_defs:
        ax, ay, aR, aH = colonies[ia][0], colonies[ia][1], colonies[ia][2], colonies[ia][3]
        bx, by, bR, bH = colonies[ib][0], colonies[ib][1], colonies[ib][2], colonies[ib][3]
        dirv = np.array([bx - ax, by - ay, 0.0])
        dirv /= np.linalg.norm(dirv)
        p0x, p0y = ax + dirv[0] * aR * 0.55, ay + dirv[1] * aR * 0.55
        p1x, p1y = bx - dirv[0] * bR * 0.55, by - dirv[1] * bR * 0.55
        p0 = np.array([p0x, p0y, float(_biofilm_substratum_z(p0x, p0y)) + aH * fa])
        p1 = np.array([p1x, p1y, float(_biofilm_substratum_z(p1x, p1y)) + bH * fb])
        _biofilm_bridge_sheet(eps, eps_idx, p0, p1, width, arch, thick, ph, int(round(ph * 10)))
    eps_obj = eps.build("Biofilm_EPS_Matrix_Domes", eps_mats, col_mat, root)
    eps_obj["pf_inspect"] = "matrix"
    eps_obj["pf_provenance"] = "conceptual_heterogeneous_eps_sheets_sockets_bridges_with_open_channels"
    eps_obj["pf_eps_note"] = "object name retained for validation; geometry is torn sheets/sockets/bridges, not uniform spherical domes"
    eps_obj["pf_eps_tris"] = eps.tri_count()

    # ---- EPS strands: tapered viscoelastic ropes, intra-colony webs and fine fibrils ---------
    strand_mats = [mats["matrix"], mats["eps_strand"], mats["eps_fibril"]]
    str_idx = {"matrix": 0, "eps_strand": 1, "eps_fibril": 2}
    strands = _MeshAccum()
    inter_bridges = [
        # (colony A, colony B, z fraction A, z fraction B, tube radius (100 nm units), arch)
        (3, 4, 0.62, 0.58, 0.52, 5.0),
        (3, 4, 0.34, 0.30, 0.36, 3.4),
        (0, 1, 0.50, 0.52, 0.48, 3.8),
        (0, 3, 0.42, 0.46, 0.42, 4.4),
        (4, 2, 0.44, 0.40, 0.40, 4.0),
        (1, 4, 0.55, 0.46, 0.34, 5.2),
        (0, 4, 0.55, 0.40, 0.30, 6.4),
    ]
    for ia, ib, fa, fb, rad, arch in inter_bridges:
        ax, ay, aR, aH = colonies[ia][0], colonies[ia][1], colonies[ia][2], colonies[ia][3]
        bx, by, bR, bH = colonies[ib][0], colonies[ib][1], colonies[ib][2], colonies[ib][3]
        dirv = np.array([bx - ax, by - ay, 0.0])
        dirv /= np.linalg.norm(dirv)
        perp = np.array([-dirv[1], dirv[0], 0.0])
        sx0 = ax + dirv[0] * aR * 0.50 + perp[0] * float(rng.uniform(-aR * 0.3, aR * 0.3))
        sy0 = ay + dirv[1] * aR * 0.50 + perp[1] * float(rng.uniform(-aR * 0.3, aR * 0.3))
        sx1 = bx - dirv[0] * bR * 0.50 + perp[0] * float(rng.uniform(-bR * 0.3, bR * 0.3))
        sy1 = by - dirv[1] * bR * 0.50 + perp[1] * float(rng.uniform(-bR * 0.3, bR * 0.3))
        p0 = np.array([sx0, sy0, float(_biofilm_substratum_z(sx0, sy0)) + aH * fa])
        p1 = np.array([sx1, sy1, float(_biofilm_substratum_z(sx1, sy1)) + bH * fb])
        d = p1 - p0
        ctrl = [p0]
        for k in (1, 2, 3, 4):
            t = k / 5.0
            wob = np.array([0.0, 0.0, arch * math.sin(math.pi * t)]) + perp * (float(rng.uniform(-1.6, 1.6)) * math.sin(math.pi * t))
            ctrl.append(p0 + d * t + wob)
        ctrl.append(p1)
        radii = [rad * 1.35, rad * 1.05, rad * 0.85, rad * 0.72, rad * 0.55, rad * 0.32]
        _biofilm_add_tube(strands, str_idx["eps_strand"], ctrl, radii, sides=7, samples=8)
    for ci, (ccx, ccy, R, H, n_rods, phase) in enumerate(colonies):
        for k in range(7):
            a = float(rng.uniform(0.0, 2.0 * math.pi))
            r0 = float(rng.uniform(0.15, 0.95)) * R
            x0 = ccx + r0 * math.cos(a)
            y0 = ccy + r0 * math.sin(a) * 0.9
            z0 = float(_biofilm_substratum_z(x0, y0)) + H * float(rng.uniform(0.25, 0.72))
            a2 = a + float(rng.uniform(0.6, 2.2)) * (1 if k % 2 else -1)
            r1 = float(rng.uniform(0.15, 0.95)) * R
            x1 = ccx + r1 * math.cos(a2)
            y1 = ccy + r1 * math.sin(a2) * 0.9
            z1 = float(_biofilm_substratum_z(x1, y1)) + H * float(rng.uniform(0.30, 0.85))
            p0 = np.array([x0, y0, z0])
            p1 = np.array([x1, y1, z1])
            d = p1 - p0
            lift = float(rng.uniform(1.5, 4.5))
            ctrl = [p0, p0 + d * 0.33 + np.array([0, 0, lift]), p0 + d * 0.66 + np.array([0, 0, lift * 0.8]), p1]
            rad = float(rng.uniform(0.22, 0.46))
            radii = [rad * 1.25, rad, rad * 0.8, rad * 0.5]
            _biofilm_add_tube(strands, str_idx["matrix"] if k % 2 else str_idx["eps_strand"], ctrl, radii, sides=6, samples=7)
        for k in range(9):
            a = float(rng.uniform(0.0, 2.0 * math.pi))
            r0 = float(rng.uniform(0.1, 1.0)) * R
            x0 = ccx + r0 * math.cos(a)
            y0 = ccy + r0 * math.sin(a) * 0.9
            z0 = float(_biofilm_substratum_z(x0, y0)) + H * float(rng.uniform(0.35, 0.95))
            p0 = np.array([x0, y0, z0])
            d = rng.normal(0.0, 3.2, 3)
            d[2] = abs(d[2]) * 0.7 + 0.6
            p1 = p0 + d
            ctrl = [p0, p0 + d * 0.5 + np.array([0.0, 0.0, float(rng.uniform(0.4, 1.4))]), p1]
            rad = float(rng.uniform(0.12, 0.20))
            radii = [rad, rad * 0.8, rad * 0.45]
            _biofilm_add_tube(strands, str_idx["eps_fibril"], ctrl, radii, sides=5, samples=6)
    st_obj = strands.build("Biofilm_EPS_Strands", strand_mats, col_mat, root)
    st_obj["pf_inspect"] = "matrix"
    st_obj["pf_provenance"] = "conceptual_eps_strands_fibrils_and_hydrated_bridges"
    st_obj["pf_eps_tris"] = strands.tri_count()

    # ---- Flagella (warm, thick, long, helical) and type IV pili (cool, fine, short, polar) ---
    flag_items = []
    pilus_items = []
    for ci, (ccx, ccy, R, H, n_rods, phase) in enumerate(colonies):
        cand = [k for k, p in enumerate(rod_poses) if p[5] == ci and p[2] > float(_biofilm_substratum_z(p[0], p[1])) + H * 0.35]
        if not cand:
            cand = [k for k, p in enumerate(rod_poses) if p[5] == ci]
        for q in range(2):
            k = cand[int((len(cand) * (q + 0.5) / 2.0 + float(rng.uniform(-2.0, 2.0))) % len(cand))]
            x, y, z, axis, sx_s, _ = rod_poses[k]
            start = np.array([x, y, z]) + axis * (10.0 * sx_s + 0.4)
            ref = np.array([0.0, 0.0, 1.0]) if abs(axis[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
            side1 = np.cross(ref, axis)
            side1 /= np.linalg.norm(side1)
            side2 = np.cross(axis, side1)
            L = float(rng.uniform(38.0, 52.0))
            pts = [start.tolist()]
            phase0 = ci * 1.3 + q * 0.7
            for j in range(1, 34):
                t = j / 33.0
                axial = t * L
                ph = t * math.pi * 2.0 * 2.6 + phase0
                amp = 1.45 * math.sin(math.pi * min(1.0, 0.15 + t * 0.9)) + 0.25
                off = side1 * (amp * math.sin(ph)) + side2 * (amp * (math.cos(ph) - 1.0))
                # gentle settling bend so the filament arcs instead of projecting as a straight cable
                p = start + axis * axial + off + np.array([0.0, 0.0, -0.0016 * axial * axial]) + np.array([0.06 * axial, 0.0, 0.0])
                pts.append(p.tolist())
            fv, ff = tube_arrays(pts, np.linspace(0.095, 0.055, len(pts)), sides=7, samples_per_seg=2)
            flag_items.append((fv, ff))

        cand_p = [k for k, p in enumerate(rod_poses) if p[5] == ci and p[2] > float(_biofilm_substratum_z(p[0], p[1])) + H * 0.25]
        if not cand_p:
            cand_p = [k for k, p in enumerate(rod_poses) if p[5] == ci]
        step = max(1, len(cand_p) // 5)
        for k in cand_p[::step][:5]:
            x, y, z, axis, sx_s, _ = rod_poses[k]
            for pole in (-1.0, 1.0):
                n_p = 2 if float(rng.uniform()) < 0.55 else 1
                for q in range(n_p):
                    base = np.array([x, y, z]) + axis * pole * (10.0 * sx_s + 0.1)
                    radial = np.array([base[0] - ccx, base[1] - ccy, 0.0])
                    rn = np.linalg.norm(radial)
                    radial = radial / rn if rn > 1e-6 else np.array([1.0, 0.0, 0.0])
                    d = axis * pole * 0.75 + radial * 0.45 + rng.normal(0.0, 0.42, 3)
                    d[2] += 0.22
                    d = d / (np.linalg.norm(d) or 1.0)
                    L = float(rng.uniform(5.0, 12.5))
                    pts = [base.tolist()]
                    for j in range(1, 6):
                        t = j / 5.0
                        p = base + d * (L * t) + radial * (0.20 * L * t * t) + np.array([0.0, 0.0, 0.25 * L * t * t * (1.0 if q % 2 else -0.4)])
                        pts.append(p.tolist())
                    radii = [0.052, 0.050, 0.046, 0.040, 0.032, 0.022]
                    pv, pf = tube_arrays(pts, radii, sides=6, samples_per_seg=6)
                    pilus_items.append((pv, pf))

    fv_all, ff_all = _merge_vf(flag_items)
    fl_obj = new_obj("Biofilm_Flagella", mesh_with_material_slots("Biofilm_Flagella_Mesh", fv_all, ff_all, [mats["flagellum"]], None), col_app, parent=root)
    fl_obj["pf_inspect"] = "pili"
    fl_obj["pf_provenance"] = "established_pseudomonas_polar_flagella_helical"
    pv_all, pf_all = _merge_vf(pilus_items)
    pi_obj = new_obj("Biofilm_TypeIV_Pili", mesh_with_material_slots("Biofilm_Pili_Mesh", pv_all, pf_all, [mats["pilus"]], None), col_app, parent=root)
    pi_obj["pf_inspect"] = "pili"
    pi_obj["pf_provenance"] = "established_pseudomonas_type_iv_pili_polar_fine_short"

    return {
        "rods_per_colony": [len(c) for c in colony_rods],
        "rods_total": len(rod_poses),
        "colonies": 5,
        "rod_length_units": 20.0,
        "rod_radius_units": 3.25,
        "eps_obj": eps_obj,
        "eps_strands": st_obj,
        "flagella": fl_obj,
        "pili": pi_obj,
    }
