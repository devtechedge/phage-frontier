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
    hdr = make_text_mesh("Pathway_Header_Text", "SPECIALIST BACTERIOPHAGE THERAPY PATHWAY", 2.50, mats["tile"], col, loc=(0, 21.85, 9.4), rot=(math.pi / 2, 0, 0), parent=bpy.data.objects[zone_root_name])
    sub = make_text_mesh("Pathway_Sub_Header_Text", "LUZ19 = structural model only  |  Clinical study phages shown separately", 1.50, mats["tile"], col, loc=(0, 21.85, 5.2), rot=(math.pi / 2, 0, 0), parent=bpy.data.objects[zone_root_name])

    # Five step tiles along curved arc in front of back board (steps 1-5).
    # Labels stand upright on small cards facing the -Y camera: flat-lying text is
    # illegible at the pathway camera's ~22 deg elevation (glyphs project < 7 px).
    steps = C.CLINICAL["pathwaySteps"]
    title_map = [
        "1. IDENTIFY\nISOLATE",
        "2. MATCH\nSUSCEPTIBILITY",
        "3. STRICTLY LYTIC\nSAFETY REVIEW",
        "4. ROUTE &\nFORMULATION",
        "5. MONITOR\nRESPONSE",
    ]
    # one type size for all five sibling labels, set by the widest title line
    step_size = min(_fit_text_size(t, usable=10.8, cap=1.3) for t in title_map)
    for i, st in enumerate(steps):
        x = -30.0 + i * 15.0
        y = 9.0 - 0.025 * (x * x) * 0.25
        tile = new_obj(f"Pathway_Step_Tile_{st['step']}", make_box_mesh(f"StepTile_{i}_Mesh", 13.2, 12.5, 1.4, bevel=0.32), col, loc=(x, y, 0.7), parent=bpy.data.objects[zone_root_name])
        tile.data.materials.append(mats["tile"])
        # standing label card on the back half of the tile
        card = new_obj(f"Pathway_Step_Card_{st['step']}", make_box_mesh(f"StepCard_{i}_Mesh", 11.6, 0.8, 4.8, bevel=0.18), col, loc=(x, y + 2.2, 3.8), parent=bpy.data.objects[zone_root_name])
        card.data.materials.append(mats["tile"])
        # accent tab along the card top-front edge (teal steps 1-4, clay step 5)
        strip = new_obj(f"Pathway_Step_Accent_{st['step']}", make_box_mesh(f"StepAccent_{i}_Mesh", 11.0, 0.26, 0.55, bevel=0.1), col, loc=(x, y + 1.66, 5.9), parent=bpy.data.objects[zone_root_name])
        strip.data.materials.append(mats["accent_teal"] if i < 4 else mats["accent_clay"])
        # camera-facing text on the card front face (one size for all five steps)
        card_txt = make_text_mesh(f"Pathway_Step_Card_Text_{i}", title_map[i], step_size, mats["ink"], col, loc=(x, y + 1.79, 3.5), rot=(math.pi / 2, 0, 0), parent=bpy.data.objects[zone_root_name])

    # Conceptual isolate susceptibility plate on left-front of board (schematic plaques, not protocol).
    # Radius kept clear of tile 1's footprint (disc edge used to occlude its label card).
    agar_v, agar_f = _cylinder_arrays(9.0, 1.1, n_seg=48)
    agar = new_obj("Conceptual_Susceptibility_Plate", mesh_from_arrays("AgarDisc_Mesh", agar_v, agar_f, mats["agar"]), col, loc=(-24.5, -12.2, 0.65), parent=bpy.data.objects[zone_root_name])
    # Clear zones (susceptible) and opaque spots (non-susceptible), seated on the plate top face
    for idx, (dx, dy, r_c, is_clear) in enumerate([
        (-4.5, 2.8, 2.1, True), (0.8, 4.2, 1.7, True), (4.8, 1.4, 1.9, False),
        (-3.2, -3.8, 1.6, False), (2.4, -3.0, 2.2, True),
    ]):
        cv, cf = _cylinder_arrays(r_c, 0.14, n_seg=32)
        spot = new_obj(f"Susceptibility_Zone_{idx}", mesh_from_arrays(f"SpotMesh_{idx}", cv, cf, mats["plaque_clear"] if is_clear else mats["om"]), col, loc=(-24.5 + dx, -12.2 + dy, 1.70), parent=bpy.data.objects[zone_root_name])
    # Light ink on the dark plinth, leaning back 20 deg toward the camera and low
    # enough to project below the plate's front rim.
    cap_txt = "CONCEPTUAL SUSCEPTIBILITY MATCHING (schematic)"
    lbl_plate = make_text_mesh("Susceptibility_Caption", cap_txt, 0.98, mats["tile"], col, loc=(-24.5, -24.0, 0.36), rot=(math.radians(70.0), 0, 0), parent=bpy.data.objects[zone_root_name])

    # Right-front standing card showing structural model vs clinical study distinction
    # Sits forward of the step tiles and stays low, so nothing behind it is covered.
    dist_board = new_obj("Model_vs_Evidence_Card", make_box_mesh("ModelEvidenceCard_Mesh", 26.0, 0.9, 6.8, bevel=0.25), col, loc=(22.0, -17.2, 3.4), parent=bpy.data.objects[zone_root_name])
    dist_board.data.materials.append(mats["tile"])
    lines_txt = (
        "STRUCTURAL MODEL / CLINICAL EVIDENCE\n"
        "LUZ19 (Autoscriptoviridae): cryo-EM model\n"
        "BX004-A: BMX-P1, BMX-P2, BMX-P3 (trial)\n"
        "Personalized series: OMKO1, TIVP-H6, LPS-5\n"
        "Educational model - not medical advice"
    )
    # the five lines must also fit the card height: 4 line advances + glyph height <= 5.8
    ev_size = min(_fit_text_size(lines_txt, usable=24.0, cap=1.2), 5.8 / 4.7)
    card_txt = make_text_mesh("Model_vs_Evidence_Text", lines_txt, ev_size, mats["ink"], col, loc=(22.0, -17.66, 3.3), rot=(math.pi / 2, 0, 0), parent=bpy.data.objects[zone_root_name])

    # Footer disclaimer engraved on the front face of the plinth (clear of the caption row)
    foot = make_text_mesh("Pathway_Disclaimer_Text", "Specialist-led pathway. Not self-service therapy selection. No doses or protocols shown.", 1.10, mats["tile"], col, loc=(0, -25.02, -1.15), rot=(math.pi / 2, 0, 0), parent=bpy.data.objects[zone_root_name])

    return {"plinth": plinth, "tiles_count": len(steps)}


def _fit_text_size(body, usable, cap, min_size=0.9):
    """Size standing-card text so its longest line fits the usable width.

    Glyph advance for the built-in font measures ~0.49 x size per character
    (uppercase labels, hero render); 0.54 leaves ~10% headroom. Clamped to
    [min_size, cap] so single short lines never balloon.
    """
    longest = max(len(line) for line in body.split("\n"))
    return max(min_size, min(cap, usable / (0.54 * longest)))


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
