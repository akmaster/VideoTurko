"""ffmpeg helpers: locating ffmpeg, AVI to MP4, audio/video probing and clip stitching.

Split out of studio/server.py. Shared state, constants and every server-level function are
reached through ``srv`` (studio.server, or __main__ when server.py runs directly); server.py
binds it at import time, so patches such as mock.patch.object(srv, "JOBS_DIR") reach this code.
"""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

srv = None  # bound by studio/server.py at import time


def find_ffmpeg() -> str | None:
    """Finds ffmpeg binary in VT_FFMPEG, engine/bin, system PATH, or standard installation paths."""
    if "VT_FFMPEG" in os.environ and Path(os.environ["VT_FFMPEG"]).exists():
        return os.environ["VT_FFMPEG"]

    # Check engine bin
    engine_bin = srv.get_engine_dir()
    candidate = engine_bin / ("ffmpeg.exe" if sys.platform == "win32" else "ffmpeg")
    if candidate.exists():
        return str(candidate)

    # Check system PATH via shutil.which
    which_ff = shutil.which("ffmpeg")
    if which_ff:
        return which_ff

    # Check common standard locations on Windows
    if sys.platform == "win32":
        std_paths = [
            Path("C:/ffmpeg/bin/ffmpeg.exe"),
            Path("C:/Program Files/ffmpeg/bin/ffmpeg.exe"),
            Path("C:/ffmpeg/ffmpeg.exe"),
        ]
        for p in std_paths:
            if p.exists():
                return str(p)
    return None


def convert_avi_to_mp4(avi_path: Path, mp4_path: Path = None, target_fps: int = 24) -> tuple[bool, Path | None, str | None]:
    """
    Converts an AVI video to visually lossless H.264/AAC MP4 with web/mobile streaming optimization (+faststart).
    Supports target_fps (12, 16, 24, 30, 60) with accurate playback retiming and framerate adaptation.
    Returns (success, output_path, error_message).
    """
    if not avi_path.exists():
        return False, None, f"Kaynak AVI dosyası bulunamadı: {avi_path}"

    ffmpeg = srv.find_ffmpeg()
    if not ffmpeg:
        return False, None, "FFmpeg bulunamadı. Lütfen FFmpeg kurun veya VT_FFMPEG ortam değişkenini ayarlayın."

    if mp4_path is None:
        mp4_path = avi_path.with_suffix(".mp4")

    has_audio = srv.check_audio_stream(avi_path)

    try:
        fps_val = int(target_fps) if target_fps else 24
    except (ValueError, TypeError):
        fps_val = 24

    cmd = [
        ffmpeg,
        "-y",
        "-i", str(avi_path.resolve()),
    ]

    # Video & Audio filtering based on target_fps (MiniMax H3 AVI native output is 24 fps)
    # Audio duration and pitch are strictly preserved 1:1. Never apply artificial atempo or slow-down distortion.
    if fps_val in (30, 60):
        # Framerate boost / Motion interpolation (audio timing untouched 1:1)
        cmd.extend([
            "-filter:v", f"framerate=fps={fps_val}",
        ])
    elif fps_val != 24 and 1 <= fps_val <= 120:
        # Framerate adaptation without changing audio pitch/timing
        cmd.extend([
            "-filter:v", f"framerate=fps={fps_val}",
        ])

    cmd.extend([
        "-c:v", "libx264",
        "-crf", "17",
        "-preset", "fast",
        "-pix_fmt", "yuv420p",
    ])

    if has_audio:
        cmd.extend(["-c:a", "aac", "-b:a", "192k"])
    else:
        cmd.append("-an")

    cmd.extend([
        "-movflags", "+faststart",
        str(mp4_path.resolve())
    ])

    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=120, creationflags=srv.CF)
        if res.returncode == 0 and mp4_path.exists() and mp4_path.stat().st_size > 500:
            return True, mp4_path, None
        err_msg = res.stderr[-400:].strip() if res.stderr else f"Çıkış kodu {res.returncode}"
        return False, None, f"FFmpeg dönüştürme hatası: {err_msg}"
    except subprocess.TimeoutExpired:
        return False, None, "FFmpeg dönüştürme işlemi zaman aşımına uğradı (120 sn)."
    except Exception as e:
        return False, None, str(e)


def check_audio_stream(video_path: Path) -> bool:
    """Checks whether the given video file contains an audio stream using ffprobe."""
    ffmpeg_bin = srv.find_ffmpeg()
    if not ffmpeg_bin:
        return False
    ffprobe_bin = str(Path(ffmpeg_bin).parent / "ffprobe.exe")
    if not Path(ffprobe_bin).exists():
        ffprobe_bin = "ffprobe"
    try:
        res = subprocess.run(
            [ffprobe_bin, "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(video_path.resolve())],
            capture_output=True, text=True, timeout=10, creationflags=srv.CF
        )
        return "audio" in res.stdout
    except Exception:
        return False


def get_video_info(video_path: Path) -> tuple[float, float]:
    """Returns (duration_sec, fps) using ffprobe, or (0.0, 24.0) on failure."""
    ffmpeg_bin = srv.find_ffmpeg()
    if not ffmpeg_bin:
        return 0.0, 24.0
    ffprobe_bin = str(Path(ffmpeg_bin).parent / ("ffprobe.exe" if sys.platform == "win32" else "ffprobe"))
    if not Path(ffprobe_bin).exists():
        ffprobe_bin = "ffprobe"
    try:
        res = subprocess.run(
            [
                ffprobe_bin, "-v", "error",
                "-select_streams", "v:0",
                "-show_entries", "stream=r_frame_rate,duration:format=duration",
                "-of", "json",
                str(video_path.resolve()),
            ],
            capture_output=True, text=True, timeout=10, creationflags=srv.CF
        )
        if res.returncode != 0 or not res.stdout.strip():
            return 0.0, 24.0
        info = json.loads(res.stdout)
        dur = 0.0
        fps = 24.0
        streams = info.get("streams") or []
        if streams:
            st = streams[0]
            if st.get("duration"):
                dur = float(st["duration"])
            rate = str(st.get("r_frame_rate") or "")
            if "/" in rate:
                num, den = rate.split("/", 1)
                if float(den) > 0:
                    fps = float(num) / float(den)
            elif rate:
                fps = float(rate)
        if dur <= 0 and info.get("format", {}).get("duration"):
            dur = float(info["format"]["duration"])
        return max(0.0, dur), max(1.0, fps)
    except Exception:
        return 0.0, 24.0


def stitch_video_clips(clip_paths: list[Path], output_path: Path) -> tuple[bool, Path | None, str | None]:
    """Stitches multiple video clips into a single video file using FFmpeg filter_complex concat."""
    ffmpeg_bin = srv.find_ffmpeg()
    if not ffmpeg_bin:
        return False, None, "FFmpeg bulunamadı. Lütfen FFmpeg kurun veya VT_FFMPEG ortam değişkenini ayarlayın."

    if not clip_paths or len(clip_paths) < 2:
        return False, None, "En az 2 klip seçilmelidir."

    for cp in clip_paths:
        if not cp.is_file():
            return False, None, f"Klip dosyası bulunamadı: {cp.name}"

    output_path.parent.mkdir(parents=True, exist_ok=True)

    cmd = [ffmpeg_bin, "-y"]
    filter_parts = []
    concat_inputs = []

    has_audio_map = [srv.check_audio_stream(cp) for cp in clip_paths]
    all_have_audio = all(has_audio_map)

    for idx, cp in enumerate(clip_paths):
        cmd.extend(["-i", str(cp.resolve())])
        filter_parts.append(f"[{idx}:v]scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=24[v{idx}]")
        if all_have_audio:
            filter_parts.append(f"[{idx}:a]aformat=sample_rates=48000:channel_layouts=stereo[a{idx}]")
            concat_inputs.append(f"[v{idx}][a{idx}]")
        else:
            concat_inputs.append(f"[v{idx}]")

    n = len(clip_paths)
    if all_have_audio:
        concat_str = "".join(concat_inputs) + f"concat=n={n}:v=1:a=1[outv][outa]"
        filter_complex = ";".join(filter_parts) + ";" + concat_str
        cmd.extend([
            "-filter_complex", filter_complex,
            "-map", "[outv]",
            "-map", "[outa]",
            "-c:v", "libx264",
            "-crf", "17",
            "-preset", "fast",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            "-movflags", "+faststart",
            str(output_path.resolve())
        ])
    else:
        concat_str = "".join(concat_inputs) + f"concat=n={n}:v=1:a=0[outv]"
        filter_complex = ";".join(filter_parts) + ";" + concat_str
        cmd.extend([
            "-filter_complex", filter_complex,
            "-map", "[outv]",
            "-c:v", "libx264",
            "-crf", "17",
            "-preset", "fast",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            str(output_path.resolve())
        ])

    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=300, creationflags=srv.CF)
        if res.returncode == 0 and output_path.exists() and output_path.stat().st_size > 500:
            return True, output_path, None
        err_msg = res.stderr[-500:].strip() if res.stderr else f"Çıkış kodu {res.returncode}"
        return False, None, f"FFmpeg montaj hatası: {err_msg}"
    except subprocess.TimeoutExpired:
        return False, None, "Klip montajı zaman aşımına uğradı (300 sn)."
    except Exception as e:
        return False, None, str(e)
