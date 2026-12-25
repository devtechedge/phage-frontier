"""Shared configuration, paths, collections and constants for THE PHAGE FRONTIER."""
import json
import os
import pathlib
import bpy

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
BLENDER_DIR = REPO_ROOT / "blender"
DATA_DIR = BLENDER_DIR / "data"
PROJECT_DIR = REPO_ROOT / "project"
RENDERS_DIR = REPO_ROOT / "renders"
QA_DIR = REPO_ROOT / "qa"

DEFAULT_BLENDER_EXE = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
BLENDER_EXE = os.environ.get("BLENDER_PATH", DEFAULT_BLENDER_EXE)
SEED = 20261219
FPS = 24
FRAME_START = 1
FRAME_END = 288

with open(REPO_ROOT / "shared" / "scene_spec.json", "r", encoding="utf-8") as _f:
    SCENE_SPEC = json.load(_f)
with open(REPO_ROOT / "shared" / "clinical_evidence.json", "r", encoding="utf-8") as _f:
    CLINICAL = json.load(_f)
with open(DATA_DIR / "luz19_spec.json", "r", encoding="utf-8") as _f:
    LUZ19_SPEC = json.load(_f)
_heavy_path = DATA_DIR / "luz19_heavy_atoms.json"
LUZ19_HEAVY_ATOMS = json.loads(_heavy_path.read_text(encoding="utf-8")) if _heavy_path.exists() else None

ZONES = SCENE_SPEC["zones"]
CAMERAS_SPEC = SCENE_SPEC["cameras"]

# Unit systems per zone (documented in docs/SCIENCE.md):
# Zone A airway: 1 unit = 0.1 mm = 100,000 nm
# Zone B biofilm: 1 unit = 100 nm = 0.1 um
# Zone C molecular: 1 unit = 10 nm (LUZ19 spec is in nm -> multiply by 0.1)
# Zone D pathway: conceptual schematic scale

MOLECULAR_NM_TO_UNIT = 0.1

QUALITY_PROFILES = {
    "draft": {
        "engine": "CYCLES", "device": "CPU", "width": 800, "height": 450,
        "samples": 16, "adaptive_threshold": 0.08, "denoise": True,
        "max_bounces": 6, "transmission_bounces": 4, "volume_bounces": 0, "use_dof": False,
    },
    "standard": {
        "engine": "CYCLES", "device": "CPU", "width": 1280, "height": 720,
        "samples": 36, "adaptive_threshold": 0.05, "denoise": True,
        "max_bounces": 8, "transmission_bounces": 6, "volume_bounces": 1, "use_dof": True,
    },
    "hero": {
        "engine": "CYCLES", "device": "CPU", "width": 1920, "height": 1080,
        "samples": 64, "adaptive_threshold": 0.04, "denoise": True,
        "max_bounces": 8, "transmission_bounces": 6, "volume_bounces": 1, "use_dof": True,
    },
}

COLLS = {
    "controller": "PF_00_Controller",
    "airway": "PF_A_Airway",
    "airway_walls": "PF_A_Airway_Walls",
    "airway_cilia": "PF_A_Airway_Cilia",
    "airway_mucus": "PF_A_Airway_Mucus",
    "airway_biofilm": "PF_A_Airway_Biofilm",
    "airway_aerosol": "PF_A_Airway_Aerosol",
    "biofilm": "PF_B_Biofilm",
    "biofilm_rods": "PF_B_Biofilm_Rods",
    "biofilm_matrix": "PF_B_Biofilm_Matrix",
    "biofilm_appendages": "PF_B_Biofilm_Appendages",
    "molecular": "PF_C_Molecular",
    "mol_bacterium": "PF_C_Bacterium_Envelope",
    "mol_pili": "PF_C_TypeIV_Pili",
    "mol_capsid": "PF_C_LUZ19_Capsid",
    "mol_capsid_section": "PF_C_LUZ19_Capsid_SectionWedge",
    "pili_short": "PF_C_TypeIV_Pili_Reduced",
    "mol_portal": "PF_C_LUZ19_Portal_Adaptor",
    "mol_core": "PF_C_LUZ19_Internal_Core",
    "mol_tail": "PF_C_LUZ19_Tail_Nozzle_Channel",
    "mol_fibres": "PF_C_LUZ19_Fibres",
    "mol_genome": "PF_C_LUZ19_Genome",
    "teaching": "PF_C_Lytic_Teaching_Cell",
    "pathway": "PF_D_Therapeutic_Pathway",
    "lights_cams": "PF_Lighting_Cameras",
    "labels": "PF_Labels_Viewport",
    "templates": "PF_Templates_Nondestructive",
}


def ensure_collection(name: str, parent=None) -> bpy.types.Collection:
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        if parent is None:
            bpy.context.scene.collection.children.link(col)
        else:
            parent.children.link(col)
    return col


def init_collections() -> dict:
    out = {}
    for key, name in COLLS.items():
        parent = None
        if key.startswith("airway_"):
            parent = ensure_collection(COLLS["airway"])
        elif key.startswith("biofilm_"):
            parent = ensure_collection(COLLS["biofilm"])
        elif key.startswith("mol_") or key == "teaching":
            parent = ensure_collection(COLLS["molecular"])
        elif key in ("pathway",):
            parent = ensure_collection(COLLS["pathway"])
        elif key == "controller":
            parent = ensure_collection(COLLS["controller"])
        elif key == "mol_capsid_section":
            parent = ensure_collection(COLLS["molecular"])
        elif key == "pili_short":
            parent = ensure_collection(COLLS["molecular"])
        out[key] = ensure_collection(name, parent)
    # Hide template collection from render & view layer (keeps non-destructive source meshes out of renders)
    tmpl_col = out["templates"]
    tmpl_col.hide_render = True
    for vl_col in bpy.context.view_layer.layer_collection.children:
        if vl_col.name == COLLS["templates"]:
            vl_col.exclude = True
    return out


def link_obj(obj: bpy.types.Object, col: bpy.types.Collection):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    return obj


def zone_origin_bl(zone_id: str) -> tuple:
    o = ZONES[zone_id]["worldOriginBl"]
    return (float(o[0]), float(o[1]), float(o[2]))


def add_to_zone(obj: bpy.types.Object, zone_id: str):
    """Parent object to a zone root empty located at its world origin so positions in code stay local."""
    root_name = f"ZoneRoot_{zone_id}"
    root = bpy.data.objects.get(root_name)
    if root is None:
        root = bpy.data.objects.new(root_name, None)
        root.empty_display_type = "PLAIN_AXES"
        root.empty_display_size = 5.0
        root.location = zone_origin_bl(zone_id)
        root["zone_id"] = zone_id
        root["nm_per_unit"] = ZONES[zone_id]["nmPerUnit"] if ZONES[zone_id]["nmPerUnit"] is not None else -1.0
        ensure_collection(COLLS["controller"]).objects.link(root)
    obj.parent = root
    return obj
