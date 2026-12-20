#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
studio/series_manager.py: VideoTurko Mini Dizi Stüdyosu Veri, Cast & Bölüm Yöneticisi.
Runs altında atomik JSON depolama, Cast & Mekân kasası, Qwen 2.5 bölüm senaryo üretimi
ve bölümler arası devamlılık aktarımını yönetir.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any


try:
    from studio import series_ai
except ImportError:
    import series_ai

ALLOWED_SERIES_STYLES = series_ai.ALLOWED_SERIES_STYLES
ALLOWED_MODEL_VARIANTS = {"censored", "uncensored"}
ALLOWED_ASPECTS = {"landscape": (640, 384), "portrait": (384, 640)}
ALLOWED_SB_ENGINES = {"z_image_turbo", "qwen_edit", "qwen_edit_2511", "realvis_xl", "minimax_h3"}
ALLOWED_CAST_KINDS = {"character", "location", "prop"}
ALLOWED_EPISODE_LINK_MODES = series_ai.ALLOWED_EPISODE_LINK_MODES
ALLOWED_CAMERA_MOVES = series_ai.ALLOWED_CAMERA_MOVES
SERIES_STYLE_DIRECTIVES = series_ai.SERIES_STYLE_DIRECTIVES
CAMERA_MOVE_DIRECTIVES = {
    "auto": "smooth cinematic camera movement matching the emotion",
    "dolly_in": "slow controlled dolly-in push toward the subject",
    "tracking": "continuous lateral tracking shot following the subject",
    "pan": "smooth horizontal panning sweep across the scene",
    "static": "locked-off static tripod shot with subtle natural micro-breathing",
    "handheld": "organic grounded handheld camera feel with subtle natural motion",
    "orbit": "slow cinematic arc orbiting gently around the focal subject",
}
build_episode_continuity_context = series_ai.build_episode_continuity_context
build_episode_script_prompts = series_ai.build_episode_script_prompts
parse_qwen_episode_script = series_ai.parse_qwen_episode_script

SERIES_ID_RE = re.compile(r"^series_[0-9]{8}_[0-9]{6}_[a-f0-9]{6}$")
CAST_ID_RE = series_ai.CAST_ID_RE


def is_safe_subpath(target: Path, allowed_roots: list[Path]) -> bool:
    """Path traversal ve symlink kaçışlarına karşı güvenli alt yol denetimi."""
    try:
        resolved_target = target.resolve(strict=False)
        for root in allowed_roots:
            resolved_root = root.resolve(strict=False)
            if os.path.commonpath([str(resolved_target), str(resolved_root)]) == str(resolved_root):
                # Mevcut parent bileşenlerinde dışa sıçrayan symlink varsa reddet
                cur = target
                while cur != cur.parent:
                    if cur.is_symlink():
                        link_target = cur.resolve(strict=False)
                        if not any(
                            os.path.commonpath([str(link_target), str(r.resolve(strict=False))]) == str(r.resolve(strict=False))
                            for r in allowed_roots
                        ):
                            return False
                    if cur.resolve(strict=False) == resolved_root:
                        break
                    cur = cur.parent
                return True
    except (OSError, ValueError):
        return False
    return False


def _atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    """JSON dosyasını aynı dizinde geçici dosya üzerinden atomik olarak yazar."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp_", suffix=".json", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
            fh.flush()
            try:
                os.fsync(fh.fileno())
            except OSError:
                pass
        os.replace(tmp_path, path)
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _slug_id(prefix: str, text: str) -> str:
    raw = re.sub(r"[^a-z0-9]+", "_", (text or "").lower()).strip("_")
    raw = raw[:28] if raw else uuid.uuid4().hex[:6]
    cand = f"{prefix}_{raw}"
    return cand[:48]


def _series_file(series_root: Path, series_id: str) -> Path | None:
    if not SERIES_ID_RE.match(series_id or ""):
        return None
    cand = series_root / series_id / "series.json"
    if not is_safe_subpath(cand, [series_root]):
        return None
    return cand


def _rel_or_abs(path: Path, base_root: Path | None) -> str:
    if base_root is not None:
        try:
            return str(path.resolve(strict=False).relative_to(base_root.resolve(strict=False))).replace("\\", "/")
        except ValueError:
            pass
    return str(path).replace("\\", "/")


def media_url_from_rel(rel_path: str) -> str:
    clean = str(rel_path or "").replace("\\", "/").lstrip("/")
    return f"/media/{clean}" if clean else ""


def _empty_episode_dict(episode_no: int, prev_ep: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "episode_no": episode_no,
        "title": f"Bölüm {episode_no}",
        "premise_tr": "",
        "continuity_in": (prev_ep.get("continuity_out") or prev_ep.get("premise_tr") or "") if prev_ep else "",
        "carryover_frame": (prev_ep.get("final_frame") or "") if prev_ep else "",
        "continuity_out": "",
        "final_frame": "",
        "film_id": "",
        "final_video": "",
        "final_video_url": "",
        "status": "draft",
        "scenes": [],
    }


def create_series(
    series_root: Path, title: str, logline: str = "", visual_style: str = "cinema_35mm",
    aspect: str = "landscape", model_variant: str = "censored", storyboard_engine: str = "z_image_turbo",
    include_title_card: bool = True,
) -> dict[str, Any]:
    """Yeni bir Mini Dizi projesi oluşturur ve ilk taslak bölümü hazırlar."""
    clean_title = str(title or "").strip()
    if not clean_title:
        raise ValueError("Dizi başlığı boş olamaz")
    if len(clean_title) > 120:
        raise ValueError("Dizi başlığı en fazla 120 karakter olabilir")

    asp = aspect if aspect in ALLOWED_ASPECTS else "landscape"
    width, height = ALLOWED_ASPECTS[asp]
    series_id = time.strftime("series_%Y%m%d_%H%M%S_") + uuid.uuid4().hex[:6]
    s_dir = series_root / series_id
    (s_dir / "cast").mkdir(parents=True, exist_ok=True)

    now = _now_iso()
    data: dict[str, Any] = {
        "series_id": series_id,
        "title": clean_title,
        "logline": str(logline or "").strip()[:1000],
        "visual_style": visual_style if visual_style in ALLOWED_SERIES_STYLES else "cinema_35mm",
        "aspect": asp,
        "width": width,
        "height": height,
        "model_variant": model_variant if model_variant in ALLOWED_MODEL_VARIANTS else "censored",
        "storyboard_engine": storyboard_engine if storyboard_engine in ALLOWED_SB_ENGINES else "z_image_turbo",
        "include_title_card": bool(include_title_card),
        "created_at": now,
        "updated_at": now,
        "cast": [],
        "episodes": [_empty_episode_dict(1)],
    }
    _atomic_write_json(s_dir / "series.json", data)
    return data


def get_series(series_root: Path, series_id: str) -> dict[str, Any] | None:
    s_file = _series_file(series_root, series_id)
    if not s_file or not s_file.is_file():
        return None
    try:
        data = json.loads(s_file.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def save_series(series_root: Path, data: dict[str, Any]) -> dict[str, Any]:
    series_id = str(data.get("series_id") or "")
    s_file = _series_file(series_root, series_id)
    if not s_file:
        raise ValueError("Geçersiz dizi kimliği")
    data["updated_at"] = _now_iso()
    _atomic_write_json(s_file, data)
    return data


def list_series(series_root: Path) -> list[dict[str, Any]]:
    if not series_root.exists():
        return []
    out: list[dict[str, Any]] = []
    for item in sorted(series_root.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        if not item.is_dir() or not SERIES_ID_RE.match(item.name):
            continue
        s_file = item / "series.json"
        if not s_file.is_file():
            continue
        try:
            data = json.loads(s_file.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                out.append(data)
        except Exception:
            continue
    return out


def update_series_meta(series_root: Path, series_id: str, updates: dict[str, Any]) -> dict[str, Any]:
    data = get_series(series_root, series_id)
    if not data:
        raise ValueError("Dizi bulunamadı")

    if "title" in updates and str(updates["title"]).strip():
        data["title"] = str(updates["title"]).strip()[:120]
    if "logline" in updates:
        data["logline"] = str(updates["logline"] or "").strip()[:1000]
    if updates.get("visual_style") in ALLOWED_SERIES_STYLES:
        data["visual_style"] = updates["visual_style"]
    if updates.get("aspect") in ALLOWED_ASPECTS:
        data["aspect"] = updates["aspect"]
        data["width"], data["height"] = ALLOWED_ASPECTS[updates["aspect"]]
    if updates.get("model_variant") in ALLOWED_MODEL_VARIANTS:
        data["model_variant"] = updates["model_variant"]
    if updates.get("storyboard_engine") in ALLOWED_SB_ENGINES:
        data["storyboard_engine"] = updates["storyboard_engine"]
    if "include_title_card" in updates:
        data["include_title_card"] = bool(updates["include_title_card"])
    return save_series(series_root, data)


def delete_series(series_root: Path, series_id: str) -> bool:
    s_file = _series_file(series_root, series_id)
    if not s_file or not s_file.parent.is_dir():
        return False
    shutil.rmtree(s_file.parent, ignore_errors=False)
    return True


def upsert_cast_asset(
    series_root: Path, series_id: str, kind: str, name: str, identity_en: str,
    ref_image: str = "", asset_id: str = "", allowed_roots: list[Path] | None = None,
    base_root: Path | None = None, description_tr: str = "",
) -> dict[str, Any]:
    """Karakter veya mekân varlığını Dizi Kasası'na ekler/günceller."""
    data = get_series(series_root, series_id)
    if not data:
        raise ValueError("Dizi bulunamadı")

    clean_name = str(name or "").strip()
    clean_id_en = str(identity_en or "").strip()
    if not clean_name:
        raise ValueError("Varlık adı boş olamaz")
    if not clean_id_en:
        raise ValueError("İngilizce kimlik / görünüm tarifi boş olamaz")

    safe_kind = kind if kind in ALLOWED_CAST_KINDS else "character"
    cid = str(asset_id or "").strip().lower()
    if cid and not CAST_ID_RE.match(cid):
        raise ValueError("Geçersiz cast kimliği")
    if not cid:
        prefix = "char" if safe_kind == "character" else ("loc" if safe_kind == "location" else "prop")
        cid = _slug_id(prefix, clean_name)

    rel_ref = ""
    if ref_image and str(ref_image).strip():
        cand = Path(str(ref_image).strip())
        if not cand.is_absolute() and base_root is not None:
            cand = base_root / cand
        roots = allowed_roots or [series_root]
        if not is_safe_subpath(cand, roots) or not cand.is_file():
            raise ValueError("Geçersiz referans görsel yolu")
        rel_ref = _rel_or_abs(cand, base_root)

    entry = {
        "id": cid,
        "kind": safe_kind,
        "name": clean_name[:80],
        "description_tr": str(description_tr or "").strip()[:400],
        "identity_en": clean_id_en[:800],
        "ref_image": rel_ref,
        "ref_url": media_url_from_rel(rel_ref) if rel_ref else "",
    }

    cast = data.setdefault("cast", [])
    for idx, existing in enumerate(cast):
        if existing.get("id") == cid:
            if not rel_ref and existing.get("ref_image"):
                entry["ref_image"] = existing["ref_image"]
                entry["ref_url"] = existing.get("ref_url", "")
            if not entry["description_tr"] and existing.get("description_tr"):
                entry["description_tr"] = existing["description_tr"]
            cast[idx] = entry
            break
    else:
        cast.append(entry)

    save_series(series_root, data)
    return data


def delete_cast_asset(series_root: Path, series_id: str, asset_id: str) -> dict[str, Any]:
    data = get_series(series_root, series_id)
    if not data:
        raise ValueError("Dizi bulunamadı")
    data["cast"] = [c for c in data.get("cast", []) if c.get("id") != asset_id]
    return save_series(series_root, data)


def ensure_episode(series_root: Path, series_id: str, episode_no: int | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    """Belirtilen bölümü getirir veya sıradaki yeni bölümü (sınırsız) önceki bölüm hafızasıyla açar."""
    data = get_series(series_root, series_id)
    if not data:
        raise ValueError("Dizi bulunamadı")
    episodes = data.setdefault("episodes", [])
    if episode_no is None:
        next_no = max((int(e.get("episode_no", 0)) for e in episodes), default=0) + 1
    else:
        next_no = int(episode_no)
        if next_no < 1:
            raise ValueError("Bölüm numarası en az 1 olmalıdır")

    for ep in episodes:
        if int(ep.get("episode_no", 0)) == next_no:
            return data, ep

    prev_ep = next((e for e in episodes if int(e.get("episode_no", 0)) == next_no - 1), None)
    episodes.append(_empty_episode_dict(next_no, prev_ep))
    episodes.sort(key=lambda e: int(e.get("episode_no", 0)))
    save_series(series_root, data)
    return data, next(e for e in data["episodes"] if int(e.get("episode_no", 0)) == next_no)


def delete_episode(series_root: Path, series_id: str, episode_no: int) -> dict[str, Any]:
    """İstenen bölümü siler ve kalan bölümleri 1..N olarak sıralı yeniden numaralar."""
    data = get_series(series_root, series_id)
    if not data:
        raise ValueError("Dizi bulunamadı")
    episodes = data.get("episodes", [])
    if len(episodes) <= 1:
        raise ValueError("Dizide en az 1 bölüm kalmalıdır; son bölümü silemezsiniz")
    target_no = int(episode_no)
    kept = [e for e in episodes if int(e.get("episode_no", 0)) != target_no]
    if len(kept) == len(episodes):
        raise ValueError(f"Bölüm {target_no} bulunamadı")
    for new_no, ep in enumerate(kept, start=1):
        ep["episode_no"] = new_no
    data["episodes"] = kept
    return save_series(series_root, data)


def create_series_from_blueprint(
    series_root: Path,
    blueprint: dict[str, Any],
    aspect: str = "landscape",
    model_variant: str = "censored",
    storyboard_engine: str = "z_image_turbo",
    include_title_card: bool = True,
) -> dict[str, Any]:
    """Oto-Showrunner çıktısından tüm Dizi İncili, Cast/Mekân Kasası ve Türkçe Bölümleri tek seferde taslak kurar."""
    data = create_series(
        series_root,
        title=blueprint.get("title") or "Yeni Mini Dizi",
        logline=blueprint.get("logline") or "",
        visual_style=blueprint.get("visual_style") or "cinema_35mm",
        aspect=aspect,
        model_variant=model_variant,
        storyboard_engine=storyboard_engine,
        include_title_card=include_title_card,
    )
    sid = data["series_id"]
    for idx, c in enumerate(blueprint.get("cast", []), start=1):
        name = str(c.get("name") or f"Varlık {idx}").strip()
        ident = str(c.get("identity_en") or name).strip()
        upsert_cast_asset(
            series_root,
            sid,
            kind=str(c.get("kind") or "character"),
            name=name,
            identity_en=ident,
            description_tr=str(c.get("description_tr") or "").strip(),
        )
    data = get_series(series_root, sid)
    ep_list = []
    for idx, ep_raw in enumerate(blueprint.get("episodes", []), start=1):
        ep_dict = _empty_episode_dict(idx)
        ep_dict["title"] = str(ep_raw.get("title") or f"Bölüm {idx}").strip()[:120]
        ep_dict["premise_tr"] = str(ep_raw.get("premise_tr") or "").strip()[:6000]
        if idx > 1:
            ep_dict["continuity_in"] = ep_list[-1]["premise_tr"][:300]
        ep_list.append(ep_dict)
    if ep_list:
        data["episodes"] = ep_list
        save_series(series_root, data)
    return data


def save_episode_draft(
    series_root: Path, series_id: str, episode_no: int, title: str | None = None,
    premise_tr: str | None = None, scenes: list[dict[str, Any]] | None = None,
    continuity_out: str | None = None,
) -> dict[str, Any]:
    data, ep = ensure_episode(series_root, series_id, episode_no)
    if title is not None and str(title).strip():
        ep["title"] = str(title).strip()[:120]
    if premise_tr is not None:
        ep["premise_tr"] = str(premise_tr).strip()[:6000]
    if continuity_out is not None:
        ep["continuity_out"] = str(continuity_out).strip()[:1200]
    if scenes is not None:
        normalized = []
        for idx, sc in enumerate(scenes[:12], start=1):
            baglanti = str(sc.get("baglanti") or ("metin" if idx == 1 else "kesme")).lower()
            if baglanti not in ("metin", "zincir", "kesme", "erime"):
                baglanti = "kesme"
            hero_img = str(sc.get("hero_image") or "").strip()
            end_img = str(sc.get("end_image") or "").strip()
            end_prompt = str(sc.get("end_prompt") or "").strip()[:4000]
            use_flf = bool(sc.get("use_flf") or end_img or end_prompt)
            transition_note_tr = str(sc.get("transition_note_tr") or "").strip()[:400]
            has_hero = bool(hero_img)
            has_end = bool(end_img)
            default_frames = 192 if (has_hero or has_end or use_flf or baglanti == "zincir") else 209
            try:
                frames = int(sc.get("frames") or default_frames)
            except (TypeError, ValueError):
                frames = default_frames
            if (has_end or use_flf) and frames > 192:
                frames = 192
            elif (has_hero or baglanti == "zincir") and frames > 209:
                frames = 209
            cam = sc.get("camera_move") if sc.get("camera_move") in ALLOWED_CAMERA_MOVES else "auto"
            anl = sc.get("anlatim_tr")
            if isinstance(anl, str):
                anl = {"ozet": anl, "dilimler": [], "sesler": ""}
            elif not isinstance(anl, dict):
                anl = {"ozet": str(sc.get("name") or f"Sahne {idx}"), "dilimler": [], "sesler": ""}
            normalized.append({
                "scene_no": idx,
                "name": str(sc.get("name") or f"Sahne {idx}").strip()[:80],
                "baglanti": baglanti,
                "transition_note_tr": transition_note_tr,
                "frames": frames,
                "camera_move": cam,
                "use_flf": use_flf,
                "cast_ids": [str(c) for c in (sc.get("cast_ids") or []) if str(c).strip()][:8],
                "hero_prompt": str(sc.get("hero_prompt") or "").strip()[:4000],
                "hero_image": hero_img,
                "hero_url": media_url_from_rel(hero_img) if hero_img else "",
                "end_prompt": end_prompt,
                "end_image": end_img,
                "end_url": media_url_from_rel(end_img) if end_img else "",
                "prompt": str(sc.get("prompt") or "").strip()[:10000],
                "anlatim_tr": anl,
            })
        ep["scenes"] = normalized
    save_series(series_root, data)
    return data


def set_scene_storyboard_image(
    series_root: Path,
    series_id: str,
    episode_no: int,
    scene_no: int,
    rel_img_path: str,
) -> dict[str, Any]:
    data, ep = ensure_episode(series_root, series_id, episode_no)
    scenes = ep.get("scenes", [])
    idx = int(scene_no) - 1
    if idx < 0 or idx >= len(scenes):
        raise ValueError("Geçersiz sahne numarası")
    clean_rel = str(rel_img_path).replace("\\", "/").lstrip("/")
    scenes[idx]["hero_image"] = clean_rel
    scenes[idx]["hero_url"] = media_url_from_rel(clean_rel)
    if int(scenes[idx].get("frames", 209)) > 192:
        scenes[idx]["frames"] = 192
    return save_series(series_root, data)


def trash_series_file(series_root: Path, series_id: str, episode_no: int, file_path: Path) -> str:
    """Bolum klasorundeki bir kareyi silmeden runs/series/<dizi>/_silinen/ altina
    zaman damgasiyla tasir (geri alinabilir). Dosya bolum klasorunun disindaysa
    veya yoksa hicbir sey yapmaz. Donus: tasinan dosyanin goreli yolu veya bos."""
    ser_dir = (series_root / series_id).resolve()
    ep_dir = (ser_dir / f"ep_{int(episode_no)}").resolve()
    try:
        src = Path(file_path).resolve()
    except OSError:
        return ""
    if src.parent != ep_dir or not is_safe_subpath(src, [ser_dir]) or not src.is_file():
        return ""
    trash = ser_dir / "_silinen"
    trash.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    dst = trash / f"ep{int(episode_no)}_{src.stem}_{stamp}{src.suffix}"
    n = 1
    while dst.exists():
        dst = trash / f"ep{int(episode_no)}_{src.stem}_{stamp}_{n}{src.suffix}"
        n += 1
    src.replace(dst)
    return f"runs/series/{series_id}/_silinen/{dst.name}"


def clear_scene_image(
    series_root: Path,
    series_id: str,
    episode_no: int,
    scene_no: int,
    target: str = "hero",
) -> tuple[dict[str, Any], str]:
    """Sahnenin storyboard (hero) veya son (end) karesini kaldirir; dosya
    _silinen/ klasorune tasinir. Donus: (dizi, tasinan dosyanin goreli yolu veya bos)."""
    data, ep = ensure_episode(series_root, series_id, episode_no)
    scenes = ep.get("scenes", [])
    idx = int(scene_no) - 1
    if idx < 0 or idx >= len(scenes):
        raise ValueError("Geçersiz sahne numarası")
    sc = scenes[idx]
    key_img, key_url = ("end_image", "end_url") if target == "end" else ("hero_image", "hero_url")
    rel = str(sc.get(key_img) or "")
    moved = ""
    if rel:
        ep_dir = series_root / series_id / f"ep_{int(episode_no)}"
        moved = trash_series_file(series_root, series_id, episode_no, ep_dir / Path(rel).name)
    sc[key_img] = ""
    sc[key_url] = ""
    if target == "end":
        sc["use_flf"] = bool(str(sc.get("end_prompt") or "").strip())
    return save_series(series_root, data), moved


def set_scene_end_image(
    series_root: Path,
    series_id: str,
    episode_no: int,
    scene_no: int,
    rel_img_path: str,
) -> dict[str, Any]:
    data, ep = ensure_episode(series_root, series_id, episode_no)
    scenes = ep.get("scenes", [])
    idx = int(scene_no) - 1
    if idx < 0 or idx >= len(scenes):
        raise ValueError("Geçersiz sahne numarası")
    clean_rel = str(rel_img_path).replace("\\", "/").lstrip("/")
    scenes[idx]["end_image"] = clean_rel
    scenes[idx]["end_url"] = media_url_from_rel(clean_rel)
    scenes[idx]["use_flf"] = True
    if int(scenes[idx].get("frames", 209)) > 192:
        scenes[idx]["frames"] = 192
    return save_series(series_root, data)


def sync_episode_film_completion(
    series_root: Path,
    series_id: str,
    episode_no: int,
    film_jobs_dir: Path,
    base_root: Path,
) -> dict[str, Any] | None:
    """Tamamlanan bölüm film çıktısını ve son devir karesini bir sonraki bölüme aktarır."""
    data = get_series(series_root, series_id)
    if not data:
        return None
    ep = next((e for e in data.get("episodes", []) if int(e.get("episode_no", 0)) == int(episode_no)), None)
    if not ep or not ep.get("film_id"):
        return data

    film_dir = film_jobs_dir / str(ep["film_id"])
    durum_file = film_dir / "film_durum.json"
    if not is_safe_subpath(durum_file, [film_jobs_dir]) or not durum_file.is_file():
        return data

    try:
        durum = json.loads(durum_file.read_text(encoding="utf-8"))
    except Exception:
        return data

    st = durum.get("durum", "")
    if st in ("tamamlandi", "durduruldu", "hata", "kismen_tamamlandi"):
        ep["status"] = "completed" if st == "tamamlandi" else st

    birlesik = durum.get("birlesik_film")
    if st == "tamamlandi" and birlesik:
        v_path = (base_root / birlesik) if not Path(birlesik).is_absolute() else Path(birlesik)
        if is_safe_subpath(v_path, [film_jobs_dir, base_root / "runs"]) and v_path.is_file():
            rel_v = _rel_or_abs(v_path, base_root)
            ep["final_video"] = rel_v
            ep["final_video_url"] = media_url_from_rel(rel_v)

        # Son sahnenin devir karesini bul ve sonraki bölüme hazırla
        devir_cands = sorted(film_dir.glob("sahne_*/devir_kare_*.png"))
        if devir_cands:
            last_png = devir_cands[-1]
            if is_safe_subpath(last_png, [film_jobs_dir]) and last_png.is_file():
                rel_png = _rel_or_abs(last_png, base_root)
                ep["final_frame"] = rel_png
                next_ep = next((e for e in data.get("episodes", []) if int(e.get("episode_no", 0)) == int(episode_no) + 1), None)
                if next_ep is not None:
                    if not next_ep.get("carryover_frame"):
                        next_ep["carryover_frame"] = rel_png
                    if not next_ep.get("continuity_in"):
                        next_ep["continuity_in"] = ep.get("continuity_out") or ep.get("premise_tr") or ""

    save_series(series_root, data)
    return data
