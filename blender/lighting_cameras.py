"""Lighting rigs, camera presets, physical scale bars and viewport labels for all zones."""
import math
import bpy
from mathutils import Vector

import config as C
from geometry_utils import new_obj, mesh_from_arrays
import numpy as np
from model_pathway import make_text_mesh

# Empirical power law calibrated from measured biofilm blockout: 90,000 W area light at ~99 units distance
# produced pixel mean 0.376 with AgX on this machine -> scale energy with (distance / 99)^2.


def _area_light(name, loc_local, target_local, base_power_at_99=90000.0, size=30.0, color=(1.0, 0.93, 0.84), zone_id="molecular"):
    ld = bpy.data.lights.new(name, type="AREA")
    ld.shape = "DISK"
    ld.size = size
    ld.color = color
    p = Vector(loc_local)
    t = Vector(target_local)
    dist = (p - t).length
    ld.energy = base_power_at_99 * ((dist / 99.0) ** 2)
    lo = bpy.data.objects.new(name, ld)
    lo.location = loc_local
    lo.rotation_euler = (t - p).to_track_quat("-Z", "Y").to_euler()
    lo.parent = bpy.data.objects[f"ZoneRoot_{zone_id}"]
    lo.visible_camera = False  # Cycles otherwise renders the area light itself edge-on as a bright streak
    bpy.data.collections[C.COLLS["lights_cams"]].objects.link(lo)
    # Link to collection while keeping parent relationship in scene
    return lo


def _point_light(name, loc_local, energy, radius, color, zone_id):
    ld = bpy.data.lights.new(name, type="POINT")
    ld.energy = energy
    ld.shadow_soft_size = radius
    ld.color = color
    lo = bpy.data.objects.new(name, ld)
    lo.location = loc_local
    lo.parent = bpy.data.objects[f"ZoneRoot_{zone_id}"]
    lo.visible_camera = False  # Cycles otherwise renders the light itself as a visible glow
    bpy.data.collections[C.COLLS["lights_cams"]].objects.link(lo)
    return lo


def build_lighting_and_cameras(mats, cols):
    lights_col = cols["lights_cams"]

    # Lighting for each zone (parented to zone roots so they sit in their zone's coordinates)
    # Zone A Airway: warm documentary key + cool soft skylight fill + internal lumen bounce on mucus/biofilm
    _area_light("Light_Airway_Key", (12.0, -26.0, 30.0), (-2.0, 0.0, -2.5), base_power_at_99=44000.0, size=20.0, color=(1.0, 0.93, 0.86), zone_id="airway")
    _area_light("Light_Airway_Fill", (-20.0, -10.0, 22.0), (-2.0, 0.0, -2.0), base_power_at_99=15000.0, size=26.0, color=(0.70, 0.84, 1.0), zone_id="airway")
    _area_light("Light_Airway_Rim", (-14.0, 22.0, 18.0), (-2.0, -2.0, -4.0), base_power_at_99=40000.0, size=16.0, color=(0.84, 0.93, 1.0), zone_id="airway")
    _area_light("Light_Airway_LumenBounce", (6.0, -8.0, 4.0), (-2.5, -4.0, -8.5), base_power_at_99=56000.0, size=9.0, color=(1.0, 0.80, 0.64), zone_id="airway")

    # Subtle airway lumen haze volume cube (density 0.0012 in 0.1mm units -> ~3% optical depth)
    bpy.ops.mesh.primitive_cube_add(size=40.0, location=(0, 0, 0))
    haze = bpy.context.active_object
    haze.name = "Airway_Lumen_Atmospheric_Haze"
    for c in list(haze.users_collection):
        c.objects.unlink(haze)
    lights_col.objects.link(haze)
    haze.parent = bpy.data.objects["ZoneRoot_airway"]
    vm = bpy.data.materials.new("M_Airway_Lumen_Haze")
    vnt = vm.node_tree
    b = vnt.nodes.get("Principled BSDF")
    if b is not None:
        vnt.nodes.remove(b)
    pv = vnt.nodes.new("ShaderNodeVolumePrincipled")
    pv.inputs["Density"].default_value = 0.0006
    pv.inputs["Anisotropy"].default_value = 0.25
    pv.inputs["Color"].default_value = (0.92, 0.86, 0.80, 1.0)
    vnt.links.new(pv.outputs["Volume"], vnt.nodes["Material Output"].inputs["Volume"])
    haze.data.materials.append(vm)
    haze.display_type = "WIRE"

    # Zone B Biofilm: soft wet documentary key, cool rim through translucent EPS
    # Cycle 2: quieter, warmer and larger key (no blown pearl highlights), lower fill/rim and a
    # much smaller internal glow so the darker olive rods and EPS channels separate.
    _area_light("Light_Biofilm_Key", (-55.0, -85.0, 115.0), (0, 0, 8), base_power_at_99=56000.0, size=85.0, color=(1.0, 0.86, 0.70), zone_id="biofilm")
    _area_light("Light_Biofilm_Fill", (95.0, -20.0, 75.0), (0, 0, 8), base_power_at_99=17000.0, size=90.0, color=(0.72, 0.86, 1.0), zone_id="biofilm")
    _area_light("Light_Biofilm_Rim", (-20.0, 105.0, 85.0), (0, 0, 10), base_power_at_99=36000.0, size=60.0, color=(0.78, 0.94, 1.0), zone_id="biofilm")
    _point_light("Light_Biofilm_InternalGlow", (0.0, 4.0, -4.0), 9000.0, radius=18.0, color=(1.0, 0.84, 0.60), zone_id="biofilm")

    # Zone C Molecular: biomedical macro studio around hero attachment region (-68, -4, 5) plus soft fill for companion areas
    foc = (-68.0, -4.0, 5.0)
    _area_light("Light_Molecular_Key", (foc[0] - 38.0, foc[1] - 56.0, foc[2] + 72.0), foc, base_power_at_99=82000.0, size=42.0, color=(0.96, 0.98, 1.0), zone_id="molecular")
    _area_light("Light_Molecular_Rim", (foc[0] - 42.0, foc[1] + 48.0, foc[2] + 44.0), foc, base_power_at_99=62000.0, size=30.0, color=(0.76, 0.91, 1.0), zone_id="molecular")
    _area_light("Light_Molecular_WarmBounce", (foc[0] + 28.0, foc[1] - 34.0, foc[2] - 24.0), foc, base_power_at_99=20000.0, size=36.0, color=(1.0, 0.82, 0.66), zone_id="molecular")
    # Hover/exploded soft top light: at dock_u=0 the virion floats around z~24, ~20 units above the studio focus.
    _area_light("Light_Molecular_HoverSoft", (-64.0, -48.0, 92.0), (-67.0, -3.0, 22.0), base_power_at_99=130000.0, size=50.0, color=(0.94, 0.97, 1.0), zone_id="molecular")
    # Additional fill lights for teaching bacterium at (165, 95, -32.5) and companion views so switching camera never goes dark.
    # Both sit above/behind Cam_teaching_lifecycle so the light object itself is outside the camera frustum
    # (Cycles can show large area lights edge-on as a bright streak at the frame edge). The distance-compensated
    # energy formula keeps the same illumination at the cell, and the light direction to the cell is unchanged.
    _area_light("Light_Teaching_Key", (165.0 + 10.0, 95.0 - 130.0, 185.0), (165.0, 95.0, -20.0), base_power_at_99=95000.0, size=75.0, color=(0.97, 0.98, 1.0), zone_id="molecular")
    _area_light("Light_Teaching_Rim", (165.0 - 135.0, 95.0 + 115.0, 150.0), (165.0, 95.0, -20.0), base_power_at_99=55000.0, size=60.0, color=(0.78, 0.92, 1.0), zone_id="molecular")

    # Dedicated soft museum lighting for the exploded LUZ19 stack around (-78, -4.5, 26).
    # Energy is driven by explode_luz19 (0 in normal poses, full in exploded view) so other views
    # and interactive poses are unaffected.
    ctrl_obj = bpy.data.objects.get("PF_Controller")
    exp_target = (-78.0, -4.5, 26.0)
    for lname, lpos, lpow, lsize, lcol in [
        ("Light_Exploded_Fill", (-38.0, -52.0, 52.0), 52000.0, 38.0, (0.96, 0.98, 1.0)),
        ("Light_Exploded_Rim", (-104.0, 32.0, 54.0), 45000.0, 30.0, (0.80, 0.93, 1.0)),
        ("Light_Exploded_LowFill", (-52.0, -36.0, -8.0), 24000.0, 26.0, (1.0, 0.86, 0.70)),
    ]:
        lo = _area_light(lname, lpos, exp_target, base_power_at_99=lpow, size=lsize, color=lcol, zone_id="molecular")
        if ctrl_obj is not None:
            ld = lo.data
            fc = ld.driver_add("energy")
            d = fc.driver
            d.type = "SCRIPTED"
            v = d.variables.new()
            v.name = "e"
            v.type = "SINGLE_PROP"
            v.targets[0].id = ctrl_obj
            v.targets[0].data_path = '["explode_luz19"]'
            full_e = float(ld.energy)
            d.expression = f"{full_e:.3f} * e"
            assert d.is_simple_expression

    # Zone D Pathway gallery lighting
    _area_light("Light_Pathway_Key", (-22.0, -38.0, 70.0), (0, 0, 0), base_power_at_99=90000.0, size=45.0, color=(1.0, 0.94, 0.86), zone_id="pathway")
    _area_light("Light_Pathway_Fill", (36.0, -30.0, 52.0), (0, 0, 0), base_power_at_99=38000.0, size=50.0, color=(0.84, 0.92, 1.0), zone_id="pathway")
    _area_light("Light_Pathway_BackRim", (0.0, 48.0, 40.0), (0, 0, 4), base_power_at_99=45000.0, size=35.0, color=(0.92, 0.96, 1.0), zone_id="pathway")

    # World default (render script updates per active zone)
    w = bpy.data.worlds.new("PF_World")
    scene = bpy.context.scene
    scene.world = w
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.016, 0.026, 0.036, 1.0)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0

    # Cameras from shared spec
    cameras_by_key = {}
    cameras_by_name = {}
    for cs in C.CAMERAS_SPEC:
        cd = bpy.data.cameras.new(f"Cam_{cs['key']}")
        cd.lens = cs["lensMm"]
        cd.sensor_fit = "VERTICAL"
        cd.sensor_height = 24.0
        cd.clip_start = 0.15 if cs["zone"] == "molecular" else 0.1
        cd.clip_end = 50000.0
        cd.dof.use_dof = True
        pos = Vector(cs["pos_bl"])
        tgt = Vector(cs["target_bl"])
        cd.dof.focus_distance = (tgt - pos).length
        cd.dof.aperture_fstop = cs.get("apertureFstop", 5.6)
        cd.dof.aperture_blades = 7
        co = bpy.data.objects.new(f"Cam_{cs['key']}", cd)
        lights_col.objects.link(co)
        co.parent = bpy.data.objects[f"ZoneRoot_{cs['zone']}"]
        co.location = cs["pos_bl"]
        co.rotation_euler = (tgt - pos).to_track_quat("-Z", "Y").to_euler()
        co["pf_key"] = cs["key"]
        co["pf_zone"] = cs["zone"]
        nm_per_unit = C.ZONES[cs["zone"]]["nmPerUnit"]
        co["pf_nm_per_unit"] = float(nm_per_unit) if nm_per_unit is not None else -1.0
        co["pf_description"] = cs["description"]
        cameras_by_key[cs["key"]] = co
        cameras_by_name[co.name] = co

        # Camera-parented physical 3D scale bar at focal plane (exact length in scene units)
        if nm_per_unit is not None:
            zone_cfg = C.ZONES[cs["zone"]]
            bar_nm = zone_cfg.get("scaleBarPhysicalNm")
            label_txt = zone_cfg.get("scaleBarLabel", "")
            if bar_nm:
                # Place the render-overlay scale bar at 80% of focal distance (scaled down by the same
                # 0.80 factor so its pixel length and position on screen are unchanged). Sitting in front
                # of the focal plane guarantees foreground ribosomes or cells never occlude the bar/label.
                depth_factor = 0.80
                bar_units = (bar_nm / float(nm_per_unit)) * depth_factor
                depth = cd.dof.focus_distance * depth_factor
                half_h = depth * (12.0 / cd.lens)
                half_w = half_h * (16.0 / 9.0)
                # position at lower-left focal plane in camera local coords (camera local x right, y up, z back)
                bx = -0.78 * half_w
                by = -0.74 * half_h
                bz = -depth
                # two thin bar segments + tick marks in camera-local frame
                bar_thick = half_h * 0.008
                # horizontal bar along X
                v_bar = np.array([
                    [0, -bar_thick / 2, 0], [bar_units, -bar_thick / 2, 0], [bar_units, bar_thick / 2, 0], [0, bar_thick / 2, 0],
                    [0, -bar_thick / 2, -bar_thick], [bar_units, -bar_thick / 2, -bar_thick], [bar_units, bar_thick / 2, -bar_thick], [0, bar_thick / 2, -bar_thick],
                ], dtype=np.float32)
                f_bar = np.array([[0, 1, 2], [0, 2, 3], [4, 6, 5], [4, 7, 6], [0, 4, 5], [0, 5, 1], [2, 6, 7], [2, 7, 3], [1, 5, 6], [1, 6, 2], [0, 3, 7], [0, 7, 4]], dtype=np.int32)
                bar_mesh = mesh_from_arrays(f"ScaleBarMesh_{cs['key']}", v_bar, f_bar, mat=mats["scale_bar"])
                bar_obj = new_obj(f"ScaleBar_Bar_{cs['key']}", bar_mesh, lights_col, loc=(bx, by, bz + bar_thick * 0.4), parent=co)
                bar_obj["pf_scale_bar"] = True
                bar_obj.visible_shadow = False
                # Constant dark-slate backing plate behind bar and label so the scale overlay stays
                # high-contrast over light cytoplasm cut faces as well as dark studio backgrounds.
                backing_mat = bpy.data.materials.get("M_ScaleBar_Backing")
                if backing_mat is None:
                    backing_mat = bpy.data.materials.new("M_ScaleBar_Backing")
                    bbsdf = backing_mat.node_tree.nodes.get("Principled BSDF")
                    bbsdf.inputs["Base Color"].default_value = (0.005, 0.009, 0.014, 1.0)
                    bbsdf.inputs["Roughness"].default_value = 0.9
                    bbsdf.inputs["Emission Color"].default_value = (0.007, 0.012, 0.018, 1.0)
                    bbsdf.inputs["Emission Strength"].default_value = 0.8
                pw = bar_units + half_h * 0.22
                ph = half_h * 0.21
                cxp = bx + bar_units * 0.5
                cyp = by + half_h * 0.05
                bzp = bz - half_h * 0.004
                pv = np.array([
                    [cxp - pw / 2, cyp - ph / 2, 0], [cxp + pw / 2, cyp - ph / 2, 0],
                    [cxp + pw / 2, cyp + ph / 2, 0], [cxp - pw / 2, cyp + ph / 2, 0],
                ], dtype=np.float32)
                pf = np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int32)
                plate = new_obj(f"ScaleBar_Backing_{cs['key']}", mesh_from_arrays(f"ScaleBarBacking_{cs['key']}", pv, pf, mat=backing_mat), lights_col, loc=(0, 0, bzp), parent=co)
                plate["pf_scale_bar"] = True
                plate.visible_shadow = False
                # tick ends
                for t_end in (0.0, bar_units):
                    tv = np.array([
                        [t_end, -bar_thick * 2.4, 0], [t_end + bar_thick, -bar_thick * 2.4, 0], [t_end + bar_thick, bar_thick * 2.4, 0], [t_end, bar_thick * 2.4, 0]
                    ], dtype=np.float32)
                    tf = np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int32)
                    tobj = new_obj(f"ScaleBar_Tick_{cs['key']}_{int(t_end*1000)}", mesh_from_arrays("tick", tv, tf, mats["scale_bar"]), lights_col, loc=(bx, by, bz + bar_thick * 0.5), parent=co)
                    tobj["pf_scale_bar"] = True
                    tobj.visible_shadow = False
                # text label above bar facing camera (-Z normal of text default faces +Z, so rotate 0: text local XY lies in XY plane with normal +Z pointing toward camera at z=0 -> camera looks down -Z so surface normal +Z faces camera!)
                txt_size = half_h * 0.045
                tobj_t = make_text_mesh(f"ScaleBar_Label_{cs['key']}", label_txt, txt_size, mats["scale_bar"], lights_col, loc=(bx + bar_units * 0.5, by + txt_size * 1.45, bz + bar_thick * 0.6), rot=(0, 0, 0), parent=co)
                tobj_t["pf_scale_bar"] = True
                tobj_t.visible_shadow = False

    scene.camera = cameras_by_key["airway_overview"]

    # Viewport-only clean 3D labels (hide_render True so Cycles renders stay pure)
    label_specs = [
        ("Lbl_Airway_Epithelium", "Ciliated bronchial epithelium (human tissue)", (-8, 5, 6), "airway", None),
        ("Lbl_Airway_Mucus", "Mucus layer", (4, 1, -7), "airway", None),
        ("Lbl_Airway_Biofilm", "P. aeruginosa biofilm focus", (-2.5, -4.0, -7.5), "airway", "matrix"),
        ("Lbl_Airway_Droplets", "Nebulised carrier microdroplets (2-8 um)", (8, -1, 6), "airway", None),
        ("Lbl_LUZ19_Capsid", "LUZ19 capsid (gp32) - structural model", (-70, -4, 12), "molecular", "capsid"),
        ("Lbl_LUZ19_Portal", "Portal gp30 (dodecamer)", (-70, -4, 2.4), "molecular", "portal"),
        ("Lbl_LUZ19_Fibres", "Six flexible fibres (no contractile sheath)", (-60, -9, 2), "molecular", "fibres"),
        ("Lbl_Pili", "Type IV pili (host receptor)", (-80, -7, 14), "molecular", "pili"),
        ("Lbl_OM", "Outer membrane (LPS)", (-64, -9, 0), "molecular", "outer_membrane"),
        ("Lbl_PG", "Peptidoglycan layer", (-65, -5, -2.2), "molecular", "peptidoglycan"),
        ("Lbl_IM", "Inner membrane", (-63, -7, -2.8), "molecular", "inner_membrane"),
    ]
    for lname, text, pos, zone, inspect_id in label_specs:
        tobj = make_text_mesh(lname, text, 0.7 if zone == "molecular" else 0.85, mats["ink"], lights_col, loc=pos, rot=(0, 0, 0), parent=bpy.data.objects[f"ZoneRoot_{zone}"])
        tobj.hide_render = True
        tobj["pf_viewport_label"] = True
        if inspect_id:
            tobj["pf_inspect"] = inspect_id

    return cameras_by_key
