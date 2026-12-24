import subprocess, time, ctypes, json, pathlib, sys
from ctypes import wintypes

HERE = pathlib.Path(__file__).parent
BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"

class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]

def peak_rss_mb(handle):
    pmc = PROCESS_MEMORY_COUNTERS()
    pmc.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
    ok = ctypes.windll.psapi.GetProcessMemoryInfo(wintypes.HANDLE(handle), ctypes.byref(pmc), pmc.cb)
    return round(pmc.PeakWorkingSetSize / (1024 * 1024), 1) if ok else None

runs = [
    ("cycles", "default", 420),
    ("eevee", "opengl", 300),
    ("eevee", "vulkan", 300),
]

summary = []
for suite, backend, timeout_s in runs:
    cmd = [BLENDER, "-b", "--factory-startup", "--python-exit-code", "1"]
    if backend != "default":
        cmd += ["--gpu-backend", backend]
    cmd += ["--python", str(HERE / "benchmark_render.py"), "--", suite, backend]
    log_path = HERE / f"log_{suite}_{backend}.txt"
    t0 = time.perf_counter()
    with open(log_path, "w", encoding="utf-8") as lf:
        p = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT)
        timed_out = False
        try:
            p.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            timed_out = True
            p.kill()
            p.wait()
        wall = time.perf_counter() - t0
        rss = peak_rss_mb(p._handle)
    entry = {"suite": suite, "backend_arg": backend, "exit_code": p.returncode, "timed_out": timed_out, "total_wall_s": round(wall, 2), "peak_working_set_mb": rss}
    res_file = HERE / f"bench_results_{suite}_{backend}.json"
    if res_file.exists():
        entry["results"] = json.loads(res_file.read_text(encoding="utf-8"))["results"]
    summary.append(entry)
    print(json.dumps(entry, indent=2), flush=True)
    (HERE / "benchmark_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
