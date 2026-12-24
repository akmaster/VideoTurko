# -*- coding: utf-8 -*-
"""
VideoTurko Studio — Mini Dizi Stüdyosu REST API Yardımcıları.
studio/series_manager.py ve studio/series_ai.py ile /api/series/* uç noktalarını yönetir.
"""

import contextlib
import json
import os
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

from studio import series_ai, series_manager, series_scenes, series_voice_job

CF = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
_STILL_LOCK = threading.Lock()
_ACTIVE_STILL_PROCS: set[subprocess.Popen] = set()
# Sunucuda o an cizilen storyboard karesi. Tarayici yenilense de istek sunucuda surer;
# ikinci bir istek uret.ps1 GPU kilidine carpmasin diye once burada 409 ile durdurulur.
_ACTIVE_SB: dict[str, Any] = {}
_GORSEL_KIMLIGI = "dizi_gorseli"        # kare ya da portre çizilirken ekran kartını tutan kayıt (sunucu/mesgul.py)
_KILIT_MSG = "Ekran kartı şu an başka bir işte. O iş bitince yeniden deneyin."


def _kill_proc_tree(proc: subprocess.Popen) -> None:
    try:
        if proc.poll() is not None:
            return
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, creationflags=CF)
        else:
            proc.terminate()
        try:
            proc.wait(timeout=3)
        except Exception:
            proc.kill()
    except Exception:
        pass


def _kart_dolu(handler: Any, srv_mod: Any) -> bool:
    """Ekran kartı başka bir işteyse 409 yanıtını gönderir."""
    bilgi = srv_mod.surec.mesgul_bilgisi()
    if bilgi:
        handler.send_error_json(srv_mod.surec.mesgul_mesaji(bilgi), 409)
    return bool(bilgi)


@contextlib.contextmanager
def _bolum_kaydi(srv_mod: Any, series_id: str, episode_no: int):
    """(dizi, bölüm): diskteki son hâli, blok bitince kaydedilir. İstemler dakikalarca çevrilebilir; isteğin başında
    okunan kayıt yazılsaydı o sırada yapılan değişiklikler silinirdi."""
    with series_manager._YAZMA_KILIDI:
        ser, ep = series_manager.ensure_episode(srv_mod.SERIES_DIR, series_id, episode_no)
        yield ser, ep
        series_manager.save_series(srv_mod.SERIES_DIR, ser)


def _model_mesgul(handler: Any, srv_mod: Any) -> bool:
    """Dil modeli ekran kartını kullanır: kart doluysa 409 yanıtını gönderir. Onay bekleyen film kartı tutmaz."""
    if not srv_mod._is_gpu_busy_for_llm():
        return False
    handler.send_error_json(srv_mod.surec.mesgul_mesaji(), 409)
    return True


def cancel_active_still_renders() -> int:
    """Stops the drawing of storyboard frames and portraits, and any episode that is being voiced ("stop everything")."""
    with _STILL_LOCK:
        procs = list(_ACTIVE_STILL_PROCS)
    stopped = series_voice_job.iptal_et()
    for proc in procs:
        if proc.poll() is None:
            _kill_proc_tree(proc)
            stopped += 1
    return stopped


def _run_tracked_cmd(cmd: list[str], cwd: str | None = None, env: dict[str, str] | None = None, timeout: int = 300) -> tuple[int, str, str]:
    proc = subprocess.Popen(
        cmd,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=CF,
    )
    with _STILL_LOCK:
        _ACTIVE_STILL_PROCS.add(proc)
    try:
        out, err = proc.communicate(timeout=timeout)
        return proc.returncode or 0, out or "", err or ""
    except subprocess.TimeoutExpired:
        _kill_proc_tree(proc)
        return -1, "", "Zaman aşımı"
    finally:
        with _STILL_LOCK:
            _ACTIVE_STILL_PROCS.discard(proc)


def _translate_to_en_if_needed(text: str, kind: str, srv_mod: Any, model_variant: str = "censored", istendi: bool = False) -> tuple[str, bool]:
    txt = str(text or "").strip()
    # Dil modeli ekran kartına yüklenir: süren üretimin belleğini yer. Kart doluyken metin olduğu gibi kalır.
    if not txt or not series_ai.has_turkish_text(txt, istendi) or srv_mod._is_gpu_busy_for_llm():
        return txt, False
    sys_p, usr_p = series_ai.build_single_translation_prompt(kind, txt)
    res = srv_mod._run_qwen_cli(sys_p, usr_p, model_variant=model_variant)
    if res.get("success") and res.get("text"):
        ceviri = res["text"].strip()
        if kind == "video_prompt":      # dil modeli konuşmayı atladıysa ya da çevirdiyse geri konur
            ceviri = ceviri.replace(", [camera move]", "")      # yönergedeki yer tutucuyu olduğu gibi yazıyor
            ceviri += "".join(f" Spoken line in Turkish: '{k}'" for k in series_ai.tirnakli_konusmalar(txt) if k not in ceviri)
        return ceviri, True
    return txt, False


def _render_still_image(
    prompt: str,
    out_path: Path,
    width: int,
    height: int,
    engine: str,
    srv_mod: Any,
    ref_image: Path | None = None,
    ref_images: list[Path] | None = None,
    tohum: int | None = None,
    sure_siniri: int = 300,
) -> tuple[bool, str | None]:
    engine_dir = srv_mod.get_engine_dir()
    sd_cli = engine_dir / ("sd-cli.exe" if sys.platform == "win32" else "sd-cli")
    eng = str(engine or "z_image_turbo").strip().lower()
    use_qwen_2511 = eng == "qwen_edit_2511"
    use_qwen_edit = eng == "qwen_edit" or use_qwen_2511
    use_realvis = eng == "realvis_xl"
    use_minimax = eng == "minimax_h3"

    valid_refs: list[Path] = []
    for cand in (list(ref_images or []) + ([ref_image] if ref_image else [])):
        if cand and cand.is_file() and cand not in valid_refs:
            valid_refs.append(cand)
        if len(valid_refs) >= 4:
            break

    out_path.parent.mkdir(parents=True, exist_ok=True)
    if use_minimax:
        import shutil
        import tempfile
        import cv2

        mm_w, mm_h = (384, 640) if height > width else (640, 384)
        tmp_dir = Path(tempfile.mkdtemp(prefix="vt_sb_mm_", dir=str(out_path.parent)))
        try:
            istem_file = tmp_dir / "istem.txt"
            istem_file.write_text(str(prompt or "").strip(), encoding="utf-8")
            out_avi = tmp_dir / "clip.avi"
            ps_cmd = [
                "powershell.exe",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str((srv_mod.ROOT / "scripts" / "uret.ps1").resolve()),
                "-Istem",
                str(istem_file.resolve()),
                "-Kare",
                "56",
                "-W",
                str(mm_w),
                "-H",
                str(mm_h),
                "-Cikti",
                str(out_avi.resolve()),
            ]
            if valid_refs:
                ps_cmd.extend(["-InitImg", str(valid_refs[0].resolve())])
            rc, out, err = _run_tracked_cmd(ps_cmd, cwd=str(srv_mod.ROOT), timeout=900)
            if not out_avi.is_file():
                return False, (err or out or f"uret.ps1 kod {rc}")[-300:]
            cap = cv2.VideoCapture(str(out_avi))
            total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 56)
            mid_idx = max(0, min(total - 1, total // 2))
            cap.set(cv2.CAP_PROP_POS_FRAMES, mid_idx)
            ok_read, frame = cap.read()
            cap.release()
            if not ok_read or frame is None:
                return False, "MiniMax H3 videosundan orta kare çıkarılamadı."
            if not cv2.imwrite(str(out_path.resolve()), frame):
                return False, "MiniMax H3 karesi PNG olarak kaydedilemedi."
            return True, None
        except Exception as e:
            return False, str(e)
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)
    sdxl_tmp: Path | None = None
    if use_qwen_2511 and not srv_mod.check_qwen_edit_2511_ready():
        return False, "Qwen-Image-Edit-2511 modeli bulunamadı (python scripts/indir_foto_modelleri.py --qwen2511)."
    if use_realvis:
        if not srv_mod.check_realvis_ready():
            return False, "RealVisXL V5.0 modeli bulunamadı (python scripts/indir_foto_modelleri.py --realvis)."
        # SDXL ~1MP kovalarinda iyi cizer: 1344x768 / 768x1344 cizip sahne boyutuna kirp + kucult.
        sd_w, sd_h = (768, 1344) if height > width else (1344, 768)
        sdxl_tmp = out_path.with_name(out_path.stem + ".sdxl" + out_path.suffix)
        cmd = [
            str(sd_cli),
            "-m", str(srv_mod.REALVIS_CKPT.resolve()),
            "--vae", str(srv_mod.REALVIS_VAE.resolve()),
            "-p", prompt,
            "--negative-prompt", srv_mod.REALVIS_NEGATIVE,
            "-W", str(sd_w), "-H", str(sd_h),
            "--cfg-scale", "5.0",
            "--steps", "30",
            "--sampling-method", "dpm++2m",
            "--scheduler", "karras",
            "--offload-to-cpu",
            "--mmap",
            "-o", str(sdxl_tmp.resolve()),
        ]
    elif use_qwen_edit:
        if not use_qwen_2511 and not srv_mod.check_qwen_edit_ready():
            return False, "Qwen-Image-Edit-2509 modeli bulunamadı (python scripts/indir_qwen_edit.py ile indirin)."
        if not valid_refs:
            return False, "Qwen-Image-Edit için en az 1 referans görsel gerekir (Cast kartına referans yükleyin veya önce Hero Karesi çizin)."
        cmd = [
            str(sd_cli),
            "--diffusion-model", str((srv_mod.QWEN_EDIT_2511_DIT if use_qwen_2511 else srv_mod.QWEN_EDIT_DIT).resolve()),
            "--vae", str(srv_mod.QWEN_EDIT_VAE.resolve()),
            "--llm", str(srv_mod.QWEN_EDIT_LLM.resolve()),
            "--llm_vision", str(srv_mod.QWEN_EDIT_MMPROJ.resolve()),
            "-p", prompt,
            # Yerlesik ciplaklik engeli (server.QWEN_NEGATIVE); Studio fotograf yoluyla ayni.
            "--negative-prompt", getattr(srv_mod, "QWEN_NEGATIVE", "nsfw, nudity, naked, explicit, sexual content"),
            "-W", str(width), "-H", str(height),
            "--cfg-scale", "2.5",
            "--steps", "20",
            "--sampling-method", "euler",
            "--flow-shift", "3",
            "--offload-to-cpu",
            "--mmap",
            "--eager-load",
            "-o", str(out_path.resolve()),
        ]
        if use_qwen_2511:
            # sd.cpp 2511 icin zorunlu; yoksa duzenleme kalitesi belirgin duser (CHG-123).
            cmd.extend(["--model-args", "qwen_image_zero_cond_t=true"])
        for r_path in valid_refs:
            cmd.extend(["-r", str(r_path.resolve())])
    else:
        if not srv_mod.check_z_image_ready():
            return False, "Z-Image-Turbo modeli bulunamadı (python scripts/indir_z_image.py ile indirin)."
        cmd = [
            str(sd_cli),
            "--diffusion-model", str(srv_mod.Z_IMAGE_DIT.resolve()),
            "--vae", str(srv_mod.Z_IMAGE_VAE.resolve()),
            "--llm", str(srv_mod.Z_IMAGE_LLM.resolve()),
            "-p", prompt,
            "-W", str(width), "-H", str(height),
            "--cfg-scale", "1.0",
            "--steps", "8",
            "--sampling-method", "euler",
            "--scheduler", "simple",
            "--offload-to-cpu",
            "--mmap",
            "--eager-load",
            "--flash-attn", "on",
            "-o", str(out_path.resolve()),
        ]
        if valid_refs:
            cmd.extend(["-i", str(valid_refs[0].resolve()), "--strength", "0.65"])

    if tohum is not None:
        cmd.extend(["-s", str(int(tohum))])
    env = os.environ.copy()
    env["PATH"] = str(engine_dir.resolve()) + os.pathsep + env.get("PATH", "")

    try:
        rc, out, err = _run_tracked_cmd(cmd, env=env, timeout=600 if use_realvis else sure_siniri)
        if sdxl_tmp is not None:
            if rc != 0 or not sdxl_tmp.is_file():
                return False, (err or out or f"sd-cli kod {rc}")[-300:]
            if not _fit_to_size(sdxl_tmp, out_path, width, height):
                return False, "RealVisXL karesi sahne boyutuna getirilemedi."
            return True, None
        if rc == 0 and out_path.is_file():
            return True, None
        return False, (err or out or f"sd-cli kod {rc}")[-300:]
    except Exception as e:
        return False, str(e)
    finally:
        if sdxl_tmp is not None:
            sdxl_tmp.unlink(missing_ok=True)


def _fit_to_size(src: Path, dst: Path, width: int, height: int) -> bool:
    """Gorseli hedef en-boy oranina ortadan kirpar ve width x height'a kucultur (OpenCV)."""
    import cv2

    img = cv2.imread(str(src))
    if img is None:
        return False
    h, w = img.shape[:2]
    want = width / float(height)
    if w / float(h) > want:
        nw = int(round(h * want))
        x0 = (w - nw) // 2
        img = img[:, x0:x0 + nw]
    else:
        nh = int(round(w / want))
        y0 = (h - nh) // 2
        img = img[y0:y0 + nh, :]
    img = cv2.resize(img, (int(width), int(height)), interpolation=cv2.INTER_AREA)
    return bool(cv2.imwrite(str(dst), img))


def _attach_render_progress(data: dict[str, Any] | None, srv_mod: Any) -> dict[str, Any] | None:
    if not data or not isinstance(data.get("episodes"), list):
        return data
    for ep in data["episodes"]:
        if isinstance(ep, dict):
            prog = series_manager.get_episode_render_progress(srv_mod.FILM_JOBS_DIR, ep)
            if prog is not None:
                ep["render_progress"] = prog
    return data


def handle_series_get(handler: Any, path: str, srv_mod: Any) -> bool:
    if path == "/api/series":
        items = [_attach_render_progress(s, srv_mod) for s in series_manager.list_series(srv_mod.SERIES_DIR)]
        handler.send_json({"success": True, "series": items})
        return True

    if path in srv_mod.dizi_ses.GET_ROTALARI:
        return False                # seslendirme rotaları: sunucu/ek_rotalar.py yanıtlar

    if path.startswith("/api/series/"):
        sid = path[len("/api/series/") :].strip("/")
        if not sid or "/" in sid or ".." in sid:
            handler.send_error_json("Dizi bulunamadı", 404)
            return True
        data = series_manager.get_series(srv_mod.SERIES_DIR, sid)
        if not data:
            handler.send_error_json("Dizi bulunamadı", 404)
            return True
        handler.send_json({"success": True, "series": _attach_render_progress(data, srv_mod)})
        return True

    return False


def handle_series_post(handler: Any, path: str, body: dict[str, Any], srv_mod: Any) -> bool:
    if path == "/api/series/create":
        title = str(body.get("title") or "").strip()
        if not title:
            handler.send_error_json("Dizi başlığı boş olamaz", 400)
            return True
        ser = series_manager.create_series(
            srv_mod.SERIES_DIR,
            title=title,
            logline=str(body.get("logline") or ""),
            visual_style=str(body.get("visual_style") or "cinema_35mm"),
            aspect=str(body.get("aspect") or "landscape"),
            model_variant=str(body.get("model_variant") or "censored"),
            storyboard_engine=str(body.get("storyboard_engine") or "z_image_turbo"),
            include_title_card=bool(body.get("include_title_card", True)),
        )
        handler.send_json({"success": True, "series": ser})
        return True

    if path == "/api/series/update":
        sid = str(body.get("series_id") or "").strip()
        if not sid:
            handler.send_error_json("series_id zorunludur", 400)
            return True
        ser = series_manager.get_series(srv_mod.SERIES_DIR, sid)
        if not ser:
            handler.send_error_json("Dizi bulunamadı", 404)
            return True
        updates = {k: v for k, v in body.items() if k not in ("series_id", "episode_no", "scenes", "premise_tr", "episode_title", "add_episode")}
        if updates:
            ser = series_manager.update_series_meta(srv_mod.SERIES_DIR, sid, updates)
        if body.get("add_episode"):
            ser, _ = series_manager.ensure_episode(srv_mod.SERIES_DIR, sid, None)
        if "episode_no" in body or "scenes" in body or "premise_tr" in body or "episode_title" in body:
            ep_no = int(body.get("episode_no") or 1)
            ser = series_manager.save_episode_draft(
                srv_mod.SERIES_DIR,
                sid,
                ep_no,
                title=body.get("episode_title"),
                premise_tr=body.get("premise_tr"),
                scenes=body.get("scenes"),
            )
        handler.send_json({"success": True, "series": _attach_render_progress(ser, srv_mod)})
        return True

    if path == "/api/series/delete":
        sid = str(body.get("series_id") or "").strip()
        ser_check = series_manager.get_series(srv_mod.SERIES_DIR, sid)
        if not ser_check:
            handler.send_error_json("Dizi bulunamadı", 404)
            return True
        active_fid = getattr(srv_mod, "_active_film_id", None)
        active_alive = bool(getattr(srv_mod, "_active_film_thread", None) and srv_mod._active_film_thread.is_alive())
        if active_alive and active_fid:
            ep_fids = {str(f) for ep in (ser_check.get("episodes") or []) if isinstance(ep, dict)
                       for f in [ep.get("film_id"), *(ep.get("film_ids") or [])]}
            if active_fid in ep_fids:
                handler.send_error_json("Bu diziye ait aktif bir üretim çalışıyor; önce durdurun.", 409)
                return True
        if series_voice_job.dizide_suren(sid):
            handler.send_error_json("Bu dizinin bir bölümü seslendiriliyor. Önce durdurun.", 409)
            return True
        ok, deleted_films, freed_mb = series_manager.delete_series_with_assets(
            srv_mod.SERIES_DIR, sid, srv_mod.FILM_JOBS_DIR
        )
        if not ok:
            handler.send_error_json("Dizi bulunamadı", 404)
            return True
        handler.send_json({"success": True, "deleted_films": deleted_films, "freed_mb": freed_mb})
        return True

    if path == "/api/series/hard_reset":
        if str(body.get("confirm") or "").strip() != "HARD_RESET":
            handler.send_error_json("Hard reset için confirm='HARD_RESET' zorunludur.", 400)
            return True
        suren = srv_mod.surec.mesgul_bilgisi() or srv_mod.surec.film_birlestirme_bilgisi()
        if suren:
            handler.send_error_json(f"Şu an {srv_mod.surec.mesgul_ne(suren)} sürüyor. Silmeden önce durdurun.", 409)
            return True
        targets = [
            srv_mod.SERIES_DIR,
            srv_mod.FILM_JOBS_DIR,
            srv_mod.JOBS_DIR,
            srv_mod.MCP_JOBS_DIR,
            srv_mod.MONTAJ_DIR,
            srv_mod.ENHANCE_DIR,
            srv_mod.RUNS_DIR / "lipsync",
            srv_mod.RUNS_DIR / ".thumbs",
        ]
        from studio.sunucu import rota_galeri
        kalanlar: list[str] = []
        deleted_items, freed_mb = series_manager.hard_reset_runs(srv_mod.RUNS_DIR, targets, tek_klasorler=rota_galeri.tek_uretimler(), kalanlar=kalanlar)
        try:
            q_file = getattr(srv_mod, "QUEUE_FILE", None)
            if q_file and series_manager.is_safe_subpath(q_file, [srv_mod.RUNS_DIR]):
                q_file.write_text("[]", encoding="utf-8")
        except OSError:
            pass
        handler.send_json({
            "success": True,
            "deleted_items": deleted_items,
            "freed_mb": freed_mb,
            "kalan": len(kalanlar),
            "message": f"Hard reset tamamlandı: {deleted_items} klasör/dosya silindi ({freed_mb:.1f} MB boşaltıldı).",
        })
        return True

    if path == "/api/series/cast":
        sid = str(body.get("series_id") or "").strip()
        ser = series_manager.get_series(srv_mod.SERIES_DIR, sid)
        if not ser:
            handler.send_error_json("Dizi bulunamadı", 404)
            return True
        if body.get("action") == "delete":
            asset_id = str(body.get("asset_id") or "").strip()
            ser = series_manager.delete_cast_asset(srv_mod.SERIES_DIR, sid, asset_id)
            handler.send_json({"success": True, "series": ser})
            return True

        ref_raw = str(body.get("ref_image") or "").strip()
        ref_rel = ""
        if ref_raw:
            cand = srv_mod.resolve_media_path(ref_raw, [srv_mod.RUNS_DIR, srv_mod.GIRDI_DIR])
            if not cand or not cand.is_file():
                handler.send_error_json("Geçersiz referans görsel yolu", 400)
                return True
            try:
                ref_rel = cand.relative_to(srv_mod.ROOT).as_posix()
            except ValueError:
                ref_rel = str(cand)

        desc_tr = str(body.get("description_tr") or "").strip()
        id_en = str(body.get("identity_en") or "").strip()
        if not id_en and desc_tr:
            id_en, _ = _translate_to_en_if_needed(desc_tr, "cast_identity", srv_mod, ser.get("model_variant", "censored"))

        if body.get("generate_portrait") and id_en:
            cast_dir = srv_mod.SERIES_DIR / sid / "cast"
            no = len(ser.get("cast", [])) + 1
            while (cast_dir / f"portrait_{no}.png").exists():      # başka karakterin ya da aynı karakterin önceki portresi
                no += 1
            p_name = f"portrait_{no}.png"
            out_p = cast_dir / p_name
            if not srv_mod.surec.mesgul_al("dizi_gorseli", str(body.get("name") or ""), _GORSEL_KIMLIGI, devredilir=False):
                handler.send_error_json(srv_mod.surec.mesgul_mesaji(), 409)
                return True
            try:
                ok, err = _render_still_image(id_en, out_p, 512, 512, ser.get("storyboard_engine", "z_image_turbo"), srv_mod)
            finally:
                srv_mod.surec.mesgul_birak(_GORSEL_KIMLIGI)
            if not ok:
                handler.send_error_json(err or "Portre üretilemedi", 500)
                return True
            ref_rel = f"runs/series/{sid}/cast/{p_name}"

        try:
            ser = series_manager.upsert_cast_asset(
                srv_mod.SERIES_DIR,
                sid,
                kind=str(body.get("kind") or "character"),
                name=str(body.get("name") or "Karakter"),
                identity_en=id_en or str(body.get("name") or ""),
                ref_image=ref_rel,
                asset_id=str(body.get("asset_id") or ""),
                allowed_roots=[srv_mod.SERIES_DIR, srv_mod.GIRDI_DIR, srv_mod.RUNS_DIR],
                base_root=srv_mod.ROOT,
                description_tr=desc_tr,
            )
        except ValueError as e:
            handler.send_error_json(str(e), 400)
            return True
        handler.send_json({"success": True, "series": ser})
        return True

    if path == "/api/series/blueprint":
        story = str(body.get("story") or "").strip()
        if not story:
            handler.send_error_json("Hikâye metni boş olamaz", 400)
            return True
        ep_count = int(body.get("episode_count") or 0)
        if ep_count < 0 or ep_count > 12:
            handler.send_error_json("Bölüm sayısı 0-12 arasında olmalıdır", 400)
            return True
        if _model_mesgul(handler, srv_mod):
            return True
        variant = str(body.get("model_variant") or "censored")
        vstyle = str(body.get("visual_style") or "auto")
        sys_p, usr_p = series_ai.build_series_blueprint_prompts(story, episode_count=ep_count, visual_style=vstyle)
        res = srv_mod._run_qwen_cli(sys_p, usr_p, model_variant=variant)
        if not res.get("success"):
            handler.send_error_json(res.get("error") or "Taslak üretilemedi", 500)
            return True
        bp = series_ai.parse_qwen_series_blueprint(res["text"])
        ser = series_manager.create_series_from_blueprint(
            srv_mod.SERIES_DIR,
            bp,
            aspect=str(body.get("aspect") or "landscape"),
            model_variant=variant,
            storyboard_engine=str(body.get("storyboard_engine") or "z_image_turbo"),
            include_title_card=bool(body.get("include_title_card", True)),
        )
        handler.send_json({"success": True, "series": ser})
        return True

    if path == "/api/series/episode/delete":
        sid = str(body.get("series_id") or "").strip()
        ep_no = int(body.get("episode_no") or 1)
        if series_voice_job.dizide_suren(sid, ep_no):
            handler.send_error_json("Bu bölüm seslendiriliyor. Önce durdurun.", 409)
            return True
        suren = "istem" if srv_mod.surec.metin_yaziliyor() else "dizi_gorseli" if _ACTIVE_SB else ""
        if suren:       # sonuç bölüm numarasıyla kaydedilir, numaralar şimdi kaymasın
            handler.send_error_json(f"Şu an {srv_mod.surec.mesgul_ne({'tur': suren})} sürüyor. Bitince yeniden deneyin.", 409)
            return True
        try:
            ser = series_manager.delete_episode(srv_mod.SERIES_DIR, sid, ep_no)
            handler.send_json({"success": True, "series": ser})
        except ValueError as e:
            handler.send_error_json(str(e), 400)
        return True

    if path == "/api/series/translate_prompt":
        sid = str(body.get("series_id") or "").strip()
        ser = series_manager.get_series(srv_mod.SERIES_DIR, sid) if sid else None
        variant = (ser or {}).get("model_variant", "censored")
        text = str(body.get("text") or "").strip()
        kind = str(body.get("kind") or "video_prompt")
        istendi = bool(body.get("requested"))
        turkce = series_ai.has_turkish_text(text, istendi)
        if turkce and _model_mesgul(handler, srv_mod):
            return True
        en_txt, translated = _translate_to_en_if_needed(text, kind, srv_mod, variant, istendi)
        handler.send_json({"success": True, "turkish": turkce, "translated": translated, "english_text": en_txt})
        return True

    if path == "/api/series/episode/script":
        sid = str(body.get("series_id") or "").strip()
        ep_no = int(body.get("episode_no") or 1)
        premise_tr = str(body.get("premise_tr") or "").strip()
        if not premise_tr:
            handler.send_error_json("Bölüm özeti (premise_tr) boş olamaz", 400)
            return True
        if _model_mesgul(handler, srv_mod):
            return True
        ser = series_manager.get_series(srv_mod.SERIES_DIR, sid)
        if not ser:
            handler.send_error_json("Dizi bulunamadı", 404)
            return True
        scene_count = int(body.get("scene_count") or 3)
        conn_mode = str(body.get("connection_mode") or "storyboard")
        sys_p, usr_p = series_ai.build_episode_script_prompts(
            ser,
            ep_no,
            premise_tr,
            scene_count=scene_count,
            connection_mode=conn_mode,
            include_audio=bool(body.get("include_audio", True)),
        )
        res = srv_mod._run_qwen_cli(sys_p, usr_p, model_variant=ser.get("model_variant", "censored"))
        if not res.get("success"):
            handler.send_error_json(res.get("error") or "Bölüm senaryosu üretilemedi", 500)
            return True
        parsed = series_ai.parse_qwen_episode_script(res["text"], scene_count=scene_count, connection_mode=conn_mode)
        ser = series_manager.save_episode_draft(
            srv_mod.SERIES_DIR,
            sid,
            ep_no,
            title=parsed.get("title"),
            premise_tr=premise_tr,
            scenes=parsed.get("scenes"),
            continuity_out=parsed.get("continuity_out"),
        )
        ep = next((e for e in ser.get("episodes", []) if int(e.get("episode_no", 0)) == ep_no), None)
        _attach_render_progress(ser, srv_mod)
        handler.send_json({"success": True, "series": ser, "episode": ep})
        return True

    if path == "/api/series/episode/storyboard/delete":
        sid = str(body.get("series_id") or "").strip()
        ep_no = int(body.get("episode_no") or 1)
        scene_no = int(body.get("scene_no") or 1)
        target = "end" if str(body.get("target") or "hero").strip().lower() == "end" else "hero"
        with _STILL_LOCK:
            busy = dict(_ACTIVE_SB)
        if busy and busy.get("series_id") == sid and int(busy.get("episode_no", 0)) == ep_no and int(busy.get("scene_no", 0)) == scene_no:
            handler.send_error_json(f"Sahne {scene_no} karesi şu an çiziliyor; bitince silebilirsiniz.", 409)
            return True
        if not series_manager.get_series(srv_mod.SERIES_DIR, sid):
            handler.send_error_json("Dizi bulunamadı", 404)
            return True
        try:
            ser, moved = series_manager.clear_scene_image(srv_mod.SERIES_DIR, sid, ep_no, scene_no, target)
        except ValueError as e:
            handler.send_error_json(str(e), 400)
            return True
        ep = next((e for e in ser.get("episodes", []) if int(e.get("episode_no", 0)) == ep_no), None)
        _attach_render_progress(ser, srv_mod)
        handler.send_json({"success": True, "series": ser, "episode": ep, "moved_to": moved, "target": target})
        return True

    if path == "/api/series/episode/storyboard":
        sid = str(body.get("series_id") or "").strip()
        ep_no = int(body.get("episode_no") or 1)
        scene_no = int(body.get("scene_no") or 1)
        ser = series_manager.get_series(srv_mod.SERIES_DIR, sid)
        if not ser:
            handler.send_error_json("Dizi bulunamadı", 404)
            return True
        ep = next((e for e in ser.get("episodes", []) if int(e.get("episode_no", 0)) == ep_no), None)
        if not ep:
            handler.send_error_json("Bölüm bulunamadı", 404)
            return True
        sc = next((s for s in ep.get("scenes", []) if int(s.get("scene_no", 0)) == scene_no), None)
        if not sc:
            handler.send_error_json("Sahne bulunamadı", 404)
            return True

        target = str(body.get("target") or "hero").strip().lower()
        if target not in ("hero", "end"):
            target = "hero"
        with _STILL_LOCK:
            busy = dict(_ACTIVE_SB)
        if busy:
            handler.send_error_json(f"Sahne {busy.get('scene_no')} için ilk kare çiziliyor; sayfa yenilense de sürer. Bitince yeniden deneyin.", 409)
            return True
        raw_prompt = (
            body.get("end_prompt") or sc.get("end_prompt") or sc.get("hero_prompt") or sc.get("prompt") or ""
            if target == "end"
            else body.get("hero_prompt") or sc.get("hero_prompt") or sc.get("prompt") or ""
        )
        if series_ai.has_turkish_text(raw_prompt) and _kart_dolu(handler, srv_mod):       # çeviri de ekran kartını kullanır
            return True
        draw_p, tr_h = _translate_to_en_if_needed(raw_prompt, "hero_image", srv_mod, ser.get("model_variant", "censored"))
        if tr_h or (target == "end" and body.get("end_prompt") and body.get("end_prompt") != sc.get("end_prompt")):
            yer = next(i for i, s in enumerate(ep["scenes"], start=1) if s is sc)
            with _bolum_kaydi(srv_mod, sid, ep_no) as (ser, taze):
                scene_no = series_scenes.simdiki_no(taze["scenes"], yer, ep["scenes"])
                if scene_no:
                    taze["scenes"][scene_no - 1]["end_prompt" if target == "end" else "hero_prompt"] = draw_p
                    taze["scenes"] = series_scenes.sahneleri_duzenle(taze["scenes"], taze["scenes"])
            if not scene_no:
                handler.send_error_json("Sahne bu sırada silindi, karesi çizilmedi.", 409)
                return True
            ep, sc = taze, taze["scenes"][scene_no - 1]

        ref_imgs: list[Path] = []
        if target == "end" and sc.get("hero_image"):
            cand_hero = srv_mod.resolve_media_path(sc["hero_image"], [srv_mod.RUNS_DIR, srv_mod.GIRDI_DIR])
            if cand_hero and cand_hero.is_file():
                ref_imgs.append(cand_hero)
        req_refs = body.get("ref_images")
        if isinstance(req_refs, list):
            for r_item in req_refs:
                r_str = str(r_item or "").strip()
                if not r_str:
                    continue
                cand_req = srv_mod.resolve_media_path(r_str, [srv_mod.RUNS_DIR, srv_mod.GIRDI_DIR])
                if cand_req and cand_req.is_file() and cand_req not in ref_imgs:
                    ref_imgs.append(cand_req)
                    if len(ref_imgs) >= 4:
                        break
        for cid in sc.get("cast_ids") or []:
            if len(ref_imgs) >= 4:
                break
            c_obj = next((c for c in ser.get("cast", []) if c.get("id") == cid), None)
            if c_obj and c_obj.get("ref_image"):
                cand = srv_mod.resolve_media_path(c_obj["ref_image"], [srv_mod.RUNS_DIR, srv_mod.GIRDI_DIR])
                if cand and cand.is_file() and cand not in ref_imgs:
                    ref_imgs.append(cand)
                    if len(ref_imgs) >= 4:
                        break
        eng = str(body.get("engine") or ser.get("storyboard_engine") or "z_image_turbo")
        # Library outfits are photographed on a white mannequin: Qwen is told to leave it out, the other engines would start from it
        if any(r.parent.name.startswith("kiyafet_") for r in ref_imgs):
            if eng.startswith("qwen"):
                draw_p = f"{draw_p.rstrip(' .')}. The reference picture with a mannequin shows only clothes: take the clothes, no mannequin and no white mannequin surface in the scene, bare arms and legs are natural skin."
            else:
                ref_imgs = [r for r in ref_imgs if not r.parent.name.startswith("kiyafet_")]
        ref_img = ref_imgs[0] if ref_imgs else None

        kok = f"ep_{ep_no}/sb_scene_{scene_no}" + ("_end" if target == "end" else "")
        fname = series_scenes.bos_ad(kok, series_scenes.oteki_kareler(ser["episodes"], haric=sc)).rsplit("/", 1)[-1] + ".png"
        out_p = srv_mod.SERIES_DIR / sid / f"ep_{ep_no}" / fname
        if not srv_mod.surec.mesgul_al("dizi_gorseli", str(ser.get("title") or ""), _GORSEL_KIMLIGI, devredilir=False):
            handler.send_error_json(srv_mod.surec.mesgul_mesaji(), 409)
            return True
        with _STILL_LOCK:
            _ACTIVE_SB.update({"series_id": sid, "episode_no": ep_no, "scene_no": scene_no, "target": target})
        # Yeniden uretim: once gecici dosyaya ciz; basariliysa eski kareyi _silinen/'e tasi
        # ve yenisini yerine koy. Basarisiz olursa eski kare oldugu gibi kalir.
        tmp_p = out_p.with_name(out_p.stem + ".yeni" + out_p.suffix)
        try:
            ok, err = _render_still_image(
                draw_p,
                tmp_p,
                int(ser.get("width", 640)),
                int(ser.get("height", 384)),
                eng,
                srv_mod,
                ref_image=ref_img,
                ref_images=ref_imgs,
            )
            if ok and tmp_p.is_file():
                if out_p.is_file():
                    series_manager.trash_series_file(srv_mod.SERIES_DIR, sid, ep_no, out_p)
                tmp_p.replace(out_p)
            elif ok:
                ok, err = False, "Çizilen kare dosyası bulunamadı"
        finally:
            with _STILL_LOCK:
                _ACTIVE_SB.clear()
            srv_mod.surec.mesgul_birak(_GORSEL_KIMLIGI)      # silme hata verse de kart boşa çıkar
            tmp_p.unlink(missing_ok=True)
        if not ok:
            if "VT-E-KILIT" in str(err or ""):
                handler.send_error_json(_KILIT_MSG, 409)
            else:
                handler.send_error_json(err or "Storyboard çizilemedi", 500)
            return True

        rel = f"runs/series/{sid}/ep_{ep_no}/{fname}"
        simdi = (series_manager.get_series(srv_mod.SERIES_DIR, sid) or {}).get("episodes") or []
        sahneler = next((e.get("scenes") or [] for e in simdi if int(e.get("episode_no", 0)) == ep_no), [])
        scene_no = series_scenes.simdiki_no(sahneler, next(i for i, s in enumerate(ep["scenes"], start=1) if s is sc), ep["scenes"])
        if not scene_no:
            handler.send_error_json(f"Kare çizildi ama sahnesi bu sırada silindi. Dosyası duruyor: {rel}", 409)
            return True
        if target == "end":
            ser = series_manager.set_scene_end_image(srv_mod.SERIES_DIR, sid, ep_no, scene_no, rel)
        else:
            ser = series_manager.set_scene_storyboard_image(srv_mod.SERIES_DIR, sid, ep_no, scene_no, rel)
        ep = next((e for e in ser.get("episodes", []) if int(e.get("episode_no", 0)) == ep_no), None)
        _attach_render_progress(ser, srv_mod)
        handler.send_json({"success": True, "series": ser, "episode": ep, "image": {"url": f"/media/{rel}", "path": rel, "duration": 1.0, "target": target}})
        return True

    if path == "/api/series/episode/render":
        sid = str(body.get("series_id") or "").strip()
        ep_no = int(body.get("episode_no") or 1)
        ser = series_manager.get_series(srv_mod.SERIES_DIR, sid)
        if not ser:
            handler.send_error_json("Dizi bulunamadı", 404)
            return True
        ep = next((e for e in ser.get("episodes", []) if int(e.get("episode_no", 0)) == ep_no), None)
        if not ep or not ep.get("scenes"):
            handler.send_error_json("Render edilecek sahne bulunamadı", 400)
            return True

        if _kart_dolu(handler, srv_mod):
            return True

        sahneler = []
        ceviriler: dict[str, str] = {}
        for idx, sc in enumerate(ep.get("scenes", []), start=1):
            prm, tr_p = _translate_to_en_if_needed(sc.get("prompt") or "", "video_prompt", srv_mod, ser.get("model_variant", "censored"))
            if tr_p:
                ceviriler[sc["prompt"]] = prm
            frames = int(sc.get("frames") or 192)
            has_hero = bool(sc.get("hero_image"))
            has_end = bool(sc.get("end_image"))
            if (has_hero or has_end or str(sc.get("baglanti") or "").lower() == "zincir") and frames > 192:
                frames = 192
            item: dict[str, Any] = {
                "sahne": idx,
                "ad": sc.get("name") or f"Sahne {idx}",
                "istem": prm,
                "kare": frames,
                "baglanti": str(sc.get("baglanti") or "kesme"),
            }
            if has_hero:
                item["ilk_kare"] = str((srv_mod.ROOT / sc["hero_image"]).resolve())
            if has_end:
                item["son_kare"] = str((srv_mod.ROOT / sc["end_image"]).resolve())
            sahneler.append(item)

        if ceviriler:
            with _bolum_kaydi(srv_mod, sid, ep_no) as (ser, ep):
                for sc in ep["scenes"]:
                    sc["prompt"] = ceviriler.get(sc.get("prompt"), sc.get("prompt"))

        senaryo: dict[str, Any] = {
            "baslik": f"{ser.get('title', 'Dizi')} - {ep.get('title', f'Bölüm {ep_no}')}",
            "tek_asama": bool(body.get("single_process", True)),
            "onayli_mod": bool(body.get("approval_mode", True)),
            "genislik": int(ser.get("width", 640)),
            "yukseklik": int(ser.get("height", 384)),
            "tohum": int(body.get("seed", 42)),
            "fps": 24,
            "sahneler": sahneler,
        }
        if ser.get("include_title_card", True):
            senaryo["baslik_karti"] = {"baslik": ser.get("title", ""), "alt_baslik": ep.get("title", f"Bölüm {ep_no}")}

        want_resume = bool(body.get("resume", False))
        reuse_film_id: str | None = None
        prog_before: dict[str, Any] | None = None
        if want_resume:
            cand_id = str(ep.get("film_id") or "").strip()
            prog_before = series_manager.get_episode_render_progress(srv_mod.FILM_JOBS_DIR, {**ep, "film_id": cand_id})
            if not prog_before or not prog_before.get("film_id"):
                handler.send_error_json("Devam ettirilecek kayıtlı bir bölüm üretimi bulunamadı", 404)
                return True
            reuse_film_id = prog_before["film_id"]

        try:
            if reuse_film_id:
                try:
                    film_id = srv_mod._launch_film_job(senaryo, film_id=reuse_film_id)
                except TypeError:
                    film_id = srv_mod._launch_film_job(senaryo)
            else:
                onceki_film = Path(str(ep.get("film_id") or "")).name
                if onceki_film:
                    srv_mod.otomatik_film.fc.secilen_cekimleri_tasi(srv_mod.FILM_JOBS_DIR / onceki_film, senaryo)
                film_id = srv_mod._launch_film_job(senaryo)
        except srv_mod.surec.MesgulHatasi as e:         # denetim ile başlatma arasında başka bir iş kartı aldı
            handler.send_error_json(str(e), 409)
            return True
        with _bolum_kaydi(srv_mod, sid, ep_no) as (ser, ep):
            if not reuse_film_id:
                ep.update(final_video="", final_video_url="", final_frame="", status="draft")
                for alan in ("voiced_video", "voiced_video_url", "voiced_film_id"):     # önceki filmin seslendirmesi; dosyası durur
                    ep.pop(alan, None)
            ep["film_id"] = film_id
            fids = [str(x) for x in (ep.get("film_ids") or []) if str(x)]
            ep["film_ids"] = fids if film_id in fids else [*fids, film_id]
        _attach_render_progress(ser, srv_mod)
        if want_resume and prog_before:
            done_n = int(prog_before.get("done_count") or 0)
            total_n = len(sahneler)
            msg = f"Bölüm kaldığı yerden devam ediyor ({done_n}/{total_n} klip hazır, {prog_before.get('next_scene', done_n + 1)}. klipten sürdürülüyor)"
        else:
            msg = "Bölüm üretimi başlatıldı"
        handler.send_json({
            "success": True,
            "film_id": film_id,
            "resumed": bool(reuse_film_id),
            "series": ser,
            "message": msg,
        })
        return True

    return False
