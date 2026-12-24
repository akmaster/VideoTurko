# -*- coding: utf-8 -*-
"""
VideoTurko Studio — AI Seslendirme (TTS) & Ses Efekti (Foley SFX) API Modülü.
İzole <VT_ROOT>/.venv Python ortamında scripts/ses_uret.py'yi çalıştırır ve
üretilen sesleri FFmpeg ile videoya birleştirir.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import time
import uuid
import wave
from pathlib import Path
from typing import Any

CF = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0


def parse_dialogue_lines(raw_text: str, default_pitch: str = "natural") -> list[dict[str, str]]:
    """
    Parses dialogue text into sequential lines with designated speaker pitch.
    Recognizes tags like:
      [Erkek]: / Erkek: / [Man]: / [Male]: -> pitch="male"
      [Kadın]: / [Kadin]: / Kadın: / Kadin: / [Woman]: / [Female]: -> pitch="female"
      [Doğal]: / Doğal: / [Natural]: -> pitch="natural"
    """
    if not raw_text or not raw_text.strip():
        return []
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    if not lines:
        return []

    speaker_pattern = re.compile(
        r"^(?:\[(Erkek|Kad[ıi]n|Do[gğ]al|Male|Man|Female|Woman|Natural)\]\s*:?|(Erkek|Kad[ıi]n|Do[gğ]al|Male|Man|Female|Woman|Natural)\s*:)\s*(.+)$",
        re.IGNORECASE
    )

    parsed = []
    has_any_tag = False
    for line in lines:
        m = speaker_pattern.match(line)
        if m:
            has_any_tag = True
            tag = (m.group(1) or m.group(2) or "").lower()
            text = m.group(3).strip()
            if tag in ("erkek", "male", "man"):
                pitch = "male"
            elif tag in ("kadın", "kadin", "female", "woman"):
                pitch = "female"
            else:
                pitch = "natural"
            parsed.append({"pitch": pitch, "text": text})
        else:
            parsed.append({"pitch": default_pitch, "text": line})

    if not has_any_tag:
        # If no speaker tags at all, keep entire raw text as single entry to preserve phrasing
        return [{"pitch": default_pitch, "text": raw_text.strip()}]
    return parsed


def find_audio_venv_python(root_dir: Path) -> Path | None:
    """Returns <VT_ROOT>/.venv/Scripts/python.exe if present."""
    cand = root_dir / ".venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    return cand if cand.is_file() else None


def check_audio_ai_ready(root_dir: Path) -> dict[str, Any]:
    py = find_audio_venv_python(root_dir)
    script = root_dir / "scripts" / "ses_uret.py"
    return {
        "ready": bool(py and script.is_file()),
        "python_path": str(py) if py else None,
        "script_exists": script.is_file(),
    }


def _run_ses_uret(
    py_exe: Path,
    script_path: Path,
    mode: str,
    text: str,
    out_wav: Path,
    lang: str = "tr",
    duration: float = 5.0,
    tts_engine: str = "chatterbox",
    exaggeration: float = 0.5,
    ref_wav: Path | None = None,
) -> tuple[bool, str | None]:
    cmd = [
        str(py_exe.resolve()),
        str(script_path.resolve()),
        "--mode", mode,
        "--text", text,
        "--out", str(out_wav.resolve()),
        "--lang", lang,
        "--duration", f"{duration:.2f}",
        "--tts-engine", tts_engine,
        "--exaggeration", f"{exaggeration:.2f}",
    ]
    if ref_wav and ref_wav.is_file():
        cmd.extend(["--ref-wav", str(ref_wav.resolve())])
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600, env=env, creationflags=CF)
        if res.returncode == 0 and out_wav.is_file() and out_wav.stat().st_size > 200:
            return True, None
        return False, (res.stderr or res.stdout or f"kod {res.returncode}")[-400:].strip()
    except subprocess.TimeoutExpired:
        return False, "AI ses üretimi zaman aşımına uğradı (600 sn)."
    except Exception as e:
        return False, str(e)


def handle_get_audio_status(handler: Any, srv_mod: Any) -> None:
    st = check_audio_ai_ready(srv_mod.ROOT)
    handler.send_json({"success": True, **st})


def handle_post_audio_generate(handler: Any, srv_mod: Any) -> None:
    """POST /api/audio/generate: generates TTS and/or Foley SFX and muxes into video."""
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

    tts_text = str(body.get("tts_text") or "").strip()
    sfx_prompt = str(body.get("sfx_prompt") or "").strip()
    if not tts_text and not sfx_prompt:
        handler.send_error_json("Seslendirme metni (TTS) veya ses efekti tarifi (SFX) girilmelidir.", 400)
        return

    tts_lang = str(body.get("tts_lang") or "tr").strip().lower()
    if tts_lang not in ("tr", "en"):
        tts_lang = "tr"
    tts_engine = str(body.get("tts_engine") or "chatterbox").strip().lower()
    if tts_engine not in ("chatterbox", "mms"):
        tts_engine = "chatterbox"
    try:
        exaggeration = max(0.1, min(1.5, float(body.get("exaggeration", 0.5))))
    except (TypeError, ValueError):
        exaggeration = 0.5
    voice_pitch = str(body.get("voice_pitch") or "natural").strip().lower()
    if voice_pitch not in ("natural", "male", "female"):
        voice_pitch = "natural"
    ref_wav = None
    ref_raw = str(body.get("ref_audio_path") or "").strip()
    if ref_raw:
        ref_cand = srv_mod.resolve_media_path(ref_raw, [srv_mod.GIRDI_DIR, srv_mod.RUNS_DIR])
        if ref_cand and ref_cand.is_file():
            ref_wav = ref_cand
    mix_mode = str(body.get("mix_mode") or "replace").strip().lower()
    if mix_mode not in ("replace", "mix"):
        mix_mode = "replace"

    if srv_mod._is_gpu_busy_for_llm() or srv_mod._is_gpu_postprocess_busy():
        handler.send_error_json("GPU meşgul: Başka bir video üretimi veya AI işlemi devam ediyor.", 409)
        return

    py_exe = find_audio_venv_python(srv_mod.ROOT)
    script_path = srv_mod.ROOT / "scripts" / "ses_uret.py"
    if not py_exe or not script_path.is_file():
        handler.send_error_json("AI Ses ortamı (.venv) hazır değil.", 500)
        return

    ffmpeg_bin = srv_mod.find_ffmpeg()
    if not ffmpeg_bin:
        handler.send_error_json("FFmpeg bulunamadı.", 500)
        return

    dur, _ = srv_mod.get_video_info(cand)
    has_orig_audio = srv_mod.check_audio_stream(cand)
    out_name = f"voiced_{time.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}.mp4"
    out_path = srv_mod.ENHANCE_DIR / out_name
    is_async = bool(body.get("async", False))

    def _execute(progress_cb=None) -> tuple[bool, dict | None, str | None]:
        with tempfile.TemporaryDirectory(prefix="vt_aud_", ignore_cleanup_errors=True) as tmp_dir:
            tmp = Path(tmp_dir)
            tts_wav = tmp / "tts.wav"
            sfx_wav = tmp / "sfx.wav"

            if progress_cb:
                progress_cb({"percent": 10, "frame": 0, "total_frames": 0, "fps": 0.0, "speed": "-", "elapsed_sec": 1, "eta_sec": None, "message": "AI ses modeli hazırlanıyor..."})

            if tts_text:
                dialogue_segments = parse_dialogue_lines(tts_text, default_pitch=voice_pitch)
                if len(dialogue_segments) <= 1:
                    seg = dialogue_segments[0] if dialogue_segments else {"pitch": voice_pitch, "text": tts_text}
                    ok_t, err_t = _run_ses_uret(
                        py_exe, script_path, "tts", seg["text"], tts_wav,
                        lang=tts_lang, duration=dur or 5.0,
                        tts_engine=tts_engine, exaggeration=exaggeration, ref_wav=ref_wav,
                    )
                    if not ok_t:
                        return False, None, f"TTS hatası: {err_t}"
                    if seg["pitch"] in ("male", "female"):
                        pitched_wav = tmp / "tts_pitched.wav"
                        # Read actual WAV sample rate via wave module so 16kHz MMS-TTS isn't pitched at 24kHz
                        actual_sr = 24000
                        try:
                            with wave.open(str(tts_wav), "rb") as wf:
                                actual_sr = wf.getframerate() or 24000
                        except Exception:
                            pass
                        sr_factor = 0.84 if seg["pitch"] == "male" else 1.18
                        tempo_fix = 1.0 / sr_factor
                        p_cmd = [
                            ffmpeg_bin, "-y", "-i", str(tts_wav.resolve()),
                            "-af", f"asetrate={actual_sr}*{sr_factor:.4f},aresample={actual_sr},atempo={tempo_fix:.4f}",
                            str(pitched_wav.resolve()),
                        ]
                        pr = subprocess.run(p_cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, creationflags=CF)
                        if pr.returncode == 0 and pitched_wav.is_file():
                            tts_wav = pitched_wav
                else:
                    # Multi-speaker dialogue pipeline (FB-0082+)
                    line_wavs = []
                    for i, seg in enumerate(dialogue_segments):
                        if progress_cb:
                            pct = 15 + int((i / len(dialogue_segments)) * 35)
                            progress_cb({"percent": pct, "frame": 0, "total_frames": 0, "fps": 0.0, "speed": "-", "elapsed_sec": i * 3, "eta_sec": None, "message": f"Diyalog üretiliyor ({i+1}/{len(dialogue_segments)}): [{seg['pitch'].upper()}] {seg['text'][:24]}..."})
                        seg_raw = tmp / f"tts_seg_{i}_raw.wav"
                        ok_seg, err_seg = _run_ses_uret(
                            py_exe, script_path, "tts", seg["text"], seg_raw,
                            lang=tts_lang, duration=dur or 5.0,
                            tts_engine=tts_engine, exaggeration=exaggeration, ref_wav=ref_wav,
                        )
                        if not ok_seg:
                            return False, None, f"Diyalog hatası ({i+1}. satır): {err_seg}"

                        final_seg = seg_raw
                        if seg["pitch"] in ("male", "female"):
                            seg_pitched = tmp / f"tts_seg_{i}_pitched.wav"
                            actual_sr = 24000
                            try:
                                with wave.open(str(seg_raw), "rb") as wf:
                                    actual_sr = wf.getframerate() or 24000
                            except Exception:
                                pass
                            sr_factor = 0.84 if seg["pitch"] == "male" else 1.18
                            tempo_fix = 1.0 / sr_factor
                            p_cmd = [
                                ffmpeg_bin, "-y", "-i", str(seg_raw.resolve()),
                                "-af", f"asetrate={actual_sr}*{sr_factor:.4f},aresample={actual_sr},atempo={tempo_fix:.4f}",
                                str(seg_pitched.resolve()),
                            ]
                            pr = subprocess.run(p_cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, creationflags=CF)
                            if pr.returncode == 0 and seg_pitched.is_file():
                                final_seg = seg_pitched
                        line_wavs.append(final_seg)

                    # Concatenate all dialogue lines with FFmpeg concat filter
                    filter_inputs = []
                    filter_labels = []
                    for idx_lw, lw in enumerate(line_wavs):
                        filter_inputs.extend(["-i", str(lw.resolve())])
                        filter_labels.append(f"[{idx_lw}:a]")
                    concat_filter = f"{''.join(filter_labels)}concat=n={len(line_wavs)}:v=0:a=1[aout]"
                    c_cmd = [ffmpeg_bin, "-y"] + filter_inputs + ["-filter_complex", concat_filter, "-map", "[aout]", str(tts_wav.resolve())]
                    pr_c = subprocess.run(c_cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, creationflags=CF)
                    if pr_c.returncode != 0 or not tts_wav.is_file():
                        return False, None, f"Diyalog birleştirme hatası: {(pr_c.stderr or '')[-300:]}"

                if progress_cb:
                    progress_cb({"percent": 50, "frame": 0, "total_frames": 0, "fps": 0.0, "speed": "-", "elapsed_sec": 5, "eta_sec": None, "message": "Konuşma üretildi, efekt işleniyor..."})

            if sfx_prompt:
                ok_s, err_s = _run_ses_uret(py_exe, script_path, "sfx", sfx_prompt, sfx_wav, lang="en", duration=min(15.0, max(3.0, dur or 5.0)))
                if not ok_s:
                    return False, None, f"Ses efekti (SFX) hatası: {err_s}"
                if progress_cb:
                    progress_cb({"percent": 80, "frame": 0, "total_frames": 0, "fps": 0.0, "speed": "-", "elapsed_sec": 10, "eta_sec": 3, "message": "Sesler videoya birleştiriliyor..."})

            out_path.parent.mkdir(parents=True, exist_ok=True)
            cmd = [ffmpeg_bin, "-y", "-i", str(cand.resolve())]
            audio_inputs: list[tuple[int, str, float]] = []
            idx = 1
            if tts_text and tts_wav.is_file():
                cmd.extend(["-i", str(tts_wav.resolve())])
                audio_inputs.append((idx, "tts", 1.0))
                idx += 1
            if sfx_prompt and sfx_wav.is_file():
                cmd.extend(["-stream_loop", "-1", "-i", str(sfx_wav.resolve())])
                audio_inputs.append((idx, "sfx", 0.35 if tts_text else 0.9))
                idx += 1

            if mix_mode == "mix" and has_orig_audio:
                audio_inputs.append((0, "orig", 0.25))

            if len(audio_inputs) == 1:
                inp_i, _, vol = audio_inputs[0]
                cmd.extend(["-map", "0:v:0", "-map", f"{inp_i}:a:0", "-af", f"volume={vol}"])
            else:
                flt_parts = []
                mix_labels = []
                for inp_i, tag, vol in audio_inputs:
                    flt_parts.append(f"[{inp_i}:a]volume={vol}[a_{tag}]")
                    mix_labels.append(f"[a_{tag}]")
                flt_parts.append(f"{''.join(mix_labels)}amix=inputs={len(audio_inputs)}:duration=first:dropout_transition=2[aout]")
                cmd.extend(["-filter_complex", ";".join(flt_parts), "-map", "0:v:0", "-map", "[aout]"])

            cmd.extend(["-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out_path.resolve())])
            res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300, creationflags=CF)
            if res.returncode != 0 or not out_path.is_file():
                return False, None, f"FFmpeg ses birleştirme hatası: {(res.stderr or '')[-300:]}"

            rel = out_path.relative_to(srv_mod.RUNS_DIR).as_posix()
            return True, {
                "success": True,
                "url": f"/media/runs/{rel}",
                "output_path": str(out_path.relative_to(srv_mod.ROOT)),
                "filename": out_name,
                "file_size_bytes": out_path.stat().st_size,
            }, None

    if is_async:
        task_id = f"pp_{int(time.time())}_{uuid.uuid4().hex[:6]}"
        with srv_mod._postprocess_lock:
            srv_mod._postprocess_tasks[task_id] = {
                "task_id": task_id, "status": "running", "uses_gpu": True,
                "percent": 5, "frame": 0, "total_frames": 0, "fps": 0.0, "speed": "-",
                "elapsed_sec": 0, "eta_sec": None, "out_sec": 0.0, "duration_sec": dur,
                "message": "AI Seslendirme başlatılıyor...", "result": None, "error": None,
            }

        def _worker():
            def _cb(info):
                with srv_mod._postprocess_lock:
                    t = srv_mod._postprocess_tasks.get(task_id)
                    if t:
                        t.update(info)
            ok, res_d, err = _execute(_cb)
            with srv_mod._postprocess_lock:
                t = srv_mod._postprocess_tasks.get(task_id)
                if t:
                    if ok and res_d:
                        t["status"] = "done"
                        t["percent"] = 100
                        t["eta_sec"] = 0
                        t["result"] = res_d
                        t["message"] = "AI Seslendirme tamamlandı!"
                    else:
                        t["status"] = "error"
                        t["error"] = err or "Ses üretimi başarısız"

        srv_mod.surec.sonislem_baslat(task_id, _worker)
        handler.send_json({"success": True, "async": True, "task_id": task_id})
        return

    with srv_mod.surec.sonislem_kartta(True):
        ok, res_d, err = _execute()
    if not ok or not res_d:
        handler.send_error_json(err or "Ses üretimi başarısız", 500)
        return
    handler.send_json(res_d)
