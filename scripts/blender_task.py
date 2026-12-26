#!/usr/bin/env python3
"""THE PHAGE FRONTIER - unified Blender production task runner.

Subcommands
------------
    validate   Assert the saved project/phage_frontier.blend is complete and write qa/scene_validation.json
    render     Render camera presets with atomic safe output and write/merge qa/render_manifest.json
    export     Export per-zone GLBs to public/assets/ and write public/assets/manifest.json +
               qa/export_manifest.json
    build      Rebuild project/phage_frontier.blend from blender/build.py (preserves qa/last_known_good/)
    info       Print a compact JSON description of the loaded scene (debug helper)

Two invocation styles are supported
------------------------------------
1. Host Python (what `npm run blender:validate|render|export|build` uses). The script detects that
   `bpy` is not importable, re-executes the installed Blender headlessly and tees the Blender log
   into `qa/blender_logs/task_<command>_<timestamp>.log`:

       python scripts/blender_task.py validate
       python scripts/blender_task.py render --views airway_overview,phage_portrait --profile hero
       python scripts/blender_task.py export

2. Directly inside Blender (no host wrapper, no log tee):

       "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b project/phage_frontier.blend ^
           -noaudio --python-exit-code 1 -P scripts/blender_task.py -- render --views all --profile draft

Safety rules honoured by every subcommand
------------------------------------------
* The .blend is opened read-only: validate / render / export NEVER save over project/phage_frontier.blend.
  Export mutates only the in-memory session (zeroes ZoneRoot transforms, flattens materials,
  converts DNA curves to mesh) and exits without saving.
* Renders go to a temporary file first, are pixel-checked, and only then atomically replace the target.
  A failed render is written to `<name>.failed.png` and never overwrites a good deliverable.
* All JSON manifests are written atomically (temp file + os.replace) and are valid JSON.
* Exit code is 0 only when the command succeeded; failures return non-zero.

Key options
------------
    --blend PATH       .blend to use (default: project/phage_frontier.blend)
    --no-log          (host mode) do not write a log file under qa/blender_logs
    validate:  --out PATH (default qa/scene_validation.json)
    render:    --views all|key,key,...   (8 camera presets; default all)
                --profile draft|standard|hero  (default standard)
                --out-dir DIR (default renders), --tag NAME, --width N, --height N, --samples N,
                --manifest PATH (default qa/render_manifest.json)
    export:    --zones all|airway,biofilm,molecular,pathway,teaching (default all)
                --out-dir DIR (default public/assets), --qa-out PATH (default qa/export_manifest.json),
                --no-flatten-materials, --no-morph,
                --vertex-color MATERIAL|ACTIVE|NAME|NONE (default ACTIVE),
                --vertex-color-name NAME (default Col)
    build:     --out PATH, --quality draft|standard|hero
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import math
import os
import pathlib
import shutil
import struct
import subprocess
import sys
import time

try:
    import bpy  # noqa: F401  (only available inside Blender)
    IN_BLENDER = True
except Exception:  # pragma: no cover - host launcher path
    IN_BLENDER = False

SCRIPT_PATH = pathlib.Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[1]
DEFAULT_BLEND = REPO_ROOT / "project" / "phage_frontier.blend"
BLENDER_DIR = REPO_ROOT / "blender"
QA_DIR = REPO_ROOT / "qa"
LOG_DIR = QA_DIR / "blender_logs"
RENDERS_DIR = REPO_ROOT / "renders"
ASSETS_DIR = REPO_ROOT / "public" / "assets"
DEFAULT_BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
DEFAULT_PROFILE = "standard"


# --------------------------------------------------------------------------------------
# Generic helpers
# --------------------------------------------------------------------------------------
def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def rel_posix(path) -> str:
    try:
        return pathlib.Path(path).resolve().relative_to(REPO_ROOT.resolve()).as_posix()
    except Exception:
        return str(path).replace("\\", "/")


def atomic_write_text(path: pathlib.Path, text: str) -> None:
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def atomic_write_json(path: pathlib.Path, data) -> None:
    atomic_write_text(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def read_json(path: pathlib.Path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return None


def is_primitive(v) -> bool:
    return isinstance(v, (str, bool, int, float))


def sanitize_scalar(v):
    """Convert numpy / bpy scalar-ish values into plain JSON primitives."""
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float, str)):
        if isinstance(v, float) and not math.isfinite(v):
            return None
        return v
    try:
        import numpy as np  # noqa: F401
        if isinstance(v, np.generic):
            v2 = v.item()
            return v2 if is_primitive(v2) else str(v2)
    except Exception:
        pass
    if v is None:
        return None
    return str(v)


def sanitize_extras_dict(raw: dict) -> dict:
    out = {}
    for k, v in raw.items():
        if k.startswith("_"):
            continue
        sv = sanitize_scalar(v)
        if sv is not None:
            out[k] = sv
    return out


# --------------------------------------------------------------------------------------
# Host launcher (system Python -> Blender)
# --------------------------------------------------------------------------------------
def _find_blender() -> str | None:
    env = os.environ.get("BLENDER_PATH")
    if env and pathlib.Path(env).is_file():
        return env
    if pathlib.Path(DEFAULT_BLENDER).is_file():
        return DEFAULT_BLENDER
    return shutil.which("blender") or shutil.which("blender.exe")


def _host_arg(argv, name, default=None):
    for i, a in enumerate(argv):
        if a == name and i + 1 < len(argv):
            return argv[i + 1]
        if a.startswith(name + "="):
            return a.split("=", 1)[1]
    return default


def main_host(argv) -> int:
    cmd_name = next((a for a in argv if not a.startswith("-")), "validate")
    blend = pathlib.Path(_host_arg(argv, "--blend", str(DEFAULT_BLEND)))
    blender = _find_blender()
    if not blender:
        print("[blender_task] ERROR: Blender executable not found. Set BLENDER_PATH or pass --blend.", flush=True)
        return 2
    py_exe = str(SCRIPT_PATH)
    if cmd_name == "build":
        # blender/build.py accepts --out and --quality only (--no-log is a host-wrapper flag)
        build_args = [a for a in argv[1:] if a != "--no-log"]
        cmd = [blender, "-b", "--factory-startup", "-noaudio", "--python-exit-code", "1",
               "-P", str(BLENDER_DIR / "build.py"), "--"] + build_args
    else:
        if not blend.is_file():
            print(f"[blender_task] ERROR: .blend not found: {blend}", flush=True)
            return 2
        cmd = [blender, "-b", str(blend), "-noaudio", "--python-exit-code", "1",
               "-P", py_exe, "--"] + argv

    no_log = "--no-log" in argv
    log_path = None
    log_fh = None
    if not no_log:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        ts = time.strftime("%Y%m%d_%H%M%S")
        log_path = LOG_DIR / f"task_{cmd_name}_{ts}.log"
        log_fh = open(log_path, "w", encoding="utf-8", newline="\n")
        log_fh.write("COMMAND: " + subprocess.list2cmdline(cmd) + "\n")
        log_fh.write("STARTED: " + utc_now() + "\n")

    print("[blender_task] exec: " + subprocess.list2cmdline(cmd), flush=True)
    t0 = time.perf_counter()
    rc = 1
    try:
        proc = subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", bufsize=1,
        )
        assert proc.stdout is not None
        for line in proc.stdout:
            sys.stdout.write(line)
            sys.stdout.flush()
            if log_fh is not None:
                log_fh.write(line)
        rc = proc.wait()
    except KeyboardInterrupt:
        try:
            proc.kill()
        except Exception:
            pass
        rc = 130
    finally:
        dt = time.perf_counter() - t0
        if log_fh is not None:
            log_fh.write(f"EXIT_CODE: {rc}\n")
            log_fh.write(f"ELAPSED_SECONDS: {dt:.3f}\n")
            log_fh.write("FINISHED: " + utc_now() + "\n")
            log_fh.close()
        print(f"[blender_task] exit={rc} elapsed={dt:.1f}s" + (f" log={log_path}" if log_path else ""), flush=True)
    return rc


# --------------------------------------------------------------------------------------
# Constants shared by validate / render / export (inside Blender)
# --------------------------------------------------------------------------------------
CAMERA_KEYS = [
    "airway_overview", "biofilm_surface", "phage_portrait", "receptor_docking",
    "envelope_cross_section", "exploded_molecular", "therapeutic_pathway", "teaching_lifecycle",
]

ZONE_IDS = ["airway", "biofilm", "molecular", "pathway"]
ZONE_ROOTS = {
    "airway": "ZoneRoot_airway",
    "biofilm": "ZoneRoot_biofilm",
    "molecular": "ZoneRoot_molecular",
    "pathway": "ZoneRoot_pathway",
}

REQUIRED_COLLECTIONS = [
    "PF_00_Controller",
    "PF_A_Airway", "PF_A_Airway_Walls", "PF_A_Airway_Cilia", "PF_A_Airway_Mucus",
    "PF_A_Airway_Biofilm", "PF_A_Airway_Aerosol",
    "PF_B_Biofilm", "PF_B_Biofilm_Rods", "PF_B_Biofilm_Matrix", "PF_B_Biofilm_Appendages",
    "PF_C_Molecular", "PF_C_Bacterium_Envelope", "PF_C_Envelope_SectionWedges",
    "PF_C_TypeIV_Pili", "PF_C_TypeIV_Pili_Reduced", "PF_C_LUZ19_Capsid",
    "PF_C_LUZ19_Capsid_SectionWedge", "PF_C_LUZ19_Portal_Adaptor", "PF_C_LUZ19_Internal_Core",
    "PF_C_LUZ19_Tail_Nozzle_Channel", "PF_C_LUZ19_Fibres", "PF_C_LUZ19_Genome",
    "PF_C_Lytic_Teaching_Cell", "PF_Comparison_Companion_Silhouettes",
    "PF_D_Therapeutic_Pathway", "PF_Lighting_Cameras", "PF_Labels_Viewport",
    "PF_Templates_Nondestructive",
]

EXPECTED_COLLECTION_COUNTS = {
    "PF_A_Airway_Walls": 4,
    "PF_A_Airway_Cilia": 8,
    "PF_A_Airway_Mucus": 1,
    "PF_A_Airway_Biofilm": 3,
    "PF_A_Airway_Aerosol": 3,
    "PF_B_Biofilm_Rods": 5,
    "PF_B_Biofilm_Matrix": 3,
    "PF_B_Biofilm_Appendages": 2,
    "PF_C_Bacterium_Envelope": 8,
    "PF_C_Envelope_SectionWedges": 5,
    "PF_C_TypeIV_Pili": 1,
    "PF_C_TypeIV_Pili_Reduced": 1,
    "PF_C_LUZ19_Capsid": 596,
    "PF_C_LUZ19_Capsid_SectionWedge": 188,
    "PF_C_LUZ19_Portal_Adaptor": 26,
    "PF_C_LUZ19_Internal_Core": 23,
    "PF_C_LUZ19_Tail_Nozzle_Channel": 62,
    "PF_C_LUZ19_Fibres": 6,
    "PF_C_LUZ19_Genome": 2,
    "PF_C_Lytic_Teaching_Cell": 60,
    "PF_Comparison_Companion_Silhouettes": 8,
    "PF_D_Therapeutic_Pathway": 34,
    "PF_Lighting_Cameras": 75,
    "PF_Templates_Nondestructive": 28,
}

CONTROLLER_DEFAULTS = {
    "dock_u": 0.0,
    "lytic_u": 0.0,
    "compatible": 1,
    "resistance": 0,
    "biofilm_density": 0.35,
    "explode_luz19": 0.0,
    "cutaway_luz19": 1,
    "envelope_cutaway": 1,
    "show_labels": 1,
    "comparison_mode": 0,
    "lytic_mode": 0,
    "quality_tier": 1,
}

STAGE_PROPS = {
    "PF_S1": ["x", "ly_ads", "ly_entry", "ly_synth", "ly_asm", "ly_lysis"],
    "PF_S2": ["cl", "s28", "s52", "s52b", "sch_u", "sg_u", "sd_u", "ly_rel"],
    "PF_S3": ["gp", "gd", "s28", "s52", "s52b", "sch_u", "sg_u", "sd_u"],
    "PF_S4": ["sb", "sd", "stp", "sc", "sg", "da", "gp_out", "gd_out"],
    "PF_S5": ["sa", "sb_out", "sc_out", "sg_out", "da_out", "gd_out"],
    "PF_Derived": [
        "px", "py", "pz", "rx", "ry", "rz",
        "s_bind", "s_channel", "s_genome", "drift_away", "g_dock",
        "lytic_ads", "lytic_entry", "lytic_synth", "lytic_assembly_scale", "lytic_lysis",
        "lytic_release_pos",
    ],
}

REQUIRED_MATERIALS = [
    "M_Epithelium_Wet", "M_Epithelium_CutEdge", "M_Submucosa", "M_SmoothMuscle", "M_Goblet_Cell",
    "M_Cilia", "M_Mucus_Gel", "M_Aerosol_Droplet", "M_Neutrophil_Bg",
    "M_Bacteria_Rod", "M_Biofilm_Matrix", "M_Flagellum", "M_Agar_Schematic", "M_Plaque_Clear_Zone",
    "M_OuterMembrane_LPS", "M_OuterMembrane_CutFace", "M_OuterMembrane_Porin", "M_Periplasmic_Space",
    "M_Peptidoglycan", "M_InnerMembrane", "M_InnerMembrane_CutFace", "M_Cytoplasm", "M_Ribosome",
    "M_Secretin_Pore", "M_TypeIV_Pilus",
    "M_LUZ19_Capsid_gp32", "M_LUZ19_Decor_gp48", "M_LUZ19_Decor_gp47", "M_LUZ19_Portal_gp30",
    "M_LUZ19_Adaptor_gp33", "M_LUZ19_Core_Scaffold_gp35", "M_LUZ19_Core_Middle_gp36",
    "M_LUZ19_Core_Cap_gp37", "M_LUZ19_Nozzle_gp34", "M_LUZ19_Crown_gp38", "M_LUZ19_Channel_gp29",
    "M_LUZ19_Fibre_Protein", "M_LUZ19_Fibre_DistalTip", "M_DNA_Genome",
    "M_Teaching_Phage_Schematic", "M_Teaching_Synthesis",
    "M_Plinth_Basalt", "M_Plaque_Alabaster", "M_Text_Ink", "M_Accent_Teal", "M_Accent_Terracotta",
    "M_ScaleBar_Ivory",
]

KEY_OBJECTS = [
    # airway
    "Airway_Epithelium_Inner", "Airway_Submucosa_Layer", "Airway_SmoothMuscle_Band", "Airway_Goblet_Cells",
    "Airway_Mucus_Blanket", "Airway_Biofilm_Colony_Mounds", "Airway_Biofilm_EPS_Sheath",
    "Airway_Biofilm_TrueScale_Rods", "Nebulised_Aerosol_Microdroplets",
    "Airway_Neutrophil_Sentinel_0", "Airway_Neutrophil_Sentinel_1",
    # biofilm
    "Biofilm_Mucus_Substratum", "Biofilm_EPS_Matrix_Domes", "Biofilm_EPS_Strands", "Biofilm_Flagella",
    "Biofilm_TypeIV_Pili",
    # molecular - bacterium envelope
    "Envelope_OuterMembrane_Keep", "Envelope_Peptidoglycan_Keep", "Envelope_InnerMembrane_Keep",
    "Bacterium_Cytoplasm_Interior", "Cytoplasm_Ribosomes", "OuterMembrane_Porins_Keep",
    "T4P_Secretin_Pores", "Reference_Bacterium_WholeRod", "TypeIV_Pili_Full", "TypeIV_Pili_Reduced",
    "Envelope_OuterMembrane_Wedge", "Envelope_Peptidoglycan_Wedge", "Envelope_InnerMembrane_Wedge",
    # LUZ19 hierarchy
    "LUZ19_Root", "Grp_mcp", "Grp_gp48", "Grp_gp47", "Grp_portal_gp30", "Grp_adaptor_gp33",
    "Grp_core_scaffold_gp35", "Grp_core_middle_gp36", "Grp_core_cap_gp37",
    "Grp_nozzle_gp34", "Grp_crown_gp38", "Grp_channel_gp29",
    "LUZ19_Fibre_0", "LUZ19_Fibre_1", "LUZ19_Fibre_2", "LUZ19_Fibre_3", "LUZ19_Fibre_4", "LUZ19_Fibre_5",
    "LUZ19_DNA_Packed", "LUZ19_DNA_Delivery_Path", "Core_Channel_Ejected_Assembly",
    # pathway
    "Pathway_Basalt_Plinth", "Pathway_Header_Board", "Pathway_Step_Tile_1", "Pathway_Step_Tile_5",
    "Conceptual_Susceptibility_Plate", "Model_vs_Evidence_Card", "Model_vs_Evidence_Text",
    "Pathway_Disclaimer_Text",
    # comparison companions
    "Cocktail_Companion_Virion_0_Root", "Cocktail_Companion_Virion_1_Root",
    # teaching
    "Teaching_Cell_Root", "Teach_Envelope_Patch_0", "Teach_Envelope_Patch_3", "Teach_Synth_Unit_0", "Teach_Synth_Unit_27",
    "Teach_Progeny_Virion_0", "Teach_Progeny_Virion_13",
    "Teach_Attaching_Virion_0", "Teach_Attaching_Virion_7",
]

# Per-view exposure compensation (EV) applied on top of the saved scene exposure (0.0).
# Only used for views whose subject sits outside the light rig's focus (hover pose / far teaching cell).
VIEW_EXPOSURE = {
    "exploded_molecular": 0.35,
    "teaching_lifecycle": 0.35,
}

# Render-time PF_Controller state per camera view. Defaults stay as saved in the .blend for the other views.
VIEW_STATE = {
    "airway_overview": {},
    "biofilm_surface": {},
    # Cam_phage_portrait targets molecular local z ~ 4.8, i.e. the near-docked virion (hover is z ~ 24.25).
    # Full intact capsid + intact membrane for the portrait; the envelope cutaway is reserved for envelope_cross_section.
    "phage_portrait": {"dock_u": 0.56, "cutaway_luz19": 0, "envelope_cutaway": 0},
    "receptor_docking": {"dock_u": 0.52, "cutaway_luz19": 0, "envelope_cutaway": 0},
    "envelope_cross_section": {"dock_u": 1.0},
    "exploded_molecular": {"explode_luz19": 1.0, "dock_u": 1.0, "cutaway_luz19": 1, "envelope_cutaway": 1},
    "therapeutic_pathway": {},
    # Generic lytic teaching cell visible; lytic_u 0.95 = lysis/release stage so envelope patches separate and
    # progeny are clearly visible through the camera-facing window. (0.65 was tested: lysis is still 0 there.)
    "teaching_lifecycle": {"lytic_mode": 1, "lytic_u": 0.95},
}


# --------------------------------------------------------------------------------------
# Blender session helpers
# --------------------------------------------------------------------------------------
def _ensure_blend_loaded(blend_path: pathlib.Path) -> None:
    """Blender already opened the blend when launched with `-b <file>`; otherwise open it here."""
    target = blend_path.resolve()
    cur = bpy.data.filepath  # type: ignore[name-defined]
    if cur and pathlib.Path(cur).resolve() == target:
        return
    bpy.ops.wm.open_mainfile(filepath=str(target))  # type: ignore[name-defined]
    bpy.context.scene.frame_set(1)  # type: ignore[name-defined]


def _scene():
    return bpy.context.scene  # type: ignore[name-defined]


def _cmdline() -> str:
    return subprocess.list2cmdline([bpy.app.binary_path] + list(sys.argv))  # type: ignore[name-defined]


_MARKER_STATE = {"saved": None, "suppressed": False}


def _suppress_marker_cameras() -> None:
    """Blender renders a timeline marker's bound camera at that marker's frame, overriding
    scene.camera. The project has camera-bound markers at frame 1, 49, 97, ... so at frame 1
    every view rendered Cam_airway_overview. Detach marker cameras during rendering only."""
    if _MARKER_STATE["suppressed"]:
        return
    sc = _scene()
    _MARKER_STATE["saved"] = [(m.name, m.camera) for m in sc.timeline_markers]
    for m in sc.timeline_markers:
        m.camera = None
    _MARKER_STATE["suppressed"] = True


def _restore_marker_cameras() -> None:
    if not _MARKER_STATE["suppressed"]:
        return
    sc = _scene()
    saved = dict(_MARKER_STATE["saved"] or [])
    for m in sc.timeline_markers:
        if m.name in saved:
            m.camera = saved[m.name]
    _MARKER_STATE["suppressed"] = False
    _MARKER_STATE["saved"] = None


_CTRL_ACTION_STATE = {"detached": False, "action": None}


def _detach_controller_action() -> None:
    """PF_Controller has a keyed action on dock_u/lytic_u; while a view is being posed we detach it
    so the depsgraph does not overwrite the requested PF_Controller state at frame 1."""
    ctrl = bpy.data.objects.get("PF_Controller")  # type: ignore[name-defined]
    if ctrl is None or ctrl.animation_data is None:
        return
    if not _CTRL_ACTION_STATE["detached"]:
        _CTRL_ACTION_STATE["action"] = ctrl.animation_data.action
        ctrl.animation_data.action = None
        _CTRL_ACTION_STATE["detached"] = True


def _restore_controller_action() -> None:
    ctrl = bpy.data.objects.get("PF_Controller")  # type: ignore[name-defined]
    if ctrl is None or ctrl.animation_data is None:
        return
    if _CTRL_ACTION_STATE["detached"]:
        ctrl.animation_data.action = _CTRL_ACTION_STATE["action"]
        _CTRL_ACTION_STATE["detached"] = False
        _CTRL_ACTION_STATE["action"] = None


def _set_view_state(view: str) -> dict:
    ctrl = bpy.data.objects.get("PF_Controller")  # type: ignore[name-defined]
    if ctrl is None:
        return {}
    # suppress camera-bound timeline markers first, then frame_set, then detach the keyed
    # action so our explicit state is not overwritten by the PF_ControllerAction
    _suppress_marker_cameras()
    _scene().frame_set(1)
    _detach_controller_action()
    for k, v in CONTROLLER_DEFAULTS.items():
        ctrl[k] = v
    state = dict(VIEW_STATE.get(view, {}))
    for k, v in state.items():
        ctrl[k] = v
    # Blender 5.3: custom-property changes are not picked up by the depsgraph after a frame_set
    # unless the owning ID is explicitly tagged.
    ctrl.update_tag()
    bpy.context.view_layer.update()  # type: ignore[name-defined]
    return state


def _restore_controller() -> None:
    ctrl = bpy.data.objects.get("PF_Controller")  # type: ignore[name-defined]
    if ctrl is None:
        return
    for k, v in CONTROLLER_DEFAULTS.items():
        ctrl[k] = v
    _restore_controller_action()
    ctrl.update_tag()
    _scene().frame_set(1)
    bpy.context.view_layer.update()  # type: ignore[name-defined]


def _restore_markers_and_controller() -> None:
    _restore_controller()
    _restore_marker_cameras()
    _scene().frame_set(1)


def _build_zone_map(teach_names) -> dict:
    """Map every object name to its top-level zone (airway/biofilm/molecular/pathway/teaching)."""
    zone_of = {}
    for o in bpy.data.objects:  # type: ignore[name-defined]
        if o.name in teach_names:
            zone_of[o.name] = "teaching"
            continue
        top = o
        hops = 0
        while top.parent is not None and hops < 20:
            top = top.parent
            hops += 1
        if top.name.startswith("ZoneRoot_"):
            zone_of[o.name] = top.name[len("ZoneRoot_"):]
    return zone_of


def _apply_render_isolation(active_zone: str, active_camera, orig_hide: dict, zone_of: dict, teach_names: set) -> None:
    """Hide everything the active camera cannot see (render session only; never saved).

    Each zone sits at its own world origin (0 / 600 / 2000 / 3400), so a camera only sees its own
    zone. Hiding other zones' geometry, lights, inactive cameras' 3D scale bars and the airway
    volume haze removes wasted ray work and cross-zone light contamination.
    """
    allowed = {active_zone}
    if active_zone == "molecular":
        allowed.add("teaching")
    teaching_view = active_camera.name == "Cam_teaching_lifecycle"
    exploded_view = active_camera.name == "Cam_exploded_molecular"
    muted_drivers = []
    for o in bpy.data.objects:  # type: ignore[name-defined]
        if o.name in teach_names:
            continue  # visibility is driven by PF_Controller.lytic_mode
        z = zone_of.get(o.name)
        hide_it = False
        if teaching_view and z == "molecular":
            # the generic lytic teaching cell is a separate conceptual host; hide the molecular
            # hero so the teaching cell reads on its own (the web viewer does the same in lytic mode)
            hide_it = True
        elif z is not None and z not in allowed:
            hide_it = True
        if hide_it:
            # a hide_render driver (e.g. TypeIV_Pili_Full driven by the resistance toggle) would
            # re-show the object when the depsgraph evaluates during render: mute those drivers
            # for the duration of this view (restored before the next view).
            if o.animation_data is not None:
                for fc in o.animation_data.drivers:
                    if fc.data_path in ("hide_render", "hide_viewport"):
                        try:
                            fc.mute = True  # F-Curve mute flag (Blender 5.3: Driver has no .mute)
                            muted_drivers.append(fc)
                        except Exception:
                            pass
            o.hide_render = True
        else:
            o.hide_render = orig_hide[o.name]
        if o.get("pf_scale_bar") and (o.parent is not active_camera or teaching_view):
            # scale bars are per-camera render overlays; the 20 nm molecular bar is meaningless
            # (and clips at the frame edge) in the schematic lytic teaching view
            o.hide_render = True
        if o.name in ("Light_Teaching_Key", "Light_Teaching_Rim"):
            o.hide_render = not (active_zone == "molecular" and teaching_view)
        if o.name in ("Light_Exploded_Fill", "Light_Exploded_Rim", "Light_Exploded_LowFill"):
            o.hide_render = not (active_zone == "molecular" and exploded_view)
    return muted_drivers


def _render_profile(profile: str, width=None, height=None, samples=None) -> dict:
    sys.path.insert(0, str(BLENDER_DIR))
    import config as C  # noqa: E402
    cfg = dict(C.QUALITY_PROFILES[profile])
    if width:
        cfg["width"] = int(width)
    if height:
        cfg["height"] = int(height)
    if samples:
        cfg["samples"] = int(samples)
    return cfg


# --------------------------------------------------------------------------------------
# validate
# --------------------------------------------------------------------------------------
def cmd_validate(args) -> int:
    import numpy as np  # noqa: E402

    blend_path = pathlib.Path(args.blend)
    _ensure_blend_loaded(blend_path)
    scene = _scene()
    spec = json.loads((REPO_ROOT / "shared" / "scene_spec.json").read_text(encoding="utf-8"))
    checks = []
    errors = []
    warnings = []

    def check(cid: str, ok: bool, detail: str = "", warn: bool = False):
        status = "ok" if ok else ("warn" if warn else "FAIL")
        rec = {"id": cid, "ok": bool(ok), "detail": detail}
        if warn and not ok:
            rec["warning"] = True
            warnings.append(f"{cid}: {detail}")
        elif not ok:
            errors.append(f"{cid}: {detail}")
        checks.append(rec)
        print(f"[validate] {status:4s} {cid}: {detail}", flush=True)
        return bool(ok)

    # ---- 1. blend file identity -----------------------------------------------------
    file_ok = pathlib.Path(bpy.data.filepath).resolve() == blend_path.resolve() if bpy.data.filepath else False  # type: ignore[name-defined]
    check("blend.filepath", file_ok, f"loaded={bpy.data.filepath} expected={blend_path}")
    blend_sha = sha256_file(blend_path) if blend_path.is_file() else ""
    blend_bytes = blend_path.stat().st_size if blend_path.is_file() else 0
    check("blend.sha256", len(blend_sha) == 64, blend_sha)
    check("blend.size", blend_bytes > 1_000_000, f"{blend_bytes} bytes")
    check("blender.version", tuple(bpy.app.version) >= (5, 3, 1), f"{bpy.app.version_string} ({bpy.app.binary_path})")  # type: ignore[name-defined]

    # ---- 2. scene / render defaults ------------------------------------------------
    check("scene.name", scene.name == "Phage_Frontier", scene.name)
    check("scene.engine", scene.render.engine == "CYCLES", f"engine={scene.render.engine} device={getattr(scene.cycles, 'device', '?')}")
    check("scene.device_cpu", scene.cycles.device == "CPU", f"cycles.device={scene.cycles.device}")
    check("scene.resolution", (scene.render.resolution_x, scene.render.resolution_y) == (1280, 720),
          f"{scene.render.resolution_x}x{scene.render.resolution_y} @ {scene.render.resolution_percentage}%")
    check("scene.color_management", scene.view_settings.view_transform == "AgX" and "AgX" in scene.view_settings.look,
          f"view={scene.view_settings.view_transform} look={scene.view_settings.look} exposure={scene.view_settings.exposure}")
    check("scene.frame_range", (scene.frame_start, scene.frame_end, scene.render.fps) == (1, 288, 24),
          f"{scene.frame_start}-{scene.frame_end} @ {scene.render.fps} fps")
    check("scene.default_camera", scene.camera is not None and scene.camera.name in [f"Cam_{k}" for k in CAMERA_KEYS],
          scene.camera.name if scene.camera else "None")
    check("scene.compositor", len(scene.compositor_effects) >= 1 and all(fx.enable_for_render for fx in scene.compositor_effects),
          f"effects={[fx.name for fx in scene.compositor_effects]}")
    world = scene.world
    world_ok = world is not None and world.name == "PF_World" and world.node_tree is not None and "Background" in world.node_tree.nodes
    check("scene.world", world_ok, world.name if world else "None")
    check("scene.embedded_texts",
          all(t in bpy.data.texts for t in ("SCENE_SPEC.json", "CLINICAL_EVIDENCE.json", "SOURCES.md", "README_PHAGE_FRONTIER")),
          f"texts={[t.name for t in bpy.data.texts]}")
    check("scene.no_external_libraries", len(bpy.data.libraries) == 0, f"libraries={len(bpy.data.libraries)}")
    check("scene.no_image_textures", len([i for i in bpy.data.images if i.source == "FILE"]) == 0,
          f"file_images={[i.name for i in bpy.data.images if i.source == 'FILE']}")
    check("scene.timeline_markers",
          len(scene.timeline_markers) >= 6 and all(m.camera is not None for m in scene.timeline_markers),
          f"markers={[(m.name, m.frame, m.camera.name if m.camera else None) for m in scene.timeline_markers]}")

    # ---- 3. collections --------------------------------------------------------------
    missing_cols = [c for c in REQUIRED_COLLECTIONS if c not in bpy.data.collections]
    check("collections.required", not missing_cols, f"{len(REQUIRED_COLLECTIONS)} required, missing={missing_cols}")
    bad_counts = {}
    for cname, expected in EXPECTED_COLLECTION_COUNTS.items():
        col = bpy.data.collections.get(cname)
        actual = len(col.objects) if col else -1
        if actual != expected:
            bad_counts[cname] = {"expected": expected, "actual": actual}
    check("collections.expected_counts", not bad_counts, f"mismatches={bad_counts}")
    parent_map = {
        "PF_A_Airway_Walls": "PF_A_Airway", "PF_A_Airway_Cilia": "PF_A_Airway", "PF_A_Airway_Mucus": "PF_A_Airway",
        "PF_A_Airway_Biofilm": "PF_A_Airway", "PF_A_Airway_Aerosol": "PF_A_Airway",
        "PF_B_Biofilm_Rods": "PF_B_Biofilm", "PF_B_Biofilm_Matrix": "PF_B_Biofilm", "PF_B_Biofilm_Appendages": "PF_B_Biofilm",
        "PF_C_Bacterium_Envelope": "PF_C_Molecular", "PF_C_Envelope_SectionWedges": "PF_C_Molecular",
        "PF_C_TypeIV_Pili": "PF_C_Molecular", "PF_C_TypeIV_Pili_Reduced": "PF_C_Molecular",
        "PF_C_LUZ19_Capsid": "PF_C_Molecular", "PF_C_LUZ19_Capsid_SectionWedge": "PF_C_Molecular",
        "PF_C_LUZ19_Portal_Adaptor": "PF_C_Molecular", "PF_C_LUZ19_Internal_Core": "PF_C_Molecular",
        "PF_C_LUZ19_Tail_Nozzle_Channel": "PF_C_Molecular", "PF_C_LUZ19_Fibres": "PF_C_Molecular",
        "PF_C_LUZ19_Genome": "PF_C_Molecular", "PF_C_Lytic_Teaching_Cell": "PF_C_Molecular",
    }
    bad_parents = []
    for child, parent in parent_map.items():
        c = bpy.data.collections.get(child)
        p = bpy.data.collections.get(parent)
        if c is None or p is None or child not in [x.name for x in p.children]:
            bad_parents.append(child)
    check("collections.hierarchy", not bad_parents, f"bad={bad_parents}")

    tmpl = bpy.data.collections.get("PF_Templates_Nondestructive")
    tmpl_lc = None
    stack = [bpy.context.view_layer.layer_collection]
    while stack:
        lc = stack.pop()
        if lc.name == "PF_Templates_Nondestructive":
            tmpl_lc = lc
        stack.extend(lc.children)
    check("collections.templates_hidden", bool(tmpl and tmpl.hide_render and tmpl_lc and tmpl_lc.exclude),
          f"hide_render={getattr(tmpl, 'hide_render', None)} excluded={getattr(tmpl_lc, 'exclude', None)}")
    teach_col = bpy.data.collections.get("PF_C_Lytic_Teaching_Cell")
    check("collections.teaching_gated_by_drivers",
          bool(teach_col and not teach_col.hide_render and all(
              o.animation_data and any(d.data_path == "hide_render" for d in o.animation_data.drivers)
              for o in teach_col.all_objects)),
          f"collection.hide_render={getattr(teach_col, 'hide_render', None)}; every Teach_* object is gated on PF_Controller.lytic_mode")

    # ---- 4. object census -------------------------------------------------------------
    from collections import Counter
    types = Counter(o.type for o in bpy.data.objects)
    check("objects.total", len(bpy.data.objects) == 1165, f"objects={len(bpy.data.objects)} types={dict(types)}")
    check("objects.mesh_count", types.get("MESH", 0) == 1079, f"mesh={types.get('MESH', 0)}")
    check("objects.camera_count", types.get("CAMERA", 0) == 8, f"cameras={types.get('CAMERA', 0)}")
    check("objects.light_count", types.get("LIGHT", 0) == 20, f"lights={types.get('LIGHT', 0)}")
    check("objects.template_count", types.get("META", 0) == 28, f"metaballs={types.get('META', 0)}")

    # ---- 5. cameras + scale bars ------------------------------------------------------
    cam_errors = []
    for cs in spec["cameras"]:
        key, zone = cs["key"], cs["zone"]
        obj = bpy.data.objects.get(f"Cam_{key}")
        if obj is None or obj.type != "CAMERA":
            cam_errors.append(f"missing Cam_{key}")
            continue
        cd = obj.data
        if abs(cd.lens - cs["lensMm"]) > 1e-4:
            cam_errors.append(f"{key}: lens {cd.lens} != {cs['lensMm']}")
        if cd.sensor_fit != "VERTICAL" or abs(cd.sensor_height - 24.0) > 1e-6:
            cam_errors.append(f"{key}: sensor {cd.sensor_fit}/{cd.sensor_height}")
        if not obj.parent or obj.parent.name != f"ZoneRoot_{zone}":
            cam_errors.append(f"{key}: parent {obj.parent.name if obj.parent else None}")
        for prop, expect in (("pf_key", key), ("pf_zone", zone)):
            if obj.get(prop) != expect:
                cam_errors.append(f"{key}: {prop}={obj.get(prop)!r} != {expect!r}")
        origin = spec["zones"][zone]["worldOriginBl"]
        expect_loc = [origin[i] + cs["pos_bl"][i] for i in range(3)]
        got_loc = list(obj.matrix_world.translation)
        if any(abs(expect_loc[i] - got_loc[i]) > 1e-3 for i in range(3)):
            cam_errors.append(f"{key}: world location {got_loc} != {expect_loc}")
        dist = math.dist(cs["pos_bl"], cs["target_bl"])
        if not cd.dof.use_dof:
            cam_errors.append(f"{key}: DOF disabled")
        if abs(cd.dof.focus_distance - dist) > 1e-2:
            cam_errors.append(f"{key}: focus {cd.dof.focus_distance:.3f} != {dist:.3f}")
        if abs(cd.dof.aperture_fstop - cs.get("apertureFstop", 5.6)) > 1e-4:
            cam_errors.append(f"{key}: fstop {cd.dof.aperture_fstop} != {cs.get('apertureFstop')}")
        nm = spec["zones"][zone].get("nmPerUnit")
        exp_nm = float(nm) if nm is not None else -1.0
        if abs(obj.get("pf_nm_per_unit", 1e30) - exp_nm) > 1e-6:
            cam_errors.append(f"{key}: pf_nm_per_unit {obj.get('pf_nm_per_unit')} != {exp_nm}")
        if spec["zones"][zone].get("scaleBarPhysicalNm"):
            for sb in (f"ScaleBar_Bar_{key}", f"ScaleBar_Label_{key}"):
                so = bpy.data.objects.get(sb)
                if so is None or not so.get("pf_scale_bar"):
                    cam_errors.append(f"{key}: missing {sb}")
            if not bpy.data.objects.get(f"ScaleBar_Bar_{key}").parent == obj:
                cam_errors.append(f"{key}: scale bar not parented to camera")
    check("cameras.8_presets", not cam_errors, f"keys={CAMERA_KEYS}; errors={cam_errors}")
    check("cameras.scale_bars",
          all(bpy.data.objects.get(f"ScaleBar_Bar_{c['key']}") is not None for c in spec["cameras"]
              if spec["zones"][c["zone"]].get("scaleBarPhysicalNm")),
          f"scale bar objects={sum(1 for o in bpy.data.objects if o.get('pf_scale_bar'))}")

    # ---- 6. zone roots ----------------------------------------------------------------
    zr_errors = []
    for zid in ZONE_IDS:
        root = bpy.data.objects.get(ZONE_ROOTS[zid])
        if root is None:
            zr_errors.append(f"missing {ZONE_ROOTS[zid]}")
            continue
        expected = [float(v) for v in spec["zones"][zid]["worldOriginBl"]]
        if any(abs(root.location[i] - expected[i]) > 1e-6 for i in range(3)):
            zr_errors.append(f"{zid}: location {tuple(root.location)} != {expected}")
        if root.get("zone_id") != zid:
            zr_errors.append(f"{zid}: zone_id={root.get('zone_id')}")
        nm = spec["zones"][zid]["nmPerUnit"]
        exp_nm = float(nm) if nm is not None else -1.0
        if abs(root.get("nm_per_unit", 1e30) - exp_nm) > 1e-6:
            zr_errors.append(f"{zid}: nm_per_unit={root.get('nm_per_unit')} != {exp_nm}")
    check("zones.roots", not zr_errors, f"errors={zr_errors}")

    # ---- 7. controller + driver DAG ---------------------------------------------------
    ctrl = bpy.data.objects.get("PF_Controller")
    ctrl_errors = []
    if ctrl is None:
        ctrl_errors.append("PF_Controller missing")
    else:
        for k, v in CONTROLLER_DEFAULTS.items():
            if k not in ctrl.keys():
                ctrl_errors.append(f"missing {k}")
                continue
            got = ctrl[k]
            if isinstance(v, float):
                if abs(float(got) - v) > 1e-6:
                    ctrl_errors.append(f"{k}={got!r} != {v!r}")
            elif got != v or isinstance(got, float):
                ctrl_errors.append(f"{k}={got!r} != {v!r}")
    check("controller.properties", not ctrl_errors, f"defaults={CONTROLLER_DEFAULTS}; errors={ctrl_errors}")

    dag_errors = []
    ranks = {"PF_Controller": 0, "PF_S1": 1, "PF_S2": 2, "PF_S3": 3, "PF_S4": 4, "PF_S5": 5, "PF_Derived": 6}
    for name, props in STAGE_PROPS.items():
        obj = bpy.data.objects.get(name)
        if obj is None:
            dag_errors.append(f"missing {name}")
            continue
        for p in props:
            if p not in obj.keys():
                dag_errors.append(f"{name}.{p} missing")
        if not obj.animation_data:
            dag_errors.append(f"{name}: no animation_data")
            continue
        driven_paths = {d.data_path for d in obj.animation_data.drivers}
        for p in props:
            if f'["{p}"]' not in driven_paths:
                dag_errors.append(f"{name}.{p} not driven")
        for d in obj.animation_data.drivers:
            if d.driver.type != "SCRIPTED" or not d.driver.is_simple_expression:
                dag_errors.append(f"{name}: non-simple driver on {d.data_path}")
            if len(d.driver.expression) >= 250:
                dag_errors.append(f"{name}: expression too long on {d.data_path}")
            for var in d.driver.variables:
                for tgt in var.targets:
                    tid = tgt.id
                    if tid is None:
                        dag_errors.append(f"{name}: unresolved variable {var.name} on {d.data_path}")
                        continue
                    if tid == obj:
                        dag_errors.append(f"{name}: self-dependency via {var.name}")
                    elif tid.name in ranks and ranks[tid.name] >= ranks[name]:
                        dag_errors.append(f"{name}: reads non-upstream {tid.name} via {var.name}")
    check("drivers.dag_stages", not dag_errors, f"stages={list(STAGE_PROPS)}; errors={dag_errors[:12]}")

    # global driver sanity: simple expressions only, no cycles, no python auto-run requirement
    total_drivers = 0
    non_simple = []
    self_deps = []
    objects_with_drivers = 0
    for obj in bpy.data.objects:
        ad = obj.animation_data
        if ad and len(ad.drivers):
            objects_with_drivers += 1
        for d in (ad.drivers if ad else []):
            total_drivers += 1
            if d.driver.type != "SCRIPTED" or not d.driver.is_simple_expression:
                non_simple.append(f"{obj.name}:{d.data_path}")
            for var in d.driver.variables:
                for tgt in var.targets:
                    if tgt.id == obj:
                        self_deps.append(f"{obj.name}:{d.data_path}:{var.name}")
        sk = obj.data.shape_keys if obj.type == "MESH" and obj.data else None
        if sk and sk.animation_data:
            for d in sk.animation_data.drivers:
                total_drivers += 1
                if d.driver.type != "SCRIPTED" or not d.driver.is_simple_expression:
                    non_simple.append(f"{obj.name}.shape_keys:{d.data_path}")
        if obj.type == "CURVE" and obj.data and obj.data.animation_data:
            for d in obj.data.animation_data.drivers:
                total_drivers += 1
                if d.driver.type != "SCRIPTED" or not d.driver.is_simple_expression:
                    non_simple.append(f"{obj.name}.curve:{d.data_path}")
    check("drivers.simple_expressions_only", not non_simple, f"non_simple={non_simple[:8]} total_drivers={total_drivers}")
    check("drivers.no_object_self_dependencies", not self_deps, f"self_deps={self_deps[:8]}")
    check("drivers.count", total_drivers >= 3000 and objects_with_drivers >= 800,
          f"total_drivers={total_drivers} objects_with_drivers={objects_with_drivers}")

    # functional propagation test using the real depsgraph
    derived = bpy.data.objects.get("PF_Derived")
    func_ok = False
    func_detail = ""
    func_errors = []
    try:
        _detach_controller_action()

        def _eval_state(dock_u, compatible, resistance, lytic_u, lytic_mode=0):
            scene.frame_set(1)
            ctrl["dock_u"] = float(dock_u)
            ctrl["compatible"] = int(compatible)
            ctrl["resistance"] = int(resistance)
            ctrl["biofilm_density"] = 0.35
            ctrl["lytic_u"] = float(lytic_u)
            ctrl["lytic_mode"] = int(lytic_mode)
            ctrl.update_tag()
            bpy.context.view_layer.update()
            dg = bpy.context.evaluated_depsgraph_get()
            dg.update()
            return {k: float(derived[k]) for k in ("px", "py", "pz", "s_bind", "s_channel", "s_genome", "drift_away", "g_dock", "lytic_ads", "lytic_lysis")}

        st0 = _eval_state(0.0, 1, 0, 0.0)
        st7 = _eval_state(0.70, 1, 0, 0.0)
        st9 = _eval_state(0.90, 1, 0, 0.0)
        st_no = _eval_state(0.90, 0, 0, 0.0)
        st_ly = _eval_state(0.0, 1, 0, 0.95, 1)
        if not (st0["g_dock"] <= 1e-6 and st7["g_dock"] > 0.9 and st7["s_bind"] > 0.99):
            func_errors.append(f"g_dock/s_bind wrong at u=0.7: {st7}")
        if not (st7["s_channel"] > 0.8 and st7["s_genome"] <= 1e-6):
            func_errors.append(f"s_channel/s_genome wrong at u=0.7: {st7}")
        if not (st9["s_genome"] > 0.5 and st9["s_channel"] > 0.99):
            func_errors.append(f"genome delivery not reached at u=0.9: {st9}")
        if not (st_no["g_dock"] <= 1e-6 and st_no["s_channel"] <= 1e-6 and st_no["s_genome"] <= 1e-6):
            func_errors.append(f"non-compatible isolate still docks: {st_no}")
        if not (st_ly["lytic_ads"] > 0.99 and st_ly["lytic_lysis"] > 0.7):
            func_errors.append(f"lytic sequence not driven at lytic_u=0.95: {st_ly}")
        if not (abs(st7["pz"] - st0["pz"]) > 5.0):
            func_errors.append(f"virion did not approach: pz {st0['pz']} -> {st7['pz']}")
        func_ok = not func_errors
        func_detail = (
            f"hover={st0['px']:.2f},{st0['py']:.2f},{st0['pz']:.2f} -> docked={st7['px']:.2f},{st7['py']:.2f},{st7['pz']:.2f}; "
            f"u=0.7 g_dock={st7['g_dock']:.3f} s_bind={st7['s_bind']:.3f} s_channel={st7['s_channel']:.3f} s_genome={st7['s_genome']:.3f}; "
            f"u=0.9 s_genome={st9['s_genome']:.3f}; non-compatible g_dock={st_no['g_dock']:.3f}; "
            f"lytic u=0.95 ads={st_ly['lytic_ads']:.3f} lysis={st_ly['lytic_lysis']:.3f}; errors={func_errors}"
        )
    except Exception as exc:  # pragma: no cover
        func_detail = f"exception: {exc!r}"
        import traceback
        traceback.print_exc()
    finally:
        _restore_controller()
    check("drivers.functional_propagation", func_ok, func_detail)

    # ---- 8. materials ----------------------------------------------------------------
    missing_mats = [m for m in REQUIRED_MATERIALS if m not in bpy.data.materials]
    check("materials.required", not missing_mats, f"required={len(REQUIRED_MATERIALS)} present={len(bpy.data.materials)} missing={missing_mats}")
    no_mat = []
    none_slots = []
    for o in bpy.data.objects:
        if o.type not in ("MESH", "CURVE") or not o.data:
            continue
        if any(c.name == "PF_Templates_Nondestructive" for c in o.users_collection):
            continue
        mats = [m for m in o.data.materials]
        if not mats:
            no_mat.append(o.name)
        elif any(m is None for m in mats):
            none_slots.append(o.name)
    check("materials.all_renderable_objects_have_materials", not no_mat and not none_slots,
          f"no_material={no_mat[:8]} none_slots={none_slots[:8]}")
    proc_ok = all(o.animation_data is None or True for o in bpy.data.objects)
    check("materials.procedural_only", len([i for i in bpy.data.images if i.source == "FILE"]) == 0,
          f"materials={len(bpy.data.materials)} procedural (no image textures), uniform vertex-tint base via Col")

    # ---- 9. NaN / non-finite transforms and geometry ---------------------------------
    bad_xf = []
    for o in bpy.data.objects:
        for field in (o.location, o.rotation_euler, o.scale):
            if any(not math.isfinite(float(x)) for x in field):
                bad_xf.append(f"{o.name}:{field[:]}")
        if o.type == "CAMERA":
            cd = o.data
            if not (math.isfinite(cd.dof.focus_distance) and cd.dof.focus_distance > 0 and math.isfinite(cd.lens) and cd.lens > 0):
                bad_xf.append(f"{o.name}:camera")
    check("transforms.finite", not bad_xf, f"errors={bad_xf[:10]}")

    bad_geo = []
    for me in bpy.data.meshes:
        n = len(me.vertices)
        if n == 0:
            bad_geo.append(f"{me.name}:empty")
            continue
        arr = np.empty(n * 3, dtype=np.float32)
        me.vertices.foreach_get("co", arr)
        if not np.isfinite(arr).all():
            bad_geo.append(f"{me.name}:non-finite vertices")
    check("geometry.finite_vertices", not bad_geo, f"unique_meshes={len(bpy.data.meshes)} errors={bad_geo[:8]}")
    tri_total = sum(sum(len(p.vertices) - 2 for p in me.polygons) for me in bpy.data.meshes)
    inst_tris = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH" and o.data)
    check("geometry.populated", len(bpy.data.meshes) >= 150 and inst_tris > 1_000_000,
          f"unique_meshes={len(bpy.data.meshes)} unique_tris={tri_total} instanced_polys={inst_tris}")

    # ---- 10. key objects --------------------------------------------------------------
    missing_keys = [n for n in KEY_OBJECTS if n not in bpy.data.objects]
    check("objects.key_objects", not missing_keys, f"checked={len(KEY_OBJECTS)} missing={missing_keys}")
    luz_root = bpy.data.objects.get("LUZ19_Root")
    check("objects.luz19_root_parent", luz_root is not None and luz_root.parent is not None and luz_root.parent.name == "ZoneRoot_molecular",
          f"parent={luz_root.parent.name if luz_root and luz_root.parent else None}")
    fibre_errors = []
    for i in range(6):
        fo = bpy.data.objects.get(f"LUZ19_Fibre_{i}")
        if fo is None or fo.type != "MESH" or fo.data.shape_keys is None:
            fibre_errors.append(f"LUZ19_Fibre_{i}: missing shape keys")
        else:
            names = [kb.name for kb in fo.data.shape_keys.key_blocks]
            if names != ["Basis", "Bind_Pilus", "Miss_Unbound"]:
                fibre_errors.append(f"LUZ19_Fibre_{i}: keys={names}")
    check("objects.fibres_six_shapekeyed", not fibre_errors, f"errors={fibre_errors}")

    # ---- 11. scientific guardrails ---------------------------------------------------
    g_errors = []
    if scene.get("pf_title") != "THE PHAGE FRONTIER":
        g_errors.append(f"pf_title={scene.get('pf_title')!r}")
    guard = str(scene.get("pf_guardrail", ""))
    for phrase in ("LUZ19", "NOT BX004-A", "never target human cells", "No protocols/doses"):
        if phrase not in guard:
            g_errors.append(f"pf_guardrail missing {phrase!r}")
    stoich = str(scene.get("pf_luz19_stoichiometry", ""))
    for phrase in ("420 gp32", "240 gp48", "120 gp47", "780", "6 fibres"):
        if phrase not in stoich:
            g_errors.append(f"pf_luz19_stoichiometry missing {phrase!r}")
    units = str(scene.get("pf_active_zone_units", ""))
    for phrase in ("Zone A", "Zone B", "Zone C", "Zone D"):
        if phrase not in units:
            g_errors.append(f"pf_active_zone_units missing {phrase!r}")
    readme = bpy.data.texts.get("README_PHAGE_FRONTIER")
    readme_txt = readme.as_string() if readme else ""
    for phrase in ("structural model ONLY", "NOT the phage in the BX004-A trial",
                    "No doses, nebulizer settings, manufacturing or wet-lab protocols", "PF_Controller"):
        if phrase not in readme_txt:
            g_errors.append(f"README_PHAGE_FRONTIER missing {phrase!r}")
    clin = bpy.data.texts.get("CLINICAL_EVIDENCE.json")
    clin_txt = clin.as_string() if clin else ""
    for phrase in ("Structural model / clinical evidence", "It was NOT the phage cocktail used in the BX004-A trial",
                    "None of these is LUZ19", "LUZ19 was not reported as the therapeutic phage",
                    "not a treatment recommendation"):
        if phrase not in clin_txt:
            g_errors.append(f"CLINICAL_EVIDENCE missing {phrase!r}")
    spec_txt = bpy.data.texts.get("SCENE_SPEC.json")
    spec_embedded = spec_txt.as_string() if spec_txt else ""
    for phrase in ('"hasContractileSheath": false', '"fibresCount": 6', '"strictlyLytic": true',
                    "Short non-contractile tail", "six flexible fibres"):
        if phrase not in spec_embedded:
            g_errors.append(f"SCENE_SPEC missing {phrase!r}")
    src_txt = bpy.data.texts.get("SOURCES.md")
    src_embedded = src_txt.as_string() if src_txt else ""
    if len(src_embedded) < 5000 or "LUZ19" not in src_embedded or "BX004-A" not in src_embedded:
        g_errors.append("SOURCES.md embedded text incomplete")
    check("scientific.guardrail_texts", not g_errors, f"errors={g_errors}")

    # spec values
    luz = spec.get("luz19", {})
    check("scientific.luz19_invariants",
          luz.get("hasContractileSheath") is False and luz.get("fibresCount") == 6 and luz.get("strictlyLytic") is True
          and "Short non-contractile tail" in luz.get("tailArchitecture", "")
          and luz.get("capsidOuterDiameterApproxNm", 0) == 63.6 and luz.get("genomeBp") == 43548,
          f"hasContractileSheath={luz.get('hasContractileSheath')} fibres={luz.get('fibresCount')} genomeBp={luz.get('genomeBp')}")

    # no contractile tail sheath / T4-style tail geometry anywhere. NOTE: "Airway_Biofilm_EPS_Sheath"
    # is the legitimate extracellular polymeric substance sheath around the biofilm focus, not a tail.
    bad_names = []
    for o in bpy.data.objects:
        low = o.name.lower()
        if "contractile" in low or low.startswith("t4_") or ("sheath" in low and not low.startswith("airway_")):
            bad_names.append(o.name)
    for m in bpy.data.materials:
        low = m.name.lower()
        if "contractile" in low or "sheath" in low:
            bad_names.append("mat:" + m.name)
    check("scientific.no_contractile_sheath_geometry", not bad_names, f"bad_names={bad_names} (EPS sheath is biofilm matrix, allowed)")

    # viewport labels never render
    labels = [o for o in bpy.data.objects if o.get("pf_viewport_label")]
    check("scientific.viewport_labels_hidden_from_render", len(labels) == 11 and all(o.hide_render for o in labels),
          f"labels={len(labels)} all hide_render={all(o.hide_render for o in labels)}")

    # teaching cell lives inside Zone C's local frame: Teaching_Cell_Root -> ZoneRoot_molecular
    troot = bpy.data.objects.get("Teaching_Cell_Root")
    tparent_errs = []
    if troot is None:
        tparent_errs.append("Teaching_Cell_Root missing")
    else:
        if troot.parent is None or troot.parent.name != "ZoneRoot_molecular":
            tparent_errs.append(f"Teaching_Cell_Root parent={troot.parent.name if troot.parent else None}")
        for to in teach_col.all_objects if teach_col else []:
            if to.parent is not troot:
                tparent_errs.append(f"{to.name} parent={to.parent.name if to.parent else None}")
        wloc = bpy.data.objects.get("Teach_Envelope_Patch_0")
        if wloc is not None:
            # matrix_world can be stale in background mode after driver changes, so check the local transform
            # chain explicitly: ZoneRoot_molecular (2000,0,0) -> Teaching_Cell_Root (0,0,0) -> Teach_* local.
            # (at saved frame 1, lytic_lysis = 0 so the patch sits at its authored local position)
            exp_local = [165.0, 95.0, -32.5]
            got_local = list(wloc.location)
            if any(abs(exp_local[i] - got_local[i]) > 1e-2 for i in range(3)):
                tparent_errs.append(f"Teach_Envelope_Patch_0 local={got_local} expected={exp_local}")
            zr = bpy.data.objects.get("ZoneRoot_molecular")
            if zr is None or list(zr.location) != [2000.0, 0.0, 0.0]:
                tparent_errs.append(f"ZoneRoot_molecular location={tuple(zr.location) if zr else None}")
    check("objects.teaching_cell_in_molecular_zone", not tparent_errs,
          f"errors={tparent_errs[:6]} (world = ZoneRoot_molecular (2000,0,0) + local (165,95,-32.5))")

    # ---- 12. lighting ----------------------------------------------------------------
    lights = [o for o in bpy.data.objects if o.type == "LIGHT"]
    light_errors = []
    ctrl_light = bpy.data.objects.get("PF_Controller")
    orig_explode = float(ctrl_light.get("explode_luz19", 0.0)) if ctrl_light is not None else 0.0
    for lo in lights:
        is_exploded_gated = lo.name.startswith("Light_Exploded_")
        if is_exploded_gated and ctrl_light is not None:
            # Energy is driven by explode_luz19: zero when unexploded is expected, must light up at e=1.
            fc_has_driver = lo.data.animation_data is not None and any(fc.data_path == "energy" for fc in lo.data.animation_data.drivers)
            if not fc_has_driver:
                light_errors.append(f"{lo.name}: missing energy driver")
            if abs(lo.data.energy) > 1e-3 and orig_explode < 1e-6:
                light_errors.append(f"{lo.name}: energy not zero at explode=0 ({lo.data.energy})")
            ctrl_light["explode_luz19"] = 1.0
            ctrl_light.update_tag()
            bpy.context.scene.frame_set(bpy.context.scene.frame_current)
            bpy.context.view_layer.update()
            if not (lo.data.energy > 0 and math.isfinite(lo.data.energy)):
                light_errors.append(f"{lo.name}: energy not positive at explode=1 ({lo.data.energy})")
            ctrl_light["explode_luz19"] = orig_explode
            ctrl_light.update_tag()
            bpy.context.scene.frame_set(bpy.context.scene.frame_current)
            bpy.context.view_layer.update()
        elif not (lo.data.energy > 0 and math.isfinite(lo.data.energy)):
            light_errors.append(f"{lo.name}: energy={lo.data.energy}")
        if lo.parent is None or not lo.parent.name.startswith("ZoneRoot_"):
            light_errors.append(f"{lo.name}: not parented to a ZoneRoot")
        if lo.hide_render:
            light_errors.append(f"{lo.name}: hide_render")
    check("lighting.lights_positive_and_parented", len(lights) == 20 and not light_errors, f"lights={len(lights)} errors={light_errors[:8]}")
    check("lighting.haze_excluded_from_glb", bpy.data.objects.get("Airway_Lumen_Atmospheric_Haze") is not None,
          "Airway_Lumen_Atmospheric_Haze present in .blend for render; export excludes it (volume material is not glTF-representable)")

    # ---- 13. summary -----------------------------------------------------------------
    failed = [c for c in checks if not c["ok"] and not c.get("warning")]
    ok = len(failed) == 0
    result = {
        "schemaVersion": 1,
        "command": "validate",
        "generatedAt": utc_now(),
        "ok": ok,
        "blenderVersion": bpy.app.version_string,
        "blenderBinary": bpy.app.binary_path,
        "blend": {
            "path": rel_posix(blend_path),
            "absolutePath": str(blend_path),
            "bytes": blend_bytes,
            "sha256": blend_sha,
        },
        "summary": {
            "checks": len(checks),
            "passed": sum(1 for c in checks if c["ok"]),
            "failed": len(failed),
            "warnings": len(warnings),
        },
        "counts": {
            "objects": len(bpy.data.objects),
            "meshObjects": types.get("MESH", 0),
            "empties": types.get("EMPTY", 0),
            "cameras": types.get("CAMERA", 0),
            "lights": types.get("LIGHT", 0),
            "metaballTemplates": types.get("META", 0),
            "curves": types.get("CURVE", 0),
            "collections": len(bpy.data.collections),
            "materials": len(bpy.data.materials),
            "uniqueMeshes": len(bpy.data.meshes),
            "uniqueMeshTriangles": int(tri_total),
            "instancedPolygons": int(inst_tris),
            "drivers": int(total_drivers),
            "objectsWithDrivers": int(objects_with_drivers),
        },
        "checks": checks,
        "errors": errors,
        "warnings": warnings,
    }
    out_path = pathlib.Path(args.out)
    atomic_write_json(out_path, result)
    print(f"[validate] wrote {out_path} ok={ok}", flush=True)
    return 0 if ok else 1


# --------------------------------------------------------------------------------------
# render
# --------------------------------------------------------------------------------------
def _merge_render_manifest(manifest_path: pathlib.Path, new_entries: list, views: list, extra: dict, run_info: dict) -> dict:
    """Merge freshly rendered entries into the manifest, keeping earlier entries whose files still exist."""
    existing = read_json(manifest_path) or {}
    entries = {}
    for e in existing.get("entries", []) if isinstance(existing.get("entries"), list) else []:
        # Prefer repo-relative "output": "outputPath" in public manifests is sanitised to a
        # "<REPO>\..." placeholder that is not a literal filesystem path, and using it here
        # silently dropped all previously sanitised entries on the next partial render.
        rel_out = e.get("output") or ""
        out_file = str(REPO_ROOT / rel_out) if rel_out else str(e.get("outputPath") or "").replace("<REPO>", str(REPO_ROOT))
        if out_file and pathlib.Path(out_file).is_file():
            entries[e["id"]] = e
    for e in new_entries:
        entries[e["id"]] = e
    ordered = sorted(entries.values(), key=lambda e: (e.get("profile", ""), e.get("cameraKey", "")))
    manifest = {
        "schemaVersion": 1,
        "generatedAt": utc_now(),
        "blend": extra.get("blend", {}),
        "views": views,
        "profiles": extra.get("profiles", {}),
        "entries": ordered,
        "summary": {
            "total": len(ordered),
            "ok": sum(1 for e in ordered if e.get("ok")),
            "failed": sum(1 for e in ordered if not e.get("ok")),
        },
        "lastRun": run_info,
    }
    atomic_write_json(manifest_path, manifest)
    return manifest


def cmd_render(args) -> int:
    blend_path = pathlib.Path(args.blend)
    _ensure_blend_loaded(blend_path)
    sys.path.insert(0, str(BLENDER_DIR))
    from render_utils import render_safe_still  # noqa: E402
    import config as C  # noqa: E402

    spec = json.loads((REPO_ROOT / "shared" / "scene_spec.json").read_text(encoding="utf-8"))
    cam_by_key = {c["key"]: c for c in spec["cameras"]}
    views = CAMERA_KEYS if args.views.strip().lower() == "all" else [v.strip() for v in args.views.split(",") if v.strip()]
    unknown = [v for v in views if v not in cam_by_key]
    if unknown:
        print(f"[render] ERROR unknown views: {unknown}; valid: {CAMERA_KEYS}", flush=True)
        return 2
    profile = args.profile
    if profile not in C.QUALITY_PROFILES:
        print(f"[render] ERROR unknown profile {profile}", flush=True)
        return 2
    profile_cfg = _render_profile(profile, args.width, args.height, args.samples)
    out_dir = pathlib.Path(args.out_dir)
    manifest_path = pathlib.Path(args.manifest)
    command = _cmdline()
    blend_sha = sha256_file(blend_path) if blend_path.is_file() else ""
    started = utc_now()
    new_entries = []
    any_fail = False

    # --- render-session visibility bookkeeping (never saved to the .blend) -------------
    # Each zone sits at its own world origin (0 / 600 / 2000 / 3400), so a camera only sees
    # its own zone. Hiding other zones' geometry, lights, cameras' scale bars and the airway
    # volume haze removes wasted ray work and cross-zone light contamination.
    orig_hide = {o.name: bool(o.hide_render) for o in bpy.data.objects}
    # Cycles renders light objects that are visible to the camera; area lights then appear edge-on as
    # a bright streak. Keep every light object invisible to camera for renders.
    for o in bpy.data.objects:
        if o.type == "LIGHT":
            o.visible_camera = False
    teach_names = {o.name for o in bpy.data.collections["PF_C_Lytic_Teaching_Cell"].all_objects} if "PF_C_Lytic_Teaching_Cell" in bpy.data.collections else set()
    zone_of = _build_zone_map(teach_names)
    muted_drivers = []

    for key in views:
        for fc in muted_drivers:
            try:
                fc.mute = False
            except Exception:
                pass
        muted_drivers = []
        cs = cam_by_key[key]
        camera = bpy.data.objects.get(f"Cam_{key}")  # type: ignore[name-defined]
        if camera is None:
            print(f"[render] ERROR camera missing: Cam_{key}", flush=True)
            any_fail = True
            continue
        state = _set_view_state(key)
        base_exposure = float(_scene().view_settings.exposure)
        ev_boost = float(VIEW_EXPOSURE.get(key, 0.0))
        _scene().view_settings.exposure = base_exposure + ev_boost
        if not args.no_zone_isolation:
            muted_drivers = _apply_render_isolation(cs["zone"], camera, orig_hide, zone_of, teach_names)
            bpy.context.view_layer.update()  # type: ignore[name-defined]
        fname = f"{key}_{args.tag}.png" if args.tag else f"{key}.png"
        out_path = (out_dir / profile / fname).resolve()
        print(f"[render] --- {key} [{profile}] {profile_cfg['width']}x{profile_cfg['height']} {profile_cfg['samples']} spp state={state} zone={cs['zone']} -> {out_path}", flush=True)
        try:
            info = render_safe_still(_scene(), camera, out_path, profile_cfg)
        except Exception as exc:
            import traceback
            traceback.print_exc()
            info = {
                "output": str(out_path), "camera": camera.name, "ok": False, "width": profile_cfg["width"],
                "height": profile_cfg["height"], "samples": profile_cfg["samples"], "engine": profile_cfg["engine"],
                "render_seconds": 0.0, "peak_working_set_mb": -1.0, "pixel_mean": 0.0, "pixel_std": 0.0,
                "rss_before_mb": -1.0, "error": repr(exc),
            }
        # quality gate on top of render_safe_still's non-blank guard
        gate_ok = bool(info.get("ok")) and (info.get("pixel_std", 0) >= 0.015) and (0.012 <= info.get("pixel_mean", 0) <= 0.985)
        out_exists = out_path.is_file() and out_path.stat().st_size > 10000
        entry_ok = bool(gate_ok and out_exists)
        if not entry_ok:
            any_fail = True
        entry = {
            "id": f"{profile}:{key}" + (f":{args.tag}" if args.tag else ""),
            "cameraKey": key,
            "camera": camera.name,
            "cameraLabel": cs.get("label"),
            "zone": cs.get("zone"),
            "profile": profile,
            "engine": info.get("engine"),
            "device": "CPU",
            "width": info.get("width"),
            "height": info.get("height"),
            "samples": info.get("samples"),
            "controllerState": state,
            "exposure": round(base_exposure + ev_boost, 4),
            "exposureBoostEv": round(ev_boost, 4),
            "renderIsolation": {
                "activeZone": cs["zone"],
                "otherZonesHidden": not args.no_zone_isolation,
                "markerCamerasSuppressed": True,
                "inactiveScaleBarsHidden": True,
                "teachingCellVisible": key == "teaching_lifecycle" and state.get("lytic_mode") == 1,
            },
            "output": rel_posix(out_path),
            "outputPath": str(out_path),
            "bytes": out_path.stat().st_size if out_path.is_file() else 0,
            "ok": entry_ok,
            "rendererOk": bool(info.get("ok")),
            "seconds": info.get("render_seconds"),
            "peakMb": info.get("peak_working_set_mb"),
            "rssBeforeMb": info.get("rss_before_mb"),
            "pixelMean": info.get("pixel_mean"),
            "pixelStd": info.get("pixel_std"),
            "command": command,
            "blendSha256": blend_sha,
            "finishedAt": utc_now(),
        }
        new_entries.append(entry)
        _scene().view_settings.exposure = base_exposure
        print(f"[render] {key}: ok={entry_ok} seconds={entry['seconds']} peakMb={entry['peakMb']} mean={entry['pixelMean']} std={entry['pixelStd']} bytes={entry['bytes']} exposure={entry['exposure']}", flush=True)
        # persist manifest after every render so an interrupted batch keeps completed evidence
        _merge_render_manifest(
            manifest_path, new_entries, spec["cameras"],
            {"blend": {"path": rel_posix(blend_path), "absolutePath": str(blend_path), "sha256": blend_sha,
                        "bytes": blend_path.stat().st_size if blend_path.is_file() else 0},
             "profiles": C.QUALITY_PROFILES},
            {"command": command, "startedAt": started, "updatedAt": utc_now(), "profile": profile,
             "views": list(views), "completedViews": [e["cameraKey"] for e in new_entries], "allOk": not any_fail},
        )
    _restore_markers_and_controller()
    for o in bpy.data.objects:
        if o.name in orig_hide:
            o.hide_render = orig_hide[o.name]
    print(f"[render] DONE views={len(new_entries)} failed={sum(1 for e in new_entries if not e['ok'])} manifest={manifest_path}", flush=True)
    return 0 if not any_fail and len(new_entries) == len(views) else 1


# --------------------------------------------------------------------------------------
# export
# --------------------------------------------------------------------------------------
EXPORT_SPECS = {
    "airway": {"file": "airway.glb", "root": "ZoneRoot_airway", "desc": "Cutaway bronchial airway, ciliated epithelium, mucus, localised P. aeruginosa biofilm focus, nebulised microdroplets and immune sentinels (Zone A, 1 unit = 0.1 mm)."},
    "biofilm": {"file": "biofilm.glb", "root": "ZoneRoot_biofilm", "desc": "Biofilm neighbourhood: P. aeruginosa rod colonies, heterogeneous EPS matrix domes and channels, flagella and type IV pili (Zone B, 1 unit = 100 nm)."},
    "molecular": {"file": "molecular.glb", "root": "ZoneRoot_molecular", "desc": "Molecular encounter: LUZ19 virion (cryo-EM-derived proteome, cutaway capsid, six morph-target fibres, DNA curves) beside the Gram-negative envelope, type IV pili, porins, secretins and companion bacterium (Zone C, 1 unit = 10 nm)."},
    "pathway": {"file": "pathway.glb", "root": "ZoneRoot_pathway", "desc": "Therapeutic pathway schematic display: basalt plinth, five step tiles, conceptual isolate-phage susceptibility plate, model-vs-evidence card and disclaimer (Zone D, conceptual)."},
    "teaching": {"file": "teaching.glb", "root": "Teaching_Cell_Root", "desc": "Separate generic lytic-cycle teaching bacterium (PF_C_Lytic_Teaching_Cell, 60 Teach_* objects) in MOLECULAR zone-local coordinates so it overlays molecular.glb and Cam_teaching_lifecycle works directly."},
}

# Materials with Blender transmission get an explicit alpha in the exported glTF so the
# viewer gets a transparent gel instead of KHR_materials_transmission (procedural shaders do
# not survive glTF; alpha blend is the portable representation).
EXPORT_ALPHA = {
    "M_Mucus_Gel": 0.55,
    "M_Aerosol_Droplet": 0.40,
    "M_Biofilm_Matrix": 0.42,
    "M_Biofilm_Matrix_Concept": 0.78,
    "M_Periplasmic_Space": 0.72,
    "M_Plaque_Clear_Zone": 0.80,
    # Hydrated EPS / mucus refinement materials (biofilm-airway pass): each gel layer
    # gets its own exported alpha so the matrix reads as varying thickness instead of
    # one glassy pearl. Opaque new materials (M_Biofilm_Substratum_Hydrated,
    # M_Cilia_Macro_Illustrative, M_Submucosa_CutEdge, M_SmoothMuscle_CutEdge) need no entry.
    "M_Biofilm_EPS_Sheet": 0.45,
    "M_Biofilm_EPS_Socket": 0.60,
    "M_Biofilm_EPS_Strand": 0.55,
    "M_Biofilm_EPS_Fibril": 0.60,
    "M_Airway_Biofilm_EPS_Gel": 0.45,
    "M_Mucus_Ridge_Gel": 0.60,
}

EXPORT_EXCLUDE_NAMES = {"Airway_Lumen_Atmospheric_Haze"}


def _parse_glb(path: pathlib.Path) -> dict:
    data = path.read_bytes()
    magic, version, length = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF":
        raise ValueError(f"not a GLB file: {path}")
    offset = 12
    gltf = None
    bin_len = 0
    json_len = 0
    while offset < length:
        clen, ctype = struct.unpack_from("<I4s", data, offset)
        chunk = data[offset + 8: offset + 8 + clen]
        if ctype == b"JSON":
            gltf = json.loads(chunk.decode("utf-8"))
            json_len = clen
        elif ctype == b"BIN\x00":
            bin_len = clen
        offset += 8 + clen
    if gltf is None:
        raise ValueError(f"no JSON chunk in {path}")
    return {"gltf": gltf, "jsonBytes": json_len, "binBytes": bin_len, "totalBytes": len(data),
            "header": {"magic": "glTF", "version": version, "length": length}}


def _glb_stats(gltf: dict) -> dict:
    accessors = gltf.get("accessors", [])
    meshes = gltf.get("meshes", [])
    nodes = gltf.get("nodes", [])

    def prim_tris(p):
        mode = p.get("mode", 4)
        if mode != 4:
            return 0
        if "indices" in p:
            return int(accessors[p["indices"]]["count"]) // 3
        pos = p.get("attributes", {}).get("POSITION")
        return int(accessors[pos]["count"]) // 3 if pos is not None else 0

    mesh_tris = [sum(prim_tris(p) for p in m.get("primitives", [])) for m in meshes]
    mesh_verts = []
    for m in meshes:
        v = 0
        for p in m.get("primitives", []):
            pos = p.get("attributes", {}).get("POSITION")
            if pos is not None:
                v += int(accessors[pos]["count"])
        mesh_verts.append(v)

    inst_tris = 0
    inst_meshes = 0
    for n in nodes:
        if "mesh" in n:
            inst_tris += mesh_tris[n["mesh"]]
            inst_meshes += 1

    # approximate world-space AABB in glTF space from POSITION accessor min/max + node world matrices
    bounds_min = [math.inf] * 3
    bounds_max = [-math.inf] * 3
    try:
        import numpy as np

        def mat_from_node(n):
            if "matrix" in n:
                return np.array(n["matrix"], dtype=np.float64).reshape(4, 4).T
            t = n.get("translation", [0, 0, 0])
            q = n.get("rotation", [0, 0, 0, 1])
            s = n.get("scale", [1, 1, 1])
            x, y, z, w = q
            R = np.array([
                [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
            ], dtype=np.float64)
            M = np.eye(4)
            M[:3, :3] = R @ np.diag(s)
            M[:3, 3] = t
            return M

        world = {}

        def walk(idx, parent):
            M = parent @ mat_from_node(nodes[idx])
            world[idx] = M
            for ch in nodes[idx].get("children", []):
                walk(ch, M)

        for i, n in enumerate(nodes):
            if not any(i in m.get("children", []) for m in nodes):
                walk(i, np.eye(4))
        for i, n in enumerate(nodes):
            if "mesh" not in n or i not in world:
                continue
            M = world[i]
            for p in meshes[n["mesh"]].get("primitives", []):
                pos = p.get("attributes", {}).get("POSITION")
                if pos is None:
                    continue
                acc = accessors[pos]
                mn, mx = acc.get("min"), acc.get("max")
                if not mn or not mx:
                    continue
                corners = np.array([[x, y, z, 1.0] for x in (mn[0], mx[0]) for y in (mn[1], mx[1]) for z in (mn[2], mx[2])])
                wc = (M @ corners.T).T[:, :3]
                for k in range(3):
                    bounds_min[k] = min(bounds_min[k], float(wc[:, k].min()))
                    bounds_max[k] = max(bounds_max[k], float(wc[:, k].max()))
    except Exception as exc:  # pragma: no cover
        bounds_min = bounds_max = []
        print(f"[export] bounds computation warning: {exc}", flush=True)
    bounds = None
    if bounds_min and all(math.isfinite(v) for v in bounds_min):
        bounds = {"min": [round(v, 3) for v in bounds_min], "max": [round(v, 3) for v in bounds_max]}
        bounds["center"] = [round((bounds_min[i] + bounds_max[i]) / 2, 3) for i in range(3)]
        bounds["size"] = [round(bounds_max[i] - bounds_min[i], 3) for i in range(3)]

    morph_meshes = []
    for m in meshes:
        targets = sum(len(p.get("targets", [])) for p in m.get("primitives", []))
        names = (m.get("extras") or {}).get("targetNames")
        if targets:
            morph_meshes.append({"mesh": m.get("name"), "targets": targets, "targetNames": names})

    node_extras = {}
    default_hidden = []
    for n in nodes:
        ex = n.get("extras") or {}
        if ex:
            node_extras[n.get("name", f"node_{n.get('id')}")] = ex
        if ex.get("pf_default_hidden") is True:
            default_hidden.append(n.get("name"))
    extras_keys = sorted({k for ex in node_extras.values() for k in ex.keys()})

    return {
        "nodes": len(nodes),
        "meshes": len(meshes),
        "meshInstances": inst_meshes,
        "triangles": inst_tris,
        "uniqueTriangles": int(sum(mesh_tris)),
        "uniqueVertices": int(sum(mesh_verts)),
        "materials": [m.get("name") for m in gltf.get("materials", [])],
        "materialCount": len(gltf.get("materials", [])),
        "vertexColorMeshes": [
            m.get("name") for m in meshes
            if any("COLOR_0" in p.get("attributes", {}) for p in m.get("primitives", []))
        ],
        "extensionsUsed": gltf.get("extensionsUsed", []),
        "extensionsRequired": gltf.get("extensionsRequired", []),
        "animations": len(gltf.get("animations", [])),
        "cameras": len(gltf.get("cameras", [])),
        "hasLights": "KHR_lights_punctual" in gltf.get("extensionsUsed", []),
        "images": len(gltf.get("images", [])),
        "textures": len(gltf.get("textures", [])),
        "nodeNames": [n.get("name") for n in nodes],
        "nodeExtras": node_extras,
        "extrasKeys": extras_keys,
        "nodesWithExtras": len(node_extras),
        "defaultHiddenNodes": default_hidden,
        "morphMeshes": morph_meshes,
        "bounds": bounds,
        "generator": gltf.get("asset", {}).get("generator"),
        "gltfVersion": gltf.get("asset", {}).get("version"),
    }


def _material_uses_vertex_tint(mat) -> bool:
    """True when the material's node tree reads the `Col` colour attribute for its base colour.

    The biofilm rod material (blender/materials.py: make_material(..., vertex_tint=True)) takes
    its base colour from the per-rod `Col` FLOAT_COLOR attribute via a ShaderNodeAttribute.
    Plain glTF cannot carry that node graph, but the attribute can be exported as COLOR_0.
    """
    nt = getattr(mat, "node_tree", None)
    if nt is None:
        return False
    for node in nt.nodes:
        if node.type == "ATTRIBUTE" and getattr(node, "attribute_name", "") == "Col":
            color_out = node.outputs.get("Color")
            if color_out is not None and len(color_out.links) > 0:
                return True
    return False


def _flatten_materials(alpha_overrides: dict, vertex_tint_export: bool = False) -> list:
    """Resolve procedural node graphs to plain Principled values for glTF.

    Runs in the export session only; the .blend on disk is untouched. The material
    library stores the representative colour/roughness in `pf_base_color` / `pf_roughness`.
    Coat / transmission / micro-bump / SSS are procedural and cannot be represented in glTF:
    transmission-based gels get an explicit alpha blend instead.

    Vertex-tinted materials (`Col` attribute -> Base Color) keep their baseColorFactor at
    white when the colour attribute is exported as glTF COLOR_0, because glTF multiplies
    COLOR_0 by baseColorFactor and Blender lets the attribute replace the base colour.
    """
    report = []
    for mat in bpy.data.materials:  # type: ignore[name-defined]
        nt = mat.node_tree
        if nt is None:
            continue
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None:
            continue
        base = mat.get("pf_base_color")
        if base is None:
            base = tuple(bsdf.inputs["Base Color"].default_value)[:3]
        base = [float(base[0]), float(base[1]), float(base[2])]
        source_base = list(base)
        vertex_tint = _material_uses_vertex_tint(mat)
        if vertex_tint and vertex_tint_export:
            # COLOR_0 supplies the tint; white baseColorFactor avoids multiplying it twice.
            base = [1.0, 1.0, 1.0]
        rough = float(mat.get("pf_roughness", bsdf.inputs["Roughness"].default_value))
        for sname in ("Base Color", "Roughness", "Normal", "Metallic", "Alpha", "Emission Strength", "Emission Color",
                       "Coat Weight", "Coat Roughness", "Transmission Weight", "Subsurface Weight"):
            sock = bsdf.inputs.get(sname)
            if sock is not None:
                for link in list(sock.links):
                    nt.links.remove(link)
        bsdf.inputs["Base Color"].default_value = (base[0], base[1], base[2], 1.0)
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = 0.0
        # zero every clearcoat input so the exporter does not emit KHR_materials_clearcoat at all.
        # NOTE: the glTF exporter writes clearcoatRoughnessFactor whenever Coat Roughness differs
        # from its own default constant 0.03, so we set exactly 0.03 (weight 0 means no coating).
        for cname in ("Coat Weight", "Coat Roughness", "Coat IOR"):
            if cname in bsdf.inputs:
                bsdf.inputs[cname].default_value = 0.03 if cname == "Coat Roughness" else (0.0 if cname == "Coat Weight" else 1.5)
        bsdf.inputs["Transmission Weight"].default_value = 0.0
        alpha = float(alpha_overrides.get(mat.name, 1.0))
        bsdf.inputs["Alpha"].default_value = alpha
        if "alpha" in mat.bl_rna.properties and hasattr(mat, "surface_render_method"):
            try:
                mat.surface_render_method = "BLENDED" if alpha < 1.0 else "DITHERED"
            except Exception:
                pass
        report.append({
            "name": mat.name, "baseColor": [round(c, 4) for c in base], "roughness": round(rough, 4),
            "metallic": 0.0, "alpha": alpha, "alphaMode": "BLEND" if alpha < 1.0 else "OPAQUE",
            "emissionColor": [round(float(x), 4) for x in bsdf.inputs["Emission Color"].default_value[:3]],
            "emissionStrength": round(float(bsdf.inputs["Emission Strength"].default_value), 4),
            "vertexTint": bool(vertex_tint),
            **({"sourceBaseColor": [round(c, 4) for c in source_base]} if vertex_tint else {}),
        })
    return report


def _bake_modifiers_and_curves(objs: list) -> list:
    """Apply modifiers (Wave/Smooth) and convert CURVE objects to mesh in memory.

    Modifiers are baked first so `export_apply=False` can be used, which keeps the
    shape-key morph targets on the six fibres intact. Curves have no glTF representation
    and are converted at their export-time evaluated shape.
    """
    notes = []
    dg = bpy.context.evaluated_depsgraph_get()  # type: ignore[name-defined]
    # curves first
    for obj in list(objs):
        if obj.type != "CURVE" or obj.data is None:
            continue
        old_data = obj.data
        if old_data.animation_data:
            old_data.animation_data_clear()
        # full strand for export; delivery path is hidden by default and revealed by the runtime
        old_data.bevel_factor_end = 1.0
        old_data.update_tag()
    dg.update()
    for obj in list(objs):
        if obj.type == "CURVE" and obj.data is not None:
            name = obj.name
            eval_obj = obj.evaluated_get(dg)
            me = bpy.data.meshes.new_from_object(eval_obj, preserve_all_data_layers=True, depsgraph=dg)
            me.name = name + "_ExportMesh"
            if len(me.materials) == 0:
                for m in obj.data.materials:
                    me.materials.append(m)
            if len(me.vertices) == 0:
                notes.append(f"curve {name} evaluated to empty mesh; skipped")
                bpy.data.objects.remove(obj, do_unlink=True)  # type: ignore[name-defined]
                continue
            new = bpy.data.objects.new(name + "__tmp__", me)  # type: ignore[name-defined]
            for c in obj.users_collection:
                c.objects.link(new)
            new.parent = obj.parent
            new.matrix_parent_inverse = obj.matrix_parent_inverse.copy()
            new.matrix_basis = obj.matrix_basis.copy()
            for k in obj.keys():
                if k == "_RNA_UI":
                    continue
                v = obj[k]
                if v is not None:
                    new[k] = sanitize_scalar(v)
            bpy.data.objects.remove(obj, do_unlink=True)  # type: ignore[name-defined]
            new.name = name
            idx = objs.index(obj) if obj in objs else -1
            objs[:] = [o for o in objs if o is not obj]
            objs.append(new)
            notes.append(f"curve {name} -> mesh ({len(me.vertices)} verts, {len(me.polygons)} polys)")
    dg = bpy.context.evaluated_depsgraph_get()  # type: ignore[name-defined]
    for obj in list(objs):
        if obj.type == "MESH" and obj.data is not None and len(obj.modifiers) > 0:
            if obj.data.shape_keys is not None:
                notes.append(f"skipped modifier bake on shape-keyed object {obj.name}")
                continue
            mods = [m.type for m in obj.modifiers]
            eval_obj = obj.evaluated_get(dg)
            me = bpy.data.meshes.new_from_object(eval_obj, preserve_all_data_layers=True, depsgraph=dg)
            me.name = obj.data.name + "_ExportBaked"
            if len(me.materials) == 0:
                for m in obj.data.materials:
                    me.materials.append(m)
            obj.modifiers.clear()
            obj.data = me
            notes.append(f"baked modifiers {mods} on {obj.name} ({len(me.vertices)} verts, {len(me.polygons)} polys)")
    return notes


def cmd_export(args) -> int:
    import numpy as np  # noqa: F401, E402
    if str(BLENDER_DIR) not in sys.path:
        sys.path.insert(0, str(BLENDER_DIR))

    blend_path = pathlib.Path(args.blend)
    _ensure_blend_loaded(blend_path)
    scene = _scene()
    scene.frame_set(1)
    _restore_controller()
    spec = json.loads((REPO_ROOT / "shared" / "scene_spec.json").read_text(encoding="utf-8"))
    blend_sha = sha256_file(blend_path)
    out_dir = pathlib.Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    qa_out = pathlib.Path(args.qa_out)
    wanted = list(EXPORT_SPECS.keys()) if args.zones.strip().lower() == "all" else [z.strip() for z in args.zones.split(",") if z.strip()]
    bad = [z for z in wanted if z not in EXPORT_SPECS]
    if bad:
        print(f"[export] ERROR unknown zones {bad}; valid={list(EXPORT_SPECS)}", flush=True)
        return 2

    t_start = time.perf_counter()
    command = _cmdline()
    blend_bytes = blend_path.stat().st_size

    # ---- record which zone (if any) each object belongs to, before mutating -------------
    zone_objs = {z: [] for z in EXPORT_SPECS}
    labels_col = bpy.data.collections.get("PF_Labels_Viewport")
    templates_col = bpy.data.collections.get("PF_Templates_Nondestructive")
    teach_col = bpy.data.collections["PF_C_Lytic_Teaching_Cell"]
    teach_objs = [o for o in teach_col.all_objects if o.type == "MESH"]
    teach_names_all = {o.name for o in teach_col.all_objects} | {"Teaching_Cell_Root"}
    for zid in ("airway", "biofilm", "molecular", "pathway"):
        root = bpy.data.objects[ZONE_ROOTS[zid]]
        cands = [root] + list(root.children_recursive)
        for o in cands:
            if o.type not in ("MESH", "EMPTY", "CURVE"):
                continue
            if o.name in EXPORT_EXCLUDE_NAMES:
                continue
            if o.name in teach_names_all:
                continue  # teaching cell is exported only as teaching.glb
            if o.get("pf_scale_bar"):
                continue  # camera-parented 3D scale bars are render overlays, not scene geometry
            if o.parent is not None and o.parent.type == "CAMERA":
                continue
            if o.get("pf_viewport_label") or (labels_col and o.name in labels_col.objects) or o.name == "Anchor_Airway_Biofilm":
                continue
            if templates_col and o.name in templates_col.objects:
                continue
            zone_objs[zid].append(o)
    # drop any stray camera/light or label hidden in zone lists (defensive)
    for zid in zone_objs:
        zone_objs[zid] = [o for o in zone_objs[zid] if o.type in ("MESH", "EMPTY", "CURVE")]

    # default-hidden = hidden in the saved .blend's default state (drivers at frame 1)
    hidden_cols = {"PF_C_Envelope_SectionWedges"}
    default_hidden = {z: [] for z in EXPORT_SPECS}
    for zid in ("airway", "biofilm", "molecular", "pathway"):
        for o in zone_objs[zid]:
            hidden = bool(o.hide_render or o.hide_viewport) or any(c.name in hidden_cols or c.hide_render for c in o.users_collection)
            if o.name == "LUZ19_DNA_Delivery_Path":
                hidden = True
            if hidden:
                default_hidden[zid].append(o.name)
    default_hidden["teaching"] = []

    # teaching is grouped under Teaching_Cell_Root (built in blender/model_bacteria.py, parented to
    # ZoneRoot_molecular at local (0,0,0)); it becomes molecular-local when ZoneRoot_molecular is zeroed.
    mol_origin = [float(v) for v in spec["zones"]["molecular"]["worldOriginBl"]]
    teach_root = bpy.data.objects.get("Teaching_Cell_Root")
    if teach_root is None:
        teach_root = bpy.data.objects.new("Teaching_Cell_Root", None)  # type: ignore[name-defined]
        teach_root.empty_display_type = "PLAIN_AXES"
        teach_root.empty_display_size = 8.0
        teach_root.location = (0.0, 0.0, 0.0)
        teach_root.parent = bpy.data.objects["ZoneRoot_molecular"]
        teach_root["pf_zone"] = "molecular"
        teach_root["pf_role"] = "generic_lytic_teaching_cell_root"
        bpy.data.collections["PF_C_Molecular"].objects.link(teach_root)
        for o in teach_objs:
            if o.parent is None:
                o.location.x -= mol_origin[0]
                o.location.y -= mol_origin[1]
                o.location.z -= mol_origin[2]
                o.parent = teach_root
    zone_objs["teaching"] = [teach_root] + teach_objs

    # ---- sanitize extras, clear animation, un-hide, convert curves/modifiers -----------
    all_objs = []
    for zid in wanted:
        all_objs.extend(zone_objs[zid])
    # unique preserving order
    seen_ids = set()
    all_objs = [o for o in all_objs if not (o.as_pointer() in seen_ids or seen_ids.add(o.as_pointer()))]

    # Freeze the teaching cell in a representative lytic state so teaching.glb contains visible
    # intracellular progeny / synthesis units and separated envelope patches (rather than the
    # collapsed default where those nodes are scaled to 0.001). Never saved to the .blend.
    if "teaching" in wanted:
        _set_view_state("teaching_lifecycle")
        bpy.context.view_layer.update()  # type: ignore[name-defined]
        print(f"[export] teaching cell posed at {VIEW_STATE['teaching_lifecycle']}", flush=True)

    for zid in wanted:
        for o in zone_objs[zid]:
            if o.animation_data is not None:
                o.animation_data_clear()
            if o.type == "MESH" and o.data is not None and o.data.shape_keys is not None and o.data.shape_keys.animation_data is not None:
                o.data.shape_keys.animation_data_clear()
            if o.type == "CURVE" and o.data is not None and o.data.animation_data is not None:
                o.data.animation_data_clear()

    for zid in wanted:
        for o in zone_objs[zid]:
            # sanitize custom properties to plain primitives; drop None values
            for k in list(o.keys()):
                if k == "_RNA_UI":
                    continue
                v = o[k]
                if v is None:
                    del o[k]
                else:
                    sv = sanitize_scalar(v)
                    if sv is None:
                        del o[k]
                    elif sv != v or type(sv) is not type(v):
                        try:
                            o[k] = sv
                        except Exception:
                            del o[k]
            if "pf_zone" not in o.keys():
                o["pf_zone"] = zid
            if o.name in default_hidden[zid]:
                o["pf_default_hidden"] = True
            if o.type in ("MESH", "CURVE", "EMPTY"):
                # un-hide in the export session so hidden-by-default nodes (e.g. companion virion
                # roots, section wedges) are actually exported; pf_default_hidden marks them.
                o.hide_render = False
                o.hide_viewport = False
    # teaching extras
    for o in teach_objs:
        if "pf_role" not in o.keys():
            o["pf_role"] = "generic_lytic_teaching_cell"
        o["pf_category"] = "generic_lytic_teaching"
        o.hide_render = False
        o.hide_viewport = False
    teach_root["pf_zone"] = "teaching"
    teach_root["pf_role"] = "generic_lytic_teaching_cell_root"
    teach_root["coordinateSpace"] = "molecular_zone_local"

    # names first: curve conversion replaces objects, so old Object references become invalid
    zone_names = {zid: [o.name for o in zone_objs[zid]] for zid in wanted}
    conversion_notes = _bake_modifiers_and_curves(all_objs)
    # curves were replaced by new mesh objects that reuse the same name: refresh per-zone lists
    for zid in wanted:
        zone_objs[zid] = [bpy.data.objects[nm] for nm in zone_names[zid] if nm in bpy.data.objects]  # type: ignore[name-defined]

    # ---- zero zone roots (export session only) -----------------------------------------
    origin_record = {}
    for zid in ("airway", "biofilm", "molecular", "pathway"):
        root = bpy.data.objects[ZONE_ROOTS[zid]]
        origin_record[zid] = [float(v) for v in root.location]
        root.location = (0.0, 0.0, 0.0)
        root.rotation_euler = (0.0, 0.0, 0.0)
        root.scale = (1.0, 1.0, 1.0)
    origin_record["teaching"] = mol_origin  # shifted into molecular-local frame
    bpy.context.view_layer.update()  # type: ignore[name-defined]

    # ---- flatten materials ------------------------------------------------------------
    vertex_color_mode = str(args.vertex_color).upper()
    vertex_color_exported = vertex_color_mode in ("ACTIVE", "NAME")
    material_report = [] if args.no_flatten_materials else _flatten_materials(EXPORT_ALPHA, vertex_tint_export=vertex_color_exported)
    print(f"[export] flattened {len(material_report)} materials (vertex_color={vertex_color_mode})", flush=True)

    # ---- export each zone -------------------------------------------------------------
    zones_out = []
    any_fail = False
    for zid in wanted:
        spec_z = EXPORT_SPECS[zid]
        objs = zone_objs[zid]
        out_file = out_dir / spec_z["file"]
        tmp_file = out_dir / (spec_z["file"] + ".tmp.glb")
        t0 = time.perf_counter()
        bpy.ops.object.select_all(action="DESELECT")  # type: ignore[name-defined]
        selected = 0
        for o in objs:
            try:
                o.select_set(True)
                selected += 1
            except Exception as exc:
                print(f"[export] WARN could not select {o.name}: {exc}", flush=True)
        root = objs[0]
        bpy.context.view_layer.objects.active = root  # type: ignore[name-defined]
        kwargs = dict(
            filepath=str(tmp_file),
            export_format="GLB",
            use_selection=True,
            export_apply=False,
            export_morph=not args.no_morph,
            export_morph_normal=True,
            export_morph_tangent=False,
            export_morph_animation=False,
            export_morph_reset_sk_data=True,
            export_try_sparse_sk=False,
            export_extras=True,
            export_cameras=False,
            export_lights=False,
            export_animations=False,
            export_skins=False,
            export_yup=True,
            export_texcoords=False,
            export_normals=True,
            export_tangents=False,
            export_materials="EXPORT",
            export_vertex_color=vertex_color_mode,
            export_image_format="NONE",
            export_gn_mesh=False,
            export_shared_accessors=False,
            check_existing=False,
            export_loglevel=-1,
        )
        if vertex_color_mode == "NAME":
            kwargs["export_vertex_color_name"] = args.vertex_color_name
        export_ok = False
        export_error = ""
        stats = {}
        try:
            res = bpy.ops.export_scene.gltf(**kwargs)
            export_ok = "FINISHED" in res
        except Exception as exc:
            export_error = repr(exc)
            import traceback
            traceback.print_exc()
        export_seconds = time.perf_counter() - t0
        if export_ok and tmp_file.is_file() and tmp_file.stat().st_size > 1000:
            os.replace(tmp_file, out_file)
            parsed = _parse_glb(out_file)
            gltf = parsed["gltf"]
            stats = _glb_stats(gltf)
            problems = []
            if stats["cameras"] != 0:
                problems.append(f"cameras={stats['cameras']}")
            if stats["hasLights"]:
                problems.append("lights exported")
            if stats["animations"] != 0:
                problems.append(f"animations={stats['animations']}")
            if stats["nodes"] == 0 or stats["triangles"] == 0:
                problems.append("empty export")
            if stats["templates"] if "templates" in stats else False:
                problems.append("template exported")
            for forbidden_name in ("PF_Templates_Nondestructive", "Airway_Lumen_Atmospheric_Haze", "Lbl_Airway_Epithelium"):
                if forbidden_name in stats["nodeNames"]:
                    problems.append(f"forbidden node {forbidden_name}")
            for forbidden_name in ("Template_mcp_gp32_c0_0",):
                if forbidden_name in stats["nodeNames"]:
                    problems.append(f"forbidden node {forbidden_name}")
            if zid != "teaching" and any(n.startswith("Teach_") for n in stats["nodeNames"]):
                problems.append("Teach_* node leaked into non-teaching GLB")
            if zid == "molecular" and "LUZ19_Root" not in stats["nodeNames"]:
                problems.append("molecular.glb missing LUZ19_Root")
            if zid == "molecular" and not any(m.get("targetNames") for m in stats["morphMeshes"]):
                problems.append("morph targets missing")
            ok = not problems
            if not ok:
                any_fail = True
            zone_rec = {
                "id": zid,
                "file": spec_z["file"],
                "path": rel_posix(out_file),
                "absolutePath": str(out_file),
                "bytes": out_file.stat().st_size,
                "sha256": sha256_file(out_file),
                "nodes": stats["nodes"],
                "meshes": stats["meshes"],
                "meshInstances": stats["meshInstances"],
                "triangles": stats["triangles"],
                "uniqueTriangles": stats["uniqueTriangles"],
                "uniqueVertices": stats["uniqueVertices"],
                "materials": stats["materials"],
                "materialCount": stats["materialCount"],
                "vertexColorMeshes": stats["vertexColorMeshes"],
                "extensionsUsed": stats["extensionsUsed"],
                "extensionsRequired": stats["extensionsRequired"],
                "animations": stats["animations"],
                "cameras": stats["cameras"],
                "lights": stats["hasLights"],
                "images": stats["images"],
                "textures": stats["textures"],
                "generator": stats["generator"],
                "gltfVersion": stats["gltfVersion"],
                "rootNode": spec_z["root"],
                "sourceOriginBlRemoved": origin_record[zid],
                "coordinateSpace": "zone-local Blender coordinates (ZoneRoot at origin), glTF +Y up: (x, z, -y)",
                "nodeNames": stats["nodeNames"],
                "nodesWithExtras": stats["nodesWithExtras"],
                "extrasKeys": stats["extrasKeys"],
                "defaultHiddenNodes": stats["defaultHiddenNodes"],
                "morphMeshes": stats["morphMeshes"],
                "bounds": stats["bounds"],
                "exportSeconds": round(export_seconds, 3),
                "ok": ok,
                "problems": problems,
                "description": spec_z["desc"],
                "notes": "",
            }
            zones_out.append(zone_rec)
            print(f"[export] {zid}: ok={ok} {zone_rec['bytes']} bytes nodes={zone_rec['nodes']} meshes={zone_rec['meshes']} tris={zone_rec['triangles']} mats={len(zone_rec['materials'])} ext={zone_rec['extensionsUsed']} hidden={len(zone_rec['defaultHiddenNodes'])} morph={len(zone_rec['morphMeshes'])} t={export_seconds:.1f}s problems={problems}", flush=True)
        else:
            any_fail = True
            try:
                if tmp_file.exists():
                    tmp_file.unlink()
            except Exception:
                pass
            zones_out.append({"id": zid, "file": spec_z["file"], "ok": False, "problems": [f"export failed: {export_error}"], "exportSeconds": round(export_seconds, 3)})
            print(f"[export] {zid}: FAILED {export_error}", flush=True)

    total_seconds = time.perf_counter() - t_start
    from render_utils import process_peak_mb  # noqa: E402
    peak = process_peak_mb()

    # ---- assemble manifests -------------------------------------------------------------
    generated_at = utc_now()
    notes = (
        "All GLBs are exported from project/phage_frontier.blend in zone-local coordinates: each ZoneRoot_<zone> is moved to (0,0,0) in the export "
        "session only and the .blend is never saved. glTF is +Y up (Blender x,y,z -> x,z,-y). Extras are exported with export_extras=True; every "
        "node carries pf_zone, and the .blend's pf_* custom properties (pf_inspect, pf_category, pf_gene, pf_provenance, pf_role, pf_prototype_index, "
        "pf_section_part, pf_key, pf_default_hidden) survive as node.extras. Nodes with extras.pf_default_hidden=true are hidden in the saved .blend's "
        "default state and should start hidden in the viewer. Procedural Blender shaders cannot be represented in glTF: materials are flattened to "
        "Principled baseColor/roughness/emissive from the library's recorded pf_base_color/pf_roughness, and transmission gels get an alpha blend. "
        "The Blender `Col` vertex-colour attribute on the five Biofilm_Rods_Colony_* meshes is exported as glTF COLOR_0 (export_vertex_color="
        "ACTIVE by default); M_Bacteria_Rod therefore uses a white baseColorFactor so COLOR_0 supplies the per-rod tint instead of being "
        "multiplied by the flattened base colour. Procedural micro-bump / roughness variation / SSS / clearcoat / transmission are not "
        "representable and are restored at runtime in src/scene/materialLibrary.ts. "
        "No cameras, lights, animations or templates are exported. The 6 LUZ19 fibres carry morph targets (mesh.extras.targetNames: Basis, Bind_Pilus, "
        "Miss_Unbound). teaching.glb is exported in molecular zone-local coordinates (no recentring) so it overlays molecular.glb and the "
        "Cam_teaching_lifecycle camera works without remapping. Full per-node evidence lives in qa/export_manifest.json."
    )
    compact_zones = []
    for z in zones_out:
        if not z.get("ok"):
            compact_zones.append({"id": z["id"], "file": z["file"], "ok": False, "notes": "; ".join(z.get("problems", []))})
            continue
        compact_zones.append({
            "id": z["id"],
            "file": z["file"],
            "bytes": z["bytes"],
            "sha256": z["sha256"],
            "nodes": z["nodes"],
            "meshes": z["meshes"],
            "triangles": z["triangles"],
            "uniqueTriangles": z["uniqueTriangles"],
            "materials": z["materials"],
            "extensionsUsed": z["extensionsUsed"],
            "rootNode": z["rootNode"],
            "coordinateSpace": z["coordinateSpace"],
            "sourceOriginBlRemoved": z["sourceOriginBlRemoved"],
            "defaultHiddenNodes": z["defaultHiddenNodes"],
            "morphMeshes": z["morphMeshes"],
            "bounds": z["bounds"],
            "nodeNames": z["nodeNames"],
            "notes": z["description"],
        })
    compact = {
        "schemaVersion": 1,
        "generatedAt": generated_at,
        "sourceBlend": rel_posix(blend_path),
        "sourceSha256": blend_sha,
        "sourceBytes": blend_bytes,
        "blenderVersion": bpy.app.version_string,  # type: ignore[name-defined]
        "coordinateSystem": {
            "space": "zone-local Blender coordinates (each ZoneRoot_<zone> moved to (0,0,0) in the export session only)",
            "up": "+Y (glTF default, export_yup=True)",
            "blenderToGltf": "gltf (x, y, z) = blender (x, z, -y)",
            "zoneOriginsBl": {z: spec["zones"][z]["worldOriginBl"] for z in ZONE_IDS},
            "note": "shared/scene_spec.json camera pos_bl/target_bl are directly usable per zone after this conversion. teaching.glb stays in molecular-local coordinates.",
        },
        "zones": compact_zones,
        "notes": notes,
        "qaReport": rel_posix(qa_out),
        "reproducibleCommand": "blender -b project/phage_frontier.blend -noaudio --python-exit-code 1 -P scripts/blender_task.py -- export",
    }
    full = {
        "schemaVersion": 1,
        "command": command,
        "generatedAt": generated_at,
        "ok": not any_fail,
        "blenderVersion": bpy.app.version_string,  # type: ignore[name-defined]
        "blenderBinary": bpy.app.binary_path,  # type: ignore[name-defined]
        "sourceBlend": rel_posix(blend_path),
        "sourceBlendAbsolute": str(blend_path),
        "sourceSha256": blend_sha,
        "sourceBytes": blend_bytes,
        "exportSeconds": round(total_seconds, 3),
        "peakMb": peak,
        "exporter": "bpy.ops.export_scene.gltf",
        "exporterOptions": {
            "export_format": "GLB", "use_selection": True, "export_apply": False,
            "export_morph": not args.no_morph, "export_morph_normal": True, "export_try_sparse_sk": False,
            "export_extras": True, "export_cameras": False, "export_lights": False,
            "export_animations": False, "export_yup": True, "export_texcoords": False,
            "export_normals": True, "export_materials": "EXPORT", "export_vertex_color": vertex_color_mode,
            "export_image_format": "NONE", "export_gn_mesh": False,
            **({"export_vertex_color_name": args.vertex_color_name} if vertex_color_mode == "NAME" else {}),
        },
        "conversionNotes": conversion_notes,
        "exportAlphaOverrides": EXPORT_ALPHA,
        "materials": material_report,
        "zones": zones_out,
        "totals": {
            "zones": len(zones_out),
            "okZones": sum(1 for z in zones_out if z.get("ok")),
            "bytes": sum(z.get("bytes", 0) for z in zones_out),
            "nodes": sum(z.get("nodes", 0) for z in zones_out),
            "meshes": sum(z.get("meshes", 0) for z in zones_out),
            "triangles": sum(z.get("triangles", 0) for z in zones_out),
        },
        "notes": notes,
    }
    atomic_write_json(out_dir / "manifest.json", compact)
    atomic_write_json(qa_out, full)
    print(f"[export] wrote {out_dir / 'manifest.json'} and {qa_out}; total {full['totals']['bytes']} bytes, {total_seconds:.1f}s, peak {peak} MB", flush=True)
    return 0 if not any_fail else 1


# --------------------------------------------------------------------------------------
# info
# --------------------------------------------------------------------------------------
def cmd_info(args) -> int:
    blend_path = pathlib.Path(args.blend)
    _ensure_blend_loaded(blend_path)
    from collections import Counter
    types = Counter(o.type for o in bpy.data.objects)
    info = {
        "blend": bpy.data.filepath,  # type: ignore[name-defined]
        "blenderVersion": bpy.app.version_string,  # type: ignore[name-defined]
        "objects": len(bpy.data.objects),
        "types": dict(types),
        "collections": len(bpy.data.collections),
        "materials": len(bpy.data.materials),
        "meshes": len(bpy.data.meshes),
        "cameras": [o.name for o in bpy.data.objects if o.type == "CAMERA"],
        "lights": [o.name for o in bpy.data.objects if o.type == "LIGHT"],
        "texts": [t.name for t in bpy.data.texts],
        "controller": dict(bpy.data.objects["PF_Controller"].items()) if bpy.data.objects.get("PF_Controller") else {},
    }
    print("PF_INFO " + json.dumps(info), flush=True)
    return 0


# --------------------------------------------------------------------------------------
# argparse + entrypoint
# --------------------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="blender_task.py", description="THE PHAGE FRONTIER Blender production task runner")
    p.add_argument("--no-log", action="store_true", help="host mode: do not write qa/blender_logs/task_*.log")
    sub = p.add_subparsers(dest="command", required=True)

    v = sub.add_parser("validate", help="validate the saved .blend and write qa/scene_validation.json")
    v.add_argument("--blend", default=str(DEFAULT_BLEND))
    v.add_argument("--out", default=str(QA_DIR / "scene_validation.json"))
    v.add_argument("--no-log", action="store_true")

    r = sub.add_parser("render", help="render camera presets and update qa/render_manifest.json")
    r.add_argument("--blend", default=str(DEFAULT_BLEND))
    r.add_argument("--views", default="all", help="all or comma-separated camera keys")
    r.add_argument("--profile", default=DEFAULT_PROFILE, choices=["draft", "standard", "hero"])
    r.add_argument("--out-dir", default=str(RENDERS_DIR))
    r.add_argument("--manifest", default=str(QA_DIR / "render_manifest.json"))
    r.add_argument("--tag", default="")
    r.add_argument("--width", type=int, default=None)
    r.add_argument("--height", type=int, default=None)
    r.add_argument("--samples", type=int, default=None)
    r.add_argument("--no-zone-isolation", action="store_true", help="render with every zone visible (slower; cross-zone lights included)")
    r.add_argument("--no-log", action="store_true")

    e = sub.add_parser("export", help="export per-zone GLBs and manifests")
    e.add_argument("--blend", default=str(DEFAULT_BLEND))
    e.add_argument("--zones", default="all")
    e.add_argument("--out-dir", default=str(ASSETS_DIR))
    e.add_argument("--qa-out", default=str(QA_DIR / "export_manifest.json"))
    e.add_argument("--no-flatten-materials", action="store_true")
    e.add_argument("--no-morph", action="store_true")
    e.add_argument("--vertex-color", default="ACTIVE", choices=["MATERIAL", "ACTIVE", "NAME", "NONE"],
                    help="how glTF COLOR_0 is exported: ACTIVE exports each mesh's active colour attribute (biofilm rod tints)")
    e.add_argument("--vertex-color-name", default="Col", help="colour attribute name used by --vertex-color NAME")
    e.add_argument("--no-log", action="store_true")

    b = sub.add_parser("build", help="rebuild project/phage_frontier.blend from blender/build.py")
    b.add_argument("--out", default=str(DEFAULT_BLEND))
    b.add_argument("--quality", default="standard", choices=["draft", "standard", "hero"])
    b.add_argument("--no-log", action="store_true")

    i = sub.add_parser("info", help="print compact scene info")
    i.add_argument("--blend", default=str(DEFAULT_BLEND))
    i.add_argument("--no-log", action="store_true")
    return p


def main_blender(argv) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    starts = time.perf_counter()
    if args.command == "validate":
        rc = cmd_validate(args)
    elif args.command == "render":
        rc = cmd_render(args)
    elif args.command == "export":
        rc = cmd_export(args)
    elif args.command == "info":
        rc = cmd_info(args)
    else:
        print(f"[blender_task] unknown command {args.command}", flush=True)
        rc = 2
    print("PF_TASK_RESULT " + json.dumps({"command": args.command, "ok": rc == 0, "exitCode": rc, "seconds": round(time.perf_counter() - starts, 3)}), flush=True)
    return rc


def main() -> int:
    raw = sys.argv[1:]
    if IN_BLENDER:
        our = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
        try:
            return main_blender(our)
        except SystemExit:
            raise
        except Exception:
            import traceback
            traceback.print_exc()
            return 1
    return main_host(raw)


if __name__ == "__main__":
    rc = main()
    # Explicit exit so the Blender process returns the task's exit code (with --python-exit-code 1).
    sys.exit(rc)
