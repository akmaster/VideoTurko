# -*- coding: utf-8 -*-
"""
VideoTurko Studio — Çok Çekirdekli Paralel FFmpeg MCI İşleme Motoru.
Tek çekirdekli çalışan minterpolate (MCI) filtresini işlemci çekirdeklerine böler,
kare-kesin (frame-exact) segmentleri paralel işler ve orijinal sesle kayıpsız birleştirir.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Callable

CF = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
_NVENC_CACHE: dict[str, tuple[bool, float]] = {}
_NVENC_YOK_SN = 300.0        # a full card also refuses the encoder, so "no" is asked again after this long


def has_nvenc(ffmpeg_bin: str) -> bool:
    """True when h264_nvenc really encodes a frame on this machine (cached).

    "ffmpeg -encoders" lists it on every PC, also without an NVIDIA card or with an old driver; there each
    video that was saved with it failed.
    """
    bilinen = _NVENC_CACHE.get(ffmpeg_bin)
    if bilinen and (bilinen[0] or time.monotonic() - bilinen[1] < _NVENC_YOK_SN):
        return bilinen[0]
    try:
        ok = subprocess.run(
            [ffmpeg_bin, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=gray:s=640x384:r=24",
             "-frames:v", "1", "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "17", "-pix_fmt", "yuv420p", "-f", "null", "-"],
            stdin=subprocess.DEVNULL, capture_output=True, timeout=20, creationflags=CF,
        ).returncode == 0
    except (OSError, subprocess.SubprocessError):
        ok = False
    _NVENC_CACHE[ffmpeg_bin] = (ok, time.monotonic())
    return ok


def _kapat(proc: subprocess.Popen) -> None:
    """Ends the program when it still runs; left alone it would keep the graphics card and lock the temp folder."""
    if proc.poll() is None:
        proc.kill()
        proc.communicate()


def find_rife_paths(root_dir: Path) -> tuple[Path | None, Path | None]:
    """Returns (rife_exe, model_dir) inside <VT_ROOT>/engine/rife if installed."""
    rife_dir = root_dir / "engine" / "rife"
    exe = rife_dir / ("rife-ncnn-vulkan.exe" if sys.platform == "win32" else "rife-ncnn-vulkan")
    if not exe.is_file():
        return None, None
    for mname in ("rife-v4.6", "rife-v4", "rife-v2.3"):
        mdir = rife_dir / mname
        if mdir.is_dir():
            return exe, mdir
    return exe, None


def find_realesrgan_paths(root_dir: Path) -> tuple[Path | None, Path | None]:
    """Returns (realesrgan_exe, models_dir) inside <VT_ROOT>/engine/realesrgan if installed."""
    esr_dir = root_dir / "engine" / "realesrgan"
    exe = esr_dir / ("realesrgan-ncnn-vulkan.exe" if sys.platform == "win32" else "realesrgan-ncnn-vulkan")
    models = esr_dir / "models"
    if exe.is_file() and models.is_dir():
        return exe, models
    return None, None


def run_realesrgan_gpu(
    root_dir: Path,
    ffmpeg_bin: str,
    input_path: Path,
    output_path: Path,
    src_fps: float,
    duration_sec: float,
    has_audio: bool,
    scale_mode: str = "1080p",
    crf_val: int = 17,
    progress_cb: Callable[[dict], None] | None = None,
) -> tuple[bool, Path | None, str | None]:
    """Upscales and de-blurs video frames using Real-ESRGAN AI on GPU Vulkan."""
    exe, models_dir = find_realesrgan_paths(root_dir)
    if not exe or not models_dir:
        return False, None, "Real-ESRGAN AI motoru bulunamadı (engine/realesrgan/realesrgan-ncnn-vulkan.exe)."

    t0 = time.time()
    eff_fps = max(1.0, float(src_fps or 24.0))

    with tempfile.TemporaryDirectory(prefix="vt_esr_", ignore_cleanup_errors=True) as tmp_dir:
        tmp_path = Path(tmp_dir)
        in_dir = tmp_path / "in_frames"
        out_dir = tmp_path / "out_frames"
        in_dir.mkdir(parents=True, exist_ok=True)
        out_dir.mkdir(parents=True, exist_ok=True)

        if progress_cb:
            progress_cb({
                "percent": 2, "frame": 0, "total_frames": 0,
                "fps": 0.0, "speed": "-", "elapsed_sec": 0,
                "eta_sec": None, "out_sec": 0.0, "duration_sec": round(duration_sec, 1),
            })

        ext_cmd = [
            ffmpeg_bin, "-y", "-i", str(input_path.resolve()),
            "-qscale:v", "2", str((in_dir / "%08d.jpg").resolve()),
        ]
        res_ext = subprocess.run(ext_cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600, creationflags=CF)
        if res_ext.returncode != 0:
            return False, None, f"Kare ayrıştırma hatası: {(res_ext.stderr or '')[-300:]}"

        in_count = sum(1 for _ in in_dir.glob("*.jpg"))
        if in_count < 1:
            return False, None, "Real-ESRGAN için geçerli kare bulunamadı."

        # Detect source width via ffprobe to pick optimal AI model & scale (avoid 5K bottleneck on 720p+ inputs)
        src_w = 640
        ffprobe_bin = str(Path(ffmpeg_bin).parent / ("ffprobe.exe" if sys.platform == "win32" else "ffprobe"))
        if not Path(ffprobe_bin).exists():
            ffprobe_bin = "ffprobe"
        try:
            pr = subprocess.run(
                [ffprobe_bin, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width", "-of", "csv=p=0", str(input_path.resolve())],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=8, creationflags=CF
            )
            if pr.returncode == 0 and pr.stdout.strip().isdigit():
                src_w = int(pr.stdout.strip())
        except Exception:
            pass

        if scale_mode == "4k":
            ai_model = "realesrgan-x4plus" if src_w < 900 else "realesr-animevideov3"
            ai_scale = "4" if src_w < 900 else "3"
        elif src_w >= 900:
            # 720p/1080p inputs (e.g. stitched 1280x720): fast 2x de-blur & sharpen
            ai_model = "realesr-animevideov3"
            ai_scale = "2"
        elif scale_mode in ("720p", "none"):
            ai_model = "realesr-animevideov3"
            ai_scale = "2"
        else:
            # 640x384 -> 1080p: 3x (1920x1152) is ~10x faster than 4x and matches 1080p cleanly
            ai_model = "realesr-animevideov3"
            ai_scale = "3"

        esr_cmd = [
            str(exe.resolve()),
            "-i", str(in_dir.resolve()),
            "-o", str(out_dir.resolve()),
            "-n", ai_model,
            "-s", ai_scale,
            "-m", str(models_dir.resolve()),
            "-j", "2:4:4",
            "-f", "jpg",
        ]
        proc = subprocess.Popen(
            esr_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace", creationflags=CF
        )
        stop_watch = threading.Event()

        def _watch():
            while not stop_watch.is_set() and proc.poll() is None:
                try:
                    done_cnt = sum(1 for _ in out_dir.iterdir())
                except OSError:
                    done_cnt = 0
                elapsed = max(0.1, time.time() - t0)
                pct = min(90, max(4, int(round((done_cnt / max(1, in_count)) * 86)) + 4))
                fps_spd = round(done_cnt / elapsed, 1) if done_cnt > 0 else 0.0
                eta = int(round((in_count - done_cnt) * (elapsed / done_cnt))) if done_cnt > 4 else None
                out_sec = round((done_cnt / max(1, in_count)) * duration_sec, 1) if duration_sec > 0 else 0.0
                if progress_cb:
                    progress_cb({
                        "percent": pct,
                        "frame": done_cnt,
                        "total_frames": in_count,
                        "fps": fps_spd,
                        "speed": f"{round(out_sec / elapsed, 2)}x" if out_sec > 0 else "-",
                        "elapsed_sec": int(elapsed),
                        "eta_sec": eta,
                        "out_sec": out_sec,
                        "duration_sec": round(duration_sec, 1),
                    })
                stop_watch.wait(0.5)

        wt = threading.Thread(target=_watch, daemon=True)
        wt.start()
        try:
            _, e_err = proc.communicate(timeout=3600)
        except subprocess.TimeoutExpired:
            return False, None, "Real-ESRGAN 60 dakikada bitmedi, durduruldu. Videoyu kısaltıp yeniden deneyin."
        finally:
            _kapat(proc)
            stop_watch.set()
            wt.join(timeout=2)

        if proc.returncode != 0:
            return False, None, f"Real-ESRGAN GPU hatası (kod {proc.returncode}): {(e_err or '')[-300:]}"

        output_path.parent.mkdir(parents=True, exist_ok=True)
        use_nvenc = has_nvenc(ffmpeg_bin)
        mux_cmd = [
            ffmpeg_bin, "-y",
            "-framerate", f"{eff_fps:.4f}",
            "-i", str((out_dir / "%08d.jpg").resolve()),
        ]
        if has_audio:
            mux_cmd.extend(["-i", str(input_path.resolve()), "-map", "0:v:0", "-map", "1:a?"])

        # Fit 4x AI output cleanly to requested target resolution
        if scale_mode == "1080p":
            mux_cmd.extend(["-vf", "scale='if(gt(iw,ih),1920,-2)':'if(gt(iw,ih),-2,1920)':flags=lanczos"])
        elif scale_mode == "720p":
            mux_cmd.extend(["-vf", "scale='if(gt(iw,ih),1280,-2)':'if(gt(iw,ih),-2,1280)':flags=lanczos"])
        elif scale_mode == "4k":
            mux_cmd.extend(["-vf", "scale='if(gt(iw,ih),3840,-2)':'if(gt(iw,ih),-2,3840)':flags=lanczos"])

        if use_nvenc:
            mux_cmd.extend(["-c:v", "h264_nvenc", "-preset", "p4", "-cq", str(crf_val), "-pix_fmt", "yuv420p"])
        else:
            mux_cmd.extend(["-c:v", "libx264", "-crf", str(crf_val), "-preset", "fast", "-pix_fmt", "yuv420p"])
        if has_audio:
            mux_cmd.extend(["-c:a", "aac", "-b:a", "192k"])
        mux_cmd.extend(["-shortest", "-movflags", "+faststart", str(output_path.resolve())])

        res_mux = subprocess.run(mux_cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600, creationflags=CF)
        if res_mux.returncode == 0 and output_path.is_file() and output_path.stat().st_size > 500:
            return True, output_path, None
        return False, None, f"Real-ESRGAN birleştirme hatası: {(res_mux.stderr or '')[-300:]}"


def run_rife_gpu(
    root_dir: Path,
    ffmpeg_bin: str,
    input_path: Path,
    output_path: Path,
    target_fps: int,
    src_fps: float,
    duration_sec: float,
    has_audio: bool,
    vf_post_filters: list[str],
    normalize_audio: bool = False,
    crf_val: int = 17,
    progress_cb: Callable[[dict], None] | None = None,
) -> tuple[bool, Path | None, str | None]:
    """Runs RIFE ncnn-vulkan on GPU for AI frame interpolation and muxes with NVENC/x264."""
    rife_exe, model_dir = find_rife_paths(root_dir)
    if not rife_exe or not model_dir:
        return False, None, "RIFE AI motoru bulunamadı (engine/rife/rife-ncnn-vulkan.exe)."

    t0 = time.time()
    eff_src_fps = max(1.0, float(src_fps or 24.0))
    eff_target_fps = max(24, int(target_fps or 60))

    with tempfile.TemporaryDirectory(prefix="vt_rife_", ignore_cleanup_errors=True) as tmp_dir:
        tmp_path = Path(tmp_dir)
        in_dir = tmp_path / "in_frames"
        out_dir = tmp_path / "out_frames"
        in_dir.mkdir(parents=True, exist_ok=True)
        out_dir.mkdir(parents=True, exist_ok=True)

        if progress_cb:
            progress_cb({
                "percent": 3, "frame": 0, "total_frames": 0,
                "fps": 0.0, "speed": "-", "elapsed_sec": 0,
                "eta_sec": None, "out_sec": 0.0, "duration_sec": round(duration_sec, 1),
            })

        # 1. Extract source frames as high-quality JPG for fast disk I/O
        ext_cmd = [
            ffmpeg_bin, "-y", "-i", str(input_path.resolve()),
            "-qscale:v", "2", str((in_dir / "%08d.jpg").resolve()),
        ]
        res_ext = subprocess.run(ext_cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600, creationflags=CF)
        if res_ext.returncode != 0:
            return False, None, f"Kare ayrıştırma hatası: {(res_ext.stderr or '')[-300:]}"

        in_frames = sorted(in_dir.glob("*.jpg"))
        in_count = len(in_frames)
        if in_count < 2:
            return False, None, "RIFE için en az 2 kare gereklidir."

        ratio = max(2.0, eff_target_fps / eff_src_fps)
        out_count = max(in_count * 2, int(round(in_count * ratio)))

        # 2. Run RIFE ncnn-vulkan on GPU with live directory progress watcher
        rife_cmd = [
            str(rife_exe.resolve()),
            "-i", str(in_dir.resolve()),
            "-o", str(out_dir.resolve()),
            "-n", str(out_count),
            "-m", str(model_dir.resolve()),
            "-j", "2:4:4",
            "-f", "%08d.jpg",
        ]
        proc = subprocess.Popen(
            rife_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace", creationflags=CF
        )

        stop_watch = threading.Event()

        def _watch():
            while not stop_watch.is_set() and proc.poll() is None:
                try:
                    done_cnt = sum(1 for _ in out_dir.iterdir())
                except OSError:
                    done_cnt = 0
                elapsed = max(0.1, time.time() - t0)
                pct = min(92, max(5, int(round((done_cnt / max(1, out_count)) * 88)) + 4))
                fps_spd = round(done_cnt / elapsed, 1) if done_cnt > 0 else 0.0
                eta = int(round((out_count - done_cnt) * (elapsed / done_cnt))) if done_cnt > 8 else None
                out_sec = round((done_cnt / max(1, out_count)) * duration_sec, 1) if duration_sec > 0 else 0.0
                if progress_cb:
                    progress_cb({
                        "percent": pct,
                        "frame": done_cnt,
                        "total_frames": out_count,
                        "fps": fps_spd,
                        "speed": f"{round(out_sec / elapsed, 2)}x" if out_sec > 0 else "-",
                        "elapsed_sec": int(elapsed),
                        "eta_sec": eta,
                        "out_sec": out_sec,
                        "duration_sec": round(duration_sec, 1),
                    })
                stop_watch.wait(0.5)

        wt = threading.Thread(target=_watch, daemon=True)
        wt.start()
        try:
            _, r_err = proc.communicate(timeout=3600)
        except subprocess.TimeoutExpired:
            return False, None, "RIFE 60 dakikada bitmedi, durduruldu. Videoyu kısaltıp yeniden deneyin."
        finally:
            _kapat(proc)
            stop_watch.set()
            wt.join(timeout=2)

        if proc.returncode != 0:
            return False, None, f"RIFE GPU hatası (kod {proc.returncode}): {(r_err or '')[-300:]}"

        # 3. Mux interpolated frames + optional upscale/sharpen + original audio using NVENC or x264
        output_path.parent.mkdir(parents=True, exist_ok=True)
        use_nvenc = has_nvenc(ffmpeg_bin)
        mux_cmd = [
            ffmpeg_bin, "-y",
            "-framerate", str(eff_target_fps),
            "-i", str((out_dir / "%08d.jpg").resolve()),
        ]
        if has_audio:
            mux_cmd.extend(["-i", str(input_path.resolve()), "-map", "0:v:0", "-map", "1:a?"])
        if vf_post_filters:
            mux_cmd.extend(["-vf", ",".join(vf_post_filters)])

        if use_nvenc:
            mux_cmd.extend(["-c:v", "h264_nvenc", "-preset", "p4", "-cq", str(crf_val), "-pix_fmt", "yuv420p"])
        else:
            mux_cmd.extend(["-c:v", "libx264", "-crf", str(crf_val), "-preset", "fast", "-pix_fmt", "yuv420p"])

        if has_audio:
            if normalize_audio:
                mux_cmd.extend(["-af", "loudnorm=I=-16:TP=-1.5:LRA=11"])
            mux_cmd.extend(["-c:a", "aac", "-b:a", "192k"])
        mux_cmd.extend(["-shortest", "-movflags", "+faststart", str(output_path.resolve())])

        res_mux = subprocess.run(mux_cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600, creationflags=CF)
        if res_mux.returncode == 0 and output_path.is_file() and output_path.stat().st_size > 500:
            if progress_cb:
                progress_cb({
                    "percent": 100, "frame": out_count, "total_frames": out_count,
                    "fps": round(out_count / max(0.1, time.time() - t0), 1),
                    "speed": "-", "elapsed_sec": int(time.time() - t0), "eta_sec": 0,
                    "out_sec": round(duration_sec, 1), "duration_sec": round(duration_sec, 1),
                })
            return True, output_path, None
        return False, None, f"RIFE birleştirme hatası: {(res_mux.stderr or '')[-300:]}"


def run_parallel_mci(
    ffmpeg_bin: str,
    input_path: Path,
    output_path: Path,
    vf_str: str,
    duration_sec: float,
    expected_frames: int,
    has_audio: bool,
    normalize_audio: bool = False,
    crf_val: int = 17,
    progress_cb: Callable[[dict], None] | None = None,
) -> tuple[bool, Path | None, str | None]:
    """Splits video into frame-exact time segments, runs MCI in parallel, and muxes with original audio."""
    cpu_cnt = os.cpu_count() or 4
    workers = min(8, max(2, cpu_cnt // 3))
    workers = min(workers, max(2, int(duration_sec // 2.0)))
    if workers < 2:
        workers = 2

    seg_dur = duration_sec / workers
    t0 = time.time()
    stats_lock = threading.Lock()
    seg_stats: dict[int, dict] = {
        i: {"frame": 0, "fps": 0.0, "out_sec": 0.0, "done": False}
        for i in range(workers)
    }
    last_cb_time = [0.0]

    def _emit_progress(force_done: bool = False) -> None:
        if not progress_cb:
            return
        now = time.time()
        if not force_done and (now - last_cb_time[0]) < 0.4:
            return
        last_cb_time[0] = now
        with stats_lock:
            tot_frame = sum(s["frame"] for s in seg_stats.values())
            tot_out = sum(s["out_sec"] for s in seg_stats.values())
            tot_fps = round(sum(s["fps"] for s in seg_stats.values() if not s["done"]), 1)
            if tot_fps <= 0:
                tot_fps = round(sum(s["fps"] for s in seg_stats.values()), 1)

        elapsed = max(0.1, now - t0)
        if force_done:
            pct = 100
            eta_sec = 0
        else:
            if duration_sec > 0 and tot_out > 0:
                pct = min(98, max(1, int(round((tot_out / duration_sec) * 100))))
            elif expected_frames > 0 and tot_frame > 0:
                pct = min(98, max(1, int(round((tot_frame / expected_frames) * 100))))
            else:
                pct = 1

            eta_sec = None
            if duration_sec > 0 and tot_out > 0.3:
                rem = max(0.0, duration_sec - tot_out)
                eta_sec = max(0, int(round(rem * (elapsed / tot_out))))
            elif expected_frames > 0 and tot_frame > 10:
                rem_f = max(0, expected_frames - tot_frame)
                eta_sec = max(0, int(round(rem_f * (elapsed / tot_frame))))

        speed_val = f"{round(tot_out / elapsed, 2)}x" if elapsed > 0 and tot_out > 0 else "-"
        progress_cb({
            "percent": pct,
            "frame": tot_frame,
            "total_frames": expected_frames,
            "fps": tot_fps,
            "speed": speed_val,
            "elapsed_sec": int(elapsed),
            "eta_sec": eta_sec,
            "out_sec": round(min(duration_sec, tot_out), 1),
            "duration_sec": round(duration_sec, 1),
        })

    def _run_segment(idx: int, seg_path: Path) -> tuple[int, bool, str | None]:
        start_t = idx * seg_dur
        if idx == workers - 1:
            trim_f = f"trim=start={start_t:.6f},setpts=PTS-STARTPTS"
        else:
            end_t = (idx + 1) * seg_dur
            trim_f = f"trim=start={start_t:.6f}:end={end_t:.6f},setpts=PTS-STARTPTS"

        seg_vf = f"{trim_f},{vf_str}" if vf_str and vf_str != "null" else trim_f
        cmd = [
            ffmpeg_bin, "-y",
            "-i", str(input_path.resolve()),
            "-an",
            "-vf", seg_vf,
            "-c:v", "libx264",
            "-crf", str(crf_val),
            "-preset", "fast",
            "-threads", "2",
            "-pix_fmt", "yuv420p",
            "-progress", "pipe:1",
            "-nostats",
            str(seg_path.resolve()),
        ]
        stderr_tail: list[str] = []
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
                creationflags=CF,
            )

            def _drain():
                if not proc or not proc.stderr:
                    return
                for ln in proc.stderr:
                    stderr_tail.append(ln)
                    if len(stderr_tail) > 40:
                        stderr_tail.pop(0)

            te = threading.Thread(target=_drain, daemon=True)
            te.start()

            if proc.stdout:
                for raw in proc.stdout:
                    if time.time() - t0 > 3600:
                        proc.kill()
                        return idx, False, "Paralel MCI zaman aşımına uğradı (3600 sn)."
                    ln = raw.strip()
                    if "=" not in ln:
                        continue
                    k, v = ln.split("=", 1)
                    with stats_lock:
                        st = seg_stats[idx]
                        if k == "frame":
                            try:
                                st["frame"] = int(v)
                            except ValueError:
                                pass
                        elif k == "fps":
                            try:
                                st["fps"] = float(v)
                            except ValueError:
                                pass
                        elif k in ("out_time_us", "out_time_ms"):
                            try:
                                st["out_sec"] = int(v) / 1_000_000.0
                            except ValueError:
                                pass
                        elif k == "progress":
                            if v == "end":
                                st["done"] = True
                    if k == "progress":
                        _emit_progress(False)

            rc = proc.wait(timeout=30)
            te.join(timeout=2)
            if rc == 0 and seg_path.is_file() and seg_path.stat().st_size > 200:
                return idx, True, None
            return idx, False, "".join(stderr_tail)[-300:].strip() or f"Segment {idx} kod {rc}"
        except Exception as e:
            if proc:
                try:
                    proc.kill()
                except Exception:
                    pass
            return idx, False, str(e)

    with tempfile.TemporaryDirectory(prefix="vt_mci_", ignore_cleanup_errors=True) as tmp_dir:
        tmp_path = Path(tmp_dir)
        seg_files = [tmp_path / f"seg_{i:02d}.mp4" for i in range(workers)]

        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = [pool.submit(_run_segment, i, seg_files[i]) for i in range(workers)]
            for fut in as_completed(futs):
                _, ok, err = fut.result()
                if not ok:
                    return False, None, f"Paralel FFmpeg hatası: {err}"

        concat_txt = tmp_path / "concat_list.txt"
        lines = [f"file '{sf.resolve().as_posix()}'" for sf in seg_files]
        concat_txt.write_text("\n".join(lines), encoding="utf-8")

        output_path.parent.mkdir(parents=True, exist_ok=True)
        mux_cmd = [
            ffmpeg_bin, "-y",
            "-f", "concat", "-safe", "0", "-i", str(concat_txt.resolve()),
            "-i", str(input_path.resolve()),
            "-map", "0:v:0",
        ]
        if has_audio:
            mux_cmd.extend(["-map", "1:a?"])
            if normalize_audio:
                mux_cmd.extend(["-af", "loudnorm=I=-16:TP=-1.5:LRA=11"])
            mux_cmd.extend(["-c:a", "aac", "-b:a", "192k"])
        mux_cmd.extend([
            "-c:v", "copy",
            "-movflags", "+faststart",
            str(output_path.resolve()),
        ])
        res = subprocess.run(mux_cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300, creationflags=CF)
        if res.returncode == 0 and output_path.is_file() and output_path.stat().st_size > 500:
            _emit_progress(force_done=True)
            return True, output_path, None
        return False, None, f"Birleştirme hatası: {(res.stderr or '')[-400:].strip()}"
