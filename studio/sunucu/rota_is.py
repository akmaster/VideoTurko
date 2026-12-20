"""GET /api/job/<id> route.

Split out of studio/server.py. Shared state, constants and every server-level function are
reached through ``srv`` (studio.server, or __main__ when server.py runs directly); server.py
binds it at import time, so patches such as mock.patch.object(srv, "JOBS_DIR") reach this code.
"""

import time
import urllib.parse

srv = None  # bound by studio/server.py at import time


class JobRoutesMixin:
    """Mixed into studio.server.StudioRequestHandler; the routers call these methods."""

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
                "telemetry": srv.get_system_telemetry(),
                "log_tail": ["[Kuru Test] Komut parametreleri ve bellek tavanları başarıyla doğrulandı."],
                "video_url": None,
                "mp4_url": None,
                "pafta_url": None,
                "noise": 0.0,
                "flow": 0.0,
                "texture": "",
            })
            return

        meta = srv.get_job_meta(jid)
        if not meta:
            self.send_error_json(f"İş bulunamadı: {jid}", 404)
            return

        base_dir = srv.JOBS_DIR if (srv.JOBS_DIR / jid).exists() else srv.MCP_JOBS_DIR
        job_dir = base_dir / jid

        state = srv.get_job_state(meta)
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

        all_lines = srv.get_job_all_log_lines(job_dir)
        progress = srv.parse_progress_and_gate(job_dir, all_lines)

        if offset is not None:
            log_tail = all_lines[offset:]
        else:
            log_tail = all_lines[-35:]

        video_path = job_dir / "video.avi"
        mp4_path = job_dir / "video.mp4"
        pafta_path = job_dir / "pafta_video.png"
        photo_path = job_dir / "photo.png"

        rel_job_base = "studio_jobs" if base_dir == srv.JOBS_DIR else "mcp_jobs"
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
            srv.convert_avi_to_mp4(video_path, mp4_path, target_fps=job_fps)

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

        telemetry = srv.get_system_telemetry()

        resp = {
            "job_id": jid,
            "state": state,
            "status": state,
            "exit_code": exit_code,
            "gate_label": srv.EXIT_CODES.get(str(exit_code), f"Kod {exit_code}") if exit_code is not None else None,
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
