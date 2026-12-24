"""File routes: uploads, frame extraction, MP4 conversion, /media/ serving and static studio files.

Split out of studio/server.py. Shared state, constants and every server-level function are
reached through ``srv`` (studio.server, or __main__ when server.py runs directly); server.py
binds it at import time, so patches such as mock.patch.object(srv, "JOBS_DIR") reach this code.
"""

import base64
import json
import mimetypes
from pathlib import Path
import re
import time
import urllib.parse
import uuid

srv = None  # bound by studio/server.py at import time


class FileRoutesMixin:
    """Mixed into studio.server.StudioRequestHandler; the routers call these methods."""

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
        target_file = srv.GIRDI_DIR / safe_filename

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
            for bdir in (srv.JOBS_DIR, srv.MCP_JOBS_DIR, srv.RUNS_DIR):
                cand = bdir / job_id / "video.avi"
                if cand.exists() and cand.is_file():
                    target_video = cand
                    break
                cand2 = srv.RUNS_DIR / job_id / "video.avi"
                if cand2.exists() and cand2.is_file():
                    target_video = cand2
                    break
        elif video_path_str:
            clean_str = video_path_str.replace("\\", "/")
            if clean_str.startswith("/media/"):
                clean_str = clean_str[len("/media/") :]
            cand = (srv.ROOT / clean_str) if not Path(clean_str).is_absolute() else Path(clean_str)
            if cand.exists() and cand.is_file():
                target_video = cand

        if not target_video:
            self.send_error_json("Hedef video dosyası bulunamadı", 404)
            return

        # Security check: must be strictly inside RUNS_DIR or GIRDI_DIR
        if not srv.is_safe_subpath(target_video, [srv.RUNS_DIR, srv.GIRDI_DIR]):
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
            out_path = srv.GIRDI_DIR / out_filename

            if not srv.is_safe_subpath(out_path, [srv.GIRDI_DIR]):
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
            for base in (srv.JOBS_DIR, srv.MCP_JOBS_DIR):
                cand = base / job_id / "video.avi"
                if cand.exists():
                    target_video = cand
                    break

        if not target_video and video_path_str:
            v_clean = video_path_str.replace("\\", "/").strip()
            if v_clean.startswith("/media/runs/"):
                sub = v_clean[len("/media/runs/") :]
                target_video = srv.RUNS_DIR / sub
            elif v_clean.startswith("runs/"):
                target_video = srv.ROOT / v_clean
            elif v_clean.startswith("/media/"):
                target_video = srv.RUNS_DIR / v_clean[len("/media/") :]
            else:
                target_video = Path(v_clean)
                if not target_video.is_absolute():
                    target_video = srv.ROOT / target_video

        if not target_video:
            self.send_error_json("Dönüştürülecek AVI videosu belirtilmedi veya bulunamadı", 400)
            return

        # Security check: must resolve inside RUNS_DIR
        if not srv.is_safe_subpath(target_video, [srv.RUNS_DIR]):
            self.send_error_json("Erişim reddedildi (Güvenlik ihlali: dosya izin verilen dizin dışında)", 403)
            return

        if not target_video.exists():
            self.send_error_json("Kaynak video dosyası mevcut değil", 404)
            return

        if target_video.suffix.lower() != ".avi":
            self.send_error_json("Yalnızca .avi uzantılı dosyalar MP4'e dönüştürülebilir", 400)
            return

        meta = srv.get_job_meta(job_id) if job_id else None
        target_fps = int(body.get("fps") or (meta.get("fps") if meta else 24) or 24)
        mp4_path = target_video.with_suffix(".mp4")
        ok, out_path, err = srv.convert_avi_to_mp4(target_video, mp4_path, target_fps=target_fps)
        if not ok or not out_path or not out_path.exists():
            self.send_error_json(f"Dönüştürme başarısız: {err}", 500)
            return

        # Compute relative URL
        try:
            rel = out_path.relative_to(srv.RUNS_DIR).as_posix()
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
    # Media Serving (/media/<path>) with HTTP Range (RFC 7233)
    # -----------------------------------------------------------------------
    def handle_serve_media(self, raw_path: str):
        decoded = urllib.parse.unquote(raw_path)

        # Normalize prefix: allow both /media/runs/... and /media/girdi/...
        # Also map /media/studio_jobs/... to /media/runs/studio_jobs/...
        if decoded.startswith("studio_jobs/"):
            target_path = srv.RUNS_DIR / decoded
        elif decoded.startswith("runs/"):
            target_path = srv.RUNS_DIR / decoded[len("runs/") :]
        elif decoded.startswith("girdi/"):
            target_path = srv.GIRDI_DIR / decoded[len("girdi/") :]
        else:
            # Default check in runs then girdi
            cand_runs = srv.RUNS_DIR / decoded
            cand_girdi = srv.GIRDI_DIR / decoded
            target_path = cand_runs if cand_runs.exists() else cand_girdi

        # Strict security validation
        if not srv.is_safe_subpath(target_path, [srv.RUNS_DIR, srv.GIRDI_DIR]):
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
            target = srv.STUDIO_DIR / "index.html"
        else:
            target = srv.STUDIO_DIR / rel

        if not srv.is_safe_subpath(target, [srv.STUDIO_DIR]):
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
        elif target.suffix.lower() == ".woff2":
            mime = "font/woff2"  # not in the Windows registry map mimetypes reads
        elif not mime:
            mime = "application/octet-stream"

        try:
            data = target.read_bytes()
            if target == srv.STUDIO_DIR / "index.html":
                # <!-- include partials/NAME.html --> lines (studio/sunucu/sayfa.py)
                data = srv.render_index_html(data, srv.STUDIO_DIR)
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
