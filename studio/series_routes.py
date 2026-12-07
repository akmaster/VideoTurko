# -*- coding: utf-8 -*-
"""
VideoTurko Studio — Mini Dizi Stüdyosu REST API Yardımcıları.
studio/series_manager.py ve studio/series_ai.py ile /api/series/* uç noktalarını yönetir.
"""

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from studio import series_ai, series_manager

CF = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0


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
) -> tuple[bool, str | None]:
    engine_dir = srv_mod.get_engine_dir()
    sd_cli = engine_dir / ("sd-cli.exe" if sys.platform == "win32" else "sd-cli")
    if not srv_mod.check_z_image_ready():
        return False, "Z-Image-Turbo modeli bulunamadı (python scripts/indir_z_image.py ile indirin)."

    out_path.parent.mkdir(parents=True, exist_ok=True)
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
    if ref_image and ref_image.is_file():
        cmd.extend(["-i", str(ref_image.resolve()), "--strength", "0.65"])

    env = os.environ.copy()
    env["PATH"] = str(engine_dir.resolve()) + os.pathsep + env.get("PATH", "")

    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=300, env=env, creationflags=CF)
        if res.returncode == 0 and out_path.is_file():
            return True, None
        return False, (res.stderr or res.stdout or f"sd-cli kod {res.returncode}")[-300:]
    except Exception as e:
        return False, str(e)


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

        hero_p, tr_h = _translate_to_en_if_needed(sc.get("hero_prompt") or sc.get("prompt") or "", "hero_image", srv_mod, ser.get("model_variant", "censored"))
        if tr_h:
            sc["hero_prompt"] = hero_p
            series_manager.save_episode_draft(srv_mod.SERIES_DIR, sid, ep_no, scenes=ep.get("scenes"))

        ref_img = None
        for cid in sc.get("cast_ids") or []:
            c_obj = next((c for c in ser.get("cast", []) if c.get("id") == cid), None)
            if c_obj and c_obj.get("ref_image"):
                cand = srv_mod.resolve_media_path(c_obj["ref_image"], [srv_mod.RUNS_DIR, srv_mod.GIRDI_DIR])
                if cand and cand.is_file():
                    ref_img = cand
                    break

        out_p = srv_mod.SERIES_DIR / sid / f"ep_{ep_no}" / f"sb_scene_{scene_no}.png"
        eng = str(body.get("engine") or ser.get("storyboard_engine") or "z_image_turbo")
        ok, err = _render_still_image(hero_p, out_p, int(ser.get("width", 640)), int(ser.get("height", 384)), eng, srv_mod, ref_image=ref_img)
        if not ok:
            handler.send_error_json(err or "Storyboard çizilemedi", 500)
            return True

        rel = f"runs/series/{sid}/ep_{ep_no}/sb_scene_{scene_no}.png"
        ser = series_manager.set_scene_storyboard_image(srv_mod.SERIES_DIR, sid, ep_no, scene_no, rel)
        ep = next((e for e in ser.get("episodes", []) if int(e.get("episode_no", 0)) == ep_no), None)
        handler.send_json({"success": True, "series": ser, "episode": ep, "image": {"url": f"/media/{rel}", "path": rel, "duration": 1.0}})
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
            item: dict[str, Any] = {
                "sahne": idx,
                "ad": sc.get("name") or f"Sahne {idx}",
                "istem": prm,
                "kare": int(sc.get("frames") or 192),
                "baglanti": str(sc.get("baglanti") or "kesme"),
            }
            if sc.get("hero_image"):
                item["ilk_kare"] = str((srv_mod.ROOT / sc["hero_image"]).resolve())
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
