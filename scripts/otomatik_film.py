#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
otomatik_film.py: VideoTurko Coklu Sahne Otomatik Film Zinciri ve Birlestirme Motoru.
Autonomous multi-scene video chaining and film stitching engine for VideoTurko.

Bu betik; bir senaryo dosyasindaki (JSON veya TXT) sahneleri sirayla uretir:
  1. Sahne 1: Metinden baslar (varsayilan 209 kare, 8.7 sn).
  2. Sahne 2..N: Onceki sahnenin gercek son karesini (Frame N-1) otomatik olarak
     ayiklayip -InitImg referansi yapar ve zincirleme devam eder (varsayilan 192 kare, 8.0 sn).
  3. Tum sahneler bittikten sonra mukerrer devir karelerini eleyerek ve sesleri
     yumusatarak (acrossfade) tek parca bir 'film_birlesik.mp4' cikarir.

Kullanim:
  python scripts/otomatik_film.py --senaryo senaryo.json [--tek-asama] [--cikti film.mp4]
  python scripts/otomatik_film.py --senaryo senaryo.txt [--tek-asama]
  python scripts/otomatik_film.py --ornek > senaryo_ornek.json
  python scripts/otomatik_film.py --kuru --senaryo senaryo.json

Cikis Kodlari:
  0: Basarili (veya kuru test onaylandi)
  1: Genel Hata (dosya eksik, parametre hatasi)
  2: Uretim Hatasi (sd-cli veya uret.ps1 basarisiz)
  3: Arac Eksik (ffmpeg / ffprobe bulunamadi)
  4: Durduruldu (DUR dosyasi algilandi)
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

# Kök dizini belirle
KOK = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = KOK / "scripts"
RUNS_DIR = KOK / "runs"
FILM_JOBS_DIR = RUNS_DIR / "film_jobs"

# zincir.py modülünü yükle
sys.path.insert(0, str(SCRIPTS_DIR))
try:
    import zincir
except ImportError:
    zincir = None
import film_cekimler as fc  # noqa: E402
import film_islemleri  # noqa: E402
import film_kosu  # noqa: E402
import sahne_onbellek as so  # noqa: E402
from film_birlestir import baslik_karti_png_olustur, klipleri_birlestir, log_yaz  # noqa: E402,F401
from film_kosu import durum_guncelle  # noqa: E402,F401
from sahne_cekim import sahne_canli_durum_oku, sahne_hata_teshis  # noqa: E402,F401

FPS = 24
VARSAYILAN_ILK_KARE = 209
VARSAYILAN_DEVAM_KARE = 192


def kare_gecerli(n: int) -> bool:
    """17k + 5 kuralina uygunluk denetimi."""
    return n >= 5 and (n - 5) % 17 == 0


def tohum_gecerli(t) -> bool:
    try:
        return -1 <= int(t) <= film_kosu.EN_BUYUK_TOHUM
    except (TypeError, ValueError):
        return False


def rel_kok(p: Path) -> str:
    """Yolu KOK'e gore goreli yapar; farkli surucudeyse guvenle mutlak string dondurur."""
    return film_kosu.rel_kok(p, KOK)


def ornek_senaryo_dict() -> dict:
    return {
        "baslik": "Yildizlarin Yolculugu",
        "aciklama": "3 sahneli ornek otomatik film zinciri senaryosu",
        "tek_asama": True,
        "genislik": 640,
        "yukseklik": 384,
        "tohum": 42,
        "sahneler": [
            {
                "sahne": 1,
                "ad": "Gokyuzune Bakis",
                "istem": "One continuous shot with no cuts, no edits and no transitions, static camera at eye level: [0 to 2.2 s] a cute fluffy mascot creature with large expressive dark eyes sits quietly on a grassy hill, gazing up at a starry night sky. [2.2 to 4.4 s] it points its tiny paw upward as a bright glowing shooting star slowly streaks across the atmosphere. [4.4 to 6.6 s] the creature tilts its head with wonder and curiosity, its soft fur gently rustling in the night breeze. [6.6 to 8.7 s] it stands up on two hind legs, holding a hopeful and determined gaze toward the luminous horizon; soft photorealistic style, sharp focus, volumetric moonlight, 35mm film grain, realistic physics; audio: foreground soft nighttime wind and gentle grass rustle, mid distant cricket chirps, background serene quiet ambient room tone; no narration, no speech, no music",
                "kare": 209
            },
            {
                "sahne": 2,
                "ad": "Tepeden Inis",
                "istem": "One continuous shot with no cuts, no edits and no transitions, slow forward tracking camera: [0 to 2.0 s] the cute fluffy mascot creature begins hopping gently down the slope of the grassy hill under the starry sky. [2.0 to 4.0 s] it pauses beside a cluster of small softly glowing wildflowers, sniffing them with curious twitching whiskers. [4.0 to 6.0 s] a warm golden firefly floats into view, hovering in front of the creature's face as its eyes widen in delight. [6.0 to 8.0 s] it extends its small paw toward the light and smiles warmly while taking another step along the winding trail; soft photorealistic style, sharp focus, volumetric moonlight, realistic physics; audio: foreground soft padding footsteps on damp grass and gentle rustling foliage, mid quiet firefly hum, background soft night breeze; no narration, no speech, no music",
                "kare": 192
            },
            {
                "sahne": 3,
                "ad": "Gizemli Isik",
                "istem": "One continuous shot with no cuts, no edits and no transitions, slow pan right following motion: [0 to 2.0 s] the fluffy mascot creature reaches the edge of a tranquil mirror-like pond that reflects the starry galaxy above. [2.0 to 4.0 s] it kneels gently at the water's edge, creating tiny concentric ripples with its paw that shimmer with blue luminescence. [4.0 to 6.0 s] the entire water surface softly glows with enchanting celestial light as the creature looks back up smiling with awe. [6.0 to 8.0 s] it sits peacefully at the pond bank, bathed in warm ethereal glow, content and at peace; soft photorealistic style, sharp focus, luminous water highlights, 35mm film grain, realistic physics; audio: foreground gentle water ripples and soft splashing, mid quiet nighttime breeze, background deep serene celestial atmosphere; no narration, no speech, no music",
                "kare": 192
            }
        ]
    }


def senaryo_dosyasi_ayristir(dosya_yolu: Path) -> dict:
    """JSON veya TXT senaryo dosyasini yukleyip standart dict formatina cevirir."""
    if not dosya_yolu.is_file():
        raise FileNotFoundError(f"Senaryo dosyasi bulunamadi: {dosya_yolu}")

    icerik = dosya_yolu.read_text(encoding="utf-8-sig").strip()
    if not icerik:
        raise ValueError("Senaryo dosyasi bos")

    # JSON denemesi
    if icerik.startswith("{"):
        try:
            veri = json.loads(icerik)
            if "sahneler" not in veri or not isinstance(veri["sahneler"], list):
                raise ValueError("JSON icinde 'sahneler' listesi bulunamadi")
            return veri
        except json.JSONDecodeError as e:
            raise ValueError(f"JSON formati gecersiz: {e}")

    # TXT formatı ayrıştırma
    # Sahneler '---' veya '===' veya '[SAHNE' ile ayrılır
    ham_bloklar = re.split(r"\n\s*(?:---|===|\[SAHNE\s*\d+\])\s*\n", icerik, flags=re.IGNORECASE)
    sahneler = []
    sahne_no = 1
    for blok in ham_bloklar:
        temiz = blok.strip()
        if not temiz:
            continue
        # Başlık veya yorum satırlarını filtrele
        satirlar = [s for s in temiz.splitlines() if not s.strip().startswith("#")]
        istem_metni = "\n".join(satirlar).strip()
        if not istem_metni:
            continue
        kare = VARSAYILAN_ILK_KARE if sahne_no == 1 else VARSAYILAN_DEVAM_KARE
        sahneler.append({
            "sahne": sahne_no,
            "ad": f"Sahne {sahne_no}",
            "istem": istem_metni,
            "kare": kare
        })
        sahne_no += 1

    if not sahneler:
        raise ValueError("TXT senaryosu icinde gecerli sahne istemi bulunamadi")

    return {
        "baslik": dosya_yolu.stem,
        "aciklama": "Metin dosyasindan otomatik olusturulan senaryo",
        "tek_asama": True,
        "genislik": 640,
        "yukseklik": 384,
        "tohum": 42,
        "sahneler": sahneler
    }


def senaryo_dogrula(senaryo: dict) -> list[str]:
    """Senaryonun kurallara uygunlugunu denetler; kullaniciya gosterilecek cumleleri dondurur."""
    hatalar = []
    sahneler = senaryo.get("sahneler") or []
    if not sahneler:
        hatalar.append("Filmde en az 1 sahne olmalı.")

    genislik = senaryo.get("genislik", 640)
    yukseklik = senaryo.get("yukseklik", 384)
    if genislik % 32 != 0 or yukseklik % 32 != 0 or genislik * yukseklik < 640 * 384:
        hatalar.append("Genişlik ve yükseklik 32'nin katı olmalı, görüntü 640x384'ten küçük olmamalı.")
    if int(senaryo.get("fps", 24)) not in (24, 30, 60):
        hatalar.append("Kare hızı 24, 30 ya da 60 olmalı.")
    if not tohum_gecerli(senaryo.get("tohum", 42)):
        hatalar.append(f"Tohum 0 ile {film_kosu.EN_BUYUK_TOHUM} arasında bir sayı olmalı.")

    for i, s in enumerate(sahneler, start=1):
        if not str(s.get("istem", "")).strip():
            hatalar.append(f"Sahne {i} istemi boş.")
        baglanti = str(s.get("baglanti", "metin" if i == 1 else "zincir")).lower()
        if baglanti not in ("metin", "zincir", "kesme", "erime"):
            hatalar.append(f"Sahne {i} geçişi zincir, kesme ya da erime olmalı.")
        if s.get("tohum") is not None and not tohum_gecerli(s["tohum"]):
            hatalar.append(f"Sahne {i} tohumu 0 ile {film_kosu.EN_BUYUK_TOHUM} arasında bir sayı olmalı.")
        ilk_kareli = bool(fc.kendi_ilk_karesi(s))
        kare = fc.sahne_karesi(s, i)
        if fc.kendi_son_karesi(s):
            neyle, sinir = "Son kare kullanılınca", 192
        elif ilk_kareli:
            neyle, sinir = "İlk kare kullanılınca", 209
        elif i > 1 and baglanti == "zincir":
            neyle, sinir = "Zincirde", 209
        else:
            neyle, sinir = "Tek sahnede", 243
        if kare > sinir:
            hatalar.append(f"Sahne {i} çok uzun ({kare} kare). {neyle} en çok {sinir} kare üretilir.")
        elif not kare_gecerli(kare):
            yakin = max(5, min(sinir, 5 + 17 * round((kare - 5) / 17)))
            hatalar.append(f"Sahne {i} için {kare} kare seçilemez, en yakın uzunluk {yakin} kare.")
    return hatalar


def son_kare_cikar(video_yolu: Path, cikti_png: Path) -> bool:
    """zincir.py son-kare mantigiyla videonun gercek son karesini (Frame N-1) cikarir."""
    if not video_yolu.is_file() or video_yolu.stat().st_size == 0:
        log_yaz(f"Son kare cikarilamadi, video dosyasi yok: {video_yolu}", "HATA")
        return False

    ffmpeg = zincir._arac("ffmpeg") if zincir else shutil.which("ffmpeg")
    ffprobe = zincir._arac("ffprobe") if zincir else shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        log_yaz("FFmpeg veya FFprobe bulunamadi.", "HATA")
        return False

    n_kare = None
    if zincir:
        n_kare = zincir.kare_sayisi(str(video_yolu), ffprobe)

    if n_kare is None or n_kare < 2:
        # Alternatif: ffprobe direkt calistir
        try:
            r = subprocess.run(
                [ffprobe, "-v", "error", "-count_frames", "-select_streams", "v:0",
                 "-show_entries", "stream=nb_read_frames", "-of", "default=nw=1:nk=1", str(video_yolu)],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60
            )
            val = r.stdout.strip().splitlines()
            if val and val[0].isdigit():
                n_kare = int(val[0])
        except Exception:
            n_kare = None

    cikti_png.parent.mkdir(parents=True, exist_ok=True)
    if n_kare and n_kare >= 2:
        hedef_indeks = n_kare - 1
        cmd = [
            ffmpeg, "-v", "error", "-y", "-i", str(video_yolu),
            "-vf", f"select=eq(n\\,{hedef_indeks})",
            "-vsync", "0", "-frames:v", "1", "-update", "1", str(cikti_png)
        ]
    else:
        # Fallback: Son 0.05 saniyelik kare
        cmd = [
            ffmpeg, "-v", "error", "-y", "-sseof", "-0.05", "-i", str(video_yolu),
            "-frames:v", "1", "-update", "1", str(cikti_png)
        ]

    try:
        r = subprocess.run(cmd, capture_output=True, timeout=120)
        return r.returncode == 0 and cikti_png.is_file() and cikti_png.stat().st_size > 0
    except Exception as e:
        log_yaz(f"Son kare cikarilirken hata: {e}", "HATA")
        return False


def tohumlari_belirle(senaryo: dict) -> None:
    """-1 (rastgele) tohumlari secer ve senaryoya yazar; film surdurulunce ayni tohumlarla devam eder."""
    if int(senaryo.get("tohum", 42)) < 0:
        senaryo["tohum"] = film_kosu.rastgele_tohum()
    for sahne in senaryo.get("sahneler") or []:
        if sahne.get("tohum") is not None and int(sahne["tohum"]) < 0:
            sahne["tohum"] = film_kosu.rastgele_tohum()


class _FilmBitti(Exception):
    """Film tamamlanmadan bitti (hata ya da durdurma); durum dosyasi yazilmistir, metin cagirana doner."""


def calistir_senaryo(senaryo: dict, cikti_film: Path | None = None, tek_asama: bool | None = None, kuru: bool = False, film_dir: Path | None = None, onayli_mod: bool | None = None) -> tuple[bool, Path | None, str | None]:
    """Senaryoyu uctan uca yurutur."""
    hatalar = senaryo_dogrula(senaryo)
    if hatalar:
        log_yaz(" ".join(hatalar), "HATA")
        return False, None, " ".join(hatalar)

    baslik = senaryo.get("baslik", "Adsiz Film")
    sahneler = senaryo["sahneler"]
    fps = int(senaryo.get("fps", 24))
    if tek_asama is None:
        tek_asama = bool(senaryo.get("tek_asama", True))
    if onayli_mod is None:
        onayli_mod = bool(senaryo.get("onayli_mod", False))

    toplam_kare = sum(fc.sahne_karesi(s, i) for i, s in enumerate(sahneler, start=1))
    # Zincirde sahnenin ilk karesi oncekinin son karesiyle ayni; filmde bir kez gorunur.
    net_film_suresi = (toplam_kare - sum(fc.zincir_mi(s, i) for i, s in enumerate(sahneler, start=1))) / fps

    mod_str = ("tek asama" if tek_asama else "iki asama") + (", sahne sahne onay" if onayli_mod else "")
    log_yaz(f"Senaryo: '{baslik}', {len(sahneler)} sahne, yaklasik {net_film_suresi:.1f} saniye video ({fps} fps), {mod_str}")

    if kuru:
        _kuru_yaz(senaryo, fps)
        return True, None, "Kuru test basariyla tamamlandi."

    # Film çalışma klasörü oluştur
    if film_dir is None:
        film_dir = FILM_JOBS_DIR / (time.strftime("film_%Y%m%d_%H%M%S_") + os.urandom(3).hex())
    film_dir.mkdir(parents=True, exist_ok=True)
    film_islemleri.kurtar(film_dir, kok=KOK, durumu_duzelt=False)
    fc.onceki_ayarlari_devral(film_dir, senaryo)
    tohumlari_belirle(senaryo)
    senaryo["onayli_mod"] = onayli_mod

    durum = {
        "film_id": film_dir.name,
        "baslik": baslik,
        "toplam_sahne": len(sahneler),
        "aktif_sahne": 0,
        "asama": "baslatiliyor",
        "durum": "calisiyor",
        "onayli_mod": onayli_mod,
        "tohum": int(senaryo.get("tohum", 42)),
        "bekleyen_sahne": None,
        "bekleyen_video": None,
        "bekleyen_video_url": None,
        "tamamlanan_klipler": [],
        "baslama_zamani": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "bitis_zamani": None,
        # Surdurulen filmin daha once birlestirilmis hali, yenisi hazir olana kadar gecerlidir.
        "birlesik_film": rel_kok(fc.film_yolu(film_dir)) if fc.film_yolu(film_dir).is_file() else None,
        "hata": None,
        "hata_turu": None,
        "hata_aciklama": None,
        "hata_cozum": None,
        "uyari": None,
        "toplam_kare": toplam_kare,
        "net_sure_sn": net_film_suresi,
        "yeniden_cekim": None,
        "son_islem": None,
        "adim": 0,
        "segment": 0,
        "blok_adi": "",
        "hiz": "",
        "eta": "",
        "log_tail": []
    }
    kosu = film_kosu.FilmKosusu(
        film_dir, senaryo, durum, kok=KOK, tek_asama=tek_asama,
        son_kare_cikar=son_kare_cikar, klipleri_birlestir=klipleri_birlestir,
    )
    kosu.senaryoyu_yaz()
    kosu.yaz()

    son_sahne = len(sahneler)
    try:
        for i in range(1, len(sahneler) + 1):
            if kosu.dur_mu():
                _durduruldu(kosu, f"sahne_{i}_oncesi_durduruldu")
            onay_gerekli = _sahneyi_hazirla(kosu, i) and onayli_mod
            kosu.durum["tamamlanan_klipler"].append(rel_kok(fc.sahne_klasoru(film_dir, i) / "video.avi"))
            kosu.yaz()
            if onay_gerekli and _onay_bekle(kosu, i) == "birlestir":
                son_sahne = i
                break
        return True, _filmi_tamamla(kosu, cikti_film, son_sahne), None
    except _FilmBitti as e:
        return False, None, str(e)


def _kuru_yaz(senaryo: dict, fps: int) -> None:
    log_yaz("[KURU TEST] Senaryo ve komut parametreleri dogrulandi.", "BASARI")
    sahneler = senaryo["sahneler"]
    for i, s in enumerate(sahneler, start=1):
        bag = fc.baglanti_turu(s, i)
        ext_init = fc.kendi_ilk_karesi(s)
        ext_end = fc.kendi_son_karesi(s)
        k = fc.sahne_karesi(s, i)
        if ext_init:
            ref = f"Ilk kare gorselden (-InitImg: {Path(ext_init).name})"
        elif i == 1:
            ref = "Metinden baslangic"
        elif bag == "zincir":
            ref = f"Zincir (sahne {i-1} son karesi)"
        elif bag == "kesme":
            ref = "Kesme (yeni goruntu)"
        else:
            ref = "Erime (yumusak gecis)"
        if ext_end:
            ref += f" + (-EndImg: {Path(ext_end).name})"
        log_yaz(f"  Sahne {i}/{len(sahneler)} [{bag.upper()}]: {k} kare ({k/fps:.1f} sn) | {ref} | Istem: {str(s.get('istem'))[:60]}")


def _durduruldu(kosu: "film_kosu.FilmKosusu", asama: str) -> None:
    log_yaz("Durdurma istegi (DUR dosyasi) uzerine film durduruldu.", "UYARI")
    kosu.yaz(durum="durduruldu", asama=asama, bekleyen_sahne=None, bekleyen_video=None, bekleyen_video_url=None)
    raise _FilmBitti("Film durduruldu.")


def _sahneyi_hazirla(kosu: "film_kosu.FilmKosusu", i: int) -> bool:
    """Sahnenin filmdeki cekimini hazirlar: bu filmde hazirsa kullanir, baska bir cekimden kopyalar ya da uretir.

    True: cekim bu kosuda geldi (onayli modda kullaniciya sorulur). False: daha once bu filmde bitmisti.
    """
    film_dir = kosu.film_dir
    sahne = kosu.sahneler[i - 1]
    klasor = fc.sahne_klasoru(film_dir, i)
    kosu.yaz(aktif_sahne=i, asama=f"sahne_{i}_hazirlaniyor")
    ilk, son = kosu.ilk_kare(i), kosu.son_kare(i)
    girdi = kosu.girdi(i, str(sahne.get("istem", "")), fc.sahne_tohumu(kosu.senaryo, sahne), ilk, son)

    if kosu.hazir_mi(i, girdi):
        devir_gerekli = i < len(kosu.sahneler) and fc.zincir_mi(kosu.sahneler[i], i + 1)
        if kosu.devir_karesi(i) or not devir_gerekli:
            log_yaz(f"Sahne {i} bu filmde zaten hazir.", "BASARI")
            # Kullanici bu cekimi gorup onaylamadan Studio kapandiysa yeniden sorulur.
            return (so.kunye_oku(klasor) or {}).get("onay") == "bekliyor"
        log_yaz(f"Sahne {i} videosunun son karesi okunamadi; sahne yeniden cekilecek.", "UYARI")

    etkin = fc.etkin_kunye(film_dir, i, kosu.senaryo)
    no, hedef = kosu.sakli_cekim(i, girdi) or (0, None)
    if hedef is None:
        # Klasorde baska girdiyle cekilmis bir video varsa yenisi onun yanina cekilir, bitince yer degistirilir.
        no, hedef = fc.yeni_cekim_klasoru(film_dir, i, kosu.senaryo) if etkin else (fc.bos_cekim_no(film_dir, i), klasor)
        if kosu.onbellekten_al(i, girdi, hedef, no):
            log_yaz(f"Sahne {i} daha once ayni girdiyle cekilmis; yeniden uretilmeden kullaniliyor.", "BASARI")
            kosu.yaz(uyari=None)
        else:
            log_yaz(f"--- Sahne {i}/{len(kosu.sahneler)} [{fc.baglanti_turu(sahne, i).upper()}] cekiliyor ({girdi['kare']} kare, {girdi['kare'] / kosu.fps:.1f} sn) ---", "ADIM")
            log_yaz("Once istem hazirlanir (RTX 3070 Ti'de ortalama 77 sn), sonra 6 ornekleme adimi baslar.", "BILGI")
            sonuc, _kunye = kosu.cek(i, girdi, ilk, son, hedef, no)
            _sonucu_isle(kosu, i, sonuc)
    if hedef != klasor:
        fc.cekimi_etkinlestir(film_dir, i, no, kosu.senaryo)
    if kosu.durum["onayli_mod"]:
        so.kunyeye_ekle(klasor, onay="bekliyor")
    return True


def _sonucu_isle(kosu: "film_kosu.FilmKosusu", i: int, sonuc) -> None:
    """Ilk cekimin sonucu: durdurma ve hata filmi bitirir, kapi uyarisi yalniz yazilir."""
    if sonuc.durum == "durduruldu":
        _durduruldu(kosu, f"sahne_{i}_durduruldu")
    if sonuc.durum == "hata":
        hata = f"Sahne {i} çekilemedi. {sonuc.teshis['aciklama']}"
        log_yaz(hata, "HATA")
        kosu.yaz(durum="hata", hata=hata, hata_turu=sonuc.teshis["tur"],
                 hata_aciklama=sonuc.teshis["aciklama"], hata_cozum=sonuc.teshis["cozum"])
        raise _FilmBitti(hata)
    # Kapidan kalan video da uretilmistir: onayli modda karar kullanicinin, onaysiz modda uyariyla devam edilir.
    kosu.yaz(uyari=sonuc.teshis["aciklama"] if sonuc.teshis else None)
    log_yaz(kosu.durum["uyari"] or f"Sahne {i} cekildi.", "UYARI" if sonuc.teshis else "BASARI")


def _sinyal_al(yol: Path) -> str | None:
    """Sinyal dosyasini okuyup kaldirir; yoksa None. Kaldirilamayan sinyal verilmemis sayilir: iki kez islenmesin."""
    for bekle in (0.0, 0.1, 0.3, 0.6):
        time.sleep(bekle)
        try:
            icerik = yol.read_text(encoding="utf-8")
            yol.unlink()
            return icerik.strip()
        except FileNotFoundError:
            return None
        except OSError:  # Windows: yeni yazilan dosya o anda taraniyor
            continue
    return None


def _onay_bekle(kosu: "film_kosu.FilmKosusu", i: int) -> str:
    """Kullanicinin kararini bekler. "onay" ya da "birlestir" doner; yeniden cekimler burada yapilir."""
    film_dir = kosu.film_dir
    klasor = fc.sahne_klasoru(film_dir, i)
    while True:
        video = klasor / "video.avi"
        rel_avi = rel_kok(video)
        # Onceki sahne icin iki kez basilan "Onayla" bu sahneyi gorulmeden onaylamasin.
        for ad in ("birlestir.signal", "retry.signal", "onay.signal", "guncel_istem.txt", "guncel_tohum.txt"):
            _sinyal_al(film_dir / ad)
        kosu.yaz(
            durum="onay_bekliyor", asama=f"sahne_{i}_onay_bekliyor", bekleyen_sahne=i, bekleyen_video=rel_avi,
            # Yeni cekim ayni yola gelir; ek olmasa oynatici eski videoyu gostermeye devam eder.
            bekleyen_video_url=f"/media/{rel_avi.replace(os.sep, '/')}?v={video.stat().st_mtime_ns}",
        )
        log_yaz(f"Sahne {i}/{len(kosu.sahneler)} hazir, onay bekleniyor (onay.signal / retry.signal / birlestir.signal).", "BILGI")
        while True:
            time.sleep(0.8)
            if kosu.dur_mu():
                _durduruldu(kosu, f"sahne_{i}_onayinda_durduruldu")
            if _sinyal_al(film_dir / "birlestir.signal") is not None:
                karar = "birlestir"
                break
            if _sinyal_al(film_dir / "retry.signal") is not None:
                karar = "yeniden"
                break
            if _sinyal_al(film_dir / "onay.signal") is not None:
                karar = "onay"
                break
        kosu.yaz(durum="calisiyor", bekleyen_sahne=None, bekleyen_video=None, bekleyen_video_url=None, uyari=None)
        if karar != "yeniden":
            log_yaz(f"Sahne {i} onaylandi." if karar == "onay" else f"Film {i} sahneyle bitiriliyor.", "BASARI")
            so.kunyeye_ekle(klasor, onay="onaylandi")
            return karar
        _onayda_yeniden_cek(kosu, i)


def _onayda_yeniden_cek(kosu: "film_kosu.FilmKosusu", i: int) -> None:
    """Begenilmeyen sahneyi yeni bir cekim olarak ceker. Onceki cekim saklanir; yenisi cikmazsa filmde kalir."""
    sahne = kosu.sahneler[i - 1]
    eski_istem, eski_tohum = str(sahne.get("istem", "")), fc.sahne_tohumu(kosu.senaryo, sahne)
    istem = _sinyal_al(kosu.film_dir / "guncel_istem.txt") or eski_istem
    try:
        tohum = int(_sinyal_al(kosu.film_dir / "guncel_tohum.txt") or "")
    except ValueError:
        tohum = eski_tohum if istem != eski_istem else -1
    if tohum < 0 or (tohum == eski_tohum and istem == eski_istem):
        tohum = film_kosu.rastgele_tohum(haric=eski_tohum)  # ayni istem ve tohum ayni videoyu verir

    no, hedef = fc.yeni_cekim_klasoru(kosu.film_dir, i, kosu.senaryo)
    log_yaz(f"Sahne {i} yeniden cekiliyor (cekim {no}, tohum {tohum}).", "ADIM")
    kosu.yaz(asama=f"sahne_{i}_tekrar_hazirlaniyor")
    ilk, son = kosu.ilk_kare(i), kosu.son_kare(i)
    girdi = kosu.girdi(i, istem, tohum, ilk, son)
    if not kosu.onbellekten_al(i, girdi, hedef, no):
        sonuc, _kunye = kosu.cek(i, girdi, ilk, son, hedef, no)
        if sonuc.durum == "durduruldu":
            _durduruldu(kosu, f"sahne_{i}_durduruldu")
        if sonuc.durum == "hata":
            log_yaz(sonuc.teshis["aciklama"], "HATA")
            kosu.yaz(uyari=f"Yeni çekim yapılamadı. {sonuc.teshis['aciklama']} Önceki çekim duruyor.")
            return
        kosu.yaz(uyari=sonuc.teshis["aciklama"] if sonuc.teshis else None)
    fc.cekimi_etkinlestir(kosu.film_dir, i, no, kosu.senaryo)
    so.kunyeye_ekle(fc.sahne_klasoru(kosu.film_dir, i), onay="bekliyor")
    if istem != eski_istem:
        sahne.setdefault("ozgun_istem", eski_istem)
    sahne.update({"istem": istem, "tohum": tohum})
    kosu.senaryoyu_yaz()


def _filmi_tamamla(kosu: "film_kosu.FilmKosusu", cikti_film: Path | None, son_sahne: int) -> Path:
    """Sahneleri birlestirir. Film klasorundeki onceki film surum olarak saklanir."""
    log_yaz(f"{son_sahne} sahne birlestiriliyor.", "ADIM")
    kosu.yaz(asama="birlestiriliyor")
    if cikti_film is None:
        hedef = fc.surum_yolu(kosu.film_dir)
    else:
        hedef = Path(cikti_film)
        hedef.parent.mkdir(parents=True, exist_ok=True)
    bilgi = kosu.birlestir(hedef, son_sahne=son_sahne)
    if bilgi is None:
        hata = f"Sahneler çekildi ama birleştirilemedi. {kosu.birlestirme_hatasi}"
        log_yaz(hata, "HATA")
        kosu.yaz(durum="kismen_tamamlandi", hata=hata, hata_turu="BIRLESTIRME", hata_aciklama=hata,
                 hata_cozum=kosu.birlestirme_cozumu)
        raise _FilmBitti(hata)
    film = hedef
    if cikti_film is None:
        film = fc.surum_etkinlestir(kosu.film_dir, hedef, {
            "neden": "film", "sahne": None, "sure_sn": bilgi["net_sure_sn"], "rapor": bilgi["rapor"],
            "cekimler": {str(n): (fc.etkin_kunye(kosu.film_dir, n, kosu.senaryo) or {}).get("no") for n in bilgi["sahneler"]},
        })
    kosu.yaz(
        durum="tamamlandi", asama="tamamlandi", birlesik_film=rel_kok(film), net_sure_sn=bilgi["net_sure_sn"],
        rapor=bilgi["rapor"], bitis_zamani=time.strftime("%Y-%m-%dT%H:%M:%S"),
    )
    log_yaz(f"Film hazir: {film.resolve()} ({bilgi['net_sure_sn']:.1f} sn, {film.stat().st_size / 1024 / 1024:.1f} MB)", "BASARI")
    return film


def main():
    p = argparse.ArgumentParser(description="VideoTurko Coklu Sahne Otomatik Film Zinciri ve Birlestirme Motoru")
    p.add_argument("--senaryo", "-s", type=str, help="Senaryo dosyasi yolu (.json veya .txt)")
    p.add_argument("--cikti", "-o", type=str, default=None, help="Birlestirilmis cikti video dosyasi (.mp4)")
    p.add_argument("--tek-asama", action="store_true", help="Stok Turbo modu: 8GB+ kartlarda tek geciste uretim (RTX 3070 Ti / 3080 / 4070)")
    p.add_argument("--onayli", action="store_true", help="Adim adim onayli mod: Her sahneden sonra kullanici onayini bekler")
    p.add_argument("--kuru", action="store_true", help="Kuru calistirma: GPU yuklemeden senaryoyu ve komutlari dogrular")
    p.add_argument("--ornek", action="store_true", help="Ornek senaryo JSON'i yazdirir")
    args = p.parse_args()

    if args.ornek:
        print(json.dumps(ornek_senaryo_dict(), ensure_ascii=False, indent=2))
        return 0

    if not args.senaryo:
        p.print_help()
        print("\nOrnek kullanim: python scripts/otomatik_film.py --senaryo senaryo.json --tek-asama")
        return 1

    senaryo_yolu = Path(args.senaryo)
    try:
        senaryo = senaryo_dosyasi_ayristir(senaryo_yolu)
    except Exception as e:
        log_yaz(f"Senaryo okunamadi: {e}", "HATA")
        return 1

    cikti = Path(args.cikti) if args.cikti else None
    basarili, final_yol, hata = calistir_senaryo(
        senaryo,
        cikti_film=cikti,
        tek_asama=args.tek_asama if args.tek_asama else None,
        kuru=args.kuru,
        onayli_mod=args.onayli if args.onayli else None
    )

    return 0 if basarili else 2


if __name__ == "__main__":
    sys.exit(main())
