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
"""

import base64
import codecs
import ctypes
from ctypes import wintypes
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

# Ensure runtime directories exist
JOBS_DIR.mkdir(parents=True, exist_ok=True)
SERIES_DIR.mkdir(parents=True, exist_ok=True)
FILM_JOBS_DIR.mkdir(parents=True, exist_ok=True)
GIRDI_DIR.mkdir(parents=True, exist_ok=True)
MONTAJ_DIR.mkdir(parents=True, exist_ok=True)
ENHANCE_DIR.mkdir(parents=True, exist_ok=True)

# Engine path resolution (VT_ENGINE_BIN, engine/secili_motor.json, RTX 5060 sm_120, then engine/bin)
def get_engine_dir() -> Path:
    if "VT_ENGINE_BIN" in os.environ:
        return Path(os.environ["VT_ENGINE_BIN"])
    secili_json = ROOT / "engine" / "secili_motor.json"
    if secili_json.exists():
        try:
            with open(secili_json, "r", encoding="utf-8") as f:
                data = json.load(f)
                if data.get("bin"):
                    p = ROOT / Path(data["bin"].replace("/", os.sep))
                    if (p / "sd-cli.exe").exists():
                        return p
        except Exception:
            pass
    sm120 = ROOT / "engine" / "bin_sm120"
    if (sm120 / "sd-cli.exe").exists():
        return sm120
    return ROOT / "engine" / "bin"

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

def check_z_image_ready() -> bool:
    return all(f.exists() for f in [Z_IMAGE_DIT, Z_IMAGE_LLM, Z_IMAGE_VAE])

QWEN_EDIT_DIR = MODEL_DIR / "qwen_image_edit"
QWEN_EDIT_DIT = QWEN_EDIT_DIR / "Qwen-Image-Edit-2509-Q4_K_M.gguf"
QWEN_EDIT_LLM = QWEN_EDIT_DIR / "Qwen2.5-VL-7B-Instruct-Q4_K_M.gguf"
QWEN_EDIT_MMPROJ = QWEN_EDIT_DIR / "mmproj-Qwen2.5-VL-7B-Instruct-Q8_0.gguf"
QWEN_EDIT_VAE = QWEN_EDIT_DIR / "qwen_image_vae.safetensors"

def check_qwen_edit_ready() -> bool:
    return all(f.exists() for f in [QWEN_EDIT_DIT, QWEN_EDIT_LLM, QWEN_EDIT_MMPROJ, QWEN_EDIT_VAE])

VALID_FRAMES = [56, 73, 90, 107, 124, 141, 158, 175, 192, 209, 226, 243]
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


def proc_info(pid):
    """Returns (is_alive, start_time_filetime) or None."""
    if not pid:
        return None
    if _is_windows and _k:
        try:
            h = _k.OpenProcess(0x1000 | 0x100000, False, int(pid))
        except (TypeError, ValueError, OverflowError):
            return None
        if not h:
            return None
        try:
            t = [wintypes.FILETIME() for _ in range(4)]
            if not _k.GetProcessTimes(h, *[ctypes.byref(x) for x in t]):
                return None
            alive = _k.WaitForSingleObject(h, 0) == 0x102
            ctime = (t[0].dwHighDateTime << 32) | t[0].dwLowDateTime
            return alive, ctime
        finally:
            _k.CloseHandle(h)
    else:
        # Fallback for non-Windows platforms
        try:
            os.kill(int(pid), 0)
            return True, 0
        except OSError:
            return False, 0


def is_process_alive(job_meta: dict) -> bool:
    """Verifies that the process with the stored PID and start time is still active."""
    pid = job_meta.get("pid")
    if not pid:
        return False
    info = proc_info(pid)
    if not info or not info[0]:
        return False
    expected_ctime = job_meta.get("ctime")
    if expected_ctime and info[1] and info[1] != expected_ctime:
        return False
    return True


# ---------------------------------------------------------------------------
# Path Traversal and Security Helpers
# ---------------------------------------------------------------------------
def is_safe_subpath(target_path: Path, allowed_roots: list) -> bool:
    """Strictly checks whether target_path resolves inside one of allowed_roots.

    Rejects '..' components, drive letters escaping root, UNC paths, and symlink escapes.
    """
    raw_str = str(target_path).replace("\\", "/")
    # Reject dangerous sequences
    if any(part == ".." for part in raw_str.split("/")):
        return False
    if raw_str.startswith("//") or raw_str.startswith("/?/") or raw_str.startswith("/./"):
        return False

    try:
        resolved = target_path.resolve()
    except (OSError, RuntimeError):
        return False

    for root in allowed_roots:
        try:
            resolved_root = Path(root).resolve()
            common = os.path.commonpath([str(resolved), str(resolved_root)])
            if os.path.normcase(common) == os.path.normcase(str(resolved_root)):
                return True
        except (ValueError, OSError):
            continue
    return False


def resolve_media_path(raw_path: str, allowed_roots: list | None = None) -> Path | None:
    """Normalizes a media URL, relative path, or file path and validates it against allowed_roots."""
    if not raw_path:
        return None
    s = str(raw_path).strip()
    if not s:
        return None

    # Strip full HTTP(S) origin if browser passed element.src instead of relative URL
    if s.startswith("http://") or s.startswith("https://"):
        parsed = urllib.parse.urlparse(s)
        s = parsed.path or ""

    # Strip query strings / fragments and decode %XX sequences
    s = s.split("?", 1)[0].split("#", 1)[0]
    s = urllib.parse.unquote(s).replace("\\", "/").strip()
    if not s:
        return None

    if s.startswith("/media/runs/"):
        cand = RUNS_DIR / s[len("/media/runs/") :]
    elif s.startswith("/media/girdi/"):
        cand = GIRDI_DIR / s[len("/media/girdi/") :]
    elif s.startswith("/media/montaj/"):
        cand = MONTAJ_DIR / s[len("/media/montaj/") :]
    elif s.startswith("/media/enhanced/"):
        cand = ENHANCE_DIR / s[len("/media/enhanced/") :]
    elif s.startswith("/media/studio_jobs/"):
        cand = RUNS_DIR / s[len("/media/") :]
    elif s.startswith("/media/"):
        sub = s[len("/media/") :]
        cand_runs = RUNS_DIR / sub
        cand_girdi = GIRDI_DIR / sub
        cand = cand_runs if cand_runs.exists() or not cand_girdi.exists() else cand_girdi
    elif s.startswith("runs/") or s.startswith("girdi/"):
        cand = ROOT / s
    else:
        cand = Path(s)
        if not cand.is_absolute():
            cand = ROOT / cand

    roots = allowed_roots if allowed_roots is not None else [RUNS_DIR, GIRDI_DIR]
    if not is_safe_subpath(cand, roots):
        return None
    return cand


    try:
        os.unlink(tmp_file)
    except OSError:
        pass


def _is_gpu_busy_for_llm() -> bool:
    """Returns True if a GPU job or active film render is running (allows onay_bekliyor pause)."""
    if get_active_job():
        return True
    if _active_film_thread and _active_film_thread.is_alive():
        if _active_film_id:
            durum_f = FILM_JOBS_DIR / _active_film_id / "film_durum.json"
            if durum_f.is_file():
                try:
                    st = json.loads(durum_f.read_text(encoding="utf-8")).get("durum")
                    if st == "onay_bekliyor":
                        return False
                except Exception:
                    pass
        return True
    return False


def _run_qwen_cli(system_prompt: str, user_prompt: str, model_variant: str = "censored", max_tokens: int = 512, temperature: float = 0.6):
    return llm_bridge.run_qwen_cli(
        system_prompt,
        user_prompt,
        model_variant=model_variant,
        max_tokens=max_tokens,
        temperature=temperature,
        subprocess_run=subprocess.run,
    )


def enhance_prompt_with_qwen(
    prompt: str,
    mode: str = "cinematic",
    frames: int = 209,
    frame_ref: str = "none",
    visual_style: str = "auto",
    include_audio: bool = True,
    model_variant: str = "censored",
    character_context: str = "",
):
    return llm_bridge.enhance_prompt_with_qwen(
        prompt=prompt,
        mode=mode,
        frames=frames,
        frame_ref=frame_ref,
        visual_style=visual_style,
        include_audio=include_audio,
        model_variant=model_variant,
        character_context=character_context,
        is_gpu_busy_fn=_is_gpu_busy_for_llm,
        qwen_runner=_run_qwen_cli,
    )


def _launch_film_job(senaryo: dict) -> str:
    """Starts an automatic multi-scene film job in background and returns film_id."""
    global _active_film_id, _active_film_thread
    film_id = time.strftime("film_%Y%m%d_%H%M%S_") + uuid.uuid4().hex[:6]
    film_dir = FILM_JOBS_DIR / film_id
    film_dir.mkdir(parents=True, exist_ok=True)

    def _worker():
        global _active_film_id
        _active_film_id = film_id
        try:
            clean_system_memory()
            if otomatik_film:
                otomatik_film.film_uret(senaryo, cikti_klasoru=film_dir, film_id=film_id)
        except Exception as e:
            try:
                (film_dir / "film_durum.json").write_text(
                    json.dumps({"film_id": film_id, "durum": "hata", "hata": str(e)}, ensure_ascii=False),
                    encoding="utf-8",
                )
            except Exception:
                pass
        finally:
            if _active_film_id == film_id:
                _active_film_id = None

    _active_film_thread = threading.Thread(target=_worker, daemon=True)
    _active_film_thread.start()
    return film_id


def _is_gpu_postprocess_busy() -> bool:
    """Prevents two simultaneous GPU RIFE or Real-ESRGAN jobs from exhausting VRAM."""
    with _postprocess_lock:
        return any(
            t.get("status") == "running" and t.get("uses_gpu")
            for t in _postprocess_tasks.values()
        )


def find_ffmpeg() -> str | None:
    """Finds ffmpeg binary in VT_FFMPEG, engine/bin, system PATH, or standard installation paths."""
    if "VT_FFMPEG" in os.environ and Path(os.environ["VT_FFMPEG"]).exists():
        return os.environ["VT_FFMPEG"]

    # Check engine bin
    engine_bin = get_engine_dir()
    candidate = engine_bin / ("ffmpeg.exe" if sys.platform == "win32" else "ffmpeg")
    if candidate.exists():
        return str(candidate)

    # Check system PATH via shutil.which
    which_ff = shutil.which("ffmpeg")
    if which_ff:
        return which_ff

    # Check common standard locations on Windows
    if sys.platform == "win32":
        std_paths = [
            Path("C:/ffmpeg/bin/ffmpeg.exe"),
            Path("C:/Program Files/ffmpeg/bin/ffmpeg.exe"),
            Path("C:/ffmpeg/ffmpeg.exe"),
        ]
        for p in std_paths:
            if p.exists():
                return str(p)
    return None


def convert_avi_to_mp4(avi_path: Path, mp4_path: Path = None, target_fps: int = 24) -> tuple[bool, Path | None, str | None]:
    """
    Converts an AVI video to visually lossless H.264/AAC MP4 with web/mobile streaming optimization (+faststart).
    Supports target_fps (12, 16, 24, 30, 60) with accurate playback retiming and framerate adaptation.
    Returns (success, output_path, error_message).
    """
    if not avi_path.exists():
        return False, None, f"Kaynak AVI dosyası bulunamadı: {avi_path}"

    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        return False, None, "FFmpeg bulunamadı. Lütfen FFmpeg kurun veya VT_FFMPEG ortam değişkenini ayarlayın."

    if mp4_path is None:
        mp4_path = avi_path.with_suffix(".mp4")

    has_audio = check_audio_stream(avi_path)

    try:
        fps_val = int(target_fps) if target_fps else 24
    except (ValueError, TypeError):
        fps_val = 24

    cmd = [
        ffmpeg,
        "-y",
        "-i", str(avi_path.resolve()),
    ]

    # Video & Audio filtering based on target_fps (MiniMax H3 AVI native output is 24 fps)
    # Audio duration and pitch are strictly preserved 1:1. Never apply artificial atempo or slow-down distortion.
    if fps_val in (30, 60):
        # Framerate boost / Motion interpolation (audio timing untouched 1:1)
        cmd.extend([
            "-filter:v", f"framerate=fps={fps_val}",
        ])
    elif fps_val != 24 and 1 <= fps_val <= 120:
        # Framerate adaptation without changing audio pitch/timing
        cmd.extend([
            "-filter:v", f"framerate=fps={fps_val}",
        ])

    cmd.extend([
        "-c:v", "libx264",
        "-crf", "17",
        "-preset", "fast",
        "-pix_fmt", "yuv420p",
    ])

    if has_audio:
        cmd.extend(["-c:a", "aac", "-b:a", "192k"])
    else:
        cmd.append("-an")

    cmd.extend([
        "-movflags", "+faststart",
        str(mp4_path.resolve())
    ])

    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=120, creationflags=CF)
        if res.returncode == 0 and mp4_path.exists() and mp4_path.stat().st_size > 500:
            return True, mp4_path, None
        err_msg = res.stderr[-400:].strip() if res.stderr else f"Çıkış kodu {res.returncode}"
        return False, None, f"FFmpeg dönüştürme hatası: {err_msg}"
    except subprocess.TimeoutExpired:
        return False, None, "FFmpeg dönüştürme işlemi zaman aşımına uğradı (120 sn)."
    except Exception as e:
        return False, None, str(e)


def check_audio_stream(video_path: Path) -> bool:
    """Checks whether the given video file contains an audio stream using ffprobe."""
    ffmpeg_bin = find_ffmpeg()
    if not ffmpeg_bin:
        return False
    ffprobe_bin = str(Path(ffmpeg_bin).parent / "ffprobe.exe")
    if not Path(ffprobe_bin).exists():
        ffprobe_bin = "ffprobe"
    try:
        res = subprocess.run(
            [ffprobe_bin, "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(video_path.resolve())],
            capture_output=True, text=True, timeout=10, creationflags=CF
        )
        return "audio" in res.stdout
    except Exception:
        return False


def get_video_info(video_path: Path) -> tuple[float, float]:
    """Returns (duration_sec, fps) using ffprobe, or (0.0, 24.0) on failure."""
    ffmpeg_bin = find_ffmpeg()
    if not ffmpeg_bin:
        return 0.0, 24.0
    ffprobe_bin = str(Path(ffmpeg_bin).parent / ("ffprobe.exe" if sys.platform == "win32" else "ffprobe"))
    if not Path(ffprobe_bin).exists():
        ffprobe_bin = "ffprobe"
    try:
        res = subprocess.run(
            [
                ffprobe_bin, "-v", "error",
                "-select_streams", "v:0",
                "-show_entries", "stream=r_frame_rate,duration:format=duration",
                "-of", "json",
                str(video_path.resolve()),
            ],
            capture_output=True, text=True, timeout=10, creationflags=CF
        )
        if res.returncode != 0 or not res.stdout.strip():
            return 0.0, 24.0
        info = json.loads(res.stdout)
        dur = 0.0
        fps = 24.0
        streams = info.get("streams") or []
        if streams:
            st = streams[0]
            if st.get("duration"):
                dur = float(st["duration"])
            rate = str(st.get("r_frame_rate") or "")
            if "/" in rate:
                num, den = rate.split("/", 1)
                if float(den) > 0:
                    fps = float(num) / float(den)
            elif rate:
                fps = float(rate)
        if dur <= 0 and info.get("format", {}).get("duration"):
            dur = float(info["format"]["duration"])
        return max(0.0, dur), max(1.0, fps)
    except Exception:
        return 0.0, 24.0


_postprocess_tasks: dict[str, dict] = {}
_postprocess_lock = threading.Lock()


def stitch_video_clips(clip_paths: list[Path], output_path: Path) -> tuple[bool, Path | None, str | None]:
    """Stitches multiple video clips into a single video file using FFmpeg filter_complex concat."""
    ffmpeg_bin = find_ffmpeg()
    if not ffmpeg_bin:
        return False, None, "FFmpeg bulunamadı. Lütfen FFmpeg kurun veya VT_FFMPEG ortam değişkenini ayarlayın."

    if not clip_paths or len(clip_paths) < 2:
        return False, None, "En az 2 klip seçilmelidir."

    for cp in clip_paths:
        if not cp.is_file():
            return False, None, f"Klip dosyası bulunamadı: {cp.name}"

    output_path.parent.mkdir(parents=True, exist_ok=True)

    cmd = [ffmpeg_bin, "-y"]
    filter_parts = []
    concat_inputs = []

    has_audio_map = [check_audio_stream(cp) for cp in clip_paths]
    all_have_audio = all(has_audio_map)

    for idx, cp in enumerate(clip_paths):
        cmd.extend(["-i", str(cp.resolve())])
        filter_parts.append(f"[{idx}:v]scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=24[v{idx}]")
        if all_have_audio:
            filter_parts.append(f"[{idx}:a]aformat=sample_rates=48000:channel_layouts=stereo[a{idx}]")
            concat_inputs.append(f"[v{idx}][a{idx}]")
        else:
            concat_inputs.append(f"[v{idx}]")

    n = len(clip_paths)
    if all_have_audio:
        concat_str = "".join(concat_inputs) + f"concat=n={n}:v=1:a=1[outv][outa]"
        filter_complex = ";".join(filter_parts) + ";" + concat_str
        cmd.extend([
            "-filter_complex", filter_complex,
            "-map", "[outv]",
            "-map", "[outa]",
            "-c:v", "libx264",
            "-crf", "17",
            "-preset", "fast",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            "-movflags", "+faststart",
            str(output_path.resolve())
        ])
    else:
        concat_str = "".join(concat_inputs) + f"concat=n={n}:v=1:a=0[outv]"
        filter_complex = ";".join(filter_parts) + ";" + concat_str
        cmd.extend([
            "-filter_complex", filter_complex,
            "-map", "[outv]",
            "-c:v", "libx264",
            "-crf", "17",
            "-preset", "fast",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            str(output_path.resolve())
        ])

    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=300, creationflags=CF)
        if res.returncode == 0 and output_path.exists() and output_path.stat().st_size > 500:
            return True, output_path, None
        err_msg = res.stderr[-500:].strip() if res.stderr else f"Çıkış kodu {res.returncode}"
        return False, None, f"FFmpeg montaj hatası: {err_msg}"
    except subprocess.TimeoutExpired:
        return False, None, "Klip montajı zaman aşımına uğradı (300 sn)."
    except Exception as e:
        return False, None, str(e)


def enhance_video(
    input_path: Path,
    output_path: Path,
    scale_mode: str = "1080p",
    target_fps: int = 60,
    sharpen: bool = True,
    mi_mode: str = "mci",
    denoise: bool = False,
    color_grade: bool = False,
    normalize_audio: bool = False,
    crf: int = 17,
    ai_upscale: bool = False,
    cas_sharpen: bool = False,
    deband: bool = False,
    deshake: bool = False,
    film_grain: bool = False,
    progress_cb=None,
) -> tuple[bool, Path | None, str | None]:
    """Upscales video using Lanczos interpolation, applies unsharp mask, and optionally interpolates FPS with FFmpeg minterpolate."""
    ffmpeg_bin = find_ffmpeg()
    if not ffmpeg_bin:
        return False, None, "FFmpeg bulunamadı."
    if not input_path.is_file():
        return False, None, f"Girdi videosu bulunamadı: {input_path}"

    # High-quality MP4 input preference: If an AVI is passed, use its MP4 sibling or auto-convert at native duration
    if input_path.suffix.lower() == ".avi":
        sibling_mp4 = input_path.with_suffix(".mp4")
        if sibling_mp4.is_file():
            input_path = sibling_mp4
        else:
            job_file = input_path.parent / "job.json"
            job_fps = 24
            if job_file.is_file():
                try:
                    with open(job_file, "r", encoding="utf-8") as jf:
                        meta = json.load(jf)
                        job_fps = int(meta.get("fps", 24))
                except Exception:
                    pass
            ok_c, conv_p, _ = convert_avi_to_mp4(input_path, sibling_mp4, target_fps=job_fps)
            if ok_c and conv_p and conv_p.is_file():
                input_path = conv_p

    output_path.parent.mkdir(parents=True, exist_ok=True)

    has_audio = check_audio_stream(input_path)
    duration_sec, src_fps = get_video_info(input_path)
    eff_fps = target_fps if (target_fps > 0 and target_fps != 24) else src_fps
    expected_frames = max(1, int(round(duration_sec * eff_fps))) if duration_sec > 0 else 0
    crf_val = max(12, min(28, int(crf)))

    # Optional AI Super-Resolution (Real-ESRGAN GPU) pre-pass when enabled
    ai_tmp_ctx = None
    try:
        if ai_upscale:
            ai_tmp_ctx = tempfile.TemporaryDirectory(prefix="vt_esr_stage_")
            esr_out = Path(ai_tmp_ctx.name) / "esr_upscaled.mp4"
            ok_esr, esr_path, err_esr = postprocess_parallel.run_realesrgan_gpu(
                root_dir=ROOT,
                ffmpeg_bin=ffmpeg_bin,
                input_path=input_path,
                output_path=esr_out,
                src_fps=src_fps,
                duration_sec=duration_sec,
                has_audio=has_audio,
                scale_mode=scale_mode,
                crf_val=crf_val,
                progress_cb=progress_cb,
            )
            if not ok_esr or not esr_path:
                return False, None, err_esr or "Real-ESRGAN AI büyütme başarısız oldu."
            # If no FPS interpolation or extra FFmpeg filters requested, finish right away
            if (target_fps <= 0 or target_fps == 24) and not any([denoise, deband, deshake, color_grade, cas_sharpen, sharpen, film_grain, normalize_audio]):
                output_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(esr_path), str(output_path))
                return True, output_path, None
            input_path = esr_path
            scale_mode = "none"  # already upscaled by Real-ESRGAN

        vf_filters = []
        if deshake:
            vf_filters.append("deshake")
        if denoise:
            vf_filters.append("hqdn3d=1.5:1.5:6:6")
        if deband:
            vf_filters.append("gradfun=strength=1.2:radius=16")

        vf_post_filters = []
        if scale_mode == "1080p":
            vf_post_filters.append("scale='if(gt(iw,ih),1920,-2)':'if(gt(iw,ih),-2,1920)':flags=lanczos")
        elif scale_mode == "4k":
            vf_post_filters.append("scale='if(gt(iw,ih),3840,-2)':'if(gt(iw,ih),-2,3840)':flags=lanczos")
        elif scale_mode == "720p":
            vf_post_filters.append("scale='if(gt(iw,ih),1280,-2)':'if(gt(iw,ih),-2,1280)':flags=lanczos")

        if color_grade:
            vf_post_filters.append("eq=contrast=1.06:saturation=1.10")
        if cas_sharpen:
            vf_post_filters.append("cas=strength=0.45")
        elif sharpen:
            # Avoid double-sharpening halos when CAS is already active
            vf_post_filters.append("unsharp=5:5:0.8:3:3:0.4")
        if film_grain:
            vf_post_filters.append("noise=alls=4:allf=t")

        # RIFE v4.6 AI (GPU Vulkan)
        if target_fps > 0 and target_fps != 24 and mi_mode == "rife":
            pre_rife_filters = list(vf_filters) + vf_post_filters
            return postprocess_parallel.run_rife_gpu(
                root_dir=ROOT,
                ffmpeg_bin=ffmpeg_bin,
                input_path=input_path,
                output_path=output_path,
                target_fps=target_fps,
                src_fps=src_fps,
                duration_sec=duration_sec,
                has_audio=has_audio,
                vf_post_filters=pre_rife_filters,
                normalize_audio=normalize_audio,
                crf_val=crf_val,
                progress_cb=progress_cb,
            )

        # Run motion interpolation at source resolution before upscaling to avoid 4K CPU timeouts
        if target_fps > 0 and target_fps != 24:
            if mi_mode == "mci":
                vf_filters.append(f"minterpolate=fps={target_fps}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1")
            elif mi_mode == "blend":
                vf_filters.append(f"minterpolate=fps={target_fps}:mi_mode=blend")
            else:
                vf_filters.append(f"framerate=fps={target_fps}")

        vf_filters.extend(vf_post_filters)
        vf_str = ",".join(vf_filters) if vf_filters else "null"

        # Use multi-core parallel segment processing for slow single-threaded MCI on videos >= 8s
        if target_fps > 0 and target_fps != 24 and mi_mode == "mci" and duration_sec >= 8.0:
            return postprocess_parallel.run_parallel_mci(
                ffmpeg_bin=ffmpeg_bin,
                input_path=input_path,
                output_path=output_path,
                vf_str=vf_str,
                duration_sec=duration_sec,
                expected_frames=expected_frames,
                has_audio=has_audio,
                normalize_audio=normalize_audio,
                crf_val=crf_val,
                progress_cb=progress_cb,
            )

        use_nvenc = (mi_mode == "framerate") and postprocess_parallel.has_nvenc(ffmpeg_bin)
        cmd = [
            ffmpeg_bin, "-y",
            "-i", str(input_path.resolve()),
            "-vf", vf_str,
        ]
        if use_nvenc:
            cmd.extend(["-c:v", "h264_nvenc", "-preset", "p4", "-cq", str(crf_val), "-pix_fmt", "yuv420p"])
        else:
            cmd.extend(["-c:v", "libx264", "-crf", str(crf_val), "-preset", "fast", "-pix_fmt", "yuv420p"])
        if has_audio:
            if normalize_audio:
                cmd.extend(["-af", "loudnorm=I=-16:TP=-1.5:LRA=11"])
            cmd.extend(["-c:a", "aac", "-b:a", "192k"])
        cmd.extend([
            "-movflags", "+faststart",
            "-progress", "pipe:1",
            "-nostats",
            str(output_path.resolve())
        ])

        t0 = time.time()
        stderr_lines: list[str] = []
        timed_out = False
        proc = None

        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                creationflags=CF,
            )

            def _drain_stderr():
                if not proc or not proc.stderr:
                    return
                for line in proc.stderr:
                    stderr_lines.append(line)
                    if len(stderr_lines) > 80:
                        stderr_lines.pop(0)

            t_err = threading.Thread(target=_drain_stderr, daemon=True)
            t_err.start()

            cur_frame = 0
            cur_fps = 0.0
            cur_speed = ""
            out_us = 0

            if proc.stdout:
                for raw_line in proc.stdout:
                    if time.time() - t0 > 3600:
                        timed_out = True
                        proc.kill()
                        break
                    line = raw_line.strip()
                    if "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    if k == "frame":
                        try:
                            cur_frame = int(v)
                        except ValueError:
                            pass
                    elif k == "fps":
                        try:
                            cur_fps = round(float(v), 1)
                        except ValueError:
                            pass
                    elif k == "speed":
                        cur_speed = v.strip()
                    elif k in ("out_time_us", "out_time_ms"):
                        try:
                            val = int(v)
                            out_us = val
                        except ValueError:
                            pass
                    elif k == "progress":
                        elapsed = max(0.1, time.time() - t0)
                        out_sec = out_us / 1_000_000.0 if out_us > 0 else 0.0
                        pct = 1
                        if duration_sec > 0 and out_sec > 0:
                            pct = min(99, max(1, int(round((out_sec / duration_sec) * 100))))
                        elif expected_frames > 0 and cur_frame > 0:
                            pct = min(99, max(1, int(round((cur_frame / expected_frames) * 100))))

                        eta_sec = None
                        if duration_sec > 0 and out_sec > 0.2:
                            rem_video = max(0.0, duration_sec - out_sec)
                            eta_sec = max(0, int(round(rem_video * (elapsed / out_sec))))
                        elif expected_frames > 0 and cur_frame > 5:
                            rem_frames = max(0, expected_frames - cur_frame)
                            eta_sec = max(0, int(round(rem_frames * (elapsed / cur_frame))))

                        if progress_cb:
                            progress_cb({
                                "percent": 100 if v == "end" else pct,
                                "frame": cur_frame,
                                "total_frames": expected_frames,
                                "fps": cur_fps,
                                "speed": cur_speed,
                                "elapsed_sec": int(elapsed),
                                "eta_sec": 0 if v == "end" else eta_sec,
                                "out_sec": round(out_sec, 1),
                                "duration_sec": round(duration_sec, 1),
                            })

            rc = proc.wait(timeout=30)
            t_err.join(timeout=2)

            if timed_out:
                return False, None, "Kalite yükseltme işlemi zaman aşımına uğradı (3600 sn). Uzun videolarda daha hızlı sonuç için 'Hızlı Karışım (Blend)' modunu seçebilirsiniz."
            if rc == 0 and output_path.exists() and output_path.stat().st_size > 500:
                return True, output_path, None
            err_msg = "".join(stderr_lines)[-500:].strip() if stderr_lines else f"Çıkış kodu {rc}"
            return False, None, f"FFmpeg kalite yükseltme hatası: {err_msg}"
        except subprocess.TimeoutExpired:
            if proc:
                proc.kill()
            return False, None, "Kalite yükseltme işlemi zaman aşımına uğradı (3600 sn). Uzun videolarda daha hızlı sonuç için 'Hızlı Karışım (Blend)' modunu seçebilirsiniz."
        except Exception as e:
            return False, None, str(e)
    finally:
        if ai_tmp_ctx:
            ai_tmp_ctx.cleanup()


# ---------------------------------------------------------------------------
# Character Presets (Actor Lock)
# ---------------------------------------------------------------------------
DEFAULT_CHARACTERS = []


def load_characters() -> list[dict]:
    """Loads character presets from girdi/karakterler.json or creates default if missing."""
    if not CHARACTERS_FILE.exists():
        try:
            CHARACTERS_FILE.parent.mkdir(parents=True, exist_ok=True)
            CHARACTERS_FILE.write_text(json.dumps(DEFAULT_CHARACTERS, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            return list(DEFAULT_CHARACTERS)
    try:
        data = json.loads(CHARACTERS_FILE.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data
        return list(DEFAULT_CHARACTERS)
    except Exception:
        return list(DEFAULT_CHARACTERS)


def save_characters(chars: list[dict]) -> bool:
    """Saves character presets to girdi/karakterler.json."""
    try:
        CHARACTERS_FILE.parent.mkdir(parents=True, exist_ok=True)
        CHARACTERS_FILE.write_text(json.dumps(chars, ensure_ascii=False, indent=2), encoding="utf-8")
        return True
    except Exception:
        return False


def load_presets() -> list[dict]:
    """Loads prompt presets from girdi/sablonlar.json."""
    if not SABLONLAR_FILE.exists():
        return []
    try:
        data = json.loads(SABLONLAR_FILE.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data
        return []
    except Exception:
        return []


def save_presets(presets: list[dict]) -> bool:
    """Saves prompt presets to girdi/sablonlar.json."""
    try:
        SABLONLAR_FILE.parent.mkdir(parents=True, exist_ok=True)
        SABLONLAR_FILE.write_text(json.dumps(presets, ensure_ascii=False, indent=2), encoding="utf-8")
        return True
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Background Queue Manager
# ---------------------------------------------------------------------------
_job_queue: list[dict] = []
_queue_lock = threading.RLock()


def load_queue_from_disk():
    """Loads persisted generation queue from runs/queue.json."""
    global _job_queue
    if not QUEUE_FILE.exists():
        return
    try:
        data = json.loads(QUEUE_FILE.read_text(encoding="utf-8"))
        if isinstance(data, list):
            with _queue_lock:
                for item in data:
                    if item.get("status") == "running":
                        item["status"] = "failed"
                        item["error"] = "Sunucu yeniden başlatıldığı için kesildi"
                _job_queue = data
    except Exception as e:
        print(f"Kuyruk yüklenirken hata: {e}")


def save_queue_to_disk():
    """Persists generation queue to runs/queue.json."""
    try:
        QUEUE_FILE.parent.mkdir(parents=True, exist_ok=True)
        with _queue_lock:
            QUEUE_FILE.write_text(json.dumps(_job_queue, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        print(f"Kuyruk kaydedilirken hata: {e}")


def wait_for_active_job_completion(timeout_sec: int = 3600, poll_interval: float = 2.0) -> bool:
    """Waits until any active generation job finishes before allowing shutdown/restart."""
    active = get_active_job()
    if not active:
        return True
    jid = active.get("job_id", "bilinmeyen")
    print(f"\n🛑 [Graceful Shutdown] Aktif GPU görevi tespit edildi (İş: {jid}).")
    print(f"   İşlem yarım bırakılmıyor; tamamlanması bekleniyor (Zaman tavanı: {timeout_sec} sn)...")
    start_wait = time.time()
    while time.time() - start_wait < timeout_sec:
        active = get_active_job()
        if not active:
            print(f"✅ [Graceful Shutdown] Aktif iş ({jid}) başarıyla tamamlandı. Kapanmaya/yeniden başlatmaya devam ediliyor.")
            return True
        time.sleep(poll_interval)
    print("⚠️ [Graceful Shutdown] Zaman aşımı! Kapanmaya zorlanıyor.")
    return False


def queue_worker_loop():
    """Background worker that continuously processes queued generation jobs."""
    while True:
        try:
            time.sleep(2)
            with _queue_lock:
                for item in _job_queue:
                    if item.get("status") == "running" and item.get("job_id"):
                        jid = item["job_id"]
                        job_dir = JOBS_DIR / jid
                        exit_file = job_dir / "exit.txt"
                        if exit_file.exists():
                            try:
                                code = int(exit_file.read_text(encoding="ascii").strip())
                            except Exception:
                                code = -1
                            if code == 0:
                                item["status"] = "completed"
                                print(f"✅ [Kuyruk] Görev tamamlandı ({jid}). Sırada bekleyen varsa otomatik geçiliyor...")
                            elif code == 5:
                                item["status"] = "completed"
                                item["warning"] = "Kalite kapısı uyarısı (KAPI RED)"
                                print(f"⚠️ [Kuyruk] Görev tamamlandı ({jid}) - Kalite uyarısı. Sırada bekleyen varsa otomatik geçiliyor...")
                            else:
                                item["status"] = "failed"
                                item["error"] = EXIT_CODES.get(str(code), f"Çıkış kodu: {code}")
                                print(f"❌ [Kuyruk] Görev tamamlanamadı ({jid}): {item.get('error')}. Sırada bekleyen varsa otomatik geçiliyor...")
                            item["completed_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
                            save_queue_to_disk()
                        else:
                            # Süreç çöktü veya kapandıysa kuyrukta asılı kalmasını engelle
                            meta = get_job_meta(jid)
                            if meta and not is_process_alive(meta):
                                item["status"] = "failed"
                                item["error"] = "Süreç beklenmedik şekilde kapandı"
                                item["completed_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
                                save_queue_to_disk()

                if get_active_job() or DUR_FILE.exists():
                    continue

                next_item = None
                for item in _job_queue:
                    if item.get("status") == "pending":
                        next_item = item
                        break

                if next_item:
                    next_item["status"] = "running"
                    next_item["started_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
                    save_queue_to_disk()

                    item_mode = str(next_item.get("mode") or "video").strip().lower()
                    item_photo_model = str(next_item.get("photo_model") or "z_image_turbo").strip().lower()
                    item_strength = max(0.25, min(0.95, float(next_item.get("strength", 0.60))))
                    item_batch = int(next_item.get("batch_count", 1) or 1)
                    item_vae_tiling = bool(next_item.get("vae_tiling", False))
                    item_vram_mode = str(next_item.get("vram_mode") or "offload").strip().lower()

                    print(f"🚀 [Kuyruk] Sıradaki görev başlatılıyor ({next_item['queue_id']}): Mod={item_mode}, İstem={next_item.get('prompt', '')[:40]}...")

                    ok, meta, err = start_generation_job(
                        prompt=next_item.get("prompt", ""),
                        frames=int(next_item.get("frames", 209)),
                        seed=int(next_item.get("seed", -1)),
                        width=int(next_item.get("width", 640)),
                        height=int(next_item.get("height", 384)),
                        init_img=next_item.get("init_img", ""),
                        end_img=next_item.get("end_img", ""),
                        single_process=bool(next_item.get("single_process", False)),
                        mode=item_mode,
                        strength=item_strength,
                        photo_model=item_photo_model,
                        fps=int(next_item.get("fps", 24)),
                        batch_count=item_batch,
                        vae_tiling=item_vae_tiling,
                        vram_mode=item_vram_mode,
                    )
                    if ok and meta:
                        next_item["job_id"] = meta["id"]
                        next_item["seed"] = meta.get("seed", next_item.get("seed"))
                    else:
                        next_item["status"] = "failed"
                        next_item["error"] = err or "Görev başlatılamadı"
                        next_item["completed_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
                    save_queue_to_disk()
        except Exception as e:
            print(f"[Kuyruk Hatası] worker_loop beklenmeyen hata: {e}")
            time.sleep(3)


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


_last_cpu_time = 0.0
_last_cpu_sample = None
_cached_cpu_pct = 0.0


def get_cpu_usage() -> float:
    """Calculates system CPU utilization percentage via GetSystemTimes."""
    global _last_cpu_time, _last_cpu_sample, _cached_cpu_pct
    now = time.time()
    if now - _last_cpu_time < 0.4:
        return _cached_cpu_pct
    if not _is_windows or not _k:
        return 0.0
    try:
        i, k, u = FILETIME(), FILETIME(), FILETIME()
        _k.GetSystemTimes(ctypes.byref(i), ctypes.byref(k), ctypes.byref(u))
        to_int = lambda ft: (ft.dwHighDateTime << 32) | ft.dwLowDateTime
        cur = (to_int(i), to_int(k), to_int(u))
        if _last_cpu_sample is not None:
            idle = cur[0] - _last_cpu_sample[0]
            tot = (cur[1] - _last_cpu_sample[1]) + (cur[2] - _last_cpu_sample[2])
            if tot > 0:
                _cached_cpu_pct = max(0.0, min(100.0, round(100.0 * (1.0 - (idle / tot)), 1)))
        _last_cpu_sample = cur
        _last_cpu_time = now
        return _cached_cpu_pct
    except Exception:
        return 0.0


def get_ram_usage() -> dict:
    """Returns physical RAM load percentage, used GB, and total GB."""
    if not _is_windows or not _k:
        return {"load_pct": 0, "used_gb": 0.0, "total_gb": 0.0}
    try:
        mem = MEMORYSTATUSEX()
        mem.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        _k.GlobalMemoryStatusEx(ctypes.byref(mem))
        tot = round(mem.ullTotalPhys / (1024**3), 1)
        used = round((mem.ullTotalPhys - mem.ullAvailPhys) / (1024**3), 1)
        return {
            "load_pct": int(mem.dwMemoryLoad),
            "used_gb": used,
            "total_gb": tot,
        }
    except Exception:
        return {"load_pct": 0, "used_gb": 0.0, "total_gb": 0.0}


def get_gpu_info() -> dict:
    """Queries GPU name, VRAM, compute capability, driver and utilization via nvidia-smi."""
    try:
        cmd = [
            "nvidia-smi",
            "--query-gpu=name,memory.used,memory.total,compute_cap,driver_version,utilization.gpu,utilization.memory",
            "--format=csv,noheader,nounits",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=5, creationflags=CF)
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
    gpu = get_gpu_info()
    cpu_pct = get_cpu_usage()
    ram = get_ram_usage()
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
    """Tests if Python and OpenCV/NumPy are available for the quality gate."""
    python_bin = os.environ.get("VT_PYTHON", sys.executable)
    try:
        res = subprocess.run(
            [python_bin, "-I", "-c", "import cv2, numpy"],
            capture_output=True,
            timeout=5,
            creationflags=CF,
        )
        if res.returncode == 0:
            return True, "Python 3, OpenCV ve NumPy hazir"
        return False, "OpenCV veya NumPy eksik ('pip install opencv-python numpy' gereklidir)"
    except Exception as e:
        return False, f"Python yoklanamadi: {e}"


def get_system_status() -> dict:
    """Returns engine, models, gate, and GPU status."""
    engine_bin = get_engine_dir()
    engine_found = (engine_bin / "sd-cli.exe").exists()

    models_status = {}
    for f in FILES:
        models_status[f] = (MODEL_DIR / f).exists()
    all_models_found = all(models_status.values())

    gate_ready, gate_msg = get_gate_ready()
    gpu = get_gpu_info()
    active_job = get_active_job()
    telemetry = get_system_telemetry()
    z_image_ready = check_z_image_ready()
    qwen_edit_ready = check_qwen_edit_ready()

    ready = engine_found and all_models_found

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
        "active_film_id": _active_film_id,
        "valid_frames": VALID_FRAMES,
        "default_resolution": {"width": 640, "height": 384},
        "fps": 24,
        "max_frames": {
            "default": 243 if ((gpu.get("vram_total_mb", 0) if gpu else 0) >= 8000) else 209,
            "single_scene_8gb": 243,
            "single_scene_4gb": 209,
            "init_img": 192,
            "end_img_small_gpu": 175,
            "end_img_large_gpu": 192,
        },
    }


# ---------------------------------------------------------------------------
# Job Management
# ---------------------------------------------------------------------------
JID_PATTERN = re.compile(r"^\d{8}-\d{6}-[0-9a-f]{6}$")


def get_job_meta(jid: str) -> dict | None:
    if not jid or not JID_PATTERN.match(jid):
        return None
    for base_dir in (JOBS_DIR, MCP_JOBS_DIR):
        p = base_dir / jid / "job.json"
        if p.exists():
            try:
                return json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                return None
    return None


def get_job_state(meta: dict) -> str:
    """Computes job state: running | done | rejected | gate_not_run | cancelled | failed."""
    jid = meta.get("id")
    if not jid:
        return "failed"

    base_dir = JOBS_DIR if (JOBS_DIR / jid).exists() else MCP_JOBS_DIR
    job_dir = base_dir / jid

    if is_process_alive(meta):
        return "running"

    exit_file = job_dir / "exit.txt"
    code = None
    if exit_file.exists():
        try:
            code = exit_file.read_text(encoding="utf-8-sig").strip()
        except Exception:
            code = None

    if code == "0":
        if (job_dir / "video.avi").exists() or (job_dir / "photo.png").exists() or meta.get("is_photo"):
            return "done"
    if meta.get("cancelled") or code == "2":
        return "cancelled"
    if code == "5":
        return "rejected"
    if code == "6":
        return "gate_not_run"
    return "failed"


def get_active_job() -> dict | None:
    """Scans for currently running jobs in JOBS_DIR and MCP_JOBS_DIR."""
    for base_dir in (JOBS_DIR, MCP_JOBS_DIR):
        if not base_dir.exists():
            continue
        try:
            for item in os.listdir(base_dir):
                if JID_PATTERN.match(item):
                    meta = get_job_meta(item)
                    if meta and is_process_alive(meta):
                        return {
                            "job_id": item,
                            "frames": meta.get("frames", 209),
                            "started": meta.get("started"),
                            "pid": meta.get("pid"),
                        }
        except OSError:
            pass

    # Also check gpu.kilit
    if GPU_LOCK_FILE.exists():
        try:
            pid_str = GPU_LOCK_FILE.read_text(encoding="ascii", errors="ignore").split()[0]
            pid = int(pid_str)
            info = proc_info(pid)
            if info and info[0]:
                return {"job_id": "external_run", "frames": 0, "started": "", "pid": pid}
            else:
                GPU_LOCK_FILE.unlink(missing_ok=True)
        except Exception:
            GPU_LOCK_FILE.unlink(missing_ok=True)

    return None


def parse_log_tail(log_path: Path, max_lines: int = 35) -> list[str]:
    """Reads the last N non-empty lines of a log file, handling UTF-8/UTF-16 encodings."""
    if not log_path.exists():
        return []
    try:
        raw = log_path.read_bytes()
        if not raw:
            return []
        enc = "utf-16" if raw[:2] in (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE) or (len(raw) > 1 and raw[1] == 0) else "utf-8"
        text = raw.decode(enc, errors="replace")
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        return lines[-max_lines:]
    except Exception:
        return []


def get_job_all_log_lines(job_dir: Path) -> list[str]:
    """Combines all logs for a job (initial log.txt, stage 1, stage 2, completion) in chronological order."""
    log_file = job_dir / "log.txt"
    a1_file = job_dir / "ham_out_video_a1.txt"
    a2_file = job_dir / "ham_out_video_a2.txt"

    raw_log_lines = []
    if log_file.exists():
        try:
            raw = log_file.read_bytes()
            enc = "utf-16" if raw[:2] in (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE) or (len(raw) > 1 and raw[1] == 0) else "utf-8"
            for l in raw.decode(enc, errors="replace").splitlines():
                cl = l.strip()
                if cl:
                    raw_log_lines.append(cl)
        except Exception:
            pass

    # If no separate stage 1 engine log exists (e.g. photo mode), log.txt holds the complete chronological output
    if not a1_file.exists():
        return raw_log_lines

    # For video runs: partition log.txt into header, inter-stage, and completion
    header_lines = []
    inter_stage_lines = []
    completion_lines = []

    stage = "header"
    completion_prefixes = (
        "kare sayisi", "vram tepe", "ses akisi", "doku_norm",
        "kapi ", "kapi:", "tamam", "durdu", "hata", "uyari: asama 2",
        "kalite kapisi", "this gate", "bu kapi", "video uretildi"
    )

    for line in raw_log_lines:
        line_lower = line.lower()
        if "asama 1 tamam" in line_lower:
            stage = "inter"
            inter_stage_lines.append(line)
        elif any(line_lower.startswith(p) for p in completion_prefixes):
            stage = "completion"
            completion_lines.append(line)
        elif stage == "header":
            header_lines.append(line)
        elif stage == "inter":
            inter_stage_lines.append(line)
        else:
            completion_lines.append(line)

    lines = list(header_lines)

    # Stage 1 engine logs
    if a1_file.exists():
        try:
            raw = a1_file.read_bytes()
            enc = "utf-16" if raw[:2] in (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE) or (len(raw) > 1 and raw[1] == 0) else "utf-8"
            for l in raw.decode(enc, errors="replace").splitlines():
                cl = l.strip()
                if cl:
                    lines.append(cl)
        except Exception:
            pass

    lines.extend(inter_stage_lines)

    # Stage 2 engine logs
    if a2_file.exists():
        try:
            raw = a2_file.read_bytes()
            enc = "utf-16" if raw[:2] in (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE) or (len(raw) > 1 and raw[1] == 0) else "utf-8"
            for l in raw.decode(enc, errors="replace").splitlines():
                cl = l.strip()
                if cl:
                    lines.append(cl)
        except Exception:
            pass

    lines.extend(completion_lines)
    return lines


def parse_progress_and_gate(job_dir: Path, log_lines: list[str]) -> dict:
    """Extracts step (1..6), stage (1 or 2), segment (1..52), peak VRAM, and quality gate scores."""
    result = {
        "step": 0,
        "stage": 1,
        "segment": 0,
        "total_segments": 52,
        "block_name": "",
        "step_rate": "",
        "eta_str": None,
        "peak_vram_mib": None,
        "gate_status": None,
        "gate_noise": None,
        "gate_flow": None,
        "gate_texture": None,
    }

    # Detect DiT step, segment, and rate from logs
    for line in reversed(log_lines):
        # Look for sd-cli sampling progress bar: "|====> | 3/6 - 69.92s/it - ETA 04:32"
        m_bar = re.search(r"(\d+)/6\s*-\s*([\d.]+)s/it(?:\s*-\s*ETA\s*([\d:]+))?", line)
        if m_bar:
            if result["step"] == 0:
                result["step"] = int(m_bar.group(1))
            if not result["step_rate"]:
                result["step_rate"] = f"{m_bar.group(2)}s/adım"
            if not result["eta_str"] and m_bar.group(3):
                result["eta_str"] = m_bar.group(3)

        m_stage2 = re.search(r"asama 2\b|VAE decode|decoding first stage", line, re.IGNORECASE)
        if m_stage2:
            result["stage"] = 2

        m_seg = re.search(r"executing segment\s+(\d+)/(\d+)(?::\s*([^\s-]+))?", line)
        if m_seg:
            if result["segment"] == 0:
                result["segment"] = int(m_seg.group(1))
                result["total_segments"] = int(m_seg.group(2))
                if m_seg.group(3):
                    result["block_name"] = m_seg.group(3).strip()

        m_vram = re.search(r"VRAM tepe\s*[:=]?\s*(\d+)\s*MiB", line, re.IGNORECASE)
        if m_vram and result["peak_vram_mib"] is None:
            result["peak_vram_mib"] = int(m_vram.group(1))

    # Parse Quality Gate from olaylar.txt or logs
    gate_pat = re.compile(r"KAPI (GECTI|RED):\s*kare=\d+\s*gurultu=([\d.]+)\s*orta_akis=([\d.]+)")
    doku_pat = re.compile(r"DOKU_NORM[^:]*:\s*video\.avi[^\n]*doku=([\d.]+)\s*N=([\d.]+)")

    sources = []
    if OLAYLAR_FILE.exists():
        try:
            sources.append(OLAYLAR_FILE.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            pass
    sources.append("\n".join(log_lines[-200:]))

    for text in sources:
        m_gate = gate_pat.search(text)
        if m_gate:
            result["gate_status"] = m_gate.group(1)
            result["gate_noise"] = float(m_gate.group(2))
            result["gate_flow"] = float(m_gate.group(3))
        m_doku = doku_pat.search(text)
        if m_doku:
            result["gate_texture"] = float(m_doku.group(2))

    return result


def clean_system_memory() -> dict:
    """Safely frees internal Python/PyTorch VRAM and trims working set memory back to OS before generation starts."""
    cleaned = {
        "gc_collected": 0,
        "torch_cuda_empty": False,
        "working_set_trimmed": False,
        "orphans_cleared": 0,
    }

    # 1. Python garbage collection
    try:
        import gc
        cleaned["gc_collected"] = gc.collect()
    except Exception:
        pass

    # 2. PyTorch VRAM and IPC cleanup if torch was loaded
    if "torch" in sys.modules:
        try:
            import torch
            if hasattr(torch, "cuda") and torch.cuda.is_available():
                torch.cuda.empty_cache()
                if hasattr(torch.cuda, "ipc_collect"):
                    torch.cuda.ipc_collect()
                cleaned["torch_cuda_empty"] = True
        except Exception:
            pass

    # 3. Trim current process working set using Windows API (EmptyWorkingSet)
    if os.name == "nt":
        try:
            psapi = ctypes.windll.psapi
            k32 = ctypes.windll.kernel32
            psapi.EmptyWorkingSet.argtypes = [wintypes.HANDLE]
            psapi.EmptyWorkingSet.restype = wintypes.BOOL
            h_proc = k32.GetCurrentProcess()
            if psapi.EmptyWorkingSet(h_proc):
                cleaned["working_set_trimmed"] = True
        except Exception:
            pass

    # 4. Safely terminate orphan/stale sd-cli.exe processes ONLY IF no active studio job is running
    try:
        active = get_active_job()
        if not active and os.name == "nt":
            p = subprocess.run(
                ["tasklist", "/fi", "imagename eq sd-cli.exe", "/fo", "csv", "/nh"],
                capture_output=True,
                text=True,
                creationflags=CF
            )
            for line in p.stdout.splitlines():
                if "sd-cli.exe" in line:
                    parts = line.split(",")
                    if len(parts) >= 2:
                        pid_str = parts[1].strip('"').strip()
                        if pid_str.isdigit():
                            subprocess.run(["taskkill", "/f", "/pid", pid_str], capture_output=True, creationflags=CF)
                            cleaned["orphans_cleared"] += 1
    except Exception:
        pass

    return cleaned


def start_generation_job(
    prompt: str,
    frames: int = 209,
    seed: int = 42,
    width: int = 640,
    height: int = 384,
    init_img: str = "",
    end_img: str = "",
    single_process: bool = False,
    mode: str = "video",
    strength: float = 0.65,
    photo_model: str = "z_image_turbo",
    fps: int = 24,
    batch_count: int = 1,
    vae_tiling: bool = False,
    vram_mode: str = "offload",
    ref_images: list[str] | None = None,
) -> tuple[bool, dict | None, str | None]:
    """Validates parameters, checks GPU availability, launches generation job, and returns (success, meta_dict, error_msg)."""
    # 0. Clean internal RAM, VRAM cache and working set before starting
    clean_system_memory()
    prompt = str(prompt or "").strip()
    if not prompt:
        return False, None, "İstem (prompt) boş olamaz"
    if len(prompt) > 20000:
        return False, None, "İstem en fazla 20000 karakter olabilir"

    try:
        fps = int(fps)
    except (ValueError, TypeError):
        fps = 24
    if fps <= 0 or fps > 120:
        fps = 24

    is_photo_mode = (mode == "photo")
    req_photo_model = str(photo_model or "z_image_turbo").strip().lower()
    use_qwen_edit = is_photo_mode and (req_photo_model == "qwen_edit")
    z_image_ready = check_z_image_ready()
    qwen_edit_ready = check_qwen_edit_ready()
    if use_qwen_edit and not qwen_edit_ready:
        return False, None, "Qwen-Image-Edit-2509 modeli henüz hazır değil (indiriliyor veya eksik: python scripts/indir_qwen_edit.py)."
    if is_photo_mode and not use_qwen_edit and not z_image_ready:
        return False, None, "Z-Image-Turbo modeli bulunamadı (python scripts/indir_z_image.py ile indirin)."
    use_z_image = is_photo_mode and (not use_qwen_edit) and z_image_ready

    if not is_photo_mode and frames not in VALID_FRAMES:
        return False, None, f"Kare sayısı {VALID_FRAMES} listesinden biri olmalıdır (17k+5)"
    if seed is None or seed == -1 or seed == "":
        seed = random.randint(1, 2**31 - 1)
    else:
        try:
            seed = int(seed)
        except (ValueError, TypeError):
            seed = random.randint(1, 2**31 - 1)
        if not (0 <= seed <= 2**31 - 1):
            return False, None, "Tohum (seed) 0 ile 2147483647 arasında olmalıdır"
    if width % 32 != 0 or height % 32 != 0:
        return False, None, "Genişlik ve yükseklik 32'nin tam katı olmalıdır"
    if not is_photo_mode and (width * height) < (640 * 384):
        return False, None, "Çözünürlük alanı kalibre standarttan (640x384) küçük olamaz"

    resolved_init = None
    if init_img and str(init_img).strip().lower() not in ("none", "null", ""):
        if not is_photo_mode and frames > 192:
            return False, None, "İlk kare (-InitImg) referansında donanım güvenliği için en fazla 192 kare üretilebilir"
        cand_p = (ROOT / init_img) if not Path(init_img).is_absolute() else Path(init_img)
        if not cand_p.is_file():
            alt_cand = GIRDI_DIR / cand_p.name
            if alt_cand.is_file():
                cand_p = alt_cand
            else:
                matches = list(GIRDI_DIR.glob(f"*_{cand_p.name}"))
                if matches:
                    matches.sort(key=lambda p: p.stat().st_mtime, reverse=True)
                    cand_p = matches[0]
        if not is_safe_subpath(cand_p, [GIRDI_DIR, RUNS_DIR]) or not cand_p.is_file():
            return False, None, f"İlk kare görseli bulunamadı veya geçersiz: {init_img}"
        resolved_init = str(cand_p.resolve())

    resolved_end = None
    if end_img and str(end_img).strip().lower() not in ("none", "null", ""):
        gpu_info = get_gpu_info()
        vram = gpu_info.get("vram_total", 4096)
        cap = 175 if vram < 8192 else 192
        if frames > cap:
            return False, None, f"Son kare (-EndImg) referansında {vram}MB GPU için tavan {cap} karedir"
        cand_p = (ROOT / end_img) if not Path(end_img).is_absolute() else Path(end_img)
        if not cand_p.is_file():
            alt_cand = GIRDI_DIR / cand_p.name
            if alt_cand.is_file():
                cand_p = alt_cand
            else:
                matches = list(GIRDI_DIR.glob(f"*_{cand_p.name}"))
                if matches:
                    matches.sort(key=lambda p: p.stat().st_mtime, reverse=True)
                    cand_p = matches[0]
        if not is_safe_subpath(cand_p, [GIRDI_DIR, RUNS_DIR]) or not cand_p.is_file():
            return False, None, f"Son kare görseli bulunamadı veya geçersiz: {end_img}"
        resolved_end = str(cand_p.resolve())

    active = get_active_job()
    if active:
        return False, None, f"GPU meşgul: Aktif bir üretim görevi çalışıyor (İş: {active['job_id']})"
    if DUR_FILE.exists():
        return False, None, "ROOT/DUR dosyası mevcut. Önceki durdurma dosyasını kaldırıp tekrar deneyin."

    jid = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
    job_dir = JOBS_DIR / jid
    job_dir.mkdir(parents=True, exist_ok=True)

    istem_file = job_dir / "istem.txt"
    istem_file.write_text(prompt, encoding="utf-8")

    def _q(val):
        return "'" + re.sub(r"['‘’‚‛]", "''", str(val)) + "'"

    resolved_refs: list[str] = []
    if use_qwen_edit:
        raw_refs = list(ref_images or [])
        if not raw_refs and resolved_init:
            raw_refs = [resolved_init]
        for ref_item in raw_refs[:4]:
            r_str = str(ref_item or "").strip()
            if not r_str:
                continue
            cand_r = (ROOT / r_str) if not Path(r_str).is_absolute() else Path(r_str)
            if not cand_r.is_file():
                alt_r = GIRDI_DIR / cand_r.name
                if alt_r.is_file():
                    cand_r = alt_r
                else:
                    matches = list(GIRDI_DIR.glob(f"*_{cand_r.name}"))
                    if matches:
                        matches.sort(key=lambda p: p.stat().st_mtime, reverse=True)
                        cand_r = matches[0]
            if not is_safe_subpath(cand_r, [GIRDI_DIR, RUNS_DIR]) or not cand_r.is_file():
                return False, None, f"Referans görsel bulunamadı veya geçersiz: {r_str}"
            resolved_refs.append(str(cand_r.resolve()))
        if not resolved_refs:
            return False, None, "Qwen-Image-Edit için en az 1 referans görsel yüklemelisiniz."

    if use_z_image or use_qwen_edit:
        # Check aspect ratio of input image if provided, to prevent squash/stretch
        is_vertical_init = False
        first_ref = resolved_refs[0] if resolved_refs else resolved_init
        if first_ref and Path(first_ref).is_file():
            try:
                import cv2
                im = cv2.imread(str(first_ref))
                if im is not None:
                    ih, iw = im.shape[:2]
                    if ih > iw:
                        is_vertical_init = True
            except Exception:
                pass

        output_photo = job_dir / "photo.png"
        engine_bin = get_engine_dir()
        sd_cli = engine_bin / "sd-cli.exe"

        if 256 <= width <= 2048 and 256 <= height <= 2048 and width % 32 == 0 and height % 32 == 0:
            target_w, target_h = width, height
        elif is_vertical_init or width < height:
            target_w, target_h = 768, 1344
        elif width > height:
            target_w, target_h = 1344, 768
        else:
            target_w, target_h = 1024, 1024

        try:
            safe_batch = max(1, min(4, int(batch_count or 1)))
        except (ValueError, TypeError):
            safe_batch = 1
        safe_vram = "full" if str(vram_mode or "").strip().lower() == "full" else "offload"
        use_vae_tiling = bool(vae_tiling)

        if use_qwen_edit:
            photo_args = [
                "--diffusion-model", str(QWEN_EDIT_DIT.resolve()),
                "--vae", str(QWEN_EDIT_VAE.resolve()),
                "--llm", str(QWEN_EDIT_LLM.resolve()),
                "--llm_vision", str(QWEN_EDIT_MMPROJ.resolve()),
                "--prompt-file", str(istem_file.resolve()),
                "--cfg-scale", "2.5",
                "--steps", "20",
                "--sampling-method", "euler",
                "--flow-shift", "3",
                "-s", str(seed),
                "-W", str(target_w),
                "-H", str(target_h),
                "-v",
                "-o", str(output_photo.resolve()),
            ]
            if safe_vram != "full":
                photo_args.extend(["--offload-to-cpu", "--mmap", "--eager-load"])
            if use_vae_tiling:
                photo_args.append("--vae-tiling")
            if safe_batch > 1:
                photo_args.extend(["-b", str(safe_batch)])
            for r_path in resolved_refs:
                photo_args.extend(["-r", str(r_path)])
        else:
            photo_args = [
                "--diffusion-model", str(Z_IMAGE_DIT.resolve()),
                "--vae", str(Z_IMAGE_VAE.resolve()),
                "--llm", str(Z_IMAGE_LLM.resolve()),
                "--prompt-file", str(istem_file.resolve()),
                "--cfg-scale", "1.0",
                "--steps", "8",
                "--sampling-method", "euler",
                "--scheduler", "simple",
                "--flash-attn", "on",
                "-s", str(seed),
                "-W", str(target_w),
                "-H", str(target_h),
                "-v",
                "-o", str(output_photo.resolve()),
            ]
            if safe_vram != "full":
                photo_args.extend(["--offload-to-cpu", "--mmap", "--eager-load"])
            if use_vae_tiling:
                photo_args.append("--vae-tiling")
            if safe_batch > 1:
                photo_args.extend(["-b", str(safe_batch)])
            if resolved_init:
                safe_strength = max(0.25, min(0.95, float(strength if strength is not None else 0.60)))
                photo_args.extend(["-i", str(resolved_init), "--strength", f"{safe_strength:.2f}"])

        arg_str = " ".join(_q(a) for a in photo_args)
        run_ps1 = job_dir / "run.ps1"
        photo0 = job_dir / "photo_0.png"
        ps_lines = [
            "$ErrorActionPreference = 'Continue'",
            f"Set-Location -LiteralPath {_q(ROOT)}",
            f"$env:PATH = {_q(str(engine_bin.resolve()))} + ';' + $env:PATH",
            "$k = 1",
            "try {",
            "    $global:LASTEXITCODE = $null",
            f"    & {_q(sd_cli)} {arg_str} *> {_q(job_dir / 'log.txt')}",
            "    if ($null -ne $LASTEXITCODE) { $k = $LASTEXITCODE }",
            f"    if ((-not (Test-Path -LiteralPath {_q(output_photo)})) -and (Test-Path -LiteralPath {_q(photo0)})) {{ Copy-Item -LiteralPath {_q(photo0)} -Destination {_q(output_photo)} -Force }}",
            f"    if (Test-Path -LiteralPath {_q(output_photo)}) {{ $k = 0 }}",
            "} catch {",
            "    $k = 1",
            f"    ($_ | Out-String) | Out-File -LiteralPath {_q(job_dir / 'log.txt')} -Append -Encoding Unicode",
            "}",
            f"Set-Content -LiteralPath {_q(job_dir / 'exit.txt')} -Value $k -Encoding ASCII",
            "exit $k",
        ]
        run_ps1.write_text("\r\n".join(ps_lines) + "\r\n", encoding="utf-8-sig")

        try:
            p = subprocess.Popen(
                ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(run_ps1)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=CF | subprocess.CREATE_NEW_PROCESS_GROUP,
                close_fds=True,
            )
        except OSError as e:
            return False, None, f"PowerShell başlatılamadı: {e}"

        info = proc_info(p.pid)
        meta = {
            "id": jid,
            "pid": p.pid,
            "ctime": info[1] if info else None,
            "frames": 1,
            "mode": "photo",
            "is_photo": True,
            "photo_model": "z_image_turbo",
            "photo_engine_name": "Z-Image-Turbo",
            "batch_count": safe_batch,
            "vae_tiling": use_vae_tiling,
            "vram_mode": safe_vram,
            "seed": seed,
            "width": target_w,
            "height": target_h,
            "init_img": resolved_init,
            "end_img": None,
            "started": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "output": str(output_photo),
            "photo_url": f"/media/runs/studio_jobs/{jid}/photo.png",
            "cancelled": False,
            "prompt": prompt,
        }
        (job_dir / "job.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        return True, meta, None

    output_avi = job_dir / "video.avi"

    args = [
        "-Istem", str(istem_file),
        "-Kare", str(frames),
        "-Seed", str(seed),
        "-W", str(width),
        "-H", str(height),
        "-Cikti", str(output_avi),
    ]
    if fps and fps != 24:
        args.extend(["-Fps", str(fps)])
    if resolved_init:
        args.extend(["-InitImg", resolved_init])
    if resolved_end:
        args.extend(["-EndImg", resolved_end])
    if single_process:
        args.append("-TekAsama")

    arg_str = " ".join(a if i % 2 == 0 else _q(a) for i, a in enumerate(args))
    run_ps1 = job_dir / "run.ps1"
    ps_lines = [
        "$ErrorActionPreference = 'Continue'",
        f"Set-Location -LiteralPath {_q(ROOT)}",
        "$k = 1",
        "try {",
        "    $global:LASTEXITCODE = $null",
        f"    & {_q(ROOT / 'scripts' / 'uret.ps1')} {arg_str} *> {_q(job_dir / 'log.txt')}",
        "    if ($null -ne $LASTEXITCODE) { $k = $LASTEXITCODE }",
        "} catch {",
        "    $k = 1",
        f"    ($_ | Out-String) | Out-File -LiteralPath {_q(job_dir / 'log.txt')} -Append -Encoding Unicode",
        "}",
        f"Set-Content -LiteralPath {_q(job_dir / 'exit.txt')} -Value $k -Encoding ASCII",
        "exit $k",
    ]
    run_ps1.write_text("\r\n".join(ps_lines) + "\r\n", encoding="utf-8-sig")

    try:
        p = subprocess.Popen(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(run_ps1)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=CF | subprocess.CREATE_NEW_PROCESS_GROUP,
            close_fds=True,
        )
    except OSError as e:
        return False, None, f"PowerShell başlatılamadı: {e}"

    info = proc_info(p.pid)
    meta = {
        "id": jid,
        "pid": p.pid,
        "ctime": info[1] if info else None,
        "frames": frames,
        "fps": fps,
        "seed": seed,
        "width": width,
        "height": height,
        "init_img": resolved_init,
        "end_img": resolved_end,
        "started": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "output": str(output_avi),
        "prompt": prompt,
    }
    (job_dir / "job.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return True, meta, None


# ---------------------------------------------------------------------------
# HTTP Server and Request Handler
# ---------------------------------------------------------------------------
class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class StudioRequestHandler(BaseHTTPRequestHandler):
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

        # 6.8. Favicon SVG
        if path == "/favicon.ico":
            svg = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="6" fill="#0a0d14"/><path d="M9 8l16 8-16 8V8z" fill="#00f2fe"/></svg>'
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

    # -----------------------------------------------------------------------
    # API: Job Details Handler
    # -----------------------------------------------------------------------
    def handle_get_job(self, jid: str, parsed=None):
        if jid == "dry_run":
            self.send_json({
                "job_id": "dry_run",
                "state": "done",
                "status": "done",
                "exit_code": 0,
                "gate_label": "KURU TEST OK",
                "frames": 209,
                "total_frames": 209,
                "processed_frames": 209,
                "remaining_frames": 0,
                "progress_pct": 100,
                "eta_sec": 0,
                "eta_str": "00:00",
                "phase_title": "Kuru Test Tamamlandı",
                "phase_desc": "Komut parametreleri ve donanım doğrulaması başarılı",
                "seconds": 8.7,
                "elapsed_sec": 0,
                "step": 6,
                "total_steps": 6,
                "stage": 1,
                "peak_vram_mib": 0,
                "vram_peak_mb": 0,
                "telemetry": get_system_telemetry(),
                "log_tail": ["[Kuru Test] Komut parametreleri ve bellek tavanları başarıyla doğrulandı."],
                "video_url": None,
                "mp4_url": None,
                "pafta_url": None,
                "noise": 0.0,
                "flow": 0.0,
                "texture": "",
            })
            return

        meta = get_job_meta(jid)
        if not meta:
            self.send_error_json(f"İş bulunamadı: {jid}", 404)
            return

        base_dir = JOBS_DIR if (JOBS_DIR / jid).exists() else MCP_JOBS_DIR
        job_dir = base_dir / jid

        state = get_job_state(meta)
        exit_file = job_dir / "exit.txt"
        exit_code = None
        if exit_file.exists():
            try:
                exit_code = exit_file.read_text(encoding="utf-8-sig").strip()
            except Exception:
                exit_code = None

        # Check for query param ?offset=N
        offset = None
        if parsed and parsed.query:
            query = urllib.parse.parse_qs(parsed.query)
            if "offset" in query:
                try:
                    offset = int(query["offset"][0])
                except (ValueError, TypeError):
                    offset = None

        all_lines = get_job_all_log_lines(job_dir)
        progress = parse_progress_and_gate(job_dir, all_lines)

        if offset is not None:
            log_tail = all_lines[offset:]
        else:
            log_tail = all_lines[-35:]

        video_path = job_dir / "video.avi"
        mp4_path = job_dir / "video.mp4"
        pafta_path = job_dir / "pafta_video.png"
        photo_path = job_dir / "photo.png"

        rel_job_base = "studio_jobs" if base_dir == JOBS_DIR else "mcp_jobs"
        video_url = f"/media/runs/{rel_job_base}/{jid}/video.avi" if video_path.exists() else None
        photo_url = f"/media/runs/{rel_job_base}/{jid}/photo.png" if photo_path.exists() else None
        batch_photos = sorted(job_dir.glob("photo_*.png"))
        if batch_photos:
            photo_urls = [f"/media/runs/{rel_job_base}/{jid}/{p.name}" for p in batch_photos]
        elif photo_url:
            photo_urls = [photo_url]
        else:
            photo_urls = []

        # Auto-convert to MP4 when job finishes (done or rejected) and MP4 is not yet present
        if video_path.exists() and state in ("done", "rejected") and not mp4_path.exists():
            job_fps = int(meta.get("fps", 24)) if meta else 24
            convert_avi_to_mp4(video_path, mp4_path, target_fps=job_fps)

        mp4_url = f"/media/runs/{rel_job_base}/{jid}/video.mp4" if mp4_path.exists() else None
        pafta_url = f"/media/runs/{rel_job_base}/{jid}/pafta_video.png" if pafta_path.exists() else None

        is_photo = bool(meta.get("is_photo") or photo_path.exists())
        if is_photo and photo_path.exists():
            state = "done"
            exit_code = "0"
            is_finished = True
            progress_pct = 100
            processed_frames = 1
            remaining_frames = 0
            phase_title = "Z-Image-Turbo Fotoğraf Hazır"
            phase_desc = "Z-Image-Turbo (Q8_0) fotogerçekçi fotoğraf üretimi tamamlandı."
            eta_sec = 0
            eta_str = "00:00"

        elapsed_sec = 0
        started_str = meta.get("started")
        if started_str:
            try:
                started_ts = time.mktime(time.strptime(started_str, "%Y-%m-%dT%H:%M:%S"))
                elapsed_sec = int(time.time() - started_ts)
            except Exception:
                pass

        total_frames = meta.get("frames", 209)
        step = progress["step"]
        stage = progress["stage"]
        segment = progress.get("segment", 0)
        total_segments = progress.get("total_segments", 52)
        block_name = progress.get("block_name", "")
        step_rate = progress.get("step_rate", "")

        is_finished = state in ("done", "rejected", "gate_not_run", "failed", "cancelled")
        if is_finished:
            if state == "done":
                progress_pct = 100
                processed_frames = 1 if is_photo else total_frames
                remaining_frames = 0
                phase_title = "Fotoğraf Hazır" if is_photo else "Tamamlandı"
                phase_desc = (
                    f"Z-Image-Turbo (Q8_0) fotogerçekçi fotoğraf üretimi tamamlandı (~{elapsed_sec or 7} sn)."
                    if is_photo
                    else "Video üretildi ve kalite kapısı başarıyla geçildi."
                )
            elif state == "rejected":
                progress_pct = 100
                processed_frames = total_frames
                remaining_frames = 0
                phase_title = "Kalite Kapısı RED"
                phase_desc = "Video üretildi fakat gürültü/akış eşikleri aşıldı."
            elif state == "cancelled":
                progress_pct = 0
                processed_frames = 0
                remaining_frames = total_frames
                phase_title = "İptal Edildi"
                phase_desc = "Kullanıcı tarafından durduruldu."
            else:
                progress_pct = 0
                processed_frames = 0
                remaining_frames = total_frames
                phase_title = "Hata Oluştu"
                phase_desc = "İşlem sırasında beklenmeyen bir hata meydana geldi."
            eta_sec = 0
            eta_str = "00:00"
        else:
            if stage == 1:
                if step == 0 and segment == 0:
                    progress_pct = 6
                    processed_frames = 0
                    phase_title = "Model Yükleme"
                    phase_desc = "DiT, LLM ve VAE modelleri GPU/RAM havuzuna bağlanıyor..."
                else:
                    cur_step_idx = max(0, step - 1) if step > 0 else 0
                    seg_ratio = (segment / float(total_segments)) if total_segments > 0 else 0.0
                    sub_progress = (cur_step_idx + seg_ratio) / 6.0
                    progress_pct = min(80, max(6, int(6 + sub_progress * 74)))
                    processed_frames = min(total_frames, int(sub_progress * total_frames))
                    active_step = step if step > 0 else 1
                    phase_title = f"DiT Çıkarım (Adım {active_step} / 6)"
                    if segment > 0:
                        short_block = block_name.split(".")[-1] if block_name else f"blok {segment}"
                        phase_desc = f"Katman {segment}/{total_segments} ({short_block}) işleniyor • Hız: {step_rate or 'hesaplanıyor'}"
                    else:
                        phase_desc = f"{processed_frames} / {total_frames} kare latent uzayda işlendi."
            else:
                progress_pct = min(96, 80 + int(((elapsed_sec % 40) / 40.0) * 16))
                processed_frames = total_frames
                phase_title = "Aşama 2: VAE Çözümleme"
                phase_desc = "Latent tensörler RGB video karelerine ve PCM sese dönüştürülüyor..."

            remaining_frames = max(0, total_frames - processed_frames)

            # ETA calculation
            if progress.get("eta_str"):
                eta_str = progress["eta_str"]
                eta_sec = None
            elif elapsed_sec > 6 and progress_pct > 6:
                est_total = elapsed_sec / (progress_pct / 100.0)
                eta_sec = max(0, int(est_total - elapsed_sec))
                m, s = divmod(eta_sec, 60)
                eta_str = f"{m:02d}:{s:02d}"
            else:
                eta_sec = None
                eta_str = "Hesaplanıyor..."

        telemetry = get_system_telemetry()

        resp = {
            "job_id": jid,
            "state": state,
            "status": state,
            "exit_code": exit_code,
            "gate_label": EXIT_CODES.get(str(exit_code), f"Kod {exit_code}") if exit_code is not None else None,
            "frames": total_frames,
            "total_frames": total_frames,
            "processed_frames": processed_frames,
            "remaining_frames": remaining_frames,
            "progress_pct": progress_pct,
            "eta_sec": eta_sec,
            "eta_str": eta_str,
            "phase_title": phase_title,
            "phase_desc": phase_desc,
            "seconds": round(total_frames / 24, 2),
            "seed": meta.get("seed", 42),
            "started": meta.get("started"),
            "elapsed_sec": elapsed_sec,
            "step": progress["step"],
            "total_steps": 6,
            "stage": progress["stage"],
            "step_rate": step_rate,
            "segment": segment,
            "total_segments": total_segments,
            "block_name": block_name,
            "peak_vram_mib": progress["peak_vram_mib"],
            "vram_peak_mb": progress["peak_vram_mib"],
            "telemetry": telemetry,
            "log_tail": log_tail,
            "log_offset": len(all_lines),
            "video_url": video_url,
            "mp4_url": mp4_url,
            "pafta_url": pafta_url,
            "photo_url": photo_url,
            "photo_urls": photo_urls,
            "is_photo": is_photo,
            "noise": progress["gate_noise"],
            "flow": progress["gate_flow"],
            "texture": progress["gate_texture"],
            "quality_gate": {
                "status": progress["gate_status"],
                "noise": progress["gate_noise"],
                "flow": progress["gate_flow"],
                "texture": progress["gate_texture"],
            },
        }
        self.send_json(resp)

    # -----------------------------------------------------------------------
    # API: Past Runs Gallery
    # -----------------------------------------------------------------------
    def handle_get_runs(self):
        runs = []
        visited_dirs = set()

        # Folders to scan: root runs directory, studio_jobs, mcp_jobs
        candidates = []
        if RUNS_DIR.exists():
            for item in RUNS_DIR.iterdir():
                if item.is_dir() and item.name not in ("studio_jobs", "mcp_jobs", "kontrol", "film_jobs", "montaj", "enhanced"):
                    candidates.append(item)
        if JOBS_DIR.exists():
            for item in JOBS_DIR.iterdir():
                if item.is_dir():
                    candidates.append(item)
        if MCP_JOBS_DIR.exists():
            for item in MCP_JOBS_DIR.iterdir():
                if item.is_dir():
                    candidates.append(item)

        # Film Jobs: Hem birleşik filmleri hem de sahneleri Galeriye dahil et
        if FILM_JOBS_DIR.exists():
            for film_dir in FILM_JOBS_DIR.iterdir():
                if not film_dir.is_dir() or not film_dir.name.startswith("film_"):
                    continue

                durum_data = {}
                durum_file = film_dir / "film_durum.json"
                if durum_file.is_file():
                    try:
                        durum_data = json.loads(durum_file.read_text(encoding="utf-8"))
                    except Exception:
                        pass

                senaryo_data = {}
                senaryo_file = film_dir / "senaryo.json"
                if senaryo_file.is_file():
                    try:
                        senaryo_data = json.loads(senaryo_file.read_text(encoding="utf-8"))
                    except Exception:
                        pass

                film_title = durum_data.get("baslik") or senaryo_data.get("baslik") or film_dir.name

                # 1. Birleşik MP4 filmi doğrudan runs listesine ekle
                mp4_cands = list(film_dir.glob("*_birlesik.mp4")) + list(film_dir.glob("film.mp4"))
                if mp4_cands:
                    mp4_file = mp4_cands[0]
                    stat = mp4_file.stat()
                    mtime = stat.st_mtime
                    timestamp = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(mtime))
                    rel_path = mp4_file.relative_to(RUNS_DIR).as_posix()

                    paftas = list(film_dir.glob("**/pafta_*.png"))
                    pafta_url = f"/media/runs/{paftas[0].relative_to(RUNS_DIR).as_posix()}" if paftas else None

                    tot_frames = int(durum_data.get("toplam_kare") or 209)
                    net_duration = round(float(durum_data.get("net_sure_sn") or (tot_frames / 24.0)), 1)
                    scene_count = int(durum_data.get("toplam_sahne") or len(durum_data.get("tamamlanan_klipler") or []))

                    runs.append({
                        "id": film_dir.name,
                        "name": f"🎬 {film_title}",
                        "timestamp": timestamp,
                        "frames": tot_frames,
                        "fps": 24,
                        "duration_sec": net_duration,
                        "duration_s": net_duration,
                        "seed": durum_data.get("tohum", 42),
                        "file_size_bytes": stat.st_size,
                        "prompt": f"Otomatik Film: {scene_count} Sahne, {tot_frames} Kare kesintisiz film.",
                        "video_url": f"/media/runs/{rel_path}",
                        "mp4_url": f"/media/runs/{rel_path}",
                        "pafta_url": pafta_url,
                        "has_video": True,
                        "has_mp4": True,
                        "is_film": True,
                        "gate_status": "KAPI GECTI",
                        "gate_noise": 0.0,
                        "gate_flow": 1.0,
                    })

                # 2. Sahneleri adaylara ekle
                sahne_dirs = sorted([d for d in film_dir.iterdir() if d.is_dir() and d.name.startswith("sahne_")])
                for s_dir in sahne_dirs:
                    if (s_dir / "video.avi").exists():
                        candidates.append(s_dir)

        for folder in candidates:
            if folder in visited_dirs:
                continue
            visited_dirs.add(folder)

            video_file = folder / "video.avi"
            if not video_file.exists():
                photo_file = folder / "photo.png"
                if not photo_file.exists():
                    photo_file = folder / "photo_0.png"
                if not photo_file.exists():
                    continue

                prompt_text = ""
                run_seed = 42
                photo_model_name = "Fotoğraf"
                job_json = folder / "job.json"
                if job_json.exists():
                    try:
                        data = json.loads(job_json.read_text(encoding="utf-8"))
                        prompt_text = data.get("prompt", "")
                        run_seed = data.get("seed", 42)
                        pm = str(data.get("photo_model") or "").lower()
                        if pm == "qwen_edit":
                            photo_model_name = "Qwen-Image-Edit 2509"
                        elif pm == "z_image_turbo":
                            photo_model_name = "Z-Image-Turbo"
                    except Exception:
                        pass
                if not prompt_text:
                    istem_txt = folder / "istem.txt"
                    if istem_txt.exists():
                        try:
                            prompt_text = istem_txt.read_text(encoding="utf-8", errors="replace").strip()
                        except Exception:
                            pass

                stat = photo_file.stat()
                mtime = stat.st_mtime
                timestamp = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(mtime))
                rel_path = folder.relative_to(RUNS_DIR).as_posix()
                batch_photos = sorted(
                    [p for p in folder.glob("photo_*.png") if re.match(r"^photo_\d+\.png$", p.name)],
                    key=lambda p: int(p.stem.split("_")[1]),
                )
                p_main_url = f"/media/runs/{rel_path}/{photo_file.name}"
                p_urls = [f"/media/runs/{rel_path}/{p.name}" for p in batch_photos] if batch_photos else [p_main_url]
                runs.append({
                    "id": folder.name,
                    "name": f"📸 {folder.name}",
                    "timestamp": timestamp,
                    "frames": 1,
                    "fps": 24,
                    "duration_sec": 0,
                    "duration_s": 0,
                    "seed": run_seed,
                    "file_size_bytes": stat.st_size,
                    "prompt": prompt_text,
                    "video_url": None,
                    "mp4_url": None,
                    "pafta_url": p_main_url,
                    "photo_url": p_main_url,
                    "photo_path": f"runs/{rel_path}/{photo_file.name}",
                    "photo_urls": p_urls,
                    "has_video": False,
                    "has_mp4": False,
                    "is_photo": True,
                    "photo_model": photo_model_name,
                    "gate_status": "📸 FOTOĞRAF",
                    "gate_noise": 0.0,
                    "gate_flow": 1.0,
                })
                continue

            pafta_file = folder / "pafta_video.png"
            if not pafta_file.exists():
                paftas = list(folder.glob("pafta_*.png"))
                pafta_file = paftas[0] if paftas else None

            # Frame count detection: job.json or folder name or default
            frames = 209
            job_fps = 24
            prompt_text = ""
            run_seed = 42
            job_json = folder / "job.json"
            if job_json.exists():
                try:
                    data = json.loads(job_json.read_text(encoding="utf-8"))
                    frames = data.get("frames", 209)
                    prompt_text = data.get("prompt", "")
                    run_seed = data.get("seed", 42)
                    job_fps = int(data.get("fps") or 24)
                except Exception:
                    pass

            if not prompt_text:
                istem_txt = folder / "istem.txt"
                if istem_txt.exists():
                    try:
                        prompt_text = istem_txt.read_text(encoding="utf-8", errors="replace").strip()
                    except Exception:
                        pass

            m_kare = re.search(r"_(\d+)kare", folder.name)
            if m_kare:
                frames = int(m_kare.group(1))

            stat = video_file.stat()
            file_size = stat.st_size
            mtime = stat.st_mtime
            timestamp = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(mtime))

            # Display name & prompt resolution
            display_name = folder.name
            if folder.parent.name.startswith("film_"):
                film_parent = folder.parent
                s_senaryo = film_parent / "senaryo.json"
                s_name_found = ""
                if s_senaryo.is_file():
                    try:
                        s_data = json.loads(s_senaryo.read_text(encoding="utf-8"))
                        s_list = s_data.get("sahneler", [])
                        m_idx = re.search(r"sahne_(\d+)", folder.name)
                        if m_idx:
                            s_num = int(m_idx.group(1))
                            if 1 <= s_num <= len(s_list):
                                s_name_found = s_list[s_num - 1].get("ad", "")
                                if not prompt_text:
                                    prompt_text = s_list[s_num - 1].get("istem", "")
                                s_kare = s_list[s_num - 1].get("kare")
                                if s_kare:
                                    frames = int(s_kare)
                        f_title = s_data.get("baslik", "")
                        if f_title and s_name_found:
                            display_name = f"{f_title} — {s_name_found}"
                        elif s_name_found:
                            display_name = f"{folder.name} ({s_name_found})"
                    except Exception:
                        pass
                if not s_name_found:
                    display_name = f"{folder.parent.name} ({folder.name})"

            # Media URLs relative to /media/runs/...
            rel_path = folder.relative_to(RUNS_DIR).as_posix()
            v_url = f"/media/runs/{rel_path}/video.avi"
            mp4_file = folder / "video.mp4"
            m_url = f"/media/runs/{rel_path}/video.mp4" if mp4_file.exists() else None
            p_url = f"/media/runs/{rel_path}/{pafta_file.name}" if pafta_file and pafta_file.exists() else None

            # Extract gate result if known
            progress = parse_progress_and_gate(folder, parse_log_tail(folder / "log.txt", 15))

            calc_duration = round(frames / job_fps, 2) if job_fps > 0 else round(frames / 24, 2)

            runs.append({
                "id": folder.name,
                "name": display_name,
                "timestamp": timestamp,
                "frames": frames,
                "fps": job_fps,
                "duration_sec": calc_duration,
                "duration_s": calc_duration,
                "seed": run_seed,
                "file_size_bytes": file_size,
                "prompt": prompt_text,
                "video_url": v_url,
                "mp4_url": m_url,
                "pafta_url": p_url,
                "has_video": True,
                "has_mp4": bool(m_url),
                "gate_status": progress.get("gate_status"),
                "gate_noise": progress.get("gate_noise"),
                "gate_flow": progress.get("gate_flow"),
            })

        # Sort newest first
        runs.sort(key=lambda r: r["timestamp"], reverse=True)
        self.send_json({"runs": runs, "count": len(runs)})

    # -----------------------------------------------------------------------
    # API: Generate Video
    # -----------------------------------------------------------------------
    def handle_post_generate(self):
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0 or length > 500000:
            self.send_error_json("Geçersiz istek boyutu", 400)
            return

        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception as e:
            self.send_error_json(f"JSON çözümlenemedi: {e}", 400)
            return

        prompt = str(body.get("prompt") or "").strip()
        mode = str(body.get("mode") or "video").strip().lower()
        photo_model = str(body.get("photo_model", "z_image_turbo")).strip().lower()
        strength = max(0.25, min(0.95, float(body.get("strength", 0.60))))
        try:
            batch_count = max(1, min(4, int(body.get("batch_count", 1) or 1)))
        except (ValueError, TypeError):
            batch_count = 1
        vae_tiling = bool(body.get("vae_tiling", False))
        vram_mode = "full" if str(body.get("vram_mode", "offload")).strip().lower() == "full" else "offload"
        raw_refs = body.get("ref_images")
        ref_images = [str(x).strip() for x in raw_refs if str(x).strip()] if isinstance(raw_refs, list) else []
        if mode == "photo":
            frames = int(body.get("frames", 1))
        else:
            frames = int(body.get("frames", 209))
        raw_seed = body.get("seed")
        if raw_seed is None or raw_seed == "" or str(raw_seed).strip().lower() in ("-1", "random", "null", "none"):
            seed = -1
        else:
            try:
                seed = int(raw_seed)
            except (ValueError, TypeError):
                seed = -1

        width = int(body.get("width", 640))
        height = int(body.get("height", 384))
        raw_init = body.get("init_img")
        init_img = str(raw_init).strip() if raw_init and str(raw_init).strip().lower() not in ("none", "null", "") else ""
        raw_end = body.get("end_img")
        end_img = str(raw_end).strip() if raw_end and str(raw_end).strip().lower() not in ("none", "null", "") else ""
        single_process = bool(body.get("single_process", False))
        fps = int(body.get("fps", 24))
        dry_run = bool(body.get("dry_run", False))
        fps = int(body.get("fps", 24))

        # 1. Validation Rules
        if not prompt:
            self.send_error_json("İstem (prompt) boş olamaz", 400)
            return
        if len(prompt) > 20000:
            self.send_error_json("İstem en fazla 20000 karakter olabilir", 400)
            return
        if mode != "photo" and frames not in VALID_FRAMES:
            self.send_error_json(f"Kare sayısı {VALID_FRAMES} listesinden biri olmalıdır (17k+5)", 400)
            return
        if seed != -1 and not (0 <= seed <= 2**31 - 1):
            self.send_error_json("Tohum (seed) 0 ile 2147483647 arasında olmalıdır veya -1 (rastgele) bırakılmalıdır", 400)
            return
        if width % 32 != 0 or height % 32 != 0:
            self.send_error_json("Genişlik ve yükseklik 32'nin tam katı olmalıdır", 400)
            return
        if mode != "photo" and (width * height) < (640 * 384):
            self.send_error_json("Çözünürlük alanı kalibre standarttan (640x384) küçük olamaz", 400)
            return

        # 2. First Frame / Last Frame Validation
        resolved_init = None
        if init_img:
            if mode != "photo" and frames > 192:
                self.send_error_json("İlk kare (-InitImg) referansında donanım güvenliği için en fazla 192 kare üretilebilir", 400)
                return
            cand_p = (ROOT / init_img) if not Path(init_img).is_absolute() else Path(init_img)
            if not cand_p.is_file():
                alt_cand = GIRDI_DIR / cand_p.name
                if alt_cand.is_file():
                    cand_p = alt_cand
                else:
                    matches = list(GIRDI_DIR.glob(f"*_{cand_p.name}"))
                    if matches:
                        matches.sort(key=lambda p: p.stat().st_mtime, reverse=True)
                        cand_p = matches[0]
            if not is_safe_subpath(cand_p, [GIRDI_DIR, RUNS_DIR]) or not cand_p.is_file():
                self.send_error_json(f"İlk kare görseli bulunamadı veya geçersiz: {init_img}", 400)
                return
            resolved_init = str(cand_p.resolve())

        resolved_end = None
        if end_img:
            gpu_info = get_gpu_info()
            vram = gpu_info.get("vram_total", 4096)
            cap = 175 if vram < 8192 else 192
            if frames > cap:
                self.send_error_json(f"Son kare (-EndImg) referansında {vram}MB GPU için tavan {cap} karedir", 400)
                return
            cand_p = (ROOT / end_img) if not Path(end_img).is_absolute() else Path(end_img)
            if not cand_p.is_file():
                alt_cand = GIRDI_DIR / cand_p.name
                if alt_cand.is_file():
                    cand_p = alt_cand
                else:
                    matches = list(GIRDI_DIR.glob(f"*_{cand_p.name}"))
                    if matches:
                        matches.sort(key=lambda p: p.stat().st_mtime, reverse=True)
                        cand_p = matches[0]
            if not is_safe_subpath(cand_p, [GIRDI_DIR, RUNS_DIR]) or not cand_p.is_file():
                self.send_error_json(f"Son kare görseli bulunamadı veya geçersiz: {end_img}", 400)
                return
            resolved_end = str(cand_p.resolve())

        # 3. Check GPU Availability (unless dry-run)
        if not dry_run:
            active = get_active_job()
            if active:
                self.send_error_json(f"GPU meşgul: Aktif bir üretim görevi çalışıyor (İş: {active['job_id']})", 409)
                return
            if DUR_FILE.exists():
                self.send_error_json("ROOT/DUR dosyası mevcut. Önceki durdurma dosyasını kaldırıp tekrar deneyin.", 400)
                return

        # 4. Dry Run (-Kuru) Execution Mode
        if dry_run:
            if mode == "photo":
                actual_seed = seed if seed != -1 else random.randint(1, 2**31 - 1)
                is_qwen_e = str(photo_model or "").strip().lower() == "qwen_edit"
                model_name = "Qwen-Image-Edit-2509 (Q4_K_M GGUF)" if is_qwen_e else "Z-Image-Turbo (Q8_0 GGUF)"
                steps_str = f"20 | Referans: {len(ref_images)}" if is_qwen_e else "8"
                dry_out = (
                    f"KURU TEST: Fotoğraf Modu Doğrulandı ({model_name})\n"
                    f"Çözünürlük: {width}x{height} | Adım: {steps_str} | Varyasyon: {batch_count} | Tohum: {actual_seed}\n"
                    f"VRAM Modu: {vram_mode} | VAE Tiling: {'acik' if vae_tiling else 'kapali'}\n"
                    f"İstem: {prompt}\n"
                    f"GPU ve model yapılandırması hazır. Gerçek üretim için 'Fotoğrafı Üret' butonuna basabilirsiniz."
                )
                self.send_json({
                    "success": True,
                    "dry_run": True,
                    "job_id": "dry_run",
                    "status": "done",
                    "state": "done",
                    "log_tail": [l.strip() for l in dry_out.splitlines() if l.strip()],
                    "output": dry_out,
                })
                return

            actual_seed = seed if seed != -1 else random.randint(1, 2**31 - 1)
            temp_prompt = JOBS_DIR / f"_temp_kuru_{uuid.uuid4().hex[:8]}.txt"
            temp_prompt.write_text(prompt, encoding="utf-8")
            cmd = [
                "powershell.exe",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(ROOT / "scripts" / "uret.ps1"),
                "-Istem",
                str(temp_prompt),
                "-Kare",
                str(frames),
                "-Seed",
                str(actual_seed),
                "-W",
                str(width),
                "-H",
                str(height),
                "-Kuru",
            ]
            if fps and fps != 24:
                cmd.extend(["-Fps", str(fps)])
            if resolved_init:
                cmd.extend(["-InitImg", resolved_init])
            if resolved_end:
                cmd.extend(["-EndImg", resolved_end])
            if single_process:
                cmd.append("-TekAsama")

            try:
                res = subprocess.run(cmd, capture_output=True, text=True, timeout=15, creationflags=CF)
                temp_prompt.unlink(missing_ok=True)
                out_txt = res.stdout + ("\n" + res.stderr if res.stderr else "")
                self.send_json({
                    "success": True,
                    "dry_run": True,
                    "job_id": "dry_run",
                    "status": "done",
                    "state": "done",
                    "log_tail": [l.strip() for l in out_txt.splitlines() if l.strip()],
                    "output": out_txt,
                })
                return
            except Exception as e:
                temp_prompt.unlink(missing_ok=True)
                self.send_error_json(f"Kuru test çalıştırılamadı: {e}", 500)
                return

        # 5. Real Job Launch
        ok, meta, err = start_generation_job(
            prompt=prompt,
            frames=frames,
            seed=seed,
            width=width,
            height=height,
            init_img=init_img,
            end_img=end_img,
            single_process=single_process,
            mode=mode,
            strength=strength,
            photo_model=photo_model,
            fps=fps,
            batch_count=batch_count,
            vae_tiling=vae_tiling,
            vram_mode=vram_mode,
            ref_images=ref_images,
        )
        if not ok or not meta:
            status = 409 if err and "GPU meşgul" in err else 400
            self.send_error_json(err or "Üretim başlatılamadı", status)
            return

        eff_fps = max(1, fps) if mode != "photo" else 24
        self.send_json({
            "success": True,
            "job_id": meta["id"],
            "state": "running",
            "mode": mode,
            "frames": frames if mode != "photo" else 1,
            "fps": eff_fps,
            "seconds": round(frames / eff_fps, 2) if mode != "photo" else 0.1,
            "output": meta["output"],
        })

    # -----------------------------------------------------------------------
    # API: Cancel Job
    # -----------------------------------------------------------------------
    def handle_post_cancel(self):
        length = int(self.headers.get("Content-Length", 0))
        target_jid = None
        if length > 0:
            try:
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                target_jid = body.get("job_id")
            except Exception:
                pass

        if not target_jid:
            active = get_active_job()
            if active and active.get("job_id") != "external_run":
                target_jid = active.get("job_id")

        if not target_jid:
            # Still signal DUR if DUR file or lock exists
            DUR_FILE.write_text("studio_cancel", encoding="utf-8")
            time.sleep(2)
            DUR_FILE.unlink(missing_ok=True)
            self.send_json({"success": True, "message": "Durdurma sinyali (DUR) gonderildi"})
            return

        meta = get_job_meta(target_jid)
        if not meta:
            self.send_error_json("İş kaydı bulunamadı", 404)
            return

        base_dir = JOBS_DIR if (JOBS_DIR / target_jid).exists() else MCP_JOBS_DIR
        job_dir = base_dir / target_jid

        # Signal graceful DUR first
        DUR_FILE.write_text("studio_cancel", encoding="utf-8")
        killed = False
        try:
            wait_end = time.time() + 12
            while time.time() < wait_end and is_process_alive(meta):
                time.sleep(1)

            # If still alive, terminate process tree
            if is_process_alive(meta) and meta.get("pid"):
                killed = True
                subprocess.run(
                    ["taskkill", "/PID", str(meta["pid"]), "/T", "/F"],
                    capture_output=True,
                    creationflags=CF,
                )
                time.sleep(1)
        finally:
            DUR_FILE.unlink(missing_ok=True)

        # Cleanup lock if process was forcefully killed
        if killed and GPU_LOCK_FILE.exists():
            try:
                if GPU_LOCK_FILE.read_text(encoding="ascii", errors="ignore").split()[0] == str(meta.get("pid")):
                    GPU_LOCK_FILE.unlink(missing_ok=True)
            except Exception:
                pass

        meta["cancelled"] = True
        (job_dir / "job.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

        self.send_json({"success": True, "job_id": target_jid, "state": "cancelled", "forced_kill": killed})

    # -----------------------------------------------------------------------
    # API: Image Upload (First / Last Frame)
    # -----------------------------------------------------------------------
    def handle_post_upload(self):
        content_type = self.headers.get("Content-Type", "")
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0 or length > 50 * 1024 * 1024:
            self.send_error_json("Görsel boyutu en fazla 50 MB olabilir", 400)
            return

        data_bytes = None
        orig_name = "upload.png"

        # 1. Base64 JSON upload
        if "application/json" in content_type:
            try:
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                raw_b64 = body.get("data", "")
                if "," in raw_b64:
                    raw_b64 = raw_b64.split(",", 1)[1]
                data_bytes = base64.b64decode(raw_b64)
                orig_name = str(body.get("filename") or "frame.png").strip()
            except Exception as e:
                self.send_error_json(f"Görsel verisi çözümlenemedi: {e}", 400)
                return

        # 2. Multipart form data upload
        elif "multipart/form-data" in content_type:
            try:
                boundary = content_type.split("boundary=")[1].strip().encode("ascii")
                raw_body = self.rfile.read(length)
                parts = raw_body.split(b"--" + boundary)
                for part in parts:
                    if b'name="file"' in part:
                        headers_body = part.split(b"\r\n\r\n", 1)
                        if len(headers_body) == 2:
                            part_header, part_data = headers_body
                            # Extract filename
                            m_fn = re.search(r'filename="([^"]+)"', part_header.decode("utf-8", errors="ignore"))
                            if m_fn:
                                orig_name = m_fn.group(1)
                            # Strip trailing \r\n
                            data_bytes = part_data.rstrip(b"\r\n")
                            break
            except Exception as e:
                self.send_error_json(f"Multipart görsel yükleme başarısız: {e}", 400)
                return

        if not data_bytes:
            self.send_error_json("Görsel verisi alınamadı", 400)
            return

        # Magic byte verification (PNG, JPEG, WEBP)
        ext = None
        if data_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
            ext = ".png"
        elif data_bytes.startswith(b"\xff\xd8\xff"):
            ext = ".jpg"
        elif len(data_bytes) > 12 and data_bytes[:4] == b"RIFF" and data_bytes[8:12] == b"WEBP":
            ext = ".webp"

        if not ext:
            self.send_error_json("Desteklenmeyen format. Yalnızca PNG, JPEG ve WEBP kabul edilir.", 400)
            return

        # Sanitize filename
        clean_stem = re.sub(r"[^a-zA-Z0-9_\-]", "_", Path(orig_name).stem)[:24]
        safe_filename = f"girdi_{time.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:4]}_{clean_stem}{ext}"
        target_file = GIRDI_DIR / safe_filename

        try:
            target_file.write_bytes(data_bytes)
        except OSError as e:
            self.send_error_json(f"Dosya kaydedilemedi: {e}", 500)
            return

        self.send_json({
            "success": True,
            "filename": safe_filename,
            "path": f"girdi/{safe_filename}",
            "filepath": f"girdi/{safe_filename}",
            "media_url": f"/media/girdi/{safe_filename}",
            "preview_url": f"/media/girdi/{safe_filename}",
        })

    # -----------------------------------------------------------------------
    # API: Extract Frame (Video Chaining & Snapshots)
    # -----------------------------------------------------------------------
    def handle_post_extract_frame(self):
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0:
            self.send_error_json("İstek gövdesi boş olamaz", 400)
            return

        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception as e:
            self.send_error_json(f"JSON verisi çözümlenemedi: {e}", 400)
            return

        job_id = body.get("job_id")
        video_path_str = body.get("video_path")
        frame_type = body.get("frame_type", "last")

        # Locate target video file
        target_video = None
        if job_id:
            for bdir in (JOBS_DIR, MCP_JOBS_DIR, RUNS_DIR):
                cand = bdir / job_id / "video.avi"
                if cand.exists() and cand.is_file():
                    target_video = cand
                    break
                cand2 = RUNS_DIR / job_id / "video.avi"
                if cand2.exists() and cand2.is_file():
                    target_video = cand2
                    break
        elif video_path_str:
            clean_str = video_path_str.replace("\\", "/")
            if clean_str.startswith("/media/"):
                clean_str = clean_str[len("/media/") :]
            cand = (ROOT / clean_str) if not Path(clean_str).is_absolute() else Path(clean_str)
            if cand.exists() and cand.is_file():
                target_video = cand

        if not target_video:
            self.send_error_json("Hedef video dosyası bulunamadı", 404)
            return

        # Security check: must be strictly inside RUNS_DIR or GIRDI_DIR
        if not is_safe_subpath(target_video, [RUNS_DIR, GIRDI_DIR]):
            self.send_error_json("Yetkisiz dosya erişimi engellendi (Path Traversal)", 403)
            return

        # Extract frame via OpenCV
        try:
            import cv2
        except ImportError:
            self.send_error_json("OpenCV (cv2) modülü kurulu değil", 500)
            return

        cap = cv2.VideoCapture(str(target_video.resolve()))
        if not cap.isOpened():
            self.send_error_json("Video dosyası açılamadı", 400)
            return

        try:
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            if total_frames <= 0:
                self.send_error_json("Video kare sayısı okunamadı veya video boş", 400)
                return

            if frame_type == "last":
                # AGENTS.md rule: "use the REAL last frame of the previous video (frame count minus one), never frame 205 of 209"
                target_idx = max(0, total_frames - 1)
            elif frame_type == "middle":
                target_idx = max(0, total_frames // 2)
            else:
                try:
                    target_idx = min(max(0, int(frame_type)), total_frames - 1)
                except (ValueError, TypeError):
                    target_idx = max(0, total_frames - 1)

            cap.set(cv2.CAP_PROP_POS_FRAMES, target_idx)
            ret, frame = cap.read()
            cap.release()
            if not ret or frame is None:
                self.send_error_json(f"Kare {target_idx} okunamadı", 500)
                return

            h, w = frame.shape[:2]

            # Generate safe output filename in GIRDI_DIR
            jid_label = re.sub(r"[^a-zA-Z0-9_\-]", "_", job_id or target_video.parent.name)[:30]
            prefix = "chain" if frame_type == "last" else "photo"
            out_filename = f"{prefix}_{jid_label}_kare{target_idx}_{uuid.uuid4().hex[:4]}.png"
            out_path = GIRDI_DIR / out_filename

            if not is_safe_subpath(out_path, [GIRDI_DIR]):
                self.send_error_json("Hedef dosya yolu güvenlik dışı", 403)
                return

            success = cv2.imwrite(str(out_path.resolve()), frame)
            if not success or not out_path.exists():
                self.send_error_json("Kare PNG olarak kaydedilemedi", 500)
                return

            self.send_json({
                "success": True,
                "frame_index": target_idx,
                "total_frames": total_frames,
                "filename": out_filename,
                "filepath": f"girdi/{out_filename}",
                "preview_url": f"/media/girdi/{out_filename}",
                "width": w,
                "height": h,
            })
        finally:
            cap.release()

    # -----------------------------------------------------------------------
    # API: Convert Video to MP4
    # -----------------------------------------------------------------------
    def handle_post_convert_to_mp4(self):
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0 or length > 50000:
            self.send_error_json("Geçersiz istek boyutu", 400)
            return

        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception as e:
            self.send_error_json(f"JSON çözümlenemedi: {e}", 400)
            return

        job_id = str(body.get("job_id") or "").strip()
        video_path_str = str(body.get("video_path") or "").strip()

        target_video = None
        if job_id:
            for base in (JOBS_DIR, MCP_JOBS_DIR):
                cand = base / job_id / "video.avi"
                if cand.exists():
                    target_video = cand
                    break

        if not target_video and video_path_str:
            v_clean = video_path_str.replace("\\", "/").strip()
            if v_clean.startswith("/media/runs/"):
                sub = v_clean[len("/media/runs/") :]
                target_video = RUNS_DIR / sub
            elif v_clean.startswith("runs/"):
                target_video = ROOT / v_clean
            elif v_clean.startswith("/media/"):
                target_video = RUNS_DIR / v_clean[len("/media/") :]
            else:
                target_video = Path(v_clean)
                if not target_video.is_absolute():
                    target_video = ROOT / target_video

        if not target_video:
            self.send_error_json("Dönüştürülecek AVI videosu belirtilmedi veya bulunamadı", 400)
            return

        # Security check: must resolve inside RUNS_DIR
        if not is_safe_subpath(target_video, [RUNS_DIR]):
            self.send_error_json("Erişim reddedildi (Güvenlik ihlali: dosya izin verilen dizin dışında)", 403)
            return

        if not target_video.exists():
            self.send_error_json("Kaynak video dosyası mevcut değil", 404)
            return

        if target_video.suffix.lower() != ".avi":
            self.send_error_json("Yalnızca .avi uzantılı dosyalar MP4'e dönüştürülebilir", 400)
            return

        meta = get_job_meta(job_id) if job_id else None
        target_fps = int(body.get("fps") or (meta.get("fps") if meta else 24) or 24)
        mp4_path = target_video.with_suffix(".mp4")
        ok, out_path, err = convert_avi_to_mp4(target_video, mp4_path, target_fps=target_fps)
        if not ok or not out_path or not out_path.exists():
            self.send_error_json(f"Dönüştürme başarısız: {err}", 500)
            return

        # Compute relative URL
        try:
            rel = out_path.relative_to(RUNS_DIR).as_posix()
            mp4_url = f"/media/runs/{rel}"
        except ValueError:
            mp4_url = f"/media/{out_path.name}"

        self.send_json({
            "success": True,
            "job_id": job_id or target_video.parent.name,
            "avi_path": str(target_video),
            "mp4_path": str(out_path),
            "mp4_url": mp4_url,
            "file_size_bytes": out_path.stat().st_size,
        })

    # -----------------------------------------------------------------------
    # API: Queue Handlers
    # -----------------------------------------------------------------------
    def handle_get_queue(self):
        with _queue_lock:
            q_copy = list(_job_queue)
        self.send_json({"success": True, "queue": q_copy})

    def handle_post_queue_add(self):
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0 or length > 500000:
            self.send_error_json("Geçersiz istek boyutu", 400)
            return
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception as e:
            self.send_error_json(f"JSON çözümlenemedi: {e}", 400)
            return

        prompt = str(body.get("prompt") or "").strip()
        mode = str(body.get("mode") or "video").strip().lower()
        strength = max(0.25, min(0.95, float(body.get("strength", 0.60))))
        photo_model = str(body.get("photo_model", "z_image_turbo")).strip().lower()
        try:
            batch_count = max(1, min(4, int(body.get("batch_count", 1) or 1)))
        except (ValueError, TypeError):
            batch_count = 1
        vae_tiling = bool(body.get("vae_tiling", False))
        vram_mode = "full" if str(body.get("vram_mode", "offload")).strip().lower() == "full" else "offload"
        raw_refs = body.get("ref_images")
        ref_images = [str(x).strip() for x in raw_refs if str(x).strip()] if isinstance(raw_refs, list) else []

        if mode == "photo":
            frames = int(body.get("frames", 1))
        else:
            frames = int(body.get("frames", 209))

        raw_seed = body.get("seed")
        if raw_seed is None or raw_seed == "" or str(raw_seed).strip().lower() in ("-1", "random", "null", "none"):
            seed = -1
        else:
            try:
                seed = int(raw_seed)
            except (ValueError, TypeError):
                seed = -1

        width = int(body.get("width", 640))
        height = int(body.get("height", 384))
        raw_init = body.get("init_img")
        init_img = str(raw_init).strip() if raw_init and str(raw_init).strip().lower() not in ("none", "null", "") else ""
        raw_end = body.get("end_img")
        end_img = str(raw_end).strip() if raw_end and str(raw_end).strip().lower() not in ("none", "null", "") else ""
        single_process = bool(body.get("single_process", False))
        fps = int(body.get("fps", 24))

        if not prompt:
            self.send_error_json("İstem (prompt) boş olamaz", 400)
            return
        if len(prompt) > 20000:
            self.send_error_json("İstem en fazla 20000 karakter olabilir", 400)
            return
        if mode != "photo" and frames not in VALID_FRAMES:
            self.send_error_json(f"Kare sayısı {VALID_FRAMES} listesinden biri olmalıdır", 400)
            return
        if seed != -1 and not (0 <= seed <= 2**31 - 1):
            self.send_error_json("Tohum (seed) 0 ile 2147483647 arasında olmalıdır veya -1 (rastgele) bırakılmalıdır", 400)
            return
        if width % 32 != 0 or height % 32 != 0:
            self.send_error_json("Genişlik ve yükseklik 32'nin tam katı olmalıdır", 400)
            return
        if mode != "photo" and (width * height) < (640 * 384):
            self.send_error_json("Çözünürlük alanı kalibre standarttan küçük olamaz", 400)
            return

        qid = f"q-{time.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:4]}"
        item = {
            "queue_id": qid,
            "prompt": prompt,
            "mode": mode,
            "photo_model": photo_model,
            "strength": strength,
            "batch_count": batch_count,
            "vae_tiling": vae_tiling,
            "vram_mode": vram_mode,
            "frames": frames,
            "fps": fps,
            "seed": seed,
            "width": width,
            "height": height,
            "init_img": init_img,
            "end_img": end_img,
            "single_process": single_process,
            "status": "pending",
            "job_id": None,
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "started_at": None,
            "completed_at": None,
            "error": None,
        }
        with _queue_lock:
            _job_queue.append(item)
        save_queue_to_disk()
        self.send_json({"success": True, "item": item, "queue_len": len(_job_queue)})

    def handle_post_restart(self):
        """Gracefully restarts server only after any active generation job finishes."""
        active = get_active_job()
        if active:
            self.send_json({
                "success": True,
                "waiting": True,
                "status": "waiting",
                "active_job": active["job_id"],
                "message": f"Aktif üretim görevi ({active['job_id']}) devam ediyor. İşlem tamamlandıktan hemen sonra yeniden başlatılacak."
            })
        else:
            self.send_json({
                "success": True,
                "waiting": False,
                "status": "restarting",
                "message": "Sunucu hemen yeniden başlatılıyor..."
            })

        def _do_restart():
            wait_for_active_job_completion(timeout_sec=3600)
            time.sleep(1.0)
            print("🔄 [Restart] Sunucu yeniden başlatılıyor...")
            try:
                subprocess.Popen([sys.executable] + sys.argv, creationflags=CF)
            except Exception as e:
                print(f"Yeniden başlatma hatası: {e}")
            os._exit(0)

        threading.Thread(target=_do_restart, daemon=True).start()

    def handle_post_queue_remove(self):
        length = int(self.headers.get("Content-Length", 0))
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
        except Exception as e:
            self.send_error_json(f"JSON çözümlenemedi: {e}", 400)
            return
        qid = str(body.get("queue_id") or "").strip()
        if not qid:
            self.send_error_json("queue_id belirtilmelidir", 400)
            return
        removed = False
        with _queue_lock:
            for i, it in enumerate(_job_queue):
                if it.get("queue_id") == qid:
                    if it.get("status") == "pending":
                        _job_queue.pop(i)
                        removed = True
                    break
        if removed:
            save_queue_to_disk()
            self.send_json({"success": True, "removed": qid})
        else:
            self.send_error_json("Kuyruk öğesi bulunamadı veya beklemede değil", 404)

    def handle_post_queue_clear(self):
        with _queue_lock:
            global _job_queue
            _job_queue = [it for it in _job_queue if it.get("status") == "running"]
        save_queue_to_disk()
        self.send_json({"success": True, "queue": _job_queue})

    # -----------------------------------------------------------------------
    # API: Characters Handlers
    # -----------------------------------------------------------------------
    def handle_post_characters(self):
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0 or length > 500000:
            self.send_error_json("Geçersiz istek boyutu", 400)
            return
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception as e:
            self.send_error_json(f"JSON çözümlenemedi: {e}", 400)
            return

        name = str(body.get("name") or "").strip()
        if not name:
            self.send_error_json("Karakter adı boş olamaz", 400)
            return

        cid = str(body.get("id") or "").strip().lower()
        if not cid:
            cid = re.sub(r"[^a-z0-9_-]+", "-", name.lower()).strip("-")
            if not cid:
                cid = "char-" + uuid.uuid4().hex[:4]

        role = str(body.get("role") or "").strip()
        description = str(body.get("description") or "").strip()
        prompt_snippet = str(body.get("prompt_snippet") or "").strip()
        face_img = str(body.get("face_img") or "").strip()
        avatar_url = str(body.get("avatar_url") or "").strip()

        chars = load_characters()
        updated = False
        for c in chars:
            if c.get("id") == cid:
                c.update({
                    "name": name,
                    "role": role,
                    "description": description,
                    "prompt_snippet": prompt_snippet,
                    "face_img": face_img,
                    "avatar_url": avatar_url,
                })
                updated = True
                break
        if not updated:
            chars.append({
                "id": cid,
                "name": name,
                "role": role,
                "description": description,
                "prompt_snippet": prompt_snippet,
                "face_img": face_img,
                "avatar_url": avatar_url,
            })
        save_characters(chars)
        self.send_json({"success": True, "characters": chars, "character_id": cid})

    def handle_post_characters_delete(self):
        length = int(self.headers.get("Content-Length", 0))
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
        except Exception as e:
            self.send_error_json(f"JSON çözümlenemedi: {e}", 400)
            return
        cid = str(body.get("id") or "").strip().lower()
        if not cid:
            self.send_error_json("Karakter id belirtilmelidir", 400)
            return
        chars = load_characters()
        new_chars = [c for c in chars if c.get("id") != cid]
        save_characters(new_chars)
        self.send_json({"success": True, "characters": new_chars})

    def handle_post_presets(self):
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0 or length > 500000:
            self.send_error_json("Geçersiz istek boyutu", 400)
            return
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception as e:
            self.send_error_json(f"JSON çözümlenemedi: {e}", 400)
            return

        name = str(body.get("name") or "").strip()
        if not name:
            self.send_error_json("Şablon adı boş olamaz", 400)
            return
        if len(name) > 100:
            self.send_error_json("Şablon adı en fazla 100 karakter olabilir", 400)
            return

        prompt = str(body.get("prompt") or "").strip()
        if not prompt:
            self.send_error_json("İstem boş olamaz", 400)
            return
        if len(prompt) > 20000:
            self.send_error_json("İstem en fazla 20000 karakter olabilir", 400)
            return

        pid = str(body.get("id") or "").strip().lower()
        if not pid:
            pid = "preset-" + uuid.uuid4().hex[:8]

        frames = int(body.get("frames") or 209)
        width = int(body.get("width") or 640)
        height = int(body.get("height") or 384)
        voice = str(body.get("voice") or "").strip()
        action = str(body.get("action") or "").strip()
        ambience = str(body.get("ambience") or "").strip()

        presets = load_presets()
        updated = False
        for p in presets:
            if p.get("id") == pid:
                p.update({
                    "name": name,
                    "prompt": prompt,
                    "frames": frames,
                    "width": width,
                    "height": height,
                    "voice": voice,
                    "action": action,
                    "ambience": ambience,
                })
                updated = True
                break
        if not updated:
            presets.append({
                "id": pid,
                "name": name,
                "prompt": prompt,
                "frames": frames,
                "width": width,
                "height": height,
                "voice": voice,
                "action": action,
                "ambience": ambience,
            })
        save_presets(presets)
        self.send_json({"success": True, "presets": presets, "preset_id": pid})

    def handle_post_presets_delete(self):
        length = int(self.headers.get("Content-Length", 0))
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
        except Exception as e:
            self.send_error_json(f"JSON çözümlenemedi: {e}", 400)
            return
        pid = str(body.get("id") or "").strip().lower()
        if not pid:
            self.send_error_json("Şablon id belirtilmelidir", 400)
            return
        presets = load_presets()
        new_presets = [p for p in presets if p.get("id") != pid]
        save_presets(new_presets)
        self.send_json({"success": True, "presets": new_presets})

    # -----------------------------------------------------------------------
    # API: Storyboard Stitch Handlers
    # -----------------------------------------------------------------------
    def handle_post_stitch_clips(self):
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0 or length > 500000:
            self.send_error_json("Geçersiz istek boyutu", 400)
            return
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception as e:
            self.send_error_json(f"JSON çözümlenemedi: {e}", 400)
            return

        raw_clips = body.get("clips")
        if not isinstance(raw_clips, list) or len(raw_clips) < 2:
            self.send_error_json("En az 2 video klibi seçilmelidir", 400)
            return
        if len(raw_clips) > 50:
            self.send_error_json("En fazla 50 klip birleştirilebilir", 400)
            return

        clip_paths = []
        for rc in raw_clips:
            c_str = str(rc).strip()
            cand = resolve_media_path(c_str, [RUNS_DIR, GIRDI_DIR])
            if not cand or not cand.is_file():
                self.send_error_json(f"Klip dosyası bulunamadı veya geçersiz: {c_str}", 400)
                return
            clip_paths.append(cand)

        out_name = f"film_{time.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}.mp4"
        out_path = MONTAJ_DIR / out_name

        ok, res_path, err = stitch_video_clips(clip_paths, out_path)
        if not ok or not res_path:
            self.send_error_json(err or "Klip montajı başarısız oldu", 500)
            return

        try:
            rel = res_path.relative_to(RUNS_DIR).as_posix()
            url = f"/media/runs/{rel}"
        except ValueError:
            url = f"/media/montaj/{out_name}"

        self.send_json({
            "success": True,
            "output_path": str(res_path.relative_to(ROOT)),
            "url": url,
            "filename": out_name,
            "file_size_bytes": res_path.stat().st_size,
            "clip_count": len(clip_paths)
        })

    # -----------------------------------------------------------------------
    # API: Enhance Video Handlers
    # -----------------------------------------------------------------------
    def handle_post_enhance_video(self):
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0 or length > 500000:
            self.send_error_json("Geçersiz istek boyutu", 400)
            return
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception as e:
            self.send_error_json(f"JSON çözümlenemedi: {e}", 400)
            return

        raw_path = str(body.get("video_path") or "").strip()
        scale_mode = str(body.get("scale_mode") or "1080p").strip().lower()
        target_fps = int(body.get("target_fps", 60))
        sharpen = bool(body.get("sharpen", True))
        mi_mode = str(body.get("mi_mode") or "mci").strip().lower()
        if mi_mode not in ("rife", "mci", "framerate", "blend"):
            mi_mode = "mci"
        if mi_mode == "rife" and _is_gpu_busy_for_llm():
            self.send_error_json("GPU meşgul: Video üretimi devam ederken RIFE AI çalıştırılamaz.", 409)
            return
        denoise = bool(body.get("denoise", False))
        color_grade = bool(body.get("color_grade", False))
        normalize_audio = bool(body.get("normalize_audio", False))
        ai_upscale = bool(body.get("ai_upscale", False))
        cas_sharpen = bool(body.get("cas_sharpen", False))
        deband = bool(body.get("deband", False))
        deshake = bool(body.get("deshake", False))
        film_grain = bool(body.get("film_grain", False))
        if (ai_upscale or (target_fps > 0 and target_fps != 24 and mi_mode == "rife")) and (_is_gpu_busy_for_llm() or _is_gpu_postprocess_busy()):
            self.send_error_json("GPU meşgul: Başka bir video üretimi veya AI büyütme/RIFE işlemi devam ediyor.", 409)
            return
        try:
            crf = int(body.get("crf", 17))
        except (TypeError, ValueError):
            crf = 17
        crf = max(12, min(28, crf))

        if not raw_path:
            self.send_error_json("video_path belirtilmelidir", 400)
            return

        cand = resolve_media_path(raw_path, [RUNS_DIR, GIRDI_DIR])
        if not cand or not cand.is_file():
            self.send_error_json(f"Video dosyası bulunamadı veya geçersiz: {raw_path}", 400)
            return

        # Prefer retimed MP4 sibling to preserve user's custom FPS duration (e.g. 12 FPS: 17.4s)
        if cand.suffix.lower() == ".avi":
            cand_mp4 = cand.with_suffix(".mp4")
            if cand_mp4.is_file():
                cand = cand_mp4
            else:
                job_json = cand.parent / "job.json"
                job_fps = 24
                if job_json.is_file():
                    try:
                        with open(job_json, "r", encoding="utf-8") as jf:
                            jdata = json.load(jf)
                            job_fps = int(jdata.get("fps", 24))
                    except Exception:
                        pass
                ok_conv, mp4_out, _ = convert_avi_to_mp4(cand, cand_mp4, target_fps=job_fps)
                if ok_conv and mp4_out and mp4_out.is_file():
                    cand = mp4_out

        out_name = f"enhanced_{time.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}.mp4"
        out_path = ENHANCE_DIR / out_name
        is_async = bool(body.get("async", False))

        def _build_res(res_path: Path) -> dict:
            try:
                rel = res_path.relative_to(RUNS_DIR).as_posix()
                url = f"/media/runs/{rel}"
            except ValueError:
                url = f"/media/enhanced/{out_name}"
            return {
                "success": True,
                "output_path": str(res_path.relative_to(ROOT)),
                "url": url,
                "filename": out_name,
                "file_size_bytes": res_path.stat().st_size,
                "scale_mode": scale_mode,
                "fps": target_fps if target_fps > 0 else 24,
            }

        if is_async:
            task_id = f"pp_{int(time.time())}_{uuid.uuid4().hex[:6]}"
            with _postprocess_lock:
                _postprocess_tasks[task_id] = {
                    "task_id": task_id,
                    "status": "running",
                    "uses_gpu": bool(ai_upscale or (target_fps > 0 and target_fps != 24 and mi_mode == "rife")),
                    "percent": 0,
                    "frame": 0,
                    "total_frames": 0,
                    "fps": 0.0,
                    "speed": "",
                    "elapsed_sec": 0,
                    "eta_sec": None,
                    "out_sec": 0.0,
                    "duration_sec": 0.0,
                    "message": "FFmpeg kalite yükseltme başlatılıyor...",
                    "result": None,
                    "error": None,
                }

            def _worker_enh():
                def _cb(info: dict):
                    with _postprocess_lock:
                        t = _postprocess_tasks.get(task_id)
                        if t:
                            t.update(info)
                            eta_txt = f"~{info['eta_sec']} sn" if info.get("eta_sec") is not None else "hesaplanıyor..."
                            t["message"] = f"Kare: {info['frame']}/{info['total_frames'] or '?'} • Hız: {info['fps']} fps ({info['speed'] or '-'}) • Kalan: {eta_txt}"

                ok, res_path, err = enhance_video(
                    cand,
                    out_path,
                    scale_mode=scale_mode,
                    target_fps=target_fps,
                    sharpen=sharpen,
                    mi_mode=mi_mode,
                    denoise=denoise,
                    color_grade=color_grade,
                    normalize_audio=normalize_audio,
                    crf=crf,
                    ai_upscale=ai_upscale,
                    cas_sharpen=cas_sharpen,
                    deband=deband,
                    deshake=deshake,
                    film_grain=film_grain,
                    progress_cb=_cb,
                )
                with _postprocess_lock:
                    t = _postprocess_tasks.get(task_id)
                    if t:
                        if ok and res_path:
                            t["status"] = "done"
                            t["percent"] = 100
                            t["eta_sec"] = 0
                            t["result"] = _build_res(res_path)
                            t["message"] = "Kalite yükseltme tamamlandı."
                        else:
                            t["status"] = "error"
                            t["error"] = err or "Kalite yükseltme başarısız oldu"
                            t["message"] = t["error"]

            threading.Thread(target=_worker_enh, daemon=True).start()
            self.send_json({"success": True, "async": True, "task_id": task_id})
            return

        ok, res_path, err = enhance_video(
            cand,
            out_path,
            scale_mode=scale_mode,
            target_fps=target_fps,
            sharpen=sharpen,
            mi_mode=mi_mode,
            denoise=denoise,
            color_grade=color_grade,
            normalize_audio=normalize_audio,
            crf=crf,
            ai_upscale=ai_upscale,
            cas_sharpen=cas_sharpen,
            deband=deband,
            deshake=deshake,
            film_grain=film_grain,
        )
        if not ok or not res_path:
            self.send_error_json(err or "Kalite yükseltme başarısız oldu", 500)
            return

        self.send_json(_build_res(res_path))

    def handle_post_fps_boost(self):
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0 or length > 500000:
            self.send_error_json("Geçersiz istek boyutu", 400)
            return
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception as e:
            self.send_error_json(f"JSON çözümlenemedi: {e}", 400)
            return

        job_id = str(body.get("job_id") or "").strip()
        film_id = str(body.get("film_id") or "").strip()
        raw_path = str(body.get("video_path") or "").strip()
        target_fps = int(body.get("target_fps", 60))
        mode = str(body.get("mode") or "mci").strip().lower()

        if target_fps not in (30, 48, 60, 120):
            target_fps = 60
        if mode not in ("rife", "mci", "framerate", "blend"):
            mode = "mci"
        if mode == "rife" and (_is_gpu_busy_for_llm() or _is_gpu_postprocess_busy()):
            self.send_error_json("GPU meşgul: Başka bir video üretimi veya RIFE/AI işlemi devam ediyor.", 409)
            return

        input_video = None
        output_video = None
        rel_url = None

        if job_id:
            job_dir = JOBS_DIR / job_id
            if not is_safe_subpath(job_dir, [JOBS_DIR]) or not job_dir.is_dir():
                self.send_error_json("Geçersiz veya bulunamayan Görev ID'si", 400)
                return
            cand_mp4 = job_dir / "video.mp4"
            cand_avi = job_dir / "video.avi"
            if cand_mp4.is_file():
                input_video = cand_mp4
            elif cand_avi.is_file():
                input_video = cand_avi
            else:
                self.send_error_json(f"Göreve ait video dosyası bulunamadı: {job_id}", 404)
                return
            output_video = job_dir / f"video_{target_fps}fps.mp4"
            rel_url = f"/media/runs/studio_jobs/{job_id}/video_{target_fps}fps.mp4"
        elif film_id:
            film_dir = FILM_DIR / film_id
            if not is_safe_subpath(film_dir, [FILM_DIR]) or not film_dir.is_dir():
                self.send_error_json("Geçersiz film ID'si", 400)
                return
            cand_film = None
            durum_json = film_dir / "durum.json"
            if durum_json.is_file():
                try:
                    ddata = json.loads(durum_json.read_text(encoding="utf-8"))
                    bf = str(ddata.get("birlesik_film") or "").strip()
                    if bf:
                        bf_cand = resolve_media_path(bf, [RUNS_DIR])
                        if bf_cand and bf_cand.is_file():
                            cand_film = bf_cand
                except Exception:
                    pass
            if not cand_film:
                birlesik_cands = sorted(film_dir.glob("*_birlesik.mp4"))
                if birlesik_cands:
                    cand_film = birlesik_cands[0]
            if not cand_film and (film_dir / "film.mp4").is_file():
                cand_film = film_dir / "film.mp4"
            if not cand_film or not cand_film.is_file():
                self.send_error_json("Film montaj dosyası bulunamadı", 404)
                return
            input_video = cand_film
            output_video = cand_film.parent / f"{cand_film.stem}_{target_fps}fps.mp4"
            try:
                rel = output_video.relative_to(RUNS_DIR).as_posix()
                rel_url = f"/media/runs/{rel}"
            except ValueError:
                rel_url = f"/media/runs/film_jobs/{film_id}/{output_video.name}"
        elif raw_path:
            cand = resolve_media_path(raw_path, [RUNS_DIR, GIRDI_DIR])
            if not cand or not cand.is_file():
                self.send_error_json(f"Video dosyası bulunamadı: {raw_path}", 400)
                return

            # Prefer retimed MP4 sibling to preserve user's custom FPS duration (e.g. 12 FPS: 17.4s)
            if cand.suffix.lower() == ".avi":
                cand_mp4 = cand.with_suffix(".mp4")
                if cand_mp4.is_file():
                    cand = cand_mp4
                else:
                    job_json = cand.parent / "job.json"
                    job_fps = 24
                    if job_json.is_file():
                        try:
                            with open(job_json, "r", encoding="utf-8") as jf:
                                jdata = json.load(jf)
                                job_fps = int(jdata.get("fps", 24))
                        except Exception:
                            pass
                    ok_conv, mp4_out, _ = convert_avi_to_mp4(cand, cand_mp4, target_fps=job_fps)
                    if ok_conv and mp4_out and mp4_out.is_file():
                        cand = mp4_out

            input_video = cand
            output_video = cand.parent / f"{cand.stem}_{target_fps}fps.mp4"
            try:
                rel = output_video.relative_to(RUNS_DIR).as_posix()
                rel_url = f"/media/runs/{rel}"
            except ValueError:
                rel_url = f"/media/enhanced/{output_video.name}"
        else:
            self.send_error_json("job_id, film_id veya video_path parametrelerinden biri zorunludur", 400)
            return

        is_async = bool(body.get("async", False))

        def _build_boost_res(res_path: Path) -> dict:
            return {
                "success": True,
                "url": rel_url,
                "output_path": str(res_path.relative_to(ROOT)),
                "filename": res_path.name,
                "fps": target_fps,
                "mode": mode,
                "file_size_bytes": res_path.stat().st_size,
                "message": f"Video başarıyla {target_fps} FPS hızına akıcılaştırıldı (FFmpeg {mode.upper()}).",
            }

        if is_async:
            task_id = f"pp_{int(time.time())}_{uuid.uuid4().hex[:6]}"
            with _postprocess_lock:
                _postprocess_tasks[task_id] = {
                    "task_id": task_id,
                    "status": "running",
                    "uses_gpu": (mode == "rife"),
                    "percent": 0,
                    "frame": 0,
                    "total_frames": 0,
                    "fps": 0.0,
                    "speed": "",
                    "elapsed_sec": 0,
                    "eta_sec": None,
                    "out_sec": 0.0,
                    "duration_sec": 0.0,
                    "message": f"FFmpeg {mode.upper()} başlatılıyor...",
                    "result": None,
                    "error": None,
                }

            def _worker_boost():
                def _cb(info: dict):
                    with _postprocess_lock:
                        t = _postprocess_tasks.get(task_id)
                        if t:
                            t.update(info)
                            eta_txt = f"~{info['eta_sec']} sn" if info.get("eta_sec") is not None else "hesaplanıyor..."
                            t["message"] = f"Kare: {info['frame']}/{info['total_frames'] or '?'} • Hız: {info['fps']} fps ({info['speed'] or '-'}) • Kalan: {eta_txt}"

                ok, res_path, err = enhance_video(
                    input_path=input_video,
                    output_path=output_video,
                    scale_mode="none",
                    target_fps=target_fps,
                    sharpen=False,
                    mi_mode=mode,
                    progress_cb=_cb,
                )
                with _postprocess_lock:
                    t = _postprocess_tasks.get(task_id)
                    if t:
                        if ok and res_path:
                            t["status"] = "done"
                            t["percent"] = 100
                            t["eta_sec"] = 0
                            t["result"] = _build_boost_res(res_path)
                            t["message"] = "FPS akıcılaştırma tamamlandı."
                        else:
                            t["status"] = "error"
                            t["error"] = err or "FPS akıcılaştırma başarısız oldu"
                            t["message"] = t["error"]

            threading.Thread(target=_worker_boost, daemon=True).start()
            self.send_json({"success": True, "async": True, "task_id": task_id})
            return

        ok, res_path, err = enhance_video(
            input_path=input_video,
            output_path=output_video,
            scale_mode="none",
            target_fps=target_fps,
            sharpen=False,
            mi_mode=mode,
        )
        if not ok or not res_path:
            self.send_error_json(err or "FPS akıcılaştırma başarısız oldu", 500)
            return

        self.send_json(_build_boost_res(res_path))

    def handle_get_postprocess_status(self, query_str: str):
        q = urllib.parse.parse_qs(query_str or "")
        task_id = (q.get("task_id") or [""])[0].strip()
        if not task_id:
            self.send_error_json("task_id parametresi gereklidir", 400)
            return
        with _postprocess_lock:
            task = _postprocess_tasks.get(task_id)
            if not task:
                self.send_error_json("İşlem bulunamadı", 404)
                return
            payload = dict(task)
        self.send_json({"success": True, **payload})

    # -----------------------------------------------------------------------
    # API: Auto-Chain Film Handlers
    # -----------------------------------------------------------------------
    def handle_get_film_status(self, query_str: str):
        global _active_film_id
        target_id = None
        if query_str:
            q = urllib.parse.parse_qs(query_str)
            if "film_id" in q:
                target_id = q["film_id"][0].strip()

        if not target_id:
            target_id = _active_film_id

        if not target_id:
            try:
                film_folders = sorted(
                    [f for f in FILM_JOBS_DIR.iterdir() if f.is_dir() and f.name.startswith("film_")],
                    key=lambda x: x.stat().st_mtime,
                    reverse=True
                )
                if film_folders:
                    target_id = film_folders[0].name
            except Exception:
                pass

        if not target_id:
            self.send_json({"success": False, "film": None, "message": "Aktif veya kayıtlı film bulunamadı"})
            return

        film_dir = FILM_JOBS_DIR / target_id
        durum_file = film_dir / "film_durum.json"
        if not durum_file.is_file():
            self.send_error_json(f"Film durumu bulunamadı: {target_id}", 404)
            return

        try:
            durum = json.loads(durum_file.read_text(encoding="utf-8"))
        except Exception as e:
            self.send_error_json(f"Film durum dosyası okunamadı: {e}", 500)
            return

        birlesik_film = durum.get("birlesik_film")
        if birlesik_film:
            video_cand = ROOT / birlesik_film
            if video_cand.is_file():
                durum["video_url"] = f"/media/{birlesik_film.replace(os.sep, '/')}"

        is_active = bool(_active_film_id == target_id and _active_film_thread is not None and _active_film_thread.is_alive())
        if not is_active and durum.get("durum") in ("calisiyor", "birlestiriliyor", "onay_bekliyor"):
            durum["durum"] = "durduruldu"
            durum["hata"] = "Sunucu yeniden başlatıldığı için işlem kesildi."
            durum["hata_turu"] = "SUNUCU_RESTART"
            durum["hata_aciklama"] = "Sunucu yeniden başlatıldığında devam eden arka plan görevi sonlandı."
            durum["hata_cozum"] = "'Filmi Başlat' butonuna tıklayarak işlemi kaldığı yerden devam ettirebilirsiniz."
            try:
                durum_file.write_text(json.dumps(durum, indent=2, ensure_ascii=False), encoding="utf-8")
            except Exception:
                pass

        self.send_json({
            "success": True,
            "film": durum,
            "is_active": is_active
        })

    def handle_get_film_list(self):
        films = []
        try:
            if FILM_JOBS_DIR.exists():
                for f in sorted(FILM_JOBS_DIR.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
                    if not f.is_dir() or not f.name.startswith("film_"):
                        continue
                    durum_file = f / "film_durum.json"
                    if durum_file.is_file():
                        try:
                            d = json.loads(durum_file.read_text(encoding="utf-8"))
                            films.append(d)
                        except Exception:
                            pass
        except Exception:
            pass

        self.send_json({"success": True, "films": films[:20]})

    def handle_post_film_start(self):
        global _active_film_id, _active_film_thread
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0 or length > 500000:
            self.send_error_json("Geçersiz istek boyutu", 400)
            return

        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception as e:
            self.send_error_json(f"JSON çözümlenemedi: {e}", 400)
            return

        raw_scenes = body.get("scenes")
        if not isinstance(raw_scenes, list) or len(raw_scenes) < 1:
            self.send_error_json("En az 1 sahne belirtilmelidir", 400)
            return
        if len(raw_scenes) > 20:
            self.send_error_json("En fazla 20 sahne eklenebilir", 400)
            return

        if get_active_job() or (_active_film_thread and _active_film_thread.is_alive()):
            self.send_error_json("GPU meşgul: Aktif bir üretim görevi zaten çalışıyor", 409)
            return

        title = str(body.get("title") or "Otomatik Film").strip()
        single_process = bool(body.get("single_process", True))
        approval_mode = bool(body.get("approval_mode", False))
        width = int(body.get("width", 640))
        height = int(body.get("height", 384))
        seed = int(body.get("seed", 42))
        fps = int(body.get("fps", 24))

        scenes_formatted = []
        for idx, sc in enumerate(raw_scenes, start=1):
            prompt = str(sc.get("prompt") or sc.get("istem") or "").strip()
            if not prompt:
                self.send_error_json(f"Sahne {idx} için istem metni boş olamaz", 400)
                return
            baglanti = str(sc.get("baglanti") or ("metin" if idx == 1 else "zincir")).lower()
            default_kare = 209 if (idx == 1 or baglanti in ("kesme", "erime")) else 192
            kare = int(sc.get("frames") or sc.get("kare") or default_kare)
            scenes_formatted.append({
                "sahne": idx,
                "ad": str(sc.get("name") or sc.get("ad") or f"Sahne {idx}"),
                "istem": prompt,
                "kare": kare,
                "baglanti": baglanti
            })

        senaryo = {
            "baslik": title,
            "tek_asama": single_process,
            "onayli_mod": approval_mode,
            "genislik": width,
            "yukseklik": height,
            "tohum": seed,
            "fps": fps,
            "sahneler": scenes_formatted
        }

        if otomatik_film:
            hatalar = otomatik_film.senaryo_dogrula(senaryo)
            if hatalar:
                self.send_error_json("Senaryo doğrulama hatası: " + "; ".join(hatalar), 400)
                return

        film_id = time.strftime("film_%Y%m%d_%H%M%S_") + uuid.uuid4().hex[:6]
        film_dir = FILM_JOBS_DIR / film_id
        film_dir.mkdir(parents=True, exist_ok=True)

        def _worker():
            global _active_film_id
            _active_film_id = film_id
            try:
                clean_system_memory()
                if otomatik_film:
                    otomatik_film.calistir_senaryo(
                        senaryo,
                        tek_asama=single_process,
                        film_dir=film_dir,
                        onayli_mod=approval_mode
                    )
            finally:
                _active_film_id = None
                clean_system_memory()

        _active_film_thread = threading.Thread(target=_worker, daemon=True)
        _active_film_thread.start()

        self.send_json({
            "success": True,
            "film_id": film_id,
            "message": f"'{title}' otomatik film üretimi başlatıldı",
            "total_scenes": len(scenes_formatted),
            "approval_mode": approval_mode
        })

    def handle_post_film_action(self):
        global _active_film_id
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0 or length > 500000:
            self.send_error_json("Geçersiz istek boyutu", 400)
            return

        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception as e:
            self.send_error_json(f"JSON çözümlenemedi: {e}", 400)
            return

        film_id = str(body.get("film_id") or "").strip()
        action = str(body.get("action") or "").strip().lower()
        prompt = str(body.get("prompt") or "").strip()

        if not film_id:
            film_id = _active_film_id or ""

        if not film_id:
            self.send_error_json("film_id parametresi zorunludur", 400)
            return

        film_dir = FILM_JOBS_DIR / film_id
        if not is_safe_subpath(film_dir, [FILM_JOBS_DIR]) or not film_dir.is_dir():
            self.send_error_json("Geçersiz veya bulunamayan film dizini", 404)
            return

        durum_file = film_dir / "film_durum.json"
        if not durum_file.is_file():
            self.send_error_json("Film durum dosyası bulunamadı", 404)
            return

        if action == "approve":
            sig_file = film_dir / "onay.signal"
            sig_file.write_text("APPROVE", encoding="ascii")
            self.send_json({
                "success": True,
                "message": "Sahne onaylandı; sonraki aşamaya geçiliyor"
            })
            return

        elif action == "retry":
            if prompt:
                try:
                    (film_dir / "guncel_istem.txt").write_text(prompt, encoding="utf-8")
                except Exception:
                    pass
            sig_file = film_dir / "retry.signal"
            sig_file.write_text("RETRY", encoding="ascii")
            self.send_json({
                "success": True,
                "message": "Sahne yeniden üretime alındı; önceki video siliniyor"
            })
            return

        elif action == "stitch":
            sig_file = film_dir / "birlestir.signal"
            sig_file.write_text("STITCH", encoding="ascii")
            self.send_json({
                "success": True,
                "message": "Mevcut onaylanmış sahnelerle montaj başlatılıyor"
            })
            return

        else:
            self.send_error_json(f"Geçersiz aksiyon '{action}'. 'approve', 'retry' veya 'stitch' olmalıdır", 400)
            return

    def handle_post_film_cancel(self):
        global _active_film_id
        try:
            DUR_FILE.write_text("DUR", encoding="ascii")
            if _active_film_id:
                film_dur = FILM_JOBS_DIR / _active_film_id / "DUR"
                film_dur.write_text("DUR", encoding="ascii")
        except Exception as e:
            self.send_error_json(f"DUR dosyası yazılamadı: {e}", 500)
            return

        self.send_json({"success": True, "message": "Film durdurma sinyali iletildi"})

    # -----------------------------------------------------------------------
    # API: Qwen 2.5 7B Prompt Enhance & Auto-Film AI Script Writer
    # -----------------------------------------------------------------------
    def handle_post_prompt_enhance(self):
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0 or length > 500000:
            self.send_error_json("Geçersiz istek boyutu", 400)
            return
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception as e:
            self.send_error_json(f"JSON çözümlenemedi: {e}", 400)
            return

        prompt = str(body.get("prompt") or "").strip()
        if not prompt:
            self.send_error_json("İstem metni boş olamaz", 400)
            return
        if len(prompt) > 20000:
            self.send_error_json("İstem metni 20.000 karakteri aşamaz", 400)
            return

        mode = str(body.get("mode") or "cinematic").strip()
        frame_ref = str(body.get("frame_ref") or "none").strip()
        visual_style = str(body.get("visual_style") or "auto").strip()
        model_variant = str(body.get("model_variant") or "censored").strip()
        if mode not in ALLOWED_PROMPT_MODES:
            self.send_error_json(f"Geçersiz mod: {mode}", 400)
            return
        if frame_ref not in ALLOWED_FRAME_REFS:
            self.send_error_json(f"Geçersiz kare referansı: {frame_ref}", 400)
            return
        if visual_style not in ALLOWED_VISUAL_STYLES:
            self.send_error_json(f"Geçersiz görsel stil: {visual_style}", 400)
            return
        if model_variant not in ALLOWED_MODEL_VARIANTS:
            self.send_error_json(f"Geçersiz model türü: {model_variant}", 400)
            return

        if _is_gpu_busy_for_llm():
            self.send_error_json("GPU meşgul: Video üretimi sırasında LLM çalıştırılamaz", 409)
            return

        res = enhance_prompt_with_qwen(
            prompt=prompt,
            mode=mode,
            frames=int(body.get("frames") or 209),
            frame_ref=frame_ref,
            visual_style=visual_style,
            include_audio=bool(body.get("include_audio", True)),
            model_variant=model_variant,
            character_context=str(body.get("character_context") or ""),
        )
        if not res.get("success"):
            code = 409 if res.get("error_code") == "VRAM_BUSY" else 500
            self.send_error_json(res.get("error") or "İstem zenginleştirilemedi", code)
            return
        self.send_json(res)

    def handle_post_film_generate_script(self):
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0 or length > 500000:
            self.send_error_json("Geçersiz istek boyutu", 400)
            return
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception as e:
            self.send_error_json(f"JSON çözümlenemedi: {e}", 400)
            return

        story = str(body.get("story") or "").strip()
        if not story:
            self.send_error_json("Hikâye metni boş olamaz", 400)
            return
        if len(story) > 10000:
            self.send_error_json("Hikâye metni 10.000 karakteri aşamaz", 400)
            return

        scene_count = int(body.get("scene_count") or 3)
        if scene_count < 2 or scene_count > 8:
            self.send_error_json("Sahne sayısı 2-8 arasında olmalıdır", 400)
            return

        conn_mode = str(body.get("connection_mode") or "zincir").strip()
        if conn_mode not in ("zincir", "kesme", "karma"):
            self.send_error_json(f"Geçersiz bağlantı modu: {conn_mode}", 400)
            return

        variant = str(body.get("model_variant") or "censored").strip()
        if variant not in ALLOWED_MODEL_VARIANTS:
            self.send_error_json(f"Geçersiz model türü: {variant}", 400)
            return

        vstyle = str(body.get("visual_style") or "auto").strip()
        if vstyle not in ALLOWED_VISUAL_STYLES:
            self.send_error_json(f"Geçersiz görsel stil: {vstyle}", 400)
            return

        if _is_gpu_busy_for_llm():
            self.send_error_json("GPU meşgul: Video üretimi sırasında senaryo yazılamaz", 409)
            return

        include_audio = bool(body.get("include_audio", True))
        sys_p = (
            f"You are an expert MiniMax H3 film director. Break the story into exactly {scene_count} sequential scenes.\n"
            f"Output strictly in blocks:\nTITLE: <title>\nCHARACTER: <consistent character look in English>\n"
            f"---SCENE 1---\nNAME: <short name>\nLINK: <metin|zincir|kesme>\nFRAMES: <209|192>\nSUMMARY_TR: <1 Turkish sentence>\nPROMPT: <English MiniMax H3 prompt>\n"
            f"Connection mode: {conn_mode}. Visual style: {vstyle}. Include audio: {include_audio}."
        )
        res = _run_qwen_cli(sys_p, story, model_variant=variant, max_tokens=1536)
        if not res.get("success"):
            self.send_error_json(res.get("error") or "Senaryo üretilemedi", 500)
            return

        parsed = parse_qwen_film_script(res["text"], scene_count=scene_count, connection_mode=conn_mode)
        self.send_json({
            "success": True,
            "title": parsed["title"],
            "character_note": parsed["character_note"],
            "scenes": parsed["scenes"],
            "model_variant": variant,
        })

    # -----------------------------------------------------------------------
    # Media Serving (/media/<path>) with HTTP Range (RFC 7233)
    # -----------------------------------------------------------------------
    def handle_serve_media(self, raw_path: str):
        decoded = urllib.parse.unquote(raw_path)

        # Normalize prefix: allow both /media/runs/... and /media/girdi/...
        # Also map /media/studio_jobs/... to /media/runs/studio_jobs/...
        if decoded.startswith("studio_jobs/"):
            target_path = RUNS_DIR / decoded
        elif decoded.startswith("runs/"):
            target_path = RUNS_DIR / decoded[len("runs/") :]
        elif decoded.startswith("girdi/"):
            target_path = GIRDI_DIR / decoded[len("girdi/") :]
        else:
            # Default check in runs then girdi
            cand_runs = RUNS_DIR / decoded
            cand_girdi = GIRDI_DIR / decoded
            target_path = cand_runs if cand_runs.exists() else cand_girdi

        # Strict security validation
        if not is_safe_subpath(target_path, [RUNS_DIR, GIRDI_DIR]):
            self.send_error_json("Erişim reddedildi (Güvenlik ihlali)", 403)
            return

        if not target_path.exists() or not target_path.is_file():
            self.send_error_json("Medya dosyası bulunamadı", 404)
            return

        try:
            stat = target_path.stat()
            file_size = stat.st_size
        except OSError:
            self.send_error_json("Dosya bilgisi okunamadı", 500)
            return

        # Determine Content-Type
        mime, _ = mimetypes.guess_type(str(target_path))
        if target_path.suffix.lower() == ".avi":
            mime = "video/x-msvideo"
        elif not mime:
            mime = "application/octet-stream"

        range_header = self.headers.get("Range")
        if range_header and range_header.startswith("bytes="):
            # Parse Range: bytes=start-end
            try:
                range_spec = range_header[len("bytes=") :].strip()
                if "-" in range_spec:
                    start_str, end_str = range_spec.split("-", 1)
                    start = int(start_str) if start_str else 0
                    end = int(end_str) if end_str else file_size - 1
                else:
                    start = int(range_spec)
                    end = file_size - 1

                if start >= file_size or end >= file_size or start > end:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{file_size}")
                    self.end_headers()
                    return

                length = end - start + 1
                self.send_response(206)
                self.send_header("Content-Type", mime)
                self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
                self.send_header("Content-Length", str(length))
                self.send_header("Accept-Ranges", "bytes")
                self.send_security_headers()
                self.end_headers()

                with open(target_path, "rb") as f:
                    f.seek(start)
                    remaining = length
                    while remaining > 0:
                        chunk = f.read(min(remaining, 64 * 1024))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        remaining -= len(chunk)
                return
            except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, OSError):
                return
            except Exception:
                return

        # Full file streaming (200 OK)
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(file_size))
        self.send_header("Accept-Ranges", "bytes")
        self.send_security_headers()
        self.end_headers()

        try:
            with open(target_path, "rb") as f:
                while True:
                    chunk = f.read(64 * 1024)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, OSError):
            pass

    # -----------------------------------------------------------------------
    # Static Assets Serving (studio/*)
    # -----------------------------------------------------------------------
    def handle_serve_static(self, raw_path: str):
        rel = raw_path.lstrip("/")
        if not rel or rel == "index.html":
            target = STUDIO_DIR / "index.html"
        else:
            target = STUDIO_DIR / rel

        if not is_safe_subpath(target, [STUDIO_DIR]):
            self.send_error_json("Geçersiz dosya konumu", 403)
            return

        if not target.exists() or not target.is_file():
            self.send_error_json("Dosya bulunamadı", 404)
            return

        mime, _ = mimetypes.guess_type(str(target))
        if target.suffix.lower() in (".html", ".htm"):
            mime = "text/html; charset=utf-8"
        elif target.suffix.lower() == ".css":
            mime = "text/css; charset=utf-8"
        elif target.suffix.lower() == ".js":
            mime = "application/javascript; charset=utf-8"
        elif target.suffix.lower() == ".json":
            mime = "application/json; charset=utf-8"
        elif not mime:
            mime = "application/octet-stream"

        try:
            data = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            if target.suffix.lower() in (".html", ".htm", ".css", ".js", ".json"):
                self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
                self.send_header("Pragma", "no-cache")
                self.send_header("Expires", "0")
            self.send_security_headers()
            self.end_headers()
            self.wfile.write(data)
        except Exception as e:
            self.send_error_json(f"Dosya okuma hatası: {e}", 500)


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
