"""Zone A: cutaway bronchial airway environment with mucosa, cilia, goblet cells, mucus and biofilm focus.

Unit scale: 1 unit = 0.1 mm = 100 um. Lumen inner radius = 10.0 units = 1.0 mm (2.0 mm diameter small
bronchus). The cutaway segment runs X_MIN..X_MAX = -52..19 units (7.1 mm) so the tube recedes out of frame
instead of ending in a dark void; the 0.5 mm scale bar is unchanged and still exact.

Scale honesty
---------------
* Individual P. aeruginosa rods are ~2 um x 0.65 um = 0.02 x 0.0065 units at this scale, so they are
  modelled at true micro-scale on the biofilm skin (Airway_Biofilm_TrueScale_Rods); macro relief is carried
  by colony mounds, nodule clusters and the EPS gel.
* Cilia are ILLUSTRATIVE. A real cilium is ~0.25 um x 6-7 um = 0.0025 x 0.065 units and is sub-pixel at a
  0.5 mm overview. This module builds two levels:
    - macro fringe  (material ``M_Cilia_Macro_Illustrative``): dense, ~1.8 um diameter x 11-13 um long,
      an explicit exaggeration so the ciliated epithelium is legible at the overview scale;
    - fine layer   (material ``M_Cilia``): ~0.5 um diameter x 6.8 um long, placed at every second site for
      close inspection.
  The 0.5 mm physical scale bar is generated from scene units and is unaffected by this stylisation.
"""
import math
import numpy as np
import bpy

import config as C
from geometry_utils import (
    new_obj, mesh_from_arrays, mesh_with_material_slots, tube_arrays,
    batch_replicas_mesh, mat4_from_pos_rot, capsule_profile,
)

X_MIN, X_MAX = -52.0, 19.0
R_LUMEN = 10.0
ARC_START = -14.3
ARC_END = 245.7  # kept arc (260 deg); removed window centred on camera direction theta = -64.3 deg

# Localised P. aeruginosa biofilm focus (tangent-plane anchor on the mucus surface)
PLAQUE_X = -2.5
PLAQUE_THETA = 204.0
PLAQUE_RADIUS = 4.35  # units -> ~0.87 mm long plaque footprint (localised, ~12% of the 7.1 mm cutaway)

# Mucus blanket covers the lower / back wall of the cutaway
MUCUS_THETA_START = 126.0
MUCUS_THETA_END = 236.0

# Longitudinal mucin ridges on the mucus blanket: (theta centre deg, amplitude units, width deg, phase)
_MUCUS_RIDGES = [
    (149.0, 0.30, 5.0, 0.3),
    (164.0, 0.24, 4.0, 1.1),
    (187.0, 0.30, 4.5, 2.2),
    (214.0, 0.30, 5.0, 0.8),
    (224.0, 0.22, 3.5, 1.7),
]

# Sub-lobes of the plaque and its embedded nodule towers (normalised tangent coordinates)
_PLAQUE_LOBES = [
    (-0.38, 0.28, 0.40, 0.32), (0.36, 0.20, 0.34, 0.30), (-0.06, -0.40, 0.36, 0.30),
    (0.32, -0.34, 0.30, 0.28), (-0.52, -0.18, 0.26, 0.27), (0.06, 0.56, 0.24, 0.25),
    (0.58, -0.02, 0.20, 0.24),
]


# ---------------------------------------------------------------------------
# Airway parametric surface
# ---------------------------------------------------------------------------
def centerline_yz(x):
    return 0.65 * np.sin(x * 0.085), 0.85 * np.cos(x * 0.06) - 0.85


def inner_radius(x, theta_rad):
    folds = 0.42 * np.sin(5.0 * theta_rad + x * 0.11) + 0.22 * np.sin(11.0 * theta_rad - x * 0.17)
    return R_LUMEN + folds


def _inward_normal(x, theta_rad):
    """Unit normal pointing from the airway wall into the lumen."""
    slope_y = 0.65 * 0.085 * np.cos(x * 0.085)
    slope_z = -0.85 * 0.06 * np.sin(x * 0.06)
    nx = slope_y * np.sin(theta_rad) + slope_z * np.cos(theta_rad)
    ny = -np.sin(theta_rad)
    nz = -np.cos(theta_rad)
    n = np.stack([nx, ny, nz], axis=-1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def surface_point_normal(x, theta_deg):
    t = math.radians(theta_deg)
    yc, zc = centerline_yz(x)
    r = float(inner_radius(x, t))
    p = np.array([x, float(yc) + r * math.sin(t), float(zc) + r * math.cos(t)])
    n = np.asarray(_inward_normal(float(x), t), dtype=np.float64)
    return p, n


def _mucus_thickness(x, th_deg):
    """Airway mucus thickness in scene units (1 unit = 0.1 mm) at axial x and angle th_deg.

    Uneven viscoelastic gel: longitudinal mucin ridges, fine cross-ripples, a thickened meniscus
    collar pooled around the biofilm plaque, and thinned windows where the ciliated epithelium shows
    through. Works on scalars and numpy arrays.
    """
    base = 0.30 + 0.10 * np.sin(x * 0.36 + th_deg * 0.0385) + 0.06 * np.sin(x * 0.9 - th_deg * 0.087 + 1.2)
    ridge = 0.0
    for th0, amp, width, ph in _MUCUS_RIDGES:
        ridge = ridge + amp * np.exp(-((th_deg - th0) / width) ** 2) * (0.55 + 0.45 * np.sin(x * 0.22 + ph) ** 2)
    dx = (x - PLAQUE_X) / 4.7
    dth = (th_deg - PLAQUE_THETA) / 26.5
    rr = np.sqrt(dx * dx + dth * dth)
    meniscus = 0.42 * np.exp(-((rr - 1.06) / 0.30) ** 2)
    pooled = 0.14 * np.exp(-(rr / 0.85) ** 2)
    win = (
        np.exp(-(((x + 17.0) / 6.0) ** 2 + ((th_deg - 147.0) / 11.0) ** 2))
        + 0.9 * np.exp(-(((x - 9.0) / 5.5) ** 2 + ((th_deg - 172.0) / 10.0) ** 2))
        + 0.8 * np.exp(-(((x + 31.0) / 6.0) ** 2 + ((th_deg - 176.0) / 10.0) ** 2))
    )
    thick = base + ridge + meniscus + pooled + 0.07 * np.sin(x * 2.1 + th_deg * 0.9) * np.cos(x * 0.7 - th_deg * 1.4)
    thick = thick * (1.0 - 0.72 * np.clip(win, 0.0, 1.0))
    return np.maximum(0.10, thick)


def _mucus_top_point(x, theta_deg, inward_extra=0.0):
    """Point on the luminal surface of the mucus blanket plus the inward (lumen) normal."""
    t = math.radians(theta_deg)
    yc, zc = centerline_yz(x)
    r = float(inner_radius(x, t)) - float(_mucus_thickness(x, theta_deg)) - inward_extra
    p = np.array([x, float(yc) + r * math.sin(t), float(zc) + r * math.cos(t)])
    n = np.asarray(_inward_normal(float(x), t), dtype=np.float64)
    return p, n


# ---------------------------------------------------------------------------
# Wall layers
# ---------------------------------------------------------------------------
def build_wall_layer(name, r_offset_in, thickness, mat_inner, mat_cut, cols, zone_id="airway"):
    nx, nt = 96, 112
    xs = np.linspace(X_MIN, X_MAX, nx)
    ts = np.linspace(math.radians(ARC_START), math.radians(ARC_END), nt)
    verts = []
    for outer in (True, False):
        for i in range(nx):
            x = float(xs[i])
            yc, zc = centerline_yz(x)
            for t in ts:
                rin = float(inner_radius(x, t))
                r = (rin + r_offset_in + thickness) if outer else (rin + r_offset_in)
                verts.append((x, float(yc) + r * math.sin(t), float(zc) + r * math.cos(t)))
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
            tris.append([ia0, ib1, ib0]); mids.append(0)
            tris.append([ia0, ia1, ib1]); mids.append(0)
    # Axial end rims (x = X_MIN and x = X_MAX)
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


# ---------------------------------------------------------------------------
# Plaque (tangent coordinates -> curved airway surface)
# ---------------------------------------------------------------------------
def _plaque_world(lx, ly, height):
    """Map plaque tangent coords (lx along airway axis, ly circumferential arc, units) to world points
    `height` units above the local mucus top surface, following the curved airway wall."""
    lx_a = np.asarray(lx, dtype=np.float64)
    ly_a = np.asarray(ly, dtype=np.float64)
    x = PLAQUE_X + lx_a
    th_deg = PLAQUE_THETA + np.degrees(ly_a / 9.5)
    t = np.radians(th_deg)
    yc, zc = centerline_yz(x)
    rin = inner_radius(x, t)
    thk = _mucus_thickness(x, th_deg)
    r = rin - thk
    p = np.stack([x, yc + r * np.sin(t), zc + r * np.cos(t)], axis=-1)
    n = _inward_normal(x, t)
    return p + n * np.asarray(height, dtype=np.float64)[..., None]


def _plaque_noise(lx, ly):
    return (
        np.sin(lx * 0.85 + ly * 0.63 + 0.7) * np.cos(ly * 0.74 - lx * 0.42) * 0.55
        + np.sin(lx * 1.9 - ly * 1.3 + 1.9) * 0.30
        + np.cos(ly * 2.3 + lx * 1.7) * 0.20
    )


def _plaque_base_height(lx, ly):
    """Macro surface height of the P. aeruginosa plaque in units above the mucus top surface."""
    rho = np.sqrt((lx / PLAQUE_RADIUS) ** 2 + (ly / (PLAQUE_RADIUS * 0.94)) ** 2)
    h = 0.06 + 0.42 * np.clip(1.0 - rho, 0.0, 1.0) ** 0.65
    for bx, by, amp, sig in _PLAQUE_LOBES:
        h = h + amp * np.exp(-(((lx / PLAQUE_RADIUS - bx) / sig) ** 2 + ((ly / (PLAQUE_RADIUS * 0.94) - by) / sig) ** 2))
    h = h + 0.09 * _plaque_noise(lx, ly) * np.clip(rho, 0.0, 1.0)
    return np.maximum(0.05, h)


def _grid_volume_arrays(P_top, P_bot, present, top_mat=0, bot_mat=0, rim_mat=0):
    """Closed thin volume from two (n0, n1, 3) point grids plus a per-quad visibility mask."""
    n0, n1 = P_top.shape[0], P_top.shape[1]
    verts = np.vstack([P_top.reshape(-1, 3), P_bot.reshape(-1, 3)]).astype(np.float32)
    off = n0 * n1
    tris, mids = [], []
    top_arr = np.ndim(top_mat) > 0
    bot_arr = np.ndim(bot_mat) > 0
    rim_arr = np.ndim(rim_mat) > 0
    for i in range(n0 - 1):
        for j in range(n1 - 1):
            if not present[i, j]:
                continue
            a = i * n1 + j; b = (i + 1) * n1 + j; c = b + 1; d = a + 1
            tm = int(top_mat[i, j]) if top_arr else int(top_mat)
            bm = int(bot_mat[i, j]) if bot_arr else int(bot_mat)
            rm = int(rim_mat[i, j]) if rim_arr else int(rim_mat)
            tris.append((a, b, c)); mids.append(tm)
            tris.append((a, c, d)); mids.append(tm)
            tris.append((off + a, off + c, off + b)); mids.append(bm)
            tris.append((off + a, off + d, off + c)); mids.append(bm)
            if i == 0 or not present[i - 1, j]:
                tris.append((a, d, off + d)); mids.append(rm)
                tris.append((a, off + d, off + a)); mids.append(rm)
            if i == n0 - 2 or not present[i + 1, j]:
                tris.append((b, off + b, off + c)); mids.append(rm)
                tris.append((b, off + c, c)); mids.append(rm)
            if j == 0 or not present[i, j - 1]:
                tris.append((a, off + a, off + b)); mids.append(rm)
                tris.append((a, off + b, b)); mids.append(rm)
            if j == n1 - 2 or not present[i, j + 1]:
                tris.append((d, c, off + c)); mids.append(rm)
                tris.append((d, off + c, off + d)); mids.append(rm)
    return verts, np.asarray(tris, dtype=np.int32), np.asarray(mids, dtype=np.int32)


def _polar_volume_arrays(P_top, P_bot, top_center=None, bot_center=None):
    """Closed volume between two (n_r, n_theta, 3) world grids ordered inner to outer ring.

    With `top_center`/`bot_center` the inner ring is closed by fans to a centre
    point (solid disc); without them it is closed by an inner rim (annulus).
    Unlike a boolean-masked grid this yields a smooth, stair-step-free outline.
    """
    n_r, n_th = P_top.shape[0], P_top.shape[1]
    top = P_top.reshape(-1, 3).astype(np.float64)
    bot = P_bot.reshape(-1, 3).astype(np.float64)
    off_b = len(top)
    verts = [top, bot]
    tris = []

    def ti(k, j):
        return k * n_th + (j % n_th)

    def bi(k, j):
        return off_b + k * n_th + (j % n_th)

    base = 0
    if top_center is not None:
        base = 1
        verts.append(np.asarray(top_center, dtype=np.float64).reshape(1, 3))
    if bot_center is not None:
        verts.append(np.asarray(bot_center, dtype=np.float64).reshape(1, 3))
        bcenter_idx = off_b + len(top)
    else:
        bcenter_idx = None

    for k in range(n_r - 1):
        for j in range(n_th):
            a, b, c, d = ti(k, j), ti(k + 1, j), ti(k + 1, j + 1), ti(k, j + 1)
            tris.append((a, b, c)); tris.append((a, c, d))
            a2, b2, c2, d2 = bi(k, j), bi(k + 1, j), bi(k + 1, j + 1), bi(k, j + 1)
            tris.append((a2, c2, b2)); tris.append((a2, d2, c2))

    if top_center is not None:
        for j in range(n_th):
            tris.append((base - 1, ti(0, j), ti(0, j + 1)))
    else:
        for j in range(n_th):
            a, d = ti(0, j), ti(0, j + 1)
            a2, d2 = bi(0, j), bi(0, j + 1)
            tris.append((a, d2, a2)); tris.append((a, d, d2))

    if bot_center is not None:
        for j in range(n_th):
            tris.append((bcenter_idx, bi(0, j + 1), bi(0, j)))
    else:
        for j in range(n_th):
            a, d = bi(0, j), bi(0, j + 1)
            a2, d2 = bi(0, j + 1), bi(0, j)
            tris.append((a, a2, d)); tris.append((a, d, d2))

    for j in range(n_th):
        a, d = ti(n_r - 1, j), ti(n_r - 1, j + 1)
        a2, d2 = bi(n_r - 1, j), bi(n_r - 1, j + 1)
        tris.append((a, a2, d2)); tris.append((a, d2, d))

    verts_all = np.vstack(verts).astype(np.float32)
    tris_all = np.asarray(tris, dtype=np.int32)
    return verts_all, tris_all, np.zeros(len(tris_all), dtype=np.int32)


# ---------------------------------------------------------------------------
# Airway assembly
# ---------------------------------------------------------------------------
def build_airway(mats, cols):
    rng = np.random.default_rng(80801)

    # 1. Wall layers: epithelium (0.20 units = 20 um), submucosa (0.32 units = 32 um),
    #    smooth muscle band (0.22 units = 22 um). Distinct cut-edge materials per layer.
    ep = build_wall_layer("Airway_Epithelium_Inner", 0.0, 0.20, mats["epithelium"], mats["epithelium_edge"], cols)
    ep["pf_inspect"] = None  # epithelium contextual tissue (phages never attack human cells)
    ep["pf_role"] = "human_airway_epithelium_environment"
    sm = build_wall_layer("Airway_Submucosa_Layer", 0.20, 0.32, mats["submucosa"], mats["submucosa_edge"], cols)
    sm["pf_role"] = "human_airway_submucosa_environment"
    mu = build_wall_layer("Airway_SmoothMuscle_Band", 0.52, 0.22, mats["muscle"], mats["muscle_edge"], cols)
    mu["pf_role"] = "human_airway_smooth_muscle_environment"

    # 2. Cilia: two-level fringe batched into 8 longitudinal wave bands
    #    (macro illustrative layer + true-scale fine layer, see module docstring).
    cilia_macro_v, cilia_macro_f = tube_arrays(
        [(0.0, 0.0, 0.0), (0.008, 0.003, 0.052), (0.024, 0.008, 0.108)],
        [0.0125, 0.0090, 0.0035], sides=5, samples_per_seg=2)
    cilia_fine_v, cilia_fine_f = tube_arrays(
        [(0.0, 0.0, 0.0), (0.006, 0.002, 0.034), (0.018, 0.006, 0.068)],
        [0.0026, 0.0021, 0.0011], sides=4, samples_per_seg=2)
    macro_items = [[] for _ in range(8)]
    fine_items = [[] for _ in range(8)]
    x_lo, x_hi = X_MIN + 1.4, X_MAX - 1.2

    def _band_of(xx):
        return int(min(7, max(0, (xx - x_lo) / (x_hi - x_lo) * 8.0)))

    def _add_cilium(xx, th, fine=False):
        p, n = surface_point_normal(xx, th)
        # cilia tilt slightly along the metachronal mucus-transport direction (+x)
        tilt_dir = np.array([0.85, 0.0, 0.0])
        z_axis = n * 0.94 + tilt_dir * 0.34
        z_axis /= np.linalg.norm(z_axis)
        up = np.array([0.0, 0.0, 1.0]) if abs(z_axis[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        x_b = np.cross(up, z_axis); x_b /= np.linalg.norm(x_b)
        y_b = np.cross(z_axis, x_b)
        Rb = np.array([[x_b[0], y_b[0], z_axis[0]], [x_b[1], y_b[1], z_axis[1]], [x_b[2], y_b[2], z_axis[2]]])
        M = mat4_from_pos_rot(p + n * 0.003, Rb, (1, 1, 1))
        band = _band_of(xx)
        if fine:
            v_w = (cilia_fine_v @ M[:3, :3].T + M[:3, 3]).astype(np.float32)
            fine_items[band].append((v_w, cilia_fine_f))
        else:
            v_w = (cilia_macro_v @ M[:3, :3].T + M[:3, 3]).astype(np.float32)
            macro_items[band].append((v_w, cilia_macro_f))

    # distributed tiles over the kept inner wall, skipping the biofilm plaque region
    for band in range(8):
        x0 = x_lo + (x_hi - x_lo) * band / 8.0
        band_w = (x_hi - x_lo) / 8.0
        for row in range(12):
            theta_c = 4.0 + row * 19.0  # theta 4..213 deg (+ sub_t spread) on the kept inner wall
            for sub_x in range(7):
                for sub_t in range(8):
                    xx = x0 + (sub_x + rng.uniform(0.05, 0.95)) * (band_w / 7.0)
                    th = theta_c + sub_t * 3.2 + rng.uniform(-1.1, 1.1)
                    if abs(xx - PLAQUE_X) < 6.0 and abs(th - PLAQUE_THETA) < 34.0:
                        continue
                    if th > 235.0:
                        continue
                    _add_cilium(xx, th, fine=False)
                    if (sub_x + sub_t) % 2 == 0:
                        _add_cilium(xx, th, fine=True)

    # dense ciliary fringe just inside both longitudinal cut rims (silhouette against the dark lumen)
    for rim_theta in (-11.0, 243.7):
        for band in range(8):
            x0 = x_lo + (x_hi - x_lo) * band / 8.0
            band_w = (x_hi - x_lo) / 8.0
            for sx in range(24):
                xx = x0 + (sx + rng.uniform(0.1, 0.9)) * (band_w / 24.0)
                for depth in range(4):
                    th = rim_theta + (depth - 1.5) * 1.25 + rng.uniform(-0.45, 0.45)
                    if th < -13.2 or th > 244.8:
                        continue
                    _add_cilium(xx, th, fine=False)
                    if depth in (1, 2):
                        _add_cilium(xx, th, fine=True)

    cilia_objs = []
    for band in range(8):
        mi = macro_items[band]
        fi = fine_items[band]
        if not mi and not fi:
            continue
        vs_parts, fs_parts = [], []
        off = 0
        for v, f in mi:
            vs_parts.append(v); fs_parts.append(f + off); off += len(v)
        for v, f in fi:
            vs_parts.append(v); fs_parts.append(f + off); off += len(v)
        vs = np.vstack(vs_parts)
        fs = np.vstack(fs_parts).astype(np.int32)
        mids = [0] * sum(len(f) for _, f in mi) + [1] * sum(len(f) for _, f in fi)
        me = mesh_with_material_slots(f"Cilia_Band_{band}_Mesh", vs, fs, [mats["cilia_macro"], mats["cilia"]], mids, smooth=True)
        ob = new_obj(f"Cilia_Band_{band}", me, cols["airway_cilia"])
        C.add_to_zone(ob, "airway")
        ob["pf_role"] = "human_epithelial_cilia_environment"
        ob["pf_cilia_band"] = band
        ob["pf_cilia_scale_note"] = "macro layer is illustrative (M_Cilia_Macro_Illustrative); fine layer is near true scale (M_Cilia)"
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

    # 3. Goblet cell domes (10-14 um mucus-secreting cells) on the inner epithelium
    goblet_items = []
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=1.0)
    gt = bpy.context.active_object
    gv = np.array([v.co[:] for v in gt.data.vertices])
    gf = np.array([tuple(p.vertices) for p in gt.data.polygons if len(p.vertices) == 3], dtype=np.int32)
    bpy.data.objects.remove(gt, do_unlink=True)
    for k in range(110):
        xx = rng.uniform(X_MIN + 2.0, X_MAX - 2.0)
        th = rng.uniform(26.0, 122.0) if rng.uniform() < 0.70 else rng.uniform(136.0, 228.0)
        if abs(xx - PLAQUE_X) < 6.0 and abs(th - PLAQUE_THETA) < 34.0:
            continue
        p, n = surface_point_normal(xx, th)
        up = n
        xr = np.cross(np.array([1.0, 0.0, 0.0]), up); xr /= np.linalg.norm(xr)
        yr = np.cross(up, xr)
        Rb = np.array([[xr[0], up[0], yr[0]], [xr[1], up[1], yr[1]], [xr[2], up[2], yr[2]]])
        M = mat4_from_pos_rot(p + n * 0.070, Rb, (0.200, 0.160, 0.200))
        goblet_items.append((gv @ M[:3, :3].T + M[:3, 3], gf))
    gvs = np.vstack([g[0] for g in goblet_items]).astype(np.float32)
    offs = 0
    gfs = []
    for v, f in goblet_items:
        gfs.append(f + offs); offs += len(v)
    gob_obj = new_obj("Airway_Goblet_Cells", mesh_from_arrays("Goblet_Mesh", gvs, np.vstack(gfs).astype(np.int32), mats["goblet"]), cols["airway_walls"])
    C.add_to_zone(gob_obj, "airway")
    gob_obj["pf_role"] = "human_airway_goblet_cells_environment"

    # 4. Mucus gel blanket with uneven thickness, mucin ridges, a thickened meniscus around the
    #    plaque and viscoelastic strands. One object with two material slots (gel + ridge gel).
    m_nx, m_nt = 120, 52
    xs_m = np.linspace(X_MIN + 0.6, X_MAX - 0.6, m_nx)
    ths_m = np.linspace(MUCUS_THETA_START, MUCUS_THETA_END, m_nt)
    XM, TM = np.meshgrid(xs_m, ths_m, indexing="ij")
    THD = TM
    TR = np.radians(THD)
    YCM, ZCM = centerline_yz(XM)
    RINM = inner_radius(XM, TR)
    THKM = _mucus_thickness(XM, THD)
    R_TOP = RINM - THKM
    R_BOT = RINM - 0.015
    P_TOP = np.stack([XM, YCM + R_TOP * np.sin(TR), ZCM + R_TOP * np.cos(TR)], axis=-1)
    P_BOT = np.stack([XM, YCM + R_BOT * np.sin(TR), ZCM + R_BOT * np.cos(TR)], axis=-1)
    present_m = np.ones((m_nx - 1, m_nt - 1), dtype=bool)
    mv, mf, mm = _grid_volume_arrays(P_TOP, P_BOT, present_m, 0, 0, 0)
    m_parts_v = [mv]
    m_parts_f = [mf]
    m_mids = [mm]
    m_off = len(mv)

    def _add_mucus_tube(ctrl, radii, sides=7, samples=7, mat_idx=1):
        nonlocal m_off
        tv, tf = tube_arrays(ctrl, radii, sides=sides, samples_per_seg=samples)
        m_parts_v.append(tv)
        m_parts_f.append(tf + m_off)
        m_mids.append(np.full(len(tf), mat_idx, dtype=np.int32))
        m_off += len(tv)

    # longitudinal mucin ridges riding the gel surface
    for th0, amp, width, ph in _MUCUS_RIDGES:
        x_start = X_MIN + 3.0 + 2.0 * math.sin(th0)
        x_end = X_MAX - 2.5 - 2.0 * math.cos(th0)
        ctrl = []
        for k in range(9):
            t = k / 8.0
            xx = x_start + (x_end - x_start) * t
            th = th0 + 2.0 * math.sin(2.3 * math.pi * t + th0) + 1.2 * math.sin(1.4 * math.pi * t + th0 * 0.3)
            p, n = _mucus_top_point(xx, th)
            ctrl.append(p + n * (amp * 0.32))
        rad = 0.045 + amp * 0.17
        radii = [rad * (0.50 + 0.50 * math.sin(math.pi * (k + 0.5) / 9.0)) for k in range(9)]
        _add_mucus_tube(ctrl, radii, sides=7, samples=7, mat_idx=1)

    # thickened mucus meniscus collar pooled around the plaque
    ring_ctrl = []
    for k in range(25):
        a = 2.0 * math.pi * k / 24.0
        lx = 5.15 * math.cos(a) * (1.0 + 0.10 * math.sin(3.0 * a + 0.6))
        ly = 4.85 * math.sin(a) * (1.0 + 0.10 * math.sin(2.0 * a + 1.0))
        th = PLAQUE_THETA + math.degrees(ly / 9.5)
        p, n = _mucus_top_point(PLAQUE_X + lx, th)
        ring_ctrl.append(p + n * 0.05)
    ring_radii = [0.085 + 0.045 * (0.5 + 0.5 * math.sin(3.0 * 2.0 * math.pi * k / 24.0 + 0.4)) for k in range(25)]
    _add_mucus_tube(ring_ctrl, ring_radii, sides=7, samples=3, mat_idx=1)

    # viscoelastic mucus strands lifting off the blanket into the lumen
    for k in range(18):
        x0 = rng.uniform(X_MIN + 5.0, X_MAX - 4.0)
        th0 = rng.uniform(136.0, 226.0)
        if abs(x0 - PLAQUE_X) < 6.0 and abs(th0 - PLAQUE_THETA) < 30.0:
            th0 = min(226.0, th0 + 34.0)
        p0, n0 = _mucus_top_point(x0, th0)
        lift = rng.uniform(0.35, 1.55)
        drift = rng.uniform(-2.2, 2.4)
        dth = rng.uniform(-7.0, 7.0)
        ctrl = [p0 + n0 * 0.01]
        for j in range(1, 5):
            t = j / 4.0
            pp, nn = _mucus_top_point(x0 + drift * t, th0 + dth * t)
            ctrl.append(pp + nn * (0.01 + lift * math.sin(math.pi * t * 0.68)))
        rad = rng.uniform(0.026, 0.055)
        _add_mucus_tube(ctrl, [rad, rad * 0.9, rad * 0.62, rad * 0.36, 0.012], sides=6, samples=7, mat_idx=1)

    # mucus beads / droplets on the gel near the plaque meniscus
    bead_v, bead_f = _sphere_arrays(1.0, n_u=10, n_v=7)
    for k in range(10):
        a = rng.uniform(0.0, 2.0 * math.pi)
        rr = rng.uniform(4.2, 6.2)
        lx = rr * math.cos(a)
        ly = rr * math.sin(a) * 0.95
        th = PLAQUE_THETA + math.degrees(ly / 9.5)
        p, n = _mucus_top_point(PLAQUE_X + lx, th)
        rad = rng.uniform(0.035, 0.085)
        bv = p + (bead_v * rad) + n * (rad * 0.45)
        m_parts_v.append(bv.astype(np.float32))
        m_parts_f.append(bead_f + m_off)
        m_mids.append(np.zeros(len(bead_f), dtype=np.int32))
        m_off += len(bv)

    m_v_all = np.vstack(m_parts_v)
    m_f_all = np.vstack(m_parts_f).astype(np.int32)
    m_m_all = np.concatenate(m_mids).tolist()
    m_me = mesh_with_material_slots("Mucus_Blanket_Mesh", m_v_all, m_f_all, [mats["mucus"], mats["mucus_ridge"]], m_m_all, smooth=True)
    m_obj = new_obj("Airway_Mucus_Blanket", m_me, cols["airway_mucus"])
    C.add_to_zone(m_obj, "airway")
    m_obj["pf_role"] = "airway_mucus_environment"
    m_obj["pf_mucus_note"] = "uneven hydrated gel: 0.10-1.1 units (10-110 um) with ridges, plaque meniscus and viscoelastic strands"

    # 5. Localised P. aeruginosa biofilm focus on the mucus surface at theta ~ 204 deg, x ~ -2.5
    p_plaque, n_in = _mucus_top_point(PLAQUE_X, PLAQUE_THETA)

    # 5a. Plaque: smooth organic base film plus clustered rod-shaped cells.
    #     The base film is a polar grid that follows the curved mucus surface, so
    #     its outline is smooth (no stair-stepped boolean mask).
    n_theta, n_rho = 72, 12
    thetas = np.linspace(0.0, 2.0 * math.pi, n_theta, endpoint=False)
    pl_lobe = 0.96 + 0.14 * np.sin(3.0 * thetas + 0.7) + 0.09 * np.sin(5.0 * thetas - 0.3) + 0.05 * np.sin(2.0 * thetas + 1.1)
    pl_outer = PLAQUE_RADIUS * pl_lobe
    rho_levels = np.linspace(0.0, 1.0, n_rho + 1)[1:]

    def _plaque_top_height(lx, ly):
        rho = np.sqrt((lx / PLAQUE_RADIUS) ** 2 + (ly / (PLAQUE_RADIUS * 0.94)) ** 2)
        return _plaque_base_height(lx, ly) * (1.0 - 0.55 * np.clip((rho - 0.72) / 0.28, 0.0, 1.0))

    LX_top = (rho_levels[:, None] * pl_outer[None, :]) * np.cos(thetas)[None, :]
    LY_top = (rho_levels[:, None] * pl_outer[None, :]) * 0.94 * np.sin(thetas)[None, :]
    P_top = _plaque_world(LX_top, LY_top, _plaque_top_height(LX_top, LY_top))
    P_bot = _plaque_world(LX_top, LY_top, np.full_like(LX_top, -0.05))
    top_c = _plaque_world(np.array(0.0), np.array(0.0), float(_plaque_top_height(np.array(0.0), np.array(0.0))))
    bot_c = _plaque_world(np.array(0.0), np.array(0.0), -0.05)
    pl_v, pl_f, pl_m = _polar_volume_arrays(P_top, P_bot, top_center=top_c, bot_center=bot_c)

    # Rod-shaped cell prototype: unit-length capsule along local X, radius 1.
    rod_prof = capsule_profile(1.0, 1.0, n_hemi=6, n_cyl=3)
    rod_v = []
    n_rod_arc = 12
    for x, r in rod_prof:
        for t in np.linspace(0.0, 2.0 * math.pi, n_rod_arc, endpoint=False):
            rod_v.append((x, r * math.sin(t), r * math.cos(t)))
    rod_v = np.asarray(rod_v, dtype=np.float64)
    rod_f = []
    for i in range(len(rod_prof) - 1):
        for j in range(n_rod_arc):
            j2 = (j + 1) % n_rod_arc
            a, b = i * n_rod_arc + j, i * n_rod_arc + j2
            c, d = (i + 1) * n_rod_arc + j2, (i + 1) * n_rod_arc + j
            rod_f.append([a, c, b]); rod_f.append([a, d, c])
    rod_f = np.asarray(rod_f, dtype=np.int32)

    nod_v_parts = [pl_v]
    nod_f_parts = [pl_f]
    nod_m_parts = [pl_m]
    nod_off = len(pl_v)
    for bx, by in [(-0.38, 0.28), (0.36, 0.20), (-0.06, -0.40), (0.32, -0.34), (-0.52, -0.18), (0.06, 0.56), (0.58, -0.02)]:
        for k in range(34):
            nx_n = bx + float(rng.normal(0.0, 0.155))
            ny_n = by + float(rng.normal(0.0, 0.155))
            lx = nx_n * PLAQUE_RADIUS
            ly = ny_n * PLAQUE_RADIUS * 0.94
            if (lx / PLAQUE_RADIUS) ** 2 + (ly / (PLAQUE_RADIUS * 0.94)) ** 2 > 0.92:
                continue
            h0 = float(_plaque_base_height(np.array(lx), np.array(ly)))
            rod_len = float(rng.uniform(0.55, 1.25))
            rod_rad = float(rng.uniform(0.115, 0.195))
            p = np.asarray(_plaque_world(lx, ly, h0 + rod_rad * 0.55 + float(rng.uniform(0.0, 0.16))), dtype=np.float64)
            n = np.asarray(_inward_normal(PLAQUE_X + lx, math.radians(PLAQUE_THETA + math.degrees(ly / 9.5))), dtype=np.float64)
            t_x = np.array([1.0, 0.0, 0.0])
            t_x = t_x - n * np.dot(t_x, n)
            t_x /= np.linalg.norm(t_x)
            t_y = np.cross(n, t_x)
            yaw = float(rng.uniform(0.0, 2.0 * math.pi))
            tilt = float(rng.uniform(-0.28, 0.28))
            t_dir = math.cos(yaw) * t_x + math.sin(yaw) * t_y + tilt * n
            t_dir /= np.linalg.norm(t_dir)
            s_dir = np.cross(n, t_dir)
            s_dir /= np.linalg.norm(s_dir)
            R = np.stack([t_dir, s_dir, n], axis=1) @ np.diag([rod_len, rod_rad, rod_rad])
            v_w = (rod_v @ R.T + p).astype(np.float32)
            nod_v_parts.append(v_w)
            nod_f_parts.append(rod_f + nod_off)
            nod_m_parts.append(np.zeros(len(rod_f), dtype=np.int32))
            nod_off += len(v_w)
    nod_v = np.vstack(nod_v_parts)
    nod_f = np.vstack(nod_f_parts).astype(np.int32)
    nod_m = np.concatenate(nod_m_parts).tolist()
    pl_me = mesh_with_material_slots("Airway_Plaque_Mesh", nod_v, nod_f, [mats["biofilm_plaque"]], nod_m, smooth=True)
    pl_ob = new_obj("Airway_Biofilm_Colony_Mounds", pl_me, cols["airway_biofilm"])
    pl_ob["pf_inspect"] = None
    pl_ob["pf_role"] = "pseudomonas_biofilm_focus_in_airway_mucus"
    pl_ob["pf_plaque_radius_units"] = PLAQUE_RADIUS
    C.add_to_zone(pl_ob, "airway")

    # 5b. EPS gel sheath: smooth hydrated collar around the colony rim plus slime strands.
    #     Rendered as a polar annulus so its inner and outer boundaries are smooth curves.
    n_th_s, n_r_s = 72, 4
    th_s = np.linspace(0.0, 2.0 * math.pi, n_th_s, endpoint=False)
    s_lobe = 1.20 + 0.13 * np.sin(3.0 * th_s + 2.1) + 0.08 * np.sin(5.0 * th_s + 0.4)
    s_rho = np.linspace(0.92, 1.0, n_r_s)[:, None] * s_lobe[None, :]
    SX = (s_rho * PLAQUE_RADIUS) * np.cos(th_s)[None, :]
    SY = (s_rho * PLAQUE_RADIUS) * 0.94 * np.sin(th_s)[None, :]
    s_noise = np.sin(SX * 0.62 + 1.3) * np.cos(SY * 0.55 - 0.7) * 0.6 + np.sin(SX * 1.37 - SY * 1.11 + 2.2) * 0.4
    base_s = _plaque_base_height(SX, SY)
    s_top_h = base_s * 0.92 + 0.08 + 0.08 * (0.5 + 0.5 * s_noise) + 0.05 * np.clip(s_rho - 0.92, 0.0, 0.3)
    S_top = _plaque_world(SX, SY, s_top_h)
    S_bot = _plaque_world(SX, SY, s_top_h - (0.05 + 0.06 * np.clip(0.5 + 0.5 * s_noise, 0.0, 1.0)))
    sh_v, sh_f, sh_m = _polar_volume_arrays(S_top, S_bot)
    sh_parts_v = [sh_v]
    sh_parts_f = [sh_f]
    sh_mids = [sh_m]
    sh_off = len(sh_v)
    for k in range(22):
        a = float(rng.uniform(0.0, 2.0 * math.pi))
        rr = float(rng.uniform(0.30, 0.98)) * PLAQUE_RADIUS
        lx = rr * math.cos(a)
        ly = rr * math.sin(a) * 0.94
        h0 = float(_plaque_base_height(np.array(lx), np.array(ly)))
        p0 = np.asarray(_plaque_world(lx, ly, h0 * 0.9 + 0.08), dtype=np.float64)
        n0 = np.asarray(_inward_normal(PLAQUE_X + lx, math.radians(PLAQUE_THETA + math.degrees(ly / 9.5))), dtype=np.float64)
        L = float(rng.uniform(0.45, 1.55))
        ctrl = [
            p0,
            p0 + n0 * (L * 0.55) + np.array([0.12 * L, 0.0, 0.0]),
            p0 + n0 * L + np.array([0.38 * L, float(rng.uniform(-0.25, 0.25)), 0.0]),
        ]
        rad = float(rng.uniform(0.035, 0.085))
        tv, tf = tube_arrays(ctrl, [rad * 1.2, rad, rad * 0.35], sides=6, samples_per_seg=7)
        sh_parts_v.append(tv)
        sh_parts_f.append(tf + sh_off)
        sh_mids.append(np.zeros(len(tf), dtype=np.int32))
        sh_off += len(tv)
    # hydrated gel beads / droplets on the plaque rim and surface
    bead_v, bead_f = _sphere_arrays(1.0, n_u=10, n_v=7)
    for k in range(18):
        a = float(rng.uniform(0.0, 2.0 * math.pi))
        rr = float(rng.uniform(0.55, 1.18)) * PLAQUE_RADIUS
        lx = rr * math.cos(a)
        ly = rr * math.sin(a) * 0.94
        h0 = float(_plaque_base_height(np.array(lx), np.array(ly)))
        p = np.asarray(_plaque_world(lx, ly, h0 * 0.9 + float(rng.uniform(0.05, 0.22))), dtype=np.float64)
        rad = float(rng.uniform(0.045, 0.12))
        bv = (p + bead_v * rad).astype(np.float32)
        sh_parts_v.append(bv)
        sh_parts_f.append(bead_f + sh_off)
        sh_mids.append(np.zeros(len(bead_f), dtype=np.int32))
        sh_off += len(bv)
    sh_v_all = np.vstack(sh_parts_v)
    sh_f_all = np.vstack(sh_parts_f).astype(np.int32)
    sh_m_all = np.concatenate(sh_mids).tolist()
    halo = new_obj("Airway_Biofilm_EPS_Sheath", mesh_with_material_slots("Airway_Biofilm_EPS_Sheath_Mesh", sh_v_all, sh_f_all, [mats["airway_eps"], mats["matrix"]], sh_m_all, smooth=True), cols["airway_biofilm"])
    halo["pf_inspect"] = "matrix"
    halo["pf_role"] = "pseudomonas_biofilm_eps_sheath_hydrated_veil"
    C.add_to_zone(halo, "airway")

    # 5c. True-scale micro-rods (0.02 units = 2 um long x 0.0065 units = 0.65 um wide) over the plaque
    micro_proto_v = np.array([
        (-0.01, 0, 0), (-0.005, 0.00325, 0), (-0.005, 0, 0.00325), (-0.005, -0.00325, 0), (-0.005, 0, -0.00325),
        (0.005, 0.00325, 0), (0.005, 0, 0.00325), (0.005, -0.00325, 0), (0.005, 0, -0.00325), (0.01, 0, 0)
    ])
    micro_proto_f = np.array([
        [0, 2, 1], [0, 3, 2], [0, 4, 3], [0, 1, 4],
        [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 4, 8], [3, 8, 7], [4, 1, 5], [4, 5, 8],
        [5, 6, 9], [6, 7, 9], [7, 8, 9], [8, 5, 9]
    ], dtype=np.int32)
    micro_mats = []
    for k in range(1100):
        a = float(rng.uniform(0.0, 2.0 * math.pi))
        rr = 0.96 * math.sqrt(float(rng.uniform(0.0, 1.0)))
        lx = rr * PLAQUE_RADIUS * math.cos(a)
        ly = rr * PLAQUE_RADIUS * 0.94 * math.sin(a)
        h0 = float(_plaque_base_height(np.array(lx), np.array(ly)))
        pos = np.asarray(_plaque_world(lx, ly, h0 + float(rng.uniform(0.0, 0.10))), dtype=np.float64)
        n = np.asarray(_inward_normal(PLAQUE_X + lx, math.radians(PLAQUE_THETA + math.degrees(ly / 9.5))), dtype=np.float64)
        t_x = np.array([1.0, 0.0, 0.0])
        t_x = t_x - n * np.dot(t_x, n)
        if np.linalg.norm(t_x) < 1e-5:
            t_x = np.array([0.0, 1.0, 0.0])
        t_x /= np.linalg.norm(t_x)
        t_y = np.cross(n, t_x)
        yaw = float(rng.uniform(0.0, math.pi))
        Rb = _basis_cols(t_x * math.cos(yaw) + t_y * math.sin(yaw), n)
        micro_mats.append(mat4_from_pos_rot(pos, Rb, (1, 1, 1)))
    mic_obj = batch_replicas_mesh("Airway_Biofilm_TrueScale_Rods", micro_proto_v, micro_proto_f, micro_mats, cols["airway_biofilm"], mats["porin"], parent=bpy.data.objects["ZoneRoot_airway"])
    mic_obj["pf_role"] = "true_scale_2um_pseudomonas_rods_on_airway_plaque"
    mic_obj["pf_rod_dimensions"] = "0.02 x 0.0065 units = 2.0 um x 0.65 um at 1 unit = 0.1 mm"

    # 6. Nebulised micro-droplet carriers (2-8 um diameter) in the airway lumen, NOT giant phages
    drop_proto_v, drop_proto_f = _sphere_arrays(1.0, n_u=10, n_v=8)
    drop_mats = []
    for k in range(210):
        # droplet stream entering from upper-right cutaway opening and curving down toward the mucus plaque
        t = rng.uniform(0.0, 1.0)
        cx = 14.0 * (1 - t) + (-1.5) * t + rng.uniform(-2.0, 2.0) * 1.3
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

    # 7. Two soft neutrophil sentinels in the lumen (12 um diameter -> radius 0.06 units)
    for ni, (nx, ny, nz) in enumerate([(-12.5, 2.5, 2.5), (-14.0, -1.2, 4.2)]):
        nv, nf = _sphere_arrays(0.062, n_u=18, n_v=12)
        # lobulated nucleus bulges subtle on cell surface
        nv[:, 0] *= 1.0 + 0.12 * np.sin(nv[:, 1] * 90.0)
        nob = new_obj(f"Airway_Neutrophil_Sentinel_{ni}", mesh_from_arrays(f"Neutrophil_{ni}_Mesh", nv.astype(np.float32), nf, mats["neutrophil"]), cols["airway_aerosol"], parent=bpy.data.objects["ZoneRoot_airway"])
        nob.location = (nx, ny, nz)
        nob["pf_role"] = "human_neutrophil_immune_environment_not_phage_host"

    # 8. Viewport anchor for the airway biofilm callout
    anchor = bpy.data.objects.new("Anchor_Airway_Biofilm", None)
    anchor.location = tuple(p_plaque + n_in * 1.1)
    anchor.empty_display_size = 0.3
    anchor["pf_inspect"] = "matrix"
    anchor["pf_label_text"] = "P. aeruginosa mucus biofilm focus"
    cols["labels"].objects.link(anchor)
    anchor.parent = bpy.data.objects["ZoneRoot_airway"]

    return {
        "epithelium": ep,
        "mucus": m_obj,
        "plaque_center_local": [float(v) for v in p_plaque],
        "droplets": drops,
        "plaque_radius_units": PLAQUE_RADIUS,
        "cilia_bands": len(cilia_objs),
    }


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
