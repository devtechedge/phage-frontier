"""Render a dedicated mucosal/plaque close-up from the native Blender project.

Usage (inside Blender):
  blender.exe -b project/phage_frontier.blend -noaudio --python-exit-code 1 \
    -P scripts/render_airway_closeup.py -- --profile standard \
    --out renders/closeups/airway_mucosa.png

The camera is created in memory only; the .blend is never saved.
"""
from __future__ import annotations

import argparse
import pathlib
import sys

import bpy
from mathutils import Vector

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "blender"))
import config as C  # noqa: E402
from model_airway import PLAQUE_THETA, PLAQUE_X, _mucus_top_point  # noqa: E402
from render_utils import render_safe_still  # noqa: E402


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", default="standard", choices=["draft", "standard", "hero"])
    parser.add_argument("--out", default="renders/closeups/airway_mucosa.png")
    args = parser.parse_args(argv)

    scene = bpy.context.scene
    for marker in scene.timeline_markers:
        marker.camera = None
    scene.frame_set(1)

    p, n = _mucus_top_point(PLAQUE_X, PLAQUE_THETA)
    p = Vector((float(p[0]), float(p[1]), float(p[2])))
    normal = Vector((float(n[0]), float(n[1]), float(n[2])))
    # A close, slightly oblique view that keeps the plaque, mucus ridges, cilia
    # fringe and the layered cut edge in one plate.
    camera_pos = p + normal * 19.5 + Vector((4.0, 0.0, 0.0))
    camera_data = bpy.data.cameras.new("Cam_airway_mucosa")
    camera_data.lens = 60.0
    camera_data.sensor_fit = "VERTICAL"
    camera_data.sensor_height = 24.0
    camera_data.clip_start = 0.05
    camera_data.clip_end = 50000.0
    camera_data.dof.use_dof = True
    camera_data.dof.focus_distance = (p - camera_pos).length
    camera_data.dof.aperture_fstop = 8.0
    camera = bpy.data.objects.new("Cam_airway_mucosa", camera_data)
    bpy.data.collections[C.COLLS["lights_cams"]].objects.link(camera)
    camera.location = camera_pos
    camera.rotation_euler = (p - camera_pos).to_track_quat("-Z", "Y").to_euler()

    profile = C.QUALITY_PROFILES[args.profile]
    out = (ROOT / args.out).resolve()
    info = render_safe_still(scene, camera, out, profile)
    print("AIRWAY_CLOSEUP", info, flush=True)
    return 0 if info.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
