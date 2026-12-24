"""Film testlerinin sahte motoru: uret.ps1, FFmpeg ve ekran karti olmadan sahne "ceker".

Gercek motor gibi davranir: ayni istem + tohum + kare + ilk/son kare bayt bayt ayni videoyu verir.
"""

import hashlib
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import otomatik_film  # noqa: E402

GECTI = "KAPI GECTI: kare=192 gurultu=0.80 (<=1,5) orta_akis=2.10\n"
RED = "KAPI RED: kare=192 gurultu=1.72 (<=1,5) orta_akis=1.47\n[VT-E-KAPI-RED] klip kabul edilmez\n"
VRAM = "[VT-E-VRAM] VRAM yetmedi olabilir\n"
# Bellek cozme sirasinda yetmezse motor videoyu yine yazar, ama bozuktur; uret.ps1 hata verir, dosyayi silmez.
KAROLU = "[VT-E-TILING] logda karolu VAE geri-dususu ya da bellek hatasi: cikti GECERSIZ\n"


def sahte_avi(*girdiler) -> bytes:
    return b"RIFF" + hashlib.sha256(repr(girdiler).encode()).digest() * 5000


class SahteMotor:
    """subprocess.Popen yerine gecer. sonuclar: siradaki cekimlerin sonucu ("tamam" | "red" | "vram" | "karolu" | "cokme")."""

    def __init__(self, sonuclar=(), cekerken=None):
        self.sonuclar = list(sonuclar)
        self.cekerken = cekerken  # her cekimde cagrilir: cekerken(sira, parametreler)
        self.cekimler = []        # her cagri: {"Istem", "Seed", "Cikti", ...}
        self.returncode = 0

    def __call__(self, komut, stdout=None, **_):
        if "-File" not in komut:  # taskkill gibi
            return self
        d = komut[komut.index("-File") + 2:]
        p = {}
        while d:
            ad = d.pop(0).lstrip("-")
            p[ad] = d.pop(0) if d and not str(d[0]).startswith("-") else True
        self.cekimler.append(p)
        sonuc = self.sonuclar.pop(0) if self.sonuclar else "tamam"
        if self.cekerken:
            self.cekerken(len(self.cekimler), p)
        self.returncode = {"tamam": 0, "red": 5}.get(sonuc, 1)
        gunluk = {"tamam": GECTI, "red": RED, "vram": VRAM, "karolu": KAROLU}.get(sonuc, "beklenmeyen hata\n")
        if stdout is not None:
            stdout.write(gunluk)
        if self.returncode in (0, 5):
            kareler = [Path(p[a]).read_bytes() if a in p else b"" for a in ("InitImg", "EndImg")]
            istem = Path(p["Istem"]).read_text(encoding="utf-8")
            Path(p["Cikti"]).write_bytes(sahte_avi(istem, p["Seed"], p["Kare"], p["W"], p["H"], *kareler))
        elif sonuc == "karolu":
            Path(p["Cikti"]).write_bytes(sahte_avi("bozuk", len(self.cekimler)))
        return self

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        return self.returncode


def sahte_son_kare(video: Path, png: Path) -> bool:
    if not Path(video).is_file():
        return False
    Path(png).write_bytes(b"\x89PNG" + hashlib.sha256(Path(video).read_bytes()).digest())
    return True


def sahte_birlestir(klipler, cikti, trim_mask=None, rapor=None, ses_esitle=True, **_) -> bool:
    govde = "".join(hashlib.sha256(Path(k).read_bytes()).hexdigest() for k in klipler)
    Path(cikti).write_text(f"FILM ses_esitle={ses_esitle} kirp={trim_mask} {govde}", encoding="utf-8")
    if rapor is not None:
        rapor.update({"sure_sn": 8.0 * len(klipler), "film_lufs": -16.0})
    return True


def motorla(kok: Path, motor: SahteMotor, birlestir=sahte_birlestir):
    """otomatik_film'i kok klasorunde ve sahte motorla calistiran yama listesi (with icinde ya da start/stop)."""
    return [
        patch.object(otomatik_film, "KOK", kok),
        patch.object(otomatik_film, "FILM_JOBS_DIR", kok / "runs" / "film_jobs"),
        patch.object(otomatik_film, "son_kare_cikar", sahte_son_kare),
        patch.object(otomatik_film, "klipleri_birlestir", birlestir),
        patch("subprocess.Popen", motor),
    ]


def ornek_senaryo(adet: int = 4, **ek) -> dict:
    """adet sahneli zincir: 1. metinden baslar, digerleri oncekinin son karesinden."""
    return {
        "baslik": "Deniz feneri",
        "sahneler": [
            {"sahne": n, "ad": f"Sahne {n}", "istem": f"Fener, bolum {n}", "kare": 209 if n == 1 else 192,
             "baglanti": "metin" if n == 1 else "zincir"}
            for n in range(1, adet + 1)
        ],
        **ek,
    }
