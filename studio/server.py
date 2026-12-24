#!/usr/bin/env python3
"""VideoTurko Studio Web UI Server (studio/server.py).

Provides a local, secure HTTP backend for the VideoTurko Studio Web UI.
Uses standard Python library only (no pip dependencies required).
Binds strictly to loopback 127.0.0.1 (never 0.0.0.0) with path traversal protection.

Endpoints:
  GET  /                     -> Serves studio/index.html and static assets
  GET  /api/status           -> System, GPU, engine and model status
  POST /api/generate         -> Starts video generation job via scripts/uret.ps1
  GET  /api/job/<id>         -> Status, log tail, progress, and output paths
  POST /api/cancel           -> Graceful cancel (DUR) / taskkill for running job
  GET  /api/runs             -> List of past generations with video/pafta paths
  POST /api/upload           -> Upload First/Last frame image to girdi/
  GET  /media/<path>         -> Secure media serving with HTTP Range support

Code layout: this file keeps the paths, constants, shared state, the HTTP routers
(do_GET/do_POST) and main(). Helpers and route handlers live in studio/sunucu/
(see studio/sunucu/__init__.py); every name is re-exported here, so
`import studio.server as srv` and patches on srv work as before.
"""

import base64
import codecs
import ctypes
from ctypes import wintypes
import hashlib
import json
import mimetypes
import os
from pathlib import Path
import random
import re
import shutil
import socket
import subprocess
import sys
import tempfile

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
import threading
import time
import urllib.parse
import uuid
import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from socketserver import ThreadingMixIn

# ---------------------------------------------------------------------------
# Paths and Environment
# ---------------------------------------------------------------------------
ROOT = Path(os.environ.get("VT_ROOT", Path(__file__).resolve().parent.parent))
MODEL_DIR = Path(os.environ.get("VT_MODEL_DIR", ROOT / "model"))
RUNS_DIR = ROOT / "runs"
JOBS_DIR = RUNS_DIR / "studio_jobs"
MCP_JOBS_DIR = RUNS_DIR / "mcp_jobs"
FILM_JOBS_DIR = RUNS_DIR / "film_jobs"
SERIES_DIR = RUNS_DIR / "series"
MONTAJ_DIR = RUNS_DIR / "montaj"
ENHANCE_DIR = RUNS_DIR / "enhanced"
GIRDI_DIR = ROOT / "girdi"
STUDIO_DIR = ROOT / "studio"
OLAYLAR_FILE = RUNS_DIR / "olaylar.txt"
DUR_FILE = ROOT / "DUR"
GPU_LOCK_FILE = RUNS_DIR / "gpu.kilit"
CHARACTERS_FILE = GIRDI_DIR / "karakterler.json"
SABLONLAR_FILE = GIRDI_DIR / "sablonlar.json"
QUEUE_FILE = RUNS_DIR / "queue.json"

# Otomatik film motoru modülünü yükle
try:
    import otomatik_film
except ImportError:
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        import otomatik_film
    except ImportError:
        otomatik_film = None

_active_film_thread: threading.Thread | None = None
_active_film_id: str | None = None

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from studio import audio_ai, llm_bridge, media_editor, postprocess_parallel, series_ai, series_manager, series_routes
from studio.llm_bridge import (
    ALLOWED_FRAME_REFS,
    ALLOWED_MODEL_VARIANTS,
    ALLOWED_PROMPT_MODES,
    ALLOWED_VISUAL_STYLES,
    build_qwen_system_prompt,
    check_llm_ready,
    parse_qwen_film_script,
)

# ---------------------------------------------------------------------------
# Split modules (studio/sunucu/). Each one reaches this module's names through
# its `srv` attribute at call time, so tests that patch studio.server attributes
# (ROOT, JOBS_DIR, get_active_job, ...) still reach the moved code.
# ---------------------------------------------------------------------------
from studio.sunucu import (
    foto, profiller, surec, medya, iyilestirme, kayitlar, kuyruk, telemetri, isler, uretim,
    rota_is, rota_galeri, rota_uretim, rota_dosya, rota_kuyruk, rota_sonislem, rota_film, sayfa,
    film_yeniden, sure_tahmini, hiz_olcumu, dizi_ses, ek_rotalar,
    kutuphane, kutuphane_is, kutuphane_doldur, kutuphane_foto,
)

_SUNUCU_MODULES = (
    foto, profiller, surec, medya, iyilestirme, kayitlar, kuyruk, telemetri, isler, uretim,
    rota_is, rota_galeri, rota_uretim, rota_dosya, rota_kuyruk, rota_sonislem, rota_film, sayfa,
    film_yeniden, sure_tahmini, hiz_olcumu, dizi_ses, ek_rotalar,
    kutuphane, kutuphane_is, kutuphane_doldur, kutuphane_foto,
)
for _sunucu_mod in _SUNUCU_MODULES:
    _sunucu_mod.srv = sys.modules[__name__]

from studio.sunucu.foto import (
    get_engine_dir, check_z_image_ready, check_qwen_edit_ready, check_qwen_edit_2511_ready,
    check_realvis_ready, parse_photo_overrides, _set_arg, _overrides_dry_line,
    apply_photo_overrides,
)
from studio.sunucu.profiller import (
    _profile_engine_state, video_profile_unavailable_reason, get_video_profiles_status,
    resolve_video_profile,
)
from studio.sunucu.surec import (
    proc_info, is_process_alive, is_safe_subpath, resolve_media_path, _is_gpu_busy_for_llm,
    _run_qwen_cli, enhance_prompt_with_qwen, _film_dur_temizle, _film_eski_dur_temizle,
    _launch_film_job, _is_gpu_postprocess_busy,
)
from studio.sunucu.medya import (
    find_ffmpeg, convert_avi_to_mp4, check_audio_stream, get_video_info, stitch_video_clips,
)
from studio.sunucu.iyilestirme import (
    enhance_video,
)
from studio.sunucu.kayitlar import (
    load_characters, save_characters, load_presets, save_presets,
)
from studio.sunucu.kuyruk import (
    load_queue_from_disk, save_queue_to_disk, wait_for_active_job_completion, queue_worker_loop,
)
from studio.sunucu.telemetri import (
    FILETIME, MEMORYSTATUSEX, get_cpu_usage, get_ram_usage, get_gpu_info, get_system_telemetry,
    get_gate_ready, get_system_status,
)
from studio.sunucu.isler import (
    get_job_meta, get_job_state, get_active_job, parse_log_tail, get_job_all_log_lines,
    parse_progress_and_gate, clean_system_memory,
)
from studio.sunucu.uretim import (
    start_generation_job,
)
from studio.sunucu.rota_is import JobRoutesMixin
from studio.sunucu.rota_galeri import GalleryRoutesMixin
from studio.sunucu.rota_uretim import GenerateRoutesMixin
from studio.sunucu.rota_dosya import FileRoutesMixin
from studio.sunucu.rota_kuyruk import QueueRoutesMixin
from studio.sunucu.rota_sonislem import PostprocessRoutesMixin
from studio.sunucu.rota_film import FilmRoutesMixin
from studio.sunucu.sayfa import render_index_html

# Ensure runtime directories exist
JOBS_DIR.mkdir(parents=True, exist_ok=True)
SERIES_DIR.mkdir(parents=True, exist_ok=True)
FILM_JOBS_DIR.mkdir(parents=True, exist_ok=True)
GIRDI_DIR.mkdir(parents=True, exist_ok=True)
MONTAJ_DIR.mkdir(parents=True, exist_ok=True)
ENHANCE_DIR.mkdir(parents=True, exist_ok=True)

FILES = [
    "minimax_h3_fl2va_hyperflow_flash_14b-Q4_K_M.gguf",
    "qwen3vl_32b_minimax_h3-Q4_K_M.gguf",
    "minimax_h3_sol_vae_fp16.safetensors",
    "minimax_h3_audio_vae_fp32.safetensors",
]

Z_IMAGE_DIR = MODEL_DIR / "z_image_turbo"
Z_IMAGE_DIT = Z_IMAGE_DIR / "z_image_turbo-Q8_0.gguf"
Z_IMAGE_LLM = Z_IMAGE_DIR / "Qwen3-4B-Instruct-2507-Q8_0.gguf"
Z_IMAGE_VAE = Z_IMAGE_DIR / "ae.safetensors"

QWEN_EDIT_DIR = MODEL_DIR / "qwen_image_edit"
QWEN_EDIT_DIT = QWEN_EDIT_DIR / "Qwen-Image-Edit-2509-Q4_K_M.gguf"
QWEN_EDIT_LLM = QWEN_EDIT_DIR / "Qwen2.5-VL-7B-Instruct-Q4_K_M.gguf"
QWEN_EDIT_MMPROJ = QWEN_EDIT_DIR / "mmproj-Qwen2.5-VL-7B-Instruct-Q8_0.gguf"
QWEN_EDIT_VAE = QWEN_EDIT_DIR / "qwen_image_vae.safetensors"

# CHG-123: Qwen-Image-Edit-2511 shares the 2509 text encoder, mmproj and VAE; only the DiT differs.
QWEN_EDIT_2511_DIT = QWEN_EDIT_DIR / "qwen-image-edit-2511-Q4_K_M.gguf"

# CHG-123: RealVisXL V5.0 photoreal SDXL checkpoint + fp16-fix VAE (python scripts/indir_foto_modelleri.py --realvis)
REALVIS_DIR = MODEL_DIR / "realvis_xl"
REALVIS_CKPT = REALVIS_DIR / "RealVisXL_V5.0_fp16.safetensors"
REALVIS_VAE = REALVIS_DIR / "sdxl_vae_fp16_fix.safetensors"
REALVIS_NEGATIVE = (
    "(face asymmetry, eyes asymmetry, deformed eyes, open mouth), cartoon, anime, illustration, painting, "
    "3d render, cgi, plastic skin, blurry, lowres, jpeg artifacts, watermark, text, logo, "
    "extra fingers, deformed hands, nsfw, nudity"
)

# Qwen-Image-Edit 2509/2511: yerlesik negatif istem (ciplaklik engeli). Her zaman --negative-prompt olarak verilir;
# kullanicinin ek negatif istemi SONUNA eklenir, gelismis ayarlarla kaldirilamaz (REALVIS_NEGATIVE ile ayni desen).
QWEN_NEGATIVE = "nsfw, nudity, naked, explicit, sexual content"

QWEN_EDIT_MODELS = ("qwen_edit", "qwen_edit_2511")
PHOTO_ENGINE_NAMES = {
    "z_image_turbo": "Z-Image-Turbo",
    "qwen_edit": "Qwen-Image-Edit 2509",
    "qwen_edit_2511": "Qwen-Image-Edit 2511",
    "realvis_xl": "RealVisXL V5.0 (SDXL)",
}
# Yerlesik negatif istemli motorlar -> yerlesik metin (kullanicinin ek negatifi bunun SONUNA eklenir).
NEGATIVE_PROMPT_ENGINES = {
    "realvis_xl": REALVIS_NEGATIVE,
    "qwen_edit": QWEN_NEGATIVE,
    "qwen_edit_2511": QWEN_NEGATIVE,
}

# CHG-126: Fotograf Modu "Gelismis Ayarlar". Bos/None = motorun varsayilani (davranis degismez).
PHOTO_SAMPLERS = ("euler", "euler_a", "dpm++2m", "dpm++2m_sde", "dpm++2s_a", "lcm")
PHOTO_SCHEDULERS = ("discrete", "karras", "simple", "sgm_uniform", "exponential")


VALID_FRAMES = [56, 73, 90, 107, 124, 141, 158, 175, 192, 209, 226, 243]

# ---------------------------------------------------------------------------
# Istege bagli video hiz profilleri (scripts/uret.ps1 -Profil). Her profil GTX 1050 Ti 4 GB'ta OLCULMUS tek bir
# hucredir; yalniz yamali hiz motoruyla (engine\bin\HIZ_PAKETI.txt) kosar, stock motorda uret.ps1 [VT-E-PROFIL] atar.
# Profilsiz (bos) is eskisi gibi -W/-H ile kosar; VALID_FRAMES degismez (260 yalniz uzun260 icin).
# "patches": kare sayisina gore gereken yamalar (uret.ps1 ile ayni; yuksek832 x 124 bayraksiz olculdu: yama yok).
# ---------------------------------------------------------------------------
VIDEO_PROFILES = {
    "yuksek832": {
        "label": "Yüksek çözünürlük 832x480",
        "width": 832, "height": 480, "frames": [124, 141], "default_frames": 141,
        "patches": {124: [], 141: ["0021", "0024"]},
        "note": "141 kare ~55-56 dk, 124 kare ~45-46 dk (GTX 1050 Ti ölçümü)",
    },
    "yuksek896": {
        "label": "Yüksek çözünürlük 896x512",
        "width": 896, "height": 512, "frames": [124], "default_frames": 124,
        "patches": {124: ["0021", "0024"]},
        "note": "124 kare ~56-57,5 dk (GTX 1050 Ti ölçümü)",
    },
    "uzun260": {
        "label": "Uzun 260 kare (10,8 sn)",
        "width": 640, "height": 384, "frames": [260], "default_frames": 260,
        "patches": {260: ["0021", "0023"]},
        "note": "260 kare ~71 dk; bellek sınırına yakın, istem ~2000 karaktere kadar ölçüldü",
    },
}
_PROFILE_NONE = ("", "none", "null", "yok", "default", "varsayilan", "varsayılan")


# Fotograf motorlarinin hangi arayuz parametrelerini GERCEKTEN kullandigi (start_generation_job'daki komut kurulumundan).
PHOTO_ENGINE_PARAMS = {
    "z_image_turbo": {
        "init_img": True, "strength": True, "batch": True, "vram_mode": True, "vae_tiling": True,
        "refs": 0, "refs_required": False, "negative": False, "builtin_negative": False,
        "resolution": True, "advanced": True, "flow_shift": False, "seed": True,
        "defaults": {"steps": 8, "cfg_scale": 1.0, "sampling_method": "euler", "scheduler": "simple"},
        "resolution_note": "256-2048, 32'nin katı; aralık dışıysa 1344x768 / 768x1344 / 1024x1024",
    },
    "qwen_edit": {
        "init_img": False, "init_as_ref_fallback": True, "strength": False, "batch": True, "vram_mode": True,
        "vae_tiling": True, "refs": 4, "refs_required": True, "negative": True, "builtin_negative": True,
        "resolution": True, "advanced": True, "flow_shift": True, "seed": True,
        "defaults": {"steps": 20, "cfg_scale": 2.5, "sampling_method": "euler", "scheduler": None, "flow_shift": 3.0},
        "resolution_note": "256-2048, 32'nin katı; aralık dışıysa ilk referansın yönüne göre 1344x768 / 768x1344",
    },
    "qwen_edit_2511": {
        "init_img": False, "init_as_ref_fallback": True, "strength": False, "batch": True, "vram_mode": True,
        "vae_tiling": True, "refs": 4, "refs_required": True, "negative": True, "builtin_negative": True,
        "resolution": True, "advanced": True, "flow_shift": True, "seed": True,
        "defaults": {"steps": 20, "cfg_scale": 2.5, "sampling_method": "euler", "scheduler": None, "flow_shift": 3.0},
        "resolution_note": "256-2048, 32'nin katı; aralık dışıysa ilk referansın yönüne göre 1344x768 / 768x1344",
    },
    "realvis_xl": {
        "init_img": True, "strength": True, "batch": True, "vram_mode": True, "vae_tiling": True,
        "refs": 0, "refs_required": False, "negative": True, "builtin_negative": True,
        "resolution": True, "advanced": True, "flow_shift": False, "seed": True,
        "defaults": {"steps": 30, "cfg_scale": 5.0, "sampling_method": "dpm++2m", "scheduler": "karras"},
        "resolution_note": "uzun kenar 1024'ten küçükse SDXL kovasına (832x1216 / 1216x832 / 1024x1024) yuvarlanır",
    },
    "minimax_h3": {
        "init_img": True, "strength": False, "batch": False, "vram_mode": False, "vae_tiling": False,
        "refs": 0, "refs_required": False, "negative": False, "builtin_negative": False,
        "resolution": False, "orientation": True, "fixed_sizes": [[640, 384], [384, 640]],
        "advanced": False, "flow_shift": False, "seed": True,
        "defaults": {"steps": 6, "cfg_scale": 1.0, "frames": 56},
        "resolution_note": "sabit 640x384 (yükseklik > genişlik ise 384x640); 56 karelik videonun orta karesi",
    },
}

DEFAULT_PORT = 7860
MAX_PORT_SEARCH = 7880
HOST = "127.0.0.1"
CF = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)

# uret.ps1 exit code descriptions
EXIT_CODES = {
    "0": "GECTI (Basarili)",
    "1": "HATA (Log dosyasini inceleyin)",
    "2": "DURDURULDU (DUR dosyasi)",
    "5": "RED (Kalite kapisi gecilemedi)",
    "6": "KAPI CALISMADI (Python/OpenCV eksik)",
}

# ---------------------------------------------------------------------------
# Windows Process Inspection (kernel32 GetProcessTimes / PID reuse safe)
# ---------------------------------------------------------------------------
_is_windows = os.name == "nt"
if _is_windows:
    try:
        _k = ctypes.WinDLL("kernel32", use_last_error=True)
        _k.OpenProcess.restype = wintypes.HANDLE
        _k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        _k.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
        _k.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        _k.CloseHandle.argtypes = [wintypes.HANDLE]
    except Exception:
        _k = None
else:
    _k = None


_postprocess_tasks: dict[str, dict] = {}
_postprocess_lock = threading.Lock()


# ---------------------------------------------------------------------------
# Character Presets (Actor Lock)
# ---------------------------------------------------------------------------
DEFAULT_CHARACTERS = []


# ---------------------------------------------------------------------------
# Background Queue Manager
# ---------------------------------------------------------------------------
_job_queue: list[dict] = []
_queue_lock = threading.RLock()


_last_cpu_time = 0.0
_last_cpu_sample = None
_cached_cpu_pct = 0.0


# ---------------------------------------------------------------------------
# Job Management
# ---------------------------------------------------------------------------
JID_PATTERN = re.compile(r"^\d{8}-\d{6}-[0-9a-f]{6}$")


# ---------------------------------------------------------------------------
# HTTP Server and Request Handler
# ---------------------------------------------------------------------------
class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class StudioRequestHandler(
    JobRoutesMixin,
    GalleryRoutesMixin,
    GenerateRoutesMixin,
    FileRoutesMixin,
    QueueRoutesMixin,
    PostprocessRoutesMixin,
    FilmRoutesMixin,
    BaseHTTPRequestHandler,
):
    server_version = "VideoTurkoStudio/1.0"

    def log_message(self, format, *args):
        # Concise logging to avoid console clutter
        pass

    def send_security_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Access-Control-Allow-Origin", f"http://{HOST}:{self.server.server_port}")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Range")

    def send_json(self, data: dict | list, status_code: int = 200):
        try:
            body = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_security_headers()
            self.end_headers()
            self.wfile.write(body)
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, OSError):
            pass

    def send_error_json(self, message: str, status_code: int = 400):
        self.send_json({"error": message, "status": status_code}, status_code=status_code)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_security_headers()
        self.end_headers()

    # -----------------------------------------------------------------------
    # GET Router
    # -----------------------------------------------------------------------
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        # 1. API: System Status
        if path == "/api/status":
            self.send_json(get_system_status())
            return

        # 2. API: Job Status
        if path.startswith("/api/job/"):
            jid = path[len("/api/job/") :].strip("/")
            self.handle_get_job(jid, parsed)
            return

        # 3. API: Past Runs Gallery
        if path == "/api/runs":
            self.handle_get_runs()
            return

        # 3.1. API: Cached First-Frame Video Thumbnail
        if path == "/api/video_thumb":
            self.handle_get_video_thumb(parsed.query if parsed else "")
            return

        # 4. API: Character Presets
        if path == "/api/characters":
            self.send_json({"success": True, "characters": load_characters()})
            return

        # 4.1. API: Prompt Presets
        if path == "/api/presets":
            self.send_json({"success": True, "presets": load_presets()})
            return

        # 5. API: Generation Queue
        if path == "/api/queue":
            self.handle_get_queue()
            return

        # 6. API: Auto-Chain Film Status & List
        if path == "/api/film/status":
            self.handle_get_film_status(parsed.query if parsed else "")
            return

        if path == "/api/film/list":
            self.handle_get_film_list()
            return

        if path == "/api/film/preview":
            self.handle_get_film_preview(parsed.query if parsed else "")
            return

        # 6.5. API: Postprocess (Upscale / FPS Boost) Status
        if path == "/api/postprocess_status":
            self.handle_get_postprocess_status(parsed.query if parsed else "")
            return

        if path == "/api/audio/status":
            audio_ai.handle_get_audio_status(self, sys.modules[__name__])
            return

        # 6.6. API: Qwen Prompt Status
        if path == "/api/prompt/status":
            st = check_llm_ready()
            st["job_running"] = _is_gpu_busy_for_llm()
            self.send_json({"success": True, **st})
            return

        # 6.7. API: Mini Series GET
        if path == "/api/series" or path.startswith("/api/series/"):
            if series_routes.handle_series_get(self, path, sys.modules[__name__]):
                return

        # 6.7.1. API: feature modules (retake, estimates, speed test, series voices)
        if path.startswith("/api/") and ek_rotalar.get_yonlendir(self, path, parsed.query):
            return

        # 6.8. Favicon SVG
        if path == "/favicon.ico":
            svg = (
                b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><path fill="#1f1f1f" d="M0 0h16v16H0z"/>'
                b'<path fill="#d9322a" d="M1 2h14v3H1z"/>'
                b'<path fill="#ededed" d="M3 6h3.25L8 10.67 9.75 6H13l-3 8H6z"/></svg>'
            )
            self.send_response(200)
            self.send_header("Content-Type", "image/svg+xml")
            self.send_header("Content-Length", str(len(svg)))
            self.end_headers()
            self.wfile.write(svg)
            return

        # 7. Media Serving (/media/<path>) with Range Support
        if path.startswith("/media/"):
            media_subpath = path[len("/media/") :]
            self.handle_serve_media(media_subpath)
            return

        # 8. Static Assets (studio/*)
        self.handle_serve_static(path)

    # -----------------------------------------------------------------------
    # POST Router
    # -----------------------------------------------------------------------
    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/generate":
            self.handle_post_generate()
            return

        if path == "/api/cancel":
            self.handle_post_cancel()
            return

        if path == "/api/cancel_all":
            self.handle_post_cancel_all()
            return

        if path == "/api/upload":
            self.handle_post_upload()
            return

        if path == "/api/extract_frame":
            self.handle_post_extract_frame()
            return

        if path == "/api/convert_to_mp4":
            self.handle_post_convert_to_mp4()
            return

        if path == "/api/queue/add":
            self.handle_post_queue_add()
            return

        if path == "/api/queue/remove":
            self.handle_post_queue_remove()
            return

        if path == "/api/queue/clear":
            self.handle_post_queue_clear()
            return

        if path == "/api/characters":
            self.handle_post_characters()
            return

        if path == "/api/characters/delete":
            self.handle_post_characters_delete()
            return

        if path == "/api/presets":
            self.handle_post_presets()
            return

        if path == "/api/presets/delete":
            self.handle_post_presets_delete()
            return

        if path == "/api/stitch_clips":
            self.handle_post_stitch_clips()
            return

        if path == "/api/enhance_video":
            self.handle_post_enhance_video()
            return

        if path == "/api/fps_boost":
            self.handle_post_fps_boost()
            return

        if path == "/api/media/edit":
            media_editor.handle_post_media_edit(self, sys.modules[__name__])
            return

        if path == "/api/upload_audio":
            media_editor.handle_upload_audio(self, sys.modules[__name__])
            return

        if path == "/api/audio/generate":
            audio_ai.handle_post_audio_generate(self, sys.modules[__name__])
            return

        if path == "/api/restart":
            self.handle_post_restart()
            return

        if path == "/api/film/start":
            self.handle_post_film_start()
            return

        if path == "/api/film/resume":
            self.handle_post_film_resume()
            return

        if path == "/api/film/action":
            self.handle_post_film_action()
            return

        if path == "/api/film/cancel":
            self.handle_post_film_cancel()
            return

        if path == "/api/clean_memory":
            details = clean_system_memory()
            self.send_json({
                "success": True,
                "message": "RAM ve GPU önbelleği başarıyla temizlendi",
                "details": details,
            })
            return

        if path == "/api/prompt/enhance":
            self.handle_post_prompt_enhance()
            return

        if path == "/api/film/generate_script":
            self.handle_post_film_generate_script()
            return

        if ek_rotalar.post_yonlendir(self, path):
            return

        if path.startswith("/api/series/"):
            length = int(self.headers.get("Content-Length", 0))
            if length <= 0 or length > 500000:
                self.send_error_json("Geçersiz istek boyutu", 400)
                return
            try:
                body = json.loads(self.rfile.read(length).decode("utf-8"))
            except Exception as e:
                self.send_error_json(f"JSON çözümlenemedi: {e}", 400)
                return
            if series_routes.handle_series_post(self, path, body, sys.modules[__name__]):
                return

        self.send_error_json("Bilinmeyen endpoint", 404)


# ---------------------------------------------------------------------------
# Server Startup
# ---------------------------------------------------------------------------
def find_available_port(host: str, start_port: int, max_port: int) -> int:
    """Finds first available TCP port on host within range."""
    for port in range(start_port, max_port + 1):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind((host, port))
                return port
            except OSError:
                continue
    raise RuntimeError(f"{host} üzerinde {start_port}-{max_port} aralığında boş port bulunamadı.")


def main():
    import argparse

    parser = argparse.ArgumentParser(description="VideoTurko Studio Web UI Server")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Port numarası (varsayılan: 7860)")
    parser.add_argument("--no-browser", action="store_true", help="Tarayıcıyı otomatik açma")
    args = parser.parse_args()

    port = find_available_port(HOST, args.port, MAX_PORT_SEARCH)
    server_address = (HOST, port)
    httpd = ThreadedHTTPServer(server_address, StudioRequestHandler)

    # Initialize queue and start background worker
    load_queue_from_disk()
    threading.Thread(target=queue_worker_loop, daemon=True).start()

    url = f"http://{HOST}:{port}"
    print("=" * 66)
    print("  VideoTurko Studio Web UI")
    print(f"  Sunucu Adresi  : {url}")
    print(f"  Calisma Dizini : {ROOT}")
    print("  Durdurmak icin : Ctrl + C")
    print("=" * 66)

    if not args.no_browser:
        def open_browser():
            time.sleep(1.2)
            try:
                webbrowser.open_new_tab(url)
            except Exception:
                pass

        threading.Thread(target=open_browser, daemon=True).start()

    def sig_handler(signum, frame):
        print("\n[Signal] Kapatma sinyali alindi...")
        wait_for_active_job_completion(timeout_sec=3600)
        try:
            httpd.server_close()
        except Exception:
            pass
        sys.exit(0)

    try:
        import signal
        signal.signal(signal.SIGINT, sig_handler)
        if hasattr(signal, "SIGTERM"):
            signal.signal(signal.SIGTERM, sig_handler)
    except Exception:
        pass

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nVideoTurko Studio sunucusu kapatiliyor...")
    finally:
        wait_for_active_job_completion(timeout_sec=3600)
        httpd.server_close()


if __name__ == "__main__":
    main()
