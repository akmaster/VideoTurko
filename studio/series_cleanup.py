#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
studio/series_cleanup.py: Mini Dizi render ilerleme/resume taraması,
tam dizi temizleme (bağlı film_jobs dahil) ve güvenli Hard Reset yardımcıları.
"""

from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path
from typing import Any

_SCRIPTS = str(Path(__file__).resolve().parents[1] / "scripts")
if _SCRIPTS not in sys.path:
    sys.path.append(_SCRIPTS)
from sahne_onbellek import json_oku  # noqa: E402

MIN_VALID_CLIP_BYTES = 100000
RESUME_FILM_ID_RE = re.compile(r"^film_[A-Za-z0-9_-]{1,80}$")
ACTIVE_FILM_STATES = {"calisiyor", "onay_bekliyor", "birlestiriliyor"}


def _dir_size_bytes(path: Path) -> int:
    total = 0
    try:
        if path.is_file():
            return path.stat().st_size
        for p in path.rglob("*"):
            try:
                if p.is_file():
                    total += p.stat().st_size
            except OSError:
                pass
    except OSError:
        pass
    return total


def delete_series_with_assets(
    series_root: Path,
    series_id: str,
    film_jobs_dir: Path | None,
    *,
    get_series_fn: Any,
    series_file_fn: Any,
    is_safe_subpath_fn: Any,
) -> tuple[bool, int, float]:
    """Diziyi, storyboard/cast klasörlerini ve bölümlere bağlı tüm film_jobs klasörlerini siler."""
    s_file = series_file_fn(series_root, series_id)
    if not s_file or not s_file.parent.is_dir():
        return False, 0, 0.0

    linked_fids: list[str] = []
    data = get_series_fn(series_root, series_id)
    if data:
        for ep in data.get("episodes") or []:
            if not isinstance(ep, dict):
                continue
            cand_ids = list(ep.get("film_ids") or [])
            if ep.get("film_id"):
                cand_ids.append(ep["film_id"])
            for fid in cand_ids:
                fid_s = str(fid or "").strip()
                if fid_s and fid_s not in linked_fids and RESUME_FILM_ID_RE.match(fid_s):
                    linked_fids.append(fid_s)

    freed = 0
    deleted_films = 0
    if film_jobs_dir is not None:
        for fid in linked_fids:
            fdir = film_jobs_dir / fid
            if is_safe_subpath_fn(fdir, [film_jobs_dir]) and fdir.is_dir():
                freed += _dir_size_bytes(fdir)
                shutil.rmtree(fdir, ignore_errors=False)
                deleted_films += 1

    freed += _dir_size_bytes(s_file.parent)
    shutil.rmtree(s_file.parent, ignore_errors=False)
    return True, deleted_films, round(freed / (1024 * 1024), 2)


def hard_reset_runs(runs_dir: Path, target_dirs: list[Path], *, is_safe_subpath_fn: Any, tek_klasorler: list[Path] | None = None, kalanlar: list[str] | None = None) -> tuple[int, float]:
    """Yalnızca runs/ altındaki üretilmiş dizi/film/video/önbellek içeriklerini güvenle siler.
    model/, engine/ ve girdi/ dizinlerine asla dokunmaz.
    tek_klasorler: kendisi silinen klasörler. kalanlar: açık olduğu için silinemeyenlerin adları buraya eklenir."""
    runs_resolved = runs_dir.resolve(strict=False)
    deleted_items = 0
    freed = 0
    silinecek = [k for k in tek_klasorler or [] if k.resolve(strict=False).parent == runs_resolved]
    for tdir in target_dirs:
        if not is_safe_subpath_fn(tdir, [runs_dir]):
            continue
        t_resolved = tdir.resolve(strict=False)
        if t_resolved == runs_resolved or not tdir.exists():
            continue
        silinecek += list(tdir.iterdir())
    for child in silinecek:
        if not is_safe_subpath_fn(child, [runs_dir]):
            continue
        boyut = _dir_size_bytes(child)
        try:
            if child.is_dir() and not child.is_symlink():
                shutil.rmtree(child, ignore_errors=False)
            else:
                child.unlink(missing_ok=True)
        except OSError:         # Windows refuses while the file is open (a video that plays): the rest is still deleted
            if kalanlar is None:
                raise
            kalanlar.append(child.name)
            continue
        freed += boyut
        deleted_items += 1
    return deleted_items, round(freed / (1024 * 1024), 2)


def get_episode_render_progress(
    film_jobs_dir: Path,
    ep: dict[str, Any],
    *,
    is_safe_subpath_fn: Any,
) -> dict[str, Any] | None:
    """Bölümün bağlı film klasöründeki tamamlanmış sahne kliplerini tarayıp
    kaldığı yerden devam (resume) bilgisini taze olarak diskten hesaplar."""
    film_id = str(ep.get("film_id") or "").strip()
    if not film_id or not RESUME_FILM_ID_RE.match(film_id):
        return None
    film_dir = film_jobs_dir / film_id
    if not is_safe_subpath_fn(film_dir, [film_jobs_dir]) or not film_dir.is_dir():
        return None

    total_count = len(ep.get("scenes") or [])
    durum: dict[str, Any] = {}
    durum_file = film_dir / "film_durum.json"
    if is_safe_subpath_fn(durum_file, [film_jobs_dir]) and durum_file.is_file():
        durum = json_oku(durum_file) or {}

    if total_count <= 0:
        total_count = int(durum.get("toplam_sahne") or 0)

    done_scenes: list[int] = []
    for d in film_dir.iterdir():
        if not d.is_dir() or not d.name.startswith("sahne_"):
            continue
        suffix = d.name[6:]
        if not suffix.isdigit():
            continue
        s_no = int(suffix)
        if s_no < 1 or (total_count > 0 and s_no > total_count):
            continue
        avi = d / "video.avi"
        try:
            if avi.is_file() and avi.stat().st_size > MIN_VALID_CLIP_BYTES:
                done_scenes.append(s_no)
        except OSError:
            continue
    done_scenes.sort()
    done_count = len(done_scenes)
    status = str(durum.get("durum") or ep.get("status") or "")
    has_final = bool(ep.get("final_video_url") or (status == "tamamlandi" and durum.get("birlesik_film")))
    is_running = status in ACTIVE_FILM_STATES
    can_resume = bool(
        done_count > 0
        and not has_final
        and not is_running
        and (total_count == 0 or done_count < total_count or status != "tamamlandi")
    )
    done_set = set(done_scenes)
    upper = total_count if total_count > 0 else (done_count + 1)
    next_scene = next((i for i in range(1, upper + 1) if i not in done_set), upper or 1)
    return {
        "film_id": film_id,
        "status": status,
        "done_count": done_count,
        "done_scenes": done_scenes,
        "total_count": total_count,
        "next_scene": next_scene,
        "can_resume": can_resume,
    }
