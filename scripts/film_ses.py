#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
film_ses.py: film sahnelerinin ses ölçümü (EBU R128), sınırlı kazanç hesabı ve ses süzgeç zinciri.
Loudness metering, bounded per-scene gain and the audio filter graph used by film_birlestir.py.

Hedef neden -16 LUFS / -1,5 dBTP:
  - Yayın hedefi -23 LUFS (EBU R 128) dizüstü ve telefonda kısık kalır; -14 LUFS ise (YouTube'un kıstığı
    düzey) bu filmlerde tepeleri 2 dB daha ezmek demektir. -16 ikisinin arasında, web için güvenlidir.
  - Stüdyonun iyileştirme adımı da -16 LUFS / -1,5 dBTP kullanır; film iyileştirilince ses düzeyi değişmez.
Kazanç sahne boyunca sabittir (sıkıştırma, otomatik kazanç yok). `loudnorm` bilerek kullanılmaz: tepe ya da
LRA hedefi tutmadığında haber vermeden dinamik kipe geçip pompalar ve çıktıyı 192 kHz'e çıkarır.
"""

import json
import math
import os
import re
import shutil
import subprocess
from pathlib import Path

CF = getattr(subprocess, "CREATE_NO_WINDOW", 0)
ORNEK_HIZI = 48000
KOMUT_SINIRI = 30000

HEDEF_LUFS = -16.0
TEPE_SINIRI = -1.5          # dBTP, bitmiş dosyada
KISMA_SINIRI = 12.0         # dB, gürültülü sahne en çok bu kadar kısılır
YUKSELTME_SINIRI = 15.0     # dB, konuşma/olay sesi olan sahne en çok bu kadar yükselir
ORTAM_SINIRI = 12.0         # dB, yalnız ortam sesi olan (çok sessiz) sahnenin sınırı
ORTAM_UST, ORTAM_ALT = -40.0, -55.0   # LUFS; bu aralıkta sınır 15'ten 12 dB'ye iner
FILM_SINIRI = 3.0           # dB, bütün filme eklenebilecek ortak kazanç
SINIRLAYICI_PAYI = 6.0      # dB, tepe sınırlayıcının en çok bastıracağı miktar; fazlası duyulur
KODLAMA_PAYI = 0.8          # dB, 48 kHz'e dönüş ve AAC'nin tepeye ekleyebileceği pay (ölçülen: en çok 0,7)
AAC_HIZI = "256k"           # ölçüldü: 192k'da FFmpeg'in AAC'si tepeyi 1,2 dB'ye kadar büyütüyor, 256k'da 0,1 dB
ZINCIR_SICRAMA = 6.0        # LU, eşitlemenin kesintisiz geçişte yaratabileceği en büyük ses farkı
YUMUSATMA_SN = 0.010        # her klibin iki ucunda; dalga ortasından kesilince çıkan tıkı önler
SESSIZ_ESIGI = -70.0        # LUFS, R128 mutlak kapısı: altı ölçülmez


def arac(ad: str, ffmpeg: str | None = None) -> str | None:
    """ffmpeg/ffprobe yolu: verilen ffmpeg'in ya da VT_FFMPEG'in yanı, sonra PATH."""
    ana = ffmpeg or os.environ.get("VT_FFMPEG") or ""
    if ana and Path(ana).is_file():
        if ad == "ffmpeg":
            return ana
        kardes = Path(ana).with_name(ad + Path(ana).suffix)
        if kardes.is_file():
            return str(kardes)
    return shutil.which(ad)


def calistir(komut: list[str], sure: float = 300.0, cwd: Path | None = None) -> tuple[int, str, str]:
    """(çıkış kodu, stdout, stderr). Başlatılamaz ya da süresi dolarsa kod -1, stderr'de neden."""
    try:
        r = subprocess.run([str(k) for k in komut], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=sure, creationflags=CF,
                           cwd=str(cwd) if cwd else None)
        return r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired:
        return -1, "", f"zaman aşımı ({sure:.0f} sn)"
    except OSError as e:
        return -1, "", str(e)


def grafikle_calistir(komut: list[str], grafik: str, cikis: list[str], dosya: Path, sure: float) -> tuple[int, str]:
    """`komut -filter_complex grafik cikis`. (kod, stderr) döner.

    Windows'ta komut satırı 32 767 karakterdir; çok sahneli filmde grafik `dosya`dan okutulur. Bunun adı
    FFmpeg 7'de değişti (`-/filter_complex`), eskisi (`-filter_complex_script`) sonra kaldırıldı.
    """
    if sum(len(str(a)) + 3 for a in komut + cikis) + len(grafik) < KOMUT_SINIRI:
        kod, _, hata = calistir([*komut, "-filter_complex", grafik, *cikis], sure)
        return kod, hata
    dosya.write_text(grafik, encoding="utf-8")
    for secenek in ("-/filter_complex", "-filter_complex_script"):
        kod, _, hata = calistir([*komut, secenek, str(dosya), *cikis], sure)
        if kod == 0 or "nrecognized option" not in hata:
            break
    return kod, hata


def hata_ozeti(stderr: str, kod: int, sinir: int = 300) -> str:
    """Kullanıcıya gösterilecek tek satır. FFmpeg nedeni ilk hata satırında yazar, sonrakiler onun sonucudur."""
    satirlar = [re.sub(r"\[([^\]@]+?) @ \w+\]\s*", r"\1: ", s).strip() for s in stderr.splitlines() if s.strip()]
    neden = next((s for s in satirlar if re.search(r"error|invalid|fail|could not|cannot|unable|no such|not found|denied", s, re.I)), None)
    return (neden or (satirlar[-1] if satirlar else f"çıkış kodu {kod}"))[:sinir]


def _sayi(deger, varsayilan: float = 0.0) -> float:
    try:
        s = str(deger)
        if "/" in s:
            pay, payda = s.split("/", 1)
            return float(pay) / float(payda) if float(payda) else varsayilan
        x = float(s)
        return x if math.isfinite(x) else varsayilan
    except (TypeError, ValueError):
        return varsayilan


def klip_bilgisi(yol: Path, fps: float, ffprobe: str | None, ffmpeg: str) -> dict | None:
    """{kare, sesli, video_bas, sure} döner; kare, klibin `fps` hızındaki kare sayısıdır. Okunamazsa None."""
    if not ffprobe:
        return _bilgi_ffmpeg(yol, fps, ffmpeg)
    kod, cikti, _ = calistir([
        ffprobe, "-v", "error", "-count_packets", "-show_entries",
        "stream=codec_type,nb_read_packets,r_frame_rate,avg_frame_rate,start_time,duration,width,height"
        ":stream_disposition=attached_pic:format=start_time,duration", "-of", "json", str(yol)], 120)
    try:
        veri = json.loads(cikti) if kod == 0 else {}
    except ValueError:
        veri = {}
    akislar = veri.get("streams") or []
    video = next((a for a in akislar if a.get("codec_type") == "video"
                  and not (a.get("disposition") or {}).get("attached_pic")), None)
    paket = int(_sayi((video or {}).get("nb_read_packets")))
    if not video or paket < 1:
        return None
    bicim = veri.get("format") or {}
    ort = _sayi(video.get("avg_frame_rate")) or _sayi(video.get("r_frame_rate")) or fps
    sure = _sayi(video.get("duration")) or paket / ort
    sabit = abs(ort - fps) < 0.01 and abs(_sayi(video.get("r_frame_rate"), ort) - ort) < 0.01
    return {
        "kare": paket if sabit else max(1, round(sure * fps)),
        "sesli": any(a.get("codec_type") == "audio" for a in akislar),
        "video_bas": max(0.0, _sayi(video.get("start_time")) - _sayi(bicim.get("start_time"))),
        "sure": sure,
    }


def _bilgi_ffmpeg(yol: Path, fps: float, ffmpeg: str) -> dict | None:
    """ffprobe yoksa aynı bilgi ffmpeg'in kendi çıktısından."""
    kod, _, hata = calistir([ffmpeg, "-hide_banner", "-nostdin", "-i", str(yol), "-map", "0:v:0", "-f", "null", "-"], 600)
    kareler = re.findall(r"frame=\s*(\d+)", hata)
    if kod != 0 or not kareler or int(kareler[-1]) < 1:
        return None
    kaynak = hata.split("Output #0", 1)[0]
    hiz = re.search(r"Video:.*?([\d.]+) fps", kaynak)
    ort = float(hiz.group(1)) if hiz else fps
    paket = int(kareler[-1])
    return {"kare": paket if abs(ort - fps) < 0.01 else max(1, round(paket / ort * fps)),
            "sesli": "Audio:" in kaynak, "video_bas": 0.0, "sure": paket / ort}


# --- Ölçüm -----------------------------------------------------------------------------------------------

def butunlesik(bloklar: list[float]) -> float | None:
    """Anlık (400 ms, %75 örtüşmeli) değerlerden R128 bütünleşik ses düzeyi; hepsi kapının altındaysa None."""
    guc = [10 ** (m / 10) for m in bloklar if m > SESSIZ_ESIGI]
    if not guc:
        return None
    esik = sum(guc) / len(guc) / 10
    gecen = [g for g in guc if g > esik]
    return round(10 * math.log10(sum(gecen) / len(gecen)), 1)


def _orta(degerler: list[float]) -> float | None:
    d = sorted(x for x in degerler if x > SESSIZ_ESIGI)
    return d[len(d) // 2] if d else None


def olc(ffmpeg: str, yol: Path, hazirlik: str = "anull", ornek: int = 0) -> dict | None:
    """Sesi R128 ile ölçer: {lufs, tp, bas, son, bloklar}. Sessizde lufs ve tp None olur; okunamazsa None döner.

    bas/son, ilk ve son saniyenin tipik düzeyidir (ortanca). Bir saniyeden kısa ses 400 ms'lik ölçüm
    penceresini doldurmaz; `ornek` (uzunluğu) verilirse kendini yineleyerek ölçülür.
    """
    zincir = hazirlik
    if 0 < ornek < ORNEK_HIZI:
        zincir += f",aloop=loop=-1:size={ornek},atrim=end_sample={2 * ORNEK_HIZI}"
    kod, _, metin = calistir([ffmpeg, "-hide_banner", "-nostats", "-nostdin", "-v", "info", "-i", str(yol), "-map", "0:a:0",
                              "-af", zincir + ",ebur128=peak=true:framelog=info", "-f", "null", "-"], 600)
    if kod != 0 or "Summary:" not in metin:
        return None
    anlik = [(float(t), _sayi(m, -120.7)) for t, m in
             re.findall(r"\bt:\s*([\d.]+).*?\bM:\s*(-?inf|nan|-?[\d.]+)", metin)]
    anlik = [(t, m) for t, m in anlik if t > 0.39]
    if 0 < ornek < ORNEK_HIZI:
        anlik = anlik[:max(1, round(ornek / ORNEK_HIZI * 10))]
    ozet = metin.rsplit("Summary:", 1)[1]
    tepe = re.search(r"Peak:\s*(-?inf|nan|-?[\d.]+)", ozet)
    tp = _sayi(tepe.group(1), -120.0) if tepe else -120.0
    bitis = anlik[-1][0] if anlik else 0.0
    return {
        "lufs": butunlesik([m for _, m in anlik]),
        "tp": tp if tp > -100 else None,
        "bas": _orta([m for t, m in anlik if t <= 1.05]),
        "son": _orta([m for t, m in anlik if t >= bitis - 0.65]),
        "bloklar": anlik,
    }


# --- Kazanç ----------------------------------------------------------------------------------------------

def yukseltme_siniri(lufs: float) -> float:
    """Sahnenin en çok kaç dB yükseltilebileceği: sessizleştikçe daralır, çünkü geriye yalnız ortam sesi kalır."""
    oran = min(1.0, max(0.0, (ORTAM_UST - lufs) / (ORTAM_UST - ORTAM_ALT)))
    return YUKSELTME_SINIRI - oran * (YUKSELTME_SINIRI - ORTAM_SINIRI)


def kazanc_hesapla(olcumler: list[dict | None], zincir: list[bool]) -> tuple[list[float], list[str], float | None]:
    """(sahne kazançları dB, kullanıcıya gösterilecek notlar, beklenen film düzeyi).

    olcumler[i] None ya da lufs'u None ise sahneye dokunulmaz. zincir[i], sahnenin öncekini kesintisiz
    sürdürdüğünü söyler: orada eşitleme, geçişin iki yanında olmayan bir ses sıçraması yaratamaz.
    """
    kazanc, notlar, tavan = [], [], []
    for o in olcumler:
        lufs, tp = (o or {}).get("lufs"), (o or {}).get("tp")
        tavan.append(99.0 if tp is None else TEPE_SINIRI + SINIRLAYICI_PAYI - tp)
        k, n = 0.0, ""
        if lufs is not None:
            k = max(HEDEF_LUFS - lufs, -KISMA_SINIRI)
            sinir = yukseltme_siniri(lufs)
            if k > sinir + 0.05:
                k = sinir
                n = ("Çok sessiz sahne; gürültü büyümesin diye sınırlı yükseltildi." if lufs <= ORTAM_UST
                     else "Kısık sahne; sınıra kadar yükseltildi.")
            if k > tavan[-1]:
                k, n = tavan[-1], "Ani yüksek sesler bozulmasın diye daha az yükseltildi."
        kazanc.append(k)
        notlar.append(n)

    for _ in range(len(kazanc)):
        degisti = False
        for i in range(1, len(kazanc)):
            a, b = olcumler[i - 1], olcumler[i]
            if not zincir[i] or not a or not b or a.get("son") is None or b.get("bas") is None:
                continue
            once = b["bas"] - a["son"]
            sonra = once + kazanc[i] - kazanc[i - 1]
            fazla = abs(sonra) - max(abs(once) + ZINCIR_SICRAMA / 2, ZINCIR_SICRAMA)
            hangi = i if sonra > 0 else i - 1
            if fazla > 0.05 and kazanc[hangi] > 0:
                kazanc[hangi] = max(0.0, kazanc[hangi] - fazla)
                notlar[hangi] = "Zincirle bağlı sahnede ortam sesi sıçramasın diye daha az yükseltildi."
                degisti = True
        if not degisti:
            break

    # Kısık kalan sahneler ortalamayı düşürür: bütün filme aynı ek kazanç. Tepe payı dolan sahne eki almaz,
    # yoksa tek bir vuruş sesi bütün filmi kısık bırakırdı.
    ek, tahmin, toplam = 0.0, None, list(kazanc)
    for _ in range(12):
        toplam = [k if (o or {}).get("lufs") is None else min(k + ek, max(tavan[i], min(k, 0.0)))
                  for i, (k, o) in enumerate(zip(kazanc, olcumler))]
        tahmin = butunlesik([m + k for k, o in zip(toplam, olcumler) for _, m in (o or {}).get("bloklar", [])])
        if tahmin is None or abs(HEDEF_LUFS - tahmin) < 0.06:
            break
        yeni = min(FILM_SINIRI, max(-FILM_SINIRI, ek + HEDEF_LUFS - tahmin))
        if abs(yeni - ek) < 0.01:
            break
        ek = yeni
    return [round(k, 2) for k in toplam], notlar, tahmin


def film_duzeltmesi(beklenen: float | None, lufs: float | None, tp: float | None) -> float:
    """İkinci geçiş: birleşmiş sesin ölçümü beklenenden saparsa bütün filme uygulanacak küçük sabit kazanç (dB)."""
    if beklenen is None or lufs is None:
        return 0.0
    k = max(-1.0, min(1.0, beklenen - lufs))
    if tp is not None:
        k = min(k, max(0.0, TEPE_SINIRI + SINIRLAYICI_PAYI - tp))
    return round(k, 2)


# --- Süzgeç zinciri --------------------------------------------------------------------------------------

def ornek(kare: int, fps: float) -> int:
    return round(kare * ORNEK_HIZI / fps)


def hazirla(video_bas: float, uzunluk: int) -> str:
    """Klibin sesini görüntünün başına hizalar, 48 kHz stereo yapar, görüntüden uzun kısmı atar."""
    kaydir = f"asetpts=PTS-{video_bas:.6f}/TB," if video_bas > 0.0005 else ""
    return (f"{kaydir}aresample={ORNEK_HIZI}:async=1:first_pts=0,aformat=sample_fmts=fltp:channel_layouts=stereo,"
            f"atrim=end_sample={uzunluk},asetpts=N/SR/TB")


def ses_grafigi(parcalar: list[dict], fps: float) -> str:
    """Film sesinin -filter_complex metni; çıkış etiketi [ses].

    Parça: {giris: dosya no | None (sessizlik), kare, bindirme, erime, video_bas, kazanc}. `bindirme`,
    önceki parçayla çapraz geçişin kare sayısıdır. Erimede görüntüyle aynıdır. İlk karesi atılan zincir
    sahnesinde 1'dir: atılan karenin sesi önceki sahnenin son karesiyle aynı ana denk gelir, ikisi o kare
    boyunca birbirine karışır; film uzamaz, boşluk ve tık olmaz.
    """
    f = []
    y = f"d={YUMUSATMA_SN}:curve=hsin"
    for i, p in enumerate(parcalar):
        n = ornek(p["kare"] + (p["bindirme"] - p["erime"]), fps)
        if p["giris"] is None:
            f.append(f"anullsrc=r={ORNEK_HIZI}:cl=stereo,aformat=sample_fmts=fltp,atrim=end_sample={n}[s{i}]")
            continue
        # Çift areverse: sondaki yumuşatma, sesin görüntüden kısa olduğu klipte de gerçek bitişe denk gelir.
        f.append(f"[{p['giris']}:a:0]{hazirla(p['video_bas'], n)},volume={p['kazanc']:.2f}dB,"
                 f"afade=t=in:{y},areverse,afade=t=in:{y},areverse,"
                 f"apad=whole_len={n},atrim=end_sample={n},asetpts=N/SR/TB[s{i}]")
    # Çapraz geçişsiz ardışık parçalar concat ile, gruplar arası acrossfade ile birleşir.
    gruplar: list[list[int]] = []
    for i, p in enumerate(parcalar):
        if gruplar and not p["bindirme"]:
            gruplar[-1].append(i)
        else:
            gruplar.append([i])
    etiketler = []
    for g, uyeler in enumerate(gruplar):
        if len(uyeler) == 1:
            etiketler.append(f"s{uyeler[0]}")
        else:
            f.append("".join(f"[s{i}]" for i in uyeler) + f"concat=n={len(uyeler)}:v=0:a=1,asetpts=N/SR/TB[g{g}]")
            etiketler.append(f"g{g}")
    son = etiketler[0]
    for g in range(1, len(gruplar)):
        b = ornek(parcalar[gruplar[g][0]]["bindirme"], fps)
        f.append(f"[{son}][{etiketler[g]}]acrossfade=ns={b}:c1=qsin:c2=qsin[x{g}]")
        son = f"x{g}"
    f.append(f"[{son}]anull[ses]")
    return ";".join(f)


def son_kat(kazanc: float, tp: float | None) -> str:
    """Bütün filme sabit kazanç; tepe sınırı aşılacaksa yalnız o tepeleri bastıran gerçek tepe sınırlayıcı."""
    zincir = f"volume={kazanc:.2f}dB"
    tavan = TEPE_SINIRI - KODLAMA_PAYI
    if tp is not None and tp + kazanc > tavan:
        # Örnekler arası tepeyi görmek için 4 kat örnekleme. alimiter sesi `attack` kadar geciktirir; geri alınır.
        gecikme = round(ORNEK_HIZI * 4 * 0.005)
        zincir += (f",aresample={ORNEK_HIZI * 4},apad=pad_len={gecikme},"
                   f"alimiter=limit={10 ** (tavan / 20):.5f}:attack=5:release=50:level=disabled,"
                   f"atrim=start_sample={gecikme},asetpts=PTS-STARTPTS,aresample={ORNEK_HIZI}")
    return zincir
