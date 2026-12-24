"""Film status as the interface shows it: scenes, the work going on right now, time left and the render plan.

Every function takes srv (studio.server) as its first argument; server.py does not bind this module.
Addresses, takes and versions are in film_bilgi.py.
"""

import threading
import time
from pathlib import Path

from studio.sunucu.film_bilgi import biten_klipler, klip_adresleri, medya_adresi

# Used when the estimate module fails: measured seconds on an 8 GB card at 640x384.
_YEDEK_SURELER = ((56, 163.0), (192, 295.0), (209, 325.0))

NEDEN_METNI = {
    "hazir": "Hiçbir şeyi değişmediği için yeniden çekilmez.",
    "yok": "Bu ayarlarla henüz çekilmedi.",
    "kapi": "Son çekim denetimden geçmedi.",
    "bozuk": "Dosyası okunamadı.",
    "kapali": "Bütün sahneler baştan çekilecek.",
    "rastgele": "Tohum rastgele seçilecek.",
    "istem": "İstem değişti.",
    "tohum": "Tohum değişti.",
    "sure": "Süre değişti.",
    "boyut": "Boyut değişti.",
    "ilk_kare": "İlk kare değişti.",
    "onceki_sahne": "Önceki sahne değişti.",
    "model": "Video modeli değişti.",
}


# ---------------------------------------------------------------------------
# Time
# ---------------------------------------------------------------------------
def yedek_sn(kare: int, genislik: int = 640, yukseklik: int = 384) -> float:
    """Straight lines through the measured points, scaled with the picture area."""
    (k0, s0), (k1, s1) = _YEDEK_SURELER[:2] if kare <= _YEDEK_SURELER[1][0] else _YEDEK_SURELER[1:]
    return max(60.0, (s0 + (kare - k0) * (s1 - s0) / (k1 - k0)) * (genislik * yukseklik) / (640 * 384))


def sure_tahmini(srv, senaryo: dict, satirlar: list[dict], aktif: int | None = None, klasor: Path | None = None,
                 gecen_sn: float = 0.0) -> dict:
    """{"kalan_sn", "toplam_sn", "kaynak", "yazi", "sahneler": [sn]} for scene rows (see _satir), joining included."""
    g, y = int(senaryo.get("genislik", 640)), int(senaryo.get("yukseklik", 384))
    try:
        t = srv.sure_tahmini.film_tahmini(
            satirlar, genislik=g, yukseklik=y, tek_asama=bool(senaryo.get("tek_asama", True)),
            fps=int(senaryo.get("fps", 24)), aktif=aktif, aktif_klasor=klasor, aktif_gecen_sn=gecen_sn)
        return {"kalan_sn": int(t["kalan_sn"]), "toplam_sn": int(t["toplam_sn"]), "kaynak": t["kaynak"],
                "yazi": t.get("yazi", ""), "sahneler": [int(s["sn"]) for s in t["sahneler"]]}
    except Exception as e:
        print(f"[Film] Süre tahmini alınamadı, yedek değerler kullanılıyor: {e}")
    sureler = [yedek_sn(int(s["kare"]), g, y) for s in satirlar]
    kalan = sum(sn for sn, s in zip(sureler, satirlar) if not s.get("hazir"))
    if aktif and not satirlar[aktif - 1].get("hazir"):
        kalan -= min(float(gecen_sn or 0), sureler[aktif - 1] * 0.95)
    return {"kalan_sn": round(kalan), "toplam_sn": round(sum(sureler)), "kaynak": "varsayilan",
            "yazi": f"yaklaşık {max(1, round(kalan / 60))} dk", "sahneler": [round(sn) for sn in sureler]}


def _satir(srv, senaryo: dict, no: int, hazir: bool = False, sure_sn: float | None = None, kilitli: bool = False) -> dict:
    fc = srv.otomatik_film.fc
    sahne = senaryo["sahneler"][no - 1]
    return {
        "kare": fc.sahne_karesi(sahne, no), "baglanti": fc.baglanti_turu(sahne, no), "istem": sahne.get("istem"),
        "ilk_kare": bool(fc.kendi_ilk_karesi(sahne)) or fc.zincir_mi(sahne, no),
        "son_kare": bool(fc.kendi_son_karesi(sahne)) or kilitli,
        "hazir": hazir, "sure_sn": sure_sn,
    }


def yeniden_cekim_suresi(srv, senaryo: dict, hedefler: list[int], kilitli: bool = False) -> dict:
    return sure_tahmini(srv, senaryo, [_satir(srv, senaryo, n, kilitli=kilitli and i == 0) for i, n in enumerate(hedefler)])


# ---------------------------------------------------------------------------
# Film status
# ---------------------------------------------------------------------------
def _sahne_durumu(no: int, guncel: bool, durum: dict, etkin: bool) -> str:
    d, aktif = durum.get("durum"), int(durum.get("aktif_sahne") or 0)
    if d == "onay_bekliyor" and no == durum.get("bekleyen_sahne"):
        return "onay_bekliyor"
    if etkin and d == "calisiyor":
        yc = durum.get("yeniden_cekim")
        if yc and no in yc["hedefler"] and yc["hedefler"].index(no) >= yc["biten"]:
            return "cekiliyor" if no == aktif else "sirada"
        if not yc and no == aktif and str(durum.get("asama") or "").startswith(f"sahne_{no}_"):
            return "cekiliyor"
    if d == "hata" and no == aktif and not guncel:
        return "hata"
    return "hazir" if guncel else "sirada"


def _belli_tohum(tohum) -> int | None:
    """-1 stands for "choose at random" until the engine picks the number."""
    return int(tohum) if int(tohum) >= 0 else None


def sahne_ozetleri(srv, film_dir: Path, senaryo: dict, durum: dict, etkin: bool) -> list[dict]:
    fc = srv.otomatik_film.fc
    fps = int(senaryo.get("fps", 24)) or 24
    sonuc: list[dict] = []
    onceki, onceki_guncel = None, True
    for no, sahne in enumerate(senaryo.get("sahneler") or [], start=1):
        kunye = fc.etkin_kunye(film_dir, no, senaryo)
        zincir = fc.zincir_mi(sahne, no)
        guncel = fc.sahne_guncel(senaryo, no, kunye, onceki) and (onceki_guncel or not zincir)
        kare = fc.sahne_karesi(sahne, no)
        adres = klip_adresleri(srv, fc.sahne_klasoru(film_dir, no), no) if kunye else {}
        sonuc.append({
            "sahne": no,
            "ad": str(sahne.get("ad") or f"Sahne {no}"),
            "baglanti": fc.baglanti_turu(sahne, no),
            "kare": kare,
            "sure_sn": round(kare / fps, 1),
            "tohum": kunye["tohum"] if kunye else _belli_tohum(fc.sahne_tohumu(senaryo, sahne)),
            "durum": _sahne_durumu(no, guncel, durum, etkin),
            "cekim_sayisi": len(fc.cekimleri_listele(film_dir, no, senaryo)),
            "etkin_cekim": kunye["no"] if kunye else None,
            "onbellekten": kunye.get("onbellekten") if kunye else None,
            "kapi": (kunye.get("kapi") or {}).get("sonuc", "") if kunye else "",
            "gecis_kopuk": bool(zincir and fc.gecis_kopuk(onceki, kunye)),
            "cekim_sn": kunye.get("sure_sn") if kunye else None,
            "preview_url": adres.get("preview_url", ""),
            "thumb_url": adres.get("thumb_url", ""),
        })
        onceki, onceki_guncel = kunye, guncel
    return sonuc


def film_suresi(srv, senaryo: dict, durum: dict, sahneler: list[dict], etkin: bool) -> dict:
    """film.tahmin: time left for the running work, or for resuming when nothing runs."""
    yc = durum.get("yeniden_cekim") if etkin else None
    secilen = [o for o in sahneler if not yc or o["sahne"] in yc["hedefler"]]
    cekildi = str(durum.get("asama") or "").endswith("_son_kare_cikarma")
    satirlar = [_satir(srv, senaryo, o["sahne"],
                       hazir=o["durum"] in ("hazir", "onay_bekliyor") or (cekildi and o["durum"] == "cekiliyor"),
                       sure_sn=None if o["onbellekten"] else o["cekim_sn"],
                       kilitli=bool(yc) and yc["kapsam"] == "uc_kilitli") for o in secilen]
    aktif = next((i for i, o in enumerate(secilen, start=1) if o["durum"] == "cekiliyor"), None)
    basladi, klasor = durum.get("sahne_basladi"), durum.get("cekim_klasoru")
    t = sure_tahmini(srv, senaryo, satirlar, aktif=aktif, klasor=srv.otomatik_film.KOK / klasor if klasor else None,
                     gecen_sn=max(0.0, time.time() - float(basladi)) if basladi else 0.0)
    tahminler = t.pop("sahneler")
    if not etkin and durum.get("durum") == "tamamlandi":
        return {**t, "kalan_sn": 0, "yazi": "", "kalan_yazi": "", "yuzde": 100}
    # Measured against the estimates: a copied take took no time and would throw the bar back.
    t["yuzde"] = min(99, max(0, round(100 * (1 - t["kalan_sn"] / max(1, sum(tahminler))))))
    t["kalan_yazi"] = _sure_yazisi(srv, t["kalan_sn"]) + " kaldı" if etkin else ""
    return t


def canli_durum(srv, senaryo: dict, durum: dict, sahneler: list[dict], etkin: bool) -> dict | None:
    """film.canli: what the running job is doing at this moment; None when nothing runs or the film waits for approval."""
    if not etkin or durum.get("durum") != "calisiyor":
        return None
    asama = str(durum.get("asama") or "")
    c = {"sahne": None, "evre": "birlestirme" if asama == "birlestiriliyor" else "hazirlik", "adim": 0, "toplam_adim": 6,
         "yuzde": 0, "gecen_sn": 0, "kalan_sn": None, "asildi": False, "yazi": "",
         "ikinci_deneme": asama.endswith("_guvenli_kurtarma_devrede")}
    no = next((o["sahne"] for o in sahneler if o["durum"] == "cekiliyor"), None)
    if no is None or c["evre"] == "birlestirme":
        return c
    c["sahne"] = no
    if asama.endswith("_son_kare_cikarma"):
        return {**c, "evre": "kapi", "adim": 6, "yuzde": 99}
    klasor, basladi = durum.get("cekim_klasoru"), durum.get("sahne_basladi")
    if klasor and basladi and asama.endswith(("_uretiliyor", "_guvenli_kurtarma_devrede")):
        c["gecen_sn"] = round(max(0.0, time.time() - float(basladi)))
        satir = _satir(srv, senaryo, no, kilitli=(durum.get("yeniden_cekim") or {}).get("kapsam") == "uc_kilitli")
        try:
            k = srv.sure_tahmini.kalan_tahmini(
                srv.otomatik_film.KOK / klasor, c["gecen_sn"], kare=satir["kare"], genislik=int(senaryo.get("genislik", 640)),
                yukseklik=int(senaryo.get("yukseklik", 384)), tek_asama=bool(senaryo.get("tek_asama", True)),
                ilk_kare=satir["ilk_kare"], son_kare=satir["son_kare"],
                istem_boyu=len(str(satir["istem"] or "").encode("utf-8", "replace")))
            c.update({a: k[a] for a in ("evre", "adim", "toplam_adim", "yuzde", "kalan_sn", "asildi", "yazi")})
        except Exception as e:
            print(f"[Film] Sahnenin evresi okunamadı: {e}")
            c.update({"adim": int(durum.get("adim") or 0), "evre": "ornekleme" if durum.get("adim") else "metin"})
        if c["evre"] == "bitti":
            c.update({"evre": "kapi", "adim": c["toplam_adim"], "yuzde": 99})
    return c


def _sure_yazisi(srv, sn: float) -> str:
    try:
        return srv.sure_tahmini.sure_yazisi(sn)
    except Exception:
        return f"{max(1, round(sn / 60))} dk"


def film_durumu(srv, film_dir: Path) -> tuple[dict | None, bool]:
    """(film_durum.json plus everything the interface shows next to it, is a job working on the film?).

    None when the film has no status file.
    """
    of = srv.otomatik_film
    toparla(srv, film_dir)
    # Asked before and after reading: a job that ends in between must not look like "rendering, but not active",
    # or the interface would stop asking and never show the result.
    etkin = srv.surec.film_etkin_mi(film_dir.name)
    durum = of.so.json_oku(film_dir / "film_durum.json")
    etkin = etkin or srv.surec.film_etkin_mi(film_dir.name)
    if durum is None:
        return None, etkin
    # Studio closed a moment ago and is open again: toparla() still waits. "Not active" would end the questions here.
    if durum.get("durum") in of.film_islemleri.ETKIN_DURUMLAR:
        etkin = etkin or of.film_islemleri.taze_mi(film_dir)
    film = str(durum.get("birlesik_film") or "")
    if film and (srv.ROOT / film).is_file():
        durum["video_url"] = medya_adresi(srv, srv.ROOT / film) or f"/media/{film.replace(chr(92), '/')}"
    durum["completed_clips"] = biten_klipler(srv, film_dir)
    senaryo = of.so.json_oku(film_dir / "senaryo.json") or {}
    durum.setdefault("tohum", _belli_tohum(senaryo.get("tohum", 42)))
    durum.setdefault("yeniden_cekim", None)
    durum.setdefault("son_islem", None)
    try:
        durum["sahneler"] = sahne_ozetleri(srv, film_dir, senaryo, durum, etkin)
        durum["tahmin"] = film_suresi(srv, senaryo, durum, durum["sahneler"], etkin)
        durum["canli"] = canli_durum(srv, senaryo, durum, durum["sahneler"], etkin)
    except (OSError, ValueError, KeyError, TypeError, IndexError) as e:
        print(f"[Film] {film_dir.name} sahneleri okunamadı: {e}")
        durum.setdefault("sahneler", [])
        durum.setdefault("tahmin", None)
        durum.setdefault("canli", None)
    durum["surum_sayisi"] = len(of.fc.surumleri_listele(film_dir))
    return durum, etkin


_toparlama_hatalari: dict[str, float] = {}
_toparlama_kilidi = threading.Lock()


def toparla(srv, film_dir: Path) -> None:
    """Finishes or undoes work that a Studio shutdown cut short. Nothing happens while a job runs on the film."""
    with _toparlama_kilidi:
        if time.monotonic() - _toparlama_hatalari.get(film_dir.name, -60.0) < 30:
            return
    try:
        srv.otomatik_film.film_islemleri.kurtar(
            film_dir, kok=srv.otomatik_film.KOK, etkin_mi=lambda: srv.surec.film_etkin_mi(film_dir.name))
    except Exception as e:  # disk full, file open elsewhere: the journal stays, the next look tries again
        print(f"[Film] {film_dir.name} toparlanamadı: {e}")
        with _toparlama_kilidi:
            _toparlama_hatalari[film_dir.name] = time.monotonic()


# ---------------------------------------------------------------------------
# Render plan
# ---------------------------------------------------------------------------
def plan(srv, senaryo: dict, film_id: str = "") -> dict:
    """Which scenes are ready and which will be rendered if this scenario starts now."""
    of = srv.otomatik_film
    onceki = srv.FILM_JOBS_DIR / film_id if film_id else None
    satirlar = of.film_kosu.planla(senaryo, srv.FILM_JOBS_DIR, of.KOK, onceki)
    t = sure_tahmini(srv, senaryo, [_satir(srv, senaryo, s["sahne"], hazir=s["hazir"]) for s in satirlar])
    sahneler = [{
        "sahne": s["sahne"], "hazir": s["hazir"], "neden": NEDEN_METNI[s["neden"]], "neden_kodu": s["neden"],
        "tahmini_sn": 0 if s["hazir"] else sn,
    } for s, sn in zip(satirlar, t["sahneler"])]
    hazir = sum(s["hazir"] for s in sahneler)
    return {"sahneler": sahneler, "hazir_sayisi": hazir, "cekilecek_sayisi": len(sahneler) - hazir,
            "toplam_tahmini_sn": t["kalan_sn"], "kaynak": t["kaynak"], "yazi": t["yazi"]}
