#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
hiz_olc.py: bu kartta, kaliteyi degistirmeden en hizli ayari olcerek bulur. Hicbir ayari degistirmez, yalniz onerir.
Measures the current setting and up to four candidates with the same prompt, seed and length, then recommends one.

Ayni sentetik manzara, ayni tohum ve kareyle once varsayilan ayar, sonra adaylar (hiz_ayari.adaylar) uretilir. Her kosu
kullanicinin gercek yolundan gecer: uret.ps1, motor ve kalite kapisi. Aday, ayar dosyasina yazilmadan VT_HIZ_AYARI ile verilir.
Sonuc: runs/hiz_olcumu/<tarih>/olcum.json (surerken de guncellenir), her kosunun videosu ve gunlugu ayni klasorde kalir.

Kullanim: python scripts/hiz_olc.py [--kare 192] [--tahmin 295]
Cikis: 0 bitti, 1 olculemedi, 2 durduruldu. cv2 ve numpy gerekir (kalite kapisinin Python'u).
"""

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import hiz_ayari

CF = getattr(subprocess, "CREATE_NO_WINDOW", 0)
TOHUM, YEDEK_TOHUM = 42, 7     # ikincisi: deneme videosu varsayilan ayarla kapidan gecmezse
# Kullanicinin en cok urettigi uzunluk. Bellek ihtiyaci ve dikkat butcesinin etkisi uzunlukla buyur (0,05 GiB butce 56 karede
# 3, 192 karede 8 gruba boler), bu yuzden kisa karede olcup uzununda ayrica dogrulamak yerine dogrudan burada olculur.
KARE_UZUN = 192
KARE_KISA = 56            # varsayilan ayarla 192 kare YAVAS_KART_SN'den uzun suruyorsa
YAVAS_KART_SN = 480
ISTEM = (
    "A wide mountain lake at early morning, seen from a low hillside. Calm dark green water fills the middle of the frame and "
    "reflects a row of soft blue mountains with snow on the upper slopes. Thin mist drifts slowly from left to right above the "
    "surface. A narrow wooden pier reaches into the water on the right side, and a small empty rowing boat floats beside it, "
    "turning gently on its rope. Low sunlight comes from the left, warms the tops of the mountains and leaves the near shore in "
    "soft shade. Large pale clouds move slowly across a clear sky. The camera moves forward at a slow steady pace toward the end "
    "of the pier and keeps the horizon level. Gentle ripples spread across the lake and catch small highlights of light. Natural "
    "colors, soft contrast, clean smooth image, realistic photography, no people, no text. One continuous shot. "
    "audio: quiet water lapping against wood, a light breeze, distant birds, no speech, no music."
)

# Kazanc esigi: toplamin %5'i ve en az 5 sn (uret.ps1 motorun bittigini 5 sn'de bir yoklar) ve ayni bolumun kosudan kosuya oynamasi.
ESIK_KAZANC, ESIK_KAZANC_SN = 0.05, 5.0
ESIK_ORNEKLEME = 0.03     # goruntu hesabinda bundan kucuk fark olcum oynamasi sayilir
TEKRAR_SINIRI = 0.10      # kazanc bundan kucukse varsayilan ayar sonda bir kez daha olculur
# "Ayni goruntu" sinirlari: videonun ortalamasi, en kotu karesi, 80x64'luk en kotu bolgesi (zaman ortalamasi) ve PSNR. MiniMax-H3
# orneklerinde olculdu: 1 piksel kayma gecer (0,95 / bolge 0,82), 2 piksel (0,88 / 0,54) ve yeri degisen 100x80'lik nesne (bolge 0,45) kalir.
ESIK_SSIM, ESIK_SSIM_KARE, ESIK_SSIM_BOLGE, ESIK_PSNR = 0.92, 0.85, 0.80, 28.0
ESIK_GURULTU = 1.10       # kalite kapisinin gurultu olcumu varsayilana gore en cok bu kadar artabilir

_SN = r"(\d+(?:\.\d+)?) ?(ms|s)\b"
_MOTOR = {
    "metin_sn": re.compile(r"get_learned_condition completed, taking " + _SN),
    "ornekleme_sn": re.compile(r"\bsampling completed, taking " + _SN),
    "motor_sn": re.compile(r"\bgenerate_video completed in " + _SN),
}
_KAPI = re.compile(r"KAPI (GECTI|RED):\s*kare=\d+[^\n]*?gurultu=([\d.]+)[^\n]*?orta_akis=([\d.]+)")
_BELLEK = re.compile(r"\[VT-E-VRAM\]|cannot make enough memory|ALLOC_FAILED|out of memory|graph allocation failed|\[VT-E-TILING\]")
_VRAM_TEPE = re.compile(r"VRAM tepe [^\n]*?tepe (\d+) / toplam")


class Durduruldu(Exception):
    pass


class Olculemedi(Exception):
    """Mesaji kullaniciya gosterilir."""


def yaz(metin: str) -> None:
    print(metin, flush=True)


def _oku(yol: Path) -> str:
    try:
        ham = yol.read_bytes()
    except OSError:
        return ""
    return ham.decode("utf-16" if ham[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8", errors="replace")


# ---------------------------------------------------------------------------
# Goruntu karsilastirmasi
# ---------------------------------------------------------------------------
def _kareler(yol: Path):
    import cv2

    cap = cv2.VideoCapture(str(yol))
    try:
        while True:
            tamam, kare = cap.read()
            if not tamam:
                return
            yield kare
    finally:
        cap.release()


def _ssim(a, b):
    """SSIM haritasi (Wang ve ark. 2004): parlaklik uzerinde, 11x11 Gauss (sigma 1,5)."""
    import cv2
    import numpy as np

    a, b = (cv2.cvtColor(k, cv2.COLOR_BGR2GRAY).astype(np.float32) for k in (a, b))
    bulanik = lambda x: cv2.GaussianBlur(x, (11, 11), 1.5)
    ma, mb = bulanik(a), bulanik(b)
    va, vb, vab = bulanik(a * a) - ma * ma, bulanik(b * b) - mb * mb, bulanik(a * b) - ma * mb
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    return ((2 * ma * mb + c1) * (2 * vab + c2)) / ((ma * ma + mb * mb + c1) * (va + vb + c2))


def benzerlik(taban: Path, aday: Path) -> dict:
    """Iki videonun kare kare farki. ssim_bolge: 8x6 bolgeden zaman ortalamasi en dusuk olani; butun karede kaybolan
    kucuk nesne farkini (kayik yok, bulut baska yerde) yalniz o gosterir."""
    import cv2
    import numpy as np

    bos = {"birebir": False, "ssim": 0.0, "ssim_min": 0.0, "ssim_bolge": 0.0, "psnr": 0.0}
    if hashlib.sha256(taban.read_bytes()).digest() == hashlib.sha256(aday.read_bytes()).digest():
        return {"birebir": True, "ssim": 1.0, "ssim_min": 1.0, "ssim_bolge": 1.0, "psnr": 99.0}
    ssim, psnr, bolge, birebir = [], [], 0.0, True
    sol, sag = _kareler(taban), _kareler(aday)
    while True:
        a, b = next(sol, None), next(sag, None)
        if a is None and b is None:
            break
        if a is None or b is None or a.shape != b.shape:
            return bos
        fark = float(np.mean((a.astype(np.float32) - b.astype(np.float32)) ** 2))
        birebir = birebir and fark == 0
        psnr.append(99.0 if fark == 0 else min(99.0, 10 * float(np.log10(255.0 ** 2 / fark))))
        harita = _ssim(a, b)
        ssim.append(float(harita.mean()))
        bolge = bolge + cv2.resize(harita, (8, 6), interpolation=cv2.INTER_AREA)
    if not ssim:
        return bos
    return {"birebir": birebir, "ssim": round(sum(ssim) / len(ssim), 4), "ssim_min": round(min(ssim), 4),
            "ssim_bolge": round(float(bolge.min()) / len(ssim), 4), "psnr": round(sum(psnr) / len(psnr), 1)}


def ayni_goruntu(k: dict | None) -> bool:
    g = (k or {}).get("goruntu")
    return bool(g) and g["ssim"] >= ESIK_SSIM and g["ssim_min"] >= ESIK_SSIM_KARE and g["ssim_bolge"] >= ESIK_SSIM_BOLGE and g["psnr"] >= ESIK_PSNR


# ---------------------------------------------------------------------------
# Karar
# ---------------------------------------------------------------------------
def kazanc_esigi(varsayilanlar: list[dict]) -> float:
    """Bundan kucuk kazanc olcum oynamasindan ayirt edilemez."""
    sureler = [v["toplam_sn"] for v in varsayilanlar]
    return max(ESIK_KAZANC * min(sureler), ESIK_KAZANC_SN, max(sureler) - min(sureler))


def satir_degerlendir(varsayilanlar: list[dict], k: dict) -> tuple[str, str]:
    """Bir adayin (durum, neden) ikilisi: uygun | yavas | farkli | basarisiz."""
    if k["sonuc"] != "tamam":
        return "basarisiz", {"bellek": "Kart belleğine sığmadı.", "kapi": "Görüntü denetiminden geçmedi.",
                             "uzun": "Varsayılan ayardan çok daha uzun sürdü, yarıda kesildi."}.get(k["sonuc"], "Çalışmadı.")
    taban = varsayilanlar[0].get("gurultu") or 0
    if (k.get("gurultu") or 0) > max(taban * ESIK_GURULTU, taban + 0.05):
        return "basarisiz", "Görüntüdeki gürültü arttı."
    kazanc = min(v["toplam_sn"] for v in varsayilanlar) - k["toplam_sn"]
    if kazanc < kazanc_esigi(varsayilanlar):
        return "yavas", "Daha yavaş." if kazanc < 0 else "Belirgin bir fark yok."
    return ("uygun", "") if ayni_goruntu(k) else ("farkli", "Görüntü farklı çıktı, önerilmez.")


def sec(varsayilanlar: list[dict], kosular: dict) -> tuple[str | None, float | None]:
    """(onerilen aday, yuzde kazanc): uygun adaylarin en hizlisi. Yoksa (None, None): simdiki ayar en iyisi."""
    uygun = {a: k["toplam_sn"] for a, k in kosular.items() if satir_degerlendir(varsayilanlar, k)[0] == "uygun"}
    if not uygun:
        return None, None
    en_iyi = min(uygun, key=uygun.get)
    return en_iyi, round(100 * (1 - uygun[en_iyi] / min(v["toplam_sn"] for v in varsayilanlar)), 1)


def siradaki(liste: list[dict], varsayilanlar: list[dict], kosular: dict, atlanan: dict) -> dict | None:
    """Olculecek bir sonraki aday; gereksiz kalanlar nedeniyle birlikte atlanan'a yazilir.

    Adaylar iki bagimsiz degisikligin 2x2'sidir: istem nerede okunuyor (te, is_parcacigi), goruntu hesabi kac parca
    (dikkat_butcesi). Motorda ayri bolumlerdir, birinin degismesi digerinin suresini degistirmez. Ikisini birlikte degistiren
    aday once kosulur; her degisikligin kazanci onun bolum surelerinden okunur ve kazanamayacak aday hic kosulmaz."""
    taban, esik = varsayilanlar[0], kazanc_esigi(varsayilanlar)
    adlar = {a["aday"]: a for a in liste}
    durum = {a: satir_degerlendir(varsayilanlar, k)[0] for a, k in kosular.items()}
    metin, ornekleme = taban.get("metin_sn") or 0, taban.get("ornekleme_sn") or 0

    def bekliyor(ad: str) -> bool:
        return ad in adlar and ad not in kosular and ad not in atlanan

    def tek_gereksiz(cift: str) -> str:
        """Kucuk parcali aday, buyuk parcali esinin sonucuna gore neden kosulmasin?"""
        es = kosular.get(cift) or {}
        if durum.get(cift) == "uygun" and (es.get("ornekleme_sn") or 0) <= ornekleme * (1 + ESIK_ORNEKLEME):
            return "Büyük parçalarla birlikte denendi, ayrıca gerek kalmadı."
        if durum.get(cift) == "yavas" and metin - (es.get("metin_sn") or 0) < esik:
            return "İstem okuma belirgin hızlanmadı, ayrıca gerek kalmadı."
        return ""

    if bekliyor("te_gpu_butce"):
        return adlar["te_gpu_butce"]
    if bekliyor("te_gpu"):
        farkli = durum.get("te_gpu_butce") == "farkli"
        if farkli and bekliyor("cekirdek_butce"):
            return adlar["cekirdek_butce"]      # farki kartta okuma mi, buyuk parcalar mi yaratiyor?
        neden = tek_gereksiz("te_gpu_butce")
        if farkli and ayni_goruntu(kosular.get("cekirdek_butce")):
            neden = "Farkı ekran kartında okumak yarattı, ayrıca gerek kalmadı."
        if not neden:
            return adlar["te_gpu"]
        atlanan["te_gpu"] = neden
    kartta = [k["metin_sn"] for a, k in kosular.items() if durum[a] == "uygun" and adlar[a]["ayar"]["te"] == "gpu" and k.get("metin_sn")]
    parca_kazanci = max([ornekleme - k["ornekleme_sn"] for a, k in kosular.items() if k.get("ornekleme_sn") and a.endswith("_butce")] or [ornekleme])
    for ad in ("cekirdek_butce", "cekirdek"):
        if not bekliyor(ad):
            continue
        en_az = metin * 4 / adlar[ad]["ayar"]["is_parcacigi"]      # n is parcacigi 4 is parcacigindan en cok n/4 kat hizlidir
        if kartta and min(kartta) <= en_az:
            atlanan[ad] = "Ekran kartında okumak daha hızlı çıktı, ayrıca gerek kalmadı."
        elif metin - en_az + max(0, parca_kazanci) < esik:
            atlanan[ad] = "Daha çok çekirdek bu kartta belirgin kazanç sağlayamaz."
        elif ad == "cekirdek" and tek_gereksiz("cekirdek_butce"):
            atlanan[ad] = tek_gereksiz("cekirdek_butce")
        else:
            return adlar[ad]
    return None


def plan(tahmin_192: float) -> int:
    """Deneme videosunun kare sayisi. tahmin_192: varsayilan ayarla 192 karenin beklenen suresi (sn)."""
    return KARE_UZUN if tahmin_192 <= YAVAS_KART_SN else KARE_KISA


# ---------------------------------------------------------------------------
# Kosular
# ---------------------------------------------------------------------------
def ortam_oku(kok: Path) -> dict:
    """{"kart", "motor", "neden"}: olculecek kart ve motor. neden bos degilse olculemez (kullaniciya gosterilir)."""
    kart = hiz_ayari.kart_oku()
    klasor, ad, hazir = hiz_ayari.motor_secimi(kok)
    motor = hiz_ayari.motor_kimligi(klasor, ad)
    neden = ""
    if not kart:
        neden = "Ekran kartı bilgisi okunamadı. NVIDIA sürücüsünü denetleyin."
    elif not motor:
        neden = "Video motoru bulunamadı. Kurulumu yeniden çalıştırın."
    elif not hazir or "vulkan" in ad.lower():
        neden = "Hız ölçümü yalnız hazır CUDA motoruyla yapılır."
    return {"kart": kart, "motor": motor, "neden": neden}


def disaridan_durdu(kod: int, gunluk: str) -> bool:
    """DUR dosyasi ya da Studio'nun "Hepsini durdur" dugmesi. uret.ps1 kendi hatasinda hep [VT-E-...] yazar;
    uretime basladiktan sonra yazmadan olen surec disaridan kapatilmistir."""
    if kod == 2 and "DURDU" in gunluk:
        return True
    return kod not in (0, 5, 6) and re.search(r"^uret: ", gunluk, re.M) is not None and "[VT-E-" not in gunluk


def kosu_sonucu(klasor: Path, kod: int, gecen_sn: float) -> dict:
    """Bir uret.ps1 kosusunun gunluklerinden: sonuc (tamam | bellek | kapi | uzun | hata), sureler, kapi, bellek tepesi."""
    ham, gunluk = _oku(klasor / "ham_out_video_a1.txt"), _oku(klasor / "log.txt")
    d = {"kod": kod, "toplam_sn": round(gecen_sn, 1)}
    for ad, desen in _MOTOR.items():
        bulunan = desen.findall(ham)
        d[ad] = round(float(bulunan[-1][0]) / (1000 if bulunan[-1][1] == "ms" else 1), 1) if bulunan else None
    kapi = _KAPI.findall(gunluk)
    d["kapi"] = kapi[-1][0] if kapi else ("GECTI" if "KAPI GECTI" in gunluk else "RED" if "KAPI RED" in gunluk else "")
    d["gurultu"] = float(kapi[-1][1]) if kapi else None
    tepe = _VRAM_TEPE.findall(gunluk)
    d["bellek_mb"] = int(tepe[-1]) if tepe else None
    video = klasor / "video.avi"
    if kod == 0 and video.is_file():
        d["sonuc"] = "tamam"
    elif kod == 5:
        d["sonuc"] = "kapi"
    elif "[VT-E-TAVAN]" in gunluk:
        d["sonuc"] = "uzun"
    elif _BELLEK.search(gunluk) or _BELLEK.search(ham) or _BELLEK.search(_oku(klasor / "ham_err_video_a1.txt")):
        d["sonuc"] = "bellek"
    else:
        d["sonuc"] = "hata"
    return d


class Olcum:
    def __init__(self, kok: Path, kare: int, tahmin_sn: float, durdur: threading.Event, ffmpeg: str = ""):
        self.kok, self.kare, self.tahmin_sn, self.durdur, self.ffmpeg = Path(kok), kare, tahmin_sn, durdur, ffmpeg
        self.tarih = time.strftime("%Y%m%d-%H%M%S")
        self.klasor = self.kok / "runs" / "hiz_olcumu" / self.tarih
        self.basla = time.time()
        self.no, self.tohum = 0, TOHUM
        self.liste = hiz_ayari.adaylar()
        self.varsayilanlar: list[dict] = []
        self.kosular: dict[str, dict] = {}
        self.atlanan: dict[str, str] = {}
        self.durum = {"surum": 1, "tarih": time.strftime("%Y-%m-%dT%H:%M:%S"), "olcum": self.tarih, "durum": "suruyor", "kare": kare,
                      "tohum": TOHUM, "kart": None, "motor": "", "varsayilan": None, "adaylar": [], "onerilen": None,
                      "kazanc_yuzde": None, "ilerleme": None, "hata": ""}

    # --- durum dosyasi
    def kaydet(self, **alanlar) -> None:
        self.durum.update(alanlar)
        self.durum["sure_sn"] = round(time.time() - self.basla, 1)
        hiz_ayari.json_yaz(self.klasor / "olcum.json", self.durum)

    def _tablo(self) -> None:
        """olcum.json icindeki satirlari eldeki kosulardan yeniden kurar."""
        satirlar = []
        for a in self.liste:
            k = self.kosular.get(a["aday"])
            satir = {"aday": a["aday"], "ad": a["ad"], "aciklama": a["aciklama"], "ayar": a["ayar"], "metin_sn": None, "ornekleme_sn": None,
                     "toplam_sn": None, "kazanc_yuzde": None, "benzerlik": None, "goruntu_ayni": None, "kapi": "", "durum": "sirada", "neden": ""}
            if k:
                satir.update({alan: k.get(alan) for alan in ("metin_sn", "ornekleme_sn", "toplam_sn", "kapi", "bellek_mb", "klasor", "karsilastirma")})
                satir["durum"], satir["neden"] = satir_degerlendir(self.varsayilanlar, k)
                if k["sonuc"] == "tamam":
                    satir.update(benzerlik=k["goruntu"]["ssim"], goruntu_ayni=ayni_goruntu(k), goruntu=k["goruntu"])
                    satir["kazanc_yuzde"] = round(100 * (1 - k["toplam_sn"] / min(v["toplam_sn"] for v in self.varsayilanlar)), 1)
            elif a["aday"] in self.atlanan:
                satir.update(durum="atlandi", neden=self.atlanan[a["aday"]])
            satirlar.append(satir)
        self.durum["adaylar"] = satirlar

    def _sonraki(self, aday: dict | None) -> int:
        """Bu kosudan sonra beklenen kosu sayisi. Ilk adaydan sonrasi sonuca bagli: bir kosu daha varsayilir."""
        return 0 if self.kosular else 1 if aday else 2 if not self.varsayilanlar else 0

    # --- tek kosu
    def kos(self, aday: dict | None) -> dict:
        """uret.ps1'i bir ayarla kosar. aday None: varsayilan ayar."""
        self.no += 1
        kimlik, ad = (aday["aday"], aday["ad"]) if aday else (hiz_ayari.VARSAYILAN, hiz_ayari.VARSAYILAN_AD)
        klasor = self.klasor / f"{self.no:02d}_{kimlik}"
        klasor.mkdir(parents=True)
        (klasor / "istem.txt").write_text(ISTEM, encoding="ascii")
        kalan = self._sonraki(aday)
        beklenen = self.varsayilanlar[-1]["toplam_sn"] if self.varsayilanlar else self.tahmin_sn
        self._tablo()
        for s in self.durum["adaylar"]:
            if aday and s["aday"] == kimlik:
                s["durum"] = "olculuyor"
        self.kaydet(ilerleme={"no": self.no, "toplam": self.no + kalan, "aday": kimlik, "ad": ad, "olcum_basladi": self.basla,
                              "kosu_basladi": time.time(), "kosu_tahmini_sn": round(beklenen), "sonraki_tahmini_sn": round(kalan * beklenen)})
        yaz(f"[{self.no}] {ad}: {self.kare} kare üretiliyor")
        komut = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(self.kok / "scripts" / "uret.ps1"),
                 "-Istem", str(klasor / "istem.txt"), "-Kare", str(self.kare), "-Seed", str(self.tohum), "-Cikti", str(klasor / "video.avi")]
        if self.varsayilanlar:   # varsayilandan iki kat uzun suren aday zaten kazanamaz
            komut += ["-TavanDk", str(int(2 * self.varsayilanlar[0]["toplam_sn"] // 60 + 2))]
        ortam = dict(os.environ, VT_ROOT=str(self.kok), VT_HIZ_AYARI=hiz_ayari.ortam_degeri(aday))
        t0 = time.monotonic()
        with open(klasor / "log.txt", "w", encoding="utf-8", errors="replace") as f:
            try:
                surec = subprocess.Popen(komut, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, cwd=str(self.kok), env=ortam, creationflags=CF)
            except OSError as e:
                raise Olculemedi("PowerShell başlatılamadı, ölçüm yapılamadı.") from e
            try:
                while surec.poll() is None:
                    if self.durdur.wait(0.5):
                        raise Durduruldu
            except BaseException:
                self._sureci_durdur(surec)
                raise
        gecen = time.monotonic() - t0
        if self.durdur.is_set() or disaridan_durdu(surec.returncode, _oku(klasor / "log.txt")):
            raise Durduruldu
        k = kosu_sonucu(klasor, surec.returncode, gecen)
        k["klasor"] = klasor.name
        yaz(f"    {k['sonuc']}: toplam {k['toplam_sn']} sn, metin {k['metin_sn']} sn, görüntü hesabı {k['ornekleme_sn']} sn, kapı {k['kapi'] or 'yok'}")
        return k

    def _sureci_durdur(self, surec) -> None:
        """uret.ps1 kokteki DUR dosyasini 5 sn'de bir yoklar, motoru kapatir ve gpu.kilit'i kaldirir: once ona sure taninir."""
        dur = self.kok / "DUR"
        bizim = not dur.exists()
        try:
            if bizim:
                dur.write_text("DUR", encoding="ascii")     # Studio'nun kendi imzasi: burada kapanirsak siradaki isten once temizler
            surec.wait(timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(surec.pid), "/T", "/F"], capture_output=True, stdin=subprocess.DEVNULL, creationflags=CF)
            else:
                surec.kill()
            try:
                surec.wait(timeout=10)
            except subprocess.TimeoutExpired:
                pass
        finally:
            if bizim:   # kalirsa siradaki uretimi durdurur
                dur.unlink(missing_ok=True)

    # --- butun olcum
    def onkosul(self) -> None:
        try:
            import cv2, numpy  # noqa: F401, E401
        except ImportError as e:
            raise Olculemedi("Görüntü denetimi için OpenCV ve NumPy kurulu olmalı. Kurulumu yeniden çalıştırın.") from e
        ortam = ortam_oku(self.kok)
        if ortam["neden"]:
            raise Olculemedi(ortam["neden"])
        self.klasor.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(self.klasor).free < 2 * 1024 ** 3:
            raise Olculemedi("Diskte yer kalmadı. Ölçüm için en az 2 GB boş alan gerekir.")
        self.kaydet(kart=ortam["kart"], motor=ortam["motor"])

    def isit(self, azami_sn: float = 120.0) -> None:
        """Ilk kosu model dosyalarini soguk diskten okur, sonrakiler kismen bellekten: varsayilan ayar haksiz yere yavas cikar.
        Dosyalar bir kez, motorun okudugu sirayla okunur; boylece her kosu ayni durumdan baslar."""
        self.kaydet(ilerleme={"no": 1, "toplam": 1 + self._sonraki(None), "aday": "", "ad": "Model dosyaları okunuyor", "olcum_basladi": self.basla,
                              "kosu_basladi": time.time(), "kosu_tahmini_sn": round(self.tahmin_sn), "sonraki_tahmini_sn": round(self._sonraki(None) * self.tahmin_sn)})
        model = Path(os.environ.get("VT_MODEL_DIR") or self.kok / "model")
        bitis = time.monotonic() + azami_sn
        tampon = bytearray(16 * 1024 * 1024)
        for ad in ("qwen3vl_32b_minimax_h3-Q4_K_M.gguf", "minimax_h3_fl2va_hyperflow_flash_14b-Q4_K_M.gguf",
                   "minimax_h3_audio_vae_fp32.safetensors", "minimax_h3_sol_vae_fp16.safetensors"):
            try:
                with open(model / ad, "rb", buffering=0) as f:
                    while f.readinto(tampon):
                        if self.durdur.is_set():
                            raise Durduruldu
                        if time.monotonic() > bitis:
                            return
            except OSError as e:
                raise Olculemedi("Model dosyaları okunamadı. Kurulumu yeniden çalıştırın.") from e

    def _karsilastir(self, k: dict) -> None:
        """Adayin videosunu varsayilanla karsilastirir; ffmpeg varsa ikisini yan yana gosteren kucuk bir video yazar."""
        if k["sonuc"] != "tamam":
            return
        taban, aday = (self.klasor / x["klasor"] / "video.avi" for x in (self.varsayilanlar[0], k))
        k["goruntu"] = benzerlik(taban, aday)
        if self.ffmpeg:
            hedef = self.klasor / k["klasor"] / "karsilastirma.mp4"
            r = subprocess.run([self.ffmpeg, "-v", "error", "-y", "-i", str(taban), "-i", str(aday), "-filter_complex", "[0:v]pad=iw+4:ih[sol];[sol][1:v]hstack,format=yuv420p",
                                "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-movflags", "+faststart", str(hedef)],
                               capture_output=True, stdin=subprocess.DEVNULL, creationflags=CF)
            if r.returncode == 0 and hedef.is_file():
                k["karsilastirma"] = f"{k['klasor']}/{hedef.name}"

    def _varsayilani_olc(self) -> None:
        k = self.kos(None)
        if k["sonuc"] == "kapi" and self.tohum == TOHUM and not self.varsayilanlar:
            self.tohum = self.durum["tohum"] = YEDEK_TOHUM
            k = self.kos(None)
        if k["sonuc"] != "tamam":
            raise Olculemedi({"bellek": "Deneme videosu varsayılan ayarla kart belleğine sığmadı. Kartı kullanan diğer programları kapatıp yeniden deneyin.",
                              "kapi": "Deneme videosu varsayılan ayarla görüntü denetiminden geçmedi, karşılaştırma yapılamadı."}.get(
                             k["sonuc"], "Deneme videosu varsayılan ayarla üretilemedi. Önce kısa bir video üretip motorun çalıştığını denetleyin."))
        self.varsayilanlar.append(k)
        taban = min(self.varsayilanlar, key=lambda v: v["toplam_sn"])
        self.kaydet(varsayilan={a: taban.get(a) for a in ("metin_sn", "ornekleme_sn", "toplam_sn", "kapi", "bellek_mb", "klasor")})

    def calistir(self) -> dict:
        self.onkosul()
        self.isit()
        self._varsayilani_olc()
        while aday := siradaki(self.liste, self.varsayilanlar, self.kosular, self.atlanan):
            k = self.kos(aday)
            self._karsilastir(k)
            self.kosular[aday["aday"]] = k
        onerilen, kazanc = sec(self.varsayilanlar, self.kosular)
        if onerilen and kazanc < 100 * TEKRAR_SINIRI:   # kucuk kazanc: ilk olcum sansa mi yavasti?
            self._varsayilani_olc()
            onerilen, kazanc = sec(self.varsayilanlar, self.kosular)
        self._tablo()
        self.kaydet(durum="bitti", onerilen=onerilen, kazanc_yuzde=kazanc, ilerleme=None)
        return self.durum


def _baglantiyi_izle(durdur: threading.Event) -> None:
    """Sunucu stdin'i acik tutar. Kapaninca (durdurma istegi, sunucunun kapanmasi) olcum durur.

    Bu beklerken acilan her alt surece stdin=DEVNULL verilmeli: Windows'ta okunmakta olan boruyu devralan surec acilirken takilir."""
    def _izle():
        try:
            while os.read(0, 1):
                pass
        except OSError:
            pass
        durdur.set()
    threading.Thread(target=_izle, daemon=True).start()


def _uykuyu_engelle() -> None:
    """Olcum 15 dakikaya yakin surer ve kullanici basindan kalkar: bilgisayar uyursa o kosunun suresi anlamsizlasir.
    Windows istegi bu is parcacigi bitince kendiliginden kalkar; guc ayarlari degismez."""
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(0x80000001))     # ES_CONTINUOUS | ES_SYSTEM_REQUIRED


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Kartta kaliteyi degistirmeyen en hizli ayari olcerek bulur.")
    p.add_argument("--kok", default=os.environ.get("VT_ROOT") or str(Path(__file__).resolve().parents[1]))
    p.add_argument("--kare", type=int, default=KARE_UZUN)
    p.add_argument("--tahmin", type=float, default=300.0, help="varsayilan ayarla bu kare sayisinin beklenen suresi (sn)")
    p.add_argument("--ffmpeg", default="")
    p.add_argument("--baglantili", action="store_true", help="stdin kapaninca dur (sunucu icin)")
    a = p.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    durdur = threading.Event()
    if a.baglantili:
        _baglantiyi_izle(durdur)
    _uykuyu_engelle()
    o = Olcum(Path(a.kok), a.kare, a.tahmin, durdur, a.ffmpeg)
    try:
        s = o.calistir()
        yaz(f"Önerilen: {s['onerilen']} (%{s['kazanc_yuzde']} daha hızlı)" if s["onerilen"] else "Şimdiki ayar bu kart için en hızlısı.")
        return 0
    except (Durduruldu, KeyboardInterrupt):
        o.kaydet(durum="durduruldu", ilerleme=None)
        yaz("Ölçüm durduruldu. Ayar değişmedi.")
        return 2
    except Olculemedi as e:
        o.kaydet(durum="hata", hata=str(e), ilerleme=None)
        yaz(str(e))
        return 1


if __name__ == "__main__":
    kod = main()
    sys.stdout.flush()
    os._exit(kod)     # stdin'i bekleyen is parcacigi normal kapanisi kilitleyebilir
