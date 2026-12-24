#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
hiz_ayari.py: olculmus hiz ayari (runs/hiz_ayari.json): adaylar, kart ve motor kimligi, denetim, okuma ve yazma.
Measured speed setting: candidates, card and engine identity, validation. Standard library only.

hiz_olc.py (olcum), studio/sunucu/hiz_olcumu.py (arayuz) ve uret.sh kullanir. uret.ps1 ayni kurallari
scripts/kart.ps1 icinde uygular (Hiz-Ayari-Bul); ikisinin ayni karari verdigini tests/test_hiz_ayari.py denetler.
uret.sh icin: python -I hiz_ayari.py --kok <VT_ROOT> --motor-klasoru <klasor> --motor-adi <ad>
  1. satir gunluge yazilir; ayar uygulanacaksa 2. satir "te is_parcacigi dikkat_butcesi geri" olur.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

CF = getattr(subprocess, "CREATE_NO_WINDOW", 0)
SURUM = 1
DOSYA = "hiz_ayari.json"
VARSAYILAN = "varsayilan"
VARSAYILAN_AD = "Varsayılan"
VARSAYILAN_AYAR = {"te": "cpu", "is_parcacigi": 4, "dikkat_butcesi": 0.05}

# Motorun kendi varsayilani 2 GiB'tir (stable-diffusion.cpp 532d2c1, minimax_h3.hpp DEFAULT_ATTN_CHUNK_BUDGET_GIB): bu
# boyutlarda butun dikkat basliklari tek seferde hesaplanir. 0.05 onlari gruplara boler; matematik aynidir. 192 karede
# hesap tamponu iki degerde de yaklasik 3,5 GB olculdu, yani kucuk butce bu motorda bellek kazandirmiyor.
BUYUK_BUTCE = 2
AZAMI_CEKIRDEK = 16


def performans_cekirdegi() -> int:
    """Hizli fiziksel cekirdek sayisi. Karma islemcide verimlilik cekirdekleri sayilmaz: motorun is parcaciklari
    her katmanda birbirini bekler, yavas cekirdek hepsini yavaslatir. Okunamazsa mantiksal sayinin yarisi."""
    try:
        siniflar = _windows_cekirdekleri() if os.name == "nt" else _linux_cekirdekleri()
    except Exception:
        siniflar = []
    if siniflar:
        return siniflar.count(max(siniflar))
    return max(1, (os.cpu_count() or 2) // 2)


def _windows_cekirdekleri() -> list[int]:
    """GetLogicalProcessorInformationEx(RelationProcessorCore): cekirdek basina bir kayit, 9. bayt verimlilik sinifi."""
    import ctypes
    from ctypes import wintypes

    al = ctypes.WinDLL("kernel32", use_last_error=True).GetLogicalProcessorInformationEx
    al.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD)]
    boy = wintypes.DWORD(0)
    al(0, None, ctypes.byref(boy))
    tampon = ctypes.create_string_buffer(boy.value)
    if not boy.value or not al(0, tampon, ctypes.byref(boy)):
        return []
    ham, siniflar, i = tampon.raw[:boy.value], [], 0
    while i + 10 <= len(ham):
        siniflar.append(ham[i + 9])
        adim = int.from_bytes(ham[i + 4:i + 8], "little")
        if adim < 10:
            break
        i += adim
    return siniflar


def _linux_cekirdekleri() -> list[int]:
    cekirdekler = {}
    for klasor in Path("/sys/devices/system/cpu").glob("cpu[0-9]*"):
        es = (klasor / "topology" / "thread_siblings_list")
        if es.is_file():
            hiz = klasor / "cpufreq" / "cpuinfo_max_freq"
            cekirdekler[es.read_text().strip()] = int(hiz.read_text()) if hiz.is_file() else 0
    return list(cekirdekler.values())


def adaylar(cekirdek: int | None = None) -> list[dict]:
    """Olculecek adaylar, umut verenden baslayarak. Kaliteyi belirleyen hicbir sey (adim, cfg, boyut, kare, model,
    f32, flash-attn, karosuz VAE) aday degildir; yalniz ayni hesabin nerede ve kac parcada yapildigi degisir."""
    n = min(AZAMI_CEKIRDEK, cekirdek or performans_cekirdegi())
    kartta = "Metin modeli istemi işlemci yerine ekran kartında okur."
    islemcide = f"Metin modeli istemi işlemcide, 4 yerine {n} çekirdekle okur."
    buyuk = "Görüntü hesabı daha az parçaya bölünür."
    liste = [
        ("te_gpu_butce", "İstem ekran kartında, görüntü büyük parçalarla", f"{kartta} {buyuk}", ("gpu", 4, BUYUK_BUTCE)),
        ("te_gpu", "İstem ekran kartında", kartta, ("gpu", 4, 0.05)),
    ]
    if n > VARSAYILAN_AYAR["is_parcacigi"]:
        liste += [
            ("cekirdek_butce", "İstem işlemcide, daha çok çekirdek, görüntü büyük parçalarla", f"{islemcide} {buyuk}", ("cpu", n, BUYUK_BUTCE)),
            ("cekirdek", "İstem işlemcide, daha çok çekirdek", islemcide, ("cpu", n, 0.05)),
        ]
    return [{"aday": a, "ad": ad, "aciklama": ac, "ayar": dict(zip(VARSAYILAN_AYAR, deger))} for a, ad, ac, deger in liste]


def ortam_degeri(aday: dict | None) -> str:
    """VT_HIZ_AYARI: olcum kosusunda aday, ayar dosyasina yazilmadan boyle verilir. None: varsayilan ayar."""
    if aday is None:
        return VARSAYILAN
    return ";".join([f"aday={aday['aday']}"] + [f"{a}={d}" for a, d in aday["ayar"].items()])


# ---------------------------------------------------------------------------
# Kimlik: ayar yalniz olculdugu kart, surucu ve motorla gecerlidir
# ---------------------------------------------------------------------------
def kart_oku() -> dict | None:
    """{"ad", "vram_mb", "surucu"}: ilk NVIDIA kart. Okunamazsa None. Sorgu Studio'nun get_gpu_info sorgusuyla aynidir."""
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.used,memory.total,compute_cap,driver_version,utilization.gpu,utilization.memory",
                            "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10, creationflags=CF, stdin=subprocess.DEVNULL)
        alan = [a.strip() for a in r.stdout.splitlines()[0].split(",")]
        return {"ad": ", ".join(alan[:-6]), "vram_mb": int(alan[-5]), "surucu": alan[-3]} if len(alan) >= 7 else None
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return None


def json_oku(yol: Path) -> dict | None:
    """Bozuk ya da nesne olmayan dosya: None."""
    try:
        veri = json.loads(Path(yol).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    return veri if isinstance(veri, dict) else None


def json_yaz(yol: Path, veri: dict) -> None:
    """Atomik yazim. Windows'ta baska surec dosyayi okurken degistirme reddedilebilir; kisa araliklarla yinelenir."""
    yol = Path(yol)
    yol.parent.mkdir(parents=True, exist_ok=True)
    gecici = yol.with_name(f"{yol.name}.{os.getpid()}.tmp")
    gecici.write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")
    for deneme in range(20):
        try:
            os.replace(gecici, yol)
            return
        except PermissionError:
            time.sleep(0.05 * (deneme + 1))
    gecici.unlink(missing_ok=True)
    raise PermissionError(f"yazilamadi: {yol}")


def motor_secimi(kok: Path) -> tuple[Path, str, bool]:
    """uret.ps1 ile ayni secim: VT_ENGINE_BIN, engine/secili_motor.json, engine/bin. (klasor, motor adi, hazir motor mu)"""
    secili = json_oku(Path(kok) / "engine" / "secili_motor.json") or {}
    klasor, ad = Path(kok) / "engine" / "bin", str(secili.get("motor") or "")
    if ad and secili.get("bin"):
        klasor = Path(kok) / str(secili["bin"]).replace("\\", "/")
    stock = ad.lower().startswith("stock_")
    elle = os.environ.get("VT_ENGINE_BIN")
    if elle:
        stock = stock and os.path.normcase(os.path.abspath(elle)) == os.path.normcase(os.path.abspath(klasor))
        klasor = Path(elle)
    tur = os.environ.get("VT_ENGINE_TYPE", "").strip().lower()
    if tur.startswith("stock"):
        ad, stock = ad or "stock_elle", True
    elif tur.startswith("release"):
        stock = False
    return klasor, ad, stock


def motor_kimligi(klasor: Path, ad: str) -> str:
    """"<ad>/<sd-cli boyutu>/<kitaplik boyutlari toplami>": motor guncellenince degisir. Motor yoksa bos."""
    klasor = Path(klasor)
    for sd in (klasor / "sd-cli.exe", klasor / "sd-cli"):
        if sd.is_file():
            toplam = sum(p.stat().st_size for p in klasor.iterdir()
                         if p.is_file() and (p.suffix.lower() == ".dll" or re.search(r"\.so(\.\d+)*$", p.name)))
            return f"{ad}/{sd.stat().st_size}/{toplam}"
    return ""


# ---------------------------------------------------------------------------
# Denetim, okuma, yazma
# ---------------------------------------------------------------------------
def denetle(ayar: dict) -> tuple[dict | None, str]:
    """Beyaz liste ve aralik: (ayar, "") ya da (None, neden). Tek gecersiz deger butun ayari gecersiz kilar."""
    s = dict(VARSAYILAN_AYAR)
    for ad, deger in ayar.items():
        v = str(deger).strip()
        if ad == "te" and v in ("cpu", "gpu"):
            s[ad] = v
        elif ad == "is_parcacigi" and re.fullmatch(r"[0-9]{1,2}", v, re.A) and 1 <= int(v) <= 64:
            s[ad] = int(v)
        elif ad == "dikkat_butcesi" and re.fullmatch(r"[0-9]+(\.[0-9]+)?", v, re.A) and float(v) <= 2:
            s[ad] = int(float(v)) if float(v).is_integer() else float(v)
        else:
            return None, "gecersiz deger (%s)" % re.sub(r"[^\x20-\x7e]", "?", f"{ad}={v}")
    return s, ""


def _yok(neden: str) -> dict:
    return {"ayar": None, "satir": f"bilgi: hiz ayari yok sayildi: {neden}; varsayilan ayarla uretiliyor", "neden": neden}


def coz(veri: dict | None, kart: dict | None, motor: str) -> dict:
    """Ayar dosyasinin icerigi bu kart ve motorda uygulanir mi?
    {"ayar": None | {...}, "aday", "satir": gunluk satiri, "neden": uygulanmiyorsa kisa neden}"""
    if veri is None:
        return _yok("runs/hiz_ayari.json okunamadi (bozuk)")
    aday = str(veri.get("aday") or "")
    if aday == VARSAYILAN:
        return {"ayar": None, "satir": "", "neden": ""}
    if not kart:
        return _yok("kart bilgisi okunamadi (nvidia-smi)")
    olculen = veri.get("kart") if isinstance(veri.get("kart"), dict) else {}
    for alan, ad in (("ad", "kart"), ("vram_mb", "kart bellegi"), ("surucu", "surucu")):
        eski = str(olculen.get(alan, "")).strip()
        if eski != str(kart[alan]):
            return _yok("%s eslesmiyor (olculen '%s', simdiki '%s'); karti yeniden olcun" % (ad, re.sub(r"[^\x20-\x7e]", "?", eski), kart[alan]))
    if not motor or str(veri.get("motor", "")) != motor:
        return _yok("video motoru eslesmiyor (olcumden sonra degisti); karti yeniden olcun")
    if not isinstance(veri.get("ayar"), dict):
        return _yok("ayar alani gecersiz")
    if not re.fullmatch(r"[a-z0-9_]{1,40}", aday):
        return _yok("aday adi gecersiz")
    ayar, hata = denetle(veri["ayar"])
    if hata:
        return _yok(hata)
    satir = "bilgi: hiz ayari: aday=%s te=%s is_parcacigi=%s dikkat_butcesi=%s (olcum %s)" % (
        aday, *ayar.values(), re.sub(r"[^0-9A-Za-z_.:-]", "", str(veri.get("olcum") or "")))
    return {"ayar": ayar, "aday": aday, "satir": satir, "neden": ""}


def dosya_yolu(kok: Path) -> Path:
    return Path(kok) / "runs" / DOSYA


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="uret.sh icin: gecerli hiz ayarini yazar")
    p.add_argument("--kok", required=True)
    p.add_argument("--motor-klasoru", required=True)
    p.add_argument("--motor-adi", default="")
    a = p.parse_args(argv)
    gecici = os.environ.get("VT_HIZ_AYARI", "").strip()
    if gecici == VARSAYILAN:
        print("bilgi: hiz ayari: varsayilan ayar (olcum kosusu)")
        return 0
    if gecici:
        alan = dict(x.partition("=")[::2] for x in gecici.split(";") if x.strip())
        aday = alan.pop("aday", "").strip()
        ayar, hata = denetle({k.strip(): v for k, v in alan.items()})
        if not hata and not re.fullmatch(r"[a-z0-9_]{1,40}", aday):
            hata = "aday adi gecersiz"
        s = _yok(hata) if hata else {"ayar": ayar, "satir": "bilgi: hiz ayari: aday=%s te=%s is_parcacigi=%s dikkat_butcesi=%s (olcum kosusu)" % (aday, *ayar.values())}
    elif dosya_yolu(a.kok).is_file():
        s = coz(json_oku(dosya_yolu(a.kok)), kart_oku(), motor_kimligi(Path(a.motor_klasoru), a.motor_adi))
    else:
        return 0
    print(s["satir"])
    if s["ayar"]:
        print(*s["ayar"].values(), 0 if gecici else 1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
