# -*- coding: utf-8 -*-
"""
VideoTurko Studio — Mini Dizi Stüdyosu REST API Yardımcıları.
studio/series_manager.py ve studio/series_ai.py ile /api/series/* uç noktalarını yönetir.
"""

import json
import os
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

from studio import series_ai, series_manager

CF = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
_STILL_LOCK = threading.Lock()
_ACTIVE_STILL_PROCS: set[subprocess.Popen] = set()
# Sunucuda o an cizilen storyboard karesi. Tarayici yenilense de istek sunucuda surer;
# ikinci bir istek uret.ps1 GPU kilidine carpmasin diye once burada 409 ile durdurulur.
_ACTIVE_SB: dict[str, Any] = {}
_KILIT_MSG = "GPU su an baska bir uretim isinde (video, film veya onceki storyboard karesi). O is bitince tekrar deneyin."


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


def cancel_active_still_renders() -> int:
    """Terminates all active storyboard / reference portrait subprocesses."""
    with _STILL_LOCK:
        procs = list(_ACTIVE_STILL_PROCS)
    stopped = 0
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


def _translate_to_en_if_needed(text: str, kind: str, srv_mod: Any, model_variant: str = "censored") -> tuple[str, bool]:
    txt = str(text or "").strip()
    if not txt or not series_ai.has_turkish_text(txt):
        return txt, False
    sys_p, usr_p = series_ai.build_single_translation_prompt(kind, txt)
    res = srv_mod._run_qwen_cli(sys_p, usr_p, model_variant=model_variant)
    if res.get("success") and res.get("text"):
        return res["text"].strip(), True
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

    env = os.environ.copy()
    env["PATH"] = str(engine_dir.resolve()) + os.pathsep + env.get("PATH", "")

    try:
        rc, out, err = _run_tracked_cmd(cmd, env=env, timeout=600 if use_realvis else 300)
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


def handle_series_get(handler: Any, path: str, srv_mod: Any) -> bool:
    if path == "/api/series":
        items = series_manager.list_series(srv_mod.SERIES_DIR)
        handler.send_json({"success": True, "series": items})
        return True

    if path.startswith("/api/series/"):
        sid = path[len("/api/series/") :].strip("/")
        if not sid or "/" in sid or ".." in sid:
            handler.send_error_json("Dizi bulunamadı", 404)
            return True
        data = series_manager.get_series(srv_mod.SERIES_DIR, sid)
        if not data:
            handler.send_error_json("Dizi bulunamadı", 404)
            return True
        handler.send_json({"success": True, "series": data})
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
        handler.send_json({"success": True, "series": ser})
        return True

    if path == "/api/series/delete":
        sid = str(body.get("series_id") or "").strip()
        ok = series_manager.delete_series(srv_mod.SERIES_DIR, sid)
        if not ok:
            handler.send_error_json("Dizi bulunamadı", 404)
            return True
        handler.send_json({"success": True})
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
            p_name = f"portrait_{len(ser.get('cast', [])) + 1}.png"
            out_p = cast_dir / p_name
            ok, err = _render_still_image(id_en, out_p, 512, 512, ser.get("storyboard_engine", "z_image_turbo"), srv_mod)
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
        if srv_mod._is_gpu_busy_for_llm():
            handler.send_error_json("GPU meşgul", 409)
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
        en_txt, translated = _translate_to_en_if_needed(text, kind, srv_mod, variant)
        handler.send_json({"success": True, "translated": translated, "english_text": en_txt})
        return True

    if path == "/api/series/episode/script":
        sid = str(body.get("series_id") or "").strip()
        ep_no = int(body.get("episode_no") or 1)
        premise_tr = str(body.get("premise_tr") or "").strip()
        if not premise_tr:
            handler.send_error_json("Bölüm özeti (premise_tr) boş olamaz", 400)
            return True
        if srv_mod._is_gpu_busy_for_llm():
            handler.send_error_json("GPU meşgul", 409)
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
        raw_prompt = (
            body.get("end_prompt") or sc.get("end_prompt") or sc.get("hero_prompt") or sc.get("prompt") or ""
            if target == "end"
            else body.get("hero_prompt") or sc.get("hero_prompt") or sc.get("prompt") or ""
        )
        draw_p, tr_h = _translate_to_en_if_needed(raw_prompt, "hero_image", srv_mod, ser.get("model_variant", "censored"))
        if target == "end":
            if tr_h or (body.get("end_prompt") and body.get("end_prompt") != sc.get("end_prompt")):
                sc["end_prompt"] = draw_p
                series_manager.save_episode_draft(srv_mod.SERIES_DIR, sid, ep_no, scenes=ep.get("scenes"))
        elif tr_h:
            sc["hero_prompt"] = draw_p
            series_manager.save_episode_draft(srv_mod.SERIES_DIR, sid, ep_no, scenes=ep.get("scenes"))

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
        ref_img = ref_imgs[0] if ref_imgs else None

        fname = f"sb_scene_{scene_no}_end.png" if target == "end" else f"sb_scene_{scene_no}.png"
        out_p = srv_mod.SERIES_DIR / sid / f"ep_{ep_no}" / fname
        eng = str(body.get("engine") or ser.get("storyboard_engine") or "z_image_turbo")
        with _STILL_LOCK:
            busy = dict(_ACTIVE_SB)
            if not busy:
                _ACTIVE_SB.update({"series_id": sid, "episode_no": ep_no, "scene_no": scene_no, "target": target})
        if busy:
            handler.send_error_json(
                f"Sahne {busy.get('scene_no')} storyboard karesi hâlâ çiziliyor (sayfa yenilense de sunucuda sürer). "
                "Bitince kare kaydedilir; sonra 'Tüm Eksik Kareleri Çiz' ile devam edin.",
                409,
            )
            return True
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
            tmp_p.unlink(missing_ok=True)
            with _STILL_LOCK:
                _ACTIVE_SB.clear()
        if not ok:
            if "VT-E-KILIT" in str(err or ""):
                handler.send_error_json(_KILIT_MSG, 409)
            else:
                handler.send_error_json(err or "Storyboard çizilemedi", 500)
            return True

        rel = f"runs/series/{sid}/ep_{ep_no}/{fname}"
        if target == "end":
            ser = series_manager.set_scene_end_image(srv_mod.SERIES_DIR, sid, ep_no, scene_no, rel)
        else:
            ser = series_manager.set_scene_storyboard_image(srv_mod.SERIES_DIR, sid, ep_no, scene_no, rel)
        ep = next((e for e in ser.get("episodes", []) if int(e.get("episode_no", 0)) == ep_no), None)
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

        sahneler = []
        changed = False
        for idx, sc in enumerate(ep.get("scenes", []), start=1):
            prm, tr_p = _translate_to_en_if_needed(sc.get("prompt") or "", "video_prompt", srv_mod, ser.get("model_variant", "censored"))
            if tr_p:
                sc["prompt"] = prm
                changed = True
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

        if changed:
            ser = series_manager.save_episode_draft(srv_mod.SERIES_DIR, sid, ep_no, scenes=ep.get("scenes"))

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

        film_id = srv_mod._launch_film_job(senaryo)
        handler.send_json({"success": True, "film_id": film_id, "series": ser, "message": "Bölüm üretimi başlatıldı"})
        return True

    return False
