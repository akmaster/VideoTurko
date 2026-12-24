#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
studio/series_manager.py: VideoTurko Mini Dizi Stüdyosu Veri, Cast & Bölüm Yöneticisi.
Runs altında atomik JSON depolama, Cast & Mekân kasası, Qwen 2.5 bölüm senaryo üretimi
ve bölümler arası devamlılık aktarımını yönetir.
"""

from __future__ import annotations

import functools
import json
import os
import re
import shutil
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Any


try:
    from studio import series_ai, series_cleanup, series_scenes, series_voice
except ImportError:
    import series_ai
    import series_cleanup
    import series_scenes
    import series_voice
from sahne_onbellek import json_oku  # scripts/ klasöründen; yolunu series_cleanup ekler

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

# series.json her değişiklikte okunup baştan yazılır. Seslendirme işi arka planda yazarken gelen
# arayüz kaydı (ya da tersi) ötekinin değişikliğini ezmesin diye bütün adımlar bu kilitten geçer.
_YAZMA_KILIDI = threading.RLock()


def _kilitli(islev):
    @functools.wraps(islev)
    def sar(*args, **kwargs):
        with _YAZMA_KILIDI:
            return islev(*args, **kwargs)
    return sar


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
        for bekle in (0.02, 0.05, 0.1, 0.2, 0.4, None):
            try:
                os.replace(tmp_path, path)
                break
            except PermissionError:     # Windows: dosyayı o anda başka bir istek ya da virüs tarayıcı okuyor
                if bekle is None:
                    raise
                time.sleep(bekle)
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


media_url_from_rel = series_scenes.medya_adresi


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
    return json_oku(s_file) if s_file else None


@_kilitli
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
        data = json_oku(item / "series.json")
        if data is not None:
            out.append(data)
    return out


@_kilitli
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


@_kilitli
def delete_series(series_root: Path, series_id: str) -> bool:
    s_file = _series_file(series_root, series_id)
    if not s_file or not s_file.parent.is_dir():
        return False
    shutil.rmtree(s_file.parent, ignore_errors=False)
    return True


@_kilitli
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
        kadro = data.get("cast") or []
        ayni = (c.get("id") for c in kadro if c.get("kind") == safe_kind and str(c.get("name")).casefold() == clean_name[:80].casefold())
        cid = next(ayni, "") or series_scenes.bos_ad(_slug_id(prefix, clean_name), {c.get("id") for c in kadro})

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
            cast[idx] = {**{k: v for k, v in existing.items() if k not in entry}, **entry}   # ses gibi ek alanlar kalır
            break
    else:
        cast.append(entry)

    save_series(series_root, data)
    return data


@_kilitli
def delete_cast_asset(series_root: Path, series_id: str, asset_id: str) -> dict[str, Any]:
    data = get_series(series_root, series_id)
    if not data:
        raise ValueError("Dizi bulunamadı")
    data["cast"] = [c for c in data.get("cast", []) if c.get("id") != asset_id]
    return save_series(series_root, data)


@_kilitli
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


@_kilitli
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


@_kilitli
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
        ep["scenes"] = series_scenes.sahneleri_duzenle(scenes, ep.get("scenes"))
    save_series(series_root, data)
    return data


@_kilitli
def set_cast_voice(series_root: Path, series_id: str, asset_id: str, ses: dict[str, Any] | None, iz: str = "", **alanlar: Any) -> dict[str, Any]:
    """Karakterin "ses" kaydını yazar. ses None ise ve alan verildiyse var olan kaydın yalnız o alanları değişir;
    ikisi de yoksa ses kaldırılır. iz (series_voice.ses_izi) verilirse alanlar ancak ses hâlâ o ses ise yazılır."""
    data = get_series(series_root, series_id)
    if not data:
        raise ValueError("Dizi bulunamadı")
    kayit = next((c for c in data.get("cast", []) if c.get("id") == asset_id), None)
    if kayit is None:
        raise ValueError("Karakter bulunamadı")
    if ses is not None:
        kayit["ses"] = {**ses, **alanlar}
    elif alanlar and kayit.get("ses"):
        if iz and series_voice.ses_izi(kayit["ses"]) != iz:         # ses, ölçüm sürerken değiştirildi
            return data
        kayit["ses"].update(alanlar)
    elif not alanlar:
        kayit.pop("ses", None)
    return save_series(series_root, data)


@_kilitli
def set_scene_dialogue(series_root: Path, series_id: str, episode_no: int, scene_no: int,
                       replikler: list[dict[str, Any]] | None, ayar: dict[str, Any] | None = None) -> dict[str, Any]:
    """Sahnenin repliklerini ve seslendirme ayarını yazar; None verilen alana dokunulmaz."""
    data = get_series(series_root, series_id)
    ep = next((e for e in (data or {}).get("episodes", []) if int(e.get("episode_no", 0)) == int(episode_no)), None)
    if not ep:
        raise ValueError("Bölüm bulunamadı")
    if not 1 <= int(scene_no) <= len(ep.get("scenes") or []):
        raise ValueError("Geçersiz sahne numarası")
    sahne = ep["scenes"][int(scene_no) - 1]
    for alan, deger in (("replikler", replikler), ("seslendirme", ayar)):
        if deger:
            sahne[alan] = deger
        elif deger is not None:
            sahne.pop(alan, None)
    return save_series(series_root, data)


@_kilitli
def set_episode_voiced(series_root: Path, series_id: str, film_id: str, rel_video: str) -> dict[str, Any] | None:
    """Seslendirilmiş filmi bölüm kaydına yazar; asıl film (final_video) yerinde kalır. Bölüm film kimliğiyle
    bulunur: iş sürerken önceki bir bölüm silinirse numaralar kayar."""
    data = get_series(series_root, series_id)
    ep = next((e for e in (data or {}).get("episodes", []) if e.get("film_id") == film_id), None)
    if not ep:
        return None
    ep.update({"voiced_video": rel_video, "voiced_video_url": media_url_from_rel(rel_video), "voiced_film_id": film_id})
    return save_series(series_root, data)


@_kilitli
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


@_kilitli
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
    rel = str(sc.get(key_img) or "").replace("\\", "/")
    moved = ""
    yer = re.search(rf"(?:^|/){re.escape(series_id)}/ep_(\d+)/[^/]+$", rel)       # bölüm silindiyse klasörün numarası bölümünkü değildir
    if yer and series_scenes.kare_yolu(rel) not in series_scenes.oteki_kareler(data["episodes"], haric=sc):
        klasor_no = int(yer.group(1))
        moved = trash_series_file(series_root, series_id, klasor_no, series_root / series_id / f"ep_{klasor_no}" / Path(rel).name)
    sc[key_img] = ""
    sc[key_url] = ""
    if target == "end":
        sc["use_flf"] = bool(str(sc.get("end_prompt") or "").strip())
    return save_series(series_root, data), moved


@_kilitli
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


@_kilitli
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

    durum = json_oku(durum_file)
    if durum is None:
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

        # Son sahnenin devir karesini bul ve sonraki bölüme hazırla (sıra sayıyla: ada göre 9, 10'dan sonra gelir)
        toplam = int(durum.get("toplam_sahne") or 0)
        nolu = {int(p.parent.name[6:]): p for p in film_dir.glob("sahne_*/devir_kare_*.png") if p.parent.name[6:].isdigit()}
        devir_cands = [nolu[n] for n in sorted(nolu) if not toplam or n <= toplam]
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


def delete_series_with_assets(
    series_root: Path, series_id: str, film_jobs_dir: Path | None = None
) -> tuple[bool, int, float]:
    return series_cleanup.delete_series_with_assets(
        series_root, series_id, film_jobs_dir,
        get_series_fn=get_series, series_file_fn=_series_file, is_safe_subpath_fn=is_safe_subpath,
    )


def hard_reset_runs(runs_dir: Path, target_dirs: list[Path], **ek: Any) -> tuple[int, float]:
    return series_cleanup.hard_reset_runs(runs_dir, target_dirs, is_safe_subpath_fn=is_safe_subpath, **ek)


def get_episode_render_progress(film_jobs_dir: Path, ep: dict[str, Any]) -> dict[str, Any] | None:
    return series_cleanup.get_episode_render_progress(film_jobs_dir, ep, is_safe_subpath_fn=is_safe_subpath)
