"""Zone A: cutaway bronchial airway environment with mucosa, cilia, goblet cells, mucus and biofilm focus.

Unit scale: 1 unit = 0.1 mm = 100 um. Lumen inner radius = 10.0 units = 1.0 mm (2.0 mm diameter small bronchus).
Bacteria are NOT drawn as giant pebbles here: an individual 2 um rod is 0.02 units at this scale, so individual rods
are modelled at true micro-scale on the biofilm skin and macro texture is carried by colony mounds and EPS gel.
"""
import math
import numpy as np
import bpy

import config as C
from geometry_utils import (
    new_obj, mesh_from_arrays, mesh_with_material_slots, tube_arrays,
    deterministic_noise3d, batch_replicas_mesh, mat4_from_pos_rot,
)

X_MIN, X_MAX = -19.0, 19.0
R_LUMEN = 10.0
ARC_START = -14.3
ARC_END = 245.7  # kept arc (260 deg); removed window centered on camera direction theta = -64.3 deg


def centerline_yz(x):
    yc = 0.65 * math.sin(x * 0.085)
    zc = 0.85 * math.cos(x * 0.06) - 0.85
    return yc, zc


def inner_radius(x, theta_rad):
    folds = 0.30 * math.sin(5.0 * theta_rad + x * 0.11) + 0.14 * math.sin(11.0 * theta_rad - x * 0.17)
    return R_LUMEN + folds


def build_wall_layer(name, r_offset_in, thickness, mat_inner, mat_cut, cols, zone_id="airway"):
    nx, nt = 72, 104
    xs = np.linspace(X_MIN, X_MAX, nx)
    ts = np.linspace(math.radians(ARC_START), math.radians(ARC_END), nt)
    verts = []
    for outer in (True, False):
        for i in range(nx):
            x = float(xs[i])
            yc, zc = centerline_yz(x)
            for t in ts:
                rin = inner_radius(x, t)
                r = (rin + r_offset_in + thickness) if outer else (rin + r_offset_in)
                verts.append((x, yc + r * math.sin(t), zc + r * math.cos(t)))
    inner_off = nx * nt
    tris = []
    mids = []
    for i in range(nx - 1):
        for j in range(nt - 1):
            a0, a1 = i * nt + j, i * nt + j + 1
            b0, b1 = (i + 1) * nt + j, (i + 1) * nt + j + 1
            tris.append([a0, b0, b1]); mids.append(0)
            tris.append([a0, b1, a1]); mids.append(0)
            ia0, ia1 = inner_off + a0, inner_off + a1
            ib0, ib1 = inner_off + b0, inner_off + b1
            tris.append([ia0, ib1, ib0]); mids.append(0 if r_offset_in == 0.0 else 0)
            tris.append([ia0, ia1, ib1]); mids.append(0 if r_offset_in == 0.0 else 0)
    # Axial end rims (x = X_MIN and X_MAX)
    for end_i in (0, nx - 1):
        for j in range(nt - 1):
            o0 = end_i * nt + j; o1 = o0 + 1
            i0 = inner_off + o0; i1 = i0 + 1
            if end_i == 0:
                tris.append([o0, o1, i1]); mids.append(1)
                tris.append([o0, i1, i0]); mids.append(1)
            else:
                tris.append([o0, i0, i1]); mids.append(1)
                tris.append([o0, i1, o1]); mids.append(1)
    # Longitudinal cut rims at ARC_START and ARC_END
    for end_j in (0, nt - 1):
        for i in range(nx - 1):
            o0 = i * nt + end_j; o1 = (i + 1) * nt + end_j
            i0 = inner_off + o0; i1 = inner_off + o1
            if end_j == 0:
                tris.append([o0, i0, i1]); mids.append(1)
                tris.append([o0, i1, o1]); mids.append(1)
            else:
                tris.append([o0, i1, i0]); mids.append(1)
                tris.append([o0, o1, i1]); mids.append(1)
    me = mesh_with_material_slots(name + "_Mesh", np.array(verts, dtype=np.float32), np.array(tris, dtype=np.int32), [mat_inner, mat_cut], mids, smooth=True)
    obj = new_obj(name, me, cols["airway_walls"])
    C.add_to_zone(obj, zone_id)
    return obj


def surface_point_normal(x, theta_deg):
    t = math.radians(theta_deg)
    yc, zc = centerline_yz(x)
    r = inner_radius(x, t)
    p = np.array([x, yc + r * math.sin(t), zc + r * math.cos(t)])
    n_into_lumen = np.array([0.0, -math.sin(t), -math.cos(t)])
    # account for gentle centerline slope
    slope_y = 0.65 * 0.085 * math.cos(x * 0.085)
    slope_z = -0.85 * 0.06 * math.sin(x * 0.06)
    n_into_lumen = np.array([slope_y * math.sin(t) + slope_z * math.cos(t), -math.sin(t), -math.cos(t)])
    n_into_lumen /= np.linalg.norm(n_into_lumen)
    return p, n_into_lumen


def build_airway(mats, cols):
    # 1. Wall layers: epithelium (0.20 units = 20 um), submucosa (0.34 units = 34 um), smooth muscle ring band (0.20 units = 20 um)
    ep = build_wall_layer("Airway_Epithelium_Inner", 0.0, 0.20, mats["epithelium"], mats["epithelium_edge"], cols)
    ep["pf_inspect"] = None  # epithelium contextual tissue (phages never attack human cells)
    ep["pf_role"] = "human_airway_epithelium_environment"
    sm = build_wall_layer("Airway_Submucosa_Layer", 0.20, 0.32, mats["submucosa"], mats["submucosa"], cols)
    sm["pf_role"] = "human_airway_submucosa_environment"
    mu = build_wall_layer("Airway_SmoothMuscle_Band", 0.52, 0.22, mats["muscle"], mats["muscle"], cols)
    mu["pf_role"] = "human_airway_smooth_muscle_environment"

    # 2. Cilia tiles batched into 8 longitudinal wave bands
    # Cycle 2: longer, denser, lighter cilia (0.085 units = 8.5 um tall, radius 0.005 units = 0.5 um)
    # so the ciliated fringe is actually legible at hero resolution while staying in micro-scale.
    rng = np.random.default_rng(80801)
    # Artistic micro-scale note: a true cilium (0.25 um x 7 um) is sub-pixel at the 2 mm lumen overview
    # (0.0025 x 0.07 units) and points nearly straight at the camera (foreshortened to dots).
    # Rendered cilia are deliberately drawn thicker/longer (0.028 x 0.14 units = 2.8 um x 14 um) so the
    # ciliated fringe is legible; documented as a deliberate stylisation in qa/render_notes.md.
    cilia_v, cilia_f = tube_arrays([(0, 0, 0), (0.0, 0.018, 0.070), (0.0, 0.045, 0.140)], [0.0140, 0.0105, 0.0060], sides=5, samples_per_seg=3)
    band_items = [[] for _ in range(8)]

    def _add_cilium(xx, th):
        band = int(min(7, max(0, (xx + 17.0) / 4.3)))
        p, n = surface_point_normal(xx, th)
        # cilia tilt slightly along mucus transport direction (metachronal direction along +x)
        tilt_dir = np.array([0.85, 0.0, 0.0])
        z_axis = n * 0.94 + tilt_dir * 0.34
        z_axis /= np.linalg.norm(z_axis)
        # build basis (columns x, y, z)
        up = np.array([0.0, 0.0, 1.0]) if abs(z_axis[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        x_b = np.cross(up, z_axis); x_b /= np.linalg.norm(x_b)
        y_b = np.cross(z_axis, x_b)
        Rb = np.array([[x_b[0], y_b[0], z_axis[0]], [x_b[1], y_b[1], z_axis[1]], [x_b[2], y_b[2], z_axis[2]]])
        M = mat4_from_pos_rot(p + n * 0.004, Rb, (1, 1, 1))
        v_w = cilia_v @ M[:3, :3].T + M[:3, 3]
        band_items[band].append((v_w.astype(np.float32), cilia_f))

    # distribute tiles on a grid over kept inner wall, skipping biofilm plaque region
    for band in range(8):
        x0 = -17.0 + band * 4.3
        for row in range(12):
            theta_c = 4.0 + row * 19.0  # theta 4..213 deg (+ sub-t spread) on the kept inner wall, away from cut rims
            for sub_x in range(4):
                for sub_t in range(8):
                    xx = x0 + sub_x * 1.05 + rng.uniform(-0.3, 0.3)
                    th = theta_c + sub_t * 3.2 + rng.uniform(-1.2, 1.2)
                    # leave clear patch around biofilm plaque (theta ~205, x ~ -2.5) for mucus/plaque
                    if abs(xx - (-2.5)) < 4.6 and abs(th - 205.0) < 20.0:
                        continue
                    if th > 222.0:
                        continue
                    _add_cilium(xx, th)

    # Dense ciliary fringe just inside both longitudinal cut rims: silhouetted against the dark
    # lumen it makes the ciliated epithelium legible at the overview scale without a 100x polygon budget.
    for rim_theta in (-11.0, 243.5):
        for band in range(8):
            x0 = -17.0 + band * 4.3
            for sx in range(16):
                xx = x0 + sx * (4.3 / 16.0) + rng.uniform(-0.07, 0.07)
                for depth in range(3):
                    th = rim_theta + (depth - 1) * 1.35 + rng.uniform(-0.45, 0.45)
                    if th < -13.2 or th > 244.8:
                        continue
                    _add_cilium(xx, th)

    cilia_objs = []
    for band in range(8):
        items = band_items[band]
        if not items:
            continue
        vs = np.vstack([it[0] for it in items])
        off = 0; fs = []
        for v, f in items:
            fs.append(f + off); off += len(v)
        fs = np.vstack(fs).astype(np.int32)
        me = mesh_from_arrays(f"Cilia_Band_{band}_Mesh", vs, fs, mat=mats["cilia"], smooth=True)
        ob = new_obj(f"Cilia_Band_{band}", me, cols["airway_cilia"])
        C.add_to_zone(ob, "airway")
        ob["pf_role"] = "human_epithelial_cilia_environment"
        ob["pf_cilia_band"] = band
        # Non-destructive Wave modifier for metachronal motion in Blender viewport/animation
        wv = ob.modifiers.new("Metachronal_Wave", "WAVE")
        wv.use_normal = True
        wv.height = 0.012
        wv.width = 3.0
        wv.narrowness = 1.5
        wv.speed = 0.12
        wv.time_offset = band * 4.0
        wv.use_x = True
        cilia_objs.append(ob)

    # 3. Goblet cell domes (10-14 um mucus-secreting cells) on inner epithelium
    goblet_items = []
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=1.0)
    gt = bpy.context.active_object
    gv = np.array([v.co[:] for v in gt.data.vertices])
    gf = np.array([tuple(p.vertices) for p in gt.data.polygons if len(p.vertices) == 3], dtype=np.int32)
    bpy.data.objects.remove(gt, do_unlink=True)
    for k in range(95):
        xx = rng.uniform(-17, 17)
        th = rng.uniform(5, 218)
        if abs(xx - (-2.5)) < 4.6 and abs(th - 205.0) < 20.0:
            continue
        p, n = surface_point_normal(xx, th)
        up = n
        xr = np.cross(np.array([1.0, 0.0, 0.0]), up); xr /= np.linalg.norm(xr)
        yr = np.cross(up, xr)
        Rb = np.array([[xr[0], up[0], yr[0]], [xr[1], up[1], yr[1]], [xr[2], up[2], yr[2]]])
        M = mat4_from_pos_rot(p + n * 0.035, Rb, (0.085, 0.06, 0.085))
        goblet_items.append((gv @ M[:3, :3].T + M[:3, 3], gf))
    gvs = np.vstack([g[0] for g in goblet_items]).astype(np.float32)
    offs = 0; gfs = []
    for v, f in goblet_items:
        gfs.append(f + offs); offs += len(v)
    gob_obj = new_obj("Airway_Goblet_Cells", mesh_from_arrays("Goblet_Mesh", gvs, np.vstack(gfs).astype(np.int32), mats["goblet"]), cols["airway_walls"])
    C.add_to_zone(gob_obj, "airway")

    # 4. Mucus gel blanket lining lower inner wall (theta 138..226 deg) with lumpy viscoelastic surface
    m_nx, m_nt = 56, 40
    m_ts = np.linspace(math.radians(132.0), math.radians(228.0), m_nt)
    m_xs = np.linspace(-17.5, 17.5, m_nx)
    mverts = []
    for layer in (0, 1):
        for x in m_xs:
            yc, zc = centerline_yz(float(x))
            for t in m_ts:
                rin = inner_radius(float(x), float(t))
                # lumpy thickness 0.28..0.62 units (28-62 um) varying spatially
                thick = 0.42 + 0.12 * math.sin(float(x) * 0.55 + t * 4.0) + 0.06 * float(deterministic_noise3d(float(x), float(t), 0.0, freq=1.8, seed=9))
                r = (rin - thick) if layer == 0 else (rin - 0.01)
                mverts.append((float(x), yc + r * math.sin(float(t)), zc + r * math.cos(float(t))))
    m_inner_off = m_nx * m_nt
    mtris = []
    for i in range(m_nx - 1):
        for j in range(m_nt - 1):
            a, a1 = i * m_nt + j, i * m_nt + j + 1
            b, b1 = (i + 1) * m_nt + j, (i + 1) * m_nt + j + 1
            # top surface (layer 0 is luminal top facing inward) reverse winding to face lumen
            mtris.append([a, b1, b]); mtris.append([a, a1, b1])
            ia, ia1 = m_inner_off + a, m_inner_off + a1
            ib, ib1 = m_inner_off + b, m_inner_off + b1
            mtris.append([ia, ib, ib1]); mtris.append([ia, ib1, ia1])
    # close perimeter of mucus blanket
    for end_j in (0, m_nt - 1):
        for i in range(m_nx - 1):
            a = i * m_nt + end_j; b = (i + 1) * m_nt + end_j
            mtris.append([a, b, m_inner_off + b]); mtris.append([a, m_inner_off + b, m_inner_off + a])
    for end_i in (0, m_nx - 1):
        for j in range(m_nt - 1):
            a = end_i * m_nt + j; b = a + 1
            mtris.append([a, m_inner_off + a, m_inner_off + b]); mtris.append([a, m_inner_off + b, b])
    m_me = mesh_from_arrays("Mucus_Blanket_Mesh", np.array(mverts, dtype=np.float32), np.array(mtris, dtype=np.int32), mats["mucus"], smooth=True)
    m_obj = new_obj("Airway_Mucus_Blanket", m_me, cols["airway_mucus"])
    C.add_to_zone(m_obj, "airway")
    m_obj["pf_role"] = "airway_mucus_environment"

    # 5. Localised P. aeruginosa biofilm focus on mucus surface at theta ~ 204 deg, x ~ -2.5
    th_p = math.radians(204.0)
    x_p = -2.5
    yc_p, zc_p = centerline_yz(x_p)
    r_muc_top = inner_radius(x_p, th_p) - 0.42
    p_plaque = np.array([x_p, yc_p + r_muc_top * math.sin(th_p), zc_p + r_muc_top * math.cos(th_p)])
    # inward normal into lumen:
    n_in = np.array([0.0, -math.sin(th_p), -math.cos(th_p)])
    n_in /= np.linalg.norm(n_in)
    # tangent plane basis on airway wall: t_x along airway X, t_c along circumference
    t_x = np.array([1.0, 0.0, 0.0])
    t_c = np.cross(n_in, t_x); t_c /= np.linalg.norm(t_c)
    t_x = np.cross(t_c, n_in); t_x /= np.linalg.norm(t_x)

    # Build plaque colony micro-towers with metaballs on tangent plane, converted to opaque bacterial colony mesh
    mb = bpy.data.metaballs.new("Airway_Plaque_Metaballs")
    mb.resolution = 0.11
    mb.render_resolution = 0.11
    mb.threshold = 0.58
    for k in range(44):
        a = k * 2.39996
        rr = 0.25 + 0.15 * math.sqrt(k) * 2.7
        if rr > 2.9:
            rr = 2.9 * ((k % 5) + 1) / 5.0
        local_cx = rr * math.cos(a)
        local_cy = rr * math.sin(a) * 0.85
        h = max(0.14, 1.25 - 0.26 * rr) + 0.28 * math.sin(k * 3.1)
        world_pt = p_plaque + t_x * local_cx + t_c * local_cy + n_in * h * 0.45
        el = mb.elements.new()
        el.co = tuple(world_pt)
        el.radius = 0.60 + 0.18 * ((k * 7) % 4) / 3.0
        el.stiffness = 2.0
    mb_ob = bpy.data.objects.new("Biofilm_Plaque_Colonies", mb)
    cols["airway_biofilm"].objects.link(mb_ob)
    bpy.ops.object.select_all(action="DESELECT")
    mb_ob.select_set(True)
    bpy.context.view_layer.objects.active = mb_ob
    bpy.ops.object.convert(target="MESH")
    pl_ob = bpy.context.view_layer.objects.active
    pl_ob.name = "Airway_Biofilm_Colony_Mounds"
    pl_ob.data.materials.append(mats["biofilm_plaque"])
    for p in pl_ob.data.polygons:
        p.use_smooth = True
    pl_ob.parent = bpy.data.objects["ZoneRoot_airway"]
    pl_ob.location = (0, 0, 0)
    pl_ob["pf_inspect"] = None
    pl_ob["pf_role"] = "pseudomonas_biofilm_focus_in_airway_mucus"

    # EPS gel halo over plaque (slightly larger smooth capsule blob with transmission so colony structure shows through)
    mb2 = bpy.data.metaballs.new("Airway_EPS_Halo_MB")
    mb2.resolution = 0.12
    mb2.threshold = 0.55
    for k in range(7):
        a = k * (2 * math.pi / 6.0) if k < 6 else 0.0
        rr = 1.55 if k < 6 else 0.0
        wp = p_plaque + t_x * (rr * math.cos(a)) + t_c * (rr * math.sin(a)) + n_in * (0.40 if k == 6 else 0.20)
        el = mb2.elements.new()
        el.co = tuple(wp)
        el.radius = 1.05 if k < 6 else 1.25
    h_ob = bpy.data.objects.new("Biofilm_Plaque_EPS_Sheath", mb2)
    cols["airway_biofilm"].objects.link(h_ob)
    bpy.ops.object.select_all(action="DESELECT")
    h_ob.select_set(True)
    bpy.context.view_layer.objects.active = h_ob
    bpy.ops.object.convert(target="MESH")
    halo = bpy.context.view_layer.objects.active
    halo.name = "Airway_Biofilm_EPS_Sheath"
    halo.data.materials.append(mats["matrix"])
    for p in halo.data.polygons:
        p.use_smooth = True
    halo.parent = bpy.data.objects["ZoneRoot_airway"]
    halo.location = (0, 0, 0)
    halo["pf_inspect"] = "matrix"

    # True-scale micro-rods (0.02 units = 2 um long) textured over plaque surface for close-inspection reward
    # Small icosahedron-based pill prototype (few faces) scaled (0.010, 0.0035, 0.0035) units = 2 um x 0.7 um bacteria!
    micro_proto_v = np.array([
        (-0.01, 0, 0), (-0.005, 0.0035, 0), (-0.005, 0, 0.0035), (-0.005, -0.0035, 0), (-0.005, 0, -0.0035),
        (0.005, 0.0035, 0), (0.005, 0, 0.0035), (0.005, -0.0035, 0), (0.005, 0, -0.0035), (0.01, 0, 0)
    ])
    micro_proto_f = np.array([
        [0, 2, 1], [0, 3, 2], [0, 4, 3], [0, 1, 4],
        [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 4, 8], [3, 8, 7], [4, 1, 5], [4, 5, 8],
        [5, 6, 9], [6, 7, 9], [7, 8, 9], [8, 5, 9]
    ], dtype=np.int32)
    micro_mats = []
    for k in range(640):
        a = rng.uniform(0, 2 * math.pi)
        rr = 2.8 * math.sqrt(rng.uniform(0, 1))
        lx, ly = rr * math.cos(a), rr * math.sin(a) * 0.85
        mound_h = max(0.12, (1.25 - 0.26 * rr) * 0.95)
        pos = p_plaque + t_x * lx + t_c * ly + n_in * mound_h
        yaw = rng.uniform(0, math.pi)
        rot_t = t_x * math.cos(yaw) + t_c * math.sin(yaw)
        Rb = _basis_cols(rot_t, n_in)
        micro_mats.append(mat4_from_pos_rot(pos, Rb, (1, 1, 1)))
    mic_obj = batch_replicas_mesh("Airway_Biofilm_TrueScale_Rods", micro_proto_v, micro_proto_f, micro_mats, cols["airway_biofilm"], mats["porin"], parent=bpy.data.objects["ZoneRoot_airway"])
    mic_obj["pf_role"] = "true_scale_2um_pseudomonas_rods_on_airway_plaque"

    # 6. Nebulised micro-droplet carriers (2-8 um diameter) in airway lumen, NOT giant phages
    drop_proto_v, drop_proto_f = _sphere_arrays(1.0, n_u=10, n_v=8)
    drop_mats = []
    for k in range(175):
        # droplet stream entering from upper-right cutaway opening and curving down toward mucus plaque
        t = rng.uniform(0.0, 1.0)
        cx = 14.0 * (1 - t) + (-1.5) * t + rng.normal(0, 2.2) if hasattr(rng, "normal") else 14.0 * (1 - t) + (-1.5) * t + rng.uniform(-2.0, 2.0)
        cy = -1.5 + 2.5 * math.sin(t * 3.14) + rng.uniform(-3.2, 3.2)
        cz = 8.5 * (1 - t) + (-4.5) * t + rng.uniform(-2.6, 2.6)
        r_drop = rng.uniform(0.011, 0.034)  # diameter 2.2 to 6.8 um
        M = mat4_from_pos_rot((cx, cy, cz), np.eye(3), (r_drop, r_drop, r_drop))
        drop_mats.append(M)
    drops = batch_replicas_mesh("Nebulised_Aerosol_Microdroplets", drop_proto_v, drop_proto_f, drop_mats, cols["airway_aerosol"], mats["aerosol_drop"], parent=bpy.data.objects["ZoneRoot_airway"])
    drops["pf_role"] = "nebulised_microdroplet_carriers_phages_inside_are_subscale"
    # Subtle drift animation on droplets mesh via Wave modifier
    wv = drops.modifiers.new("Mist_Drift", "WAVE")
    wv.height = 0.12; wv.width = 5.0; wv.speed = 0.04

    # 7. Two soft neutrophil sentinels deep in lumen background (12 um diameter -> 0.12 unit diameter -> radius 0.06 units)
    for ni, (nx, ny, nz) in enumerate([(-12.5, 2.5, 2.5), (-14.0, -1.2, 4.2)]):
        nv, nf = _sphere_arrays(0.062, n_u=18, n_v=12)
        # lobulated nucleus bulges subtle on cell surface
        nv[:, 0] *= 1.0 + 0.12 * np.sin(nv[:, 1] * 90.0)
        nob = new_obj(f"Airway_Neutrophil_Sentinel_{ni}", mesh_from_arrays(f"Neutrophil_{ni}_Mesh", nv.astype(np.float32), nf, mats["neutrophil"]), cols["airway_aerosol"], parent=bpy.data.objects["ZoneRoot_airway"])
        nob.location = (nx, ny, nz)
        nob["pf_role"] = "human_neutrophil_immune_environment_not_phage_host"

    # Viewport anchor for airway biofilm callout
    anchor = bpy.data.objects.new("Anchor_Airway_Biofilm", None)
    anchor.location = tuple(p_plaque + n_in * 0.8)
    anchor.empty_display_size = 0.3
    anchor["pf_inspect"] = "matrix"
    anchor["pf_label_text"] = "P. aeruginosa mucus biofilm focus"
    cols["labels"].objects.link(anchor)
    anchor.parent = bpy.data.objects["ZoneRoot_airway"]

    return {"epithelium": ep, "mucus": m_obj, "plaque_center_local": p_plaque.tolist(), "droplets": drops}


def _basis_cols(x_dir, z_dir):
    z = np.asarray(z_dir, dtype=np.float64); z /= np.linalg.norm(z)
    x = np.asarray(x_dir, dtype=np.float64)
    x = x - z * np.dot(x, z)
    if np.linalg.norm(x) < 1e-6:
        x = np.array([1.0, 0.0, 0.0])
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    return np.array([[x[0], y[0], z[0]], [x[1], y[1], z[1]], [x[2], y[2], z[2]]])


def _sphere_arrays(radius, n_u=16, n_v=12):
    verts = []
    for j in range(n_v + 1):
        v = math.pi * j / n_v
        for i in range(n_u):
            u = 2 * math.pi * i / n_u
            verts.append((radius * math.sin(v) * math.cos(u), radius * math.sin(v) * math.sin(u), radius * math.cos(v)))
    tris = []
    for j in range(n_v):
        for i in range(n_u):
            i2 = (i + 1) % n_u
            a, b = j * n_u + i, j * n_u + i2
            c, d = (j + 1) * n_u + i2, (j + 1) * n_u + i
            if j > 0:
                tris.append([a, c, b])
            if j < n_v - 1:
                tris.append([a, d, c])
    return np.array(verts, dtype=np.float32), np.array(tris, dtype=np.int32)
