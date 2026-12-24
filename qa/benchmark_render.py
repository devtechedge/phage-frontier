import bpy, bmesh, math, random, sys, os, json, time
from mathutils import Vector, Euler

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SUITE = argv[0] if argv else "cycles"
BACKEND = argv[1] if len(argv) > 1 else "default"

HERE = os.path.dirname(os.path.abspath(__file__))
random.seed(4217)

# Clean scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

def make_mat(name, base=(0.5, 0.5, 0.5, 1.0), metallic=0.0, rough=0.4, trans=0.0, ior=1.45, sss=0.0, sss_scale=0.01, coat=0.0, thin_film=0.0, emit=None, emit_str=0.0, bump_scale=None):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = base
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["IOR"].default_value = ior
    bsdf.inputs["Transmission Weight"].default_value = trans
    bsdf.inputs["Subsurface Weight"].default_value = sss
    bsdf.inputs["Subsurface Scale"].default_value = sss_scale
    bsdf.inputs["Coat Weight"].default_value = coat
    bsdf.inputs["Coat Roughness"].default_value = 0.08
    if thin_film > 0:
        bsdf.inputs["Thin Film Thickness"].default_value = thin_film
        bsdf.inputs["Thin Film IOR"].default_value = 1.38
    if emit is not None:
        bsdf.inputs["Emission Color"].default_value = (*emit, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emit_str
    if bump_scale:
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = bump_scale
        noise.inputs["Detail"].default_value = 6.0
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.35
        bump.inputs["Distance"].default_value = 0.002
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m

mat_capsid = make_mat("Capsid_Protein", (0.22, 0.52, 0.60, 1), rough=0.16, trans=0.45, sss=0.25, sss_scale=0.02, coat=0.6, thin_film=380.0)
mat_dna = make_mat("Packaged_DNA", (0.95, 0.58, 0.16, 1), rough=0.3, sss=0.4, emit=(1.0, 0.55, 0.15), emit_str=2.2)
mat_collar = make_mat("Portal_Collar", (0.78, 0.66, 0.38, 1), metallic=0.65, rough=0.28, thin_film=260.0)
mat_sheath = make_mat("Tail_Sheath", (0.62, 0.76, 0.78, 1), metallic=0.05, rough=0.24, sss=0.45, sss_scale=0.015, coat=0.5, thin_film=310.0)
mat_fiber = make_mat("Tail_Fiber", (0.86, 0.80, 0.68, 1), rough=0.32, sss=0.35, sss_scale=0.01)
mat_membrane = make_mat("Bacterial_Membrane", (0.16, 0.31, 0.22, 1), rough=0.26, sss=0.65, sss_scale=0.04, coat=0.7, bump_scale=180.0)
mat_receptor = make_mat("Receptor_Porin", (0.42, 0.64, 0.48, 1), rough=0.34, sss=0.5, sss_scale=0.01, bump_scale=60.0)
mat_water = make_mat("Microdroplet", (0.92, 0.98, 1.0, 1), rough=0.02, trans=1.0, ior=1.333)

# Bacterial curved membrane surface
bm = bmesh.new()
bmesh.ops.create_grid(bm, x_segments=140, y_segments=140, size=4.5)
for v in bm.verts:
    x, y = v.co.x, v.co.y
    v.co.z = -0.9 + 0.035 * (x * x + y * y) + 0.06 * math.sin(x * 1.7) * math.cos(y * 1.3)
me_mem = bpy.data.meshes.new("MembraneMesh")
bm.to_mesh(me_mem)
bm.free()
for p in me_mem.polygons:
    p.use_smooth = True
mem_obj = bpy.data.objects.new("Bacterial_Membrane", me_mem)
scene.collection.objects.link(mem_obj)
mem_obj.data.materials.append(mat_membrane)

# Receptor porins (linked duplicates = instanced mesh data)
bm = bmesh.new()
bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.055)
for v in bm.verts:
    ang = math.atan2(v.co.y, v.co.x)
    r_lobe = 1.0 + 0.28 * math.cos(3.0 * ang)
    v.co.x *= r_lobe
    v.co.y *= r_lobe
    v.co.z *= 0.65
me_rec = bpy.data.meshes.new("PorinMesh")
bm.to_mesh(me_rec)
bm.free()
for p in me_rec.polygons:
    p.use_smooth = True
me_rec.materials.append(mat_receptor)
for i in range(260):
    rx = random.uniform(-3.8, 3.8)
    ry = random.uniform(-3.8, 3.8)
    rz = -0.9 + 0.035 * (rx * rx + ry * ry) + 0.06 * math.sin(rx * 1.7) * math.cos(ry * 1.3) + 0.025
    o = bpy.data.objects.new(f"Porin_{i:03d}", me_rec)
    o.location = (rx, ry, rz)
    o.rotation_euler = (random.uniform(-0.2, 0.2), random.uniform(-0.2, 0.2), random.uniform(0, 6.28))
    scene.collection.objects.link(o)

# Microdroplets on membrane (linked duplicates)
bm = bmesh.new()
bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
me_drop = bpy.data.meshes.new("DropMesh")
bm.to_mesh(me_drop)
bm.free()
for p in me_drop.polygons:
    p.use_smooth = True
me_drop.materials.append(mat_water)
for i in range(140):
    dx = random.uniform(-3.5, 3.5)
    dy = random.uniform(-3.5, 3.5)
    dz = -0.9 + 0.035 * (dx * dx + dy * dy) + 0.06 * math.sin(dx * 1.7) * math.cos(dy * 1.3)
    s = random.uniform(0.012, 0.038)
    o = bpy.data.objects.new(f"Drop_{i:03d}", me_drop)
    o.location = (dx, dy, dz + s * 0.5)
    o.scale = (s, s, s * 0.8)
    scene.collection.objects.link(o)

# Helper: curve tube with bevel
def make_tube(name, pts, radius, mat, res=4):
    cu = bpy.data.curves.new(name, type="CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = res
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p, co in zip(sp.points, pts):
        p.co = (co[0], co[1], co[2], 1.0)
    ob = bpy.data.objects.new(name, cu)
    scene.collection.objects.link(ob)
    ob.data.materials.append(mat)
    return ob

# Hero T4-like phage assembly, baseplate near membrane (z ~ -0.75), capsid up at z ~ 1.35
# Baseplate hub
bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.34, depth=0.11, location=(0, 0, -0.62))
bp = bpy.context.active_object
bp.name = "Baseplate_Hub"
bp.data.materials.append(mat_collar)
bev = bp.modifiers.new("Bevel", "BEVEL")
bev.width = 0.02
bev.segments = 3

# Tail tube + 24 sheath rings
bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.075, depth=1.25, location=(0, 0, 0.05))
tube = bpy.context.active_object
tube.name = "Tail_Tube"
tube.data.materials.append(mat_collar)

for i in range(24):
    z = -0.53 + i * 0.047
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.155, depth=0.040, location=(0, 0, z), rotation=(0, 0, i * 0.13))
    ring = bpy.context.active_object
    ring.name = f"Sheath_Ring_{i:02d}"
    ring.data.materials.append(mat_sheath)
    rb = ring.modifiers.new("Bevel", "BEVEL")
    rb.width = 0.008
    rb.segments = 2

# Collar + portal neck + capsid (prolate icosphere, flat faceted)
bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.24, depth=0.12, location=(0, 0, 0.66))
neck = bpy.context.active_object
neck.name = "Portal_Neck"
neck.data.materials.append(mat_collar)

bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1.0, location=(0, 0, 1.52))
capsid = bpy.context.active_object
capsid.name = "Capsid_Prolate"
capsid.scale = (0.82, 0.82, 1.08)
for p in capsid.data.polygons:
    p.use_smooth = False
capsid.data.materials.append(mat_capsid)

# dsDNA packed coils inside capsid
for k in range(7):
    z = 0.98 + k * 0.17
    pts = []
    turns = 2.2
    npts = 140
    for j in range(npts):
        t = j / (npts - 1)
        a = t * turns * 2 * math.pi + k * 0.8
        r = 0.66 * math.sin(math.pi * min(1.0, max(0.05, (z - 0.55) / 2.0)))
        r *= (0.85 + 0.12 * math.sin(a * 2.3 + k))
        pts.append((r * math.cos(a), r * math.sin(a), z + 0.045 * math.sin(a * 3)))
    make_tube(f"DNA_Coil_{k}", pts, 0.018, mat_dna, res=2)

# 6 long tail fibers + short fibers + whiskers
for i in range(6):
    a = i * (2 * math.pi / 6.0) + math.pi / 6
    ca, sa = math.cos(a), math.sin(a)
    # Long fiber: baseplate knee -> out to receptor -> membrane surface
    p0 = (0.28 * ca, 0.28 * sa, -0.62)
    p1 = (0.85 * ca, 0.85 * sa, -0.22)
    p2 = (1.55 * ca, 1.55 * sa, -0.45)
    p3 = (2.05 * ca, 2.05 * sa, -0.90 + 0.035 * (4.2) + 0.05)
    # polyline with denser points along segments for curve fidelity
    seg_pts = []
    for A, B in [(p0, p1), (p1, p2), (p2, p3)]:
        for s in range(12):
            t = s / 12.0
            seg_pts.append(tuple(A[c] * (1 - t) + B[c] * t for c in range(3)))
    seg_pts.append(p3)
    make_tube(f"Long_Fiber_{i}", seg_pts, 0.017, mat_fiber, res=3)
    # Short fiber beneath baseplate
    sp = [(0.18 * ca, 0.18 * sa, -0.68), (0.42 * ca, 0.42 * sa, -0.88)]
    make_tube(f"Short_Fiber_{i}", sp, 0.022, mat_collar, res=2)
    # Collar whisker
    wp = [(0.2 * ca, 0.2 * sa, 0.62), (0.55 * ca, 0.55 * sa, 0.45), (0.95 * ca, 0.95 * sa, -0.78)]
    make_tube(f"Whisker_{i}", wp, 0.009, mat_fiber, res=2)

# Convert curves to meshes so triangle budget is real and measured
bpy.ops.object.select_all(action="DESELECT")
curve_objs = [o for o in scene.objects if o.type == "CURVE"]
for o in curve_objs:
    o.select_set(True)
if curve_objs:
    bpy.context.view_layer.objects.active = curve_objs[0]
    bpy.ops.object.convert(target="MESH")

# EPS biofilm strands on membrane (curves -> meshes)
for k in range(45):
    bx = random.uniform(-3.4, 3.4)
    by = random.uniform(-3.4, 3.4)
    pts = []
    for j in range(18):
        t = j / 17.0
        px = bx + 0.6 * math.sin(t * 5 + k) * t
        py = by + 0.6 * math.cos(t * 4 + k) * t
        pz = -0.9 + 0.035 * (px * px + py * py) + 0.12 + 0.35 * math.sin(math.pi * t)
        pts.append((px, py, pz))
    make_tube(f"EPS_Strand_{k}", pts, 0.008, mat_receptor, res=1)
bpy.ops.object.select_all(action="DESELECT")
curve_objs = [o for o in scene.objects if o.type == "CURVE"]
for o in curve_objs:
    o.select_set(True)
if curve_objs:
    bpy.context.view_layer.objects.active = curve_objs[0]
    bpy.ops.object.convert(target="MESH")

# Volume haze box
bpy.ops.mesh.primitive_cube_add(size=14, location=(0, 0, 2))
vol = bpy.context.active_object
vol.name = "Atmosphere_Volume"
vm = bpy.data.materials.new("Atmosphere_VolMat")
vnt = vm.node_tree
vnt.nodes.remove(vnt.nodes.get("Principled BSDF"))
pv = vnt.nodes.new("ShaderNodeVolumePrincipled")
pv.inputs["Density"].default_value = 0.006
pv.inputs["Anisotropy"].default_value = 0.3
vnt.links.new(pv.outputs["Volume"], vnt.nodes["Material Output"].inputs["Volume"])
vol.data.materials.append(vm)

# Lights
def add_area(name, loc, energy, color, size, target=(0, 0, 0.5)):
    ld = bpy.data.lights.new(name, type="AREA")
    ld.energy = energy
    ld.color = color
    ld.size = size
    lo = bpy.data.objects.new(name, ld)
    lo.location = loc
    scene.collection.objects.link(lo)
    d = Vector(target) - Vector(loc)
    lo.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return lo

add_area("Key_Cool", (-3.5, -4.0, 5.5), 380, (0.68, 0.92, 1.0), 3.0)
add_area("Rim_Warm", (4.2, 2.8, 3.8), 520, (1.0, 0.52, 0.28), 2.4)
add_area("Top_Soft", (0.5, 1.0, 7.5), 200, (0.85, 0.95, 1.0), 4.0)

world = bpy.data.worlds.new("World")
scene.world = world
bg = world.node_tree.nodes.get("Background")
bg.inputs["Color"].default_value = (0.012, 0.022, 0.035, 1.0)
bg.inputs["Strength"].default_value = 1.0

# Camera
cam_d = bpy.data.cameras.new("HeroCam")
cam = bpy.data.objects.new("HeroCam", cam_d)
scene.collection.objects.link(cam)
scene.camera = cam
cam.location = (3.6, -5.6, 2.35)
target = Vector((0, 0, 0.45))
cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
cam_d.lens = 50
cam_d.dof.use_dof = True
cam_d.dof.focus_distance = (target - cam.location).length
cam_d.dof.aperture_fstop = 4.0

# Color management
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.view_settings.exposure = 0.0

# Count triangles
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
tris = 0
for o in scene.objects:
    if o.type == "MESH":
        me = o.evaluated_get(dg).to_mesh()
        me.calc_loop_triangles()
        tris += len(me.loop_triangles)
        o.evaluated_get(dg).to_mesh_clear()
inst_tris = tris

scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"

results = []
def do_render(tag, engine, w, h, samples, denoise=False, use_rt=False):
    scene.render.engine = engine
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    if engine == "CYCLES":
        scene.cycles.device = "CPU"
        scene.cycles.samples = samples
        scene.cycles.use_adaptive_sampling = True
        scene.cycles.adaptive_threshold = 0.05
        scene.cycles.use_denoising = denoise
        if denoise:
            scene.cycles.denoiser = "OPENIMAGEDENOISE"
        scene.cycles.max_bounces = 8
        scene.cycles.volume_bounces = 1
        scene.cycles.transmission_bounces = 6
    else:
        scene.eevee.taa_render_samples = samples
        scene.eevee.use_raytracing = use_rt
        scene.eevee.volumetric_samples = 32
    path = os.path.join(HERE, f"bench_{tag}_{BACKEND}.png")
    scene.render.filepath = path
    t0 = time.perf_counter()
    bpy.ops.render.render(write_still=True)
    dt = time.perf_counter() - t0
    # Inspect actual pixels
    img = bpy.data.images.load(path)
    px = list(img.pixels)
    stride = 16
    samp = px[0::stride]
    mean_v = sum(samp) / max(1, len(samp))
    var_v = sum((v - mean_v) ** 2 for v in samp) / max(1, len(samp))
    bpy.data.images.remove(img)
    results.append({
        "tag": tag, "backend": BACKEND, "engine": engine, "w": w, "h": h,
        "samples": samples, "denoise": denoise, "raytracing": use_rt,
        "render_seconds": round(dt, 3), "scene_tris": inst_tris,
        "pixel_mean": round(mean_v, 4), "pixel_std": round(var_v ** 0.5, 4),
        "png_bytes": os.path.getsize(path)
    })
    with open(os.path.join(HERE, f"bench_results_{SUITE}_{BACKEND}.json"), "w") as f:
        json.dump({"results": results, "scene_tris": inst_tris}, f, indent=2)
    print("BENCH_STEP", tag, round(dt, 3), "s mean", round(mean_v, 4), "std", round(var_v**0.5, 4), flush=True)

try:
    backend_name = bpy.context.preferences.system.gpu_backend
except Exception:
    backend_name = "unknown"

if SUITE == "cycles":
    do_render("cycles_32_540p_denoise", "CYCLES", 960, 540, 32, denoise=True)
    do_render("cycles_64_1080p_denoise", "CYCLES", 1920, 1080, 64, denoise=True)
else:
    do_render("eevee_32_540p_run1", "BLENDER_EEVEE", 960, 540, 32, use_rt=False)
    do_render("eevee_32_540p_run2", "BLENDER_EEVEE", 960, 540, 32, use_rt=False)
    do_render("eevee_rt_32_540p", "BLENDER_EEVEE", 960, 540, 32, use_rt=True)
