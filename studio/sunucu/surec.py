"""Process and path helpers: PID checks, safe paths, media path resolution, Qwen CLI prompt helper
and the Auto Film launcher.

Split out of studio/server.py. Shared state, constants and every server-level function are
reached through ``srv`` (studio.server, or __main__ when server.py runs directly); server.py
binds it at import time, so patches such as mock.patch.object(srv, "JOBS_DIR") reach this code.
"""

import contextlib
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import re
import subprocess
import threading
import time
import urllib.parse
import uuid

from studio import llm_bridge
from studio.sunucu.mesgul import (  # noqa: F401  (reached as srv.surec.mesgul_*)
    MESGUL_ONEKI, MesgulHatasi, mesgul_al, mesgul_bilgisi, mesgul_birak, mesgul_mesaji, mesgul_ne,
    mesgul_tutuyor_mu, mesgulken_calistir,
)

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
        except OSError:
            return False, 0
        try:  # a finished child nobody waited for still answers the signal
            durum = Path(f"/proc/{int(pid)}/stat").read_text(errors="replace").rpartition(")")[2].split()[0]
        except (OSError, IndexError):
            durum = ""
        return durum != "Z", 0


def is_process_alive(job_meta: dict) -> bool:
    """Verifies that the process with the stored PID and start time is still active."""
    pid = job_meta.get("pid")
    if not pid:
        return False
    info = srv.proc_info(pid)
    if not info or not info[0]:
        return False
    expected_ctime = job_meta.get("ctime")
    if expected_ctime and info[1]:
        return info[1] == expected_ctime
    # No start time to compare: a finished job is not alive, whichever program has its PID now
    jid = str(job_meta.get("id") or "")
    return not (srv.JID_PATTERN.match(jid) and any((k / jid / "exit.txt").exists() for k in (srv.JOBS_DIR, srv.MCP_JOBS_DIR)))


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


def _is_gpu_busy_for_llm() -> bool:
    """Returns True while something renders. A film that waits for approval (onay_bekliyor) leaves the card free."""
    if srv.get_active_job():
        return True
    bilgi = mesgul_bilgisi()
    if bilgi is None or bilgi["tur"] == "istem":
        return False
    if bilgi["tur"] == "film" and bilgi["kimlik"]:
        durum = srv.otomatik_film.so.json_oku(srv.FILM_JOBS_DIR / bilgi["kimlik"] / "film_durum.json") or {}
        return durum.get("durum") != "onay_bekliyor"
    return True


_metin_isleri: list[int] = []        # one entry per llama-cli that runs now


def metin_yaziliyor() -> bool:
    """llama-cli holds its model in the card's memory (-ngl 99): a render that starts now can run out of memory."""
    return bool(_metin_isleri)


def _run_qwen_cli(system_prompt: str, user_prompt: str, model_variant: str = "censored", max_tokens: int = 512, temperature: float = 0.6):
    _metin_isleri.append(1)
    try:
        return llm_bridge.run_qwen_cli(
            system_prompt,
            user_prompt,
            model_variant=model_variant,
            max_tokens=max_tokens,
            temperature=temperature,
            subprocess_run=subprocess.run,
        )
    finally:
        _metin_isleri.pop()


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


DUR_VAR = "Önceki durdurma isteği duruyor. VideoTurko klasöründeki DUR dosyasını silip yeniden deneyin."


def dur_engeli() -> bool:
    """Asked while the card is free, before a job starts: True when a stop file would end that job at once.

    A signal that Studio itself left is removed first: it closed while something was stopping, or it stopped a
    run it had not started. A DUR file the user made stays until the user removes it.
    """
    srv._film_dur_temizle()
    try:
        if not srv.DUR_FILE.exists():
            return False
        # /api/cancel takes its own signal back within seconds.
        if (srv.DUR_FILE.read_text(encoding="ascii", errors="ignore").strip() == "studio_cancel"
                and time.time() - srv.DUR_FILE.stat().st_mtime > 60):
            srv.DUR_FILE.unlink(missing_ok=True)
    except OSError:
        pass
    return srv.DUR_FILE.exists()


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


FILM_MESGUL = "Bu film üzerinde bir iş sürüyor. Bitmesini bekleyin."
_hafif_isler: set[str] = set()
_hafif_kilit = threading.Lock()


def film_etkin_mi(film_id: str) -> bool:
    """True while a job works on this film: rendering (holds the card) or joining (does not)."""
    if mesgul_tutuyor_mu(film_id) or film_id in _hafif_isler:
        return True
    is_parcacigi = srv._active_film_thread
    return srv._active_film_id == film_id and is_parcacigi is not None and is_parcacigi.is_alive()


def film_birlestirme_bilgisi() -> dict | None:
    """A film being joined right now, in the shape of mesgul_bilgisi(). It does not hold the card."""
    suren = tuple(_hafif_isler)
    return {"tur": "birlestirme", "ad": "", "kimlik": suren[0]} if suren else None


def film_isi_baslat(film_id: str, ad: str, hazirla) -> None:
    """Starts a background job that renders scenes of a film (new film, resume or retake).

    hazirla() runs in the calling thread once the card is reserved: it writes the first status, so a status
    request right after the answer already sees the new job. It returns the function for the background.
    The card stays reserved until that function ends, scene breaks included.
    Raises MesgulHatasi when other work holds the card or the film.
    """
    film_dir = srv.FILM_JOBS_DIR / film_id
    if not mesgul_al("film", ad, film_id, devredilir=False):
        raise MesgulHatasi(mesgul_mesaji())
    try:
        with _hafif_kilit:
            if film_id in _hafif_isler:
                raise MesgulHatasi(FILM_MESGUL)
        srv._film_eski_dur_temizle()
        try:
            (film_dir / "DUR").unlink(missing_ok=True)
        except OSError:
            pass
        srv._active_film_id = film_id
        islev = hazirla()

        def _worker():
            srv._active_film_id = film_id
            try:
                srv.clean_system_memory()
                islev()
            finally:
                if srv._active_film_id == film_id:
                    srv._active_film_id = None
                srv._film_dur_temizle(film_dir)  # after the line above: see handle_post_film_cancel
                srv.clean_system_memory()

        srv._active_film_thread = mesgulken_calistir("film", ad, film_id, _worker)
    except BaseException:
        srv._active_film_id = None
        mesgul_birak(film_id)
        raise


def film_hafif_is_baslat(film_id: str, hazirla) -> None:
    """film_isi_baslat for work that leaves the graphics card alone (joining clips): only the film is busy."""
    with _hafif_kilit:
        if film_etkin_mi(film_id):
            raise MesgulHatasi(FILM_MESGUL)
        _hafif_isler.add(film_id)
    try:
        islev = hazirla()

        def _worker():
            try:
                islev()
            finally:
                _hafif_isler.discard(film_id)

        threading.Thread(target=_worker, daemon=True).start()
    except BaseException:
        _hafif_isler.discard(film_id)
        raise


def _launch_film_job(senaryo: dict, film_id: str | None = None) -> str:
    """Starts an automatic multi-scene film job in background and returns film_id.
    When film_id is provided (resume), the existing film folder is reused so completed
    sahne_*/video.avi clips on disk are preserved and skipped.
    Raises MesgulHatasi when other work holds the card."""
    if film_id:
        clean_id = str(film_id).strip()
        if not re.match(r"^film_[A-Za-z0-9_-]{1,80}$", clean_id):
            raise ValueError("Geçersiz film_id")
        film_dir = srv.FILM_JOBS_DIR / clean_id
        if not srv.is_safe_subpath(film_dir, [srv.FILM_JOBS_DIR]):
            raise ValueError("Güvensiz film_id yolu")
        film_id = clean_id
    else:
        film_id = time.strftime("film_%Y%m%d_%H%M%S_") + uuid.uuid4().hex[:6]
        film_dir = srv.FILM_JOBS_DIR / film_id

    def _uret():
        try:
            if srv.otomatik_film:
                ok, _out_path, err = srv.otomatik_film.calistir_senaryo(
                    senaryo,
                    tek_asama=bool(senaryo.get("tek_asama", True)),
                    film_dir=film_dir,
                    onayli_mod=bool(senaryo.get("onayli_mod", False)),
                )
                if not ok and err:
                    _film_hatasi_yaz(film_dir, err, yalniz_suruyorsa=True)
        except Exception as e:
            print(f"[Film] {film_id}: {type(e).__name__}: {e}")
            neden, cozum = srv.otomatik_film.film_kosu.hata_nedeni(e, "filmi kaldığı yerden devam ettirin")
            _film_hatasi_yaz(film_dir, f"Film tamamlanamadı. {neden}", cozum)

    def _hazirla():
        film_dir.mkdir(parents=True, exist_ok=True)
        for stale_name in ("DUR", "onay.signal", "retry.signal", "birlestir.signal", "guncel_istem.txt", "guncel_tohum.txt"):
            try:
                (film_dir / stale_name).unlink(missing_ok=True)
            except OSError:
                pass
        _ilk_durumu_yaz(film_dir, senaryo)
        return _uret

    film_isi_baslat(film_id, str(senaryo.get("baslik") or ""), _hazirla)
    return film_id


def _ilk_durumu_yaz(film_dir: Path, senaryo: dict) -> None:
    """Without it the first status request would find no file (new film) or the old end state (resumed film)."""
    of = srv.otomatik_film
    if not of:
        return
    of.film_islemleri.kurtar(film_dir, kok=of.KOK)
    durum = of.so.json_oku(film_dir / "film_durum.json") or {}
    durum.update({
        "film_id": film_dir.name, "baslik": senaryo.get("baslik", ""), "toplam_sahne": len(senaryo.get("sahneler") or []),
        "durum": "calisiyor", "asama": "baslatiliyor", "aktif_sahne": 0, "onayli_mod": bool(senaryo.get("onayli_mod")),
        "hata": None, "hata_turu": None, "hata_aciklama": None, "hata_cozum": None, "uyari": None,
        "bekleyen_sahne": None, "bekleyen_video": None, "bekleyen_video_url": None, "yeniden_cekim": None, "son_islem": None,
        "sahne_basladi": None, "cekim_klasoru": None,
    })
    if not (film_dir / "senaryo.json").is_file():
        of.so.json_yaz(film_dir / "senaryo.json", senaryo)
    of.film_kosu.durum_guncelle(film_dir / "film_durum.json", durum)


def _film_hatasi_yaz(film_dir: Path, hata: str, cozum: str | None = None, yalniz_suruyorsa: bool = False) -> None:
    """Marks the film as failed; everything else in film_durum.json (joined film, clips) stays.

    yalniz_suruyorsa: the engine normally writes its own diagnosis; only fill in when it left "calisiyor" behind.
    """
    of = srv.otomatik_film
    durum = of.so.json_oku(film_dir / "film_durum.json") or {}
    if yalniz_suruyorsa and durum.get("durum") not in (None, "calisiyor"):
        return
    durum.update({"film_id": film_dir.name, "durum": "hata", "hata": hata, "hata_aciklama": hata, "hata_cozum": cozum,
                  "hata_turu": "GENEL_HATA"})
    of.film_kosu.durum_guncelle(film_dir / "film_durum.json", durum)


def sonislem_baslat(task_id: str, islev) -> None:
    """Runs a video enhancement or voice task in the background.

    An unexpected error ends the task as "error". It used to stay "running" for ever, and a task that uses the
    graphics card then kept every other job waiting until Studio was restarted.
    """
    def _calis():
        hata = "İşlem yarıda kaldı. Yeniden deneyin."
        try:
            islev()
        except Exception as e:
            print(f"[Son işlem] {task_id}: {type(e).__name__}: {e}")
            if srv.otomatik_film:
                hata = " ".join(("İşlem yarıda kaldı.", *srv.otomatik_film.film_kosu.hata_nedeni(e)))
        finally:
            with srv._postprocess_lock:
                t = srv._postprocess_tasks.get(task_id)
                if t and t.get("status") == "running":
                    t.update({"status": "error", "error": hata, "message": hata})

    threading.Thread(target=_calis, daemon=True).start()


@contextlib.contextmanager
def sonislem_kartta(uses_gpu: bool):
    """A request that waits for its result (async: false) holds the card just like a background task."""
    kimlik = f"pp_{uuid.uuid4().hex[:12]}"
    with srv._postprocess_lock:
        srv._postprocess_tasks[kimlik] = {"task_id": kimlik, "status": "running", "uses_gpu": bool(uses_gpu)}
    try:
        yield
    finally:
        with srv._postprocess_lock:
            srv._postprocess_tasks.pop(kimlik, None)


def _is_gpu_postprocess_busy() -> bool:
    """Prevents two simultaneous GPU RIFE or Real-ESRGAN jobs from exhausting VRAM."""
    with srv._postprocess_lock:
        return any(
            t.get("status") == "running" and t.get("uses_gpu")
            for t in srv._postprocess_tasks.values()
        )
