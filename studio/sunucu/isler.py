"""Studio jobs: job metadata/state, log parsing, progress and gate parsing, memory cleanup.

Split out of studio/server.py. Shared state, constants and every server-level function are
reached through ``srv`` (studio.server, or __main__ when server.py runs directly); server.py
binds it at import time, so patches such as mock.patch.object(srv, "JOBS_DIR") reach this code.
"""

import codecs
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from studio.sunucu import galeri_bilgi as gb

srv = None  # bound by studio/server.py at import time


def get_job_meta(jid: str) -> dict | None:
    if not jid or not srv.JID_PATTERN.match(jid):
        return None
    for base_dir in (srv.JOBS_DIR, srv.MCP_JOBS_DIR):
        p = base_dir / jid / "job.json"
        if p.exists():
            try:
                return json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                return None
    return None


def get_job_state(meta: dict) -> str:
    """Computes job state: running | done | rejected | gate_not_run | cancelled | failed."""
    jid = meta.get("id")
    if not jid:
        return "failed"

    base_dir = srv.JOBS_DIR if (srv.JOBS_DIR / jid).exists() else srv.MCP_JOBS_DIR
    job_dir = base_dir / jid

    if srv.is_process_alive(meta):
        return "running"

    exit_file = job_dir / "exit.txt"
    code = None
    if exit_file.exists():
        try:
            code = exit_file.read_text(encoding="utf-8-sig").strip()
        except Exception:
            code = None

    if code == "0":
        if (job_dir / "video.avi").exists() or (job_dir / "photo.png").exists() or meta.get("is_photo"):
            return "done"
    if meta.get("cancelled") or code == "2":
        return "cancelled"
    if code == "5":
        return "rejected"
    if code == "6":
        return "gate_not_run"
    return "failed"


def get_active_job() -> dict | None:
    """Scans for currently running jobs in JOBS_DIR and MCP_JOBS_DIR."""
    for base_dir in (srv.JOBS_DIR, srv.MCP_JOBS_DIR):
        if not base_dir.exists():
            continue
        try:
            for item in os.listdir(base_dir):
                if srv.JID_PATTERN.match(item):
                    meta = srv.get_job_meta(item)
                    if meta and srv.is_process_alive(meta):
                        return {
                            "job_id": item,
                            "frames": meta.get("frames", 209),
                            "started": meta.get("started"),
                            "pid": meta.get("pid"),
                        }
        except OSError:
            pass

    # Also check gpu.kilit
    try:
        yazildi = srv.GPU_LOCK_FILE.stat().st_mtime
    except OSError:
        return None
    try:
        pid = int(srv.GPU_LOCK_FILE.read_text(encoding="ascii", errors="ignore").split()[0])
    except (OSError, ValueError, IndexError):
        pid = 0
    info = srv.proc_info(pid) if pid else None
    # A power cut leaves the lock behind, and after the restart its PID can belong to any other program. uret.ps1 runs
    # before it writes the lock, so a process that started after the lock is not its owner.
    sahibi = bool(info and info[0]) and not (info[1] and _baslangic_sn(info[1]) > yazildi + 5)
    # uret.ps1 creates the file first and writes its PID a moment later: a new lock without a PID is a job starting.
    if sahibi or (not pid and time.time() - yazildi < 10):
        return {"job_id": "external_run", "frames": 0, "started": "", "pid": pid}
    try:
        srv.GPU_LOCK_FILE.unlink(missing_ok=True)
    except OSError:
        pass
    return None


def _baslangic_sn(filetime: int) -> float:
    """proc_info()'s process start time (Windows FILETIME) in the unit of time.time()."""
    return filetime / 1e7 - 11644473600


def parse_log_tail(log_path: Path, max_lines: int = 35) -> list[str]:
    """Reads the last N non-empty lines of a log file, handling UTF-8/UTF-16 encodings."""
    if not log_path.exists():
        return []
    try:
        raw = log_path.read_bytes()
        if not raw:
            return []
        enc = "utf-16" if raw[:2] in (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE) or (len(raw) > 1 and raw[1] == 0) else "utf-8"
        text = raw.decode(enc, errors="replace")
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        return lines[-max_lines:]
    except Exception:
        return []


def get_job_all_log_lines(job_dir: Path) -> list[str]:
    """Combines all logs for a job (initial log.txt, stage 1, stage 2, completion) in chronological order."""
    log_file = job_dir / "log.txt"
    a1_file = job_dir / "ham_out_video_a1.txt"
    a2_file = job_dir / "ham_out_video_a2.txt"

    raw_log_lines = []
    if log_file.exists():
        try:
            raw = log_file.read_bytes()
            enc = "utf-16" if raw[:2] in (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE) or (len(raw) > 1 and raw[1] == 0) else "utf-8"
            for l in raw.decode(enc, errors="replace").splitlines():
                cl = l.strip()
                if cl:
                    raw_log_lines.append(cl)
        except Exception:
            pass

    # If no separate stage 1 engine log exists (e.g. photo mode), log.txt holds the complete chronological output
    if not a1_file.exists():
        return raw_log_lines

    # For video runs: partition log.txt into header, inter-stage, and completion
    header_lines = []
    inter_stage_lines = []
    completion_lines = []

    stage = "header"
    completion_prefixes = (
        "kare sayisi", "vram tepe", "ses akisi", "doku_norm",
        "kapi ", "kapi:", "tamam", "durdu", "hata", "uyari: asama 2",
        "kalite kapisi", "this gate", "bu kapi", "video uretildi"
    )

    for line in raw_log_lines:
        line_lower = line.lower()
        if "asama 1 tamam" in line_lower:
            stage = "inter"
            inter_stage_lines.append(line)
        elif any(line_lower.startswith(p) for p in completion_prefixes):
            stage = "completion"
            completion_lines.append(line)
        elif stage == "header":
            header_lines.append(line)
        elif stage == "inter":
            inter_stage_lines.append(line)
        else:
            completion_lines.append(line)

    lines = list(header_lines)

    # Stage 1 engine logs
    if a1_file.exists():
        try:
            raw = a1_file.read_bytes()
            enc = "utf-16" if raw[:2] in (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE) or (len(raw) > 1 and raw[1] == 0) else "utf-8"
            for l in raw.decode(enc, errors="replace").splitlines():
                cl = l.strip()
                if cl:
                    lines.append(cl)
        except Exception:
            pass

    lines.extend(inter_stage_lines)

    # Stage 2 engine logs
    if a2_file.exists():
        try:
            raw = a2_file.read_bytes()
            enc = "utf-16" if raw[:2] in (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE) or (len(raw) > 1 and raw[1] == 0) else "utf-8"
            for l in raw.decode(enc, errors="replace").splitlines():
                cl = l.strip()
                if cl:
                    lines.append(cl)
        except Exception:
            pass

    lines.extend(completion_lines)
    return lines


def parse_progress_and_gate(job_dir: Path, log_lines: list[str]) -> dict:
    """Extracts step (1..6), stage (1 or 2), segment (1..52), peak VRAM, and quality gate scores."""
    result = {
        "step": 0,
        "stage": 1,
        "segment": 0,
        "total_segments": 52,
        "block_name": "",
        "step_rate": "",
        "eta_str": None,
        "peak_vram_mib": None,
        "gate_status": None,
        "gate_noise": None,
        "gate_flow": None,
        "gate_texture": None,
    }

    # Detect DiT step, segment, and rate from logs
    for line in reversed(log_lines):
        # Look for sd-cli sampling progress bar: "|====> | 3/6 - 69.92s/it - ETA 04:32"
        m_bar = re.search(r"(\d+)/6\s*-\s*([\d.]+)s/it(?:\s*-\s*ETA\s*([\d:]+))?", line)
        if m_bar:
            if result["step"] == 0:
                result["step"] = int(m_bar.group(1))
            if not result["step_rate"]:
                result["step_rate"] = f"{m_bar.group(2)}s/adım"
            if not result["eta_str"] and m_bar.group(3):
                result["eta_str"] = m_bar.group(3)

        m_stage2 = re.search(r"asama 2\b|VAE decode|decoding first stage", line, re.IGNORECASE)
        if m_stage2:
            result["stage"] = 2

        m_seg = re.search(r"executing segment\s+(\d+)/(\d+)(?::\s*([^\s-]+))?", line)
        if m_seg:
            if result["segment"] == 0:
                result["segment"] = int(m_seg.group(1))
                result["total_segments"] = int(m_seg.group(2))
                if m_seg.group(3):
                    result["block_name"] = m_seg.group(3).strip()

        m_vram = re.search(r"VRAM tepe\s*[:=]?\s*(\d+)\s*MiB", line, re.IGNORECASE)
        if m_vram and result["peak_vram_mib"] is None:
            result["peak_vram_mib"] = int(m_vram.group(1))

    # Quality gate: the last result in this job's own log. runs/olaylar.txt belongs to every job, so there only the
    # line that names this job's folder counts.
    metin = "\n".join(log_lines)
    kapi = gb.kapi_oku(metin)
    if not kapi["sonuc"]:
        kapi = (gb.onbellekli(srv.OLAYLAR_FILE, gb.olay_kapilari) or {}).get(f"{job_dir.parent.name}/{job_dir.name}") or kapi
    dokular = re.findall(r"DOKU_NORM[^:]*:\s*video\.avi[^\n]*doku=[\d.]+\s*N=([\d.]+)", metin)
    result.update(gate_status=kapi["sonuc"], gate_noise=kapi["gurultu"], gate_flow=kapi["akis"],
                  gate_texture=float(dokular[-1]) if dokular else None)

    return result


def clean_system_memory() -> dict:
    """Safely frees internal Python/PyTorch VRAM and trims working set memory back to OS before generation starts."""
    cleaned = {
        "gc_collected": 0,
        "torch_cuda_empty": False,
        "working_set_trimmed": False,
        "orphans_cleared": 0,
    }

    # 1. Python garbage collection
    try:
        import gc
        cleaned["gc_collected"] = gc.collect()
    except Exception:
        pass

    # 2. PyTorch VRAM and IPC cleanup if torch was loaded
    if "torch" in sys.modules:
        try:
            import torch
            if hasattr(torch, "cuda") and torch.cuda.is_available():
                torch.cuda.empty_cache()
                if hasattr(torch.cuda, "ipc_collect"):
                    torch.cuda.ipc_collect()
                cleaned["torch_cuda_empty"] = True
        except Exception:
            pass

    # 3. Trim current process working set using Windows API (EmptyWorkingSet)
    if os.name == "nt":
        try:
            psapi = ctypes.windll.psapi
            k32 = ctypes.windll.kernel32
            psapi.EmptyWorkingSet.argtypes = [wintypes.HANDLE]
            psapi.EmptyWorkingSet.restype = wintypes.BOOL
            h_proc = k32.GetCurrentProcess()
            if psapi.EmptyWorkingSet(h_proc):
                cleaned["working_set_trimmed"] = True
        except Exception:
            pass

    # 4. Terminate sd-cli.exe processes left behind by a crashed run
    if os.name == "nt":
        try:
            cleaned["orphans_cleared"] = _artik_motorlari_kapat()
        except Exception:
            pass

    return cleaned


def _motor_kullanimda() -> bool:
    """Does work of ours use sd-cli right now? Pictures of a series run it directly: no job.json, no gpu.kilit."""
    return bool(srv.get_active_job()) or (srv.surec.mesgul_bilgisi() or {}).get("tur") == "dizi_gorseli"


def _program_yolu(pid: int) -> str:
    """Full path of a running program (Windows); "" when it cannot be read."""
    h = srv._k.OpenProcess(0x1000, False, int(pid)) if srv._k else None
    if not h:
        return ""
    try:
        ad, uzunluk = ctypes.create_unicode_buffer(32768), wintypes.DWORD(32768)
        srv._k.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
        return ad.value if srv._k.QueryFullProcessImageNameW(h, 0, ad, ctypes.byref(uzunluk)) else ""
    finally:
        srv._k.CloseHandle(h)


def _artik_motorlari_kapat() -> int:
    """Ends the sd-cli.exe processes of this Studio's engine when no work of ours is running; returns how many.

    sd-cli is a public program: another copy of Studio or another tool can be rendering with its own. The process
    list is taken before the second look: work is registered before its sd-cli starts, so a listed process either
    belongs to work that is seen by now or to nobody.
    """
    if _motor_kullanimda():
        return 0
    p = subprocess.run(["tasklist", "/fi", "imagename eq sd-cli.exe", "/fo", "csv", "/nh"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", creationflags=srv.CF)
    motorlar = [srv.ROOT / "engine", srv.get_engine_dir()]
    pidler = [pid for pid in re.findall(r'^"sd-cli\.exe","(\d+)"', p.stdout or "", re.IGNORECASE | re.MULTILINE)
              if (yol := _program_yolu(int(pid))) and srv.is_safe_subpath(Path(yol), motorlar)]
    if not pidler or _motor_kullanimda():
        return 0
    for pid in pidler:
        subprocess.run(["taskkill", "/f", "/pid", pid], capture_output=True, creationflags=srv.CF)
    return len(pidler)
