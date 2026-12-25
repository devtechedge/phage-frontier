#!/usr/bin/env python3
"""Remove text/EXIF metadata from public PNGs while preserving every pixel.

Blender writes the absolute source .blend path into PNG text chunks. This
script decodes each PNG to raw pixels, rebuilds a clean image, verifies the
pixel bytes are unchanged, and writes a JSON report. It is intentionally
run only on public output folders (renders/, docs/screenshots/, qa/).
"""
from __future__ import annotations

import json
import pathlib
import sys

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[1]
TARGETS = [
    ROOT / "renders",
    ROOT / "docs" / "screenshots",
    ROOT / "qa" / "visual_refinement",
]


def main() -> int:
    records = []
    changed = 0
    for target in TARGETS:
        if not target.exists():
            continue
        for path in sorted(target.rglob("*.png")):
            image = Image.open(path)
            image.load()
            before_pixels = image.tobytes()
            mode, size = image.mode, image.size
            before_text_keys = sorted(k for k in image.info if isinstance(k, str) and k not in ("dpi", "gamma", "srgb", "icc_profile"))
            clean = Image.frombytes(mode, size, before_pixels)
            clean.save(path, format="PNG", optimize=True)
            after = Image.open(path)
            after.load()
            pixels_ok = after.tobytes() == before_pixels and after.size == size and after.mode == mode
            after_text_keys = sorted(k for k in after.info if isinstance(k, str) and k not in ("dpi", "gamma", "srgb", "icc_profile"))
            if not pixels_ok:
                print(f"PIXEL MISMATCH: {path}", file=sys.stderr)
                return 1
            touched = bool(before_text_keys or after_text_keys) or path.stat().st_size != len(before_pixels)
            if before_text_keys:
                changed += 1
            records.append({
                "path": path.resolve().relative_to(ROOT.resolve()).as_posix(),
                "width": size[0],
                "height": size[1],
                "mode": mode,
                "beforeTextKeys": before_text_keys,
                "afterTextKeys": after_text_keys,
                "pixelsUnchanged": pixels_ok,
                "bytes": path.stat().st_size,
                "stripped": bool(before_text_keys),
            })
            _ = touched
    out = ROOT / "qa" / "visual_refinement" / "png_metadata_strip.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"ok": True, "files": len(records), "stripped": changed, "records": records}, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "files": len(records), "stripped": changed}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
