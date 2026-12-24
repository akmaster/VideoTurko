"""Generation queue: persistence in runs/queue.json, the background worker, and the restart that waits for it.

Split out of studio/server.py. Shared state, constants and every server-level function are
reached through ``srv`` (studio.server, or __main__ when server.py runs directly); server.py
binds it at import time, so patches such as mock.patch.object(srv, "JOBS_DIR") reach this code.
"""

import json
import os
import shutil
import subprocess
import sys
import threading
import time

srv = None  # bound by studio/server.py at import time

# Set while a shutdown or restart waits for the running work: the queue starts nothing new.
_kapaniyor = threading.Event()


def load_queue_from_disk():
    """Loads persisted generation queue from runs/queue.json.

    A render outlives the server that started it, so a "running" item keeps its state here and the worker
    reads the outcome from its job folder. Only an item that never got a job is over.
    """
    if not srv.QUEUE_FILE.exists():
        return
    try:
        data = json.loads(_kuyrugu_oku())
        if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
            _okunamayani_sakla()
        data = [item for item in data if isinstance(item, dict)] if isinstance(data, list) else []
        with srv._queue_lock:
            for item in data:
                if item.get("status") == "running" and not item.get("job_id"):
                    item["status"] = "failed"
                    item["error"] = "Studio kapandığı için başlamadı. Kuyruğa yeniden ekleyin."
            srv._job_queue = data
    except Exception as e:
        print(f"Kuyruk yüklenirken hata: {e}")
        _okunamayani_sakla()


def _okunamayani_sakla():
    """The next save replaces queue.json. A damaged file can still hold the user's prompts, so a copy of it stays."""
    hedef = srv.QUEUE_FILE.with_name(time.strftime("queue_okunamadi_%Y%m%d_%H%M%S.json"))
    try:
        shutil.copy2(srv.QUEUE_FILE, hedef)
        print(f"Kuyruk dosyası okunamadı, kopyası saklandı: {hedef.name}")
    except OSError as e:
        print(f"Okunamayan kuyruk dosyası saklanamadı: {e}")


def _kuyrugu_oku() -> str:
    """After a restart the old server may still be writing the file. Giving up would save an empty queue over it."""
    for bekle in (0.1, 0.3, 1.0):
        try:
            return srv.QUEUE_FILE.read_text(encoding="utf-8-sig")
        except PermissionError:
            time.sleep(bekle)
    return srv.QUEUE_FILE.read_text(encoding="utf-8-sig")


def save_queue_to_disk():
    """Persists generation queue to runs/queue.json. The old file stays whole when the write is cut short."""
    try:
        srv.QUEUE_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = srv.QUEUE_FILE.with_name(f".{srv.QUEUE_FILE.name}.{os.getpid()}.tmp")
        with srv._queue_lock:
            metin = json.dumps(srv._job_queue, ensure_ascii=False, indent=2)
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(metin)
                f.flush()
                os.fsync(f.fileno())        # without it a power cut can leave the renamed file full of zeros
            try:
                os.replace(tmp, srv.QUEUE_FILE)
            except PermissionError:  # Windows: another program (virus scanner, backup) has the file open
                srv.QUEUE_FILE.write_text(metin, encoding="utf-8")
                tmp.unlink(missing_ok=True)
    except Exception as e:
        print(f"Kuyruk kaydedilirken hata: {e}")


def _bitmesi_beklenen_is() -> dict | None:
    """The work a shutdown has to wait for. A film that waits for the user's approval renders nothing,
    and it continues from the same scene after a restart, so it does not count."""
    bilgi = srv.surec.mesgul_bilgisi()
    if bilgi and bilgi["tur"] == "film" and not srv._is_gpu_busy_for_llm():
        bilgi = None
    return bilgi or srv.surec.film_birlestirme_bilgisi()


def wait_for_active_job_completion(timeout_sec: int = 3600, poll_interval: float = 2.0) -> bool:
    """Waits until the work on the graphics card finishes before allowing shutdown/restart."""
    active = _bitmesi_beklenen_is()
    if not active:
        return True
    ne = srv.surec.mesgul_ne(active)
    print(f"\n[Kapanış] Ekran kartında {ne} sürüyor. Yarım bırakılmıyor, bitmesi bekleniyor (en çok {timeout_sec} sn).")
    onceden = _kapaniyor.is_set()
    _kapaniyor.set()
    try:
        start_wait = time.time()
        while time.time() - start_wait < timeout_sec:
            if not _bitmesi_beklenen_is():
                print("[Kapanış] Süren iş bitti, devam ediliyor.")
                return True
            time.sleep(poll_interval)
        print("[Kapanış] Bekleme süresi doldu.")
        return False
    finally:
        if not onceden:
            _kapaniyor.clear()


def yeniden_baslat() -> dict | None:
    """Restarts the server as soon as the running work ends. Returns that work ({"tur", "ad", "kimlik"}) or None.

    Until then the queue starts nothing new; otherwise the restart would wait behind the whole queue.
    """
    beklenen = _bitmesi_beklenen_is()
    with srv._queue_lock:
        if not _kapaniyor.is_set():
            _kapaniyor.set()
            threading.Thread(target=_bekle_ve_yeniden_baslat, daemon=True).start()
    return beklenen


def _bekle_ve_yeniden_baslat():
    time.sleep(1.0)  # the answer to the request leaves first
    while True:
        if not srv.wait_for_active_job_completion():
            continue  # a long film: it is not cut short
        # Reserving the card closes the gap in which a new request could start work just before the exit.
        if srv.surec.mesgul_al("yeniden_baslatma", "", "yeniden_baslatma", devredilir=False) or not _bitmesi_beklenen_is():
            break
    print("[Yeniden başlatma] Studio yeniden başlatılıyor.")
    try:
        subprocess.Popen([sys.executable, *sys.orig_argv[1:]], creationflags=srv.CF)
    except OSError as e:
        print(f"[Yeniden başlatma] Başlatılamadı: {e}")
        srv.surec.mesgul_birak("yeniden_baslatma")
        _kapaniyor.clear()
        return
    os._exit(0)


def _ogeyi_baslat(item: dict) -> tuple[bool, dict | None, str | None]:
    """Starts one queue item as a job: (started, job.json, error text)."""
    mod = str(item.get("mode") or "video").strip().lower()
    print(f"[Kuyruk] Sıradaki görev başlatılıyor ({item['queue_id']}): Mod={mod}, İstem={item.get('prompt', '')[:40]}...")
    return srv.start_generation_job(
        prompt=item.get("prompt", ""),
        frames=int(item.get("frames", 209)),
        seed=int(item.get("seed", -1)),
        width=int(item.get("width", 640)),
        height=int(item.get("height", 384)),
        init_img=item.get("init_img", ""),
        end_img=item.get("end_img", ""),
        single_process=bool(item.get("single_process", False)),
        mode=mod,
        strength=max(0.25, min(0.95, float(item.get("strength", 0.60)))),
        photo_model=str(item.get("photo_model") or "z_image_turbo").strip().lower(),
        fps=int(item.get("fps", 24)),
        batch_count=int(item.get("batch_count", 1) or 1),
        vae_tiling=bool(item.get("vae_tiling", False)),
        vram_mode=str(item.get("vram_mode") or "offload").strip().lower(),
        ref_images=item.get("ref_images") if isinstance(item.get("ref_images"), list) else None,
        photo_overrides=item.get("photo_overrides") if isinstance(item.get("photo_overrides"), dict) else None,
        profile=str(item.get("profile") or ""),
    )


def queue_worker_loop():
    """Background worker that continuously processes queued generation jobs."""
    while True:
        try:
            time.sleep(2)
            with srv._queue_lock:
                for item in srv._job_queue:
                    if item.get("status") == "running" and item.get("job_id"):
                        jid = item["job_id"]
                        job_dir = srv.JOBS_DIR / jid
                        exit_file = job_dir / "exit.txt"
                        if exit_file.exists():
                            try:
                                code = int(exit_file.read_text(encoding="ascii").strip())
                            except Exception:
                                code = -1
                            if code == 0:
                                item["status"] = "completed"
                                print(f"[Kuyruk] Görev tamamlandı ({jid}). Sırada bekleyen varsa ona geçiliyor.")
                            elif code == 5:
                                item["status"] = "completed"
                                item["warning"] = "Görüntü denetiminden geçmedi"
                                print(f"[Kuyruk] Görev tamamlandı ({jid}), görüntü denetiminden geçmedi. Sırada bekleyen varsa ona geçiliyor.")
                            else:
                                item["status"] = "failed"
                                item["error"] = srv.EXIT_CODES.get(str(code), f"Çıkış kodu: {code}")
                                print(f"[Kuyruk] Görev tamamlanamadı ({jid}): {item.get('error')}. Sırada bekleyen varsa ona geçiliyor.")
                            item["completed_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
                            srv.save_queue_to_disk()
                        else:
                            # Süreç çöktü veya kapandıysa kuyrukta asılı kalmasını engelle
                            meta = srv.get_job_meta(jid)
                            if (not meta or not srv.is_process_alive(meta)) and not exit_file.exists():
                                item["status"] = "failed"
                                item["error"] = "Üretim beklenmedik biçimde kapandı. Yeniden deneyin."
                                item["completed_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
                                srv.save_queue_to_disk()

                # Not get_active_job(): between two scenes of a film no process holds the card.
                if _kapaniyor.is_set() or srv.surec.mesgul_bilgisi():
                    continue

                next_item = None
                for item in srv._job_queue:
                    if item.get("status") == "pending":
                        next_item = item
                        break

                if next_item and not srv.surec.dur_engeli():
                    next_item["status"] = "running"
                    next_item["started_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
                    srv.save_queue_to_disk()

                    try:
                        ok, meta, err = _ogeyi_baslat(next_item)
                    except Exception as e:  # disk full, unreadable value: the item must not stay "running" for ever
                        print(f"[Kuyruk] Görev başlatılamadı: {type(e).__name__}: {e}")
                        neden = srv.otomatik_film.film_kosu.hata_nedeni(e, "yeniden kuyruğa ekleyin") if srv.otomatik_film else ()
                        ok, meta, err = False, None, " ".join(("Üretim başlatılamadı.", *neden))
                    if ok and meta:
                        next_item["job_id"] = meta["id"]
                        next_item["seed"] = meta.get("seed", next_item.get("seed"))
                    elif err and err.startswith(srv.surec.MESGUL_ONEKI):
                        # Other work took the card after the check above: the item keeps its place.
                        next_item["status"] = "pending"
                        next_item["started_at"] = None
                    else:
                        next_item["status"] = "failed"
                        next_item["error"] = err or "Üretim başlatılamadı."
                        next_item["completed_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
                    srv.save_queue_to_disk()
        except Exception as e:
            print(f"[Kuyruk Hatası] worker_loop beklenmeyen hata: {e}")
            time.sleep(3)
