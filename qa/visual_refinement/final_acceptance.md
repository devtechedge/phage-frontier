# Final Acceptance Report - THE PHAGE FRONTIER Visual Refinement

> **Post-merge status note (26 Dec 2026):** PR #1 has since been merged into `main` (`b424b22`, CI run `51833357658` success) and deployed. A post-merge closeout pass on `main` updated the blend SHA and verification numbers - see the Post-Merge Closeout Addendum at the end of this file.

- **Branch:** `refine/phage-frontier-visual-quality` (base `main` = `6a0f6aa`),
  pushed to `origin`. Commits: `669f0ce` (scene), `db14416` (web), `c57c61e`
  (science), `f363616` (qa), `c781ff0` (docs). A final docs-only commit records
  this acceptance line; `git log -1` on the branch gives the exact HEAD.
- **Final canonical `.blend`:** `project/phage_frontier.blend`, 53,079,050 bytes,
  SHA-256 `57ae597cdae7a05d7d79311176b8cad9e45e4ff0525902c16f60f1670a70de43`
  (rebuilt 2026-12-25 22:15 IST with Blender 5.3.1 native ARM64).
- **Status of `main` / production:** not merged, not force-pushed. The live
  deployment `https://phage-frontier.vercel.app` still serves the baseline
  `main` build until the owner reviews and merges this branch.
- **Date of this report:** 2026-12-26 (IST).

## 1. How this verdict was reached

1. **Independent gate 1 (intermediate build).** A separate `visual-qa` reviewer
   inspected the intermediate refinement (blend `114ab2fc...`, 48.8 MB of GLBs)
   and returned **REJECT - 5.6/10** in `independent_qa_review.md`. That file is
   kept unchanged as the record of the gate it performed.
2. **Final pass.** The lead (with the GLM 5.4 Max session on ZCode) rebuilt the
   scene (`57ae597c`), re-rendered all 16 plates and the mucosa close-up from
   that build, recaptured all 15 browser screenshots and the 20-frame film,
   relaid out the therapeutic-pathway exhibit, tightened the cameras and web
   framing, and updated the evidence, privacy and QA artefacts.
3. **Final gate (this report).** After the work stopped mid-documentation, the
   task was continued in a new session on 2026-12-26. The final tree was
   re-verified deterministically (Section 2), then a **fresh reviewer** that
   authored none of these files inspected the final hero plates, standard
   plates, mucosa close-up and 11 browser captures through an image-capable
   read. That inspection was by a vision model, not a human creative director;
   the observations below are limited to what the images actually show.

## 2. Final artefacts and measured evidence (re-checked 2026-12-26)

| Artefact | Evidence |
|---|---|
| `project/phage_frontier.blend` | 53,079,050 bytes, SHA-256 `57ae597c...`; equals `qa/last_known_good/` copy |
| Blender validation | `qa/scene_validation.json`: `ok: true`, 52/52 checks, 0 failed, 0 warnings, same blend SHA |
| GLB export | `qa/export_manifest.json`: 5/5 zones, 49,976,428 bytes, 4,390,612 triangles, 1,054 nodes, 127 meshes; `sourceSha256` = `57ae597c...`; every zone byte size and SHA-256 re-hashed OK |
| GLB manifest | `node scripts/validate-manifest.mjs` -> `MANIFEST VALID (5 zones, 49976428 bytes)` |
| Hero renders | 8 x 1920x1080, Cycles CPU 64 spp + OIDN, 16:9, all `ok: true`, total 1,001.0 s |
| Standard renders | 8 x 1280x720, Cycles CPU 36 spp + OIDN, all `ok: true`, total 252.9 s |
| Mucosa close-up | `renders/closeups/airway_mucosa.png` 1280x720, 36 spp, 123.2 s, peak 1,486 MB |
| Render manifest | `qa/render_manifest.json`: 16/16 entries carry `blendSha256 = 57ae597c...`, `ok: true`, and byte sizes reconciled to the PNGs on disk after metadata stripping |
| Browser screenshots | `docs/screenshots/01..15-*.png` + `capture-report.json` (captured 2026-12-25T16:54:35Z from local production preview of this branch; all 5 GLBs loaded from `.glb` with final triangle counts; report bytes/SHA-256 reconciled) |
| Social preview | `docs/screenshots/social-preview.png` and `public/social-preview.png`: 1280x640, 696,739 bytes, SHA-256 `abea4f20...`, byte-identical |
| Film | `animation/phage_frontier_film.mp4` (1,407,995 B, H.264, 20 s, 1280x720, 24 fps) + `.webm`; `frames_validation.json` 20 frames, 20 distinct, `ok: true` |
| Typecheck | `bun run --bun typecheck` -> exit 0 |
| Unit tests | 6 files, **193/193 passed**, exit 0 |
| Build | `bun run --bun build` -> exit 0; `dist/static/index-BqASTk0S.js` 193.48 kB (gzip 57.22 kB), `three-vendor-YVVcnPhj.js` 664.58 kB (gzip 169.59 kB), CSS 55.96 kB |
| Production preview check | `bun scripts/verify-production.mjs http://localhost:4173` -> `ok: true`, ready 0.99 s, 5/5 GLBs `loaded / glb` with final triangle counts, 0 console errors, 0 page errors, 0 failed requests, 0 outside-origin requests (`qa/visual_refinement/preview-verification.json`, verified 2026-12-25T18:32:56Z) |
| E2E (Playwright) | `E2E_BASE_URL=http://localhost:4173 bun run --bun test:e2e` -> **22 passed, 2 skipped, exit 0** (46.4 s idle; the 2 skips are the intentional desktop-only / mobile-only viewport tests, one per project) |
| Dependency audit | `bun audit --production` -> no vulnerabilities (1 package) |
| Privacy scan | `qa/visual_refinement/privacy_scan.py` on 484 tracked files: privacy hits **0**, credential-like values **0**, files needing sanitisation 0, PNGs needing metadata strip 0; credential-name references only (`VERCEL_TOKEN` name in `.env.example` and `docs/QA.md`, no value) |
| Critique cycles | `qa/visual_refinement/critique_cycles.md`: baseline audit plus 7 documented cycles with before/after paths |

## 3. What changed after the REJECT (intermediate -> final)

| Blocker in `independent_qa_review.md` | Final state |
|---|---|
| `standard/therapeutic_pathway.png` and `standard/teaching_lifecycle.png` pixel-identical to baseline | Both re-rendered from `57ae597c`; final manifest shows distinct byte sizes and new pixel statistics (pathway mean 0.167 vs 0.166 baseline, new standing step cards; teaching cell 20 progeny virions, 28 larger synthesis units). The board's five step labels are legible in the 1280x720 plate and in browser capture `07`. |
| Mucosa close-up showed beads on a flat, serrated green sheet | Plaque rebuilt on a smooth polar-grid base with elongated rod cells and a smooth hydrated polar EPS collar; the final `renders/closeups/airway_mucosa.png` (123.2 s) shows rod-shaped cells on a smooth gel base with no stair-stepped sheet edge. |
| Receptor docking was a tiny, non-engaging virion | `receptor_docking` camera is now 72 mm at `[-36,-74,44]` -> `[-68,-5,9]`; two type IV pili curve up to the approaching fibre tips at `dock_u = 0.52`; the final plate and browser capture `04` show the relationship, though engagement is still subtle at presentation size. |
| Web labels/chrome covered the specimen; web portrait clipped fibres | `showLabels` defaults to **off**; mobile controls start collapsed and the long disclaimer moved to the Clinical evidence drawer; web-only framing nudges keep the six-fibre silhouette clear (portrait/exploded slightly raised or pulled back 12%, pathway backed off to 42 mm-equivalent, mobile airway aimed 2.2 units lower). Capture `03` no longer clips fibres at the top edge. |
| Mobile captures hid the airway subject | `11-mobile-airway.png` and `15-mobile-light-airway.png` now show the airway lumen and the plaque between the masthead and the control sheet. `12-mobile-docking.png` still shows the virion with the lowest fibre tips behind the sheet (see Section 5). |
| Local Windows paths in tracked files and PNG metadata | 179 text files sanitised (`<REPO>` / `<MACHINE>`), 82 PNGs stripped (pixels verified unchanged) and manifests reconciled; the fresh scan reports **0 privacy hits**, 0 credential values. Git history is **not** rewritten and still contains path strings in earlier commits. |

## 4. Fresh inspection of the final images

Observations that were consistent across the independent image reads of the
final hero plates, standard plates, close-up and browser captures:

- **`renders/hero/airway_overview.png`**: layered cut wall, larger localised
  green plaque with strands, uneven mucus with ridges; dark background remains
  outside the cutaway at lower left where the `0.5 mm` scale bar sits. The
  ciliated lining is visible as a fringe and is explicitly illustrative.
- **`renders/hero/biofilm_surface.png`**: clustered olive/teal rod-shaped
  bacteria, visible gaps between microcolonies, thin cool pili and warm flagella,
  translucent gel sheets at the base. The rods still read as smooth capsules
  at close range and the EPS reads as flat gel pools/sheets with some bright
  highlights rather than a fully interconnected hydrated network.
- **`renders/hero/phage_portrait.png`**: a single solid, coherent icosahedral
  capsid with granular texture, six slender fibres, portal/short tail and the
  `20 nm` scale bar. The capsid micro-texture reads granular/"crumbly" at close
  range rather than a resolved capsomer lattice, and the surface is a
  heavy-atom-derived molecular surface, not an atomic-resolution structure.
- **`renders/hero/receptor_docking.png`**: readable virion, fibres, pili and
  membrane; binding is comprehensible but the contact is subtle at normal
  presentation size.
- **`renders/hero/envelope_cross_section.png`**: layered envelope and cutaway
  interior are legible; a foreground cytoplasmic sphere still partly overlaps
  the `20 nm` scale label (known, documented defect).
- **`renders/hero/exploded_molecular.png`**: readable exploded stack; the
  frame remains dark and the subject is a narrow central column.
- **`renders/hero/therapeutic_pathway.png`**: clean museum-style board; the five
  step labels are legible in the 1920x1080 plate and the 1280x720 standard
  plate, and the footer does not overlap the board in the final layout.
- **`renders/hero/teaching_lifecycle.png`**: schematic cell with progeny
  particles visible; still a stylised teaching schematic (smooth capsule).
- **`renders/closeups/airway_mucosa.png`**: rod-shaped plaque cells on a smooth
  gel base; surrounding mucus strands look somewhat rigid at this distance;
  cilia are not resolved in this close-up.
- **Browser captures**: `01`, `02`, `03`, `04`, `06`, `07`, `08`, `11`, `13`,
  `15` present the subject clearly with labels off by default; `07` shows the
  board text legibly; `11`/`15` show the plaque on mobile. `12-mobile-docking`
  is the weakest capture: the virion head is visible but the lowest fibre tips
  sit behind the bottom control sheet.

## 5. Acceptance criteria (master prompt section 12)

| Criterion | Verdict | Basis |
|---|---|---|
| A. Molecular hero | **PARTIAL / PASS-with-caveats** | Bead/metaball capsid is gone; heavy-atom-derived method is documented (`extract_heavy_atoms.py`, 52,334 atoms, 28/28 prototypes, max CA RMSD 0.00005 A); complete capsid, portal, short tail and six slender fibres are in frame; no contractile sheath. Caveats: granular micro-texture, conceptual fibre curves, no ribbon view. |
| B. Bacterium / biofilm | **PARTIAL** | 252 instanced rods across 5 microcolonies at the documented 2 um x 0.65 um representative scale, 10 warm flagella vs fine cool type IV pili, EPS metaball domes removed, interstitial spaces visible, `COLOR_0` tints real in the GLB. Caveats: capsule-like rod ends and flat-looking gel sheets at close range; EPS is a designed network, not a simulation. |
| C. Airway | **PARTIAL / PASS-with-caveats** | 7.1 mm cutaway lumen with layered wall, goblet cells, wavy mucus with ridges/strands, localised ~0.87 mm plaque on a smooth base, two-level cilia documented as illustrative. Caveats: broad rose epithelium, residual dark background outside the cutaway, rigid-looking strands in the close-up. |
| D. Cinematography | **PASS with exceptions** | 8 fresh 1920x1080 Cycles CPU + OIDN hero plates and 8 standard plates from one final blend; consistent palette; no black/corrupt/noisy frames. Exceptions: `envelope_cross_section` scale label partly overlapped by a foreground sphere; `exploded_molecular` dark and narrow. |
| E. Web fidelity | **PASS with limits** | `materialLibrary.ts` maps 58 runtime material contexts, 0 unmapped; real `COLOR_0` tints; 5/5 GLBs load as `glb`; 0 console/page errors; E2E 22 passed + 2 explained skips; all existing controls, themes, fallback and mobile layout still work. Limits: no baked textures, glTF approximations, worst inspection view ~34.5 fps high tier, mobile docking occlusion. |
| F. Science / privacy | **PASS** | LUZ19-vs-clinical separation explicit in UI and README; BX004-A Author Correction (27 Feb 2026, DOI `10.1038/s41467-026-70146-3`) cited in `shared/clinical_evidence.json`, `references/sources.md`, `references/claim_ledger.json`, `docs/SCIENCE.md`, `README.md` and the evidence drawer with its scope stated accurately; no doses/protocols; final privacy scan 0 hits and 0 credentials. History not rewritten (documented). |
| G. QA | **PASS** | Validation 52/52, unit tests 193/193, E2E 22 passed + 2 explained skips, manifest valid, 16/16 render-manifest entries match the current blend SHA and on-disk bytes, 7 documented critique cycles, 19 deliverables present. |

## 6. Remaining limitations (not hidden)

1. The result is a strong **stylised scientific visualisation**, not
   photographic realism. Biofilm rods, EPS sheets, capsid micro-texture, airway
   epithelium and the teaching cell still read as procedurally authored forms
   under close inspection.
2. `envelope_cross_section` hero and standard plates have a foreground sphere
   overlapping part of the `20 nm` scale label and its right tick.
3. `receptor_docking` communicates the arrangement but is not a tight
   binding-interface close-up.
4. Mobile `12-mobile-docking` hides the lowest fibre tips behind the control
   sheet; the dark-theme inspector panel still covers part of the right side of
   the canvas on desktop portrait views.
5. Web materials are GLB approximations upgraded in `materialLibrary.ts`; no
   textures were baked; Blender's SSS, volume haze, DOF and compositor finish
   are absent in the browser.
6. The LUZ19 surface is a smoothed/decimated heavy-atom-derived visual surface,
   not a rolling-probe MSMS/EDTSurf surface and not an atomic-resolution model;
   fibre paths are conceptual; no secondary-structure ribbon view.
7. Earlier git history on `main` and this branch still contains local Windows
   path strings; cleaning it needs an explicitly approved force-push rewrite.
8. The branch is **not merged and not deployed**; production remains the
   baseline until the owner reviews this branch.

## 7. Decision

**ACCEPTED for branch review, with the limitations above** - the final build
resolves the intermediate review's hard blockers, the visible quality is
measurably better than baseline across all eight views, and every deterministic
gate (validation, tests, build, E2E, manifest, render-manifest, privacy) passes
against the final artefacts. It is **not** a claim of photorealistic
perfection, and it is **not** merged into `main`.


---

## Post-Merge Closeout Addendum (2026-12-26)

- PR #1 was merged by the owner into `main` at `2026-12-25T19:02:16Z` (merge commit `b424b22`); `main` CI run `51833357658` completed with `conclusion: success`. Production `https://phage-frontier.vercel.app` serves the merged build. Section 1 and Section 7's "not merged" lines above are preserved as the point-in-time verdict of the branch review.
- A closeout pass directly on `main` addressed the specific documented defects rather than leaving them open: scale-label sphere overlap, floating pore machines in the cut wedge, hidden genome delivery, dark/narrow misordered exploded stack, web fibre crown under bottom dock and mobile receptor docking fibre tips behind the control sheet.
- New canonical `.blend` SHA-256 `f05ba4b4d767120af41a266936ec64078cc7c87c7f1fbffb0ca74cbc35e36bc0` (53,124,583 bytes); Blender validation 52/52 (`ok: true`); all 16 hero/standard plates re-rendered from that exact SHA (`blendSha256` single value across `qa/render_manifest.json`, 16/16 `ok: true`, byte sizes reconciled after metadata strip); mucosa close-up also re-rendered from it.
- GLB export: `f05ba4b4d767120af41a266936ec64078cc7c87c7f1fbffb0ca74cbc35e36bc0` matches blend; 5/5 zones, 49,976,608 bytes, 4,389,484 triangles; manifest validator passed.
- Web: shared `luz19.explodeLocal` offsets and root lift with `(1-e)` channel/genome/morph gating, mobile receptor-docking framing pull-back and vertical offset, `envelope_cross_section` beat and capture state at `u=1.0`. Typecheck exit 0; unit tests 195/195 (7 files); production build clean; E2E 22 passed + 2 explained skips in 45.2 s idle; local preview verification `ok: true` with 0 errors and 0 outside-origin requests; all 15 screenshots and 20-frame film refreshed and re-encoded.
- Disposition of the earlier Section 6 items: item 2 (`envelope_cross_section` scale label overlap) **resolved**; item 4 mobile `12-mobile-docking` fibre occlusion **resolved** (desktop inspector overlay remains by layout design, with subject framing kept clear of it); item 3 `receptor_docking` binding interface is improved on membrane/pore consistency and framing but still a medium macro view rather than an atomic contact zoom; item 1, 5, 6 (stylised surfaces, web material approximations, non-MSMS surface) remain honest limits; item 7 (unrewritten git history) unchanged.
- Post-closeout CI and deployment on the closeout head `555c69980ef0e5bc314b66880658683df00e51c4`: GitHub Actions CI run `51890047115` concluded **success** (https://github.com/devtechedge/phage-frontier/actions/runs/51890047115); Vercel production deployment `phage-frontier-5wpzdv2wc-devtechedge1.vercel.app` is READY and promoted for the same commit; `https://phage-frontier.vercel.app/assets/manifest.json` serves `sourceSha256 f05ba4b4...`, 5 zones, 49,976,608 bytes / 4,389,484 triangles.
- Independent re-check on 2026-12-26 16:37-16:42 IST against the merged `main` tree: `bun run --bun typecheck` exit 0; `bun run --bun test` 7 files / **195 passed**; `bun run --bun build` exit 0 (`index-17EONYqJ.js` 194.68 kB); `node scripts/validate-manifest.mjs` -> `MANIFEST VALID (5 zones, 49976608 bytes)`; `bun run --bun test:e2e` -> **22 passed, 2 skipped** (1.3 min); `bun scripts/verify-production.mjs https://phage-frontier.vercel.app` -> **ok: true**, ready 3,813 ms, 17 same-origin requests, all five GLBs loaded as `glb`, zero console/page/failed/outside-origin requests; privacy scan -> **0 privacy hits, 0 credential values**, 4 name-only credential-variable references in docs (names only, no values).
- Fresh-session repeat later on 2026-12-26 against the same merged `main` tree: `bun run --bun typecheck` exit 0; `bun run --bun test` 7 files / **195 passed** (1.46 s); `bun run --bun build` exit 0 (`index-17EONYqJ.js` 194.68 kB, gzip 57.53 kB); `node scripts/validate-manifest.mjs` -> `MANIFEST VALID (5 zones, 49976608 bytes)`; `bun run --bun test:e2e` -> **22 passed, 2 skipped** (1.4 min); `bun scripts/verify-production.mjs https://phage-frontier.vercel.app` -> **ok: true**, ready 2,005 ms, no failures; live `/assets/manifest.json` still serves `sourceSha256 f05ba4b4...`, 5 zones, 49,976,608 bytes / 4,389,484 triangles. That run refreshed the tracked `qa/live-production.json` (`verifiedAt 2026-12-26T11:36:13.821Z`, `ok: true`, refined triangle counts), replacing the 24 December baseline snapshot. The documentation-only follow-up on `main` recording this evidence changes no site code.
- Historical text above this addendum is left unchanged; all paths in this addendum are repo-relative.
