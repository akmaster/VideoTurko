"""MuseTalk v1.5 dudak senkronizasyonu (lip-sync) calistiricisi. VideoTurko MCP araclari ve Studio sunucusu
(studio/series_voice_job.py) ayni dosyayi kullanir; yalniz standart kutuphane."""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import uuid
from pathlib import Path

IS_WIN = sys.platform == "win32"
CF = getattr(subprocess, "CREATE_NO_WINDOW", 0)
VIDEO_EXT = {".mp4", ".avi", ".mov", ".mkv", ".webm"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
AUDIO_EXT = {".mp3", ".wav", ".aac", ".m4a", ".ogg", ".flac"}

REQUIRED_MODELS = (
    "musetalkV15/musetalk.json",
    "musetalkV15/unet.pth",
    "sd-vae/config.json",
    "sd-vae/diffusion_pytorch_model.bin",
    "whisper/config.json",
    "whisper/pytorch_model.bin",
    "whisper/preprocessor_config.json",
    "dwpose/dw-ll_ucoco_384.pth",
    "syncnet/latentsync_syncnet.pt",
    "face-parse-bisent/79999_iter.pth",
    "face-parse-bisent/resnet18-5c106cde.pth",
)

CAPABILITIES = {
    "inputs": {"video": sorted(VIDEO_EXT), "portrait_image": sorted(IMAGE_EXT), "audio": sorted(AUDIO_EXT)},
    "versions": ["v15", "v1"],
    "parsing_modes": {"jaw": "Cene ve dudak cevresini yumusak karistirir (varsayilan)", "raw": "Ham maske birlestirme"},
    "controls": {
        "bbox_shift": "Yuz kirpma kutusunu dikey kaydirir (-30..30 piksel)",
        "extra_margin": "v1.5 cene alt boslugu (0..40 piksel)",
        "left_cheek_width": "Sol yanak maske genisligi (20..160)",
        "right_cheek_width": "Sag yanak maske genisligi (20..160)",
        "fps": "Portre fotograf girdileri icin hedef FPS (15..60)",
        "batch_size": "GPU yigin boyutu (1..32; dusuk VRAM icin 4-8)",
        "audio_padding_left": "Sol ses baglam penceresi (0..10)",
        "audio_padding_right": "Sag ses baglam penceresi (0..10)",
        "use_float16": "FP16 cikarim (VRAM tasarrufu ve hiz)",
        "saved_coord": "Yuz koordinatlarini .pkl olarak kaydeder",
        "use_saved_coord": "Onceden kaydedilmis yuz koordinatlarini yeniden kullanir",
    },
    "batch_limit": 20,
}

STUDIO_HOLD = "studio_isi.json"      # runs/lipsync altinda; Studio bolum seslendirirken durur

_lock = threading.Lock()
_meta_lock = threading.Lock()        # meta.json "oku, degistir, yaz": iptal ile isin bitisi ayni ana denk gelebilir
_active = {"task_id": None, "proc": None}


def _dirs(root: Path):
    mt = root / "toolchain" / "MuseTalk"
    py = mt / ".venv" / ("Scripts/python.exe" if IS_WIN else "bin/python")
    return mt, py, mt / "models", root / "runs" / "lipsync"


def _find_ffmpeg(root: Path) -> str:
    local = root / "engine" / "bin" / ("ffmpeg.exe" if IS_WIN else "ffmpeg")
    if local.is_file():
        return str(local.parent)
    found = shutil.which("ffmpeg")
    return str(Path(found).parent) if found else ""


def _pid_alive(pid: int | None) -> bool:
    if not pid or pid <= 0:
        return False
    if IS_WIN:
        # Cikti konsolun kod sayfasindadir; Turkce Windows'un "gorev yok" satiri cozulemeyip hata vermesin. Numara sonradan
        # baska bir programa gecmis olabilir: burada sorulan surecler hep Python'dur.
        r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", creationflags=CF)
        return "python" in (r.stdout or "").lower()
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _write_json(path: Path, data: dict):
    # Gecici ad her yazimda baskadir: isi iptal eden ile bittigini yazan is parcacigi ayni anda yazabilir.
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        for attempt in range(5):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:  # Windows: dosyayi o anda baska bir is parcacigi okuyor
                if attempt == 4:
                    raise
                time.sleep(0.1)
    finally:
        tmp.unlink(missing_ok=True)


def _read_json(path: Path) -> dict | None:
    for attempt in range(6):
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except PermissionError:  # Windows: dosya tam o anda degistiriliyor; "yok" degildir
            time.sleep(0.05 * (attempt + 1))
        except Exception:
            return None
    return None


def _rel(root: Path, p: Path) -> str:
    return p.resolve().relative_to(root.resolve()).as_posix()


def _cli_path(p: Path, cwd: Path) -> str:
    """MuseTalk yollari tirnaksiz kabuk komutuna yazar, OpenCV de Windows'ta ASCII disi yolu acamaz. Bosluk ya da
    Turkce harf iceren yol, calisma klasorune gore yazilir; digerleri oldugu gibi kalir."""
    if not re.search(r"[^A-Za-z0-9_.:/\\-]", str(p)):
        return str(p)
    try:
        goreli = os.path.relpath(p, cwd)
    except ValueError:  # baska surucu
        return str(p)
    return goreli


def running_task(root: Path) -> str:
    """Bu makinede, baska bir surecte baslatilmis olsa da su an calisan MuseTalk isi; yoksa bos."""
    results_root = _dirs(root)[3]
    if not results_root.is_dir():
        return ""
    for meta_path in results_root.glob("lip_*/meta.json"):
        meta = _read_json(meta_path) or {}
        yeni = time.time() - meta.get("started_ts", 0) < 6 * 3600     # eski kayittaki PID baska bir surece gecmis olabilir
        if meta.get("state") == "running" and yeni and _pid_alive(meta.get("pid")):
            return meta_path.parent.name
    return ""


def studio_hold(root: Path, on: bool) -> None:
    """Studio seslendirme boyunca karti kendine ayirir: konusma uretilirken ya da iki pencere yigini arasinda baska bir
    surec (MCP) MuseTalk baslatamaz. Ayni surecin baslattigi isleri etkilemez."""
    path = _dirs(root)[3] / STUDIO_HOLD
    if on:
        path.parent.mkdir(parents=True, exist_ok=True)
        _write_json(path, {"pid": os.getpid(), "started_ts": time.time()})
        return
    for _ in range(5):
        try:
            path.unlink(missing_ok=True)
            return
        except OSError:  # Windows: dosyayi o anda baska bir surec okuyor
            time.sleep(0.1)


def _held_by_studio(root: Path) -> bool:
    hold = _read_json(_dirs(root)[3] / STUDIO_HOLD) or {}
    yeni = time.time() - hold.get("started_ts", 0) < 6 * 3600         # cokmus bir Studio'dan kalan isaret sayilmaz
    return hold.get("pid") != os.getpid() and yeni and _pid_alive(hold.get("pid"))


def _yaml_quote(s: str) -> str:
    return '"' + s.replace("\\", "/").replace('"', '\\"') + '"'


def validate_params(bbox_shift=0, extra_margin=10, parsing_mode="jaw", left_cheek_width=90,
                    right_cheek_width=90, fps=24, batch_size=8, audio_padding_left=2,
                    audio_padding_right=2, version="v15") -> str | None:
    if version not in ("v15", "v1"):
        return "version 'v15' veya 'v1' olmali"
    if parsing_mode not in ("jaw", "raw"):
        return "parsing_mode 'jaw' veya 'raw' olmali"
    checks = [
        ("bbox_shift", bbox_shift, -30, 30),
        ("extra_margin", extra_margin, 0, 40),
        ("left_cheek_width", left_cheek_width, 20, 160),
        ("right_cheek_width", right_cheek_width, 20, 160),
        ("fps", fps, 15, 60),
        ("batch_size", batch_size, 1, 32),
        ("audio_padding_left", audio_padding_left, 0, 10),
        ("audio_padding_right", audio_padding_right, 0, 10),
    ]
    for name, val, lo, hi in checks:
        if not isinstance(val, int) or isinstance(val, bool) or val < lo or val > hi:
            return f"{name} {lo}..{hi} araliginda tam sayi olmali"
    return None


def check_status(root: Path, active_studio_busy: bool = False) -> dict:
    mt, py, models_dir, _ = _dirs(root)
    ffmpeg_dir = _find_ffmpeg(root)
    model_info = {}
    all_models = True
    for rel in REQUIRED_MODELS:
        p = models_dir / rel
        ok = p.is_file() and p.stat().st_size > 0
        if not ok:
            all_models = False
        model_info[rel] = {"ready": ok, "size_mb": round(p.stat().st_size / (1024 * 1024), 2) if ok else 0.0}
    with _lock:
        active_id = _active["task_id"]
    return {
        "ready": mt.is_dir() and py.is_file() and bool(ffmpeg_dir) and all_models,
        "venv_ready": py.is_file(),
        "ffmpeg_ready": bool(ffmpeg_dir),
        "models_ready": all_models,
        "models": model_info,
        "active_task_id": active_id,
        "gpu_busy_with_studio": active_studio_busy,
        "capabilities": CAPABILITIES,
    }


def _discover_outputs(task_dir: Path, root: Path, base_url: str | None) -> list[dict]:
    out = []
    for p in sorted(task_dir.rglob("*.mp4")):
        rel = _rel(root, p)
        item = {"path": rel, "filename": p.name, "size_bytes": p.stat().st_size, "url": f"/media/{urllib.parse.quote(rel)}"}
        if base_url:
            item["url_full"] = f"{base_url}{item['url']}"
        out.append(item)
    return out


def _tail(log_path: Path, n: int = 30) -> list[str]:
    if not log_path.is_file():
        return []
    lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    return lines[-n:]


def _finalize(task_dir: Path, proc: subprocess.Popen):
    rc = proc.wait()
    meta_path = task_dir / "meta.json"
    with _meta_lock:
        meta = _read_json(meta_path) or {}
        if meta.get("state") != "cancelled":
            has_mp4 = any(task_dir.rglob("*.mp4"))
            meta["state"] = "done" if (rc == 0 and has_mp4) else "failed"
        meta["exit_code"] = rc
        meta["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        _write_json(meta_path, meta)
    with _lock:
        if _active["proc"] is proc:
            _active["task_id"] = None
            _active["proc"] = None


def start_task(root: Path, tasks: list[dict], resolve_media_fn, studio_busy_fn, base_url_fn,
               extra_margin: int = 10, parsing_mode: str = "jaw", left_cheek_width: int = 90,
               right_cheek_width: int = 90, fps: int = 24, batch_size: int = 8,
               audio_padding_left: int = 2, audio_padding_right: int = 2,
               use_float16: bool = True, saved_coord: bool = False, use_saved_coord: bool = False,
               version: str = "v15", run_async: bool = True) -> dict:
    if not isinstance(tasks, list) or not (1 <= len(tasks) <= 20):
        return {"error": "tasks 1..20 elemanli liste olmali"}
    mt, py, models_dir, results_root = _dirs(root)
    if not py.is_file():
        return {"error": "MuseTalk .venv bulunamadi"}
    ffmpeg_dir = _find_ffmpeg(root)
    if not ffmpeg_dir:
        return {"error": "ffmpeg bulunamadi"}
    for rel in REQUIRED_MODELS:
        if not (models_dir / rel).is_file():
            return {"error": f"eksik MuseTalk modeli: {rel}"}

    err = validate_params(0, extra_margin, parsing_mode, left_cheek_width, right_cheek_width,
                          fps, batch_size, audio_padding_left, audio_padding_right, version)
    if err:
        return {"error": err}

    resolved_tasks = []
    for idx, item in enumerate(tasks):
        if not isinstance(item, dict):
            return {"error": f"tasks[{idx}] nesne olmali"}
        vp = resolve_media_fn(item.get("video_path", ""))
        ap = resolve_media_fn(item.get("audio_path", ""))
        if not vp or vp.suffix.lower() not in (VIDEO_EXT | IMAGE_EXT):
            return {"error": f"tasks[{idx}].video_path runs/ veya girdi/ altinda gecerli video/gorsel olmali"}
        if not ap or ap.suffix.lower() not in AUDIO_EXT:
            return {"error": f"tasks[{idx}].audio_path runs/ veya girdi/ altinda gecerli ses olmali"}
        shift = item.get("bbox_shift", 0)
        e2 = validate_params(bbox_shift=shift)
        if e2:
            return {"error": f"tasks[{idx}]: {e2}"}
        resolved_tasks.append({"video": vp, "audio": ap, "bbox_shift": shift})

    with _lock:
        if _active["task_id"] and _active["proc"] and _active["proc"].poll() is None:
            return {"error": f"aktif MuseTalk isi zaten calisiyor: {_active['task_id']}"}
        if studio_busy_fn() or _held_by_studio(root):
            return {"error": "Studio baska bir GPU uretim isi calistiriyor; bitmesini bekleyin"}
        if other := running_task(root):
            return {"error": f"aktif MuseTalk isi zaten calisiyor: {other}"}

        task_id = f"lip_{time.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
        task_dir = results_root / task_id
        task_dir.mkdir(parents=True, exist_ok=True)
        cfg_lines = []
        for idx, t in enumerate(resolved_tasks):
            cfg_lines.extend([
                f"task_{idx}:",
                f"  video_path: {_yaml_quote(_cli_path(t['video'], mt))}",
                f"  audio_path: {_yaml_quote(_cli_path(t['audio'], mt))}",
                f"  bbox_shift: {t['bbox_shift']}",
            ])
        cfg_path = task_dir / "config.yaml"
        cfg_path.write_text("\n".join(cfg_lines) + "\n", encoding="utf-8")

        unet_path = models_dir / ("musetalkV15/unet.pth" if version == "v15" else "musetalk/pytorch_model.bin")
        unet_cfg = models_dir / ("musetalkV15/musetalk.json" if version == "v15" else "musetalk/musetalk.json")
        cmd = [
            str(py), "-m", "scripts.inference",
            "--inference_config", str(cfg_path),
            "--result_dir", _cli_path(task_dir, mt),
            "--unet_model_path", str(unet_path),
            "--unet_config", str(unet_cfg),
            "--version", version,
            "--ffmpeg_path", ffmpeg_dir,
            "--fps", str(fps),
            "--batch_size", str(batch_size),
            "--extra_margin", str(extra_margin),
            "--parsing_mode", parsing_mode,
            "--left_cheek_width", str(left_cheek_width),
            "--right_cheek_width", str(right_cheek_width),
            "--audio_padding_length_left", str(audio_padding_left),
            "--audio_padding_length_right", str(audio_padding_right),
        ]
        if use_float16:
            cmd.append("--use_float16")
        if saved_coord:
            cmd.append("--saved_coord")
        if use_saved_coord:
            cmd.append("--use_saved_coord")

        log_path = task_dir / "log.txt"
        env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8:replace", "PYTHONUNBUFFERED": "1"}
        lf = open(log_path, "wb")
        proc = subprocess.Popen(cmd, cwd=str(mt), stdin=subprocess.DEVNULL, stdout=lf, stderr=lf,
                                creationflags=CF, env=env)
        lf.close()

        meta = {
            "task_id": task_id,
            "state": "running",
            "pid": proc.pid,
            "version": version,
            "task_count": len(resolved_tasks),
            "started_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "started_ts": time.time(),
            "inputs": [{"video": _rel(root, t["video"]), "audio": _rel(root, t["audio"]), "bbox_shift": t["bbox_shift"]}
                       for t in resolved_tasks],
        }
        _write_json(task_dir / "meta.json", meta)
        _active["task_id"] = task_id
        _active["proc"] = proc

    t = threading.Thread(target=_finalize, args=(task_dir, proc), daemon=True)
    t.start()
    if not run_async:
        t.join(timeout=3600)
        return get_task_status(root, task_id, base_url_fn)
    return {"success": True, "task_id": task_id, "state": "running", "task_count": len(resolved_tasks),
            "output_dir": _rel(root, task_dir)}


def get_task_status(root: Path, task_id: str = "", base_url_fn=None) -> dict:
    _, _, _, results_root = _dirs(root)
    if not task_id:
        with _lock:
            task_id = _active["task_id"] or ""
        if not task_id and results_root.is_dir():
            dirs = sorted([d for d in results_root.iterdir() if d.is_dir()], key=lambda d: d.stat().st_mtime, reverse=True)
            if dirs:
                task_id = dirs[0].name
    if not task_id:
        return {"error": "hic MuseTalk isi bulunamadi"}
    task_dir = results_root / task_id
    meta_path = task_dir / "meta.json"
    meta = _read_json(meta_path)
    if not meta:
        return {"error": f"MuseTalk isi bulunamadi: {task_id}"}

    if meta.get("state") == "running" and not _pid_alive(meta.get("pid")):
        with _meta_lock:
            meta = _read_json(meta_path) or meta
            if meta.get("state") == "running":
                has_mp4 = any(task_dir.rglob("*.mp4"))
                meta["state"] = "done" if has_mp4 else "failed"
                _write_json(meta_path, meta)

    base_url = base_url_fn() if base_url_fn else None
    outputs = _discover_outputs(task_dir, root, base_url)
    res = {
        "task_id": task_id,
        "state": meta.get("state"),
        "version": meta.get("version"),
        "task_count": meta.get("task_count"),
        "exit_code": meta.get("exit_code"),
        "elapsed_sec": round(time.time() - meta.get("started_ts", time.time())),
        "outputs": outputs,
        "output_path": outputs[0]["path"] if outputs else None,
        "url": outputs[0]["url"] if outputs else None,
        "url_full": outputs[0].get("url_full") if outputs else None,
        "log_tail": _tail(task_dir / "log.txt"),
    }
    return res


def cancel_task(root: Path, task_id: str = "") -> dict:
    _, _, _, results_root = _dirs(root)
    with _lock:
        tid = task_id or _active["task_id"] or ""
        proc = _active["proc"] if tid == _active["task_id"] else None
    if not tid:
        return {"error": "iptal edilecek aktif MuseTalk isi yok"}
    task_dir = results_root / tid
    meta = _read_json(task_dir / "meta.json")
    if not meta:
        return {"error": f"MuseTalk isi bulunamadi: {tid}"}
    pid = meta.get("pid")
    if proc and proc.poll() is None:
        if IS_WIN:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True, creationflags=CF)
        else:
            proc.terminate()
    elif pid and _pid_alive(pid) and IS_WIN:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True, creationflags=CF)
    with _meta_lock:
        meta = _read_json(task_dir / "meta.json") or meta
        meta["state"] = "cancelled"
        meta["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        _write_json(task_dir / "meta.json", meta)
    with _lock:
        if _active["task_id"] == tid:
            _active["task_id"] = None
            _active["proc"] = None
    return {"success": True, "task_id": tid, "state": "cancelled"}


def list_tasks(root: Path, limit: int = 20, base_url_fn=None) -> dict:
    _, _, _, results_root = _dirs(root)
    if not results_root.is_dir():
        return {"tasks": []}
    dirs = sorted([d for d in results_root.iterdir() if d.is_dir()], key=lambda d: d.stat().st_mtime, reverse=True)
    items = []
    for d in dirs[:max(1, limit)]:
        meta = _read_json(d / "meta.json")
        if meta:
            outs = _discover_outputs(d, root, base_url_fn() if base_url_fn else None)
            items.append({"task_id": d.name, "state": meta.get("state"), "started_at": meta.get("started_at"),
                          "task_count": meta.get("task_count"), "output_path": outs[0]["path"] if outs else None})
    return {"tasks": items}
