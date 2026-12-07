# -*- coding: utf-8 -*-
"""
VideoTurko Studio — Merkezi Medya Düzenleyici (Trim, Crop, Hız, Ters Oynatma, Ses).
Sıfır ek paketle FFmpeg üzerinden post-prodüksiyon düzenlemelerini uygular.
"""

import base64
import json
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Callable

CF = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
ALLOWED_AUDIO_EXTS = {".mp3", ".wav", ".aac", ".m4a", ".ogg", ".flac"}


def edit_media_video(
    ffmpeg_bin: str,
    input_path: Path,
    output_path: Path,
    duration_sec: float,
    has_audio: bool,
    use_nvenc: bool = False,
    trim_start: float | None = None,
    trim_end: float | None = None,
    crop_aspect: str = "original",
    speed: float = 1.0,
    reverse: bool = False,
    audio_mode: str = "keep",
    custom_audio_path: Path | None = None,
    progress_cb: Callable[[dict], None] | None = None,
) -> tuple[bool, Path | None, str | None]:
    """Applies trim, aspect crop, speed, reverse, and audio operations via FFmpeg."""
    if not input_path.is_file():
        return False, None, f"Video bulunamadı: {input_path}"

    output_path.parent.mkdir(parents=True, exist_ok=True)
    t_start = max(0.0, float(trim_start)) if trim_start is not None else 0.0
    t_end = float(trim_end) if (trim_end is not None and float(trim_end) > t_start) else None
    eff_dur = (t_end - t_start) if t_end is not None else max(0.1, duration_sec - t_start)

    spd = float(speed or 1.0)
    if spd not in (0.5, 0.75, 1.0, 1.25, 1.5, 2.0):
        spd = max(0.5, min(2.0, spd))
    eff_dur = eff_dur / spd if spd > 0 else eff_dur

    vf_parts: list[str] = []
    if crop_aspect == "9:16":
        vf_parts.append("crop='trunc(min(iw,ih*9/16)/2)*2':'trunc(min(ih,iw*16/9)/2)*2'")
    elif crop_aspect == "1:1":
        vf_parts.append("crop='trunc(min(iw,ih)/2)*2':'trunc(min(iw,ih)/2)*2'")
    elif crop_aspect == "16:9":
        vf_parts.append("crop='trunc(min(iw,ih*16/9)/2)*2':'trunc(min(ih,iw*9/16)/2)*2'")

    if reverse:
        vf_parts.append("reverse")
    if abs(spd - 1.0) > 0.01:
        vf_parts.append(f"setpts={1.0 / spd:.4f}*PTS")

    vf_str = ",".join(vf_parts) if vf_parts else "null"

    cmd = [ffmpeg_bin, "-y"]
    if t_start > 0.01:
        cmd.extend(["-ss", f"{t_start:.3f}"])
    if t_end is not None:
        cmd.extend(["-to", f"{t_end:.3f}"])
    cmd.extend(["-i", str(input_path.resolve())])

    use_custom_audio = (audio_mode == "replace" and custom_audio_path and custom_audio_path.is_file())
    if use_custom_audio:
        cmd.extend(["-i", str(custom_audio_path.resolve())])

    cmd.extend(["-vf", vf_str])
    if use_nvenc:
        cmd.extend(["-c:v", "h264_nvenc", "-preset", "p4", "-cq", "17", "-pix_fmt", "yuv420p"])
    else:
        cmd.extend(["-c:v", "libx264", "-crf", "17", "-preset", "fast", "-pix_fmt", "yuv420p"])

    if audio_mode == "mute":
        cmd.append("-an")
    elif use_custom_audio:
        cmd.extend(["-map", "0:v:0", "-map", "1:a:0", "-c:a", "aac", "-b:a", "192k", "-shortest"])
    elif has_audio:
        af_parts: list[str] = []
        if reverse:
            af_parts.append("areverse")
        if abs(spd - 1.0) > 0.01:
            af_parts.append(f"atempo={spd:.4f}")
        if af_parts:
            cmd.extend(["-af", ",".join(af_parts)])
        cmd.extend(["-c:a", "aac", "-b:a", "192k"])
    else:
        cmd.append("-an")

    cmd.extend(["-movflags", "+faststart", "-progress", "pipe:1", "-nostats", str(output_path.resolve())])

    t0 = time.time()
    stderr_lines: list[str] = []
    proc = None
    try:
        proc = subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace", bufsize=1, creationflags=CF
        )

        def _drain():
            if not proc or not proc.stderr:
                return
            for ln in proc.stderr:
                stderr_lines.append(ln)
                if len(stderr_lines) > 50:
                    stderr_lines.pop(0)

        te = threading.Thread(target=_drain, daemon=True)
        te.start()
        cur_frame = 0
        cur_fps = 0.0
        cur_speed = ""
        out_us = 0

        if proc.stdout:
            for raw in proc.stdout:
                if time.time() - t0 > 1800:
                    proc.kill()
                    return False, None, "Düzenleme işlemi zaman aşımına uğradı (1800 sn)."
                ln = raw.strip()
                if "=" not in ln:
                    continue
                k, v = ln.split("=", 1)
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
                        out_us = int(v)
                    except ValueError:
                        pass
                elif k == "progress" and progress_cb:
                    elapsed = max(0.1, time.time() - t0)
                    out_sec = out_us / 1_000_000.0 if out_us > 0 else 0.0
                    pct = min(99, max(1, int(round((out_sec / max(0.1, eff_dur)) * 100)))) if out_sec > 0 else 5
                    eta = max(0, int(round((eff_dur - out_sec) * (elapsed / out_sec)))) if out_sec > 0.2 and eff_dur > out_sec else None
                    progress_cb({
                        "percent": 100 if v == "end" else pct,
                        "frame": cur_frame,
                        "total_frames": 0,
                        "fps": cur_fps,
                        "speed": cur_speed,
                        "elapsed_sec": int(elapsed),
                        "eta_sec": 0 if v == "end" else eta,
                        "out_sec": round(out_sec, 1),
                        "duration_sec": round(eff_dur, 1),
                    })

        rc = proc.wait(timeout=30)
        te.join(timeout=2)
        if rc == 0 and output_path.is_file() and output_path.stat().st_size > 200:
            return True, output_path, None
        return False, None, f"FFmpeg düzenleme hatası: {''.join(stderr_lines)[-400:].strip() or f'kod {rc}'}"
    except Exception as e:
        if proc:
            try:
                proc.kill()
            except Exception:
                pass
        return False, None, str(e)


def handle_upload_audio(handler: Any, srv_mod: Any) -> None:
    """Handles base64 audio upload into girdi/ for video audio replacement."""
    length = int(handler.headers.get("Content-Length", 0))
    if length <= 0 or length > 50_000_000:
        handler.send_error_json("Geçersiz ses dosyası boyutu (maks 50 MB)", 400)
        return
    try:
        body = json.loads(handler.rfile.read(length).decode("utf-8"))
    except Exception as e:
        handler.send_error_json(f"JSON çözümlenemedi: {e}", 400)
        return

    fname = Path(str(body.get("filename") or "audio.mp3")).name
    ext = Path(fname).suffix.lower()
    if ext not in ALLOWED_AUDIO_EXTS:
        handler.send_error_json(f"Desteklenmeyen ses formatı: {ext}", 400)
        return

    raw_b64 = str(body.get("data") or "")
    if "," in raw_b64:
        raw_b64 = raw_b64.split(",", 1)[1]
    try:
        raw_bytes = base64.b64decode(raw_b64)
    except Exception:
        handler.send_error_json("Ses verisi çözümlenemedi", 400)
        return

    srv_mod.GIRDI_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = f"audio_{time.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}{ext}"
    out_p = srv_mod.GIRDI_DIR / safe_name
    out_p.write_bytes(raw_bytes)
    handler.send_json({"success": True, "path": f"girdi/{safe_name}", "filename": safe_name})


def handle_post_media_edit(handler: Any, srv_mod: Any) -> None:
    """POST /api/media/edit handler supporting sync and async progress."""
    length = int(handler.headers.get("Content-Length", 0))
    if length <= 0 or length > 500000:
        handler.send_error_json("Geçersiz istek boyutu", 400)
        return
    try:
        body = json.loads(handler.rfile.read(length).decode("utf-8"))
    except Exception as e:
        handler.send_error_json(f"JSON çözümlenemedi: {e}", 400)
        return

    raw_path = str(body.get("video_path") or "").strip()
    cand = srv_mod.resolve_media_path(raw_path, [srv_mod.RUNS_DIR, srv_mod.GIRDI_DIR])
    if not cand or not cand.is_file():
        handler.send_error_json(f"Video dosyası bulunamadı veya geçersiz: {raw_path}", 400)
        return

    ffmpeg_bin = srv_mod.find_ffmpeg()
    if not ffmpeg_bin:
        handler.send_error_json("FFmpeg bulunamadı", 500)
        return

    trim_start = body.get("trim_start")
    trim_end = body.get("trim_end")
    crop_aspect = str(body.get("crop_aspect") or "original").strip()
    if crop_aspect not in ("original", "9:16", "1:1", "16:9"):
        crop_aspect = "original"
    try:
        speed = float(body.get("speed") or 1.0)
    except (TypeError, ValueError):
        speed = 1.0
    reverse = bool(body.get("reverse", False))
    audio_mode = str(body.get("audio_mode") or "keep").strip().lower()
    if audio_mode not in ("keep", "mute", "replace"):
        audio_mode = "keep"

    custom_audio = None
    if audio_mode == "replace":
        ap = str(body.get("audio_path") or "").strip()
        custom_audio = srv_mod.resolve_media_path(ap, [srv_mod.GIRDI_DIR, srv_mod.RUNS_DIR])
        if not custom_audio or not custom_audio.is_file():
            handler.send_error_json("Seçilen ses dosyası bulunamadı", 400)
            return

    dur, _ = srv_mod.get_video_info(cand)
    has_aud = srv_mod.check_audio_stream(cand)
    use_nvenc = srv_mod.postprocess_parallel.has_nvenc(ffmpeg_bin)
    out_name = f"edited_{time.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}.mp4"
    out_path = srv_mod.ENHANCE_DIR / out_name
    is_async = bool(body.get("async", False))

    def _build_res(res_p: Path) -> dict:
        rel = res_p.relative_to(srv_mod.RUNS_DIR).as_posix()
        return {
            "success": True,
            "url": f"/media/runs/{rel}",
            "output_path": str(res_p.relative_to(srv_mod.ROOT)),
            "filename": res_p.name,
            "file_size_bytes": res_p.stat().st_size,
        }

    if is_async:
        task_id = f"pp_{int(time.time())}_{uuid.uuid4().hex[:6]}"
        with srv_mod._postprocess_lock:
            srv_mod._postprocess_tasks[task_id] = {
                "task_id": task_id, "status": "running", "percent": 0,
                "frame": 0, "total_frames": 0, "fps": 0.0, "speed": "",
                "elapsed_sec": 0, "eta_sec": None, "out_sec": 0.0, "duration_sec": dur,
                "message": "Video düzenleme başlatılıyor...", "result": None, "error": None,
            }

        def _worker():
            def _cb(info: dict):
                with srv_mod._postprocess_lock:
                    t = srv_mod._postprocess_tasks.get(task_id)
                    if t:
                        t.update(info)
            ok, rp, err = edit_media_video(
                ffmpeg_bin, cand, out_path, dur, has_aud, use_nvenc,
                trim_start=trim_start, trim_end=trim_end, crop_aspect=crop_aspect,
                speed=speed, reverse=reverse, audio_mode=audio_mode,
                custom_audio_path=custom_audio, progress_cb=_cb,
            )
            with srv_mod._postprocess_lock:
                t = srv_mod._postprocess_tasks.get(task_id)
                if t:
                    if ok and rp:
                        t["status"] = "done"
                        t["percent"] = 100
                        t["eta_sec"] = 0
                        t["result"] = _build_res(rp)
                    else:
                        t["status"] = "error"
                        t["error"] = err or "Düzenleme başarısız"

        threading.Thread(target=_worker, daemon=True).start()
        handler.send_json({"success": True, "async": True, "task_id": task_id})
        return

    ok, rp, err = edit_media_video(
        ffmpeg_bin, cand, out_path, dur, has_aud, use_nvenc,
        trim_start=trim_start, trim_end=trim_end, crop_aspect=crop_aspect,
        speed=speed, reverse=reverse, audio_mode=audio_mode,
        custom_audio_path=custom_audio,
    )
    if not ok or not rp:
        handler.send_error_json(err or "Video düzenleme başarısız", 500)
        return
    handler.send_json(_build_res(rp))
