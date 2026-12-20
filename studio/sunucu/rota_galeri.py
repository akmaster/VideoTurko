"""Gallery routes: GET /api/runs and GET /api/video_thumb.

Split out of studio/server.py. Shared state, constants and every server-level function are
reached through ``srv`` (studio.server, or __main__ when server.py runs directly); server.py
binds it at import time, so patches such as mock.patch.object(srv, "JOBS_DIR") reach this code.
"""

import hashlib
import json
import re
import subprocess
import time
import urllib.parse

srv = None  # bound by studio/server.py at import time


class GalleryRoutesMixin:
    """Mixed into studio.server.StudioRequestHandler; the routers call these methods."""

    # -----------------------------------------------------------------------
    # API: Past Runs Gallery
    # -----------------------------------------------------------------------
    def handle_get_runs(self):
        runs = []
        visited_dirs = set()

        # Folders to scan: root runs directory, studio_jobs, mcp_jobs
        candidates = []
        if srv.RUNS_DIR.exists():
            for item in srv.RUNS_DIR.iterdir():
                if item.is_dir() and item.name not in ("studio_jobs", "mcp_jobs", "kontrol", "film_jobs", "montaj", "enhanced", ".thumbs"):
                    candidates.append(item)
        if srv.JOBS_DIR.exists():
            for item in srv.JOBS_DIR.iterdir():
                if item.is_dir():
                    candidates.append(item)
        if srv.MCP_JOBS_DIR.exists():
            for item in srv.MCP_JOBS_DIR.iterdir():
                if item.is_dir():
                    candidates.append(item)

        # Film Jobs: Hem birleşik filmleri hem de sahneleri Galeriye dahil et
        if srv.FILM_JOBS_DIR.exists():
            for film_dir in srv.FILM_JOBS_DIR.iterdir():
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
                    rel_path = mp4_file.relative_to(srv.RUNS_DIR).as_posix()

                    paftas = list(film_dir.glob("**/pafta_*.png"))
                    pafta_url = f"/media/runs/{paftas[0].relative_to(srv.RUNS_DIR).as_posix()}" if paftas else None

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
                        if pm in srv.PHOTO_ENGINE_NAMES:
                            photo_model_name = srv.PHOTO_ENGINE_NAMES[pm]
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
                rel_path = folder.relative_to(srv.RUNS_DIR).as_posix()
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
            rel_path = folder.relative_to(srv.RUNS_DIR).as_posix()
            v_url = f"/media/runs/{rel_path}/video.avi"
            mp4_file = folder / "video.mp4"
            m_url = f"/media/runs/{rel_path}/video.mp4" if mp4_file.exists() else None
            p_url = f"/media/runs/{rel_path}/{pafta_file.name}" if pafta_file and pafta_file.exists() else None

            # Extract gate result if known
            progress = srv.parse_progress_and_gate(folder, srv.parse_log_tail(folder / "log.txt", 15))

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

    def handle_get_video_thumb(self, query_str: str):
        qs = urllib.parse.parse_qs(query_str or "")
        raw_path = (qs.get("path") or [""])[0].strip()
        if not raw_path:
            self.send_error_json("path parametresi gerekli", 400)
            return

        cand = srv.resolve_media_path(raw_path, [srv.RUNS_DIR, srv.GIRDI_DIR])
        if not cand or not cand.is_file():
            self.send_error_json("Video bulunamadı", 404)
            return

        thumbs_dir = srv.RUNS_DIR / ".thumbs"
        thumbs_dir.mkdir(parents=True, exist_ok=True)
        stat = cand.stat()
        key = hashlib.sha256(f"{cand.resolve()}|{stat.st_mtime_ns}|{stat.st_size}".encode("utf-8")).hexdigest()[:24]
        thumb_path = thumbs_dir / f"{key}.jpg"

        if not thumb_path.is_file() or thumb_path.stat().st_size == 0:
            extracted = False
            try:
                import cv2  # type: ignore
                cap = cv2.VideoCapture(str(cand))
                if cap.isOpened():
                    ok, frame = cap.read()
                    cap.release()
                    if ok and frame is not None:
                        ok_enc, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 82])
                        if ok_enc:
                            tmp = thumb_path.with_suffix(".tmp")
                            tmp.write_bytes(buf.tobytes())
                            tmp.replace(thumb_path)
                            extracted = True
                else:
                    cap.release()
            except Exception:
                extracted = False

            if not extracted:
                ffmpeg_exe = srv.find_ffmpeg()
                if ffmpeg_exe:
                    try:
                        subprocess.run(
                            [ffmpeg_exe, "-y", "-v", "error", "-i", str(cand), "-vframes", "1", "-q:v", "4", str(thumb_path)],
                            capture_output=True,
                            timeout=10,
                            check=False,
                        )
                        extracted = thumb_path.is_file() and thumb_path.stat().st_size > 0
                    except Exception:
                        extracted = False

            if not extracted:
                self.send_error_json("Önizleme karesi çıkarılamadı", 500)
                return

        data = thumb_path.read_bytes()
        self.send_response(200)
        self.send_security_headers()
        self.send_header("Content-Type", "image/jpeg")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "public, max-age=86400")
        self.end_headers()
        self.wfile.write(data)
