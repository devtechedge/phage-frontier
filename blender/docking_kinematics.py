"""Deterministic LUZ19 attachment kinematics shared across Blender drivers, Python and TypeScript.

Pure stdlib math only. Uses rational Langmuir-style adsorption saturation and linear XYZ Euler interpolation
so every expression can be evaluated natively by Blender's simple driver evaluator without Python auto-run.
"""
import json
import math
import pathlib


def clamp01(x: float) -> float:
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)


def smoothstep(a: float, b: float, x: float) -> float:
    t = clamp01((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def v_add(a, b):
    return [a[0] + b[0], a[1] + b[1], a[2] + b[2]]


def v_sub(a, b):
    return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]


def v_scale(a, s):
    return [a[0] * s, a[1] * s, a[2] * s]


def v_dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def v_cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def v_norm(a):
    n = math.sqrt(v_dot(a, a)) or 1.0
    return [a[0] / n, a[1] / n, a[2] / n]


def quat_between(v_from, v_to):
    a = v_norm(v_from)
    b = v_norm(v_to)
    d = max(-1.0, min(1.0, v_dot(a, b)))
    if d > 0.999999:
        return [0.0, 0.0, 0.0, 1.0]
    if d < -0.999999:
        axis = v_cross([1.0, 0.0, 0.0], a)
        if math.sqrt(v_dot(axis, axis)) < 1e-6:
            axis = v_cross([0.0, 1.0, 0.0], a)
        an = v_norm(axis)
        return [an[0], an[1], an[2], 0.0]
    c = v_cross(a, b)
    q = [c[0], c[1], c[2], 1.0 + d]
    n = math.sqrt(sum(x * x for x in q))
    return [x / n for x in q]


def quat_to_mat3(q):
    x, y, z, w = q
    return [
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ]


def mat3_to_euler_xyz(M):
    # Blender XYZ Euler applies Rx then Ry then Rz (R = Rz @ Ry @ Rx)
    sy = -M[2][0]
    sy = max(-1.0, min(1.0, sy))
    y = math.asin(sy)
    cy = math.cos(y)
    if abs(cy) > 1e-6:
        x = math.atan2(M[2][1], M[2][2])
        z = math.atan2(M[1][0], M[0][0])
    else:
        x = math.atan2(-M[1][2], M[1][1])
        z = 0.0
    return [x, y, z]


BACTERIUM_CENTER_Z = -32.5
BACTERIUM_RADIUS = 32.5
DOCK_CONTACT = [-70.0, -4.0, -0.248]
NOZZLE_TIP_LOCAL_Z_UNITS = 4.9484  # 49.484 nm / 10 nm per unit


def surface_point_and_normal(x: float, y: float):
    cyl_half = 110.0 - BACTERIUM_RADIUS
    ax = abs(x)
    if ax <= cyl_half:
        dz = math.sqrt(max(1.0, BACTERIUM_RADIUS * BACTERIUM_RADIUS - y * y))
        p = [x, y, BACTERIUM_CENTER_Z + dz]
        n = v_norm([0.0, y, dz])
    else:
        dx = ax - cyl_half
        rr = math.sqrt(max(1.0, BACTERIUM_RADIUS * BACTERIUM_RADIUS - y * y - dx * dx))
        sx = 1.0 if x >= 0 else -1.0
        p = [x, y, BACTERIUM_CENTER_Z + rr]
        n = v_norm([sx * dx, y, rr])
    return p, n


_N_SURF = surface_point_and_normal(DOCK_CONTACT[0], DOCK_CONTACT[1])[1]
_D_TAIL_DOCK = v_scale(_N_SURF, -1.0)
_P_ORIGIN_DOCK = v_sub(DOCK_CONTACT, v_scale(_D_TAIL_DOCK, NOZZLE_TIP_LOCAL_Z_UNITS))
_P_ORIGIN_HOVER = v_add(DOCK_CONTACT, [5.5, -5.5, 24.5])
_D_TAIL_HOVER = v_norm([-0.22, 0.06, -0.97])
_ROT_START = mat3_to_euler_xyz(quat_to_mat3(quat_between([0.0, 0.0, 1.0], _D_TAIL_HOVER)))
_ROT_DOCK = mat3_to_euler_xyz(quat_to_mat3(quat_between([0.0, 0.0, 1.0], _D_TAIL_DOCK)))

KINEMATICS_CONSTANTS = {
    "bacteriumCenterZ": BACTERIUM_CENTER_Z,
    "bacteriumRadius": BACTERIUM_RADIUS,
    "dockContact": DOCK_CONTACT,
    "surfaceNormal": _N_SURF,
    "dTailDock": _D_TAIL_DOCK,
    "nozzleTipLocalZUnits": NOZZLE_TIP_LOCAL_Z_UNITS,
    "pOriginDock": _P_ORIGIN_DOCK,
    "pOriginHover": _P_ORIGIN_HOVER,
    "dTailHover": _D_TAIL_HOVER,
    "rotStartEuler": _ROT_START,
    "rotDockEuler": _ROT_DOCK,
    "langmuirK": 14.0,
    "nonCompatibleReceptorFactor": 0.015,
    "resistanceReceptorFactor": 0.18,
    "defaultBiofilmDensity": 0.35,
}


def compute_docking_state(u: float, compatible: bool = True, biofilm_density: float = 0.35, resistance: bool = False) -> dict:
    u = clamp01(u)
    d = clamp01(biofilm_density)
    r_factor = (1.0 if compatible else 0.015) * (0.18 if resistance else 1.0)
    accessibility = max(0.15, 1.0 - 0.70 * d)
    x_ads = 14.0 * r_factor * accessibility * u
    contact_level = x_ads / (1.0 + x_ads)

    g_pilus = smoothstep(0.12, 0.38, contact_level)
    g_dock = smoothstep(0.72, 0.90, contact_level)

    s_search = smoothstep(0.0, 0.22, u)
    s_bind = g_pilus * smoothstep(0.05, 0.28, u)
    s_tether_partial = g_pilus * (1.0 - g_dock) * smoothstep(0.28, 0.52, u) * 0.30
    s_dock = g_dock * smoothstep(0.26, 0.52, u)
    s_approach = max(s_dock, s_tether_partial)
    s_channel = smoothstep(0.52, 0.74, u) * g_dock
    s_genome = smoothstep(0.74, 1.0, u) * g_dock
    drift_away = (1.0 - g_pilus) * smoothstep(0.55, 1.0, u)

    wob_amp = (1.0 - s_approach) * 0.65
    wobble = [
        wob_amp * math.sin(u * math.pi * 5.2),
        wob_amp * math.cos(u * math.pi * 4.1),
        0.4 * wob_amp * math.sin(u * math.pi * 6.3),
    ]
    p_search = v_add(_P_ORIGIN_HOVER, wobble)
    p_origin = [lerp(p_search[i], _P_ORIGIN_DOCK[i], s_approach) for i in range(3)]
    p_origin = v_add(p_origin, v_scale([26.0, -30.0, 34.0], drift_away))

    rot_euler = []
    for i in range(3):
        base = _ROT_START[i] + (_ROT_DOCK[i] - _ROT_START[i]) * s_approach
        if i == 0:
            base += 0.10 * math.sin(31.0 * u) * (1.0 - s_approach)
        elif i == 1:
            base += 0.12 * math.cos(24.0 * u) * (1.0 - s_approach)
        else:
            base += 0.25 * math.sin(14.0 * u) * (1.0 - s_approach)
        rot_euler.append(base)

    # local Z axis direction after XYZ Euler rotation (Rz @ Ry @ Rx applied to (0,0,1))
    cx, sx = math.cos(rot_euler[0]), math.sin(rot_euler[0])
    cy, sy = math.cos(rot_euler[1]), math.sin(rot_euler[1])
    cz, sz = math.cos(rot_euler[2]), math.sin(rot_euler[2])
    # Third column of Rz*Ry*Rx:
    d_tail_actual = [cz * sy * cx + sz * sx, sz * sy * cx - cz * sx, cy * cx]

    if not compatible and g_dock < 0.05:
        phase = "non_compatible_no_adsorption"
        stage_label = "Non-compatible isolate: no productive adsorption"
    elif resistance and g_dock < 0.05:
        phase = "resistance_docking_blocked"
        stage_label = "Receptor reduction: tethered, polar docking blocked"
    elif u < 0.26:
        phase = "fibre_search_and_pilus_binding"
        stage_label = "Fibre search and type IV pilus binding"
    elif u < 0.52:
        phase = "polar_surface_docking"
        stage_label = "Docking near polar pilus-polymerisation site"
    elif u < 0.74:
        phase = "core_channel_formation"
        stage_label = "Ejected core forms envelope channel"
    else:
        phase = "genome_delivery"
        stage_label = "Genome delivery through core channel"

    stage_idx = 0
    if u >= 0.14:
        stage_idx = 1
    if u >= 0.28:
        stage_idx = 2
    if u >= 0.52:
        stage_idx = 3
    if u >= 0.74:
        stage_idx = 4

    return {
        "u": u,
        "compatible": bool(compatible),
        "resistance": bool(resistance),
        "biofilmDensity": d,
        "contactLevel": contact_level,
        "gPilus": g_pilus,
        "gDock": g_dock,
        "sSearch": s_search,
        "sBind": s_bind,
        "sDock": s_dock,
        "sTetherPartial": s_tether_partial,
        "sApproach": s_approach,
        "sChannel": s_channel,
        "sGenome": s_genome,
        "driftAway": drift_away,
        "originLocal": p_origin,
        "rotEulerLocal": rot_euler,
        "tailDirLocal": d_tail_actual,
        "stageIndex": stage_idx,
        "phase": phase,
        "stageLabel": stage_label,
        "productiveDocking": bool(g_dock > 0.95 and s_dock > 0.98),
    }


def fibre_control_points_local(idx: int, state: dict) -> list:
    """Four guide points for fibre `idx` in virion-local units (1 unit = 10 nm).

    +Z points from the capsid centre through the tail toward the host surface.
    The fibres emerge at the adaptor/tail collar (z ~ 3.35) and reach outward
    and toward the host (increasing z), so when the virion docks the distal
    binding domains meet type IV pili on the outer membrane instead of arching
    back over the capsid.
    """
    ang = idx * (math.pi / 3.0) + 0.26
    ca, sa = math.cos(ang), math.sin(ang)
    base = [1.05 * ca, 1.05 * sa, 3.35]
    flex_phase = 0.25 * math.sin(state["u"] * math.pi * 6.0 + idx * 1.7)
    s_bind = state["sBind"]
    r_search_tip = 5.6
    z_search_tip = 4.8 + flex_phase * 0.6
    r_bound_tip = 8.4
    z_bound_tip = 5.2 + flex_phase * 0.4
    r_tip = lerp(r_search_tip, r_bound_tip, s_bind) * (1.0 - 0.25 * state["driftAway"])
    z_tip = lerp(z_search_tip, z_bound_tip, s_bind)

    mid1 = [1.95 * ca, 1.95 * sa, 3.60 + 0.20 * math.sin(flex_phase * 3)]
    mid2 = [(r_tip * 0.72) * ca, (r_tip * 0.72) * sa, z_tip - lerp(1.10, 0.90, s_bind)]
    tip = [r_tip * ca, r_tip * sa, z_tip]
    return [base, mid1, mid2, tip]


def fibre_tip_world(idx: int, state: dict) -> list:
    """Tip of fibre `idx` in Blender zone-local coordinates for a docking state."""
    tip = fibre_control_points_local(idx, state)[3]
    rx, ry, rz = state["rotEulerLocal"]
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    x, y, z = tip
    # R = Rz @ Ry @ Rx
    y1 = y * cx - z * sx
    z1 = y * sx + z * cx
    x2 = x * cy + z1 * sy
    z2 = -x * sy + z1 * cy
    x3 = x2 * cz - y1 * sz
    y3 = x2 * sz + y1 * cz
    o = state["originLocal"]
    return [o[0] + x3, o[1] + y3, o[2] + z2]


def core_eject_offset_local(z_pre_nm: float) -> float:
    """Axial offset in virion local units (10 nm) for a core subunit whose pre-injection center z is z_pre_nm."""
    z_pre_units = z_pre_nm / 10.0
    rank = clamp01((z_pre_units - 0.5) / 1.7)
    z_target_units = 4.35 + rank * 4.25  # local z from 4.35 (nozzle exit) to 8.60 (inner membrane/cytoplasm interface)
    return z_target_units - z_pre_units


if __name__ == "__main__":
    root = pathlib.Path(__file__).resolve().parents[1]
    with open(root / "blender" / "data" / "kinematics_constants.json", "w", encoding="utf-8") as f:
        json.dump(KINEMATICS_CONSTANTS, f, indent=2)
    samples = []
    for compat in [True, False]:
        for res in [False, True]:
            for dens in [0.35, 0.95]:
                for u in [0.0, 0.1, 0.25, 0.5, 0.65, 0.8, 1.0]:
                    st = compute_docking_state(u, compatible=compat, biofilm_density=dens, resistance=res)
                    st["fibreTips"] = [fibre_control_points_local(i, st)[3] for i in range(6)]
                    samples.append({"input": {"u": u, "compatible": compat, "biofilmDensity": dens, "resistance": res}, "state": st})
    with open(root / "tests" / "docking_golden.json", "w", encoding="utf-8") as f:
        json.dump(samples, f, indent=2)
    print("Wrote kinematics_constants.json and", len(samples), "golden docking cases")
    for compat, res, label in [(True, False, "compatible"), (False, False, "non-compatible"), (True, True, "resistance")]:
        st = compute_docking_state(1.0, compatible=compat, biofilm_density=0.35, resistance=res)
        print(label, "contact=", round(st["contactLevel"], 4), "gPilus=", round(st["gPilus"], 3), "gDock=", round(st["gDock"], 3), "sApproach=", round(st["sApproach"], 3), "sGenome=", round(st["sGenome"], 3))
