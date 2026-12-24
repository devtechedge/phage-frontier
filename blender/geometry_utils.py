"""Deterministic geometry helpers built on numpy and bmesh (no fragile operator signatures)."""
import math
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix


def smooth_all(mesh):
    for p in mesh.polygons:
        p.use_smooth = True


def mesh_from_arrays(name, verts_np, faces_np, mat=None, smooth=True):
    """Create mesh with triangle faces (N, 3) using fast foreach_set."""
    verts_np = np.asarray(verts_np, dtype=np.float32)
    faces_np = np.asarray(faces_np, dtype=np.int32)
    if faces_np.ndim == 2 and faces_np.shape[1] > 3:
        # fan triangulate
        tris = []
        for row in faces_np.tolist():
            for k in range(1, len(row) - 1):
                tris.append([row[0], row[k], row[k + 1]])
        faces_np = np.asarray(tris, dtype=np.int32)
    mesh = bpy.data.meshes.new(name)
    nv = len(verts_np)
    nf = len(faces_np)
    mesh.vertices.add(nv)
    mesh.vertices.foreach_set("co", verts_np.ravel())
    mesh.loops.add(nf * 3)
    mesh.loops.foreach_set("vertex_index", faces_np.ravel())
    mesh.polygons.add(nf)
    mesh.polygons.foreach_set("loop_start", np.arange(0, nf * 3, 3, dtype=np.int32))
    mesh.polygons.foreach_set("loop_total", np.full(nf, 3, dtype=np.int32))
    mesh.polygons.foreach_set("use_smooth", np.full(nf, bool(smooth), dtype=bool))
    mesh.update()
    if mat is not None:
        mesh.materials.append(mat)
    return mesh


def new_obj(name, mesh, col, loc=(0, 0, 0), parent=None):
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    if parent is not None:
        obj.parent = parent
    col.objects.link(obj)
    return obj


def triangulate_mesh_data(mesh):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def catmull_rom_chain(points, samples_per_seg=12):
    """Interpolate a 3D polyline control set with Catmull-Rom splines. Returns (N, 3) numpy array."""
    pts = np.asarray(points, dtype=np.float64)
    if len(pts) < 2:
        return pts.copy()
    ext = np.vstack([2 * pts[0] - pts[1], pts, 2 * pts[-1] - pts[-2]])
    out = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        for s in range(samples_per_seg):
            t = s / float(samples_per_seg)
            t2 = t * t
            t3 = t2 * t
            p = 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)
            out.append(p)
    out.append(pts[-1])
    return np.asarray(out, dtype=np.float64)


def tube_arrays(ctrl_points, radii, sides=10, samples_per_seg=10, cap=True):
    """Parallel-transport tube mesh arrays from control points (smooth Catmull-Rom resampling)."""
    ctrl = np.asarray(ctrl_points, dtype=np.float64)
    if np.ndim(radii) == 0:
        r_ctrl = np.full(len(ctrl), float(radii))
    else:
        r_ctrl = np.asarray(radii, dtype=np.float64)
    # resample ctrl & radii consistently via param interpolation
    path = catmull_rom_chain(ctrl, samples_per_seg=samples_per_seg)
    # parameter t along control segments
    n_ctrl = len(ctrl)
    total_steps = len(path)
    param = np.linspace(0, n_ctrl - 1, total_steps)
    r_path = np.interp(param, np.arange(n_ctrl), r_ctrl)

    tangents = np.zeros_like(path)
    tangents[1:-1] = path[2:] - path[:-2]
    tangents[0] = path[1] - path[0]
    tangents[-1] = path[-1] - path[-2]
    tangents /= np.maximum(np.linalg.norm(tangents, axis=1, keepdims=True), 1e-12)

    # parallel transport normal frame
    normals = np.zeros_like(path)
    t0 = tangents[0]
    ref = np.array([0.0, 0.0, 1.0]) if abs(t0[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    n0 = np.cross(t0, ref)
    n0 /= np.linalg.norm(n0)
    normals[0] = n0
    for i in range(1, len(path)):
        prev_n = normals[i - 1]
        t_i = tangents[i]
        n = prev_n - t_i * np.dot(prev_n, t_i)
        norm = np.linalg.norm(n)
        if norm < 1e-8:
            n = normals[i - 1]
        else:
            n = n / norm
        normals[i] = n
    binormals = np.cross(tangents, normals)

    angles = np.linspace(0, 2 * math.pi, sides, endpoint=False)
    ring_cos = np.cos(angles)[:, None]  # (sides, 1)
    ring_sin = np.sin(angles)[:, None]
    verts = (
        path[:, None, :]
        + r_path[:, None, None] * (normals[:, None, :] * ring_cos[None, :, :] + binormals[:, None, :] * ring_sin[None, :, :])
    ).reshape(-1, 3)

    faces = []
    n_rings = len(path)
    for r in range(n_rings - 1):
        base0 = r * sides
        base1 = (r + 1) * sides
        for s in range(sides):
            s_next = (s + 1) % sides
            a, b = base0 + s, base0 + s_next
            c, d = base1 + s_next, base1 + s
            faces.append([a, b, c])
            faces.append([a, c, d])

    if cap:
        c_start = len(verts)
        c_end = len(verts) + 1
        extra_v = np.array([path[0], path[-1]], dtype=np.float32)
        verts = np.vstack([verts, extra_v])
        last_base = (n_rings - 1) * sides
        for s in range(sides):
            sn = (s + 1) % sides
            faces.append([c_start, sn, s])
            faces.append([c_end, last_base + s, last_base + sn])
    return verts.astype(np.float32), np.asarray(faces, dtype=np.int32)


def make_tube(name, ctrl_points, radii, col, mat, sides=10, samples_per_seg=10, smooth=True, parent=None):
    v, f = tube_arrays(ctrl_points, radii, sides=sides, samples_per_seg=samples_per_seg)
    mesh = mesh_from_arrays(name + "_Mesh", v, f, mat=mat, smooth=smooth)
    obj = new_obj(name, mesh, col, parent=parent)
    return obj


def capsule_profile(length, radius, n_hemi=10, n_cyl=12):
    """Profile points [(x, r)] along local X from -length/2 to +length/2 for a capsule rod."""
    hl = length / 2.0
    cyl_half = max(0.0, hl - radius)
    pts = []
    for i in range(n_hemi + 1):
        a = (math.pi / 2.0) * (i / float(n_hemi))
        x = -cyl_half - radius * math.cos(a)
        r = radius * math.sin(a)
        pts.append((x, r))
    for i in range(1, n_cyl):
        x = -cyl_half + 2.0 * cyl_half * (i / float(n_cyl))
        pts.append((x, radius))
    for i in range(n_hemi + 1):
        a = (math.pi / 2.0) * (i / float(n_hemi))
        x = cyl_half + radius * math.sin(a)
        r = radius * math.cos(a)
        pts.append((x, r))
    # dedup consecutive equal x,r
    clean = []
    for p in pts:
        if not clean or abs(p[0] - clean[-1][0]) > 1e-6 or abs(p[1] - clean[-1][1]) > 1e-6:
            clean.append(p)
    return clean


def revolved_shell_arrays(profile_xr, r_inner_offset, arc_start_deg, arc_end_deg, n_arc=64, center_yz=(0.0, 0.0), close_arc=True):
    """
    Build solid wall-thickness shell by revolving outer profile (x, r) and inner profile (x, r - r_inner_offset).
    Coordinate frame: y = cy + r*sin(theta), z = cz + r*cos(theta).
    If arc_end_deg - arc_start_deg >= 359.999 -> closed 360 shell without side cut rims (end cap rings closed if profile r>0).
    Returns (verts, tris, mat_indices_per_tri) where mat_index 0=outer, 1=inner, 2=cut rim.
    """
    xs = [p[0] for p in profile_xr]
    r_outer = [p[1] for p in profile_xr]
    thickness = r_inner_offset
    r_inner = [max(0.001, r - thickness) for r in r_outer]
    full_circle = abs((arc_end_deg - arc_start_deg) - 360.0) < 1e-4
    if full_circle:
        thetas = np.linspace(math.radians(arc_start_deg), math.radians(arc_end_deg), n_arc, endpoint=False)
    else:
        thetas = np.linspace(math.radians(arc_start_deg), math.radians(arc_end_deg), n_arc + 1, endpoint=True)
    nt = len(thetas)
    np_pts = len(profile_xr)
    cy, cz = center_yz

    verts = []
    for radii in (r_outer, r_inner):
        for i in range(np_pts):
            x = xs[i]
            r = radii[i]
            for t in thetas:
                verts.append((x, cy + r * math.sin(t), cz + r * math.cos(t)))
    # inner block starts at np_pts * nt
    inner_off = np_pts * nt
    tris = []
    midx = []

    for i in range(np_pts - 1):
        for j in range(nt if full_circle else nt - 1):
            j2 = (j + 1) % nt
            a0, a1 = i * nt + j, i * nt + j2
            b0, b1 = (i + 1) * nt + j, (i + 1) * nt + j2
            # outer surface
            tris.append([a0, b0, b1]); midx.append(0)
            tris.append([a0, b1, a1]); midx.append(0)
            # inner surface (reverse winding)
            ia0, ia1 = inner_off + a0, inner_off + a1
            ib0, ib1 = inner_off + b0, inner_off + b1
            tris.append([ia0, ib1, ib0]); midx.append(1)
            tris.append([ia0, ia1, ib1]); midx.append(1)

    # axial end rings (pole ends) connect inner to outer if not closed tip:
    # handled via pole center cap if r ~ 0; add ring quads at ends if r_outer[0] > eps
    for end_i in (0, np_pts - 1):
        if r_outer[end_i] > 1e-4:
            base_o = end_i * nt
            base_i = inner_off + end_i * nt
            for j in range(nt if full_circle else nt - 1):
                j2 = (j + 1) % nt
                if end_i == 0:
                    tris.append([base_o + j, base_o + j2, base_i + j2]); midx.append(2)
                    tris.append([base_o + j, base_i + j2, base_i + j]); midx.append(2)
                else:
                    tris.append([base_o + j, base_i + j2, base_o + j2]); midx.append(2)
                    tris.append([base_o + j, base_i + j, base_i + j2]); midx.append(2)

    if not full_circle:
        # two cut rim faces along length: at theta start and theta end, join outer ring to inner ring
        for end_j in (0, nt - 1):
            for i in range(np_pts - 1):
                o0 = i * nt + end_j
                o1 = (i + 1) * nt + end_j
                i0 = inner_off + o0
                i1 = inner_off + o1
                if end_j == 0:
                    tris.append([o0, i0, i1]); midx.append(2)
                    tris.append([o0, i1, o1]); midx.append(2)
                else:
                    tris.append([o0, i1, i0]); midx.append(2)
                    tris.append([o0, o1, i1]); midx.append(2)

    return np.asarray(verts, dtype=np.float32), np.asarray(tris, dtype=np.int32), midx


def mesh_with_material_slots(name, verts_np, tris_np, mats, mat_indices, smooth=True):
    mesh = mesh_from_arrays(name, verts_np, tris_np, mat=mats[0] if mats else None, smooth=smooth)
    for m in mats[1:]:
        mesh.materials.append(m)
    if len(mats) > 1 and mat_indices:
        mesh.polygons.foreach_set("material_index", np.asarray(mat_indices, dtype=np.int32))
    return mesh


def batch_replicas_mesh(name, proto_verts, proto_tris, matrices_list, col, mat, parent=None, tints=None):
    """Vectorized placement of many replicas of one triangle mesh into one batched mesh."""
    pv = np.asarray(proto_verts, dtype=np.float64)
    pf = np.asarray(proto_tris, dtype=np.int64)
    Ms = np.asarray(matrices_list, dtype=np.float64)
    n = len(Ms)
    if n == 0:
        return None
    R = Ms[:, :3, :3]  # (n, 3, 3)
    t = Ms[:, :3, 3]  # (n, 3)
    # world[n, v, xyz] = pv[v] @ R[n].T + t[n]
    world = np.einsum("vi,nji->nvj", pv, R) + t[:, None, :]
    V_all = world.reshape(-1, 3).astype(np.float32)
    offsets = (np.arange(n, dtype=np.int64) * len(pv))[:, None, None]
    F_all = (pf[None, :, :] + offsets).reshape(-1, 3).astype(np.int32)

    mesh = bpy.data.meshes.new(name + "_Mesh")
    nv = len(V_all)
    nf = len(F_all)
    mesh.vertices.add(nv)
    mesh.vertices.foreach_set("co", V_all.ravel())
    mesh.loops.add(nf * 3)
    mesh.loops.foreach_set("vertex_index", F_all.ravel())
    mesh.polygons.add(nf)
    mesh.polygons.foreach_set("loop_start", np.arange(0, nf * 3, 3, dtype=np.int32))
    mesh.polygons.foreach_set("loop_total", np.full(nf, 3, dtype=np.int32))
    mesh.polygons.foreach_set("use_smooth", np.ones(nf, dtype=bool))
    mesh.update()
    mesh.materials.append(mat)

    if tints is not None:
        tints = np.asarray(tints, dtype=np.float32)  # (n, 4)
        per_vert = np.repeat(tints, len(pv), axis=0)
        ca = mesh.color_attributes.new(name="Col", type="FLOAT_COLOR", domain="POINT")
        ca.data.foreach_set("color", per_vert.ravel())

    obj = new_obj(name, mesh, col, parent=parent)
    return obj


def mat4_from_pos_rot(pos, rot3x3_col, scale=(1.0, 1.0, 1.0)):
    R = np.asarray(rot3x3_col, dtype=np.float64) @ np.diag(scale)
    M = np.eye(4)
    M[:3, :3] = R
    M[:3, 3] = np.asarray(pos, dtype=np.float64)
    return M


def deterministic_noise3d(x, y, z, freq=1.0, seed=0):
    """Cheap deterministic smooth pseudo-noise sum of sines for sculptural surface relief."""
    s1 = np.sin(x * 1.7 * freq + seed * 1.1) * np.cos(y * 1.3 * freq - seed * 0.7)
    s2 = np.sin(y * 2.3 * freq + z * 1.9 * freq + seed * 2.3) * 0.6
    s3 = np.cos(z * 3.1 * freq - x * 2.7 * freq + seed * 0.4) * 0.4
    s4 = np.sin((x + y + z) * 5.3 * freq + seed * 3.7) * 0.22
    return (s1 + s2 + s3 + s4) / 2.2
