"""Measured times of the user's own finished jobs: log extraction and the incremental archive scan.

Only numbers and opaque keys leave this module. istem.txt is never opened (only its size counts: the
text encoder reads longer prompts more slowly), logs are searched for fixed engine messages only, and
a folder is stored as a hash because people name folders after their films. The cache
(runs/sure_kayitlari.json) can be deleted at any time; it is rebuilt.
"""

import codecs
import hashlib
import json
import os
import re
import threading
import time

SURUM = 1
DOSYA_ADI = "sure_kayitlari.json"
AZAMI_KAYIT = 3000            # eski kayitlar tahmine zaten az katilir
AZAMI_OKUMA = 8 * 1024 * 1024
TARAMA_ARALIGI_SN = 15.0
VIDEO_ARALIK = (20.0, 8 * 3600.0)   # bu aralik disindaki toplam sure olcum hatasi sayilir (uyku, saat degisimi)
FOTO_ARALIK = (1.0, 2 * 3600.0)

FOTO_ADIM = {"z_image_turbo": 8, "qwen_edit": 20, "qwen_edit_2511": 20, "realvis_xl": 30}   # uretim.py --steps

_SN = r"(\d+(?:\.\d+)?) ?(ms|s)\b"
_METIN = re.compile(r"get_learned_condition completed, taking " + _SN)
_ORNEKLEME = re.compile(r"\bsampling completed, taking " + _SN)
_MOTOR = re.compile(r"\bgenerate_(?:video|image) completed in " + _SN)
_ILK_KARE = re.compile(r"\bpreprocess init\[?0?\]?:")
_SON_KARE = re.compile(r"\bpreprocess (?:end|last|init\[1\])")
_KART_AD = re.compile(r"\bDevice 0: ([^,\r\n]{3,60}), compute capability")
_CUBUK = re.compile(r"\|\s*(\d+)/(\d+) - (\d+(?:\.\d+)?)(s/it|it/s)")
_PARCA = re.compile(r"\bminimax_h3 executing segment (\d+)/(\d+)")
_URET = re.compile(r"^\s*uret: (\d+) kare, (\d+)x(\d+), ([12]) asama", re.M)
# {0:N0} binlik ayiracini Windows dilinden alir: "3.420 sn", "3,420 sn", "3 420 sn"
_TAMAM = re.compile(r"^\s*TAMAM (\d[\d.,'\s\u00a0\u202f\u2019]*) sn\b", re.M)
_KAPI_KALDI = re.compile(r"^\s*(?:KAPI RED|VIDEO URETILDI ama KAPI CALISMADI)", re.M)
_YARIDA = re.compile(r"^\s*DURDU\b", re.M)
_VRAM_HATASI = re.compile(r"^\s*\[VT-E-VRAM\]", re.M)
_VRAM_TOPLAM = re.compile(r"^\s*VRAM tepe .*?/ toplam (\d+) MiB", re.M)
_STOCK = re.compile(r"stock motoru \(([\w.-]{1,40})\); kart sinifi (\w{1,20})")
_PROFIL = re.compile(r"^\s*bilgi: -Profil (\w{1,20}):", re.M)
_HIZ = re.compile(r"^\s*(?:\S+ ){0,3}hiz ayar.*$", re.M | re.I)
_HIZ_RED = re.compile(r"yok sayil|uygulana?ma|kullanilma|eslesm|okunamad|bozuk|gecersiz|devre disi|varsayilan", re.I)
_HIZ_ADAY = re.compile(r"\baday[ =:]+['\"]?([\w.-]{1,40})", re.I)


def oku(yol, kuyruk: int = AZAMI_OKUMA) -> str:
    """Reads a log written by Python (UTF-8) or by PowerShell redirection (UTF-16, with or without BOM).
    Of a longer file only the last ``kuyruk`` bytes are returned."""
    with open(yol, "rb") as f:
        ham = f.read(2)
        son = f.seek(0, os.SEEK_END)
        f.seek(max(2, (son - kuyruk) & ~1))
        ham += f.read()
    if ham[:2] in (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE):
        metin = ham.decode("utf-16", errors="replace")
    elif len(ham) > 1 and ham[1] == 0:
        metin = ham.decode("utf-16-le", errors="replace")
    else:
        metin = ham.decode("utf-8-sig", errors="replace")
    return metin.replace("\r\n", "\n").replace("\r", "\n")


def json_oku(yol) -> dict:
    try:
        with open(yol, encoding="utf-8-sig") as f:
            veri = json.load(f)
        return veri if isinstance(veri, dict) else {}
    except (OSError, ValueError):
        return {}


def _saniye(eslesme) -> float:
    return float(eslesme.group(1)) / (1000.0 if eslesme.group(2) == "ms" else 1.0)


def _sayi(deger, varsayilan=None):
    try:
        return float(deger) if not isinstance(deger, bool) else varsayilan
    except (TypeError, ValueError):
        return varsayilan


def gunluk_coz(metin: str) -> dict:
    """log.txt (scripts/uret.ps1): ayar, sonuc ve duvar suresi."""
    uretler = _URET.findall(metin)
    # Ayni iste ikinci deneme varsa duvar suresi iki kosunun toplamidir, tek uretimi anlatmaz.
    d = {"bitti": False, "yarida": bool(_YARIDA.search(metin)),
         "tekrar": len(uretler) > 1 or bool(_VRAM_HATASI.search(metin))}
    if uretler:
        d["kare"], d["w"], d["h"], d["asama"] = (int(x) for x in uretler[-1])
    hizlar = [(m.end(), m.group(0), bool(_HIZ_RED.search(m.group(0)))) for m in _HIZ.finditer(metin)]
    if hizlar:      # son satir gecerli; bos: ayar uygulanmadi ya da bellek yetmeyince varsayilana donuldu
        son, satir, red = hizlar[-1]
        d["tekrar"] |= red and not hizlar[0][2]
        aday = _HIZ_ADAY.search(satir)      # ad yazmiyorsa "?" (sure_tahmini tarihten eslestirir)
        d["hiz"] = "" if red or _VRAM_HATASI.search(metin, son) else aday.group(1).lower() if aday else "?"
    m = _TAMAM.search(metin)
    if m:
        d["bitti"] = True
        if not d["tekrar"]:
            d["duvar"] = float(re.sub(r"\D", "", m.group(1)))
    elif _KAPI_KALDI.search(metin):
        d["bitti"] = True
    m = _VRAM_TOPLAM.search(metin)
    if m:
        d["vram"] = int(m.group(1))
    m = _PROFIL.search(metin)
    if m:
        d["profil"] = m.group(1).lower()
    m = _STOCK.search(metin)
    if m:
        d["motor"], d["kart"] = m.group(1).lower(), m.group(2).lower()
    elif d.get("asama") == 2:       # iki asama yalniz depo yamali motorda var
        d["motor"] = "release"
    return d


def motor_coz(metin: str, topla: bool = False) -> dict:
    """sd-cli gunlugu: evre sureleri. topla: toplu fotografta her gorselin orneklemesi ayri satirdir."""
    d = {}
    for ad, desen in (("metin", _METIN), ("ornekleme", _ORNEKLEME), ("motor_sn", _MOTOR)):
        bulunan = [_saniye(m) for m in desen.finditer(metin)]
        if bulunan:
            d[ad] = round(sum(bulunan) if topla and ad == "ornekleme" else bulunan[-1], 2)
    if _ILK_KARE.search(metin):
        d["ilk"] = True
    if _SON_KARE.search(metin):
        d["son"] = True
    m = _KART_AD.search(metin)
    if m:
        d["kart_ad"] = m.group(1).strip()
    return d


def evre_oku(klasor, adim_sayisi: int = 6) -> dict:
    """Suren isin evresi, gunlugun sonundan. evre: hazirlik, metin, ornekleme, cozme, kapi, bitti.
    adim + kesir: biten adimlar ve suren adimin orani; ornekleme_sn: ornekleme bittiyse olculen suresi."""
    d = {"evre": "hazirlik", "adim": 0, "toplam_adim": adim_sayisi, "kesir": 0.0, "adim_sn": 0.0}
    try:
        dosyalar = {e.name: e.stat() for e in os.scandir(klasor) if e.name == "log.txt" or e.name.startswith("ham_out_")}
    except OSError:
        return d
    motor = sorted((s.st_mtime, ad) for ad, s in dosyalar.items() if ad.startswith("ham_out_"))
    try:
        gunluk = oku(os.path.join(klasor, "log.txt"), 65536) if "log.txt" in dosyalar else ""
        if _TAMAM.search(gunluk) or _KAPI_KALDI.search(gunluk):
            return {**d, "evre": "bitti"}
        if not motor and _URET.search(gunluk) or not dosyalar:
            return d
        ad = motor[-1][1] if motor else "log.txt"
        t = oku(os.path.join(klasor, ad), 65536) if motor else gunluk
    except OSError:
        return d
    if ad.endswith("_a2.txt"):      # ikinci surec yalniz VAE'yi kosar
        return {**d, "evre": "cozme", "adim": adim_sayisi}
    ornekleme_sonu = _ORNEKLEME.search(t)
    if ornekleme_sonu:
        d["ornekleme_sn"] = _saniye(ornekleme_sonu)
    if ornekleme_sonu or _MOTOR.search(t):
        return {**d, "evre": "kapi" if _MOTOR.search(t) else "cozme", "adim": adim_sayisi}
    cubuk = next((m for m in reversed(list(_CUBUK.finditer(t))) if int(m.group(2)) == adim_sayisi), None)
    metin_sonu = _METIN.search(t)
    parca = list(_PARCA.finditer(t, cubuk.end() if cubuk else metin_sonu.end() if metin_sonu else 0))
    if cubuk or metin_sonu or parca:
        d["evre"] = "ornekleme"
        if cubuk:
            d["adim"] = int(cubuk.group(1))
            hiz = float(cubuk.group(3))
            d["adim_sn"] = hiz if cubuk.group(4) == "s/it" else 1 / hiz if hiz else 0.0
        if parca and d["adim"] < adim_sayisi:
            d["kesir"] = min(0.98, (int(parca[-1].group(1)) - 1) / max(1, int(parca[-1].group(2))))
        return d
    return {**d, "evre": "metin"}


def _yerel_zaman(metin) -> float | None:
    try:
        return time.mktime(time.strptime(str(metin)[:19], "%Y-%m-%dT%H:%M:%S"))
    except (ValueError, OverflowError):
        return None


def _gecerli(k: dict) -> bool:
    foto = k["mod"] == "photo"
    alt, ust = FOTO_ARALIK if foto else VIDEO_ARALIK
    toplam = k.get("duvar") or k.get("motor_sn") or (k.get("metin", 0) + k.get("ornekleme", 0))
    if not alt <= toplam <= ust or k["w"] < 64 or k["h"] < 64:
        return False
    return foto or (22 <= k["kare"] <= 2000 and (k["kare"] - 5) % 17 == 0)


def _tutarli(k: dict) -> dict:
    """Evreleri birbiriyle uyusmayan sureleri atar (bekletilmis surec, iki kosu, yarim gunluk)."""
    evreler = k.get("metin", 0) + k.get("ornekleme", 0)
    if k.get("motor_sn") and k["asama"] == 1 and k["motor_sn"] < evreler - 2:
        k.pop("motor_sn")
    if k.get("duvar"):
        taban = max(evreler, k.get("motor_sn") or 0)
        ust = taban + max(120.0, taban * (0.6 if k["asama"] == 1 else 2.0))
        if k["duvar"] < taban - 2 or (taban and k["duvar"] > ust):
            k.pop("duvar")
    return k


def kayit_cikar(klasor: str, tur: str, dosyalar: dict) -> dict | None:
    """Biten bir isin sayilari; is bitmemis, iptal, hatali ya da kopya ise None.

    tur: "is" (job.json + exit.txt), "sahne" (film sahnesi ya da cekimi), "elle" (uret.ps1 dogrudan),
    "olcum" (kart hiz olcumunun bir kosusu).
    dosyalar: ad -> os.stat_result."""
    yol = lambda ad: os.path.join(klasor, ad)
    a1 = next((ad for ad in sorted(dosyalar) if ad.startswith("ham_out_") and ad.endswith("_a1.txt")), None)
    meta, kunye, kod = {}, {}, None
    if tur == "is":
        if "exit.txt" not in dosyalar:
            return None
        kod = oku(yol("exit.txt")).strip()
        meta = json_oku(yol("job.json"))
        if kod not in ("0", "5", "6") or meta.get("cancelled"):
            return None
    elif "cekim.json" in dosyalar:
        kunye = json_oku(yol("cekim.json"))
        if kunye.get("onbellekten"):
            return None

    foto = bool(meta.get("is_photo") or meta.get("mode") == "photo")
    g = gunluk_coz(oku(yol("log.txt"))) if "log.txt" in dosyalar and not foto else {}
    if g.get("yarida") or (tur in ("sahne", "olcum") and not g.get("bitti")):
        return None
    if tur == "olcum" and "hiz" not in g and not re.search("varsayilan|mevcut", os.path.basename(klasor), re.I):
        return None     # hangi ayarla cekildigi belli degil
    if foto:
        m = motor_coz(oku(yol("log.txt")), topla=True) if "log.txt" in dosyalar else {}
    else:
        m = motor_coz(oku(yol(a1))) if a1 else {}
        if not g.get("duvar") and not (m if g.get("bitti") else m.get("motor_sn")):
            return None

    son_dosya = dosyalar.get("log.txt") or dosyalar.get(a1)
    if not son_dosya:
        return None
    k = {"zaman": round(son_dosya.st_mtime, 3), "mod": "photo" if foto else "video", "olcum": tur == "olcum"}
    if son_dosya.st_ctime - son_dosya.st_mtime > 3600:   # klasor sonradan kopyalandi: motorla ayni anda "yeni" olur
        k["yer"] = int(son_dosya.st_ctime)
    k["kare"] = 1 if foto else int(g.get("kare") or _sayi(meta.get("frames") or kunye.get("kare"), 0) or 0)
    if not k["kare"]:
        es = re.search(r"_(\d+)kare$", os.path.basename(klasor))
        k["kare"] = int(es.group(1)) if es else 0
    k["w"] = int(g.get("w") or _sayi(meta.get("width") or kunye.get("genislik"), 640) or 640)
    k["h"] = int(g.get("h") or _sayi(meta.get("height") or kunye.get("yukseklik"), 384) or 384)
    k["asama"] = int(g.get("asama") or _sayi(kunye.get("asama"), 1) or 1)
    k["ilk"] = bool(m.get("ilk") or meta.get("init_img") or meta.get("init_image") or kunye.get("ilk_kare_sha256"))
    k["son"] = bool(m.get("son") or meta.get("end_img") or kunye.get("son_kare_sha256"))
    for ad in ("metin", "ornekleme", "motor_sn", "kart_ad"):
        if m.get(ad):
            k[ad] = m[ad]
    for ad in ("duvar", "motor", "kart", "vram", "profil", "hiz"):
        if g.get(ad):
            k[ad] = g[ad]
    aday = (kunye.get("hiz_ayari") or {}).get("aday") if isinstance(kunye.get("hiz_ayari"), dict) else None
    if aday and "hiz" not in g and str(aday).lower() != "varsayilan":   # kunye ayarin uygulandigini soylemez
        k["hiz"] = str(aday).lower()[:40]
    if "istem.txt" in dosyalar:
        k["istem"] = dosyalar["istem.txt"].st_size
    if k["asama"] == 2:
        k.pop("motor_sn", None)   # ilk surec latentten sonra kesilir, ikincisi yalniz VAE'yi kosar

    if "duvar" not in k and tur == "is" and not g.get("tekrar"):
        basla = _yerel_zaman(meta.get("started"))
        if basla:
            gecen = dosyalar["exit.txt"].st_mtime - basla
            if gecen > 0 and (m or foto):
                k["duvar"] = round(gecen, 1)
    if "duvar" not in k and not g.get("tekrar") and _sayi(kunye.get("sure_sn")):
        k["duvar"] = _sayi(kunye["sure_sn"])
    if foto:
        k["foto"] = re.sub(r"\W", "", str(meta.get("photo_model") or "z_image_turbo").lower())[:30]
        k["adet"] = int(min(max(_sayi(meta.get("batch_count"), 1) or 1, 1), 8))
        ozel = (meta.get("photo_overrides") or {}).get("steps") if isinstance(meta.get("photo_overrides"), dict) else None
        k["adim"] = int(_sayi(ozel, 0) or FOTO_ADIM.get(k["foto"], 20))
        k["tam_vram"] = meta.get("vram_mode") == "full"
    k = _tutarli(k)
    return {a: d for a, d in k.items() if d not in (None, False, "")} if _gecerli(k) else None


def _ilgili(ad: str) -> bool:
    return ad in ("log.txt", "exit.txt", "job.json", "cekim.json", "istem.txt") or (ad.startswith("ham_out_") and ad.endswith("_a1.txt"))


def _alt_klasorler(kok) -> list[str]:
    """Alt klasorler, yeniden eskiye (adlar tarihle baslar)."""
    try:
        with os.scandir(kok) as girisler:
            return sorted((e.path for e in girisler if e.is_dir(follow_symlinks=False)), reverse=True)
    except OSError:
        return []


class Arsiv:
    """Bitmis islerin sayilari. Tarama arka planda yurur; degismeyen klasorun gunlukleri yeniden okunmaz."""

    ATLA = {"studio_jobs", "mcp_jobs", "film_jobs", "series", "montaj", "enhanced", ".thumbs", "hiz_olcumu"}

    def __init__(self, runs, isler, mcp, filmler):
        self.runs, self.isler, self.mcp, self.filmler = (str(x) for x in (runs, isler, mcp, filmler))
        self.dosya = os.path.join(self.runs, DOSYA_ADI)
        self.surum = 0            # kayit listesi her degistiginde artar
        self.son_tarama = 0.0     # duvar saati; 0: tarama hic bitmedi
        self.okunan = 0           # son taramada gunlugu okunan klasor sayisi
        self._kilit = threading.Lock()
        self._tarama_kilidi = threading.Lock()
        self._bitti = threading.Event()
        self._sonraki = 0.0
        self._klasorler: dict | None = None
        self._kayitlar: list[dict] = []

    def _adaylar(self):
        for film in _alt_klasorler(self.filmler):
            for sahne in _alt_klasorler(film):
                if os.path.basename(sahne).startswith("sahne_"):
                    yield sahne, "sahne"
                    for cekim in _alt_klasorler(os.path.join(sahne, "cekimler")):
                        yield cekim, "sahne"
        for kok in (self.isler, self.mcp):
            for klasor in _alt_klasorler(kok):
                yield klasor, "is"
        for olcum in _alt_klasorler(os.path.join(self.runs, "hiz_olcumu")):
            for klasor in (olcum, *_alt_klasorler(olcum)):
                yield klasor, "olcum"
        for klasor in _alt_klasorler(self.runs):
            if os.path.basename(klasor) not in self.ATLA:
                yield klasor, "elle"

    def _yukle(self) -> dict:
        veri = json_oku(self.dosya)
        klasorler = veri.get("klasorler")
        if veri.get("surum") != SURUM or not isinstance(klasorler, dict):
            return {}
        zorunlu = ("kare", "w", "h", "asama")
        return {a: v for a, v in klasorler.items() if isinstance(v, dict) and isinstance(v.get("i"), str)
                and (v.get("k") is None or (isinstance(v["k"], dict) and v["k"].get("mod") in ("video", "photo")
                                            and isinstance(v["k"].get("zaman"), (int, float))
                                            and all(isinstance(v["k"].get(z), int) for z in zorunlu)))}

    def _yaz(self) -> None:
        gecici = f"{self.dosya}.{os.getpid()}.tmp"
        veri = {"surum": SURUM, "guncelleme": time.strftime("%Y-%m-%dT%H:%M:%S"), "klasorler": self._klasorler}
        try:
            with open(gecici, "w", encoding="utf-8") as f:
                json.dump(veri, f, ensure_ascii=False, separators=(",", ":"))
            for deneme in range(5):
                try:
                    os.replace(gecici, self.dosya)
                    return
                except PermissionError:   # Windows: virus tarayici ya da yedekleme dosyayi tutuyor
                    time.sleep(0.05 * (deneme + 1))
            os.unlink(gecici)
        except OSError:
            pass   # onbellek yalniz hizlandirir

    def _yayinla(self) -> None:
        """Ayni kosunun kopyalari (tasinan cekim, kopyalanan klasor) bir kez sayilir."""
        gorulen, liste = set(), []
        for v in self._klasorler.values():
            k = v.get("k")
            if not k:
                continue
            kimlik = (k["zaman"], k["kare"], k.get("metin"), k.get("ornekleme"), k.get("motor_sn"), k.get("duvar"))
            if kimlik not in gorulen:
                gorulen.add(kimlik)
                liste.append(k)
        liste.sort(key=lambda k: -k["zaman"])
        with self._kilit:
            if liste != self._kayitlar:
                self._kayitlar = liste
                self.surum += 1

    def tara(self) -> None:
        """Tam tarama (cagiran is parcaciginda)."""
        with self._tarama_kilidi:
            if self._klasorler is None:
                self._klasorler = self._yukle()
                self._yayinla()
            degisti, okunan, duyuru, gorulen = False, 0, time.monotonic(), set()
            for klasor, tur in self._adaylar():
                try:
                    with os.scandir(klasor) as girisler:
                        dosyalar = {e.name: e.stat() for e in girisler if _ilgili(e.name) and e.is_file()}
                    if not dosyalar.keys() - {"istem.txt"}:
                        continue
                    goreli = os.path.relpath(klasor, self.runs).replace(os.sep, "/")
                    anahtar = hashlib.sha1(goreli.encode("utf-8", "surrogatepass")).hexdigest()[:16]
                    imza = hashlib.sha1(repr(sorted((a, d.st_size, d.st_mtime_ns) for a, d in dosyalar.items()))
                                        .encode("utf-8", "surrogatepass")).hexdigest()[:16]
                    gorulen.add(anahtar)
                    if (self._klasorler.get(anahtar) or {}).get("i") == imza:
                        continue
                    okunan += 1
                    self._klasorler[anahtar] = {"i": imza, "k": kayit_cikar(klasor, tur, dosyalar)}
                    degisti = True
                except (OSError, ValueError, TypeError, AttributeError, OverflowError):
                    continue   # bozuk ya da o anda silinen klasor
                if time.monotonic() - duyuru > 1.0:   # ilk tarama uzunsa bulunanlar hemen ise yarasin
                    self._yayinla()
                    duyuru = time.monotonic()
            degisti |= self._buda(gorulen)
            self._yayinla()
            self.okunan, self.son_tarama = okunan, time.time()
            if degisti and self._kayitlar:
                self._yaz()

    def _buda(self, gorulen: set) -> bool:
        """Silinen klasorlerin sayilari kalir (ogrenilen sure kaybolmasin), ama sinirsiz birikmez."""
        yok = [a for a in self._klasorler if a not in gorulen]
        at = {a for a in yok if not self._klasorler[a].get("k")}
        dolu = sorted((a for a in yok if a not in at), key=lambda a: self._klasorler[a]["k"]["zaman"])
        at.update(dolu[:max(0, len(self._klasorler) - len(at) - AZAMI_KAYIT)])
        for a in at:
            del self._klasorler[a]
        return bool(at)

    def _arka_plan(self) -> None:
        try:
            self.tara()
        finally:
            self._sonraki = time.monotonic() + TARAMA_ARALIGI_SN
            self._bitti.set()

    def yenile(self) -> None:
        """Son tarama eskidiyse arka planda yenisini baslatir."""
        with self._kilit:
            if time.monotonic() >= self._sonraki:
                self._sonraki = float("inf")
                self._bitti.clear()
                threading.Thread(target=self._arka_plan, name="sure-kayitlari", daemon=True).start()

    def kayitlar(self, ilk_bekleme: float = 1.5, bekleme: float = 0.3) -> list[dict]:
        """Kayitlar, yeniden eskiye. Suren taramayi en cok verilen sure kadar bekler."""
        self.yenile()
        self._bitti.wait(bekleme if self.son_tarama else ilk_bekleme)
        with self._kilit:
            return self._kayitlar

    @property
    def taraniyor(self) -> bool:
        return not self._bitti.is_set()


_arsivler: dict[tuple, Arsiv] = {}
_arsivler_kilidi = threading.Lock()


def arsiv(runs, isler, mcp, filmler) -> Arsiv:
    """Klasor takimi basina tek arsiv (testler yollari degistirir)."""
    anahtar = tuple(str(x) for x in (runs, isler, mcp, filmler))
    with _arsivler_kilidi:
        if anahtar not in _arsivler:
            _arsivler[anahtar] = Arsiv(*anahtar)
        return _arsivler[anahtar]
