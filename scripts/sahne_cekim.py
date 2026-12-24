#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sahne_cekim.py: tek sahnenin uret.ps1 ile cekilmesi, canli ilerleme ve hata teshisi.
Renders one scene through uret.ps1, reads its live progress and explains failures.

otomatik_film.py ve film_kosu.py bu modulu kullanir. Yalniz standart kutuphane.
"""

import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from film_birlestir import log_yaz
from film_cekimler import yerine_koy

CF = getattr(subprocess, "CREATE_NO_WINDOW", 0)
DURDURULDU = -999


@dataclass
class CekimSonucu:
    """durum: tamam | hata | durduruldu. Kapidan kalan (RED) cekim de "tamam"dir; karar cagiranin."""
    durum: str
    kapi: dict = field(default_factory=dict)
    asama: int | None = None
    sure_sn: float = 0.0
    teshis: dict | None = None


def _oku(yol: Path) -> str:
    try:
        return yol.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def sahne_canli_durum_oku(sahne_dir: Path) -> dict:
    """Sahne loglarindan anlik adim, blok, eta ve son log satirlarini ayiklar."""
    info = {
        "adim": 0,
        "segment": 0,
        "blok_adi": "",
        "hiz": "",
        "eta": "",
        "log_tail": []
    }
    ham_out = sahne_dir / "ham_out_video_a1.txt"
    log_txt = sahne_dir / "log.txt"
    target = ham_out if ham_out.is_file() else (log_txt if log_txt.is_file() else None)
    if not target:
        return info

    lines = _oku(target).splitlines()
    info["log_tail"] = lines[-20:]

    for line in reversed(lines):
        if info["adim"] == 0:
            m_bar = re.search(r"(\d+)/6\s*-\s*([\d.]+)s/it(?:\s*-\s*ETA\s*([\d:]+))?", line)
            if m_bar:
                info["adim"] = int(m_bar.group(1))
                info["hiz"] = f"{m_bar.group(2)}s/adım"
                if m_bar.group(3):
                    info["eta"] = m_bar.group(3)

        if info["segment"] == 0:
            m_seg = re.search(r"executing segment (\d+)/51:\s*([\w.]+)", line)
            if m_seg:
                info["segment"] = int(m_seg.group(1))
                info["blok_adi"] = m_seg.group(2)

        if info["adim"] > 0 and info["segment"] > 0:
            break

    # Ornekleme baslamadan onceki hazirlik. Metin kodlama RTX 3070 Ti'de ortalama 77 sn surer.
    if info["adim"] == 0:
        tail_txt = " ".join(lines[-35:])
        if "minimax_h3" in tail_txt or "get_learned_condition completed" in tail_txt:
            info["blok_adi"] = info["blok_adi"] or "Görüntü üretiliyor"
            info["hiz"] = "Birkaç saniye sürer"
        elif "qwen3vl" in tail_txt or "conditioner" in tail_txt or "get_learned_condition" in tail_txt or "bpe_tokenizer" in tail_txt:
            info["blok_adi"] = info["blok_adi"] or "İstem işleniyor"
            info["hiz"] = "1-2 dk sürer"
        elif "I2VA" in tail_txt or "preprocess init" in tail_txt or "VAE encode" in tail_txt:
            info["blok_adi"] = info["blok_adi"] or "Modeller yükleniyor"
            info["hiz"] = "Birkaç saniye sürer"
    return info


_KAPI_CALISMADI = ("KAPI_CALISMADI", "Görüntü denetimi çalışmadı: Python, OpenCV ya da NumPy eksik.",
                   "Kurulmadan video üretilmez. Komut: py -3 -m pip install opencv-python numpy")
_YAZARKEN_BELLEK = ("TILING_HATASI", "Video yazılırken ekran kartı belleği yetmedi, bozuk çıktı kullanılmadı.",
                    "Diğer programları kapatın ya da sahneyi kısaltın.")
_MOTOR_KAPANDI = ("GENEL_HATA", "Video motoru beklenmedik biçimde kapandı.", "Yeniden deneyin; yinelenirse günlüğe bakın.")
# Motorun gunlugundeki iz -> (tur, aciklama, cozum). Ilk uyan gecerlidir.
_MOTOR_HATALARI = (
    (r"VT-E-TILING|temporal tiling", *_YAZARKEN_BELLEK),
    (r"VT-E-KILIT", "GPU_MESGUL", "Ekran kartını başka bir üretim kullanıyordu.", "Bitmesini bekleyip yeniden deneyin."),
    (r"VT-E-PY\b|KAPI CALIS(?:MADI|AMAZ)", *_KAPI_CALISMADI),
    (r"VT-E-(?:DOSYA|MOTOR-ESKI)", "DOSYA_EKSIK", "Video motoru ya da model dosyası bulunamadı.",
     "VideoTurko klasöründeki kur.cmd dosyasını çalıştırın."),
    (r"VT-E-TAVAN", "SURE_SINIRI", "Üretim beklenenden çok uzun sürdüğü için durduruldu.",
     "Kartı ve diski yoran programları kapatıp yeniden deneyin."),
    (r"VT-E-(?:KARE|BOYUT)\b", "KART_SINIRI", "Bu kart bu boyutta bu kadar uzun sahne üretemiyor.",
     "Sahneyi kısaltıp yeniden deneyin."),
    # Motor coktugunde de video yoktur; "eksik yazildi" yalniz motor normal bitince dogrudur.
    (r"sd-cli cikis kodu[\s\S]*VT-E-CIKTI", *_MOTOR_KAPANDI),
    (r"VT-E-(?:CIKTI|KARESAYISI|SES|LATENT)\b", "BOZUK_CIKTI", "Video eksik yazıldı, kullanılmadı.", "Yeniden deneyin."),
    (r"", *_MOTOR_KAPANDI),
)


def _bellek_eksigi(metin: str) -> str:
    """Motorun yazdigi "need X MB ... available Y MB" satirindan ", 420 MB eksik"; satir yoksa bos."""
    m = re.search(r"need ([\d.]+) MB device / [\d.]+ MB budget, available ([\d.]+) MB device", metin)
    eksik = float(m.group(1)) - float(m.group(2)) if m else 0
    if eksik < 1:
        return ""
    return f", {eksik:.0f} MB eksik" if eksik < 1000 else f", {eksik / 1024:.1f} GB eksik".replace(".", ",")


def _kapi_nedeni(satir: str) -> tuple[str, str]:
    """KAPI RED satirindan (neden, ne yapmali)."""
    kare = re.search(r"kare=(\d+) \(beklenen (\d+)\)", satir)
    olcum = {a: float(d.replace(",", ".")) for a, d in re.findall(r"(gurultu|orta_akis)=(\d+(?:[.,]\d+)?)", satir)}
    if kare and int(kare.group(1)) < int(kare.group(2)):
        return f"Kare sayısı eksik ({kare.group(1)}/{kare.group(2)}).", "Yeniden çekin."
    gurultu = olcum.get("gurultu", 0)
    if gurultu > 1.5:
        yazi = (f"{gurultu:.1f}" if round(gurultu, 1) > 1.5 else f"{gurultu:.2f}").replace(".", ",")
        return (f"Görüntü fazla gürültülü ({yazi}; sınır 1,5).",
                "Kum, çimen, yaprak gibi dokulu sahnelerde bu olağandır. İzleyip karar verin.")
    if olcum.get("orta_akis", 1) <= 0.05:
        return "Görüntü neredeyse hareketsiz.", "İzleyip karar verin."
    return "", "İzleyip karar verin."


def sahne_hata_teshis(sahne_dir: Path, ret: int | None = None) -> dict:
    """Gunlukten {"tur", "aciklama", "cozum"}. ret: uret.ps1 cikis kodu; 5 ve 6 iken video uretilmistir."""
    birlesik = "\n".join(_oku(sahne_dir / ad) for ad in ("log.txt", "ham_err_video_a1.txt", "ham_out_video_a1.txt"))
    red = (re.findall(r"KAPI RED:[^\n]*", birlesik) or [""])[-1]
    karolu = "karolu VAE" in red  # kapi, bellek yetmedigi icin bozuk yazilan videoyu da RED sayar
    eksik = _bellek_eksigi(birlesik)
    if ret == 5 and not karolu:
        neden, cozum = _kapi_nedeni(red)
        teshis = "KAPI_RED", f"Görüntü denetiminden geçmedi. {neden}".strip(), cozum
    elif ret == 6:
        teshis = _KAPI_CALISMADI
    elif karolu:
        teshis = _YAZARKEN_BELLEK
    elif eksik or re.search(r"VT-E-VRAM\]\s+VRAM|failed during weight preparation|cannot make enough memory", birlesik):
        teshis = ("VRAM_YETSIZLIGI", f"Ekran kartı belleği (VRAM) yetmedi{eksik}.",
                  "Oyunları, tarayıcıdaki videoları ve kartı kullanan diğer programları kapatıp yeniden deneyin. "
                  "Yinelenirse sahneyi bir kademe kısaltın.")
    elif ret == 2:
        teshis = ("DUR_DOSYASI", "Önceki durdurma henüz bitmedi.",
                  "Birkaç saniye sonra yeniden deneyin. Sürerse VideoTurko klasöründeki DUR dosyasını silin.")
    else:
        teshis = next(t for kalip, *t in _MOTOR_HATALARI if re.search(kalip, birlesik))
    return dict(zip(("tur", "aciklama", "cozum"), teshis))


def _kapi_oku(sahne_dir: Path, ret: int) -> dict:
    metin = _oku(sahne_dir / "log.txt")
    m = None
    for m in re.finditer(r"KAPI (?:GECTI|RED):\s*kare=\d+[^\n]*?gurultu=([\d.]+)[^\n]*?orta_akis=([\d.]+)", metin):
        pass
    return {
        "sonuc": {0: "GECTI", 5: "RED", 6: "CALISMADI"}.get(ret, ""),
        "gurultu": float(m.group(1)) if m else None,
        "akis": float(m.group(2)) if m else None,
    }


def _komut(betik: Path, hedef: Path, istem_txt: Path, tohum: int, kare: int, genislik: int, yukseklik: int, fps: int,
           tek_asama: bool, ilk_kare: Path | None, son_kare: Path | None) -> list[str]:
    cmd = [
        "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(betik),
        "-Istem", str(istem_txt),
        "-Kare", str(kare),
        "-W", str(genislik),
        "-H", str(yukseklik),
        "-Fps", str(fps),
        "-Seed", str(tohum),
        "-Cikti", str(hedef / "video.avi"),
    ]
    if ilk_kare:
        cmd.extend(["-InitImg", str(ilk_kare)])
    if son_kare:
        cmd.extend(["-EndImg", str(son_kare)])
    if tek_asama:
        cmd.append("-TekAsama")
    return cmd


def _sureci_durdur(proc, bekle_sn: float) -> None:
    """uret.ps1 kokteki DUR dosyasini 5 saniyede bir yoklar, motoru kapatir ve gpu.kilit'i kaldirir. Once ona
    sure taninir; dogrudan oldurulurse Windows'ta sd-cli arkada calismaya devam eder."""
    try:
        if bekle_sn > 0:
            proc.wait(timeout=bekle_sn)
            return
    except subprocess.TimeoutExpired:
        pass
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, creationflags=CF)
    else:
        proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()


def _surec_kostur(args: list[str], hedef: Path, kok: Path, dur_mu, ilerleme) -> int:
    with open(hedef / "log.txt", "w", encoding="utf-8", errors="replace") as f_log:
        proc = subprocess.Popen(
            ["powershell.exe"] + args,
            stdout=f_log,
            stderr=subprocess.STDOUT,
            cwd=str(kok),
            creationflags=CF,
        )
        try:
            while proc.poll() is None:
                time.sleep(1.2)
                if dur_mu():
                    log_yaz("Durdurma istegi geldi, uretim kapatiliyor.", "UYARI")
                    _sureci_durdur(proc, 8.0 if (kok / "DUR").exists() else 0.0)
                    return DURDURULDU
                ilerleme(sahne_canli_durum_oku(hedef))
        except BaseException:
            _sureci_durdur(proc, 0.0)
            raise
        return proc.returncode


def _kenara_al(video: Path) -> None:
    """Kullanilmayan videonun adini degistirir: video.avi kalsaydi film surdurulunce hazir cekim sanilirdi."""
    try:
        if video.is_file():
            yerine_koy(video, video.with_name("video_bozuk.avi"))
    except OSError as e:
        log_yaz(f"Kullanilmayan video tasinamadi: {e}", "UYARI")


def cek(
    hedef: Path,
    *,
    kok: Path,
    istem: str,
    tohum: int,
    kare: int,
    genislik: int,
    yukseklik: int,
    fps: int,
    tek_asama: bool,
    ilk_kare: Path | None = None,
    son_kare: Path | None = None,
    dur_mu=lambda: False,
    ilerleme=lambda info: None,
    kurtarma=lambda: None,
) -> CekimSonucu:
    """Sahneyi hedef klasorune ceker (video.avi, istem.txt, gunlukler).

    ilerleme(info) canli durumu, kurtarma() ikinci denemenin basladigini bildirir. Tek asamada kart bellegi
    yetmezse sahne bir kez de -TekAsama olmadan denenir.
    """
    hedef.mkdir(parents=True, exist_ok=True)
    istem_txt = hedef / "istem.txt"
    istem_txt.write_text(istem, encoding="utf-8")
    video = hedef / "video.avi"
    basla = time.time()

    def _dene(tek: bool) -> int:
        # Onceki denemenin gunlugu ve yarim videosu yeni sonuc sanilmasin.
        for ad in ("video.avi", "video_bozuk.avi", "ham_out_video_a1.txt", "ham_err_video_a1.txt"):
            (hedef / ad).unlink(missing_ok=True)
        return _surec_kostur(
            _komut(kok / "scripts" / "uret.ps1", hedef, istem_txt, tohum, kare, genislik, yukseklik, fps, tek, ilk_kare, son_kare),
            hedef, kok, dur_mu, ilerleme,
        )

    def _video_var() -> bool:
        return video.is_file() and video.stat().st_size > 0

    ret = _dene(tek_asama)
    if tek_asama and ret != DURDURULDU and (ret != 0 or not _video_var()) \
            and sahne_hata_teshis(hedef, ret)["tur"] in ("VRAM_YETSIZLIGI", "TILING_HATASI"):
        log_yaz("Kart bellegi tek asamada yetmedi; sahne iki asamada yeniden deneniyor.", "UYARI")
        kurtarma()
        time.sleep(2)
        ret = _dene(False)

    sure = time.time() - basla
    # Durdurma isteginden hemen sonra kapanan ya da kapatilan uret.ps1 baska bir kodla da donebilir: bu bir cekim hatasi degil.
    if ret == DURDURULDU or (ret not in (0, 5, 6) and dur_mu()):
        _kenara_al(video)
        return CekimSonucu("durduruldu", sure_sn=sure)
    teshis = sahne_hata_teshis(hedef, ret) if ret or not _video_var() else None
    # 5: kapidan kaldi, 6: kapi calismadi. Ikisinde de video uretilmistir; bellek yetmedigi icin bozuk yazilan kullanilmaz.
    if ret not in (0, 5, 6) or not _video_var() or (teshis and teshis["tur"] == "TILING_HATASI"):
        _kenara_al(video)
        return CekimSonucu("hata", sure_sn=sure, teshis=teshis)
    m_asama = re.search(r"uret:\s*\d+ kare,[^\n]*?,\s*(\d) asama", _oku(hedef / "log.txt"))
    return CekimSonucu(
        "tamam",
        kapi=_kapi_oku(hedef, ret),
        asama=int(m_asama.group(1)) if m_asama else None,
        sure_sn=sure,
        teshis=teshis,
    )
