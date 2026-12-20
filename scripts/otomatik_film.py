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

FPS = 24
VARSAYILAN_ILK_KARE = 209
VARSAYILAN_DEVAM_KARE = 192


def log_yaz(mesaj: str, seviye: str = "BILGI"):
    zaman = time.strftime("%H:%M:%S")
    ikon = {
        "BILGI": "ℹ️",
        "BASARI": "✅",
        "UYARI": "⚠️",
        "HATA": "❌",
        "ADIM": "🎬",
    }.get(seviye, "•")
    satir = f"[{zaman}] {ikon} {mesaj}"
    try:
        print(satir, flush=True)
    except UnicodeEncodeError:
        enc = getattr(sys.stdout, "encoding", None) or "utf-8"
        print(satir.encode(enc, errors="replace").decode(enc, errors="replace"), flush=True)


def kare_gecerli(n: int) -> bool:
    """17k + 5 kuralina uygunluk denetimi."""
    return n >= 5 and (n - 5) % 17 == 0


def rel_kok(p: Path) -> str:
    """Yolu KOK'e gore goreli yapar; farkli surucudeyse guvenle mutlak string dondurur."""
    try:
        return str(p.relative_to(KOK))
    except (ValueError, Exception):
        return str(p)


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
    """Senaryonun kurallara uygunlugunu denetler; hatalari dondurur."""
    hatalar = []
    sahneler = senaryo.get("sahneler", [])
    if not sahneler or len(sahneler) < 1:
        hatalar.append("Senaryoda en az 1 sahne bulunmalidir.")

    genislik = senaryo.get("genislik", 640)
    yukseklik = senaryo.get("yukseklik", 384)
    if genislik % 32 != 0 or yukseklik % 32 != 0:
        hatalar.append(f"Cozunurluk 32'nin kati olmalidir ({genislik}x{yukseklik} gecersiz).")
    if (genislik * yukseklik) < (640 * 384):
        hatalar.append("Cozunurluk alani 640x384'ten kucuk olamaz.")

    fps = int(senaryo.get("fps", 24))
    if fps not in (24, 30, 60):
        hatalar.append(f"Kare hizi (FPS) 24, 30 veya 60 olmalidir ({fps} gecersiz).")

    for i, s in enumerate(sahneler, start=1):
        istem = str(s.get("istem", "")).strip()
        if not istem:
            hatalar.append(f"Sahne {i}: Istem metni bos olamaz.")
        baglanti = str(s.get("baglanti", "metin" if i == 1 else "zincir")).lower()
        if baglanti not in ("metin", "zincir", "kesme", "erime"):
            hatalar.append(f"Sahne {i}: Gecersiz baglanti turu '{baglanti}'. ('zincir', 'kesme', 'erime' olmalidir).")
        ext_init = s.get("ilk_kare") or s.get("init_img")
        ext_end = s.get("son_kare") or s.get("end_img")
        has_init = bool(ext_init) or (i > 1 and baglanti == "zincir")
        has_end = bool(ext_end)
        default_k = VARSAYILAN_DEVAM_KARE if has_init else (VARSAYILAN_ILK_KARE if (i == 1 or baglanti in ("kesme", "erime")) else VARSAYILAN_DEVAM_KARE)
        kare = int(s.get("kare", default_k))
        if not kare_gecerli(kare):
            hatalar.append(f"Sahne {i}: Kare sayisi {kare} 17k+5 kuralina uymuyor (56, 73, ... 243).")
        if has_end and kare > 192:
            hatalar.append(f"Sahne {i}: Son kare (-EndImg) ile kare sayisi en fazla 192 olabilir (verilen: {kare}).")
        elif ext_init and kare > 192:
            hatalar.append(f"Sahne {i}: Ilk kare (-InitImg) ile kare sayisi en fazla 192 olabilir (verilen: {kare}).")
        elif baglanti == "zincir" and kare > 192:
            hatalar.append(f"Sahne {i}: Zincirleme devam karesi (-InitImg) en fazla 192 olabilir (verilen: {kare}).")
        elif kare > 243:
            hatalar.append(f"Sahne {i}: Kare sayisi en fazla 243 olabilir (verilen: {kare}).")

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
                capture_output=True, text=True, timeout=60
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
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        return r.returncode == 0 and cikti_png.is_file() and cikti_png.stat().st_size > 0
    except Exception as e:
        log_yaz(f"Son kare cikarilirken hata: {e}", "HATA")
        return False


def baslik_karti_png_olustur(ust_baslik: str, alt_baslik: str, cikti_png: Path, genislik: int = 640, yukseklik: int = 384) -> bool:
    """Mini Dizi bölümleri için siber koyu başlık kartı PNG dosyası çizer."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return False

    try:
        img = Image.new("RGB", (genislik, yukseklik), (10, 13, 20))
        draw = ImageDraw.Draw(img)
        # İnce üst/alt vurgu çizgisi
        pad_x = max(36, genislik // 10)
        mid_y = yukseklik // 2
        draw.line([(pad_x, mid_y - 36), (genislik - pad_x, mid_y - 36)], fill=(0, 242, 254), width=2)
        draw.line([(pad_x, mid_y + 42), (genislik - pad_x, mid_y + 42)], fill=(247, 37, 133), width=2)

        def _load_font(sz: int):
            for fp in (r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"):
                if Path(fp).is_file():
                    try:
                        return ImageFont.truetype(fp, sz)
                    except Exception:
                        pass
            return ImageFont.load_default()

        f_top = _load_font(max(16, yukseklik // 16))
        f_main = _load_font(max(24, yukseklik // 10))
        top_txt = str(ust_baslik or "MİNİ DİZİ").strip()[:48]
        main_txt = str(alt_baslik or "Bölüm").strip()[:56]

        bbox_top = draw.textbbox((0, 0), top_txt, font=f_top)
        tw = bbox_top[2] - bbox_top[0]
        draw.text(((genislik - tw) // 2, mid_y - 24), top_txt, fill=(0, 242, 254), font=f_top)

        bbox_main = draw.textbbox((0, 0), main_txt, font=f_main)
        mw = bbox_main[2] - bbox_main[0]
        draw.text(((genislik - mw) // 2, mid_y + 4), main_txt, fill=(241, 245, 249), font=f_main)

        cikti_png.parent.mkdir(parents=True, exist_ok=True)
        img.save(str(cikti_png), format="PNG")
        return cikti_png.is_file() and cikti_png.stat().st_size > 0
    except Exception:
        return False


def klipleri_birlestir(
    klip_yollari: list[Path],
    cikti_mp4: Path,
    baglanti_turleri: list[str] | None = None,
    fps: int = 24,
    trim_mask: list[bool] | None = None,
    baslik_karti: dict | None = None,
    genislik: int = 640,
    yukseklik: int = 384,
) -> bool:
    """Klipleri secilen baglanti turlerine gore (zincir, kesme, erime) dikişsiz birlestirir."""
    if len(klip_yollari) < 1:
        return False

    ffmpeg = zincir._arac("ffmpeg") if zincir else shutil.which("ffmpeg")
    ffprobe = zincir._arac("ffprobe") if zincir else shutil.which("ffprobe")
    if not ffmpeg:
        log_yaz("FFmpeg bulunamadi; birlestirme yapilamiyor.", "HATA")
        return False

    # Ses akış kontrolü
    sesli = True
    if ffprobe and zincir:
        durum = [zincir.ses_var(str(k), ffprobe) for k in klip_yollari]
        sesli = all(durum) if (None not in durum and any(durum)) else True

    effective_clips = list(klip_yollari)
    N_orig = len(effective_clips)
    if not baglanti_turleri or len(baglanti_turleri) != N_orig:
        baglanti_turleri = ["metin"] + ["zincir"] * (N_orig - 1)
    if trim_mask is None or len(trim_mask) != N_orig:
        effective_trim = [bool(i > 0 and str(baglanti_turleri[i]).lower() == "zincir") for i in range(N_orig)]
    else:
        effective_trim = [bool(x) for x in trim_mask]

    # Opsiyonel Mini Dizi bölüm açılış başlık kartı (1.5s fade-in/out)
    title_png_path = None
    has_title_clip = False
    if isinstance(baslik_karti, dict) and (baslik_karti.get("ust_baslik") or baslik_karti.get("alt_baslik")):
        cand_png = cikti_mp4.parent / "_bolum_baslik_karti.png"
        if baslik_karti_png_olustur(
            str(baslik_karti.get("ust_baslik") or "MİNİ DİZİ"),
            str(baslik_karti.get("alt_baslik") or "Bölüm"),
            cand_png,
            genislik=int(genislik or 640),
            yukseklik=int(yukseklik or 384),
        ):
            title_png_path = cand_png
            has_title_clip = True

    if len(effective_clips) == 1 and not has_title_clip:
        cmd = [ffmpeg, "-v", "error", "-y", "-i", str(effective_clips[0]), "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", str(cikti_mp4)]
        r = subprocess.run(cmd)
        return r.returncode == 0 and cikti_mp4.is_file()

    giris = []
    f = []
    v_labels = []
    a_labels = []
    in_idx = 0

    if has_title_clip and title_png_path is not None:
        giris += ["-loop", "1", "-framerate", str(fps), "-t", "1.5", "-i", str(title_png_path)]
        v_title_idx = in_idx
        in_idx += 1
        f.append(
            f"[{v_title_idx}:v]scale={int(genislik)}:{int(yukseklik)},setsar=1,"
            f"fade=t=in:st=0:d=0.35,fade=t=out:st=1.15:d=0.35,fps={fps},setpts=PTS-STARTPTS[vt]"
        )
        v_labels.append("[vt]")
        if sesli:
            giris += ["-f", "lavfi", "-t", "1.5", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]
            a_title_idx = in_idx
            in_idx += 1
            f.append(f"[{a_title_idx}:a]aresample=48000,asetpts=PTS-STARTPTS[at]")
            a_labels.append("[at]")

    clip_input_indices = []
    for k in effective_clips:
        giris += ["-i", str(k)]
        clip_input_indices.append(in_idx)
        in_idx += 1

    for i, c_idx in enumerate(clip_input_indices):
        v_trim = "trim=start_frame=1," if effective_trim[i] else ""
        v = f"[{c_idx}:v]{v_trim}scale={int(genislik)}:{int(yukseklik)},setsar=1,setpts=PTS-STARTPTS,fps={fps}[v{i}]"
        f.append(v)
        v_labels.append(f"[v{i}]")

    total_segments = len(v_labels)
    f.append("".join(v_labels) + f"concat=n={total_segments}:v=1:a=0[v]")

    if sesli:
        for i, c_idx in enumerate(clip_input_indices):
            a_trim = f"atrim=start={1.0 / fps:.4f}," if effective_trim[i] else ""
            a = f"[{c_idx}:a]{a_trim}aresample=48000,asetpts=PTS-STARTPTS[a{i}]"
            f.append(a)
            a_labels.append(f"[a{i}]")
        f.append("".join(a_labels) + f"concat=n={total_segments}:v=0:a=1[a]")
        cikis = ["-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
                 "-c:a", "aac", "-b:a", "160k", "-ar", "48000"]
    else:
        cikis = ["-map", "[v]", "-an", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p"]

    cmd = [ffmpeg, "-hide_banner", "-v", "error", "-y"] + giris + ["-filter_complex", ";".join(f)] + cikis + [str(cikti_mp4)]
    r = subprocess.run(cmd)
    if title_png_path is not None:
        title_png_path.unlink(missing_ok=True)
    return r.returncode == 0 and cikti_mp4.is_file() and cikti_mp4.stat().st_size > 0


def durum_guncelle(durum_dosyasi: Path, veri: dict):
    """film_durum.json dosyasini guvenle gunceller."""
    try:
        durum_dosyasi.parent.mkdir(parents=True, exist_ok=True)
        durum_dosyasi.write_text(json.dumps(veri, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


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

    try:
        lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
        info["log_tail"] = lines[-20:] if len(lines) > 20 else lines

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

        # Adım 0 Hazırlık Evresi Teşhisi (Qwen3-VL 32B metin kodlama, tensör hazırlığı ve VAE görsel kodlama)
        if info["adim"] == 0:
            tail_txt = " ".join(lines[-35:]) if len(lines) > 35 else " ".join(lines)
            if "I2VA" in tail_txt or "preprocess init" in tail_txt or "VAE encode" in tail_txt:
                if not info["blok_adi"]:
                    info["blok_adi"] = "Önceki Sahne Son Karesi Çözümleniyor (VAE I2VA)"
                info["hiz"] = "Görsel Latent Hazırlığı"
                info["eta"] = "~10 sn"
            elif "qwen3vl" in tail_txt or "conditioner" in tail_txt or "get_learned_condition" in tail_txt or "bpe_tokenizer" in tail_txt:
                if not info["blok_adi"]:
                    info["blok_adi"] = "Qwen3-VL 32B Metin Kodlama & Anlamsal Analiz"
                info["hiz"] = "İstem Çözümleniyor (~15-20 sn)"
                info["eta"] = "Ön Hazırlık"
            elif "minimax_h3" in tail_txt or "diffusion_engine" in tail_txt:
                if not info["blok_adi"]:
                    info["blok_adi"] = "MiniMax H3 Difüzyon Tensörleri Yükleniyor"
                info["hiz"] = "GPU Bellek Tahsisi"
                info["eta"] = "~10 sn"
    except Exception:
        pass

    return info


def sahne_hata_teshis(sahne_dir: Path, ret: int | None = None) -> dict:
    """Log ve hata dosyalarini analiz edip Turkce aciklama ve cozum onerisi uretir."""
    log_f = sahne_dir / "log.txt"
    ham_err_f = sahne_dir / "ham_err_video_a1.txt"
    ham_out_f = sahne_dir / "ham_out_video_a1.txt"

    birlesik = ""
    for f in (log_f, ham_err_f, ham_out_f):
        if f.is_file():
            try:
                birlesik += "\n" + f.read_text(encoding="utf-8", errors="replace")
            except Exception:
                pass

    teshis = {
        "tur": "GENEL_HATA",
        "aciklama": "Sahne üretimi sırasında çıkarım motoru beklenmeyen bir hata verdi.",
        "cozum": "Lütfen log dosyasını inceleyin ve tekrar deneyin."
    }

    m_need = re.search(r"need ([\d.]+) MB device / ([\d.]+) MB budget, available ([\d.]+) MB device", birlesik)
    if m_need or "VT-E-VRAM" in birlesik or "failed during weight preparation" in birlesik or "cannot make enough memory" in birlesik:
        teshis["tur"] = "VRAM_YETSIZLIGI"
        if m_need:
            need = float(m_need.group(1))
            avail = float(m_need.group(3))
            short = max(0.0, need - avail)
            teshis["aciklama"] = f"Ekran Kartı Belleği (VRAM) Yetersiz: Model {need:.1f} MB GPU belleği istedi, ancak arka plandaki açık programlar nedeniyle boşta {avail:.1f} MB kaldı ({short:.1f} MB eksik)."
        else:
            teshis["aciklama"] = "Ekran Kartı Belleği (VRAM) Yetersiz: Model katman ağırlıklarını GPU belleğine yüklerken bellek taşması oluştu."
        teshis["cozum"] = "1. 'Stok Turbo' anahtarını kapatıp Standart mod ile üretin (iki aşamalı mod yalnızca ~3.7 GB VRAM tüketir).\n2. Veya açık olan YouTube/video sekmelerini ve GPU kullanan programları kapatarak tekrar deneyin."
    elif "VT-E-TILING" in birlesik or "temporal tiling" in birlesik:
        teshis["tur"] = "TILING_HATASI"
        teshis["aciklama"] = "Karolu VAE Geri-Düşüşü: Model bellek sınırına takıldığı için karolu geri düşüş yaptı ve çıktı geçersiz sayıldı."
        teshis["cozum"] = "Daha az kare sayısı seçin veya arka plandaki uygulamaları kapatın."
    elif ret == 5 or "VT-E-KAPI-RED" in birlesik or "KAPI RED" in birlesik:
        teshis["tur"] = "KAPI_RED"
        m_noise = re.search(r"gurultu=([\d.,]+)", birlesik)
        noise_str = m_noise.group(1) if m_noise else ""
        if noise_str:
            teshis["aciklama"] = f"Kalite Kapısı Uyarısı (KAPI RED): Sahne piksel gürültüsü tavanı aştı ({noise_str} > 1.50). Video diskte başarıyla üretildi ancak kalite kapısından geçemedi."
        else:
            teshis["aciklama"] = "Kalite Kapısı Uyarısı (KAPI RED): Sahne piksel gürültüsü veya hareket akışı kalite eşiğini aşamadı. Video diskte başarıyla üretildi ancak kalite kapısından geçemedi."
        teshis["cozum"] = "Karar kullanıcınındır: Onaylı modu açarak videoyu onay kokpitinde gözle inceleyip onaylayabilir veya sahneyi yeniden çekebilirsiniz."
    elif ret == 6 or "KAPI CALISMADI" in birlesik:
        teshis["tur"] = "KAPI_CALISMADI"
        teshis["aciklama"] = "Kalite Kapısı Çalıştırılamadı: Python ortamında OpenCV veya NumPy eksik olduğu için kalite kapısı koşulamadı."
        teshis["cozum"] = "Kalite kapısı gereksinimlerini kurun: pip install opencv-python numpy"

    return teshis


def calistir_senaryo(senaryo: dict, cikti_film: Path | None = None, tek_asama: bool | None = None, kuru: bool = False, film_dir: Path | None = None, onayli_mod: bool | None = None) -> tuple[bool, Path | None, str | None]:
    """Senaryoyu uctan uca yurutur."""
    hatalar = senaryo_dogrula(senaryo)
    if hatalar:
        return False, None, "Senaryo dogrulama hatasi:\n" + "\n".join(f"- {h}" for h in hatalar)

    baslik = senaryo.get("baslik", "Adsiz Film")
    sahneler = senaryo["sahneler"]
    toplam_sahne = len(sahneler)
    genislik = senaryo.get("genislik", 640)
    yukseklik = senaryo.get("yukseklik", 384)
    fps = int(senaryo.get("fps", 24))
    if tek_asama is None:
        tek_asama = bool(senaryo.get("tek_asama", True))
    if onayli_mod is None:
        onayli_mod = bool(senaryo.get("onayli_mod", False))

    tohum = int(senaryo.get("tohum", 42))

    toplam_kare = sum(
        int(
            s.get(
                "kare",
                VARSAYILAN_DEVAM_KARE
                if ((s.get("ilk_kare") or s.get("init_img")) or (i > 0 and str(s.get("baglanti", "")).lower() == "zincir"))
                else VARSAYILAN_ILK_KARE,
            )
        )
        for i, s in enumerate(sahneler)
    )
    # Net film karesi: Yalnızca önceki videodan devir kareli zincirleme devam eden sahnelerde 1'er devir karesi atılır
    devir_atilan = sum(
        1
        for i, s in enumerate(sahneler)
        if i > 0 and str(s.get("baglanti", "zincir")).lower() == "zincir" and not (s.get("ilk_kare") or s.get("init_img"))
    )
    net_film_karesi = toplam_kare - devir_atilan
    net_film_suresi = net_film_karesi / fps

    mod_str = "Turbo (Tek Asama)" if tek_asama else "Standart (Iki Asama)"
    if onayli_mod:
        mod_str += " • [Onayli Mod: Adim Adim Denetim]"
    log_yaz(f"🎬 Senaryo: '{baslik}' | Toplam {toplam_sahne} Sahne | ~{net_film_suresi:.1f} saniye video ({fps} FPS) | Mod: {mod_str}")

    if kuru:
        log_yaz("[KURU TEST] Senaryo ve komut parametreleri dogrulandi.", "BASARI")
        for i, s in enumerate(sahneler, start=1):
            bag = str(s.get("baglanti", "metin" if i == 1 else "zincir")).lower()
            ext_init = s.get("ilk_kare") or s.get("init_img")
            ext_end = s.get("son_kare") or s.get("end_img")
            default_k = 192 if (ext_init or (i > 1 and bag == "zincir")) else 209
            k = int(s.get("kare", default_k))
            if ext_init:
                ref = f"Storyboard/Hero Kare (-InitImg: {Path(ext_init).name})"
            elif i == 1:
                ref = "Metinden Baslangic"
            elif bag == "zincir":
                ref = f"Zincirleme Devam (Sahne {i-1} son karesi)"
            elif bag == "kesme":
                ref = "Sinematik Kesme (Bagimsiz Yeni Aci)"
            else:
                ref = "Capraz Erime (Yumusak Gecis)"
            if ext_end:
                ref += f" + (-EndImg: {Path(ext_end).name})"
            log_yaz(f"  Sahne {i}/{toplam_sahne} [{bag.upper()}]: {k} kare ({k/fps:.1f}s) | Referans: {ref} | Istem: {str(s.get('istem'))[:60]}...")
        return True, None, "Kuru test basariyla tamamlandi."

    # Film çalışma klasörü oluştur
    if film_dir is None:
        film_id = time.strftime("film_%Y%m%d_%H%M%S_") + os.urandom(3).hex()
        film_dir = FILM_JOBS_DIR / film_id
    else:
        film_id = film_dir.name

    film_dir.mkdir(parents=True, exist_ok=True)
    durum_dosyasi = film_dir / "film_durum.json"
    senaryo_dosyasi = film_dir / "senaryo.json"
    senaryo["onayli_mod"] = onayli_mod
    senaryo_dosyasi.write_text(json.dumps(senaryo, ensure_ascii=False, indent=2), encoding="utf-8")

    durum = {
        "film_id": film_id,
        "baslik": baslik,
        "toplam_sahne": toplam_sahne,
        "aktif_sahne": 0,
        "asama": "baslatiliyor",
        "durum": "calisiyor",
        "onayli_mod": onayli_mod,
        "bekleyen_sahne": None,
        "bekleyen_video": None,
        "bekleyen_video_url": None,
        "tamamlanan_klipler": [],
        "baslama_zamani": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "bitis_zamani": None,
        "birlesik_film": None,
        "hata": None,
        "hata_turu": None,
        "hata_aciklama": None,
        "hata_cozum": None,
        "toplam_kare": toplam_kare,
        "net_sure_sn": net_film_suresi,
        "adim": 0,
        "segment": 0,
        "blok_adi": "",
        "hiz": "",
        "eta": "",
        "log_tail": []
    }
    durum_guncelle(durum_dosyasi, durum)

    tamamlanan_klipler = []
    son_kare_yolu = None

    sahne_idx = 0
    while sahne_idx < toplam_sahne:
        i = sahne_idx + 1
        sahne = sahneler[sahne_idx]

        # DUR kontrolü
        if (KOK / "DUR").exists() or (film_dir / "DUR").exists():
            log_yaz("Durdurma sinyali algilandi (DUR dosyasi). Islem sonlandiriliyor.", "UYARI")
            durum["durum"] = "durduruldu"
            durum["asama"] = f"sahne_{i}_oncesi_durduruldu"
            durum_guncelle(durum_dosyasi, durum)
            return False, None, "Durdurma dosyasi (DUR) ile iptal edildi."

        durum["aktif_sahne"] = i
        durum["asama"] = f"sahne_{i}_hazirlaniyor"
        durum_guncelle(durum_dosyasi, durum)

        sahne_dir = film_dir / f"sahne_{i}"
        sahne_dir.mkdir(parents=True, exist_ok=True)
        istem_txt = sahne_dir / "istem.txt"
        istem_txt.write_text(str(sahne.get("istem", "")), encoding="utf-8")

        baglanti = str(sahne.get("baglanti", "metin" if i == 1 else "zincir")).lower()
        default_k = VARSAYILAN_ILK_KARE if (i == 1 or baglanti in ("kesme", "erime")) else VARSAYILAN_DEVAM_KARE
        kare = int(sahne.get("kare", default_k))
        cikti_avi = sahne_dir / "video.avi"

        # Resume / Kurtarma Destegi: Eger bu sahne daha once basariyla uretilmisse ve dosya gecerliyse atla
        zaten_hazir = cikti_avi.is_file() and cikti_avi.stat().st_size > 100000
        if zaten_hazir:
            log_yaz(f"Sahne {i} zaten basariyla uretilmis ({cikti_avi.stat().st_size / 1024 / 1024:.1f} MB), devrediliyor.", "BASARI")
            if cikti_avi not in tamamlanan_klipler:
                tamamlanan_klipler.append(cikti_avi)
            rel_klip = rel_kok(cikti_avi)
            if rel_klip not in durum["tamamlanan_klipler"]:
                durum["tamamlanan_klipler"].append(rel_klip)
            durum_guncelle(durum_dosyasi, durum)
            if i <= toplam_sahne:
                son_kare_yolu = sahne_dir / f"devir_kare_{i}.png"
                if not son_kare_yolu.is_file() or son_kare_yolu.stat().st_size == 0:
                    son_kare_cikar(cikti_avi, son_kare_yolu)
        else:
            log_yaz(f"--- [Sahne {i}/{toplam_sahne} - {baglanti.upper()}] Uretimi Baslatiliyor ({kare} kare, {kare/fps:.1f} sn) ---", "ADIM")
            log_yaz("ℹ️ [On Hazirlik] Ilk 15-20 saniye Qwen3-VL 32B metin kodlayici modeli istemi cozumler ve tensor grafigini hazirlar; ardindan GPU ornekleme adimlari baslar.", "BILGI")

            def _komut_olustur(kullan_tek_asama: bool) -> list[str]:
                uret_ps1 = SCRIPTS_DIR / "uret.ps1"
                cmd = [
                    "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(uret_ps1),
                    "-Istem", str(istem_txt),
                    "-Kare", str(kare),
                    "-W", str(genislik),
                    "-H", str(yukseklik),
                    "-Fps", str(fps),
                    "-Seed", str(tohum),
                    "-Cikti", str(cikti_avi),
                ]
                # Harici Storyboard/Hero Kare (-InitImg) önceliklidir; yoksa zincirlemede önceki sahne son karesi kullanılır
                ext_init = sahne.get("ilk_kare") or sahne.get("init_img")
                if ext_init and Path(ext_init).is_file():
                    cmd.extend(["-InitImg", str(Path(ext_init).resolve())])
                elif i > 1 and baglanti == "zincir" and son_kare_yolu and son_kare_yolu.is_file():
                    cmd.extend(["-InitImg", str(son_kare_yolu)])
                ext_end = sahne.get("son_kare") or sahne.get("end_img")
                if ext_end and Path(ext_end).is_file():
                    cmd.extend(["-EndImg", str(Path(ext_end).resolve())])
                if kullan_tek_asama:
                    cmd.append("-TekAsama")
                return cmd

            # İlk çalıştırma (istenen modda)
            mevcut_tek_asama = tek_asama
            ps_args = _komut_olustur(mevcut_tek_asama)

            durum["asama"] = f"sahne_{i}_uretiliyor"
            durum_guncelle(durum_dosyasi, durum)

            log_dosyasi = sahne_dir / "log.txt"

            def _surec_kostur(args_list: list[str]) -> int:
                with open(log_dosyasi, "w", encoding="utf-8", errors="replace") as f_log:
                    proc = subprocess.Popen(
                        ["powershell.exe"] + args_list,
                        stdout=f_log,
                        stderr=subprocess.STDOUT,
                        cwd=str(KOK)
                    )
                    while proc.poll() is None:
                        time.sleep(1.2)
                        if (KOK / "DUR").exists() or (film_dir / "DUR").exists():
                            log_yaz(f"Sahne {i} sirasinda DUR algilandi; surec sonlandiriliyor.", "UYARI")
                            proc.terminate()
                            try:
                                proc.wait(timeout=5)
                            except subprocess.TimeoutExpired:
                                proc.kill()
                            return -999

                        # Canlı durum ve adımları güncelle
                        live_info = sahne_canli_durum_oku(sahne_dir)
                        durum["adim"] = live_info["adim"]
                        durum["segment"] = live_info["segment"]
                        durum["blok_adi"] = live_info["blok_adi"]
                        durum["hiz"] = live_info["hiz"]
                        durum["eta"] = live_info["eta"]
                        durum["log_tail"] = live_info["log_tail"]
                        durum_guncelle(durum_dosyasi, durum)

                    return proc.returncode

            ret = _surec_kostur(ps_args)
            if ret == -999:
                durum["durum"] = "durduruldu"
                durum["asama"] = f"sahne_{i}_durduruldu"
                durum_guncelle(durum_dosyasi, durum)
                return False, None, "DUR dosyasiyla iptal edildi."

            # VRAM YETMEME DURUMUNDA AKILLI KURTARMA (Turbo -> Güvenli İki Aşama)
            teshis = sahne_hata_teshis(sahne_dir) if (ret != 0 or not cikti_avi.is_file()) else None
            if teshis and teshis["tur"] == "VRAM_YETSIZLIGI" and mevcut_tek_asama:
                log_yaz(f"⚠️ Sahne {i} Turbo modunda VRAM sınırına takıldı. Güvenli Standart (İki Aşamalı) moda geçilerek otomatik kurtarılıyor...", "UYARI")
                durum["asama"] = f"sahne_{i}_guvenli_kurtarma_devrede"
                durum_guncelle(durum_dosyasi, durum)

                # Temizlik ve standart modla tekrar dene
                time.sleep(2)
                ps_args_guvenli = _komut_olustur(kullan_tek_asama=False)
                ret = _surec_kostur(ps_args_guvenli)
                if ret == -999:
                    durum["durum"] = "durduruldu"
                    durum_guncelle(durum_dosyasi, durum)
                    return False, None, "DUR dosyasiyla iptal edildi."

            # Kalite kapısı uyarısı (Exit 5 - KAPI RED veya Exit 6) ancak video dosyası başarıyla üretilmiş
            kapi_uyarisi_gecerli_video = (ret in (5, 6)) and cikti_avi.is_file() and cikti_avi.stat().st_size > 0

            # Video dosyası diske yazıldıysa (Exit 5 - KAPI RED veya Exit 6):
            # - Onaylı modda: onay kokpitinde kullanıcı kararına sunulur.
            # - Onaysız modda: uyarı loglanıp sıradaki sahneden devam edilir.
            if (ret != 0 and not kapi_uyarisi_gecerli_video) or not cikti_avi.is_file() or cikti_avi.stat().st_size == 0:
                son_teshis = sahne_hata_teshis(sahne_dir, ret=ret)
                hata_ozeti = f"Sahne {i} basarisiz oldu: {son_teshis['aciklama']}"
                log_yaz(hata_ozeti, "HATA")
                durum["durum"] = "hata"
                durum["hata"] = hata_ozeti
                durum["hata_turu"] = son_teshis["tur"]
                durum["hata_aciklama"] = son_teshis["aciklama"]
                durum["hata_cozum"] = son_teshis["cozum"]
                durum_guncelle(durum_dosyasi, durum)
                return False, None, hata_ozeti

            if kapi_uyarisi_gecerli_video:
                son_teshis = sahne_hata_teshis(sahne_dir, ret=ret)
                uyari_metni = son_teshis["aciklama"]
                if onayli_mod:
                    log_yaz(f"⚠️ Sahne {i} üretildi ancak Kalite Kapısı uyarısı verdi (Exit {ret}). Onaylı mod devrede; karar onay kokpitinde kullanıcıya sunuluyor.", "UYARI")
                else:
                    log_yaz(f"⚠️ Sahne {i} üretildi ancak Kalite Kapısı uyarısı verdi (Exit {ret}). Onaysız modda diske yazıldığı için devam ediliyor.", "UYARI")
                durum["uyari"] = uyari_metni
            else:
                durum["uyari"] = None
                log_yaz(f"Sahne {i} basariyla uretildi: {cikti_avi.name} ({cikti_avi.stat().st_size / 1024 / 1024:.1f} MB)", "BASARI")

            tamamlanan_klipler.append(cikti_avi)
            durum["tamamlanan_klipler"].append(rel_kok(cikti_avi))

            # Sonraki sahne veya bölüm devri için son kareyi ayıkla
            if i <= toplam_sahne:
                durum["asama"] = f"sahne_{i}_son_kare_cikarma"
                durum_guncelle(durum_dosyasi, durum)
                son_kare_yolu = sahne_dir / f"devir_kare_{i}.png"
                log_yaz(f"Sahne {i}'nin son karesi cikariliyor...", "BILGI")
                ok_kare = son_kare_cikar(cikti_avi, son_kare_yolu)
                if not ok_kare and i < toplam_sahne:
                    log_yaz(f"Sahne {i} son karesi cikarilamadi; sonraki sahneye devredilemiyor.", "UYARI")

        # --- ONAYLI MOD DÖNGÜSÜ (INTERACTIVE APPROVAL MODE) ---
        if onayli_mod:
            rel_avi = rel_kok(cikti_avi)
            durum["durum"] = "onay_bekliyor"
            durum["asama"] = f"sahne_{i}_onay_bekliyor"
            durum["bekleyen_sahne"] = i
            durum["bekleyen_video"] = rel_avi
            durum["bekleyen_video_url"] = f"/media/{rel_avi.replace(os.sep, '/')}"
            durum_guncelle(durum_dosyasi, durum)

            log_yaz(f"✋ Sahne {i}/{toplam_sahne} hazir! Kullanici onayi bekleniyor... (Onayla: 'onay.signal' / Yeniden Cek: 'retry.signal')", "BILGI")

            onay_dosyasi = film_dir / "onay.signal"
            retry_dosyasi = film_dir / "retry.signal"
            birlestir_dosyasi = film_dir / "birlestir.signal"
            guncel_istem_dosyasi = film_dir / "guncel_istem.txt"

            sahne_onaylandi = False
            while True:
                time.sleep(0.8)

                # DUR kontrolü
                if (KOK / "DUR").exists() or (film_dir / "DUR").exists():
                    log_yaz("Durdurma sinyali algilandi (DUR dosyasi). Islem sonlandiriliyor.", "UYARI")
                    durum["durum"] = "durduruldu"
                    durum["asama"] = f"sahne_{i}_onayinda_durduruldu"
                    durum_guncelle(durum_dosyasi, durum)
                    return False, None, "Durdurma dosyasi (DUR) ile iptal edildi."

                # 1. Birlestir Sinyali (Kullanıcı kalan sahneleri beklemeden mevcut klipleri birleştirmek isterse)
                if birlestir_dosyasi.exists():
                    try:
                        birlestir_dosyasi.unlink(missing_ok=True)
                    except Exception:
                        pass
                    log_yaz(f"✂️ Kullanici mevcut {len(tamamlanan_klipler)} sahne ile filmi bitirmeyi secti.", "BASARI")
                    sahne_onaylandi = True
                    sahne_idx = toplam_sahne  # Döngüyü sonlandır, montaja geç
                    break

                # 2. Yeniden Uret (Retry) Sinyali
                if retry_dosyasi.exists():
                    try:
                        retry_dosyasi.unlink(missing_ok=True)
                    except Exception:
                        pass
                    log_yaz(f"🔄 Sahne {i} kullanici tarafindan reddedildi. Onceki video silinip tekrar uretiliyor...", "UYARI")

                    # Onceki video ve loglari temizle
                    if cikti_avi.is_file():
                        try:
                            cikti_avi.unlink(missing_ok=True)
                        except Exception:
                            pass
                    for f in sahne_dir.glob("*.*"):
                        try:
                            f.unlink(missing_ok=True)
                        except Exception:
                            pass

                    # Listelerden cikar
                    if tamamlanan_klipler and tamamlanan_klipler[-1] == cikti_avi:
                        tamamlanan_klipler.pop()
                    if rel_avi in durum["tamamlanan_klipler"]:
                        durum["tamamlanan_klipler"].remove(rel_avi)

                    # Kullanıcı yeni revize istem iletmişse yükle
                    if guncel_istem_dosyasi.is_file():
                        try:
                            yeni_istem = guncel_istem_dosyasi.read_text(encoding="utf-8").strip()
                            if yeni_istem:
                                sahne["istem"] = yeni_istem
                                log_yaz(f"Sahne {i} revize edilmis yeni istemle uretilecek.", "BILGI")
                            guncel_istem_dosyasi.unlink(missing_ok=True)
                        except Exception:
                            pass

                    durum["durum"] = "calisiyor"
                    durum["asama"] = f"sahne_{i}_tekrar_hazirlaniyor"
                    durum["bekleyen_sahne"] = None
                    durum["bekleyen_video"] = None
                    durum["bekleyen_video_url"] = None
                    durum["uyari"] = None
                    durum_guncelle(durum_dosyasi, durum)

                    # sahne_idx artırılmaz, aynı sahne tekrar üretilir!
                    break

                # 3. Onay Sinyali
                if onay_dosyasi.exists():
                    try:
                        onay_dosyasi.unlink(missing_ok=True)
                    except Exception:
                        pass
                    log_yaz(f"✅ Sahne {i} kullanici tarafindan onaylandi.", "BASARI")
                    durum["durum"] = "calisiyor"
                    durum["bekleyen_sahne"] = None
                    durum["bekleyen_video"] = None
                    durum["bekleyen_video_url"] = None
                    durum["uyari"] = None
                    durum_guncelle(durum_dosyasi, durum)
                    sahne_onaylandi = True
                    sahne_idx += 1
                    break

            if not sahne_onaylandi:
                continue  # Ayni sahne indeksiyle tekrar uretim baslar
        else:
            sahne_idx += 1

    # Tüm sahneler tamamlandı, şimdi dikişsiz birleştirme yap
    log_yaz(f"🎬 Tum {toplam_sahne} sahne tamamlandi! Dikişsiz film birlestirme baslatiliyor...", "ADIM")
    durum["asama"] = "birlestiriliyor"
    durum_guncelle(durum_dosyasi, durum)

    if cikti_film is None:
        cikti_film = film_dir / f"{film_id}_birlesik.mp4"
    else:
        cikti_film = Path(cikti_film)
        cikti_film.parent.mkdir(parents=True, exist_ok=True)

    baglanti_turleri = [str(s.get("baglanti", "metin" if idx == 0 else "zincir")).lower() for idx, s in enumerate(sahneler)]
    trim_mask = [
        bool(idx > 0 and baglanti_turleri[idx] == "zincir" and not (s.get("ilk_kare") or s.get("init_img")))
        for idx, s in enumerate(sahneler)
    ]
    ok_birlestir = klipleri_birlestir(
        tamamlanan_klipler,
        cikti_film,
        baglanti_turleri=baglanti_turleri,
        fps=fps,
        trim_mask=trim_mask,
        baslik_karti=senaryo.get("baslik_karti"),
        genislik=genislik,
        yukseklik=yukseklik,
    )
    if not ok_birlestir or not cikti_film.is_file():
        hata_birlesim = "Klipler uretildi ancak birlestirme (FFmpeg) asamasinda hata olustu."
        log_yaz(hata_birlesim, "HATA")
        durum["durum"] = "kismen_tamamlandi"
        durum["hata"] = hata_birlesim
        durum_guncelle(durum_dosyasi, durum)
        return False, None, hata_birlesim

    durum["durum"] = "tamamlandi"
    durum["asama"] = "tamamlandi"
    durum["birlesik_film"] = rel_kok(cikti_film)
    durum["bitis_zamani"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    durum_guncelle(durum_dosyasi, durum)

    log_yaz(f"🎉 TEBRIKLER! Kesintisiz Uzun Film Hazir: {cikti_film.resolve()}", "BASARI")
    log_yaz(f"   Sure: {net_film_suresi:.1f} sn | Boyut: {cikti_film.stat().st_size / 1024 / 1024:.2f} MB")
    return True, cikti_film, None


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
