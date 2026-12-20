"""Process and path helpers: PID checks, safe paths, media path resolution, Qwen CLI prompt helper
and the Auto Film launcher.

Split out of studio/server.py. Shared state, constants and every server-level function are
reached through ``srv`` (studio.server, or __main__ when server.py runs directly); server.py
binds it at import time, so patches such as mock.patch.object(srv, "JOBS_DIR") reach this code.
"""

import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import subprocess
import threading
import time
import urllib.parse
import uuid

from studio import llm_bridge

srv = None  # bound by studio/server.py at import time


def proc_info(pid):
    """Returns (is_alive, start_time_filetime) or None."""
    if not pid:
        return None
    if srv._is_windows and srv._k:
        try:
            h = srv._k.OpenProcess(0x1000 | 0x100000, False, int(pid))
        except (TypeError, ValueError, OverflowError):
            return None
        if not h:
            return None
        try:
            t = [wintypes.FILETIME() for _ in range(4)]
            if not srv._k.GetProcessTimes(h, *[ctypes.byref(x) for x in t]):
                return None
            alive = srv._k.WaitForSingleObject(h, 0) == 0x102
            ctime = (t[0].dwHighDateTime << 32) | t[0].dwLowDateTime
            return alive, ctime
        finally:
            srv._k.CloseHandle(h)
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
    info = srv.proc_info(pid)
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
        cand = srv.RUNS_DIR / s[len("/media/runs/") :]
    elif s.startswith("/media/girdi/"):
        cand = srv.GIRDI_DIR / s[len("/media/girdi/") :]
    elif s.startswith("/media/montaj/"):
        cand = srv.MONTAJ_DIR / s[len("/media/montaj/") :]
    elif s.startswith("/media/enhanced/"):
        cand = srv.ENHANCE_DIR / s[len("/media/enhanced/") :]
    elif s.startswith("/media/studio_jobs/"):
        cand = srv.RUNS_DIR / s[len("/media/") :]
    elif s.startswith("/media/"):
        sub = s[len("/media/") :]
        cand_runs = srv.RUNS_DIR / sub
        cand_girdi = srv.GIRDI_DIR / sub
        cand = cand_runs if cand_runs.exists() or not cand_girdi.exists() else cand_girdi
    elif s.startswith("runs/") or s.startswith("girdi/"):
        cand = srv.ROOT / s
    else:
        cand = Path(s)
        if not cand.is_absolute():
            cand = srv.ROOT / cand

    roots = allowed_roots if allowed_roots is not None else [srv.RUNS_DIR, srv.GIRDI_DIR]
    if not srv.is_safe_subpath(cand, roots):
        return None
    return cand


    try:
        os.unlink(tmp_file)
    except OSError:
        pass


def _is_gpu_busy_for_llm() -> bool:
    """Returns True if a GPU job or active film render is running (allows onay_bekliyor pause)."""
    if srv.get_active_job():
        return True
    if srv._active_film_thread and srv._active_film_thread.is_alive():
        if srv._active_film_id:
            durum_f = srv.FILM_JOBS_DIR / srv._active_film_id / "film_durum.json"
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
        is_gpu_busy_fn=srv._is_gpu_busy_for_llm,
        qwen_runner=srv._run_qwen_cli,
    )


def _film_dur_temizle(film_dir: Path | None = None) -> None:
    """Removes the film-cancel stop signal (ROOT/DUR written by /api/film/cancel) after a film thread ends.

    Only a ROOT/DUR whose content is exactly 'DUR' (the film cancel signature) is removed here, so a
    manually created DUR or an in-progress '/api/cancel' signal ('studio_cancel') is left untouched.
    """
    try:
        if srv.DUR_FILE.exists() and srv.DUR_FILE.read_text(encoding="ascii", errors="ignore").strip() == "DUR":
            srv.DUR_FILE.unlink(missing_ok=True)
    except OSError:
        pass
    if film_dir is not None:
        try:
            (film_dir / "DUR").unlink(missing_ok=True)
        except OSError:
            pass


def _film_eski_dur_temizle() -> bool:
    """Before a NEW film starts: clears a stale ROOT/DUR left from an earlier cancel when no GPU job runs.

    Returns True if a stale DUR was removed.
    """
    if not srv.DUR_FILE.exists():
        return False
    if srv.get_active_job() or (srv._active_film_thread and srv._active_film_thread.is_alive()):
        return False
    try:
        srv.DUR_FILE.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def _launch_film_job(senaryo: dict) -> str:
    """Starts an automatic multi-scene film job in background and returns film_id."""
    srv._film_eski_dur_temizle()
    film_id = time.strftime("film_%Y%m%d_%H%M%S_") + uuid.uuid4().hex[:6]
    film_dir = srv.FILM_JOBS_DIR / film_id
    film_dir.mkdir(parents=True, exist_ok=True)

    def _worker():
        srv._active_film_id = film_id
        try:
            srv.clean_system_memory()
            if srv.otomatik_film:
                ok, _out_path, err = srv.otomatik_film.calistir_senaryo(
                    senaryo,
                    tek_asama=bool(senaryo.get("tek_asama", True)),
                    film_dir=film_dir,
                    onayli_mod=bool(senaryo.get("onayli_mod", False)),
                )
                if not ok and err:
                    durum_path = film_dir / "film_durum.json"
                    if not durum_path.exists():
                        durum_path.write_text(
                            json.dumps({"film_id": film_id, "durum": "hata", "hata": err}, ensure_ascii=False),
                            encoding="utf-8",
                        )
        except Exception as e:
            try:
                (film_dir / "film_durum.json").write_text(
                    json.dumps({"film_id": film_id, "durum": "hata", "hata": str(e)}, ensure_ascii=False),
                    encoding="utf-8",
                )
            except Exception:
                pass
        finally:
            srv._film_dur_temizle(film_dir)
            if srv._active_film_id == film_id:
                srv._active_film_id = None

    srv._active_film_thread = threading.Thread(target=_worker, daemon=True)
    srv._active_film_thread.start()
    return film_id


def _is_gpu_postprocess_busy() -> bool:
    """Prevents two simultaneous GPU RIFE or Real-ESRGAN jobs from exhausting VRAM."""
    with srv._postprocess_lock:
        return any(
            t.get("status") == "running" and t.get("uses_gpu")
            for t in srv._postprocess_tasks.values()
        )
