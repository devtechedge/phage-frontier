#!/usr/bin/env python3
"""Validate animation storyboard keyframes before/after encoding.

Checks every animation/keyframes/frame_*.png is present, 1280x720, non-blank
(luminance standard deviation above a floor), and that the storyboard is not a
single repeated frame. Writes animation/frames_validation.json.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys

from PIL import Image, ImageStat

ROOT = pathlib.Path(__file__).resolve().parents[1]
FRAMES_DIR = ROOT / "animation" / "keyframes"
OUT = ROOT / "animation" / "frames_validation.json"


def main() -> int:
    files = sorted(FRAMES_DIR.glob("frame_*.png"))
    records = []
    hashes = set()
    failures = []
    for path in files:
        data = path.read_bytes()
        image = Image.open(path).convert("RGB")
        stat = ImageStat.Stat(image)
        mean = sum(stat.mean) / 3.0
        std = (sum(v * v for v in stat.stddev) / 3.0) ** 0.5
        digest = hashlib.sha256(image.tobytes()).hexdigest()
        hashes.add(digest)
        ok = image.size == (1280, 720) and len(data) > 20_000 and std > 8.0
        if not ok:
            failures.append(f"{path.name}: size={image.size} bytes={len(data)} std={std:.2f}")
        records.append(
            {
                "file": path.name,
                "width": image.width,
                "height": image.height,
                "bytes": len(data),
                "pixelMean": round(mean, 3),
                "pixelStd": round(std, 3),
                "sha256": digest,
                "ok": ok,
            }
        )
    if len(files) < 10:
        failures.append(f"expected at least 10 keyframes, found {len(files)}")
    if len(hashes) < 8:
        failures.append(f"expected at least 8 distinct frames, found {len(hashes)}")
    report = {
        "ok": not failures,
        "frameCount": len(files),
        "distinctFrameCount": len(hashes),
        "failures": failures,
        "frames": records,
    }
    OUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("ok", "frameCount", "distinctFrameCount", "failures")}, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
