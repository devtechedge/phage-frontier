"""Attach deposited heavy-atom coordinates to each LUZ19 prototype.

The unified `luz19_spec.json` stores only C-alpha positions because the
assembly transforms were solved on C-alpha clouds. This script matches every
prototype back to its exact deposited chain by Kabsch alignment, then writes
the non-hydrogen atoms of that chain in the same prototype-local frame.

Output: `blender/data/luz19_heavy_atoms.json` (data only; derived from CC0
wwPDB coordinate archives, see `references/structure/cif_sources_manifest.json`).
"""
from __future__ import annotations

import gzip
import hashlib
import json
import pathlib
import re
import subprocess
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
CACHE = pathlib.Path(__file__).resolve().parent / "cif_cache"
CACHE.mkdir(parents=True, exist_ok=True)
SPEC_PATH = ROOT / "blender" / "data" / "luz19_spec.json"
OUT_PATH = ROOT / "blender" / "data" / "luz19_heavy_atoms.json"

SOURCE_FILES = [
    ("9S9B", "9S9B.cif.gz", "https://files.rcsb.org/download/9S9B.cif.gz"),
    ("9SYS", "9SYS.cif.gz", "https://files.rcsb.org/download/9SYS.cif.gz"),
    ("28SD", "28SD_asm1.cif.gz", "https://files.rcsb.org/download/28SD-assembly1.cif.gz"),
    ("9SFN", "9SFN_asm1.cif.gz", "https://files.rcsb.org/download/9SFN-assembly1.cif.gz"),
    ("9S0Y", "9S0Y_asm1.cif.gz", "https://files.rcsb.org/download/9S0Y-assembly1.cif.gz"),
]

TOKEN_RE = re.compile(r"'[^']*'|\"[^\"]*\"|\S+")


def ensure_source(url: str, path: pathlib.Path) -> None:
    if not path.exists():
        subprocess.run(["curl", "-fSL", "--max-time", "120", url, "-o", str(path)], check=True)


def parse_cif_loops(path: pathlib.Path):
    raw = gzip.open(path, "rb").read().decode("utf-8", errors="ignore")
    lines = raw.splitlines()
    loops = []
    i, n = 0, len(lines)
    while i < n:
        if lines[i].strip() == "loop_":
            j = i + 1
            cols = []
            while j < n and lines[j].strip().startswith("_"):
                cols.append(lines[j].strip().split()[0])
                j += 1
            toks = []
            while j < n:
                s = lines[j].strip()
                if s.startswith("#"):
                    j += 1
                    break
                if s == "loop_" or s.startswith("_") or s.startswith("data_"):
                    break
                if s.startswith(";"):
                    j += 1
                    while j < n and not lines[j].startswith(";"):
                        j += 1
                    j += 1
                    continue
                toks.extend(t.strip("'\"") for t in TOKEN_RE.findall(s))
                j += 1
            nc = len(cols)
            rows = [toks[k:k + nc] for k in range(0, len(toks) - (len(toks) % nc), nc)]
            loops.append((cols, rows))
            i = j
        else:
            i += 1
    return loops


def load_chain_atoms(path: pathlib.Path):
    """Return {chain: {"ca": [(x,y,z),...], "heavy": [(x,y,z,element),...]}}."""
    loops = parse_cif_loops(path)
    cols, rows = next((c, r) for c, r in loops if "_atom_site.Cartn_x" in c)
    ci = {name: cols.index(name) for name in cols}
    ix, iy, iz = ci["_atom_site.Cartn_x"], ci["_atom_site.Cartn_y"], ci["_atom_site.Cartn_z"]
    ich = ci["_atom_site.label_asym_id"]
    iatom = ci["_atom_site.label_atom_id"]
    iel = ci["_atom_site.type_symbol"] if "_atom_site.type_symbol" in ci else None
    ialt = ci["_atom_site.label_alt_id"] if "_atom_site.label_alt_id" in ci else None
    imod = ci["_atom_site.pdbx_PDB_model_num"] if "_atom_site.pdbx_PDB_model_num" in ci else None
    out = {}
    for row in rows:
        if imod is not None and row[imod] not in ("1", "."):
            continue
        if ialt is not None and row[ialt] not in (".", "?", "A"):
            continue
        ch = row[ich]
        xyz = (float(row[ix]), float(row[iy]), float(row[iz]))
        atom = row[iatom]
        elem = (row[iel] if iel is not None else atom[0]).upper()
        rec = out.setdefault(ch, {"ca": [], "heavy": []})
        if atom == "CA":
            rec["ca"].append(xyz)
        if elem not in ("H", "D"):
            rec["heavy"].append((xyz[0], xyz[1], xyz[2], elem))
    return out


def kabsch(P: np.ndarray, Q: np.ndarray):
    Pc, Qc = P - P.mean(0), Q - Q.mean(0)
    U, _, Vt = np.linalg.svd(Pc.T @ Qc)
    d = np.sign(np.linalg.det(Vt.T @ U.T))
    R = Vt.T @ np.diag([1.0, 1.0, d]) @ U.T
    t = Q.mean(0) - R @ P.mean(0)
    rmsd = float(np.sqrt(np.mean(np.sum((P @ R.T + t - Q) ** 2, axis=1))))
    return R, t, rmsd


def main() -> int:
    spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    chains = {}
    sources = []
    for pdb_id, fname, url in SOURCE_FILES:
        path = CACHE / fname
        ensure_source(url, path)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        chains[pdb_id] = load_chain_atoms(path)
        sources.append({"pdbId": pdb_id, "file": fname, "url": url, "sha256": digest})
        print(f"loaded {pdb_id}: {len(chains[pdb_id])} chains")

    records = []
    for pi, proto in enumerate(spec["prototypes"]):
        target = np.asarray(proto["ca_local_nm"], dtype=np.float64) * 10.0
        best = None
        for pdb_id, chain_map in chains.items():
            for chain_id, rec in chain_map.items():
                ca = rec["ca"]
                if len(ca) != len(target):
                    continue
                R, t, rmsd = kabsch(np.asarray(ca, dtype=np.float64), target)
                if best is None or rmsd < best[0]:
                    best = (rmsd, pdb_id, chain_id, R, t, rec)
        if best is None or best[0] > 0.02:
            raise RuntimeError(f"no exact chain match for prototype {pi} ({proto['id']}): {best[0] if best else None}")
        rmsd, pdb_id, chain_id, R, t, rec = best
        heavy = np.asarray([a[:3] for a in rec["heavy"]], dtype=np.float64)
        elems = [a[3] for a in rec["heavy"]]
        local_nm = (heavy @ R.T + t) / 10.0
        counts = {}
        for e in elems:
            counts[e] = counts.get(e, 0) + 1
        records.append({
            "proto_index": pi,
            "proto_id": proto["id"],
            "sourcePdb": pdb_id,
            "sourceChain": chain_id,
            "caCount": len(target),
            "heavyAtomCount": len(elems),
            "elementCounts": dict(sorted(counts.items())),
            "fitRmsdA": round(rmsd, 6),
            "elements": elems,
            "heavy_atoms_nm": np.round(local_nm, 4).tolist(),
        })
        print(f"proto {pi:2d} {proto['id']:<28} -> {pdb_id}:{chain_id}  heavy={len(elems):4d}  rmsd={rmsd:.5f} A")

    out = {
        "schema": "luz19-heavy-atoms-v1",
        "generatedBy": "references/structure/extract_heavy_atoms.py",
        "coordinateSource": "CC0 1.0 wwPDB deposited coordinates",
        "hydrogenTreatment": "omitted; only non-hydrogen atoms (C, N, O, S, P and other non-H elements) are kept",
        "altLocTreatment": "model 1 only; altLoc blank/./?/A only",
        "frame": "prototype-local coordinates in nm; same origin and frame as luz19_spec.json ca_local_nm",
        "sources": sources,
        "summary": {
            "prototypes": len(records),
            "totalHeavyAtoms": sum(r["heavyAtomCount"] for r in records),
            "maxFitRmsdA": max(r["fitRmsdA"] for r in records),
            "uniqueSourcePdbs": sorted({r["sourcePdb"] for r in records}),
        },
        "prototypes": records,
    }
    OUT_PATH.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {OUT_PATH} ({OUT_PATH.stat().st_size / 1024 / 1024:.2f} MB), {out['summary']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
