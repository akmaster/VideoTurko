"""What the film endpoints read and report: request bodies, media addresses, takes, film versions, film list.

Every function takes srv (studio.server) as its first argument; server.py does not bind this module.
The film folder itself is read through scripts/film_cekimler.py, which rota_film.py and film_yeniden.py
reach as srv.otomatik_film.fc. Status, time left and the render plan are in film_durumu.py.
"""

import functools
import urllib.parse
from pathlib import Path

AYNI_CEKIM = "Bu istem ve tohumla aynı görüntü çıkar. İstemi ya da tohumu değiştirin."
ISTEK_BOZUK = "İstek işlenemedi. Sayfayı yenileyip yeniden deneyin."
FILM_YOK = "Film bulunamadı. Silinmiş ya da taşınmış olabilir."
AZAMI_ISTEM = 20000
ISTEM_UZUN = "İstem en çok 20.000 karakter olabilir."
_GORSEL_UZANTILARI = (".png", ".jpg", ".jpeg", ".webp", ".bmp")


class IstekHatasi(ValueError):
    """Refuses a request; the text is shown to the user as it is."""

    def __init__(self, mesaj: str, kod: int = 400):
        super().__init__(mesaj)
        self.kod = kod


# ---------------------------------------------------------------------------
# Requests
# ---------------------------------------------------------------------------
def tohum_oku(ham) -> int | None:
    """None for null, "" and -1 (choose a random seed); IstekHatasi outside the engine's range."""
    if ham is None or str(ham).strip().lower() in ("", "-1", "null", "none", "random"):
        return None
    try:
        tohum = int(str(ham).strip())
    except ValueError:
        tohum = -1
    if isinstance(ham, bool) or not 0 <= tohum <= 2**31 - 1:
        raise IstekHatasi("Tohum 0 ile 2147483647 arasında bir sayı olmalı.")
    return tohum


def senaryo_kur(srv, body: dict) -> dict:
    """The scenario for a film/start or film/plan body; IstekHatasi when it cannot be rendered."""
    sahneler = body.get("scenes")
    if not isinstance(sahneler, list) or not sahneler:
        raise IstekHatasi("Filmde en az 1 sahne olmalı.")
    if len(sahneler) > 20:
        raise IstekHatasi("Bir filmde en çok 20 sahne olur.")
    sinirlar = functools.cache(lambda: kart_sinirlari(srv))  # asks the card at most once, and only for long scenes
    satirlar = []
    for no, sc in enumerate(sahneler, start=1):
        sc = sc if isinstance(sc, dict) else {}
        istem = str(sc.get("prompt") or sc.get("istem") or "").strip()
        if not istem:
            raise IstekHatasi(f"Sahne {no} istemi boş.")
        baglanti = str(sc.get("baglanti") or ("metin" if no == 1 else "zincir")).lower()
        satir = {
            "sahne": no,
            "ad": str(sc.get("name") or sc.get("ad") or f"Sahne {no}"),
            "istem": istem,
            "kare": sayi_oku(sc.get("frames") or sc.get("kare"), 209 if no == 1 or baglanti in ("kesme", "erime") else 192,
                             f"Sahne {no} kare sayısı"),
            "baglanti": baglanti,
        }
        for i, (anahtar, takma, ne) in enumerate((("ilk_kare", "init_img", "ilk"), ("son_kare", "end_img", "son"))):
            gorsel = _gorsel_yolu(srv, sc.get(takma) or sc.get(anahtar), f"Sahne {no} için seçilen {ne} karenin")
            if gorsel:
                satir[anahtar] = gorsel
                if satir["kare"] > 175 and satir["kare"] > sinirlar()[i]:
                    raise IstekHatasi(f"Sahne {no}: {ne} kare kullanılınca bu kartta en çok {sinirlar()[i]} kare üretilir. "
                                     f"Süreyi kısaltın ya da {ne} kareyi çıkarın.")
        if no > 1 and baglanti == "zincir" and satir["kare"] > 192 and satir["kare"] > sinirlar()[0]:
            raise IstekHatasi(f"Sahne {no}: zincirle bağlı sahne bu kartta en çok {sinirlar()[0]} kare olur. "
                             "Süreyi kısaltın ya da geçişi kesme yapın.")
        if sc.get("seed") not in (None, ""):  # without one the scene uses the film's seed
            tohum = tohum_oku(sc["seed"])
            satir["tohum"] = -1 if tohum is None else tohum
        satirlar.append(satir)
    tohum = tohum_oku(body.get("seed", 42))
    senaryo = {
        "baslik": str(body.get("title") or "Otomatik Film").strip(),
        "tek_asama": bool(body.get("single_process", True)),
        "onayli_mod": bool(body.get("approval_mode", False)),
        "genislik": sayi_oku(body.get("width"), 640, "Genişlik"),
        "yukseklik": sayi_oku(body.get("height"), 384, "Yükseklik"),
        "tohum": -1 if tohum is None else tohum,
        "fps": sayi_oku(body.get("fps"), 24, "Kare hızı"),
        "onbellek": bool(body.get("onbellek", True)),
        "ses_esitle": bool(body.get("ses_esitle", True)),
        "sahneler": satirlar,
    }
    if srv.otomatik_film:
        hatalar = srv.otomatik_film.senaryo_dogrula(senaryo)
        if hatalar:
            raise IstekHatasi(" ".join(hatalar))
    return senaryo


def _gorsel_yolu(srv, ham, ne: str) -> str:
    """Full path of a picture chosen for a scene: a path or /media/ address under girdi/ or runs/."""
    ham = str(ham or "").strip()
    if not ham or ham.lower() in ("none", "null"):
        return ""
    yol = srv.resolve_media_path(ham, [srv.GIRDI_DIR, srv.RUNS_DIR])
    if not yol or not yol.is_file() or yol.suffix.lower() not in _GORSEL_UZANTILARI:
        raise IstekHatasi(f"{ne} dosyası bulunamadı, yeniden ekleyin.")
    return str(yol.resolve())


def sayi_oku(ham, varsayilan: int, ne: str) -> int:
    try:
        return int(ham if ham not in (None, "") else varsayilan)
    except (TypeError, ValueError):
        raise IstekHatasi(f"{ne} bir sayı olmalı.") from None


def onayda_tohum(srv, film_dir: Path, ham, istem: str) -> int | None:
    """Seed for "retry" while the film waits for approval; None lets the engine choose."""
    tohum = tohum_oku(ham)
    if len(istem) > AZAMI_ISTEM:
        raise IstekHatasi(ISTEM_UZUN)
    durum = srv.otomatik_film.so.json_oku(film_dir / "film_durum.json") or {}
    kunye = srv.otomatik_film.fc.etkin_kunye(film_dir, int(durum.get("bekleyen_sahne") or 0))
    if tohum is not None and kunye and tohum == kunye["tohum"] and (istem or kunye["istem"]).strip() == kunye["istem"].strip():
        raise IstekHatasi(AYNI_CEKIM)
    return tohum


# ---------------------------------------------------------------------------
# Media addresses
# ---------------------------------------------------------------------------
def medya_adresi(srv, yol: Path, on_ek: str = "/media/runs/") -> str:
    """Browser address of a file under runs/. It changes with the file, so a player never shows the old one."""
    try:
        st = yol.stat()
        rel = yol.resolve().relative_to(srv.RUNS_DIR.resolve()).as_posix()
    except (OSError, ValueError):
        return ""
    surum = f"{st.st_mtime_ns}_{st.st_size}"
    if on_ek.startswith("/media/"):
        return f"{on_ek}{urllib.parse.quote(rel, safe='/')}?v={surum}"
    return f"{on_ek}{urllib.parse.quote('runs/' + rel, safe='')}&v={surum}"


def _ilk_kare_bilgisi(srv, film_dir: Path, sahne: dict, no: int) -> dict:
    """The picture chosen as the scene's first frame: path to send back as init_img, and its browser address."""
    fc = srv.otomatik_film.fc
    yol = Path(fc.kendi_ilk_karesi(sahne)) if fc.kendi_ilk_karesi(sahne) else None
    if yol and not yol.is_file():  # moved or deleted: the copy kept with the take
        yol = next(iter(sorted(fc.sahne_klasoru(film_dir, no).glob("ilk_kare.*"))), None)
    for kok, ad in ((srv.RUNS_DIR, "runs"), (srv.GIRDI_DIR, "girdi")) if yol else ():
        try:
            rel, st = yol.resolve().relative_to(kok.resolve()).as_posix(), yol.stat()
        except (OSError, ValueError):
            continue
        return {"ilk_kare": f"{ad}/{rel}", "ilk_kare_url": f"/media/{ad}/{urllib.parse.quote(rel, safe='/')}?v={st.st_mtime_ns}"}
    return {"ilk_kare": "", "ilk_kare_url": ""}


def klip_adresleri(srv, klasor: Path, no: int) -> dict:
    """Addresses of one take. preview_url answers with JSON {"video_url"} after making an MP4 the browser can play;
    preview_mp4_url is that MP4 when it already exists. thumb_url is the last frame (first frames of takes look alike)."""
    avi = klasor / "video.avi"
    mp4, son_kare = klasor / "preview.mp4", klasor / f"devir_kare_{no}.png"
    try:
        hazir_mp4 = mp4.stat().st_size > 10000 and mp4.stat().st_mtime >= avi.stat().st_mtime
    except OSError:
        hazir_mp4 = False
    try:
        kare_var = son_kare.stat().st_size > 0
    except OSError:
        kare_var = False
    return {
        "video_url": medya_adresi(srv, avi),
        "preview_url": medya_adresi(srv, avi, "/api/film/preview?path="),
        "preview_mp4_url": medya_adresi(srv, mp4) if hazir_mp4 else "",
        "thumb_url": medya_adresi(srv, son_kare) if kare_var else medya_adresi(srv, avi, "/api/video_thumb?path="),
    }


def biten_klipler(srv, film_dir: Path) -> list[dict]:
    """Finished clips on disk for the live preview strip (no graphics card needed)."""
    klipler = []
    try:
        nolar = sorted(int(d.name[6:]) for d in film_dir.glob("sahne_*") if d.is_dir() and d.name[6:].isdigit())
        for no in nolar:
            avi = film_dir / f"sahne_{no}" / "video.avi"
            if avi.is_file() and avi.stat().st_size > srv.otomatik_film.so.EN_KUCUK_KLIP:
                klipler.append({"scene_no": no, **klip_adresleri(srv, avi.parent, no), "size_mb": _mb(avi)})
    except OSError:
        pass
    return klipler


def _mb(yol: Path) -> float:
    try:
        return round(yol.stat().st_size / (1024 * 1024), 2)
    except OSError:
        return 0.0


# ---------------------------------------------------------------------------
# Takes, versions, list
# ---------------------------------------------------------------------------
def uc_kilidi(srv, film_dir: Path, senaryo: dict, no: int, sinir: int) -> tuple[bool, str]:
    """Can the scene end exactly on the next scene's first frame? (possible, reason when not)"""
    of = srv.otomatik_film
    sahneler = senaryo["sahneler"]
    if no >= len(sahneler):
        return False, "Bu, filmin son sahnesi."
    if not of.fc.zincir_mi(sahneler[no], no + 1):
        return False, "Sonraki sahne zincir değil."
    if of.fc.kendi_son_karesi(sahneler[no - 1]):
        return False, "Bu sahnenin son karesi zaten bir görselle belirlenmiş."
    kare = of.fc.sahne_karesi(sahneler[no - 1], no)
    if kare > sinir:
        return False, f"Bu sahne {kare} kare; bu kartta en çok {sinir} kare olur."
    if not of.fc.etkin_kunye(film_dir, no + 1, senaryo) or not of.film_islemleri.kilit_karesi(film_dir, no, senaryo):
        return False, "Sonraki sahne henüz çekilmedi."
    return True, ""


def kart_sinirlari(srv) -> tuple[int, int]:
    """Longest clips (frames) uret.ps1 accepts on this card with a first frame and with a last frame.

    When nvidia-smi does not answer, the larger limits are used: uret.ps1 checks again before it renders.
    """
    vram = float(srv.get_gpu_info().get("vram_total") or 0)
    sinir = srv.profiller.kare_sinirlari(vram or srv.profiller.KUCUK_KART_MIB)
    return sinir["ilk"], sinir["son"]


def cekim_listesi(srv, film_dir: Path, senaryo: dict, baslik: str) -> dict:
    of = srv.otomatik_film
    fps = int(senaryo.get("fps", 24)) or 24
    sinir = kart_sinirlari(srv)[1]
    sahneler, onceki = [], None
    for no, sahne in enumerate(senaryo.get("sahneler") or [], start=1):
        cekimler = of.fc.cekimleri_listele(film_dir, no, senaryo)
        etkin = next((c for c in cekimler if c["etkin"]), None)
        olur, neden = uc_kilidi(srv, film_dir, senaryo, no, sinir)
        kare = of.fc.sahne_karesi(sahne, no)
        sahneler.append({
            "sahne": no,
            "ad": str(sahne.get("ad") or f"Sahne {no}"),
            "istem": etkin["istem"] if etkin else str(sahne.get("istem") or ""),
            "kare": kare,
            "sure_sn": round(kare / fps, 1),
            "baglanti": of.fc.baglanti_turu(sahne, no),
            "tohum": sahne.get("tohum"),
            **_ilk_kare_bilgisi(srv, film_dir, sahne, no),
            "etkin_cekim": etkin["no"] if etkin else None,
            "bagli_sahneler": of.film_islemleri.hedef_sahneler(film_dir, senaryo, no, "bagli")[1:],
            "uc_kilitli_olur": olur,
            "uc_kilitli_neden": neden,
            "gecis_kopuk": of.fc.zincir_mi(sahne, no) and of.fc.gecis_kopuk(onceki, etkin),
            "cekimler": [{
                "no": c["no"], "etkin": c["etkin"], "tohum": c["tohum"], "istem": c["istem"], "tarih": c.get("tarih"),
                "sure_sn": c.get("sure_sn"), "boyut_mb": _mb(c["klasor"] / "video.avi"),
                **klip_adresleri(srv, c["klasor"], no),
                "kapi": (c.get("kapi") or {}).get("sonuc", ""), "uc_kilitli": bool(c.get("uc_kilitli")),
                "onbellekten": c.get("onbellekten"),
            } for c in cekimler],
        })
        onceki = etkin
    surumler = [{
        "no": s["no"], "etkin": s["etkin"], "tarih": s.get("tarih"), "sure_sn": s.get("sure_sn"),
        "neden": s.get("neden") or "", "sahne": s.get("sahne"),
        "video_url": medya_adresi(srv, s["dosya"]), "boyut_mb": _mb(s["dosya"]),
    } for s in of.fc.surumleri_listele(film_dir)]
    ayarlar = {"tohum": senaryo.get("tohum", 42), "genislik": senaryo.get("genislik", 640), "yukseklik": senaryo.get("yukseklik", 384),
               "fps": fps, **{a: bool(senaryo.get(a, v)) for a, v in (("tek_asama", True), ("onayli_mod", False),
                                                                      ("onbellek", True), ("ses_esitle", True))}}
    return {"film_id": film_dir.name, "baslik": baslik, "ayarlar": ayarlar, "sahneler": sahneler, "surumler": surumler}


def sicrama_uyarisi(srv, film_dir: Path, senaryo: dict, no: int, cekim: dict) -> str:
    """Warning for putting this take into the film: which neighbouring transitions will not match."""
    fc = srv.otomatik_film.fc
    sahneler = senaryo["sahneler"]
    kopuk = []
    if fc.zincir_mi(sahneler[no - 1], no) and fc.gecis_kopuk(fc.etkin_kunye(film_dir, no - 1, senaryo), cekim):
        kopuk.append((no - 1, no))
    if no < len(sahneler) and fc.zincir_mi(sahneler[no], no + 1) \
            and fc.gecis_kopuk(cekim, fc.etkin_kunye(film_dir, no + 1, senaryo)):
        kopuk.append((no, no + 1))
    if not kopuk:
        return ""
    return " ".join(f"Sahne {b}, sahne {a} için seçilen çekimin son karesinden başlamıyor." for a, b in kopuk) \
        + " Geçişte görüntü sıçrayabilir."


def liste_satiri(srv, film_dir: Path, durum: dict, etkin: bool) -> dict:
    of = srv.otomatik_film
    film = str(durum.get("birlesik_film") or "")
    ilk = next((film_dir / f"sahne_{n}" / "video.avi" for n in range(1, int(durum.get("toplam_sahne") or 0) + 1)
                if (film_dir / f"sahne_{n}" / "video.avi").is_file()), None)
    if not etkin and durum.get("durum") in of.film_islemleri.ETKIN_DURUMLAR:
        durum = {**durum, "durum": "durduruldu"}
    return {
        **durum,
        "is_active": etkin,
        "sahne_sayisi": int(durum.get("toplam_sahne") or 0),
        "sure_sn": round(float(durum.get("net_sure_sn") or 0), 1),
        "thumb_url": medya_adresi(srv, ilk, "/api/video_thumb?path=") if ilk else "",
        "video_url": medya_adresi(srv, srv.ROOT / film) if film else "",
        "surum_sayisi": len(of.fc.surumleri_listele(film_dir)),
    }
