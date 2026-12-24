"""Builds the job folder and run.ps1 for a video or photo generation and starts it
(start_generation_job).

Split out of studio/server.py. Shared state, constants and every server-level function are
reached through ``srv`` (studio.server, or __main__ when server.py runs directly); server.py
binds it at import time, so patches such as mock.patch.object(srv, "JOBS_DIR") reach this code.
"""

import json
from pathlib import Path
import random
import re
import subprocess
import time
import uuid

srv = None  # bound by studio/server.py at import time


def start_generation_job(*args, **kwargs) -> tuple[bool, dict | None, str | None]:
    """Starts one render; parameters and result as in _start_generation_job.

    The card stays reserved from the busy check until job.json is on disk. After that
    get_active_job() sees the process, so two simultaneous requests cannot both start.
    """
    kimlik = "tekil-" + uuid.uuid4().hex[:8]
    try:
        return _start_generation_job(kimlik, *args, **kwargs)
    finally:
        srv.surec.mesgul_birak(kimlik)


def _start_generation_job(
    kimlik: str,
    prompt: str,
    frames: int = 209,
    seed: int = 42,
    width: int = 640,
    height: int = 384,
    init_img: str = "",
    end_img: str = "",
    single_process: bool = False,
    mode: str = "video",
    strength: float = 0.65,
    photo_model: str = "z_image_turbo",
    fps: int = 24,
    batch_count: int = 1,
    vae_tiling: bool = False,
    vram_mode: str = "offload",
    ref_images: list[str] | None = None,
    photo_overrides: dict | None = None,
    profile: str = "",
) -> tuple[bool, dict | None, str | None]:
    """Validates parameters, checks GPU availability, launches generation job, and returns (success, meta_dict, error_msg).
    profile: istege bagli video hiz profili (VIDEO_PROFILES; bos = varsayilan, davranis degismez). Fotograf modunda yok sayilir."""
    prompt = str(prompt or "").strip()
    if not prompt:
        return False, None, "İstem (prompt) boş olamaz"
    if len(prompt) > 20000:
        return False, None, "İstem en fazla 20000 karakter olabilir"

    try:
        fps = int(fps)
    except (ValueError, TypeError):
        fps = 24
    if fps <= 0 or fps > 120:
        fps = 24

    is_photo_mode = (mode == "photo")
    req_photo_model = str(photo_model or "z_image_turbo").strip().lower()
    use_minimax_photo = is_photo_mode and (req_photo_model == "minimax_h3")
    use_qwen_2511 = is_photo_mode and (req_photo_model == "qwen_edit_2511")
    use_qwen_edit = is_photo_mode and (req_photo_model in srv.QWEN_EDIT_MODELS)
    use_realvis = is_photo_mode and (req_photo_model == "realvis_xl")
    z_image_ready = srv.check_z_image_ready()
    qwen_edit_ready = srv.check_qwen_edit_ready()
    if use_qwen_2511 and not srv.check_qwen_edit_2511_ready():
        return False, None, "Qwen-Image-Edit-2511 modeli henüz hazır değil (eksik: python scripts/indir_foto_modelleri.py --qwen2511; ortak dosyalar için python scripts/indir_qwen_edit.py)."
    if use_qwen_edit and not use_qwen_2511 and not qwen_edit_ready:
        return False, None, "Qwen-Image-Edit-2509 modeli henüz hazır değil (indiriliyor veya eksik: python scripts/indir_qwen_edit.py)."
    if use_realvis and not srv.check_realvis_ready():
        return False, None, "RealVisXL V5.0 (SDXL) modeli bulunamadı (python scripts/indir_foto_modelleri.py --realvis ile indirin)."
    if is_photo_mode and not use_qwen_edit and not use_minimax_photo and not use_realvis and not z_image_ready:
        return False, None, "Z-Image-Turbo modeli bulunamadı (python scripts/indir_z_image.py ile indirin)."
    use_z_image = is_photo_mode and (not use_qwen_edit) and (not use_minimax_photo) and (not use_realvis) and z_image_ready

    if use_minimax_photo:
        frames = 56
        width, height = (384, 640) if height > width else (640, 384)

    profile_id = ""
    if not is_photo_mode:
        def _has_img(v) -> bool:
            return bool(v) and str(v).strip().lower() not in ("none", "null", "")

        p_err, profile_id, frames, width, height = srv.resolve_video_profile(
            profile, frames, width, height,
            init_img="x" if _has_img(init_img) else "", end_img="x" if _has_img(end_img) else "",
            single_process=bool(single_process),
        )
        if p_err:
            return False, None, p_err
        if profile_id:
            p_why = srv.video_profile_unavailable_reason(profile_id, frames)
            if p_why:
                return False, None, p_why

    if not is_photo_mode and not profile_id and frames not in srv.VALID_FRAMES:
        return False, None, f"Kare sayısı {srv.VALID_FRAMES} listesinden biri olmalıdır (17k+5)"
    if seed is None or seed == -1 or seed == "":
        seed = random.randint(1, 2**31 - 1)
    else:
        try:
            seed = int(seed)
        except (ValueError, TypeError):
            seed = random.randint(1, 2**31 - 1)
        if not (0 <= seed <= 2**31 - 1):
            return False, None, "Tohum (seed) 0 ile 2147483647 arasında olmalıdır"
    if width % 32 != 0 or height % 32 != 0:
        return False, None, "Genişlik ve yükseklik 32'nin tam katı olmalıdır"
    if not is_photo_mode and (width * height) < (640 * 384):
        return False, None, "Çözünürlük alanı kalibre standarttan (640x384) küçük olamaz"

    resolved_init = None
    if init_img and str(init_img).strip().lower() not in ("none", "null", ""):
        gpu_info = srv.get_gpu_info()
        vram = gpu_info.get("vram_total_mb") or gpu_info.get("vram_total") or 4096
        init_cap = srv.profiller.kare_sinirlari(vram)["ilk"]
        if not is_photo_mode and frames > init_cap:
            return False, None, f"İlk kare (-InitImg) referansında {vram}MB GPU için en fazla {init_cap} kare üretilebilir"
        cand_p = (srv.ROOT / init_img) if not Path(init_img).is_absolute() else Path(init_img)
        if not cand_p.is_file():
            alt_cand = srv.GIRDI_DIR / cand_p.name
            if alt_cand.is_file():
                cand_p = alt_cand
            else:
                matches = list(srv.GIRDI_DIR.glob(f"*_{cand_p.name}"))
                if matches:
                    matches.sort(key=lambda p: p.stat().st_mtime, reverse=True)
                    cand_p = matches[0]
        if not srv.is_safe_subpath(cand_p, [srv.GIRDI_DIR, srv.RUNS_DIR]) or not cand_p.is_file():
            return False, None, f"İlk kare görseli bulunamadı veya geçersiz: {init_img}"
        resolved_init = str(cand_p.resolve())

    resolved_end = None
    if end_img and str(end_img).strip().lower() not in ("none", "null", ""):
        gpu_info = srv.get_gpu_info()
        vram = gpu_info.get("vram_total_mb") or gpu_info.get("vram_total") or 4096
        cap = srv.profiller.kare_sinirlari(vram)["son"]
        if frames > cap:
            return False, None, f"Son kare (-EndImg) referansında {vram}MB GPU için tavan {cap} karedir"
        cand_p = (srv.ROOT / end_img) if not Path(end_img).is_absolute() else Path(end_img)
        if not cand_p.is_file():
            alt_cand = srv.GIRDI_DIR / cand_p.name
            if alt_cand.is_file():
                cand_p = alt_cand
            else:
                matches = list(srv.GIRDI_DIR.glob(f"*_{cand_p.name}"))
                if matches:
                    matches.sort(key=lambda p: p.stat().st_mtime, reverse=True)
                    cand_p = matches[0]
        if not srv.is_safe_subpath(cand_p, [srv.GIRDI_DIR, srv.RUNS_DIR]) or not cand_p.is_file():
            return False, None, f"Son kare görseli bulunamadı veya geçersiz: {end_img}"
        resolved_end = str(cand_p.resolve())

    if not srv.surec.mesgul_al("tekil", prompt, kimlik):
        return False, None, srv.surec.mesgul_mesaji()
    if srv.surec.dur_engeli():
        return False, None, srv.surec.DUR_VAR
    # Only after the card is ours: it ends stray sd-cli processes, which until then could belong to other work.
    srv.clean_system_memory()

    jid = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
    job_dir = srv.JOBS_DIR / jid
    job_dir.mkdir(parents=True, exist_ok=True)

    istem_file = job_dir / "istem.txt"
    istem_file.write_text(prompt, encoding="utf-8")

    def _q(val):
        return "'" + re.sub(r"['‘’‚‛]", "''", str(val)) + "'"

    resolved_refs: list[str] = []
    if use_qwen_edit:
        raw_refs = list(ref_images or [])
        if not raw_refs and resolved_init:
            raw_refs = [resolved_init]
        for ref_item in raw_refs[:4]:
            r_str = str(ref_item or "").strip()
            if not r_str:
                continue
            cand_r = (srv.ROOT / r_str) if not Path(r_str).is_absolute() else Path(r_str)
            if not cand_r.is_file():
                alt_r = srv.GIRDI_DIR / cand_r.name
                if alt_r.is_file():
                    cand_r = alt_r
                else:
                    matches = list(srv.GIRDI_DIR.glob(f"*_{cand_r.name}"))
                    if matches:
                        matches.sort(key=lambda p: p.stat().st_mtime, reverse=True)
                        cand_r = matches[0]
            if not srv.is_safe_subpath(cand_r, [srv.GIRDI_DIR, srv.RUNS_DIR]) or not cand_r.is_file():
                return False, None, f"Referans görsel bulunamadı veya geçersiz: {r_str}"
            resolved_refs.append(str(cand_r.resolve()))
        if not resolved_refs:
            return False, None, "Qwen-Image-Edit için en az 1 referans görsel yüklemelisiniz."

    if use_z_image or use_qwen_edit or use_realvis:
        # Check aspect ratio of input image if provided, to prevent squash/stretch
        is_vertical_init = False
        first_ref = resolved_refs[0] if resolved_refs else resolved_init
        if first_ref and Path(first_ref).is_file():
            try:
                import cv2
                im = cv2.imread(str(first_ref))
                if im is not None:
                    ih, iw = im.shape[:2]
                    if ih > iw:
                        is_vertical_init = True
            except Exception:
                pass

        output_photo = job_dir / "photo.png"
        engine_bin = srv.get_engine_dir()
        sd_cli = engine_bin / "sd-cli.exe"

        if 256 <= width <= 2048 and 256 <= height <= 2048 and width % 32 == 0 and height % 32 == 0:
            target_w, target_h = width, height
        elif is_vertical_init or width < height:
            target_w, target_h = 768, 1344
        elif width > height:
            target_w, target_h = 1344, 768
        else:
            target_w, target_h = 1024, 1024
        if use_realvis and max(target_w, target_h) < 1024:
            # SDXL degrades below its ~1MP training buckets; snap small requests to the nearest bucket.
            if target_h > target_w:
                target_w, target_h = 832, 1216
            elif target_w > target_h:
                target_w, target_h = 1216, 832
            else:
                target_w, target_h = 1024, 1024

        try:
            safe_batch = max(1, min(4, int(batch_count or 1)))
        except (ValueError, TypeError):
            safe_batch = 1
        safe_vram = "full" if str(vram_mode or "").strip().lower() == "full" else "offload"
        use_vae_tiling = bool(vae_tiling)

        if use_qwen_edit:
            photo_args = [
                "--diffusion-model", str((srv.QWEN_EDIT_2511_DIT if use_qwen_2511 else srv.QWEN_EDIT_DIT).resolve()),
                "--vae", str(srv.QWEN_EDIT_VAE.resolve()),
                "--llm", str(srv.QWEN_EDIT_LLM.resolve()),
                "--llm_vision", str(srv.QWEN_EDIT_MMPROJ.resolve()),
                "--prompt-file", str(istem_file.resolve()),
                "--negative-prompt", srv.QWEN_NEGATIVE,
                "--cfg-scale", "2.5",
                "--steps", "20",
                "--sampling-method", "euler",
                "--flow-shift", "3",
                "-s", str(seed),
                "-W", str(target_w),
                "-H", str(target_h),
                "-v",
                "-o", str(output_photo.resolve()),
            ]
            if safe_vram != "full":
                photo_args.extend(["--offload-to-cpu", "--mmap", "--eager-load"])
            if use_vae_tiling:
                photo_args.append("--vae-tiling")
            if safe_batch > 1:
                photo_args.extend(["-b", str(safe_batch)])
            if use_qwen_2511:
                # Required by sd.cpp for 2511; without it edit quality drops sharply.
                photo_args.extend(["--model-args", "qwen_image_zero_cond_t=true"])
            for r_path in resolved_refs:
                photo_args.extend(["-r", str(r_path)])
        elif use_realvis:
            photo_args = [
                "-m", str(srv.REALVIS_CKPT.resolve()),
                "--vae", str(srv.REALVIS_VAE.resolve()),
                "--prompt-file", str(istem_file.resolve()),
                "--negative-prompt", srv.REALVIS_NEGATIVE,
                "--cfg-scale", "5.0",
                "--steps", "30",
                "--sampling-method", "dpm++2m",
                "--scheduler", "karras",
                "-s", str(seed),
                "-W", str(target_w),
                "-H", str(target_h),
                "-v",
                "-o", str(output_photo.resolve()),
            ]
            if safe_vram != "full":
                photo_args.extend(["--offload-to-cpu", "--mmap"])
            if use_vae_tiling:
                photo_args.append("--vae-tiling")
            if safe_batch > 1:
                photo_args.extend(["-b", str(safe_batch)])
            if resolved_init:
                safe_strength = max(0.25, min(0.95, float(strength if strength is not None else 0.60)))
                photo_args.extend(["-i", str(resolved_init), "--strength", f"{safe_strength:.2f}"])
        else:
            photo_args = [
                "--diffusion-model", str(srv.Z_IMAGE_DIT.resolve()),
                "--vae", str(srv.Z_IMAGE_VAE.resolve()),
                "--llm", str(srv.Z_IMAGE_LLM.resolve()),
                "--prompt-file", str(istem_file.resolve()),
                "--cfg-scale", "1.0",
                "--steps", "8",
                "--sampling-method", "euler",
                "--scheduler", "simple",
                "--flash-attn", "on",
                "-s", str(seed),
                "-W", str(target_w),
                "-H", str(target_h),
                "-v",
                "-o", str(output_photo.resolve()),
            ]
            if safe_vram != "full":
                photo_args.extend(["--offload-to-cpu", "--mmap", "--eager-load"])
            if use_vae_tiling:
                photo_args.append("--vae-tiling")
            if safe_batch > 1:
                photo_args.extend(["-b", str(safe_batch)])
            if resolved_init:
                safe_strength = max(0.25, min(0.95, float(strength if strength is not None else 0.60)))
                photo_args.extend(["-i", str(resolved_init), "--strength", f"{safe_strength:.2f}"])

        applied_overrides = srv.apply_photo_overrides(
            photo_args, photo_overrides,
            "realvis_xl" if use_realvis
            else "qwen_edit_2511" if use_qwen_2511
            else "qwen_edit" if use_qwen_edit
            else "z_image_turbo",
        )
        arg_str = " ".join(_q(a) for a in photo_args)
        run_ps1 = job_dir / "run.ps1"
        photo0 = job_dir / "photo_0.png"
        ps_lines = [
            "$ErrorActionPreference = 'Continue'",
            f"Set-Location -LiteralPath {_q(srv.ROOT)}",
            f"$env:PATH = {_q(str(engine_bin.resolve()))} + ';' + $env:PATH",
            "$k = 1",
            "try {",
            "    $global:LASTEXITCODE = $null",
            f"    & {_q(sd_cli)} {arg_str} *> {_q(job_dir / 'log.txt')}",
            "    if ($null -ne $LASTEXITCODE) { $k = $LASTEXITCODE }",
            f"    if ((-not (Test-Path -LiteralPath {_q(output_photo)})) -and (Test-Path -LiteralPath {_q(photo0)})) {{ Copy-Item -LiteralPath {_q(photo0)} -Destination {_q(output_photo)} -Force }}",
            f"    if (Test-Path -LiteralPath {_q(output_photo)}) {{ $k = 0 }}",
            "} catch {",
            "    $k = 1",
            f"    ($_ | Out-String) | Out-File -LiteralPath {_q(job_dir / 'log.txt')} -Append -Encoding Unicode",
            "}",
            f"Set-Content -LiteralPath {_q(job_dir / 'exit.txt')} -Value $k -Encoding ASCII",
            "exit $k",
        ]
        run_ps1.write_text("\r\n".join(ps_lines) + "\r\n", encoding="utf-8-sig")

        try:
            p = subprocess.Popen(
                ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(run_ps1)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=srv.CF | subprocess.CREATE_NEW_PROCESS_GROUP,
                close_fds=True,
            )
        except OSError as e:
            return False, None, f"PowerShell başlatılamadı: {e}"

        info = srv.proc_info(p.pid)
        active_photo_model = (
            "qwen_edit_2511" if use_qwen_2511
            else "qwen_edit" if use_qwen_edit
            else "realvis_xl" if use_realvis
            else "z_image_turbo"
        )
        meta = {
            "id": jid,
            "pid": p.pid,
            "ctime": info[1] if info else None,
            "frames": 1,
            "mode": "photo",
            "is_photo": True,
            "photo_model": active_photo_model,
            "photo_engine_name": srv.PHOTO_ENGINE_NAMES[active_photo_model],
            "batch_count": safe_batch,
            "vae_tiling": use_vae_tiling,
            "vram_mode": safe_vram,
            "photo_overrides": applied_overrides,
            "seed": seed,
            "width": target_w,
            "height": target_h,
            "init_img": resolved_init,
            "end_img": None,
            "started": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "output": str(output_photo),
            "photo_url": f"/media/runs/studio_jobs/{jid}/photo.png",
            "cancelled": False,
            "prompt": prompt,
        }
        (job_dir / "job.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        return True, meta, None

    output_avi = job_dir / "video.avi"

    if profile_id:
        # Profil boyutu uret.ps1 icinde profilden gelir (-W/-H verilmez; uret.ps1: "-W/-H vermeyin").
        args = [
            "-Istem", str(istem_file),
            "-Kare", str(frames),
            "-Seed", str(seed),
            "-Profil", profile_id,
            "-Cikti", str(output_avi),
        ]
    else:
        args = [
            "-Istem", str(istem_file),
            "-Kare", str(frames),
            "-Seed", str(seed),
            "-W", str(width),
            "-H", str(height),
            "-Cikti", str(output_avi),
        ]
    if fps and fps != 24:
        args.extend(["-Fps", str(fps)])
    if resolved_init:
        args.extend(["-InitImg", resolved_init])
    if resolved_end:
        args.extend(["-EndImg", resolved_end])
    if single_process:
        args.append("-TekAsama")

    arg_str = " ".join(a if i % 2 == 0 else _q(a) for i, a in enumerate(args))
    run_ps1 = job_dir / "run.ps1"
    ps_lines = [
        "$ErrorActionPreference = 'Continue'",
        f"Set-Location -LiteralPath {_q(srv.ROOT)}",
        "$k = 1",
        "try {",
        "    $global:LASTEXITCODE = $null",
        f"    & {_q(srv.ROOT / 'scripts' / 'uret.ps1')} {arg_str} *> {_q(job_dir / 'log.txt')}",
        "    if ($null -ne $LASTEXITCODE) { $k = $LASTEXITCODE }",
        "} catch {",
        "    $k = 1",
        f"    ($_ | Out-String) | Out-File -LiteralPath {_q(job_dir / 'log.txt')} -Append -Encoding Unicode",
        "}",
        f"Set-Content -LiteralPath {_q(job_dir / 'exit.txt')} -Value $k -Encoding ASCII",
        "exit $k",
    ]
    run_ps1.write_text("\r\n".join(ps_lines) + "\r\n", encoding="utf-8-sig")

    try:
        p = subprocess.Popen(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(run_ps1)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=srv.CF | subprocess.CREATE_NEW_PROCESS_GROUP,
            close_fds=True,
        )
    except OSError as e:
        return False, None, f"PowerShell başlatılamadı: {e}"

    info = srv.proc_info(p.pid)
    meta = {
        "id": jid,
        "pid": p.pid,
        "ctime": info[1] if info else None,
        "frames": frames,
        "fps": fps,
        "seed": seed,
        "width": width,
        "height": height,
        "init_img": resolved_init,
        "end_img": resolved_end,
        "started": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "output": str(output_avi),
        "prompt": prompt,
    }
    if profile_id:
        meta["profile"] = profile_id
    (job_dir / "job.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return True, meta, None
