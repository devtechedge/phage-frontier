"""Procedural PBR material library for Blender 5.3.1 using a shared reusable ShaderNodeTree."""
import bpy


def _set_input(node, name, value):
    sock = node.inputs.get(name)
    if sock is not None:
        sock.default_value = value
        return True
    return False


def get_or_create_micro_group() -> bpy.types.NodeTree:
    """Reusable ShaderNodeTree adding organic roughness variation and micro-bump."""
    name = "PF_BioMicroSurface"
    if name in bpy.data.node_groups:
        return bpy.data.node_groups[name]
    ng = bpy.data.node_groups.new(name, "ShaderNodeTree")
    ng.interface.new_socket(name="Base Color", in_out="INPUT", socket_type="NodeSocketColor")
    s_rough = ng.interface.new_socket(name="Roughness", in_out="INPUT", socket_type="NodeSocketFloat")
    s_rough.default_value = 0.38
    s_var = ng.interface.new_socket(name="Roughness Variation", in_out="INPUT", socket_type="NodeSocketFloat")
    s_var.default_value = 0.09
    s_scale = ng.interface.new_socket(name="Micro Scale", in_out="INPUT", socket_type="NodeSocketFloat")
    s_scale.default_value = 28.0
    s_bump = ng.interface.new_socket(name="Bump Strength", in_out="INPUT", socket_type="NodeSocketFloat")
    s_bump.default_value = 0.16
    s_bdist = ng.interface.new_socket(name="Bump Distance", in_out="INPUT", socket_type="NodeSocketFloat")
    s_bdist.default_value = 0.025

    ng.interface.new_socket(name="Color", in_out="OUTPUT", socket_type="NodeSocketColor")
    ng.interface.new_socket(name="Roughness", in_out="OUTPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket(name="Normal", in_out="OUTPUT", socket_type="NodeSocketVector")

    nodes = ng.nodes
    links = ng.links
    gi = nodes.new("NodeGroupInput")
    gi.location = (-700, 0)
    go = nodes.new("NodeGroupOutput")
    go.location = (500, 0)

    noise = nodes.new("ShaderNodeTexNoise")
    noise.location = (-480, -140)
    noise.inputs["Detail"].default_value = 5.0
    noise.inputs["Roughness"].default_value = 0.62
    links.new(gi.outputs["Micro Scale"], noise.inputs["Scale"])

    # Color subtle variation: mix base color with slightly tinted shift via mix factor
    mix = nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.location = (-120, 180)
    mix.blend_type = "MULTIPLY"
    mix_a = next(s for s in mix.inputs if s.name == "A" and s.type == "RGBA")
    mix_b = next(s for s in mix.inputs if s.name == "B" and s.type == "RGBA")
    mix_fac = next(s for s in mix.inputs if s.name == "Factor" and s.type == "VALUE")
    mix_out = next(s for s in mix.outputs if s.name == "Result" and s.type == "RGBA")
    links.new(gi.outputs["Base Color"], mix_a)
    mix_b.default_value = (0.86, 0.9, 0.88, 1.0)
    mult = nodes.new("ShaderNodeMath")
    mult.operation = "MULTIPLY"
    mult.location = (-300, 260)
    mult.inputs[1].default_value = 0.55
    links.new(noise.outputs["Fac"], mult.inputs[0])
    links.new(mult.outputs[0], mix_fac)
    links.new(mix_out, go.inputs["Color"])

    # Roughness map range for natural variation
    mr = nodes.new("ShaderNodeMapRange")
    mr.location = (-100, -40)
    mr.clamp = True
    links.new(noise.outputs["Fac"], mr.inputs["Value"])
    # min = Roughness - variation; use math subtract/add
    sub = nodes.new("ShaderNodeMath")
    sub.operation = "SUBTRACT"
    sub.location = (-300, -220)
    links.new(gi.outputs["Roughness"], sub.inputs[0])
    links.new(gi.outputs["Roughness Variation"], sub.inputs[1])
    links.new(sub.outputs[0], mr.inputs["To Min"])

    addv = nodes.new("ShaderNodeMath")
    addv.operation = "ADD"
    addv.location = (-300, -360)
    links.new(gi.outputs["Roughness"], addv.inputs[0])
    links.new(gi.outputs["Roughness Variation"], addv.inputs[1])
    links.new(addv.outputs[0], mr.inputs["To Max"])
    links.new(mr.outputs["Result"], go.inputs["Roughness"])

    bump = nodes.new("ShaderNodeBump")
    bump.location = (120, -220)
    links.new(gi.outputs["Bump Strength"], bump.inputs["Strength"])
    links.new(gi.outputs["Bump Distance"], bump.inputs["Distance"])
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], go.inputs["Normal"])
    return ng


def make_material(
    name: str,
    color=(0.5, 0.5, 0.5),
    roughness=0.38,
    metallic=0.0,
    transmission=0.0,
    ior=1.45,
    sss=0.0,
    sss_radius=(1.0, 0.5, 0.3),
    sss_scale=0.05,
    coat=0.0,
    coat_roughness=0.12,
    alpha=1.0,
    emission=None,
    emission_strength=0.0,
    micro=True,
    micro_scale=28.0,
    bump_strength=0.14,
    bump_distance=0.025,
    rough_var=0.08,
    vertex_tint=False,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    _set_input(bsdf, "Metallic", metallic)
    _set_input(bsdf, "Roughness", roughness)
    _set_input(bsdf, "IOR", ior)
    _set_input(bsdf, "Alpha", alpha)
    _set_input(bsdf, "Transmission Weight", transmission)
    _set_input(bsdf, "Subsurface Weight", sss)
    _set_input(bsdf, "Subsurface Radius", sss_radius)
    _set_input(bsdf, "Subsurface Scale", sss_scale)
    _set_input(bsdf, "Coat Weight", coat)
    _set_input(bsdf, "Coat Roughness", coat_roughness)
    if emission is not None:
        _set_input(bsdf, "Emission Color", (*emission, 1.0))
        _set_input(bsdf, "Emission Strength", emission_strength)

    color_socket_val = (*color, 1.0)
    if vertex_tint:
        attr = nt.nodes.new("ShaderNodeAttribute")
        attr.attribute_name = "Col"
        attr.location = (-420, 300)
        base_color_out = attr.outputs["Color"]
    else:
        base_color_out = None
        _set_input(bsdf, "Base Color", color_socket_val)

    if micro:
        grp = nt.nodes.new("ShaderNodeGroup")
        grp.node_tree = get_or_create_micro_group()
        grp.location = (-180, 0)
        grp.inputs["Roughness"].default_value = roughness
        grp.inputs["Roughness Variation"].default_value = rough_var
        grp.inputs["Micro Scale"].default_value = micro_scale
        grp.inputs["Bump Strength"].default_value = bump_strength
        grp.inputs["Bump Distance"].default_value = bump_distance
        if vertex_tint:
            nt.links.new(base_color_out, grp.inputs["Base Color"])
        else:
            grp.inputs["Base Color"].default_value = color_socket_val
        nt.links.new(grp.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(grp.outputs["Roughness"], bsdf.inputs["Roughness"])
        if bump_strength > 0:
            nt.links.new(grp.outputs["Normal"], bsdf.inputs["Normal"])
    elif vertex_tint:
        nt.links.new(base_color_out, bsdf.inputs["Base Color"])

    # Surface render method for alpha in EEVEE (Blender 5.x uses surface_render_method)
    if alpha < 1.0 and hasattr(mat, "surface_render_method"):
        try:
            mat.surface_render_method = "BLENDED"
        except Exception:
            pass
    mat["pf_base_color"] = list(color)
    mat["pf_roughness"] = roughness
    return mat


def build_material_library() -> dict:
    mats = {}
    # Airway tissue (1 unit = 0.1 mm)
    # Visual refinement pass: each wall layer keeps its own hue family so the cut edge reads as
    # epithelium (rose) / submucosa (warm ivory-peach) / smooth muscle (deep crimson) instead of
    # three near-identical pinks. Wet coat + finer micro-relief keeps the surface alive, not clay.
    mats["epithelium"] = make_material("M_Epithelium_Wet", (0.67, 0.24, 0.20), roughness=0.30, sss=0.55, sss_radius=(1.0, 0.30, 0.19), sss_scale=0.075, coat=0.55, coat_roughness=0.16, micro_scale=78.0, bump_strength=0.55, bump_distance=0.14, rough_var=0.22)
    mats["epithelium_edge"] = make_material("M_Epithelium_CutEdge", (0.64, 0.24, 0.20), roughness=0.40, sss=0.40, sss_radius=(1.0, 0.32, 0.22), sss_scale=0.06, coat=0.25, micro_scale=44.0, bump_strength=0.12)
    mats["submucosa"] = make_material("M_Submucosa", (0.72, 0.55, 0.41), roughness=0.46, sss=0.42, sss_radius=(1.0, 0.6, 0.4), sss_scale=0.09, coat=0.18, micro_scale=18.0, bump_strength=0.2, rough_var=0.14)
    mats["submucosa_edge"] = make_material("M_Submucosa_CutEdge", (0.84, 0.70, 0.56), roughness=0.42, sss=0.38, sss_scale=0.07, micro_scale=22.0, bump_strength=0.14)
    mats["muscle"] = make_material("M_SmoothMuscle", (0.42, 0.13, 0.14), roughness=0.40, sss=0.38, sss_radius=(1.0, 0.3, 0.25), sss_scale=0.07, coat=0.22, micro_scale=40.0, bump_strength=0.34, rough_var=0.14)
    mats["muscle_edge"] = make_material("M_SmoothMuscle_CutEdge", (0.58, 0.17, 0.17), roughness=0.44, sss=0.32, sss_scale=0.06, micro_scale=30.0, bump_strength=0.16)
    mats["goblet"] = make_material("M_Goblet_Cell", (0.90, 0.80, 0.68), roughness=0.22, sss=0.62, sss_scale=0.06, coat=0.55, coat_roughness=0.10, micro=False)
    # Cilia are deliberately split into two levels:
    #   M_Cilia                   - true-scale-ish fine cilia (0.25-0.5 um diameter), sub-pixel at overview
    #   M_Cilia_Macro_Illustrative - the dense, legible macro fringe. It is an ILLUSTRATIVE
    #     exaggeration (~2 um thick x 10-13 um long vs a real ~0.25 um x 6-7 um cilium) and is named
    #     accordingly; the 0.5 mm scale bar is unaffected.
    mats["cilia"] = make_material("M_Cilia", (0.91, 0.82, 0.74), roughness=0.28, sss=0.38, sss_scale=0.03, coat=0.32, micro=False)
    mats["cilia_macro"] = make_material("M_Cilia_Macro_Illustrative", (0.94, 0.86, 0.78), roughness=0.24, sss=0.42, sss_scale=0.03, coat=0.38, micro=False)
    # Hydrated, uneven airway mucus: more transmission + roughness breakup than the old glossy cream coat.
    mats["mucus"] = make_material("M_Mucus_Gel", (0.68, 0.62, 0.42), roughness=0.15, transmission=0.70, ior=1.35, sss=0.36, sss_radius=(1.0, 0.8, 0.5), sss_scale=0.09, coat=0.42, coat_roughness=0.10, micro_scale=7.5, bump_strength=0.16, rough_var=0.24)
    mats["mucus_ridge"] = make_material("M_Mucus_Ridge_Gel", (0.76, 0.70, 0.48), roughness=0.10, transmission=0.60, ior=1.36, sss=0.42, sss_scale=0.10, coat=0.58, coat_roughness=0.08, micro_scale=9.0, bump_strength=0.12, rough_var=0.20)
    mats["aerosol_drop"] = make_material("M_Aerosol_Droplet", (0.92, 0.97, 1.0), roughness=0.03, transmission=0.96, ior=1.333, coat=0.4, micro=False)
    # Localised P. aeruginosa plaque: deeper olive-teal than the mucus so the focus reads as bacterial
    # colony material against the warm gel; dedicated material keeps the OM material free to change.
    mats["biofilm_plaque"] = make_material("M_Airway_Biofilm_Plaque", (0.13, 0.28, 0.22), roughness=0.30, sss=0.32, sss_radius=(0.5, 1.0, 0.45), sss_scale=0.09, coat=0.50, coat_roughness=0.14, micro_scale=36.0, bump_strength=0.50, rough_var=0.20)
    # hydrated, cool, glassy EPS gel for the airway plaque sheath (kept distinct from the warm mucus)
    mats["airway_eps"] = make_material("M_Airway_Biofilm_EPS_Gel", (0.80, 0.92, 0.88), roughness=0.18, transmission=0.62, ior=1.35, sss=0.42, sss_scale=0.10, coat=0.50, coat_roughness=0.08, micro_scale=18.0, bump_strength=0.10, rough_var=0.16)
    mats["neutrophil"] = make_material("M_Neutrophil_Bg", (0.66, 0.56, 0.58), roughness=0.42, sss=0.5, sss_scale=0.06, transmission=0.1, micro_scale=14.0)

    # Biofilm & bacteria (olive-sage desaturated, never neon green)
    # Visual refinement pass: outer-membrane bump/roughness only via material (no geometry change);
    # EPS split into hydrated sheet / denser socket / viscoelastic strand / fine fibril materials so the
    # matrix has genuinely varying thickness and opacity and never reads as one glassy pearl.
    mats["bacteria"] = make_material("M_Bacteria_Rod", (0.20, 0.28, 0.25), roughness=0.50, sss=0.34, sss_radius=(0.55, 1.0, 0.5), sss_scale=0.36, coat=0.12, coat_roughness=0.34, micro_scale=20.0, bump_strength=0.85, bump_distance=0.35, rough_var=0.26, vertex_tint=True)
    mats["matrix"] = make_material("M_Biofilm_Matrix", (0.64, 0.72, 0.54), roughness=0.46, transmission=0.46, ior=1.36, sss=0.56, sss_scale=1.3, coat=0.08, coat_roughness=0.32, micro_scale=2.6, bump_strength=0.26, rough_var=0.26)
    mats["matrix_concept"] = make_material("M_Biofilm_Matrix_Concept", (0.60, 0.66, 0.56), roughness=0.40, transmission=0.62, ior=1.34, sss=0.24, sss_scale=0.9, coat=0.10, alpha=0.78, micro_scale=3.0, bump_strength=0.10, rough_var=0.18)
    mats["eps_sheet"] = make_material("M_Biofilm_EPS_Sheet", (0.72, 0.76, 0.56), roughness=0.50, transmission=0.48, ior=1.35, sss=0.55, sss_scale=1.4, coat=0.06, coat_roughness=0.32, micro_scale=2.0, bump_strength=0.22, rough_var=0.28)
    mats["eps_socket"] = make_material("M_Biofilm_EPS_Socket", (0.56, 0.62, 0.42), roughness=0.52, transmission=0.16, ior=1.37, sss=0.60, sss_scale=1.1, coat=0.06, coat_roughness=0.34, micro_scale=3.4, bump_strength=0.30, rough_var=0.24)
    mats["eps_strand"] = make_material("M_Biofilm_EPS_Strand", (0.74, 0.76, 0.54), roughness=0.42, transmission=0.36, ior=1.36, sss=0.55, sss_scale=0.9, coat=0.12, coat_roughness=0.28, micro_scale=3.2, bump_strength=0.14, rough_var=0.18)
    mats["eps_fibril"] = make_material("M_Biofilm_EPS_Fibril", (0.82, 0.84, 0.66), roughness=0.40, transmission=0.28, ior=1.36, sss=0.50, sss_scale=0.7, coat=0.14, coat_roughness=0.30, micro_scale=5.0, bump_strength=0.12, rough_var=0.14)
    mats["biofilm_substratum"] = make_material("M_Biofilm_Substratum_Hydrated", (0.46, 0.38, 0.24), roughness=0.34, transmission=0.26, ior=1.36, sss=0.40, sss_scale=0.9, coat=0.42, coat_roughness=0.22, micro_scale=5.0, bump_strength=0.36, bump_distance=0.10, rough_var=0.26)
    # Flagella: warm buff protein tubes (heavier, longer, helical). Type IV pili: cool ice-blue fine
    # filaments (much thinner and shorter) so the two appendage classes never read as one kind of wire.
    mats["flagellum"] = make_material("M_Flagellum", (0.55, 0.44, 0.29), roughness=0.50, sss=0.30, sss_scale=0.2, coat=0.14, micro=False)
    mats["agar"] = make_material("M_Agar_Schematic", (0.72, 0.64, 0.46), roughness=0.62, sss=0.18, sss_scale=0.3, micro_scale=14.0, bump_strength=0.06)
    mats["plaque_clear"] = make_material("M_Plaque_Clear_Zone", (0.86, 0.82, 0.67), roughness=0.2, sss=0.2, transmission=0.25, coat=0.3, micro=False)

    # Molecular Gram-negative envelope (Zone C: 1 unit = 10 nm)
    mats["om"] = make_material("M_OuterMembrane_LPS", (0.35, 0.43, 0.33), roughness=0.30, sss=0.25, sss_scale=0.15, coat=0.45, coat_roughness=0.18, micro_scale=8.0, bump_strength=0.38, rough_var=0.12)
    mats["om_cut"] = make_material("M_OuterMembrane_CutFace", (0.58, 0.66, 0.46), roughness=0.4, sss=0.2, sss_scale=0.1, micro=False)
    mats["porin"] = make_material("M_OuterMembrane_Porin", (0.45, 0.55, 0.42), roughness=0.38, sss=0.2, sss_scale=0.1, micro_scale=8.0)
    mats["periplasm"] = make_material("M_Periplasmic_Space", (0.62, 0.58, 0.46), roughness=0.4, sss=0.3, sss_scale=0.4, transmission=0.2, micro_scale=4.0)
    mats["pg"] = make_material("M_Peptidoglycan", (0.80, 0.75, 0.60), roughness=0.45, sss=0.2, sss_scale=0.15, micro_scale=18.0, bump_strength=0.3)
    mats["im"] = make_material("M_InnerMembrane", (0.74, 0.67, 0.50), roughness=0.3, sss=0.35, sss_scale=0.2, coat=0.4, micro_scale=5.0, bump_strength=0.1)
    mats["im_cut"] = make_material("M_InnerMembrane_CutFace", (0.86, 0.78, 0.58), roughness=0.38, micro=False)
    mats["cytoplasm"] = make_material("M_Cytoplasm", (0.50, 0.44, 0.33), roughness=0.45, sss=0.55, sss_scale=1.2, micro_scale=2.0)
    mats["ribosome"] = make_material("M_Ribosome", (0.72, 0.69, 0.60), roughness=0.45, micro=False)
    mats["secretin"] = make_material("M_Secretin_Pore", (0.70, 0.58, 0.40), roughness=0.34, sss=0.2, sss_scale=0.12, coat=0.2, micro_scale=10.0)
    mats["pilus"] = make_material("M_TypeIV_Pilus", (0.58, 0.74, 0.83), roughness=0.30, sss=0.25, sss_scale=0.12, coat=0.38, micro=False)

    # LUZ19 protein assemblies (cryo-EM segmented palette, satin matte, restrained)
    mats["mcp"] = make_material("M_LUZ19_Capsid_gp32", (0.45, 0.65, 0.65), roughness=0.38, sss=0.2, sss_radius=(0.8, 1.0, 0.95), sss_scale=0.11, coat=0.12, micro_scale=6.0, bump_strength=0.08, rough_var=0.06)
    mats["gp48"] = make_material("M_LUZ19_Decor_gp48", (0.62, 0.77, 0.70), roughness=0.36, sss=0.22, sss_scale=0.1, coat=0.1, micro_scale=8.0, bump_strength=0.06)
    mats["gp47"] = make_material("M_LUZ19_Decor_gp47", (0.78, 0.80, 0.67), roughness=0.38, sss=0.22, sss_scale=0.1, micro_scale=8.0, bump_strength=0.06)
    mats["portal_gp30"] = make_material("M_LUZ19_Portal_gp30", (0.74, 0.60, 0.43), roughness=0.35, sss=0.2, sss_scale=0.1, micro_scale=8.0, bump_strength=0.06)
    mats["adaptor_gp33"] = make_material("M_LUZ19_Adaptor_gp33", (0.78, 0.68, 0.48), roughness=0.35, sss=0.2, sss_scale=0.1, micro_scale=8.0, bump_strength=0.06)
    mats["core_scaffold_gp35"] = make_material("M_LUZ19_Core_Scaffold_gp35", (0.74, 0.44, 0.33), roughness=0.37, sss=0.22, sss_scale=0.1, micro_scale=8.0, bump_strength=0.06)
    mats["core_middle_gp36"] = make_material("M_LUZ19_Core_Middle_gp36", (0.79, 0.54, 0.42), roughness=0.37, sss=0.22, sss_scale=0.1, micro_scale=8.0, bump_strength=0.06)
    mats["core_cap_gp37"] = make_material("M_LUZ19_Core_Cap_gp37", (0.65, 0.35, 0.27), roughness=0.37, sss=0.22, sss_scale=0.1, micro_scale=8.0, bump_strength=0.06)
    mats["nozzle_gp34"] = make_material("M_LUZ19_Nozzle_gp34", (0.46, 0.61, 0.72), roughness=0.35, sss=0.2, sss_scale=0.1, micro_scale=8.0, bump_strength=0.06)
    mats["crown_gp38"] = make_material("M_LUZ19_Crown_gp38", (0.70, 0.59, 0.45), roughness=0.36, sss=0.2, sss_scale=0.1, micro_scale=8.0, bump_strength=0.06)
    mats["channel_gp29"] = make_material("M_LUZ19_Channel_gp29", (0.28, 0.49, 0.51), roughness=0.34, sss=0.2, sss_scale=0.1, micro_scale=8.0, bump_strength=0.06)
    mats["fibre"] = make_material("M_LUZ19_Fibre_Protein", (0.85, 0.83, 0.77), roughness=0.34, sss=0.25, sss_scale=0.1, micro=False)
    mats["fibre_tip"] = make_material("M_LUZ19_Fibre_DistalTip", (0.72, 0.64, 0.52), roughness=0.36, sss=0.25, sss_scale=0.1, micro_scale=12.0)
    mats["dna"] = make_material("M_DNA_Genome", (0.82, 0.59, 0.18), roughness=0.28, sss=0.2, sss_scale=0.1, coat=0.25, emission=(0.85, 0.55, 0.12), emission_strength=0.12, micro=False)

    # Teaching cell & resistance highlight materials (muted, not neon)
    mats["teach_phage"] = make_material("M_Teaching_Phage_Schematic", (0.56, 0.72, 0.71), roughness=0.4, sss=0.2, micro=False)
    mats["teach_synth"] = make_material("M_Teaching_Synthesis", (0.84, 0.68, 0.30), roughness=0.4, micro=False)
    mats["resist_pilus"] = make_material("M_Altered_Pilus_Receptor", (0.56, 0.44, 0.46), roughness=0.44, micro=False)

    # Pathway museum board
    mats["plinth"] = make_material("M_Plinth_Basalt", (0.07, 0.095, 0.11), roughness=0.42, metallic=0.05, micro_scale=12.0, bump_strength=0.05)
    mats["tile"] = make_material("M_Plaque_Alabaster", (0.88, 0.85, 0.78), roughness=0.52, micro_scale=20.0, bump_strength=0.04)
    mats["ink"] = make_material("M_Text_Ink", (0.09, 0.13, 0.15), roughness=0.55, micro=False)
    mats["accent_teal"] = make_material("M_Accent_Teal", (0.18, 0.44, 0.46), roughness=0.38, micro=False)
    mats["accent_clay"] = make_material("M_Accent_Terracotta", (0.66, 0.36, 0.25), roughness=0.4, micro=False)

    # 3D scale bars
    mats["scale_bar"] = make_material("M_ScaleBar_Ivory", (0.93, 0.92, 0.87), roughness=0.35, emission=(0.9, 0.88, 0.8), emission_strength=0.25, micro=False)
    return mats
