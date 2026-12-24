"""What the gallery can read from the media files themselves, without ffprobe and without guessing.

avi_olc and mp4_olc read the size, frame count and frame rate from the container headers. kapi_oku
finds the quality-gate result in a job's own log lines, olay_kapilari finds it in runs/olaylar.txt
by the job folder it names. A value that cannot be read is None, never a default.

Nothing here touches server state; rota_galeri.py builds the answer of GET /api/runs with it.
"""

import json
import re
import struct
from pathlib import Path

_SAYI = r"([\d.,]+)(?:\s*\([^)]*\))?"
_KAPI_OLCULU = re.compile(rf"KAPI (GECTI|RED):\s*(?:\[[^\]]*\]\s*)?kare={_SAYI}\s*gurultu={_SAYI}\s*orta_akis={_SAYI}")
_KAPI = re.compile(r"KAPI (GECTI|RED|CALISMADI)\b")
_PAFTA_KLASORU = re.compile(r"pafta=(.+?)[\\/]pafta_[^\\/]*\.png")
_KARE_SATIRI = re.compile(r"uret:\s*(\d+)\s*kare,\s*(\d+)x(\d+)")

_AZAMI_ONBELLEK = 4000
_onbellek: dict[tuple[str, str], tuple[tuple[int, int], object]] = {}


def onbellekli(dosya: Path, islev):
    """islev(dosya), remembered until the file changes. A missing file gives None."""
    try:
        st = dosya.stat()
    except OSError:
        return None
    damga, anahtar = (st.st_mtime_ns, st.st_size), (islev.__name__, str(dosya))
    kayit = _onbellek.get(anahtar)
    if kayit and kayit[0] == damga:
        return kayit[1]
    deger = islev(dosya)
    if len(_onbellek) >= _AZAMI_ONBELLEK:
        _onbellek.clear()
    _onbellek[anahtar] = (damga, deger)
    return deger


def json_sozluk(dosya: Path) -> dict:
    """The JSON object in the file; {} when it is missing, broken or something else."""
    try:
        veri = json.loads(dosya.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    return veri if isinstance(veri, dict) else {}


def metin_oku(dosya: Path) -> str:
    try:
        return dosya.read_text(encoding="utf-8-sig", errors="replace").strip()
    except OSError:
        return ""


def tam_sayi(deger, en_az: int = 0) -> int | None:
    """An integer that is really known: -1 (chosen at random), "" and other text give None."""
    if isinstance(deger, bool):
        return None
    try:
        sayi = int(deger)
    except (TypeError, ValueError, OverflowError):
        return None
    return sayi if sayi >= en_az else None


# ---------------------------------------------------------------------------
# Container headers
# ---------------------------------------------------------------------------
def avi_olc(dosya: Path) -> dict:
    """Frame count, frame rate and size from the main header (avih) of an AVI file."""
    try:
        with dosya.open("rb") as f:
            bas = f.read(512)
    except OSError:
        return {}
    i = bas.find(b"avih")
    if bas[:4] != b"RIFF" or bas[8:12] != b"AVI " or i < 0 or len(bas) < i + 48:
        return {}
    kare_us, _, _, _, kare, _, _, _, en, boy = struct.unpack_from("<10I", bas, i + 8)
    return _olculer(kare, 1_000_000 / kare_us if kare_us else 0, en, boy)


def mp4_olc(dosya: Path) -> dict:
    """Duration, frame count, frame rate and size of the video track of an MP4 file."""
    try:
        with dosya.open("rb") as f:
            moov = _moov(f, dosya.stat().st_size)
    except (OSError, struct.error):
        return {}
    try:
        for ad, iz in _kutular(moov):
            if ad == b"trak":
                sonuc = _iz_olc(iz)
                if sonuc:
                    return sonuc
    except (struct.error, IndexError):
        pass
    return {}


def _olculer(kare: int, fps: float, en: int, boy: int) -> dict:
    """A streamed file can carry zeros in its header: those values stay unknown."""
    fps = round(fps, 3)
    if abs(fps - round(fps)) < 0.02:
        fps = int(round(fps))
    olculur = 0 < fps <= 240
    return {
        "kare": kare if 0 < kare < 10_000_000 else None,
        "fps": fps if olculur else None,
        "sure": round(kare / fps, 2) if kare > 0 and olculur else None,
        "en": en if 0 < en <= 16384 else None,
        "boy": boy if 0 < boy <= 16384 else None,
    }


def _moov(f, boyut: int) -> bytes:
    yer = 0
    while yer + 8 <= boyut:
        f.seek(yer)
        bas = f.read(16)
        uzunluk, ad = struct.unpack(">I4s", bas[:8])
        govde = 8
        if uzunluk == 1:
            uzunluk, govde = struct.unpack(">Q", bas[8:16])[0], 16
        elif uzunluk == 0:
            uzunluk = boyut - yer
        if uzunluk < govde:
            return b""
        if ad == b"moov":
            f.seek(yer + govde)
            return f.read(min(uzunluk - govde, 32 * 1024 * 1024))
        yer += uzunluk
    return b""


def _kutular(veri: bytes):
    yer = 0
    while yer + 8 <= len(veri):
        uzunluk, ad = struct.unpack_from(">I4s", veri, yer)
        if uzunluk < 8:
            return
        yield ad, veri[yer + 8:yer + uzunluk]
        yer += uzunluk


def _iz_olc(iz: bytes) -> dict:
    kutu = dict(_kutular(iz))
    ortam = dict(_kutular(kutu.get(b"mdia", b"")))
    if ortam.get(b"hdlr", b"")[8:12] != b"vide":
        return {}
    en, boy = (v >> 16 for v in struct.unpack(">II", kutu[b"tkhd"][-8:])) if b"tkhd" in kutu else (0, 0)
    mdhd = ortam.get(b"mdhd", b"")
    uzun = mdhd[:1] == b"\x01"
    olcek, sure = struct.unpack_from(">IQ", mdhd, 20) if uzun else struct.unpack_from(">II", mdhd, 12)
    ornekler = dict(_kutular(dict(_kutular(ortam.get(b"minf", b""))).get(b"stbl", b"")))
    kare = struct.unpack_from(">I", ornekler[b"stsz"], 8)[0] if b"stsz" in ornekler else 0
    saniye = sure / olcek if olcek else 0
    sonuc = _olculer(kare, kare / saniye if saniye else 0, en, boy)
    sonuc["sure"] = round(saniye, 2) if saniye else sonuc["sure"]
    return sonuc


# ---------------------------------------------------------------------------
# Logs
# ---------------------------------------------------------------------------
def _ondalik(metin: str) -> float | None:
    try:
        return float(metin.replace(",", ".").rstrip("."))
    except ValueError:
        return None


def kapi_oku(metin: str) -> dict:
    """The last gate result in the text: {"sonuc": "GECTI" | "RED" | "CALISMADI" | None, "gurultu", "akis"}."""
    olculu, sonuc = None, None
    for olculu in _KAPI_OLCULU.finditer(metin):
        pass
    for sonuc in _KAPI.finditer(metin):
        pass
    return {
        "sonuc": sonuc.group(1) if sonuc else None,
        "gurultu": _ondalik(olculu.group(3)) if olculu else None,
        "akis": _ondalik(olculu.group(4)) if olculu else None,
    }


def gunluk_oku(dosya: Path) -> dict:
    """Gate result and frame facts from a job's log.txt (UTF-8 or the UTF-16 that PowerShell writes)."""
    try:
        ham = dosya.read_bytes()
    except OSError:
        ham = b""
    utf16 = ham[:2] in (b"\xff\xfe", b"\xfe\xff") or ham[1:2] == b"\0"
    metin = ham.decode("utf-16" if utf16 else "utf-8", errors="replace")
    m = _KARE_SATIRI.search(metin)
    kare, en, boy = (int(g) for g in m.groups()) if m else (None, None, None)
    return {**kapi_oku(metin), "kare": kare, "en": en, "boy": boy}


def olay_kapilari(dosya: Path) -> dict:
    """{"<parent>/<folder>": gate result} for the log lines that name the folder of the sheet they wrote."""
    sonuc = {}
    for satir in metin_oku(dosya).splitlines():
        m = _PAFTA_KLASORU.search(satir)
        if m:
            sonuc["/".join(re.split(r"[\\/]+", m.group(1))[-2:])] = kapi_oku(satir)
    return sonuc


# ---------------------------------------------------------------------------
# Names
# ---------------------------------------------------------------------------
def istem_basi(istem: str, sinir: int = 120) -> str:
    """The beginning of the prompt as a name: one line, cut at a word."""
    satir = " ".join(istem.split())
    if len(satir) <= sinir:
        return satir.rstrip(" ,.;:")
    return satir[:sinir + 1].rsplit(" ", 1)[0].rstrip(" ,.;:")


def png_olc(dosya: Path) -> dict:
    """Width and height from the PNG header."""
    try:
        with dosya.open("rb") as f:
            bas = f.read(24)
    except OSError:
        return {}
    if bas[:8] != b"\x89PNG\r\n\x1a\n" or len(bas) < 24:
        return {}
    en, boy = struct.unpack(">II", bas[16:24])
    return {"en": en, "boy": boy}
