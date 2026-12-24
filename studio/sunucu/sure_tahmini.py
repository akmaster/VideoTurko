"""Time estimates learned from the user's own finished jobs.

sure_kayitlari.py collects the measured times, sure_modeli.py turns them into an estimate; this
module decides which records still apply (card, engine, speed setting) and answers the requests.
With enough runs in the same setting the estimate is their median, otherwise it is scaled from
similar runs, and with no runs at all it is a cautious default for the card class.

Shared state, constants and every server-level function are reached through ``srv`` (studio.server,
or __main__ when server.py runs directly). Routes are listed in the two tables at the end of the
file and served by ek_rotalar.py.
"""

import os
import threading
import time
from typing import NamedTuple

from . import sure_kayitlari
from .sure_modeli import Ayar, SureModeli, yanit

srv = None  # bound by studio/server.py at import time

SAHNE_ARASI_SN = 4.0      # surec acilisi ve devir karesi
BIRLESTIRME_SN = 3.0      # film birlestirme: sabit yuk ve filmin saniyesi basina pay (4 cekirdekte olculdu)
BIRLESTIRME_ORAN = 0.13


class Baglam(NamedTuple):
    """Kayitlarin gecerli oldugu ortam; bos alan bilinmiyor demektir."""
    kart: str = ""
    kart_ad: str = ""
    vram: int = 0
    motor: str = ""
    motor_zamani: float = 0.0
    hiz: str = ""               # olculmus hiz ayarinin adi; bos: varsayilan ayar
    hiz_zamani: float = 0.0


_kilit = threading.Lock()
_kart: dict = {"zaman": 0.0, "bilgi": ("", "", 0), "hazir": threading.Event()}
_modeller: dict = {}


def _kart_sinifi(cc: float) -> str:
    """scripts/kart_tablosu.json: compute capability -> log.txt'de gecen kart sinifi."""
    for s in sure_kayitlari.json_oku(srv.ROOT / "scripts" / "kart_tablosu.json").get("kartlar") or []:
        if s.get("uretici") == "nvidia" and s.get("cc_min", 99) <= cc < s.get("cc_max", 0):
            return str(s.get("id") or "")
    return ""


def _kart_oku() -> None:
    try:
        g = srv.get_gpu_info()
        if g.get("available"):
            _kart["bilgi"] = (_kart_sinifi(float(g.get("compute_cap") or 0)), str(g.get("name") or ""),
                              int(g.get("vram_total_mb") or g.get("vram_total") or 0))
    except Exception:
        pass   # kart okunamazsa kayitlar kartsiz karsilastirilir
    finally:
        _kart["hazir"].set()


def _baglam() -> Baglam:
    with _kilit:
        if time.monotonic() - _kart["zaman"] > 600 or not _kart["zaman"]:   # nvidia-smi pahali: istekte beklenmez
            _kart["zaman"] = time.monotonic()
            threading.Thread(target=_kart_oku, name="sure-kart", daemon=True).start()
    _kart["hazir"].wait(1.0)
    motor, zaman = "", 0.0
    try:
        motor = str(sure_kayitlari.json_oku(srv.ROOT / "engine" / "secili_motor.json").get("motor") or "").lower()
        for ad in ("sd-cli.exe", "sd-cli"):
            if (srv.get_engine_dir() / ad).is_file():
                d = os.stat(srv.get_engine_dir() / ad)
                zaman = max(d.st_mtime, d.st_ctime)
                break
    except Exception:
        pass
    return Baglam(*_kart["bilgi"], motor, zaman, *_etkin_hiz())


def _etkin_hiz() -> tuple[str, float]:
    dosya = srv.RUNS_DIR / "hiz_ayari.json"
    aday = str(sure_kayitlari.json_oku(dosya).get("aday") or "").lower()
    try:
        return (aday, dosya.stat().st_mtime) if aday and aday != "varsayilan" else ("", 0.0)
    except OSError:
        return "", 0.0


def _uygunluk(k: dict, b: Baglam) -> int:
    """2: ayni ortam, 1: eski motor surumu ya da baska hiz ayari, 0: baska kart ya da motor."""
    if (b.kart and k.get("kart", b.kart) != b.kart) or (b.vram and abs(k.get("vram", b.vram) - b.vram) > 0.03 * b.vram):
        return 0
    if b.kart_ad and k.get("kart_ad") and k["kart_ad"].lower().split("geforce ")[-1] != b.kart_ad.lower().split("geforce ")[-1]:
        return 0
    stok = lambda ad: ad.startswith("stock")
    if k["mod"] == "video" and b.motor and k.get("motor") and (stok(b.motor) or stok(k["motor"])) and k["motor"] != b.motor:
        return 0
    hiz = k.get("hiz", "")
    adi_baska = hiz and b.hiz and k["zaman"] >= b.hiz_zamani and not k.get("olcum")    # ayni ayarin baska yazilisi
    if k["mod"] == "video" and hiz != b.hiz and not adi_baska:
        return 1
    return 1 if max(k["zaman"], k.get("yer", 0)) < b.motor_zamani - 3600 else 2


def _uygulanan(kayitlar, b: Baglam) -> Baglam:
    """uret.ps1 kart, surucu ya da motor degisince olculmus hiz ayarini yok sayar. Ayar dosyasi dursa da son
    iki uretim ayarsiz yapildiysa (hic yoksa: motor ayardan yeniyse) varsayilan ayar gecerlidir."""
    if not b.hiz:
        return b
    sinir = max(b.hiz_zamani, b.motor_zamani)
    son = [k for k in kayitlar if k["mod"] == "video" and k["zaman"] > sinir and not k.get("olcum")][:2]
    uygulandi = any(k.get("hiz") for k in son) if son else b.hiz_zamani >= b.motor_zamani - 3600
    return b if uygulandi else b._replace(hiz="", hiz_zamani=0.0)


def _arsiv():
    return sure_kayitlari.arsiv(srv.RUNS_DIR, srv.JOBS_DIR, srv.MCP_JOBS_DIR, srv.FILM_JOBS_DIR)


def _model(mod: str, foto: str, b: Baglam) -> SureModeli:
    a = _arsiv()
    kayitlar = a.kayitlar()
    anahtar = (a.dosya, mod, foto)
    with _kilit:
        durum, sonuc = _modeller.get(anahtar, (None, None))
    if durum == (a.surum, b):
        return sonuc
    ortam = _uygulanan(kayitlar, b)
    aday = [(k, _uygunluk(k, ortam)) for k in kayitlar if k["mod"] == mod and k.get("foto", "") == foto]
    sonuc = SureModeli([k for k, u in aday if u == 2], [k for k, u in aday if u == 1])
    with _kilit:
        _modeller[anahtar] = ((a.surum, b), sonuc)
    return sonuc


def _varsayilan(q: Ayar, b: Baglam) -> dict:
    metin, ornekleme, diger = q.referans()
    carpan = 1.0
    if q.mod == "video":
        if 0 < b.vram < 6000:       # olculen: GTX 1050 Ti 4 GB, 56 kare 641 sn, 209 kare 3420 sn
            carpan = 7.05 * (q.jeton / 4080) ** 0.594
        elif b.vram < 7900 or b.kart in ("", "pascal", "turing_volta"):
            carpan = 1.7            # olculmedi
    ornekleme, diger = ornekleme * carpan, diger * carpan
    sn = metin + ornekleme + diger
    return yanit(sn, sn * 0.65, sn * 1.8, 0, "varsayilan", metin, ornekleme, ayni=0)


# ---------------------------------------------------------------------------
# Kullaniciya gorunen cumleler (metin rehberi 4.6)
# ---------------------------------------------------------------------------
def sure_yazisi(sn: float) -> str:
    """20 sn, 5 dk, 1 sa 10 dk"""
    if sn < 57.5:
        return f"{max(5, int(sn / 5 + 0.5) * 5)} sn"
    dk = max(1, int(sn / 60 + 0.5))
    if dk < 60:
        return f"{dk} dk"
    dk = int(dk / 5 + 0.5) * 5
    return f"{dk // 60} sa" + (f" {dk % 60} dk" if dk % 60 else "")


def _aralik_yazisi(alt: float, ust: float) -> str:
    a, u = sure_yazisi(alt), sure_yazisi(ust)
    if a == u:
        return f"yaklaşık {a}"
    if a.count(" ") == u.count(" ") == 1 and a.split()[1] == u.split()[1]:
        return f"{a.split()[0]}-{u}"
    if ust < 7200:
        return f"{max(1, int(alt / 60 + 0.5))}-{int(ust / 60 + 0.5)} dk"
    return f"{a}-{u}"


def _yazi(t: dict) -> dict:
    """Arayuzun oldugu gibi gosterecegi metin: gorunen sure ve neye dayandigi."""
    if t["kaynak"] == "kayitlar":
        return {"gorunen": f"yaklaşık {sure_yazisi(t['sn'])}", "ipucu": f"Son {t['ornek']} üretime göre."}
    if t["kaynak"] == "benzer":
        return {"gorunen": _aralik_yazisi(t["alt_sn"], t["ust_sn"]),
                "ipucu": f"Benzer {t['ornek']} üretime göre, kaba tahmin."}
    return {"gorunen": f"yaklaşık {sure_yazisi(t['sn'])}",
            "ipucu": "Bu ayarla henüz üretim yok. Benzer kartlara göre kaba tahmin."}


def _kalan_yazisi(kalan: float, asildi: bool) -> str:
    if asildi:
        return "Beklenenden uzun sürüyor"
    return "1 dakikadan az kaldı" if kalan < 57.5 else f"{sure_yazisi(kalan)} kaldı"


# ---------------------------------------------------------------------------
# Tek uretim
# ---------------------------------------------------------------------------
def _foto_boyutu(foto: str, w: int, h: int) -> tuple[int, int]:
    """uretim.py'nin uygulayacagi boyut."""
    if not (256 <= w <= 2048 and 256 <= h <= 2048 and w % 32 == 0 and h % 32 == 0):
        w, h = (768, 1344) if w < h else (1344, 768) if w > h else (1024, 1024)
    if foto == "realvis_xl" and max(w, h) < 1024:
        w, h = (832, 1216) if w < h else (1216, 832) if w > h else (1024, 1024)
    return w, h


def tahmin_et(kare, genislik=640, yukseklik=384, tek_asama=True, ilk_kare=False, son_kare=False,
              mod="video", foto_model="", profil="", adim=None, adet=1, tam_vram=False, istem_boyu=0) -> dict:
    """Bir uretimin suresi, saniye (sozlesme bolum 5). kaynak: "kayitlar" ayni ayardaki uretimlerin ortancasi,
    "benzer" baska uzunluk ya da boyuttaki uretimlerden olcekleme, "varsayilan" hic kayit yok.
    istem_boyu: istemin UTF-8 bayt sayisi; metin kodlama suresi boyla degisiyorsa hesaba girer."""
    kare, w, h = int(kare or 0), int(genislik), int(yukseklik)
    foto = str(foto_model or "z_image_turbo").strip().lower() if mod in ("photo", "foto") else ""
    if foto == "minimax_h3":        # bu motor fotografi 56 karelik video olarak ceker (uretim.py)
        foto, kare, w, h = "", 56, *((384, 640) if h > w else (640, 384))
    _arsiv().yenile()       # kart okunurken tarama yurusun
    b = _baglam()
    if foto:
        w, h = _foto_boyutu(foto, w, h)
        q = Ayar("photo", foto, 1, w * h, bool(ilk_kare) and not foto.startswith("qwen"), False, False, "",
                 int(adim or sure_kayitlari.FOTO_ADIM.get(foto, 20)), max(1, int(adet or 1)), bool(tam_vram))
    else:
        q = Ayar("video", "", kare, w * h, bool(ilk_kare), bool(son_kare), False, str(profil or "").lower(), 6, 1, False)
    model = _model(q.mod, q.foto, b)
    if not foto and not tek_asama and not (b.motor or model.motor).startswith("stock"):
        # scripts/uret.ps1: hazir motorda iki asama yoktur; yamali motorda 7680 jetondan sonra baslar
        q = q._replace(iki=q.jeton > 7680 or (q.son and b.vram < srv.profiller.KUCUK_KART_MIB))
    t = model.tahmin(q, int(istem_boyu or 0)) or _varsayilan(q, b)
    return {**t, "yazi": _yazi(t)}


# ---------------------------------------------------------------------------
# Suren is ve film
# ---------------------------------------------------------------------------
def _kalan(t: dict, e: dict, gecen: float | None) -> float:
    """Kalan saniye: evre bilgisi gecen sureden guvenilirdir; olculen adim hizi beklenenin yerini alir."""
    metin, ornekleme, evre = t["metin_sn"], t["ornekleme_sn"], e.get("evre")
    if not evre:        # gunluk yok: yalniz gecen sure
        return max(t["sn"] - (gecen or 0.0), 0.05 * t["sn"])
    once, sonra = t["diger_sn"] * 0.2, t["diger_sn"] * 0.8    # model acilisi; VAE, kayit ve kapi
    if evre == "bitti":
        return 0.0
    evrede = e.get("evre_sn", 0.0)
    if evre in ("hazirlik", "metin"):
        return max(once + metin - (evrede if gecen is None else gecen), 0.08 * metin) + ornekleme + sonra
    if evre == "ornekleme":
        n, biten = e["toplam_adim"], e["adim"]
        beklenen = hiz = max(0.01, ornekleme / n)
        if biten and e.get("adim_sn"):
            hiz = (biten * e["adim_sn"] + 0.5 * beklenen) / (biten + 0.5)
        return max(0.0, n - biten - e.get("kesir", 0.0)) * hiz + sonra * min(1.6, max(0.8, hiz / beklenen))
    if gecen is not None and not e.get("gecis_goruldu"):    # izleme bu evrenin ortasinda basladi
        evrede = max(evrede, gecen - once - metin - e.get("ornekleme_sn", ornekleme) - (0.7 * sonra if evre == "kapi" else 0))
    return max(sonra - evrede, 0.12 * sonra) if evre == "cozme" else max(0.3 * sonra - evrede, 2.0)


# klasor -> evre, ilk ve son goruldugu an, oncekinden gecisi goruldu mu. Gunluk satirlarinda saat yok; suren
# gunlugun dosya saatine de bakilmaz: Windows acik dosyanin saatini gec yazar.
_evreler: dict = {}


def _evre(klasor, adim_sayisi: int) -> dict:
    e = sure_kayitlari.evre_oku(klasor, adim_sayisi)
    simdi = time.monotonic()
    with _kilit:
        o = _evreler.get(str(klasor))
        if not o or o["evre"] != e["evre"]:
            if len(_evreler) > 200:
                _evreler.clear()
            goruldu = bool(o) and simdi - o["son"] < 15
            o = _evreler[str(klasor)] = {"evre": e["evre"], "ilk": simdi, "goruldu": goruldu}
        o["son"] = simdi
        return {**e, "evre_sn": simdi - o["ilk"], "gecis_goruldu": o["goruldu"]}


def kalan_tahmini(klasor=None, gecen_sn=None, evre=None, **ayar) -> dict:
    """Suren uretimin kalan suresi. klasor: gunluklerin yazildigi klasor (log.txt, ham_out_*).
    gecen_sn: baslangictan bu yana (biliniyorsa). ayar: tahmin_et ile ayni adlar."""
    t = tahmin_et(**ayar)
    adim_sayisi = 6
    if ayar.get("mod") in ("photo", "foto"):
        foto = str(ayar.get("foto_model") or "z_image_turbo").strip().lower()
        adim_sayisi = int(ayar.get("adim") or sure_kayitlari.FOTO_ADIM.get(foto, 6))
    e = dict(evre or {})
    if klasor is not None:
        e = _evre(klasor, adim_sayisi)
    e.setdefault("toplam_adim", adim_sayisi)
    e.setdefault("adim", 0)
    kalan = _kalan(t, e, gecen_sn)
    oran = kalan / t["sn"]
    asildi = bool(kalan) and (gecen_sn or 0) > 1.15 * t["ust_sn"]
    # Ilerleme suren isin kendi hizina gore: gecen / (gecen + kalan); gecen bilinmiyorsa tahmine gore
    yuzde = 100.0 * (gecen_sn / (gecen_sn + kalan) if gecen_sn else 1 - min(1.0, oran)) if kalan else 100.0
    return {"kalan_sn": round(kalan), "alt_sn": round(kalan * t["alt_sn"] / t["sn"]),
            "ust_sn": round(kalan * t["ust_sn"] / t["sn"]), "toplam_sn": t["sn"], "evre": e.get("evre", "hazirlik"),
            "adim": e["adim"], "toplam_adim": e["toplam_adim"], "yuzde": round(min(99.0, yuzde) if kalan else 100.0),
            "kaynak": t["kaynak"], "ornek": t["ornek"], "asildi": asildi, "yazi": _kalan_yazisi(kalan, asildi)}


def is_tahmini(meta: dict, klasor) -> dict:
    """Studio ya da MCP isinin (job.json) kalan suresi."""
    foto = bool(meta.get("is_photo") or meta.get("mode") == "photo")
    ozel = meta.get("photo_overrides") if isinstance(meta.get("photo_overrides"), dict) else {}
    try:
        gecen = max(0.0, time.time() - time.mktime(time.strptime(str(meta.get("started"))[:19], "%Y-%m-%dT%H:%M:%S")))
    except (ValueError, OverflowError):
        gecen = None
    return kalan_tahmini(
        klasor, gecen, kare=meta.get("frames") or 209, genislik=meta.get("width") or 640, yukseklik=meta.get("height") or 384,
        ilk_kare=bool(meta.get("init_img") or meta.get("init_image")), son_kare=bool(meta.get("end_img")),
        mod="photo" if foto else "video", foto_model=meta.get("photo_model") or "", profil=meta.get("profile") or "",
        adim=ozel.get("steps"), adet=meta.get("batch_count") or 1, tam_vram=meta.get("vram_mode") == "full",
        istem_boyu=len(str(meta.get("prompt") or "").encode("utf-8", "replace")))


def kalan_sn(klasor=None, gecen_sn=None, evre=None, **ayar) -> int:
    return kalan_tahmini(klasor, gecen_sn, evre, **ayar)["kalan_sn"]


def film_tahmini(sahneler, genislik=640, yukseklik=384, tek_asama=True, fps=24, aktif=None, aktif_klasor=None,
                 aktif_gecen_sn=None, birlestirme=True) -> dict:
    """Filmin toplam ve kalan suresi, birlestirme payiyla.
    sahneler: senaryo sahneleri (kare ya da frames, baglanti, ilk_kare ya da init_img, son_kare ya da end_img).
    Istege bagli sahne alanlari: hazir (cekilmeyecek ya da bitmis), sure_sn (biten cekimin gercek suresi).
    aktif: su anda cekilen sahnenin numarasi (1'den baslar); aktif_klasor onun gunluk klasoru."""
    satirlar, kalan, toplam, bagimsiz, ortak, video_sn, ornekler = [], 0.0, 0.0, 0.0, 0.0, 0.0, {}
    for i, s in enumerate(sahneler or [], start=1):
        bag = str(s.get("baglanti") or ("metin" if i == 1 else "zincir")).lower()
        ilk = bool(s.get("ilk_kare") or s.get("init_img") or (i > 1 and bag == "zincir"))
        kare = int(s.get("kare") or s.get("frames") or (192 if ilk else 209))
        ayar = dict(kare=kare, genislik=genislik, yukseklik=yukseklik, tek_asama=tek_asama, ilk_kare=ilk,
                    son_kare=bool(s.get("son_kare") or s.get("end_img")),
                    istem_boyu=len(str(s.get("istem") or s.get("prompt") or "").encode("utf-8", "replace")))
        t = tahmin_et(**ayar)
        hazir = bool(s.get("hazir"))
        sn = 0.0 if hazir else float(t["sn"])
        if i == aktif and not hazir:
            sn = float(kalan_sn(aktif_klasor, aktif_gecen_sn, **ayar))
        satirlar.append({"sahne": i, "sn": t["sn"], "kalan_sn": round(sn), "kaynak": t["kaynak"], "hazir": hazir})
        video_sn += kare / max(1, fps)
        toplam += float(s.get("sure_sn") or 0) if hazir else t["sn"]
        if not hazir:
            kalan += sn
            yari = (t["ust_sn"] - t["alt_sn"]) / 2 * sn / t["sn"]
            bagimsiz += (0.8 * yari) ** 2     # sahneden sahneye oynama birbirini goturur
            ortak += 0.6 * yari               # tahminin kendi hatasi butun sahnelerde ayni yondedir
            ornekler[(t["kaynak"], kare, ilk)] = t["ornek"]
            if i < len(sahneler):
                kalan, toplam = kalan + SAHNE_ARASI_SN, toplam + SAHNE_ARASI_SN
    ek = BIRLESTIRME_SN + BIRLESTIRME_ORAN * video_sn if birlestirme and satirlar else 0.0
    kalan, toplam = kalan + ek, toplam + ek
    pay = (bagimsiz + ortak ** 2) ** 0.5
    kaynaklar = {k for k, _, _ in ornekler}
    kaynak = next((k for k in ("varsayilan", "benzer", "kayitlar") if k in kaynaklar), "kayitlar" if satirlar else "varsayilan")
    ornek = max(sum(n for (k, _, _), n in ornekler.items() if k == "kayitlar"),
                max((n for (k, _, _), n in ornekler.items() if k == "benzer"), default=0))
    return {"sn": round(kalan), "alt_sn": round(max(ek, kalan - pay)), "ust_sn": round(kalan + pay), "ornek": ornek,
            "kaynak": kaynak, "kalan_sn": round(kalan), "toplam_sn": round(toplam), "birlestirme_sn": round(ek),
            "sahneler": satirlar, "yazi": f"yaklaşık {sure_yazisi(kalan)}" if satirlar else ""}


# ---------------------------------------------------------------------------
# Rotalar
# ---------------------------------------------------------------------------
def _sorgu(query, ad, varsayilan=""):
    return (query.get(ad) or [varsayilan])[0]


def _ayar_sorgusu(query) -> dict:
    """Ortak sorgu alanlari; gecersiz sayida ValueError."""
    evet = lambda ad, v: str(_sorgu(query, ad, v)).strip().lower() in ("1", "true", "evet")
    a = {"genislik": int(_sorgu(query, "genislik", 640)), "yukseklik": int(_sorgu(query, "yukseklik", 384)),
         "tek_asama": evet("tek_asama", "1"), "ilk_kare": evet("ilk_kare", "0"), "son_kare": evet("son_kare", "0"),
         "profil": _sorgu(query, "profil")}
    if not (64 <= a["genislik"] <= 4096 and 64 <= a["yukseklik"] <= 4096):
        raise ValueError
    return a


def _estimate(handler, query):
    try:
        a = _ayar_sorgusu(query)
        mod = _sorgu(query, "mod", "video").lower()
        kare = int(_sorgu(query, "kare", 209 if mod == "video" else 1))
        adet, boy = int(_sorgu(query, "adet", 1)), int(_sorgu(query, "istem_boyu", 0))
        if mod not in ("video", "photo", "foto") or not (1 <= kare <= 2000 and 1 <= adet <= 8 and 0 <= boy <= 100000):
            raise ValueError
    except ValueError:
        return handler.send_error_json("Süre hesaplanamadı. Kare sayısı ya da boyut geçersiz.", 400)
    t = tahmin_et(kare, mod=mod, foto_model=_sorgu(query, "foto_model"), adet=adet, istem_boyu=boy,
                  tam_vram=_sorgu(query, "vram_mode") == "full", **a)
    handler.send_json({"success": True, "tahmin": t})


def _estimate_job(handler, query):
    jid = _sorgu(query, "job_id")
    meta = srv.get_job_meta(jid)
    if not meta:
        return handler.send_error_json("İş bulunamadı.", 404)
    if srv.get_job_state(meta) != "running":
        return handler.send_json({"success": True, "job_id": jid, "calisiyor": False, "tahmin": None})
    klasor = next(k / jid for k in (srv.JOBS_DIR, srv.MCP_JOBS_DIR) if (k / jid / "job.json").exists())
    handler.send_json({"success": True, "job_id": jid, "calisiyor": True, "tahmin": is_tahmini(meta, klasor)})


def _estimate_table(handler, query):
    try:
        a = _ayar_sorgusu(query)
    except ValueError:
        return handler.send_error_json("Süre hesaplanamadı. Boyut geçersiz.", 400)
    kareler = {}
    for kare in srv.VALID_FRAMES:
        t = tahmin_et(kare, **a)
        kareler[str(kare)] = {ad: t[ad] for ad in ("sn", "alt_sn", "ust_sn", "ornek", "kaynak", "yazi")}
    arsiv = _arsiv()
    handler.send_json({
        "success": True, "kareler": kareler, "taraniyor": arsiv.taraniyor,
        "kayit_sayisi": sum(1 for k in arsiv.kayitlar() if k["mod"] == "video"),
        "guncelleme": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(arsiv.son_tarama)) if arsiv.son_tarama else None,
    })


GET_ROTALARI = {"/api/estimate": _estimate, "/api/estimate/table": _estimate_table, "/api/estimate/job": _estimate_job}
POST_ROTALARI = {}
