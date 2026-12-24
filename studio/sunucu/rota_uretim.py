"""Generation routes: POST /api/generate, /api/cancel_all and /api/cancel.

Split out of studio/server.py. Shared state, constants and every server-level function are
reached through ``srv`` (studio.server, or __main__ when server.py runs directly); server.py
binds it at import time, so patches such as mock.patch.object(srv, "JOBS_DIR") reach this code.
"""

import json
import os
from pathlib import Path
import random
import subprocess
import sys
import time
import uuid

from studio import series_routes

srv = None  # bound by studio/server.py at import time


class GenerateRoutesMixin:
    """Mixed into studio.server.StudioRequestHandler; the routers call these methods."""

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
        photo_overrides = srv.parse_photo_overrides(body)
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
        profile_id = ""
        if mode != "photo":
            p_err, profile_id, frames, width, height = srv.resolve_video_profile(
                body.get("profile"), frames, width, height,
                init_img=init_img, end_img=end_img, single_process=single_process,
                frames_given=body.get("frames") not in (None, ""),
            )
            if p_err:
                self.send_error_json(p_err, 400)
                return
        profile_why = srv.video_profile_unavailable_reason(profile_id, frames) if profile_id else ""
        if profile_id and profile_why and not dry_run:
            self.send_error_json(profile_why, 400)
            return
        if mode != "photo" and not profile_id and frames not in srv.VALID_FRAMES:
            self.send_error_json(f"Kare sayısı {srv.VALID_FRAMES} listesinden biri olmalıdır (17k+5)", 400)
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
            gpu_info = srv.get_gpu_info()
            vram = gpu_info.get("vram_total_mb") or gpu_info.get("vram_total") or 4096
            init_cap = srv.profiller.kare_sinirlari(vram)["ilk"]
            if mode != "photo" and frames > init_cap:
                self.send_error_json(f"İlk kare (-InitImg) referansında {vram}MB GPU için en fazla {init_cap} kare üretilebilir", 400)
                return
            cand_p = (srv.ROOT / init_img) if not Path(init_img).is_absolute() else Path(init_img)
            if not cand_p.is_file():
                alt_cand = srv.GIRDI_DIR / cand_p.name
                if alt_cand.is_file():
                    cand_p = alt_cand
                else:
                    matches = list(srv.GIRDI_DIR.glob(f"*_{cand_p.name}"))
                    if matches:
                        matches.sort(key=lambda p: p.stat().st_mtime, reverse=True)
                        cand_p = matches[0]
            if not srv.is_safe_subpath(cand_p, [srv.GIRDI_DIR, srv.RUNS_DIR]) or not cand_p.is_file():
                self.send_error_json(f"İlk kare görseli bulunamadı veya geçersiz: {init_img}", 400)
                return
            resolved_init = str(cand_p.resolve())

        resolved_end = None
        if end_img:
            gpu_info = srv.get_gpu_info()
            vram = gpu_info.get("vram_total_mb") or gpu_info.get("vram_total") or 4096
            cap = srv.profiller.kare_sinirlari(vram)["son"]
            if frames > cap:
                self.send_error_json(f"Son kare (-EndImg) referansında {vram}MB GPU için tavan {cap} karedir", 400)
                return
            cand_p = (srv.ROOT / end_img) if not Path(end_img).is_absolute() else Path(end_img)
            if not cand_p.is_file():
                alt_cand = srv.GIRDI_DIR / cand_p.name
                if alt_cand.is_file():
                    cand_p = alt_cand
                else:
                    matches = list(srv.GIRDI_DIR.glob(f"*_{cand_p.name}"))
                    if matches:
                        matches.sort(key=lambda p: p.stat().st_mtime, reverse=True)
                        cand_p = matches[0]
            if not srv.is_safe_subpath(cand_p, [srv.GIRDI_DIR, srv.RUNS_DIR]) or not cand_p.is_file():
                self.send_error_json(f"Son kare görseli bulunamadı veya geçersiz: {end_img}", 400)
                return
            resolved_end = str(cand_p.resolve())

        # 3. Check GPU Availability (unless dry-run)
        if not dry_run:
            mesgul = srv.surec.mesgul_bilgisi()
            if mesgul:
                self.send_error_json(srv.surec.mesgul_mesaji(mesgul), 409)
                return
            if srv.surec.dur_engeli():
                self.send_error_json(srv.surec.DUR_VAR, 400)
                return

        # 4. Dry Run (-Kuru) Execution Mode
        if dry_run:
            if mode == "photo":
                actual_seed = seed if seed != -1 else random.randint(1, 2**31 - 1)
                pm_low = str(photo_model or "").strip().lower()
                is_qwen_e = pm_low in srv.QWEN_EDIT_MODELS
                is_realvis = pm_low == "realvis_xl"
                is_mm_photo = pm_low == "minimax_h3"
                if is_mm_photo:
                    mm_w, mm_h = (384, 640) if height > width else (640, 384)
                    model_name = "VideoTurko / MiniMax H3 (56 Kare -> Orta Kare)"
                    steps_str = "6 | CFG 1.0 | 24 FPS"
                    dry_out = (
                        f"KURU TEST: Fotoğraf Modu Doğrulandı ({model_name})\n"
                        f"Çözünürlük: {mm_w}x{mm_h} | Kare: 56 (28. orta kare ayıklanır) | Adım: {steps_str} | Tohum: {actual_seed}\n"
                        f"İstem: {prompt}\n"
                        f"GPU ve model yapılandırması hazır. Gerçek üretim için 'Fotoğrafı Üret' butonuna basabilirsiniz."
                    )
                else:
                    if is_qwen_e:
                        model_name = ("Qwen-Image-Edit-2511" if pm_low == "qwen_edit_2511" else "Qwen-Image-Edit-2509") + " (Q4_K_M GGUF)"
                        steps_str = f"20 | Referans: {len(ref_images)}"
                    elif is_realvis:
                        model_name = "RealVisXL V5.0 (SDXL fp16)"
                        steps_str = "30 | CFG 5.0 | DPM++ 2M Karras"
                    else:
                        model_name = "Z-Image-Turbo (Q8_0 GGUF)"
                        steps_str = "8"
                    dry_out = (
                        f"KURU TEST: Fotoğraf Modu Doğrulandı ({model_name})\n"
                        f"Çözünürlük: {width}x{height} | Adım: {steps_str} | Varyasyon: {batch_count} | Tohum: {actual_seed}\n"
                        f"VRAM Modu: {vram_mode} | VAE Tiling: {'acik' if vae_tiling else 'kapali'}\n"
                        f"{srv._overrides_dry_line(photo_overrides, pm_low)}"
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
            temp_prompt = srv.JOBS_DIR / f"_temp_kuru_{uuid.uuid4().hex[:8]}.txt"
            temp_prompt.write_text(prompt, encoding="utf-8")
            cmd = [
                "powershell.exe",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(srv.ROOT / "scripts" / "uret.ps1"),
                "-Istem",
                str(temp_prompt),
                "-Kare",
                str(frames),
                "-Seed",
                str(actual_seed),
            ]
            if profile_id:
                cmd.extend(["-Profil", profile_id])
            else:
                cmd.extend(["-W", str(width), "-H", str(height)])
            cmd.append("-Kuru")
            if fps and fps != 24:
                cmd.extend(["-Fps", str(fps)])
            if resolved_init:
                cmd.extend(["-InitImg", resolved_init])
            if resolved_end:
                cmd.extend(["-EndImg", resolved_end])
            if single_process:
                cmd.append("-TekAsama")

            try:
                # PowerShell writes in the console's code page: with a folder such as "Masaüstü" in a path, reading it
                # as the Windows (ANSI) code page fails.
                res = subprocess.run(cmd, capture_output=True, text=True, encoding="oem" if srv._is_windows else "utf-8",
                                     errors="replace", timeout=15, creationflags=srv.CF)
                temp_prompt.unlink(missing_ok=True)
                out_txt = res.stdout + ("\n" + res.stderr if res.stderr else "")
                if profile_why:
                    out_txt = f"UYARI: profil {profile_id} bu motorda kullanılamaz: {profile_why}\n" + out_txt
                dry_resp = {
                    "success": True,
                    "dry_run": True,
                    "job_id": "dry_run",
                    "status": "done",
                    "state": "done",
                    "log_tail": [l.strip() for l in out_txt.splitlines() if l.strip()],
                    "output": out_txt,
                }
                if profile_id:
                    dry_resp.update({"profile": profile_id, "profile_available": not profile_why,
                                     "frames": frames, "width": width, "height": height})
                self.send_json(dry_resp)
                return
            except Exception as e:
                temp_prompt.unlink(missing_ok=True)
                self.send_error_json(f"Kuru test çalıştırılamadı: {e}", 500)
                return

        # 5. Real Job Launch
        ok, meta, err = srv.start_generation_job(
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
            photo_overrides=photo_overrides,
            profile=profile_id,
        )
        if not ok or not meta:
            status = 409 if err and err.startswith(srv.surec.MESGUL_ONEKI) else 400
            self.send_error_json(err or "Üretim başlatılamadı", status)
            return

        eff_fps = max(1, fps) if mode != "photo" else 24
        gen_resp = {
            "success": True,
            "job_id": meta["id"],
            "state": "running",
            "mode": mode,
            "frames": frames if mode != "photo" else 1,
            "fps": eff_fps,
            "seconds": round(frames / eff_fps, 2) if mode != "photo" else 0.1,
            "output": meta["output"],
        }
        if profile_id:
            gen_resp.update({"profile": profile_id, "width": meta.get("width"), "height": meta.get("height")})
        self.send_json(gen_resp)

    # -----------------------------------------------------------------------
    # API: Cancel Job
    # -----------------------------------------------------------------------
    def handle_post_cancel_all(self):
        """Stops everything that runs (picture, voice-over, speed test, job, film) and empties the queue."""
        stopped_job = False
        stopped_film = False
        cleared_queue = 0

        # 1. The speed test and the voice-over stop at their own signal; first-frame pictures are ended at once
        stopped_speed = srv.hiz_olcumu.durdur()
        stopped_library = srv.kutuphane_is.durdur()
        stopped_voice = series_routes.series_voice_job.iptal_et()
        try:
            stopped_still = max(0, series_routes.cancel_active_still_renders() - stopped_voice)
        except Exception:
            stopped_still = 0

        # 2. Clear pending queue items
        with srv._queue_lock:
            prev_len = len(srv._job_queue)
            srv._job_queue = []
            cleared_queue = prev_len
        try:
            srv.save_queue_to_disk()
        except Exception:
            pass

        # 3. Signal active film stop if running
        if srv._active_film_id:
            stopped_film = True
            try:
                srv.DUR_FILE.write_text("DUR", encoding="ascii")
                film_dur = srv.FILM_JOBS_DIR / srv._active_film_id / "DUR"
                film_dur.write_text("DUR", encoding="ascii")
            except Exception:
                pass

        # 4. Kill active video/photo job process tree (or external GPU lock PID)
        active = srv.get_active_job()
        if active and active.get("pid"):
            stopped_job = True
            pid = active["pid"]
            jid = active.get("job_id")
            try:
                if sys.platform == "win32":
                    subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, creationflags=srv.CF)
                else:
                    import signal as _sig
                    os.kill(int(pid), _sig.SIGTERM)
            except Exception:
                pass
            if jid and jid != "external_run":
                meta = srv.get_job_meta(jid)
                if meta:
                    meta["cancelled"] = True
                    base_dir = srv.JOBS_DIR if (srv.JOBS_DIR / jid).exists() else srv.MCP_JOBS_DIR
                    try:
                        (base_dir / jid / "job.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
                    except Exception:
                        pass
            try:
                srv.GPU_LOCK_FILE.unlink(missing_ok=True)
            except Exception:
                pass

        # 5. If no film thread owns DUR cleanup, clear any leftover studio_cancel / DUR
        if not stopped_film:
            srv._film_dur_temizle()

        try:
            srv.clean_system_memory()
        except Exception:
            pass

        parts = []
        if stopped_speed:
            parts.append("kart hız ölçümü")
        if stopped_voice:
            parts.append("bölüm seslendirme")
        if stopped_library:
            parts.append("Karakter sayfasındaki iş")
        if stopped_still:
            parts.append(f"{stopped_still} görsel çizimi")
        if stopped_job and not stopped_speed:       # the test renders with uret.ps1 too
            parts.append("aktif video/fotoğraf işi")
        if stopped_film:
            parts.append("aktif film")
        if cleared_queue:
            parts.append(f"{cleared_queue} kuyruk görevi")
        msg = ("İptal edildi: " + ", ".join(parts)) if parts else "Durdurulacak aktif işlem bulunamadı (sinyal temizlendi)."
        self.send_json({
            "success": True,
            "stopped_still": stopped_still,
            "stopped_job": stopped_job,
            "stopped_film": stopped_film,
            "stopped_voice": bool(stopped_voice),
            "stopped_speed_test": stopped_speed,
            "cleared_queue": cleared_queue,
            "message": msg,
        })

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
            active = srv.get_active_job()
            if active and active.get("job_id") != "external_run":
                target_jid = active.get("job_id")

        if not target_jid:
            # Not a job of ours, e.g. started in a terminal. uret.ps1 looks for the signal every 5 seconds only.
            srv.DUR_FILE.write_text("studio_cancel", encoding="utf-8")
            wait_end = time.time() + 12
            time.sleep(2)
            while time.time() < wait_end and srv.get_active_job():
                time.sleep(0.5)
            srv.DUR_FILE.unlink(missing_ok=True)
            self.send_json({"success": True, "message": "Durdurma sinyali (DUR) gonderildi"})
            return

        meta = srv.get_job_meta(target_jid)
        if not meta:
            self.send_error_json("İş kaydı bulunamadı", 404)
            return

        base_dir = srv.JOBS_DIR if (srv.JOBS_DIR / target_jid).exists() else srv.MCP_JOBS_DIR
        job_dir = base_dir / target_jid

        # Signal graceful DUR first
        srv.DUR_FILE.write_text("studio_cancel", encoding="utf-8")
        killed = False
        try:
            wait_end = time.time() + 12
            while time.time() < wait_end and srv.is_process_alive(meta):
                time.sleep(1)

            # If still alive, terminate process tree
            if srv.is_process_alive(meta) and meta.get("pid"):
                killed = True
                subprocess.run(
                    ["taskkill", "/PID", str(meta["pid"]), "/T", "/F"],
                    capture_output=True,
                    creationflags=srv.CF,
                )
                time.sleep(1)
        finally:
            srv.DUR_FILE.unlink(missing_ok=True)

        # Cleanup lock if process was forcefully killed
        if killed and srv.GPU_LOCK_FILE.exists():
            try:
                if srv.GPU_LOCK_FILE.read_text(encoding="ascii", errors="ignore").split()[0] == str(meta.get("pid")):
                    srv.GPU_LOCK_FILE.unlink(missing_ok=True)
            except Exception:
                pass

        meta["cancelled"] = True
        (job_dir / "job.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

        self.send_json({"success": True, "job_id": target_jid, "state": "cancelled", "forced_kill": killed})
