"""Post-processing routes: clip stitching, enhancement, FPS boost and their status.

Split out of studio/server.py. Shared state, constants and every server-level function are
reached through ``srv`` (studio.server, or __main__ when server.py runs directly); server.py
binds it at import time, so patches such as mock.patch.object(srv, "JOBS_DIR") reach this code.
"""

import json
from pathlib import Path
import time
import urllib.parse
import uuid

srv = None  # bound by studio/server.py at import time


def _kopya_adi(kaynak: Path, fps: int) -> Path:
    """video_60fps.mp4, or video_2_60fps.mp4... when that is taken. The earlier copy can come from another method or an
    earlier cut of the film, and this attempt can fail halfway: it is never written over. The empty file holds the name."""
    n = 1
    while True:
        yol = kaynak.with_name(f"{kaynak.stem}{f'_{n}' if n > 1 else ''}_{fps}fps.mp4")
        try:
            yol.open("xb").close()
            return yol
        except FileExistsError:
            n += 1


class PostprocessRoutesMixin:
    """Mixed into studio.server.StudioRequestHandler; the routers call these methods."""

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
        gecis = str(body.get("gecis") or "kesme").strip().lower()
        if gecis not in ("kesme", "erime"):
            self.send_error_json("Geçiş 'kesme' ya da 'erime' olmalıdır", 400)
            return

        clip_paths = []
        for rc in raw_clips:
            c_str = str(rc).strip()
            cand = srv.resolve_media_path(c_str, [srv.RUNS_DIR, srv.GIRDI_DIR])
            if not cand or not cand.is_file():
                self.send_error_json(f"Klip dosyası bulunamadı veya geçersiz: {c_str}", 400)
                return
            clip_paths.append(cand)

        out_name = f"film_{time.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}.mp4"
        out_path = srv.MONTAJ_DIR / out_name

        rapor = {}
        ok, res_path, err = srv.stitch_video_clips(
            clip_paths, out_path, ses_esitle=bool(body.get("ses_esitle", True)), gecis=gecis, rapor=rapor)
        if not ok or not res_path:
            self.send_error_json(err or "Klip montajı başarısız oldu", 500)
            return

        try:
            rel = res_path.relative_to(srv.RUNS_DIR).as_posix()
            url = f"/media/runs/{rel}"
        except ValueError:
            url = f"/media/montaj/{out_name}"

        self.send_json({
            "success": True,
            "output_path": str(res_path.relative_to(srv.ROOT)),
            "url": url,
            "filename": out_name,
            "file_size_bytes": res_path.stat().st_size,
            "clip_count": len(clip_paths),
            "rapor": rapor,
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
        if mi_mode == "rife" and srv._is_gpu_busy_for_llm():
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
        kartta = ai_upscale or (target_fps > 0 and target_fps != 24 and mi_mode == "rife")
        if kartta and (srv._is_gpu_busy_for_llm() or srv._is_gpu_postprocess_busy()):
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

        cand = srv.resolve_media_path(raw_path, [srv.RUNS_DIR, srv.GIRDI_DIR])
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
                ok_conv, mp4_out, _ = srv.convert_avi_to_mp4(cand, cand_mp4, target_fps=job_fps)
                if ok_conv and mp4_out and mp4_out.is_file():
                    cand = mp4_out

        out_name = f"enhanced_{time.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}.mp4"
        out_path = srv.ENHANCE_DIR / out_name
        is_async = bool(body.get("async", False))

        def _build_res(res_path: Path) -> dict:
            try:
                rel = res_path.relative_to(srv.RUNS_DIR).as_posix()
                url = f"/media/runs/{rel}"
            except ValueError:
                url = f"/media/enhanced/{out_name}"
            return {
                "success": True,
                "output_path": str(res_path.relative_to(srv.ROOT)),
                "url": url,
                "filename": out_name,
                "file_size_bytes": res_path.stat().st_size,
                "scale_mode": scale_mode,
                "fps": target_fps if target_fps > 0 else 24,
            }

        if is_async:
            task_id = f"pp_{int(time.time())}_{uuid.uuid4().hex[:6]}"
            with srv._postprocess_lock:
                srv._postprocess_tasks[task_id] = {
                    "task_id": task_id,
                    "status": "running",
                    "uses_gpu": kartta,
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
                    with srv._postprocess_lock:
                        t = srv._postprocess_tasks.get(task_id)
                        if t:
                            t.update(info)
                            eta_txt = f"~{info['eta_sec']} sn" if info.get("eta_sec") is not None else "hesaplanıyor..."
                            t["message"] = f"Kare: {info['frame']}/{info['total_frames'] or '?'} • Hız: {info['fps']} fps ({info['speed'] or '-'}) • Kalan: {eta_txt}"

                ok, res_path, err = srv.enhance_video(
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
                with srv._postprocess_lock:
                    t = srv._postprocess_tasks.get(task_id)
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

            srv.surec.sonislem_baslat(task_id, _worker_enh)
            self.send_json({"success": True, "async": True, "task_id": task_id})
            return

        with srv.surec.sonislem_kartta(kartta):
            ok, res_path, err = srv.enhance_video(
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
        if mode == "rife" and (srv._is_gpu_busy_for_llm() or srv._is_gpu_postprocess_busy()):
            self.send_error_json("GPU meşgul: Başka bir video üretimi veya RIFE/AI işlemi devam ediyor.", 409)
            return

        input_video = None

        if job_id:
            job_dir = srv.JOBS_DIR / job_id
            if not srv.is_safe_subpath(job_dir, [srv.JOBS_DIR]) or not job_dir.is_dir():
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
        elif film_id:
            film_dir = srv.FILM_JOBS_DIR / film_id
            if not srv.is_safe_subpath(film_dir, [srv.FILM_JOBS_DIR]) or not film_dir.is_dir():
                self.send_error_json("Geçersiz film ID'si", 400)
                return
            cand_film = None
            durum_json = film_dir / "durum.json"
            if durum_json.is_file():
                try:
                    ddata = json.loads(durum_json.read_text(encoding="utf-8"))
                    bf = str(ddata.get("birlesik_film") or "").strip()
                    if bf:
                        bf_cand = srv.resolve_media_path(bf, [srv.RUNS_DIR])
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
        elif raw_path:
            cand = srv.resolve_media_path(raw_path, [srv.RUNS_DIR, srv.GIRDI_DIR])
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
                    ok_conv, mp4_out, _ = srv.convert_avi_to_mp4(cand, cand_mp4, target_fps=job_fps)
                    if ok_conv and mp4_out and mp4_out.is_file():
                        cand = mp4_out

            input_video = cand
        else:
            self.send_error_json("job_id, film_id veya video_path parametrelerinden biri zorunludur", 400)
            return

        try:
            output_video = _kopya_adi(input_video, target_fps)
        except OSError as e:
            self.send_error_json(f"Akıcı kopya yazılamadı: {e}", 500)
            return
        is_async = bool(body.get("async", False))

        def _akicilastir(**ek):
            """Runs into the reserved name. An attempt that fails leaves no half file behind."""
            ok = False
            try:
                ok, res_path, err = srv.enhance_video(
                    input_path=input_video,
                    output_path=output_video,
                    scale_mode="none",
                    target_fps=target_fps,
                    sharpen=False,
                    mi_mode=mode,
                    **ek,
                )
                return ok, res_path, err
            finally:
                if not ok:
                    try:
                        output_video.unlink(missing_ok=True)
                    except OSError:
                        pass

        def _build_boost_res(res_path: Path) -> dict:
            return {
                "success": True,
                "url": f"/media/{res_path.relative_to(srv.ROOT).as_posix()}",
                "output_path": str(res_path.relative_to(srv.ROOT)),
                "filename": res_path.name,
                "fps": target_fps,
                "mode": mode,
                "file_size_bytes": res_path.stat().st_size,
                "message": f"Video başarıyla {target_fps} FPS hızına akıcılaştırıldı (FFmpeg {mode.upper()}).",
            }

        if is_async:
            task_id = f"pp_{int(time.time())}_{uuid.uuid4().hex[:6]}"
            with srv._postprocess_lock:
                srv._postprocess_tasks[task_id] = {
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
                    with srv._postprocess_lock:
                        t = srv._postprocess_tasks.get(task_id)
                        if t:
                            t.update(info)
                            eta_txt = f"~{info['eta_sec']} sn" if info.get("eta_sec") is not None else "hesaplanıyor..."
                            t["message"] = f"Kare: {info['frame']}/{info['total_frames'] or '?'} • Hız: {info['fps']} fps ({info['speed'] or '-'}) • Kalan: {eta_txt}"

                ok, res_path, err = _akicilastir(progress_cb=_cb)
                with srv._postprocess_lock:
                    t = srv._postprocess_tasks.get(task_id)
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

            srv.surec.sonislem_baslat(task_id, _worker_boost)
            self.send_json({"success": True, "async": True, "task_id": task_id})
            return

        with srv.surec.sonislem_kartta(mode == "rife"):
            ok, res_path, err = _akicilastir()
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
        with srv._postprocess_lock:
            task = srv._postprocess_tasks.get(task_id)
            if not task:
                self.send_error_json("İşlem bulunamadı", 404)
                return
            payload = dict(task)
        self.send_json({"success": True, **payload})
