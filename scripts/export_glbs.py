#!/usr/bin/env python3
"""Convenience alias for the GLB export step of THE PHAGE FRONTIER.

    python scripts/export_glbs.py [options]

is exactly equivalent to

    python scripts/blender_task.py export [options]

It re-executes Blender 5.3.1 headlessly (see scripts/blender_task.py) and writes:
  public/assets/airway.glb, biofilm.glb, molecular.glb, pathway.glb, teaching.glb
  public/assets/manifest.json
  qa/export_manifest.json
The project/phage_frontier.blend file is never modified by the export.
"""
import pathlib
import subprocess
import sys


def main() -> int:
    here = pathlib.Path(__file__).resolve().parent
    cmd = [sys.executable, str(here / "blender_task.py"), "export"] + sys.argv[1:]
    return subprocess.call(cmd)


if __name__ == "__main__":
    sys.exit(main())
