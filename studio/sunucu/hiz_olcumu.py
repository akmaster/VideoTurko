"""Speed test of the user's card and the active speed setting.

scripts/hiz_olc.py does the measuring: it renders one short synthetic scene with the default setting and
with each candidate and writes runs/hiz_olcumu/<date>/olcum.json. This module starts and stops that script
while it holds the graphics card, reports the state, and writes runs/hiz_ayari.json when the user applies
a measured candidate. uret.ps1 reads that file and ignores it on another card, driver or engine; the rules
are in scripts/hiz_ayari.py.

GET  /api/speed/status     card, active setting, last finished test, progress of a running one
POST /api/speed/benchmark  {}  starts the test (409 while the card is busy)
POST /api/speed/cancel     {}  stops it; the setting does not change
POST /api/speed/apply      {aday, onay}  "varsayilan" goes back; onay is needed for a different-looking result

Shared state, constants and every server-level function are reached through ``srv`` (studio.server,
or __main__ when server.py runs directly). Routes are listed in the two tables at the end of the
file and served by ek_rotalar.py.
"""

import os
import subprocess
import sys
import threading
import time
import urllib.parse

import hiz_ayari
import hiz_olc

srv = None  # bound by studio/server.py at import time

KIMLIK = "hiz_olcumu"
ORTAM_OMRU_SN = 30.0
DURMA_SURESI_SN = 30.0      # hiz_olc.py stops uret.ps1 within about 20 s; after this it is killed
KOSU_SAYISI = 3             # usual length of a test: default, the combined candidate, one more

_kilit = threading.Lock()
_ortam_kilidi = threading.Lock()
_ortam = {"zaman": None, "kok": None, "deger": None}
_is = {"surec": None, "dur": threading.Event(), "basladi": 0.0, "hata": "", "tahmin_sn": 0.0}


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------
def _ortami_oku(taze: bool = False) -> dict:
    """{"kart", "motor", "neden"} of hiz_olc.ortam_oku. nvidia-smi is slow, so the answer is kept for a while."""
    with _ortam_kilidi:
        o = _ortam
        if taze or o["zaman"] is None or o["kok"] != srv.ROOT or time.monotonic() - o["zaman"] > ORTAM_OMRU_SN:
            o.update(deger=hiz_olc.ortam_oku(srv.ROOT), kok=srv.ROOT, zaman=time.monotonic())
        return o["deger"]


def _suruyor() -> bool:
    return srv.surec.mesgul_tutuyor_mu(KIMLIK)


def _olcumler():
    """Records of the tests, newest first."""
    kok = srv.RUNS_DIR / "hiz_olcumu"
    try:
        klasorler = sorted((k for k in kok.iterdir() if k.is_dir()), key=lambda k: k.name, reverse=True)
    except OSError:
        return
    for k in klasorler:
        veri = hiz_ayari.json_oku(k / "olcum.json")
        if veri:
            yield veri


def _son_olcum() -> dict | None:
    """The newest test that ran to the end; a stopped or failed one never replaces it."""
    return next((v for v in _olcumler() if v.get("durum") == "bitti"), None)


def _plan(etkin: dict) -> tuple[int, float]:
    """(frames of the test video, expected seconds of one run with the default setting)."""
    kazanc = etkin.get("kazanc_yuzde")      # the estimate is for the active setting
    oran = 1 / (1 - kazanc / 100) if isinstance(kazanc, (int, float)) and 0 < kazanc < 90 else 1.0
    kare = hiz_olc.plan(oran * srv.sure_tahmini.tahmin_et(hiz_olc.KARE_UZUN)["sn"])
    return kare, float(oran * srv.sure_tahmini.tahmin_et(kare)["sn"])


def _satir_yaniti(satir: dict, olcum: str) -> dict:
    alanlar = ("aday", "ad", "aciklama", "metin_sn", "ornekleme_sn", "toplam_sn", "kazanc_yuzde", "benzerlik", "goruntu_ayni",
               "kapi", "bellek_mb", "durum", "neden")
    d = {a: satir.get(a) for a in alanlar}
    yol = satir.get("karsilastirma")
    d["karsilastirma_url"] = "/media/runs/hiz_olcumu/" + urllib.parse.quote(f"{olcum}/{yol}") if yol else ""
    return d


def _son_olcum_yaniti(son: dict | None, ortam: dict) -> dict | None:
    if not son:
        return None
    olcum = str(son.get("olcum") or "")
    return {
        "tarih": son.get("tarih"), "kare": son.get("kare"), "sure_sn": son.get("sure_sn"),
        "varsayilan": son.get("varsayilan"),
        "adaylar": [_satir_yaniti(s, olcum) for s in son.get("adaylar") or [] if s.get("durum") != "atlandi"],
        "onerilen": son.get("onerilen"), "kazanc_yuzde": son.get("kazanc_yuzde"),
        "gecerli": _ayni_ortam(son, ortam),
    }


def _ayni_ortam(kayit: dict, ortam: dict) -> bool:
    return bool(ortam["kart"]) and kayit.get("kart") == ortam["kart"] and bool(ortam["motor"]) and kayit.get("motor") == ortam["motor"]


def _etkin(ortam: dict) -> dict:
    """The setting uret.ps1 would use now, and why a measured one is switched off."""
    d = {"aday": hiz_ayari.VARSAYILAN, "ad": hiz_ayari.VARSAYILAN_AD, "kaynak": "varsayilan", "tarih": "", "kazanc_yuzde": None, "uyari": ""}
    dosya = srv.RUNS_DIR / hiz_ayari.DOSYA
    if not dosya.is_file():
        return d
    veri = hiz_ayari.json_oku(dosya)
    c = hiz_ayari.coz(veri, ortam["kart"], ortam["motor"])
    if c["ayar"]:
        ad = str(veri.get("ad") or c["aday"])
        return {**d, "aday": c["aday"], "ad": ad, "kaynak": "olcum", "tarih": str(veri.get("olcum_tarihi") or veri.get("tarih") or ""),
                "kazanc_yuzde": veri.get("kazanc_yuzde")}
    if c["neden"]:
        if veri is None:
            d["uyari"] = "Hız ayarı dosyası okunamadı, varsayılan ayar kullanılıyor. Yeniden ölçebilirsiniz."
        elif not ortam["kart"]:
            d["uyari"] = "Ekran kartı bilgisi okunamadı, varsayılan ayar kullanılıyor."
        elif not _ayni_ortam(veri, ortam):
            d["uyari"] = "Kart, sürücü ya da video motoru değişti; ölçülen ayar kapatıldı. Yeniden ölçebilirsiniz."
        else:
            d["uyari"] = "Hız ayarı dosyası geçersiz, varsayılan ayar kullanılıyor. Yeniden ölçebilirsiniz."
    return d


def _ilerleme(veri: dict | None) -> dict:
    """Progress of the running test. veri: its record, None until the script has written the first one."""
    simdi = time.time()
    gecen = max(0.0, simdi - _is["basladi"])
    i = (veri or {}).get("ilerleme")
    if not i:
        no, toplam, aday, ad, kalan = 0, KOSU_SAYISI, "", "Hazırlanıyor", KOSU_SAYISI * _is["tahmin_sn"]
    else:
        no, toplam, aday, ad, bu = i["no"], i["toplam"], i["aday"], i["ad"], i["kosu_tahmini_sn"]
        kalan = max(bu - (simdi - i["kosu_basladi"]), 0.05 * bu) + i["sonraki_tahmini_sn"]
    return {"no": no, "toplam": toplam, "aday": aday, "ad": ad, "gecen_sn": round(gecen), "tahmini_kalan_sn": round(kalan),
            "oran": round(gecen / (gecen + kalan), 3) if kalan > 0 else 0.0, "durduruluyor": _is["dur"].is_set()}


def _son_sonuc() -> dict | None:
    """How the last test ended when it brought no result: {"durum": "durduruldu|hata", "mesaj", "tarih"}."""
    if _is["hata"]:
        return {"durum": "hata", "mesaj": _is["hata"], "tarih": ""}
    veri = next(_olcumler(), None)
    if not veri or veri.get("durum") == "bitti":
        return None
    if veri.get("durum") == "hata":
        return {"durum": "hata", "mesaj": veri.get("hata") or "Ölçüm tamamlanamadı.", "tarih": veri.get("tarih")}
    return {"durum": "durduruldu", "mesaj": "Ölçüm durduruldu. Ayar değişmedi.", "tarih": veri.get("tarih")}


# ---------------------------------------------------------------------------
# Running the test
# ---------------------------------------------------------------------------
def _olc() -> None:
    """Runs hiz_olc.py to its end. The caller holds the card. Closing stdin tells the script to stop."""
    gunluk = srv.RUNS_DIR / "hiz_olcumu" / "hiz_olc.log"
    try:
        kare, tahmin = _plan(_etkin(_ortami_oku()))
        _is["tahmin_sn"] = tahmin
        komut = [os.environ.get("VT_PYTHON") or sys.executable, "-X", "utf8", str(srv.ROOT / "scripts" / "hiz_olc.py"), "--baglantili",
                 "--kok", str(srv.ROOT), "--kare", str(kare), "--tahmin", str(round(tahmin, 1)), "--ffmpeg", srv.find_ffmpeg() or ""]
        srv.clean_system_memory()
        gunluk.parent.mkdir(parents=True, exist_ok=True)
        if _is["dur"].is_set():
            return
        onceki = (next(_olcumler(), None) or {}).get("olcum")
        with open(gunluk, "w", encoding="utf-8") as f:
            surec = subprocess.Popen(komut, stdin=subprocess.PIPE, stdout=f, stderr=subprocess.STDOUT, cwd=str(srv.ROOT), creationflags=srv.CF)
        _is["surec"] = surec
        while surec.poll() is None and not _is["dur"].wait(0.5):
            pass
        _sureci_durdur(surec)
        kayit = next(_olcumler(), None) or {}
        if not _is["dur"].is_set() and (kayit.get("olcum") == onceki or kayit.get("durum") == "suruyor"):
            _is["hata"] = "Ölçüm beklenmedik biçimde kapandı. Ayar değişmedi. Yeniden deneyin."     # the reason is in hiz_olc.log
    except Exception as e:
        print(f"hiz olcumu: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
        _is["hata"] = "Ölçüm başlatılamadı. Ayar değişmedi. Yeniden deneyin."
    finally:
        _is["surec"] = None


def _sureci_durdur(surec) -> None:
    """Closing stdin is the stop signal; for a script that already ended this only releases the pipe."""
    try:
        surec.stdin.close()
    except OSError:
        pass
    try:
        surec.wait(timeout=DURMA_SURESI_SN)
    except subprocess.TimeoutExpired:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/PID", str(surec.pid), "/T", "/F"], capture_output=True, creationflags=srv.CF)
        else:
            surec.kill()
        surec.wait(timeout=10)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
def _get_durum(handler, query):
    suruyor = _suruyor()
    ortam = _ortami_oku()
    etkin = _etkin(ortam)
    son = _son_olcum()
    veri = next(_olcumler(), None) if suruyor else None
    if veri and veri.get("durum") != "suruyor":     # still the record of the test before this one
        veri = None
    handler.send_json({
        "success": True,
        "kart": ortam["kart"] or {"ad": "", "vram_mb": 0, "surucu": ""},
        "etkin": etkin,
        "son_olcum": _son_olcum_yaniti(son, ortam),
        "olcum_suruyor": suruyor,
        "ilerleme": _ilerleme(veri) if suruyor else None,
        "son_sonuc": None if suruyor else _son_sonuc(),
        "olculebilir": not ortam["neden"],
        "neden": ortam["neden"],
        "tahmini_sn": round(KOSU_SAYISI * (_is["tahmin_sn"] if suruyor and _is["tahmin_sn"] else _plan(etkin)[1])),
    })


def _post_olc(handler, body):
    ortam = _ortami_oku(taze=True)
    if ortam["neden"]:
        handler.send_error_json(ortam["neden"], 400)
        return
    with _kilit:
        if not srv.surec.mesgul_bilgisi() and srv.surec.dur_engeli():
            handler.send_error_json(srv.surec.DUR_VAR, 400)
            return
        if not _suruyor():
            _is.update(surec=None, dur=threading.Event(), basladi=time.time(), hata="", tahmin_sn=0.0)
        if srv.surec.mesgulken_calistir("hiz_olcumu", "", KIMLIK, _olc) is None:
            handler.send_error_json(srv.surec.mesgul_mesaji(), 409)
            return
    handler.send_json({"success": True})


def durdur() -> bool:
    """Tells a running test to stop. False when none is running."""
    if not _suruyor():
        return False
    _is["dur"].set()
    return True


def _post_durdur(handler, body):
    if not durdur():
        handler.send_error_json("Süren bir ölçüm yok.", 409)
        return
    handler.send_json({"success": True})


def _post_uygula(handler, body):
    aday = body.get("aday")
    if not isinstance(aday, str) or not aday:
        handler.send_error_json("Hangi ayarın kullanılacağı belirtilmedi.", 400)
        return
    if _suruyor():
        handler.send_error_json("Ölçüm sürerken ayar değiştirilemez. Bitmesini bekleyin ya da ölçümü durdurun.", 409)
        return
    simdi = time.strftime("%Y-%m-%dT%H:%M:%S")
    if aday == hiz_ayari.VARSAYILAN:
        kayit = {"surum": hiz_ayari.SURUM, "aday": aday, "ad": hiz_ayari.VARSAYILAN_AD, "tarih": simdi}
    else:
        son = _son_olcum()
        satir = next((s for s in (son or {}).get("adaylar") or [] if s.get("aday") == aday), None)
        if not satir:
            handler.send_error_json("Bu ayar son ölçümde yok. Önce kartı ölçün.", 404)
            return
        if satir.get("durum") not in ("uygun", "farkli"):
            handler.send_error_json("Bu ayar ölçümde elendi, kullanılamaz.", 400)
            return
        if satir["durum"] == "farkli" and body.get("onay") is not True:
            handler.send_error_json("Bu ayarda görüntü farklı çıktı. Kullanmak için onay gerekir.", 400)
            return
        ayar, hata = hiz_ayari.denetle(satir.get("ayar") or {})
        if hata or not _ayni_ortam(son, _ortami_oku(taze=True)):
            handler.send_error_json("Kart, sürücü ya da video motoru ölçümden sonra değişti. Kartı yeniden ölçün.", 409)
            return
        kayit = {"surum": hiz_ayari.SURUM, "aday": aday, "ad": satir.get("ad") or aday, "tarih": simdi, "kart": son["kart"],
                 "motor": son["motor"], "ayar": ayar, "olcum": son.get("olcum"), "olcum_tarihi": son.get("tarih"),
                 "kazanc_yuzde": satir.get("kazanc_yuzde")}
    try:
        hiz_ayari.json_yaz(srv.RUNS_DIR / hiz_ayari.DOSYA, kayit)
    except OSError as e:
        handler.send_error_json(f"Ayar kaydedilemedi: {e}", 500)
        return
    handler.send_json({"success": True, "etkin": _etkin(_ortami_oku())})


GET_ROTALARI = {"/api/speed/status": _get_durum}
POST_ROTALARI = {
    "/api/speed/benchmark": _post_olc,
    "/api/speed/cancel": _post_durdur,
    "/api/speed/apply": _post_uygula,
}
