"""System telemetry: CPU, RAM and GPU readings, the quality-gate check and /api/status.

Split out of studio/server.py. Shared state, constants and every server-level function are
reached through ``srv`` (studio.server, or __main__ when server.py runs directly); server.py
binds it at import time, so patches such as mock.patch.object(srv, "JOBS_DIR") reach this code.
"""

import ctypes
import os
import subprocess
import sys
import threading
import time

srv = None  # bound by studio/server.py at import time


# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# System, Telemetry and GPU Status
# ---------------------------------------------------------------------------
class FILETIME(ctypes.Structure):
    _fields_ = [("dwLowDateTime", ctypes.c_uint), ("dwHighDateTime", ctypes.c_uint)]


class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def get_cpu_usage() -> float:
    """Calculates system CPU utilization percentage via GetSystemTimes."""
    now = time.time()
    if now - srv._last_cpu_time < 0.4:
        return srv._cached_cpu_pct
    if not srv._is_windows or not srv._k:
        return 0.0
    try:
        i, k, u = srv.FILETIME(), srv.FILETIME(), srv.FILETIME()
        srv._k.GetSystemTimes(ctypes.byref(i), ctypes.byref(k), ctypes.byref(u))
        to_int = lambda ft: (ft.dwHighDateTime << 32) | ft.dwLowDateTime
        cur = (to_int(i), to_int(k), to_int(u))
        if srv._last_cpu_sample is not None:
            idle = cur[0] - srv._last_cpu_sample[0]
            tot = (cur[1] - srv._last_cpu_sample[1]) + (cur[2] - srv._last_cpu_sample[2])
            if tot > 0:
                srv._cached_cpu_pct = max(0.0, min(100.0, round(100.0 * (1.0 - (idle / tot)), 1)))
        srv._last_cpu_sample = cur
        srv._last_cpu_time = now
        return srv._cached_cpu_pct
    except Exception:
        return 0.0


def get_ram_usage() -> dict:
    """Returns physical RAM load percentage, used GB, and total GB."""
    if not srv._is_windows or not srv._k:
        return {"load_pct": 0, "used_gb": 0.0, "total_gb": 0.0}
    try:
        mem = srv.MEMORYSTATUSEX()
        mem.dwLength = ctypes.sizeof(srv.MEMORYSTATUSEX)
        srv._k.GlobalMemoryStatusEx(ctypes.byref(mem))
        tot = round(mem.ullTotalPhys / (1024**3), 1)
        used = round((mem.ullTotalPhys - mem.ullAvailPhys) / (1024**3), 1)
        return {
            "load_pct": int(mem.dwMemoryLoad),
            "used_gb": used,
            "total_gb": tot,
        }
    except Exception:
        return {"load_pct": 0, "used_gb": 0.0, "total_gb": 0.0}


_YOKLAMA_KILIDI = {"gpu": threading.Lock(), "kapi": threading.Lock()}
_yoklamalar: dict = {}      # name: (valid until, value)


def _sakla(ad: str, sor, sn):
    """Runs a probe that starts a process at most once per ``sn(value)`` seconds; concurrent requests share the result."""
    with _YOKLAMA_KILIDI[ad]:
        son, deger = _yoklamalar.get(ad, (0.0, None))
        if deger is None or time.monotonic() >= son:
            deger = sor()
            _yoklamalar[ad] = (time.monotonic() + sn(deger), deger)
        return deger


def get_gpu_info() -> dict:
    """GPU name, VRAM, compute capability, driver and utilization. The status line, the job poll and the estimates ask
    several times a second: one nvidia-smi answer serves them for 2 s."""
    return dict(_sakla("gpu", _nvidia_smi, lambda _: 2.0))


def _nvidia_smi() -> dict:
    try:
        cmd = [
            "nvidia-smi",
            "--query-gpu=name,memory.used,memory.total,compute_cap,driver_version,utilization.gpu,utilization.memory",
            "--format=csv,noheader,nounits",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=5, creationflags=srv.CF)
        if res.returncode == 0 and res.stdout.strip():
            lines = res.stdout.strip().splitlines()
            first = [item.strip() for item in lines[0].split(",")]
            if len(first) >= 5:
                name = first[0]
                used = int(float(first[1]))
                total = int(float(first[2]))
                cc = float(first[3])
                driver = first[4]
                util_gpu = int(float(first[5])) if len(first) > 5 and first[5].replace('.', '', 1).isdigit() else 0
                util_mem = int(float(first[6])) if len(first) > 6 and first[6].replace('.', '', 1).isdigit() else 0
                vram_pct = round((used / total) * 100, 1) if total > 0 else 0.0
                return {
                    "available": True,
                    "name": name,
                    "vram_used": used,
                    "vram_total": total,
                    "vram_used_mb": used,
                    "vram_total_mb": total,
                    "vram_used_mib": used,
                    "vram_total_mib": total,
                    "vram_pct": vram_pct,
                    "util_gpu_pct": util_gpu,
                    "util_mem_pct": util_mem,
                    "compute_cap": cc,
                    "driver": driver,
                    "error": None,
                }
    except Exception as e:
        return {
            "available": False,
            "name": "Bilinmeyen GPU",
            "vram_used": 0,
            "vram_total": 0,
            "vram_used_mb": 0,
            "vram_total_mb": 0,
            "vram_used_mib": 0,
            "vram_total_mib": 0,
            "vram_pct": 0.0,
            "util_gpu_pct": 0,
            "util_mem_pct": 0,
            "compute_cap": 0.0,
            "driver": "",
            "error": str(e),
        }
    return {
        "available": False,
        "name": "NVIDIA GPU bulunamadi",
        "vram_used": 0,
        "vram_total": 0,
        "vram_used_mb": 0,
        "vram_total_mb": 0,
        "vram_used_mib": 0,
        "vram_total_mib": 0,
        "vram_pct": 0.0,
        "util_gpu_pct": 0,
        "util_mem_pct": 0,
        "compute_cap": 0.0,
        "driver": "",
        "error": "nvidia-smi calistirilamadi",
    }


def get_system_telemetry() -> dict:
    """Returns combined live CPU, RAM, and GPU telemetry for the UI HUD."""
    gpu = srv.get_gpu_info()
    cpu_pct = srv.get_cpu_usage()
    ram = srv.get_ram_usage()
    return {
        "cpu_pct": cpu_pct,
        "ram_load_pct": ram["load_pct"],
        "ram_used_gb": ram["used_gb"],
        "ram_total_gb": ram["total_gb"],
        "gpu_available": gpu.get("available", False),
        "gpu_name": gpu.get("name", "NVIDIA GPU"),
        "gpu_util_pct": gpu.get("util_gpu_pct", 0),
        "gpu_vram_used_mb": gpu.get("vram_used_mb", 0),
        "gpu_vram_total_mb": gpu.get("vram_total_mb", 0),
        "gpu_vram_pct": gpu.get("vram_pct", 0.0),
    }


def get_gate_ready() -> tuple[bool, str]:
    """Are Python, OpenCV and NumPy available for the quality gate? Installed packages stay installed: a yes is kept
    for 10 minutes, a no for 10 s."""
    return _sakla("kapi", _kapi_yokla, lambda y: 600.0 if y[0] else 10.0)


def _kapi_yokla() -> tuple[bool, str]:
    python_bin = os.environ.get("VT_PYTHON", sys.executable)
    try:
        res = subprocess.run(
            [python_bin, "-I", "-c", "import cv2, numpy"],
            capture_output=True,
            timeout=5,
            creationflags=srv.CF,
        )
        if res.returncode == 0:
            return True, "Python 3, OpenCV ve NumPy hazir"
        return False, "OpenCV veya NumPy eksik ('pip install opencv-python numpy' gereklidir)"
    except Exception as e:
        return False, f"Python yoklanamadi: {e}"


def get_system_status() -> dict:
    """Returns engine, models, gate, and GPU status."""
    engine_bin = srv.get_engine_dir()
    engine_found = (engine_bin / "sd-cli.exe").exists()

    models_status = {}
    for f in srv.FILES:
        models_status[f] = (srv.MODEL_DIR / f).exists()
    all_models_found = all(models_status.values())

    gate_ready, gate_msg = srv.get_gate_ready()
    gpu = srv.get_gpu_info()
    active_job = srv.get_active_job()
    telemetry = srv.get_system_telemetry()
    z_image_ready = srv.check_z_image_ready()
    qwen_edit_ready = srv.check_qwen_edit_ready()
    qwen_edit_2511_ready = srv.check_qwen_edit_2511_ready()
    realvis_ready = srv.check_realvis_ready()

    ready = engine_found and all_models_found
    sinir = srv.profiller.kare_sinirlari((gpu or {}).get("vram_total_mb") or 0)

    return {
        "ready": ready,
        "engine": engine_found,
        "engine_ready": engine_found,
        "engine_path": str(engine_bin / "sd-cli.exe") if engine_found else None,
        "models": models_status,
        "models_ready": all_models_found,
        "z_image_ready": z_image_ready,
        "z_image_model": "Z-Image-Turbo (Q8_0 GGUF)" if z_image_ready else None,
        "qwen_edit_ready": qwen_edit_ready,
        "qwen_edit_model": "Qwen-Image-Edit-2509 (Q4_K_M GGUF)" if qwen_edit_ready else None,
        "qwen_edit_2511_ready": qwen_edit_2511_ready,
        "realvis_ready": realvis_ready,
        "gpu": gpu,
        "cpu": {"load_pct": telemetry["cpu_pct"]},
        "ram": {
            "load_pct": telemetry["ram_load_pct"],
            "used_gb": telemetry["ram_used_gb"],
            "total_gb": telemetry["ram_total_gb"],
        },
        "telemetry": telemetry,
        "gate_ready": gate_ready,
        "gate_message": gate_msg,
        "active_job": active_job,
        "active_film_id": srv._active_film_id,
        "mesgul": srv.surec.mesgul_bilgisi(),       # {"tur", "ad", "kimlik"} of any work on the card, or None
        "valid_frames": srv.VALID_FRAMES,
        "default_resolution": {"width": 640, "height": 384},
        "fps": 24,
        "max_frames": {
            "default": sinir["metin"],
            "single_scene_8gb": 243,
            "single_scene_4gb": 209,
            "init_img": sinir["ilk"],
            "end_img": sinir["son"],        # this card; the two below are fixed values for older clients
            "end_img_small_gpu": 175,
            "end_img_large_gpu": 192,
        },
        "profiles": srv.get_video_profiles_status(),
        "photo_engines": [
            {"id": "z_image_turbo", "label": "Z-Image-Turbo", "ready": z_image_ready},
            {"id": "qwen_edit", "label": srv.PHOTO_ENGINE_NAMES["qwen_edit"], "ready": qwen_edit_ready},
            {"id": "qwen_edit_2511", "label": srv.PHOTO_ENGINE_NAMES["qwen_edit_2511"], "ready": qwen_edit_2511_ready},
            {"id": "realvis_xl", "label": srv.PHOTO_ENGINE_NAMES["realvis_xl"], "ready": realvis_ready},
            {"id": "minimax_h3", "label": "MiniMax H3 (tek kare)", "ready": all_models_found},
        ],
        "photo_engine_params": srv.PHOTO_ENGINE_PARAMS,
    }
