"""ffmpeg video enhancement (upscale, sharpen, FPS interpolation and filters) used by
/api/enhance_video and /api/fps_boost.

Split out of studio/server.py. Shared state, constants and every server-level function are
reached through ``srv`` (studio.server, or __main__ when server.py runs directly); server.py
binds it at import time, so patches such as mock.patch.object(srv, "JOBS_DIR") reach this code.
"""

import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import time

from studio import postprocess_parallel

srv = None  # bound by studio/server.py at import time


def enhance_video(
    input_path: Path,
    output_path: Path,
    scale_mode: str = "1080p",
    target_fps: int = 60,
    sharpen: bool = True,
    mi_mode: str = "mci",
    denoise: bool = False,
    color_grade: bool = False,
    normalize_audio: bool = False,
    crf: int = 17,
    ai_upscale: bool = False,
    cas_sharpen: bool = False,
    deband: bool = False,
    deshake: bool = False,
    film_grain: bool = False,
    progress_cb=None,
) -> tuple[bool, Path | None, str | None]:
    """Upscales video using Lanczos interpolation, applies unsharp mask, and optionally interpolates FPS with FFmpeg minterpolate."""
    ffmpeg_bin = srv.find_ffmpeg()
    if not ffmpeg_bin:
        return False, None, "FFmpeg bulunamadı."
    if not input_path.is_file():
        return False, None, f"Girdi videosu bulunamadı: {input_path}"

    # High-quality MP4 input preference: If an AVI is passed, use its MP4 sibling or auto-convert at native duration
    if input_path.suffix.lower() == ".avi":
        sibling_mp4 = input_path.with_suffix(".mp4")
        if sibling_mp4.is_file():
            input_path = sibling_mp4
        else:
            job_file = input_path.parent / "job.json"
            job_fps = 24
            if job_file.is_file():
                try:
                    with open(job_file, "r", encoding="utf-8") as jf:
                        meta = json.load(jf)
                        job_fps = int(meta.get("fps", 24))
                except Exception:
                    pass
            ok_c, conv_p, _ = srv.convert_avi_to_mp4(input_path, sibling_mp4, target_fps=job_fps)
            if ok_c and conv_p and conv_p.is_file():
                input_path = conv_p

    output_path.parent.mkdir(parents=True, exist_ok=True)

    has_audio = srv.check_audio_stream(input_path)
    duration_sec, src_fps = srv.get_video_info(input_path)
    eff_fps = target_fps if (target_fps > 0 and target_fps != 24) else src_fps
    expected_frames = max(1, int(round(duration_sec * eff_fps))) if duration_sec > 0 else 0
    crf_val = max(12, min(28, int(crf)))

    # Optional AI Super-Resolution (Real-ESRGAN GPU) pre-pass when enabled
    ai_tmp_ctx = None
    try:
        if ai_upscale:
            ai_tmp_ctx = tempfile.TemporaryDirectory(prefix="vt_esr_stage_", ignore_cleanup_errors=True)
            esr_out = Path(ai_tmp_ctx.name) / "esr_upscaled.mp4"
            ok_esr, esr_path, err_esr = postprocess_parallel.run_realesrgan_gpu(
                root_dir=srv.ROOT,
                ffmpeg_bin=ffmpeg_bin,
                input_path=input_path,
                output_path=esr_out,
                src_fps=src_fps,
                duration_sec=duration_sec,
                has_audio=has_audio,
                scale_mode=scale_mode,
                crf_val=crf_val,
                progress_cb=progress_cb,
            )
            if not ok_esr or not esr_path:
                return False, None, err_esr or "Real-ESRGAN AI büyütme başarısız oldu."
            # If no FPS interpolation or extra FFmpeg filters requested, finish right away
            if (target_fps <= 0 or target_fps == 24) and not any([denoise, deband, deshake, color_grade, cas_sharpen, sharpen, film_grain, normalize_audio]):
                output_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(esr_path), str(output_path))
                return True, output_path, None
            input_path = esr_path
            scale_mode = "none"  # already upscaled by Real-ESRGAN

        vf_filters = []
        if deshake:
            vf_filters.append("deshake")
        if denoise:
            vf_filters.append("hqdn3d=1.5:1.5:6:6")
        if deband:
            vf_filters.append("gradfun=strength=1.2:radius=16")

        vf_post_filters = []
        if scale_mode == "1080p":
            vf_post_filters.append("scale='if(gt(iw,ih),1920,-2)':'if(gt(iw,ih),-2,1920)':flags=lanczos")
        elif scale_mode == "4k":
            vf_post_filters.append("scale='if(gt(iw,ih),3840,-2)':'if(gt(iw,ih),-2,3840)':flags=lanczos")
        elif scale_mode == "720p":
            vf_post_filters.append("scale='if(gt(iw,ih),1280,-2)':'if(gt(iw,ih),-2,1280)':flags=lanczos")

        if color_grade:
            vf_post_filters.append("eq=contrast=1.06:saturation=1.10")
        if cas_sharpen:
            vf_post_filters.append("cas=strength=0.45")
        elif sharpen:
            # Avoid double-sharpening halos when CAS is already active
            vf_post_filters.append("unsharp=5:5:0.8:3:3:0.4")
        if film_grain:
            vf_post_filters.append("noise=alls=4:allf=t")

        # RIFE v4.6 AI (GPU Vulkan)
        if target_fps > 0 and target_fps != 24 and mi_mode == "rife":
            pre_rife_filters = list(vf_filters) + vf_post_filters
            return postprocess_parallel.run_rife_gpu(
                root_dir=srv.ROOT,
                ffmpeg_bin=ffmpeg_bin,
                input_path=input_path,
                output_path=output_path,
                target_fps=target_fps,
                src_fps=src_fps,
                duration_sec=duration_sec,
                has_audio=has_audio,
                vf_post_filters=pre_rife_filters,
                normalize_audio=normalize_audio,
                crf_val=crf_val,
                progress_cb=progress_cb,
            )

        # Run motion interpolation at source resolution before upscaling to avoid 4K CPU timeouts
        if target_fps > 0 and target_fps != 24:
            if mi_mode == "mci":
                vf_filters.append(f"minterpolate=fps={target_fps}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1")
            elif mi_mode == "blend":
                vf_filters.append(f"minterpolate=fps={target_fps}:mi_mode=blend")
            else:
                vf_filters.append(f"framerate=fps={target_fps}")

        vf_filters.extend(vf_post_filters)
        vf_str = ",".join(vf_filters) if vf_filters else "null"

        # Use multi-core parallel segment processing for slow single-threaded MCI on videos >= 8s
        if target_fps > 0 and target_fps != 24 and mi_mode == "mci" and duration_sec >= 8.0:
            return postprocess_parallel.run_parallel_mci(
                ffmpeg_bin=ffmpeg_bin,
                input_path=input_path,
                output_path=output_path,
                vf_str=vf_str,
                duration_sec=duration_sec,
                expected_frames=expected_frames,
                has_audio=has_audio,
                normalize_audio=normalize_audio,
                crf_val=crf_val,
                progress_cb=progress_cb,
            )

        use_nvenc = (mi_mode == "framerate") and postprocess_parallel.has_nvenc(ffmpeg_bin)
        cmd = [
            ffmpeg_bin, "-y",
            "-i", str(input_path.resolve()),
            "-vf", vf_str,
        ]
        if use_nvenc:
            cmd.extend(["-c:v", "h264_nvenc", "-preset", "p4", "-cq", str(crf_val), "-pix_fmt", "yuv420p"])
        else:
            cmd.extend(["-c:v", "libx264", "-crf", str(crf_val), "-preset", "fast", "-pix_fmt", "yuv420p"])
        if has_audio:
            if normalize_audio:
                cmd.extend(["-af", "loudnorm=I=-16:TP=-1.5:LRA=11"])
            cmd.extend(["-c:a", "aac", "-b:a", "192k"])
        cmd.extend([
            "-movflags", "+faststart",
            "-progress", "pipe:1",
            "-nostats",
            str(output_path.resolve())
        ])

        t0 = time.time()
        stderr_lines: list[str] = []
        timed_out = False
        proc = None

        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                creationflags=srv.CF,
            )

            def _drain_stderr():
                if not proc or not proc.stderr:
                    return
                for line in proc.stderr:
                    stderr_lines.append(line)
                    if len(stderr_lines) > 80:
                        stderr_lines.pop(0)

            t_err = threading.Thread(target=_drain_stderr, daemon=True)
            t_err.start()

            cur_frame = 0
            cur_fps = 0.0
            cur_speed = ""
            out_us = 0

            if proc.stdout:
                for raw_line in proc.stdout:
                    if time.time() - t0 > 3600:
                        timed_out = True
                        proc.kill()
                        break
                    line = raw_line.strip()
                    if "=" not in line:
                        continue
                    k, v = line.split("=", 1)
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
                            val = int(v)
                            out_us = val
                        except ValueError:
                            pass
                    elif k == "progress":
                        elapsed = max(0.1, time.time() - t0)
                        out_sec = out_us / 1_000_000.0 if out_us > 0 else 0.0
                        pct = 1
                        if duration_sec > 0 and out_sec > 0:
                            pct = min(99, max(1, int(round((out_sec / duration_sec) * 100))))
                        elif expected_frames > 0 and cur_frame > 0:
                            pct = min(99, max(1, int(round((cur_frame / expected_frames) * 100))))

                        eta_sec = None
                        if duration_sec > 0 and out_sec > 0.2:
                            rem_video = max(0.0, duration_sec - out_sec)
                            eta_sec = max(0, int(round(rem_video * (elapsed / out_sec))))
                        elif expected_frames > 0 and cur_frame > 5:
                            rem_frames = max(0, expected_frames - cur_frame)
                            eta_sec = max(0, int(round(rem_frames * (elapsed / cur_frame))))

                        if progress_cb:
                            progress_cb({
                                "percent": 100 if v == "end" else pct,
                                "frame": cur_frame,
                                "total_frames": expected_frames,
                                "fps": cur_fps,
                                "speed": cur_speed,
                                "elapsed_sec": int(elapsed),
                                "eta_sec": 0 if v == "end" else eta_sec,
                                "out_sec": round(out_sec, 1),
                                "duration_sec": round(duration_sec, 1),
                            })

            rc = proc.wait(timeout=30)
            t_err.join(timeout=2)

            if timed_out:
                return False, None, "Kalite yükseltme işlemi zaman aşımına uğradı (3600 sn). Uzun videolarda daha hızlı sonuç için 'Hızlı Karışım (Blend)' modunu seçebilirsiniz."
            if rc == 0 and output_path.exists() and output_path.stat().st_size > 500:
                return True, output_path, None
            err_msg = "".join(stderr_lines)[-500:].strip() if stderr_lines else f"Çıkış kodu {rc}"
            return False, None, f"FFmpeg kalite yükseltme hatası: {err_msg}"
        except subprocess.TimeoutExpired:
            if proc:
                proc.kill()
            return False, None, "Kalite yükseltme işlemi zaman aşımına uğradı (3600 sn). Uzun videolarda daha hızlı sonuç için 'Hızlı Karışım (Blend)' modunu seçebilirsiniz."
        except Exception as e:
            return False, None, str(e)
    finally:
        if ai_tmp_ctx:
            ai_tmp_ctx.cleanup()
