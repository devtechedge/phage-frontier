#!/usr/bin/env python3
"""Encode animation/keyframes/frame_*.png into a short MP4 and WebM film."""
from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
FRAMES = ROOT / "animation" / "keyframes"
OUT_MP4 = ROOT / "animation" / "phage_frontier_film.mp4"
OUT_WEBM = ROOT / "animation" / "phage_frontier_film.webm"


def main() -> int:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        print("ffmpeg not found on PATH", file=sys.stderr)
        return 1
    frames = sorted(FRAMES.glob("frame_*.png"))
    if not frames:
        print(f"no frames in {FRAMES}; run scripts/capture-web-film.mjs first", file=sys.stderr)
        return 1
    pattern = str(FRAMES / "frame_%03d.png")
    # Hold each storyboard keyframe for one second (20 frames -> 20 s film).
    base = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-framerate", "1", "-i", pattern]
    mp4_cmd = base + [
        "-vf", "fps=24,format=yuv420p",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-movflags", "+faststart",
        str(OUT_MP4),
    ]
    webm_cmd = base + [
        "-vf", "fps=24",
        "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "34", "-row-mt", "1",
        str(OUT_WEBM),
    ]
    for label, cmd in (("mp4", mp4_cmd), ("webm", webm_cmd)):
        print("encoding", label, "...", flush=True)
        subprocess.run(cmd, check=True)
    meta = {
        "frames": len(frames),
        "fpsSource": 1,
        "fpsOutput": 24,
        "durationSeconds": len(frames),
        "mp4": {"file": OUT_MP4.name, "bytes": OUT_MP4.stat().st_size},
        "webm": {"file": OUT_WEBM.name, "bytes": OUT_WEBM.stat().st_size},
    }
    (ROOT / "animation" / "film.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(json.dumps(meta, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
