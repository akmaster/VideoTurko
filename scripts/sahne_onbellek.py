#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sahne_onbellek.py: cekim kunyesi (cekim.json) ve hazir sahne bulma.
Take records (cekim.json) and finding a scene that was already rendered from exactly the same input.

Olculen gercek: ayni istem + tohum + kare + boyut + fps + ilk/son kare, ayni motor ve modelle bayt bayt ayni
videoyu verir. Bu girdilerin ozeti cekimin anahtaridir; anahtari tutan, saglam ve kalite kapisindan kalmamis
bir cekim varsa sahne uretilmez, kopyalanir. Zincirde ilk karenin ICERIGI anahtarda oldugu icin degisen
sahneden sonrakiler kendiliginden yeniden cekilir. Hiz ayari anahtara girmez, kunyeye yazilir.
Yalniz standart kutuphane.
"""

import hashlib
import json
import os
import shutil
import struct
import threading
import time
from pathlib import Path

KOK = Path(os.environ.get("VT_ROOT") or Path(__file__).resolve().parent.parent)

KUNYE_ADI = "cekim.json"
EN_KUCUK_KLIP = 100_000
# uret.ps1'in goruntuyu belirleyen sabit ayarlari (6 adim, cfg 1, euler, hyperflow-h3-flash-6). Biri degisirse
# bu ad da degistirilir; yoksa eski ayarla cekilmis sahneler hazir sayilir.
URETIM_AYARI = "h3-flash-6adim-cfg1"

MODEL_DOSYALARI = (
    "minimax_h3_fl2va_hyperflow_flash_14b-Q4_K_M.gguf",
    "qwen3vl_32b_minimax_h3-Q4_K_M.gguf",
    "minimax_h3_sol_vae_fp16.safetensors",
    "minimax_h3_audio_vae_fp32.safetensors",
)


def json_oku(yol: Path) -> dict | None:
    """Sozluk iceren JSON dosyasi; yoksa ya da bozuksa None."""
    for bekle in (0.02, 0.05, 0.1, 0.2, 0.4, None):
        try:
            veri = json.loads(yol.read_text(encoding="utf-8"))
            return veri if isinstance(veri, dict) else None
        except PermissionError:  # Windows: dosya tam o anda degistiriliyor ya da taraniyor; "yok" degildir
            if bekle is None:
                return None
            time.sleep(bekle)
        except (OSError, ValueError):
            return None


def json_yaz(yol: Path, veri: dict) -> None:
    """Atomik yazim: yarida kesilirse eski dosya oldugu gibi kalir."""
    yol.parent.mkdir(parents=True, exist_ok=True)
    tmp = yol.with_name(f".{yol.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(json.dumps(veri, ensure_ascii=False, indent=2))
            f.flush()
            os.fsync(f.fileno())
        for bekle in (0.02, 0.05, 0.1, 0.2, 0.4, None):
            try:
                os.replace(tmp, yol)
                return
            except PermissionError:  # Windows: dosyayi o anda baska bir is parcacigi okuyor
                if bekle is None:
                    raise
                time.sleep(bekle)
    finally:
        tmp.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# Ozetler ve kimlikler
# ---------------------------------------------------------------------------
def dosya_ozeti(yol: Path | str | None) -> str | None:
    """Dosya iceriginin sha256'si; dosya yoksa None."""
    if not yol:
        return None
    h = hashlib.sha256()
    try:
        with open(yol, "rb") as f:
            for blok in iter(lambda: f.read(1024 * 1024), b""):
                h.update(blok)
    except OSError:
        return None
    return h.hexdigest()


_PARMAK_IZLERI: dict[str, tuple[int, int, str]] = {}


def parmak_izi(yol: Path) -> str:
    """Buyuk dosyanin hizli kimligi: boyut + dosyaya yayilmis 17 blogun ozeti.

    Model dosyalari 10+ GB: tam ozet dakikalar surer. Degisiklik zamani ise kopyalanan ya da geri yuklenen
    ayni dosyada degisir, bu yuzden kimlige girmez (yalniz bellek onbelleginin gecerliligi icin bakilir).
    """
    try:
        st = yol.stat()
    except OSError:
        return "yok"
    onceki = _PARMAK_IZLERI.get(str(yol))
    if onceki and onceki[:2] == (st.st_size, st.st_mtime_ns):
        return onceki[2]
    h = hashlib.sha256(str(st.st_size).encode())
    blok = 64 * 1024
    try:
        with open(yol, "rb") as f:
            for i in range(17):
                f.seek(max(0, st.st_size - blok) * i // 16)
                h.update(f.read(blok))
    except OSError:
        return "okunamadi"
    iz = h.hexdigest()[:16]
    _PARMAK_IZLERI[str(yol)] = (st.st_size, st.st_mtime_ns, iz)
    return iz


def _motor_secimi(kok: Path) -> tuple[Path, str]:
    """uret.ps1 ile ayni sira: VT_ENGINE_BIN, engine/secili_motor.json, engine/bin. (klasor, motor turu)"""
    secili = json_oku(kok / "engine" / "secili_motor.json") or {}
    tur = str(secili.get("motor") or "")
    klasor = kok / "engine" / "bin"
    if tur and secili.get("bin"):
        klasor = kok / str(secili["bin"]).replace("\\", "/")
    if os.environ.get("VT_ENGINE_BIN"):
        klasor = Path(os.environ["VT_ENGINE_BIN"])
    elle = os.environ.get("VT_ENGINE_TYPE", "").strip().lower()
    if elle.startswith("stock") and not tur.startswith("stock_"):
        tur = "stock_elle"
    elif elle.startswith("release"):
        tur = "release"
    return klasor, tur or "release"


def motor_kimligi(kok: Path | None = None) -> dict:
    """{"motor", "motor_turu", "model"}: su an uretim yapacak motorun ve modelin kimligi."""
    kok = Path(kok or KOK)
    klasor, tur = _motor_secimi(kok)
    parcalar = [klasor / "sd-cli.exe"]
    try:
        parcalar += sorted(klasor.glob("*.dll"), key=lambda p: p.name.lower())
    except OSError:
        pass
    motor = hashlib.sha256("|".join(f"{p.name.lower()}:{parmak_izi(p)}" for p in parcalar).encode()).hexdigest()[:16]
    model_dir = Path(os.environ.get("VT_MODEL_DIR") or kok / "model")
    model = hashlib.sha256("|".join(f"{ad}:{parmak_izi(model_dir / ad)}" for ad in MODEL_DOSYALARI).encode()).hexdigest()[:16]
    return {"motor": motor, "motor_turu": tur, "model": model}


def asama_sayisi(kare: int, genislik: int, yukseklik: int, tek_asama: bool, motor_turu: str) -> int:
    """uret.ps1'in secimi: stock motor hep tek gecis; yamali motor 7680 jetonun ustunde iki asama (-TekAsama ile tek)."""
    if tek_asama or motor_turu.startswith("stock_"):
        return 1
    jeton = (genislik // 32) * (yukseklik // 32) * ((kare - 5) // 17 * 5 + 2)
    return 2 if jeton > 7680 else 1


# ---------------------------------------------------------------------------
# Anahtar ve kunye
# ---------------------------------------------------------------------------
def girdi_hazirla(
    istem: str,
    tohum: int,
    kare: int,
    genislik: int,
    yukseklik: int,
    fps: int,
    tek_asama: bool,
    ilk_kare: Path | None = None,
    son_kare: Path | None = None,
    kimlik: dict | None = None,
) -> dict:
    """Bir cekimin videoyu belirleyen butun girdileri. ilk_kare / son_kare dosya yolu; ozeti (sha256) alinir."""
    kimlik = kimlik or motor_kimligi()
    return {
        "istem": str(istem),
        "tohum": int(tohum),
        "kare": int(kare),
        "genislik": int(genislik),
        "yukseklik": int(yukseklik),
        "fps": int(fps),
        "asama": asama_sayisi(int(kare), int(genislik), int(yukseklik), bool(tek_asama), kimlik["motor_turu"]),
        "ilk_kare_sha256": dosya_ozeti(ilk_kare),
        "son_kare_sha256": dosya_ozeti(son_kare),
        "motor": kimlik["motor"],
        "model": kimlik["model"],
    }


def anahtar(girdi: dict) -> str:
    """Girdilerin ozeti: hiz ayari da ayniysa, anahtari ayni iki cekimin videosu bayt bayt aynidir.
    Hiz ayari bilerek disarida: ayar degisince hazir sahneler yeniden cekilmez."""
    alanlar = ("istem", "tohum", "kare", "genislik", "yukseklik", "fps", "asama",
               "ilk_kare_sha256", "son_kare_sha256", "motor", "model")
    ham = json.dumps([URETIM_AYARI] + [girdi.get(a) for a in alanlar], ensure_ascii=False)
    return hashlib.sha256(ham.encode("utf-8")).hexdigest()


def ayni_istek(kunye: dict, girdi: dict) -> bool:
    """Ayni filmin devam ettirilmesi icin: kullanicinin girdileri ayni mi? Motor ya da model guncellemesi
    yarim kalan filmin bitmis sahnelerini bosa cikarmaz, bu yuzden onlara bakilmaz."""
    alanlar = ("istem", "tohum", "kare", "genislik", "yukseklik", "fps", "ilk_kare_sha256", "son_kare_sha256")
    return all(kunye.get(a) == girdi.get(a) for a in alanlar)


def kunye_oku(klasor: Path) -> dict | None:
    return json_oku(klasor / KUNYE_ADI)


def kunyeye_ekle(klasor: Path, kunye: dict | None = None, **alanlar) -> None:
    """Cekimin kunyesine alan ekler. kunye: dosyasi olmayan eski cekim icin turetilmis kunye."""
    kunye = kunye or kunye_oku(klasor)
    if kunye:
        json_yaz(klasor / KUNYE_ADI, {**kunye, **alanlar})


def _hiz_ayari(kok: Path) -> dict | None:
    veri = json_oku(kok / "runs" / "hiz_ayari.json")
    return {a: veri[a] for a in ("aday", "ad", "tarih") if a in veri} if veri else None


def kunye_yaz(
    klasor: Path,
    no: int,
    girdi: dict,
    *,
    baglanti: str,
    sure_sn: float,
    kapi: dict,
    devir_kare: Path | None = None,
    asama: int | None = None,
    kok: Path | None = None,
    ek: dict | None = None,
) -> dict:
    """Biten cekimin kunyesini yazar. asama: gerceklesen asama sayisi (kart bellegi yetmeyince ikiye donulebilir)."""
    video = klasor / "video.avi"
    anahtarlar = [anahtar(girdi)]
    if asama and asama != girdi["asama"]:
        anahtarlar.append(anahtar({**girdi, "asama": asama}))
    kunye = {
        "no": int(no),
        **girdi,
        "asama": asama or girdi["asama"],
        "baglanti": baglanti,
        "anahtarlar": anahtarlar,
        "devir_kare_sha256": dosya_ozeti(devir_kare),
        "video_sha256": dosya_ozeti(video),
        "video_bayt": video.stat().st_size,
        "sure_sn": round(float(sure_sn), 1),
        "tarih": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "kapi": kapi,
        "hiz_ayari": _hiz_ayari(Path(kok or KOK)),
        "onbellekten": None,
        **(ek or {}),
    }
    json_yaz(klasor / KUNYE_ADI, kunye)
    return kunye


# ---------------------------------------------------------------------------
# Saglamlik ve arama
# ---------------------------------------------------------------------------
def klip_saglam(avi: Path, kunye: dict | None = None) -> bool:
    """Klip eksiksiz mi: boyut, AVI basligindaki uzunluk ve kunye varsa icerik ozeti."""
    try:
        boyut = avi.stat().st_size
        if boyut <= EN_KUCUK_KLIP:
            return False
        with open(avi, "rb") as f:
            bas = f.read(12)
            f.seek(max(0, boyut - 256 * 1024))
            son = f.read()
    except OSError:
        return False
    if bas[:4] != b"RIFF":
        return False
    if bas[8:12] == b"AVI ":
        # Motor kare dizinini (idx1) ve uzunlugu en son yazar: ikisi de yoksa yazim yarida kalmistir.
        # Dosyadan buyuk uzunluk, dosyanin sonradan kesildigini gosterir.
        uzunluk = struct.unpack("<I", bas[4:8])[0]
        if (uzunluk == 0 and b"idx1" not in son) or uzunluk + 8 > boyut + 1024:
            return False
    if kunye and kunye.get("video_sha256"):
        return kunye.get("video_bayt") == boyut and dosya_ozeti(avi) == kunye["video_sha256"]
    return True


def kapidan_kaldi(kunye: dict | None) -> bool:
    return ((kunye or {}).get("kapi") or {}).get("sonuc") == "RED"


_KUNYELER: dict[str, tuple[int, dict]] = {}


def _kunye_hizli(yol: Path) -> dict | None:
    """Arama her film icin butun kunyelere bakar; degismeyen dosya yeniden okunmaz."""
    try:
        zaman = yol.stat().st_mtime_ns
    except OSError:
        return None
    onceki = _KUNYELER.get(str(yol))
    if onceki and onceki[0] == zaman:
        return onceki[1]
    kunye = json_oku(yol)
    if kunye is not None:
        _KUNYELER[str(yol)] = (zaman, kunye)
    return kunye


def kunyeleri_tara(film_koku: Path) -> list[tuple[Path, dict]]:
    """Butun filmlerin filmdeki ve saklanan cekimleri: (klasor, kunye)."""
    def _alt(klasor, on_ek: str) -> list[Path]:
        try:
            with os.scandir(klasor) as d:
                return sorted(Path(e.path) for e in d if e.name.startswith(on_ek) and e.is_dir())
        except OSError:
            return []

    sonuc = []
    for film in _alt(film_koku, "film_"):
        for sahne in _alt(film, "sahne_"):
            if not sahne.name[6:].isdigit():    # Gezgin'de alinmis yedek: "sahne_3 - Kopya"
                continue
            for klasor in [sahne, *_alt(sahne / "cekimler", "")]:
                kunye = _kunye_hizli(klasor / KUNYE_ADI)
                if kunye:
                    sonuc.append((klasor, kunye))
    return sonuc


def hazir_cekim_bul(film_koku: Path, aranan: str, kunyeler: list[tuple[Path, dict]] | None = None) -> tuple[Path | None, str]:
    """Anahtari tutan kullanilabilir cekimin klasoru ve sonuc: hazir | yok | kapi | bozuk.

    Kapidan kalan cekim kullanilmaz. kunyeler: art arda aramalarda klasorler bir kez taransin diye.
    """
    neden = "yok"
    for klasor, kunye in kunyeleri_tara(film_koku) if kunyeler is None else kunyeler:
        if aranan not in (kunye.get("anahtarlar") or []):
            continue
        if kapidan_kaldi(kunye):
            neden = "kapi" if neden == "yok" else neden
        elif klip_saglam(klasor / "video.avi", kunye):
            return klasor, "hazir"
        else:
            neden = "bozuk"
    return None, neden


# Plan ekraninda "neden cekilecek" icin: hangi girdi farkli? Kullanicinin degistirme sirasiyla.
_FARK_ALANLARI = (
    ("istem", ("istem",)), ("tohum", ("tohum",)), ("sure", ("kare",)), ("boyut", ("genislik", "yukseklik", "fps")),
    ("ilk_kare", ("ilk_kare_sha256", "son_kare_sha256")), ("model", ("motor", "model", "asama")),
)


def farklar(kunye: dict, girdi: dict) -> list[str]:
    """Cekimin girdisiyle istenen girdi arasindaki farklar; eski klipte bilinmeyen alanlar sayilmaz."""
    return [ad for ad, alanlar in _FARK_ALANLARI
            if any(a in kunye and a in girdi and kunye[a] != girdi[a] for a in alanlar)]


# Uretim gunlukleri ve ara dosyalar cekime ait; tarayici on izlemesi yeni yerinde yeniden uretilir.
_KOPYALANMAYAN = {KUNYE_ADI, "preview.mp4", "video.mp4", "gecis.json"}


def hazir_cekimi_kopyala(kaynak: Path, hedef: Path, no: int, sahne_no: int, baglanti: str) -> dict | None:
    """Hazir cekimi hedef sahne klasorune kopyalar ve kopyayi dogrular. Dogrulanmazsa None (sahne uretilir)."""
    kunye = kunye_oku(kaynak)
    if not kunye:
        return None
    hedef.mkdir(parents=True, exist_ok=True)
    try:
        for dosya in kaynak.iterdir():
            if not dosya.is_file() or dosya.name in _KOPYALANMAYAN or dosya.name.startswith("."):
                continue
            ad = dosya.name
            if ad.startswith("devir_kare_"):
                ad = f"devir_kare_{sahne_no}.png"
            shutil.copy2(dosya, hedef / ad)
    except OSError:
        return None
    if not klip_saglam(hedef / "video.avi", kunye):
        return None
    kare = hedef / f"devir_kare_{sahne_no}.png"
    if dosya_ozeti(kare) != kunye.get("devir_kare_sha256"):  # kopyalanirken kaynak degismis: videodan cikarilir
        kare.unlink(missing_ok=True)
    sahne_dir = kaynak if kaynak.name.startswith("sahne_") else kaynak.parent.parent
    kunye.update({
        "no": int(no),
        "baglanti": baglanti,
        "tarih": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "onbellekten": {"film_id": sahne_dir.parent.name, "sahne": int(sahne_dir.name[6:] or 0), "cekim": kunye.get("no")},
    })
    for ad in ("onay", "uc_kilitli", "kabul_ilk_kareler"):  # yalniz cekildigi filmde anlamli
        kunye.pop(ad, None)
    json_yaz(hedef / KUNYE_ADI, kunye)
    return kunye
