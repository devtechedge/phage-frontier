"""Creates PF_Controller, staged simple-expression driver DAG, and baked timeline action."""
import math
import bpy

import config as C

PROP_SPECS = {
    "dock_u": (0.0, 1.0, "LUZ19 attachment progress (0 = search, 1 = genome delivery)"),
    "lytic_u": (0.0, 1.0, "Generic lytic-cycle teaching progress (conceptual, not to time scale)"),
    "compatible": (0, 1, "Compatible isolate (1) vs non-compatible isolate (0)"),
    "resistance": (0, 1, "Illustrative receptor-reduction scenario toggle"),
    "biofilm_density": (0.0, 1.0, "Conceptual biofilm matrix density / accessibility barrier"),
    "explode_luz19": (0.0, 1.0, "Exploded view separation of LUZ19 sub-assemblies"),
    "cutaway_luz19": (0, 1, "Capsid cutaway section toggle (1 = section wedge hidden)"),
    "envelope_cutaway": (0, 1, "Bacterial envelope cross-section wedge toggle (1 = wedge removed)"),
    "show_labels": (0, 1, "Viewport labels visibility"),
    "comparison_mode": (0, 1, "Single phage concept (0) vs cocktail concept (1), illustrative"),
    "lytic_mode": (0, 1, "Show separate generic lytic-cycle teaching cell (conceptual timeline)"),
    "quality_tier": (0, 2, "Quality tier selector (0 Draft, 1 Standard, 2 Hero)"),
}


def create_controller_and_stages(cols):
    ctrl_col = cols["controller"]
    ctrl = bpy.data.objects.new("PF_Controller", None)
    ctrl.empty_display_type = "SPHERE"
    ctrl.empty_display_size = 2.0
    ctrl.location = (-40, -40, 30)
    ctrl_col.objects.link(ctrl)

    defaults = {
        "dock_u": 0.0, "lytic_u": 0.0, "compatible": 1, "resistance": 0,
        "biofilm_density": 0.35, "explode_luz19": 0.0, "cutaway_luz19": 1,
        "envelope_cutaway": 1, "show_labels": 1, "comparison_mode": 0, "lytic_mode": 0, "quality_tier": 1,
    }
    for prop, (lo, hi, desc) in PROP_SPECS.items():
        val = defaults[prop]
        ctrl[prop] = val
        kw = {"description": desc}
        if isinstance(val, int):
            kw["min"] = int(lo); kw["max"] = int(hi); kw["soft_min"] = int(lo); kw["soft_max"] = int(hi)
        else:
            kw["min"] = float(lo); kw["max"] = float(hi); kw["soft_min"] = float(lo); kw["soft_max"] = float(hi)
        ctrl.id_properties_ui(prop).update(**kw)

    stages = []
    prev_ctrl = ctrl
    for idx in range(1, 6):
        st = bpy.data.objects.new(f"PF_S{idx}", None)
        st.empty_display_type = "PLAIN_AXES"
        st.empty_display_size = 0.5
        st.location = (-40, -40, 30 + idx * 0.1)
        st.hide_render = True
        ctrl_col.objects.link(st)
        stages.append(st)

    def drv_on(target_obj, prop, expr, vars_spec):
        """vars_spec: list of (name, source_obj, prop_name). Asserts simple expression and length < 250."""
        assert len(expr) < 250, f"Driver expression too long ({len(expr)}): {expr}"
        target_obj[prop] = 0.0
        fc = target_obj.driver_add(f'["{prop}"]')
        d = fc.driver
        d.type = "SCRIPTED"
        for vn, sobj, sp in vars_spec:
            v = d.variables.new()
            v.name = vn
            v.type = "SINGLE_PROP"
            v.targets[0].id = sobj
            v.targets[0].data_path = f'["{sp}"]'
        d.expression = expr
        assert d.is_simple_expression, f"Driver is not simple-expression: {expr}"
        return fc

    def ss(a, b, v):
        den = f"{(b - a):.6f}"
        base = f"min(1.0,max(0.0,({v}-{a:.6f})/{den}))"
        return f"{base}*{base}*(3-2*{base})"

    s1, s2, s3, s4, s5 = stages
    # S1 reads only ctrl: x_ads numerator, lylic stage smoothsteps
    expr_rf = "(0.015 if c < 0.5 else (0.18 if r > 0.5 else 1.0))"
    drv_on(s1, "x", f"14.0*{expr_rf}*max(0.15,1.0-0.7*d)*u", [("c", ctrl, "compatible"), ("r", ctrl, "resistance"), ("d", ctrl, "biofilm_density"), ("u", ctrl, "dock_u")])
    drv_on(s1, "ly_ads", ss(0.0, 0.20, "l"), [("l", ctrl, "lytic_u")])
    drv_on(s1, "ly_entry", ss(0.18, 0.38, "l"), [("l", ctrl, "lytic_u")])
    drv_on(s1, "ly_synth", ss(0.36, 0.64, "l"), [("l", ctrl, "lytic_u")])
    drv_on(s1, "ly_asm", ss(0.62, 0.85, "l"), [("l", ctrl, "lytic_u")])
    drv_on(s1, "ly_lysis", ss(0.84, 1.0, "l"), [("l", ctrl, "lytic_u")])

    # S2 reads S1 (x) and ctrl (u) -> contact level and initial approach gates
    drv_on(s2, "cl", "x/(1.0+x)", [("x", s1, "x")])
    # gp and gd computed on S3 so S2 has room for smoothsteps of u
    drv_on(s2, "s28", ss(0.05, 0.28, "u"), [("u", ctrl, "dock_u")])
    drv_on(s2, "s52", ss(0.26, 0.52, "u"), [("u", ctrl, "dock_u")])
    drv_on(s2, "s52b", ss(0.28, 0.52, "u"), [("u", ctrl, "dock_u")])
    drv_on(s2, "sch_u", ss(0.52, 0.74, "u"), [("u", ctrl, "dock_u")])
    drv_on(s2, "sg_u", ss(0.74, 1.0, "u"), [("u", ctrl, "dock_u")])
    drv_on(s2, "sd_u", ss(0.55, 1.0, "u"), [("u", ctrl, "dock_u")])
    drv_on(s2, "ly_rel", ss(0.84, 1.0, "l"), [("l", ctrl, "lytic_u")])

    # S3 reads S2 (cl, etc.)
    drv_on(s3, "gp", ss(0.12, 0.38, "cl"), [("cl", s2, "cl")])
    drv_on(s3, "gd", ss(0.72, 0.90, "cl"), [("cl", s2, "cl")])
    # copy helpers from S2 into S3 (different objects -> acyclic)
    for nm in ["s28", "s52", "s52b", "sch_u", "sg_u", "sd_u"]:
        drv_on(s3, nm, nm, [(nm, s2, nm)])

    # S4 reads S3 (gp, gd, s* helpers) -> combined phase scalars
    drv_on(s4, "sb", "gp*b", [("gp", s3, "gp"), ("b", s3, "s28")])
    drv_on(s4, "sd", "gd*b", [("gd", s3, "gd"), ("b", s3, "s52")])
    drv_on(s4, "stp", "gp*(1.0-gd)*b*0.3", [("gp", s3, "gp"), ("gd", s3, "gd"), ("b", s3, "s52b")])
    drv_on(s4, "sc", "gd*b", [("gd", s3, "gd"), ("b", s3, "sch_u")])
    drv_on(s4, "sg", "gd*b", [("gd", s3, "gd"), ("b", s3, "sg_u")])
    drv_on(s4, "da", "(1.0-gp)*b", [("gp", s3, "gp"), ("b", s3, "sd_u")])
    drv_on(s4, "gp_out", "gp", [("gp", s3, "gp")])
    drv_on(s4, "gd_out", "gd", [("gd", s3, "gd")])

    # S5 reads S4 -> approach and wobble amplitude
    drv_on(s5, "sa", "max(sd, stp)", [("sd", s4, "sd"), ("stp", s4, "stp")])
    drv_on(s5, "sb_out", "sb", [("sb", s4, "sb")])
    drv_on(s5, "sc_out", "sc", [("sc", s4, "sc")])
    drv_on(s5, "sg_out", "sg", [("sg", s4, "sg")])
    drv_on(s5, "da_out", "da", [("da", s4, "da")])
    drv_on(s5, "gd_out", "gd_out", [("gd_out", s4, "gd_out")])

    # PF_Derived final facade read by scene objects (reads S5 and ctrl only -> strictly downstream)
    derived = bpy.data.objects.new("PF_Derived", None)
    derived.empty_display_type = "PLAIN_AXES"
    derived.empty_display_size = 0.5
    derived.location = (-40, -40, 31)
    derived.hide_render = True
    ctrl_col.objects.link(derived)

    kc = C.LUZ19_SPEC and None
    # Load constants from kinematics_constants.json via docking_kinematics module
    import docking_kinematics as dk
    K = dk.KINEMATICS_CONSTANTS
    px_h, py_h, pz_h = K["pOriginHover"]
    px_d, py_d, pz_d = K["pOriginDock"]
    # wobble terms from Python dk:
    w_amp = "(1.0-sa)*0.65"
    c_wob_x = f"({px_h:.10f}+{w_amp}*sin(u*{math.pi*5.2:.10f})+({px_d - px_h:.10f})*sa+26.0*da)"
    c_wob_y = f"({py_h:.10f}+{w_amp}*cos(u*{math.pi*4.1:.10f})+({py_d - py_h:.10f})*sa-30.0*da)"
    c_wob_z = f"({pz_h:.10f}+0.4*{w_amp}*sin(u*{math.pi*6.3:.10f})+({pz_d - pz_h:.10f})*sa+34.0*da)"
    drv_on(derived, "px", c_wob_x, [("sa", s5, "sa"), ("da", s5, "da_out"), ("u", ctrl, "dock_u")])
    drv_on(derived, "py", c_wob_y, [("sa", s5, "sa"), ("da", s5, "da_out"), ("u", ctrl, "dock_u")])
    drv_on(derived, "pz", c_wob_z, [("sa", s5, "sa"), ("da", s5, "da_out"), ("u", ctrl, "dock_u")])
    assert len(c_wob_x) < 250, f"px expr too long: {len(c_wob_x)}"

    rx0, ry0, rz0 = K["rotStartEuler"]
    rx1, ry1, rz1 = K["rotDockEuler"]
    drv_on(derived, "rx", f"({rx0:.10f})+({rx1-rx0:.10f})*sa+0.10*sin(31*u)*(1-sa)", [("sa", s5, "sa"), ("u", ctrl, "dock_u")])
    drv_on(derived, "ry", f"({ry0:.10f})+({ry1-ry0:.10f})*sa+0.12*cos(24*u)*(1-sa)", [("sa", s5, "sa"), ("u", ctrl, "dock_u")])
    drv_on(derived, "rz", f"({rz0:.10f})+({rz1-rz0:.10f})*sa+0.25*sin(14*u)*(1-sa)", [("sa", s5, "sa"), ("u", ctrl, "dock_u")])

    # Passthrough derived signals used by model drivers
    for dest_name, src_obj, src_prop in [
        ("s_bind", s5, "sb_out"), ("s_channel", s5, "sc_out"), ("s_genome", s5, "sg_out"),
        ("drift_away", s5, "da_out"), ("g_dock", s5, "gd_out"),
        ("lytic_ads", s1, "ly_ads"), ("lytic_entry", s1, "ly_entry"), ("lytic_synth", s1, "ly_synth"),
        ("lytic_assembly_scale", s1, "ly_asm"), ("lytic_lysis", s1, "ly_lysis"), ("lytic_release_pos", s2, "ly_rel"),
    ]:
        drv_on(derived, dest_name, "v", [("v", src_obj, src_prop)])

    # Keyframe timeline F-curves for dock_u and lytic_u on PF_Controller for native Spacebar playback
    dock_keys = [(1, 0.0), (26, 0.14), (52, 0.28), (96, 0.48), (144, 0.70), (192, 0.86), (232, 1.0), (288, 1.0)]
    for f, v in dock_keys:
        ctrl["dock_u"] = float(v)
        ctrl.keyframe_insert(data_path='["dock_u"]', frame=f)
    lytic_keys = [(1, 0.0), (56, 0.20), (104, 0.38), (164, 0.64), (214, 0.85), (252, 1.0), (288, 1.0)]
    for f, v in lytic_keys:
        ctrl["lytic_u"] = float(v)
        ctrl.keyframe_insert(data_path='["lytic_u"]', frame=f)
    # Reset default values after keyframing and set frame 1
    scene = bpy.context.scene
    scene.frame_start = C.FRAME_START
    scene.frame_end = C.FRAME_END
    scene.render.fps = C.FPS
    scene.frame_set(1)
    bpy.context.view_layer.update()

    return ctrl, derived


def create_timeline_markers(scene, cameras_by_key):
    for m in list(scene.timeline_markers):
        scene.timeline_markers.remove(m)
    schedule = [
        (1, "Airway context", "airway_overview"),
        (49, "Biofilm neighbourhood", "biofilm_surface"),
        (97, "LUZ19 portrait", "phage_portrait"),
        (129, "Fibre and pili docking", "receptor_docking"),
        (177, "Envelope channel and genome", "envelope_cross_section"),
        (241, "Therapeutic pathway", "therapeutic_pathway"),
    ]
    for f, label, key in schedule:
        m = scene.timeline_markers.new(label, frame=f)
        if key in cameras_by_key:
            m.camera = cameras_by_key[key]
    scene.frame_set(1)
