# Assets

This project uses **no downloaded 3D models, stock textures, HDRIs or external images**.
Every visible surface is authored procedurally in `blender/materials.py` and `blender/model_*.py`,
or derived from CC0 cryo-EM coordinates as documented in `ASSET_LICENSES.md`.

- `textures/` is intentionally empty: the Blender materials are procedural node graphs. glTF cannot
  carry those node graphs, so the web export flattens them to Principled base colour, roughness and
  emission values; the Three.js viewer adds runtime lighting.
- Font files are self-hosted under `public/fonts/` with their OFL licence texts beside them.
- The only external scientific inputs are the RCSB PDB coordinate archives listed in
  `ASSET_LICENSES.md`; their derived geometry is rebuilt by `scripts/blender_task.py build` and
  `scripts/blender_task.py export`.

`manifest.json` records the asset policy in machine-readable form.
