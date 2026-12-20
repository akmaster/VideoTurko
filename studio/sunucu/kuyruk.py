"""Generation queue: persistence in runs/queue.json and the background worker.

Split out of studio/server.py. Shared state, constants and every server-level function are
reached through ``srv`` (studio.server, or __main__ when server.py runs directly); server.py
binds it at import time, so patches such as mock.patch.object(srv, "JOBS_DIR") reach this code.
"""

import json
import time

srv = None  # bound by studio/server.py at import time


def load_queue_from_disk():
    """Loads persisted generation queue from runs/queue.json."""
    if not srv.QUEUE_FILE.exists():
        return
    try:
        data = json.loads(srv.QUEUE_FILE.read_text(encoding="utf-8"))
        if isinstance(data, list):
            with srv._queue_lock:
                for item in data:
                    if item.get("status") == "running":
                        item["status"] = "failed"
                        item["error"] = "Sunucu yeniden başlatıldığı için kesildi"
                srv._job_queue = data
    except Exception as e:
        print(f"Kuyruk yüklenirken hata: {e}")


def save_queue_to_disk():
    """Persists generation queue to runs/queue.json."""
    try:
        srv.QUEUE_FILE.parent.mkdir(parents=True, exist_ok=True)
        with srv._queue_lock:
            srv.QUEUE_FILE.write_text(json.dumps(srv._job_queue, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        print(f"Kuyruk kaydedilirken hata: {e}")


def wait_for_active_job_completion(timeout_sec: int = 3600, poll_interval: float = 2.0) -> bool:
    """Waits until any active generation job finishes before allowing shutdown/restart."""
    active = srv.get_active_job()
    if not active:
        return True
    jid = active.get("job_id", "bilinmeyen")
    print(f"\n🛑 [Graceful Shutdown] Aktif GPU görevi tespit edildi (İş: {jid}).")
    print(f"   İşlem yarım bırakılmıyor; tamamlanması bekleniyor (Zaman tavanı: {timeout_sec} sn)...")
    start_wait = time.time()
    while time.time() - start_wait < timeout_sec:
        active = srv.get_active_job()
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
                                print(f"✅ [Kuyruk] Görev tamamlandı ({jid}). Sırada bekleyen varsa otomatik geçiliyor...")
                            elif code == 5:
                                item["status"] = "completed"
                                item["warning"] = "Kalite kapısı uyarısı (KAPI RED)"
                                print(f"⚠️ [Kuyruk] Görev tamamlandı ({jid}) - Kalite uyarısı. Sırada bekleyen varsa otomatik geçiliyor...")
                            else:
                                item["status"] = "failed"
                                item["error"] = srv.EXIT_CODES.get(str(code), f"Çıkış kodu: {code}")
                                print(f"❌ [Kuyruk] Görev tamamlanamadı ({jid}): {item.get('error')}. Sırada bekleyen varsa otomatik geçiliyor...")
                            item["completed_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
                            srv.save_queue_to_disk()
                        else:
                            # Süreç çöktü veya kapandıysa kuyrukta asılı kalmasını engelle
                            meta = srv.get_job_meta(jid)
                            if meta and not srv.is_process_alive(meta):
                                item["status"] = "failed"
                                item["error"] = "Süreç beklenmedik şekilde kapandı"
                                item["completed_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
                                srv.save_queue_to_disk()

                if srv.get_active_job() or srv.DUR_FILE.exists():
                    continue

                next_item = None
                for item in srv._job_queue:
                    if item.get("status") == "pending":
                        next_item = item
                        break

                if next_item:
                    next_item["status"] = "running"
                    next_item["started_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
                    srv.save_queue_to_disk()

                    item_mode = str(next_item.get("mode") or "video").strip().lower()
                    item_photo_model = str(next_item.get("photo_model") or "z_image_turbo").strip().lower()
                    item_strength = max(0.25, min(0.95, float(next_item.get("strength", 0.60))))
                    item_batch = int(next_item.get("batch_count", 1) or 1)
                    item_vae_tiling = bool(next_item.get("vae_tiling", False))
                    item_vram_mode = str(next_item.get("vram_mode") or "offload").strip().lower()
                    item_refs = next_item.get("ref_images") if isinstance(next_item.get("ref_images"), list) else None
                    item_overrides = next_item.get("photo_overrides") if isinstance(next_item.get("photo_overrides"), dict) else None

                    print(f"🚀 [Kuyruk] Sıradaki görev başlatılıyor ({next_item['queue_id']}): Mod={item_mode}, İstem={next_item.get('prompt', '')[:40]}...")

                    ok, meta, err = srv.start_generation_job(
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
                        ref_images=item_refs,
                        photo_overrides=item_overrides,
                        profile=str(next_item.get("profile") or ""),
                    )
                    if ok and meta:
                        next_item["job_id"] = meta["id"]
                        next_item["seed"] = meta.get("seed", next_item.get("seed"))
                    else:
                        next_item["status"] = "failed"
                        next_item["error"] = err or "Görev başlatılamadı"
                        next_item["completed_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
                    srv.save_queue_to_disk()
        except Exception as e:
            print(f"[Kuyruk Hatası] worker_loop beklenmeyen hata: {e}")
            time.sleep(3)
