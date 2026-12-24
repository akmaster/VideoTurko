# -*- coding: utf-8 -*-
"""
studio/series_scenes.py: bölüm sahnelerini kayda uygun hale getirir (series_manager.save_episode_draft kullanır).

Bilinen alanlar temizlenir ve sınırlanır; bilinmeyen alanlar (replikler, seslendirme ve ileride eklenecekler)
atılmaz. İstemci bir alanı hiç göndermediyse aynı sahnenin kayıttaki değeri korunur.
"""

from __future__ import annotations

import json
from typing import Any

try:
    from studio import series_ai, series_voice
except ImportError:
    import series_ai
    import series_voice

BAGLANTILAR = ("metin", "zincir", "kesme", "erime")
EK_ALAN_SINIRI = 20_000      # karakter; bir sahnenin bilinmeyen alanlarının JSON toplamı
_TEMIZLENEN = {
    "scene_no", "name", "baglanti", "transition_note_tr", "frames", "camera_move", "use_flf", "cast_ids",
    "hero_prompt", "hero_image", "hero_url", "end_prompt", "end_image", "end_url", "prompt", "anlatim_tr",
}


def bos_ad(ad: str, dolu) -> str:
    """ad; doluysa ad_2, ad_3... Yalnız Türkçe harfi farklı adlar (Gül, Göl) aynı kimliği verir, ikincisi birincinin yerine geçmemeli."""
    aday, n = ad, 1
    while aday in dolu:
        n += 1
        aday = f"{ad}_{n}"
    return aday


def kare_yolu(gorsel: Any) -> str:
    """Karenin klasörü ve adı, uzantısız: "ep_2/sb_scene_1"."""
    return "/".join(str(gorsel or "").replace("\\", "/").rsplit(".", 1)[0].split("/")[-2:])


def oteki_kareler(bolumler: list[dict[str, Any]], haric: dict[str, Any] | None = None) -> set[str]:
    """Dizideki öteki sahnelerin gösterdiği kareler (kare_yolu). Sahne ya da bölüm silinince sıra kayar, kareler eski
    numaralı dosyada kalır: 1. bölümün karesi ep_2/sb_scene_1.png olabilir. Üstüne yazmak ya da kaldırmak onu bozar."""
    return {kare_yolu(s.get(a)) for b in bolumler for s in b.get("scenes") or [] if s is not haric for a in ("hero_image", "end_image")}


def simdiki_no(sahneler: list[dict[str, Any]], no: int, onceki: list[dict[str, Any]]) -> int | None:
    """Kare dakikalarca çizilir, kullanıcı o sırada sahne silebilir ya da taşıyabilir. Çizim başlarken (onceki) no
    numaralı olan sahnenin şimdiki numarası; sahne artık yoksa None. Yalnız metni değişen sahne yerinde sayılır."""
    def iz(s: dict[str, Any]) -> tuple[str, str]:
        return str(s.get("name") or "").strip(), str(s.get("prompt") or "").strip()
    simdi, eski = [iz(s) for s in sahneler], [iz(s) for s in onceki]
    yerler = [i for i, s in enumerate(simdi, start=1) if s == eski[no - 1]]
    if yerler:
        return no if no in yerler else yerler[0]
    return no if no <= len(simdi) and simdi[no - 1] not in eski else None


def medya_adresi(goreli_yol: str) -> str:
    temiz = str(goreli_yol or "").replace("\\", "/").lstrip("/")
    return f"/media/{temiz}" if temiz else ""


def _ayni_sahne(yeni: dict[str, Any], eskiler: list[dict[str, Any]], sira: int) -> dict[str, Any]:
    """Gelen sahnenin kayıttaki karşılığı: aynı istem (yerinde ya da taşınmış), yoksa aynı yerdeki aynı ad."""
    istem = str(yeni.get("prompt") or "").strip()
    yerinde = eskiler[sira] if sira < len(eskiler) else {}
    if istem:
        for aday in [yerinde, *eskiler]:
            if str(aday.get("prompt") or "").strip() == istem:
                return aday
    ad = str(yeni.get("name") or "").strip()
    return yerinde if ad and str(yerinde.get("name") or "").strip() == ad else {}


def _ek_alanlar(sahne: dict[str, Any], eski: dict[str, Any]) -> dict[str, Any]:
    birlesik = {**eski, **sahne}
    for alan in ("replikler", "seslendirme"):
        if sahne.get(alan) is None:             # gönderilmedi ya da null: kayıttaki kalır; kaldırmak için boş liste
            birlesik[alan] = eski.get(alan)
    ek = {k: v for k, v in birlesik.items() if k not in _TEMIZLENEN and not str(k).startswith("_") and v is not None}
    ek.pop("replikler", None)
    ek.pop("seslendirme", None)
    try:
        if len(json.dumps(ek, ensure_ascii=False)) > EK_ALAN_SINIRI:
            ek = {}
    except (TypeError, ValueError):
        ek = {}
    replikler = series_voice.replikleri_temizle(birlesik.get("replikler"))
    if replikler:
        ek["replikler"] = replikler
    ayar = series_voice.sahne_ayari_temizle(birlesik.get("seslendirme"))
    if ayar:
        ek["seslendirme"] = ayar
    return ek


def _kare_sayisi(sahne: dict[str, Any], *, son_kareli: bool, ilk_kareli: bool) -> int:
    varsayilan = 192 if (son_kareli or ilk_kareli) else 209
    try:
        kare = int(sahne.get("frames") or varsayilan)
    except (TypeError, ValueError):
        kare = varsayilan
    if son_kareli:
        return min(kare, 192)
    return min(kare, 209) if ilk_kareli else kare


def sahneleri_duzenle(sahneler: list[dict[str, Any]], eskiler: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """İstemciden gelen sahne listesini kayıt biçimine getirir. eskiler: bölümün diskteki sahneleri."""
    sonuc = []
    for sira, sc in enumerate(sahneler):
        no = sira + 1
        baglanti = str(sc.get("baglanti") or ("metin" if no == 1 else "kesme")).lower()
        if baglanti not in BAGLANTILAR:
            baglanti = "kesme"
        ilk, son = str(sc.get("hero_image") or "").strip(), str(sc.get("end_image") or "").strip()
        son_istem = str(sc.get("end_prompt") or "").strip()[:4000]
        use_flf = bool(sc.get("use_flf") or son or son_istem)
        ad = str(sc.get("name") or f"Sahne {no}")
        anlatim = sc.get("anlatim_tr")
        if isinstance(anlatim, str):
            anlatim = {"ozet": anlatim, "dilimler": [], "sesler": ""}
        elif not isinstance(anlatim, dict):
            anlatim = {"ozet": ad, "dilimler": [], "sesler": ""}
        sonuc.append({
            "scene_no": no,
            "name": ad.strip()[:80],
            "baglanti": baglanti,
            "transition_note_tr": str(sc.get("transition_note_tr") or "").strip()[:400],
            "frames": _kare_sayisi(sc, son_kareli=bool(son) or use_flf, ilk_kareli=bool(ilk) or baglanti == "zincir"),
            "camera_move": sc.get("camera_move") if sc.get("camera_move") in series_ai.ALLOWED_CAMERA_MOVES else "auto",
            "use_flf": use_flf,
            "cast_ids": [str(c) for c in (sc.get("cast_ids") or []) if str(c).strip()][:8],
            "hero_prompt": str(sc.get("hero_prompt") or "").strip()[:4000],
            "hero_image": ilk,
            "hero_url": medya_adresi(ilk),
            "end_prompt": son_istem,
            "end_image": son,
            "end_url": medya_adresi(son),
            "prompt": str(sc.get("prompt") or "").strip()[:10000],
            "anlatim_tr": anlatim,
            **_ek_alanlar(sc, _ayni_sahne(sc, eskiler or [], sira)),
        })
    return sonuc
