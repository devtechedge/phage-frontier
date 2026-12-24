"""Zone D: therapeutic pathway museum board and conceptual isolate susceptibility field.

Schematic education display only: zero doses, device settings, culturing parameters or wet-lab protocols.
LUZ19 is explicitly labelled as structural model and separated from clinical study phages.
"""
import math
import json
import bpy

import config as C
from geometry_utils import new_obj, mesh_from_arrays, mesh_with_material_slots, make_tube
from model_airway import _sphere_arrays, _basis_cols
import numpy as np


def make_box_mesh(name, sx, sy, sz, bevel=0.12):
    bpy.ops.mesh.primitive_cube_add(size=1.0)
    tmp = bpy.context.active_object
    tmp.scale = (sx, sy, sz)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0:
        mod = tmp.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 3
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        mesh = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
        mesh.name = name
    else:
        mesh = tmp.data
        mesh.name = name
    bpy.data.objects.remove(tmp, do_unlink=True)
    return mesh


def make_text_mesh(name, body, size, mat, col, loc, rot=(math.pi / 2, 0, 0), align_x="CENTER", parent=None):
    cu = bpy.data.curves.new(name + "_FontCurve", type="FONT")
    cu.body = body
    cu.size = size
    cu.align_x = align_x
    cu.align_y = "CENTER"
    cu.extrude = size * 0.025
    cu.bevel_depth = size * 0.004
    cu.bevel_resolution = 1
    tmp = bpy.data.objects.new(name + "_FontObj", cu)
    bpy.context.scene.collection.objects.link(tmp)
    bpy.ops.object.select_all(action="DESELECT")
    tmp.select_set(True)
    bpy.context.view_layer.objects.active = tmp
    bpy.ops.object.convert(target="MESH")
    ob = bpy.context.view_layer.objects.active
    mesh = ob.data
    mesh.name = name + "_Mesh"
    mesh.materials.append(mat)
    bpy.data.objects.remove(ob, do_unlink=True)
    # remove orphan curve
    if cu.users == 0:
        bpy.data.curves.remove(cu)
    out = new_obj(name, mesh, col, loc=loc, parent=parent)
    out.rotation_euler = rot
    return out


def build_pathway(mats, cols):
    col = cols["pathway"]
    zone_root_name = "ZoneRoot_pathway"
    # Plinth basalt slab
    plinth = new_obj("Pathway_Basalt_Plinth", make_box_mesh("Pathway_Plinth_Mesh", 84.0, 50.0, 2.4, bevel=0.5), col, loc=(0, 0, -1.2), parent=bpy.data.objects[zone_root_name])
    plinth.data.materials.append(mats["plinth"])
    plinth["pf_role"] = "therapeutic_pathway_display_plinth"

    # Header plaque at back (rotated slightly toward viewer? Place vertical back board at y = +21 with text facing -Y camera)
    back_board = new_obj("Pathway_Header_Board", make_box_mesh("Pathway_BackBoard_Mesh", 80.0, 2.0, 12.0, bevel=0.3), col, loc=(0, 23.0, 7.0), parent=bpy.data.objects[zone_root_name])
    back_board.data.materials.append(mats["plinth"])
    # Text on vertical board faces -Y (front camera is at negative Y): default FONT lies in XY plane facing +Z; rotate 90 deg around X to stand up facing -Y
    hdr = make_text_mesh("Pathway_Header_Text", "SPECIALIST BACTERIOPHAGE THERAPY PATHWAY", 2.25, mats["tile"], col, loc=(0, 21.85, 9.4), rot=(math.pi / 2, 0, 0), parent=bpy.data.objects[zone_root_name])
    sub = make_text_mesh("Pathway_Sub_Header_Text", "LUZ19 = structural model only  |  Clinical study phages shown separately", 1.32, mats["tile"], col, loc=(0, 21.85, 5.2), rot=(math.pi / 2, 0, 0), parent=bpy.data.objects[zone_root_name])

    # Five step tiles along curved arc in front of back board (steps 1-5)
    steps = C.CLINICAL["pathwaySteps"]
    for i, st in enumerate(steps):
        x = -30.0 + i * 15.0
        y = 9.0 - 0.025 * (x * x) * 0.25
        tile = new_obj(f"Pathway_Step_Tile_{st['step']}", make_box_mesh(f"StepTile_{i}_Mesh", 13.2, 12.5, 1.4, bevel=0.32), col, loc=(x, y, 0.7), parent=bpy.data.objects[zone_root_name])
        tile.data.materials.append(mats["tile"])
        # number disc badge on top face
        badge = new_obj(f"Pathway_Step_Badge_{st['step']}", mesh_from_arrays(f"BadgeMesh_{i}", *_sphere_arrays(1.65, 18, 10), mat=mats["accent_teal"] if i < 4 else mats["accent_clay"]), col, loc=(x, y + 3.6, 1.85), parent=bpy.data.objects[zone_root_name])
        badge.scale = (1.0, 1.0, 0.25)
        num = make_text_mesh(f"Step_Num_Text_{i}", str(st["step"]), 1.8, mats["tile"], col, loc=(x, y + 3.6, 2.35), rot=(0, 0, 0), parent=bpy.data.objects[zone_root_name])
        # title words on tile surface facing up (+Z)
        title_map = [
            "1 IDENTIFY\nISOLATE",
            "2 MATCH\nSUSCEPTIBILITY",
            "3 STRICTLY LYTIC\nSAFETY REVIEW",
            "4 ROUTE &\nFORMULATION",
            "5 MONITOR\nRESPONSE",
        ]
        t_mesh = make_text_mesh(f"Step_Label_Text_{i}", title_map[i], 0.92, mats["ink"], col, loc=(x, y - 1.8, 1.46), rot=(0, 0, 0), parent=bpy.data.objects[zone_root_name])

    # Conceptual isolate susceptibility plate on left-front of board (schematic plaques, not protocol)
    agar_v, agar_f = _cylinder_arrays(12.5, 1.3, n_seg=48)
    agar = new_obj("Conceptual_Susceptibility_Plate", mesh_from_arrays("AgarDisc_Mesh", agar_v, agar_f, mats["agar"]), col, loc=(-23.0, -13.5, 0.65), parent=bpy.data.objects[zone_root_name])
    # Clear zones (susceptibility spots) and opaque spots (non-susceptible)
    for idx, (dx, dy, r_c, is_clear) in enumerate([
        (-4.5, 2.8, 2.1, True), (0.8, 4.2, 1.7, True), (4.8, 1.4, 1.9, False),
        (-3.2, -3.8, 1.6, False), (2.4, -3.0, 2.2, True),
    ]):
        cv, cf = _cylinder_arrays(r_c, 0.14, n_seg=32)
        spot = new_obj(f"Susceptibility_Zone_{idx}", mesh_from_arrays(f"SpotMesh_{idx}", cv, cf, mats["plaque_clear"] if is_clear else mats["om"]), col, loc=(-23.0 + dx, -13.5 + dy, 1.34), parent=bpy.data.objects[zone_root_name])
    lbl_plate = make_text_mesh("Susceptibility_Caption", "CONCEPTUAL ISOLATE MATCHING\n(schematic plaques, not a protocol)", 0.78, mats["ink"], col, loc=(-23.0, -13.5, -0.05) if False else (0, 0, 0))
    # place label text on plaque surface cleanly at front of plate
    bpy.data.objects.remove(lbl_plate, do_unlink=True)
    lbl_plate = make_text_mesh("Susceptibility_Caption", "CONCEPTUAL SUSCEPTIBILITY MATCHING (schematic)", 0.72, mats["tile"], col, loc=(-23.0, -26.6, 0.15), rot=(0, 0, 0), parent=bpy.data.objects[zone_root_name])

    # Right-front small plaque showing structural model vs clinical study distinction
    dist_board = new_obj("Model_vs_Evidence_Card", make_box_mesh("ModelEvidenceCard_Mesh", 28.0, 13.5, 0.8, bevel=0.25), col, loc=(22.0, -13.5, 0.5), parent=bpy.data.objects[zone_root_name])
    dist_board.data.materials.append(mats["tile"])
    lines_txt = (
        "STRUCTURAL MODEL / CLINICAL EVIDENCE\n"
        "LUZ19 (Autoscriptoviridae): cryo-EM model\n"
        "BX004-A: BMX-P1, BMX-P2, BMX-P3 (trial)\n"
        "Personalized series: OMKO1, TIVP-H6, LPS-5\n"
        "Educational model - not medical advice"
    )
    card_txt = make_text_mesh("Model_vs_Evidence_Text", lines_txt, 0.86, mats["ink"], col, loc=(22.0, -13.5, 0.93), rot=(0, 0, 0), parent=bpy.data.objects[zone_root_name])

    # Footer disclaimer strip along front edge of plinth
    foot = make_text_mesh("Pathway_Disclaimer_Text", "Specialist-led pathway. Not self-service therapy selection. No doses or protocols shown.", 0.95, mats["tile"], col, loc=(0, -24.8, 0.2), rot=(0, 0, 0), parent=bpy.data.objects[zone_root_name])

    return {"plinth": plinth, "tiles_count": len(steps)}


def _cylinder_arrays(radius, height, n_seg=32):
    verts = []
    for z in (0.0, height):
        for i in range(n_seg):
            a = 2 * math.pi * i / n_seg
            verts.append((radius * math.cos(a), radius * math.sin(a), z))
    c0 = len(verts); c1 = len(verts) + 1
    verts.extend([(0, 0, 0), (0, 0, height)])
    tris = []
    for i in range(n_seg):
        j = (i + 1) % n_seg
        a, b = i, j
        c, d = n_seg + j, n_seg + i
        tris.append([a, b, d]); tris.append([b, c, d])
        tris.append([c0, b, a])
        tris.append([c1, d, c])
    return np.array(verts, dtype=np.float32), np.array(tris, dtype=np.int32)
