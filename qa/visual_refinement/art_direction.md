# Art Direction - THE PHAGE FRONTIER Visual Refinement

## North star

An award-winning biomedical documentary frame: wet human tissue, a living
bacterial community, and a protein assembly that rewards close looking. The
interface stays a restrained scientific observatory; the 3D specimen carries the
emotional weight.

## Palette

- Airway tissue: rose, warm ochre, deep mucosal red, soft ivory speculars.
- Bacterial rods: muted olive, slate-teal and sage, with per-cell luminance
  variation; never a uniform swimming-pool green.
- EPS matrix: translucent hydrated olive-grey, with warm transmission at thin
  edges and darker pools where thickness accumulates.
- Type IV pili: pale warm grey, slender, flexible.
- Flagella: darker, finer, separate from type IV pili.
- LUZ19 capsid: mineral ice / chalk blue-green with cream gp48/gp47 decoration
  knobs; portal/adaptor: warm amber and clay; core: rose and coral; nozzle:
  cool blue-teal; channel: deep teal; fibres: warm chalk with a slightly darker
  distal binding domain; DNA: restrained amber.
- Background: deep neutral blue-black; no neon, no cyberpunk glow, no orange
  haze over everything.

## Material language

- Wet tissue: low-to-mid roughness, restrained coat, warm subsurface, broad
  soft highlight, no plastic mirror.
- Mucus: translucent hydrated gel with uneven thickness and local thinning;
  not a flat opaque slab and not glass.
- Outer membrane: fine, irregular LPS/porin relief; rougher than mucus, with
  local gloss variation.
- EPS: alpha-blended or transmitted gel with lower opacity at thin bridges,
  thicker pooled collars, and clear channels; do not make every surface equally
  transparent.
- Protein capsid: mineral/chalk matte with soft broad highlight and very subtle
  clearcoat, fine scale breakup, no pearl or bead finish.
- Ferritin-like/pebble finish is explicitly rejected.
- DNA: thin warm strand, modest emission, never a glowing neon cable.

## Geometry language

- LUZ19: full heavy-atom-derived molecular surfaces per prototype; instance
  transforms and assembly positions preserved from the validated CA-defined
  transforms. Group identities remain separate and selectable.
- Bacteria: spherocylinders with natural variation; no inflated beads. Shared
  instanced meshes, not thousands of unique high-poly rods.
- Biofilm: designed heterogeneity from interconnecting strands, sheets,
  bridges, microcolony density variation and open channels. Structural shape
  comes from geometry; noise only supports material break-up.
- Airway: a readable curved bronchial cutaway with layered wall, ciliated
  lining, variable mucus blanket, and a prominent but localised bacterial
  plaque. A large black hole must not dominate the frame.

## Lighting

- Airway: broad warm key + gentle cool fill + rim on the wet lip; restrained
  lumen bounce; low-density haze only for depth.
- Biofilm: grazing warm key to describe rod curvature and EPS bridges, cool fill
  from behind, low internal glow; retain deep shadows between colonies.
- Molecular: sculptural cool key, warm bounce from the membrane, restrained
  rim; negative fill so protein surface topology reads without clipped
  highlights.
- Receptor docking: directional separation of virion, fibres, pili and
  envelope; avoid lighting two fibers identically so overlap stays legible.
- Pathway: clean studio key/fill; no blown-out white board.

## Camera craft

- One subject hierarchy per preset. For the portrait, the full capsid, portal,
  short tail and all six fibre trajectories must fit with safe margins; capsid
  about 30-45% of frame height; fibres frame rather than obscure the capsid.
- Receptor docking: full virion/pilus/outer-membrane relationship, no giant
  foreground cables; show engaged fibre tips at the docked state.
- Envelope cross-section: distinct outer membrane, periplasm/PG, inner
  membrane, ejected core channel and genome strand; no oversized drill.
- Airway: wide establishing shot with layered cutaway plus a separate mucosal
  close-up; the infection focus must be obvious but localised.
- Exploded: all LUZ19 layers readable against a quieter background; balanced
  composition.
- Keep scale bars and unit labels accurate per zone. Do not distort a scale bar
  to compensate for an exaggerated structure; label the structure instead.

## Browser look-development

- Centralised material library by GLB material name and node extras. Prefer
  MeshPhysicalMaterial for meaningful clearcoat/sheen/transmission and keep
  materials shared.
- Preserve `COLOR_0` per-rod tints on the biofilm if the exporter emits them.
- Do not fake textures that the geometry cannot support; document what glTF
  cannot carry.
- Keep the observatory shell, theme toggle, evidence drawer, deterministic
  controls and mobile layout intact.

## Prohibited shortcuts

- No neon outlines on all objects.
- No random noise substituting for form.
- No heavy bloom, chromatic aberration, lens dirt or fake fog.
- No uniformly glossy ceramic/pearl proteins or sausage bacteria.
- No floating geometry, clipped primary subjects, or labels covering the
  biological subject at its preset.
- No invented anatomy or unsupported mechanism; no T4 sheath, no bacterium
  attacking human cells, no doses or protocols.
- No claiming "photorealistic", "atomistic" or "molecular surface" unless the
  actual final images and method support it.
