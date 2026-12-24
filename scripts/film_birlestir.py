#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
film_birlestir.py: film sahnelerini tek dosyada birlestirme ve bolum baslik karti (FFmpeg).
Joins the scene clips of a film into one file and draws the episode title card.

otomatik_film.py bu modulu kullanir ve adlari yeniden disa verir; studio/sunucu/medya.py elle montajda
ayni cekirdegi cagirir. Ses olcumu ve kazanc film_ses.py'dedir. Yalniz standart kutuphane + FFmpeg
(baslik karti icin istege bagli Pillow; yoksa FFmpeg drawtext).
"""

import os
import shutil
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
import film_ses  # noqa: E402

BASLIK_SN = 2.5         # iki satırı okumaya yeten süre (0,4 sn açılma, 0,4 sn kararma dahil)
BASLIK_KARARMA_SN = 0.4
ERIME_SN = 0.75         # 24 fps'te 18 kare; 8 saniyelik sahnelerde görünür, ama sahneyi yemez
KART_KUCUK = (150, 150, 150)
KART_BUYUK = (236, 236, 236)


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


# --- Başlık kartı ----------------------------------------------------------------------------------------

def _yazi_tipi(buyuk: bool) -> Path | None:
    """Windows'ta Segoe UI (büyük satır Semilight); yoksa ğ ş ı İ harflerini taşıyan bilinen bir yazı tipi."""
    win = Path(os.environ.get("WINDIR") or r"C:\Windows") / "Fonts"
    unix = Path("/usr/share/fonts/truetype")
    adaylar = [win / "segoeuisl.ttf"] if buyuk else []
    adaylar += [
        win / "segoeui.ttf",
        win / "arial.ttf",
        Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
        unix / "noto/NotoSans-Regular.ttf",
        unix / "liberation/LiberationSans-Regular.ttf",
        unix / "dejavu/DejaVuSans.ttf",
    ]
    return next((p for p in adaylar if p.is_file()), None)


def _satirlara_bol(metin: str, olc, en_fazla: float) -> list[str]:
    satirlar: list[str] = []
    for kelime in metin.split():
        deneme = f"{satirlar[-1]} {kelime}" if satirlar else kelime
        if satirlar and olc(deneme) <= en_fazla:
            satirlar[-1] = deneme
        else:
            satirlar.append(kelime)
    return satirlar


def _kart_dizgisi(ust: str, alt: str, genislik: int, yukseklik: int, olcer) -> list[tuple[str, bool, int, int]]:
    """[(satır, büyük mü, punto, üst y)]. olcer(metin, büyük, punto) -> piksel genişliği.

    Uzun ad önce küçülür, sonra ikinci satıra geçer; hiçbir ad kesilmez.
    """
    alan = genislik * 0.82
    kucuk = max(12, round(yukseklik * 0.047))
    while kucuk > 9 and ust and olcer(ust, False, kucuk) > alan:
        kucuk -= 1
    buyuk, en_kucuk = round(yukseklik * 0.12), max(12, round(yukseklik * 0.055))
    while True:
        satirlar = _satirlara_bol(alt, lambda m: olcer(m, True, buyuk), alan)
        sigdi = all(olcer(s, True, buyuk) <= alan for s in satirlar)
        tek_satir_yakin = len(satirlar) == 1 or buyuk <= yukseklik * 0.095
        if (sigdi and len(satirlar) <= 2 and tek_satir_yakin) or buyuk <= en_kucuk:
            break
        buyuk -= 1
    satir_yuk, bosluk = round(buyuk * 1.22), round(yukseklik * 0.03)
    toplam = satir_yuk * len(satirlar) + ((round(kucuk * 1.3) + bosluk) if ust else 0)
    y = round((yukseklik - toplam) * 0.48)
    dizgi = []
    if ust:
        dizgi.append((ust, False, kucuk, y))
        y += round(kucuk * 1.3) + bosluk
    for s in satirlar:
        dizgi.append((s, True, buyuk, y))
        y += satir_yuk
    return dizgi


def baslik_karti_png_olustur(ust_baslik: str, alt_baslik: str, cikti_png: Path, genislik: int = 640, yukseklik: int = 384) -> bool:
    """Siyah zeminde küçük dizi adı ve büyük bölüm adı. Yalnız biri verilirse o, büyük yazılır."""
    ust = " ".join(str(ust_baslik or "").split())[:90]
    alt = " ".join(str(alt_baslik or "").split())[:120]
    if not alt:
        ust, alt = "", ust
    if not alt:
        return False
    cikti_png = Path(cikti_png)
    cikti_png.parent.mkdir(parents=True, exist_ok=True)
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return _kart_ffmpeg(ust, alt, cikti_png, genislik, yukseklik)
    try:
        def tip(buyuk: bool, punto: int):
            yol = _yazi_tipi(buyuk)
            return ImageFont.truetype(str(yol), punto) if yol else ImageFont.load_default(punto)

        resim = Image.new("RGB", (genislik, yukseklik), (0, 0, 0))
        kalem = ImageDraw.Draw(resim)
        for metin, buyuk, punto, y in _kart_dizgisi(ust, alt, genislik, yukseklik,
                                                    lambda m, b, p: tip(b, p).getlength(m)):
            f = tip(buyuk, punto)
            kalem.text(((genislik - f.getlength(metin)) / 2, y), metin, fill=KART_BUYUK if buyuk else KART_KUCUK, font=f)
        resim.save(str(cikti_png), format="PNG")
        return cikti_png.stat().st_size > 0
    except Exception as e:
        log_yaz(f"Başlık kartı Pillow ile çizilemedi, FFmpeg ile denenecek: {e}", "UYARI")
        return _kart_ffmpeg(ust, alt, cikti_png, genislik, yukseklik)


def _kart_ffmpeg(ust: str, alt: str, cikti_png: Path, genislik: int, yukseklik: int) -> bool:
    """Pillow yoksa aynı kart drawtext ile. Yazı tipi ve metin çalışma klasörüne kopyalanır: süzgeç metninde
    Windows yolu (iki nokta, ters bölü) ve kullanıcının yazdığı metin için kaçış gerekmez."""
    ffmpeg = film_ses.arac("ffmpeg")
    if not ffmpeg or not _yazi_tipi(True) or not _yazi_tipi(False):
        return False
    dizgi = _kart_dizgisi(ust, alt, genislik, yukseklik, lambda m, b, p: len(m) * p * 0.54)
    with tempfile.TemporaryDirectory(prefix="_kart_", dir=str(cikti_png.parent)) as td:
        kok = Path(td)
        shutil.copyfile(_yazi_tipi(True), kok / "buyuk.ttf")
        shutil.copyfile(_yazi_tipi(False), kok / "kucuk.ttf")
        suzgec = []
        for i, (metin, buyuk, punto, y) in enumerate(dizgi):
            (kok / f"{i}.txt").write_text(metin, encoding="utf-8")
            renk = "0x%02x%02x%02x" % (KART_BUYUK if buyuk else KART_KUCUK)
            suzgec.append(f"drawtext=fontfile={'buyuk' if buyuk else 'kucuk'}.ttf:textfile={i}.txt:expansion=none:"
                          f"fontsize={punto}:fontcolor={renk}:x=(w-text_w)/2:y={y}")
        kod, _, hata = film_ses.calistir([
            ffmpeg, "-hide_banner", "-v", "error", "-nostdin", "-y", "-f", "lavfi",
            "-i", f"color=c=black:s={genislik}x{yukseklik}", "-vf", ",".join(suzgec), "-frames:v", "1",
            "-update", "1", "-f", "image2", str(cikti_png.absolute())], 60, cwd=kok)
    if kod != 0:
        log_yaz(f"Başlık kartı çizilemedi: {hata.strip()[-200:]}", "UYARI")
    return kod == 0 and cikti_png.is_file() and cikti_png.stat().st_size > 0


# --- Zaman çizelgesi -------------------------------------------------------------------------------------

def erime_kareleri(kareler: list[int], turler: list[str], fps: float, erime_sn: float | None = None) -> list[int]:
    """Her parçanın öncekiyle kaç kare eriyeceği. Bir klibin en çok üçte biri bir erimeye girer; böylece
    ardışık erimeler üst üste binmez. İki kareye bile yer yoksa geçiş kesme olur (0)."""
    istenen = round((ERIME_SN if erime_sn is None else max(0.0, float(erime_sn))) * fps)
    sonuc = [0] * len(kareler)
    for i in range(1, len(kareler)):
        if turler[i] == "erime":
            n = min(istenen, kareler[i - 1] // 3, kareler[i] // 3)
            sonuc[i] = n if n >= 2 else 0
    return sonuc


def _goruntu_grafigi(parcalar: list[dict], genislik: int, yukseklik: int, fps: int) -> str:
    """-filter_complex görüntü kısmı; çıkış etiketi [v]."""
    f = []
    # Sondaki fps: yeni FFmpeg'de setpts'nin çıkışı "değişken kare hızlı" sayılır, xfade onu reddeder.
    son_duzen = f"format=yuv420p,setparams=range=tv:colorspace=bt470bg,fps={fps},settb=1/{fps}"
    for i, p in enumerate(parcalar):
        n = p["kare"]
        if p.get("kart"):
            k = max(1, round(BASLIK_KARARMA_SN * fps))
            f.append(f"[{p['giris']}:v:0]scale={genislik}:{yukseklik}:out_color_matrix=bt601:out_range=tv,setsar=1,fps={fps},"
                     f"trim=end_frame={n},setpts=PTS-STARTPTS,fade=t=in:s=0:n={k},fade=t=out:s={n - k}:n={k},{son_duzen}[v{i}]")
            continue
        # tpad + trim: parça tam n kare sürer; kaynak bir iki kare eksik/fazla çıksa da ses kaymaz.
        f.append(f"[{p['giris']}:v:0]{'trim=start_frame=1,' if p['atla'] else ''}setpts=PTS-STARTPTS,"
                 f"scale={genislik}:{yukseklik}:force_original_aspect_ratio=decrease:out_color_matrix=bt601:out_range=tv,"
                 f"pad={genislik}:{yukseklik}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps},"
                 f"tpad=stop=-1:stop_mode=clone,trim=end_frame={n},setpts=PTS-STARTPTS,{son_duzen}[v{i}]")
    gruplar: list[list[int]] = []
    for i, p in enumerate(parcalar):
        if gruplar and not p["erime"]:
            gruplar[-1].append(i)
        else:
            gruplar.append([i])
    etiketler = []
    for g, uyeler in enumerate(gruplar):
        if len(uyeler) == 1:
            etiketler.append(f"v{uyeler[0]}")
        else:
            f.append("".join(f"[v{i}]" for i in uyeler) + f"concat=n={len(uyeler)}:v=1:a=0,fps={fps},settb=1/{fps}[c{g}]")
            etiketler.append(f"c{g}")
    son, uzunluk = etiketler[0], sum(parcalar[i]["kare"] for i in gruplar[0])
    for g in range(1, len(gruplar)):
        d = parcalar[gruplar[g][0]]["erime"]
        f.append(f"[{son}][{etiketler[g]}]xfade=transition=fade:duration={d / fps:.6f}:offset={(uzunluk - d) / fps:.6f},"
                 f"fps={fps},settb=1/{fps}[e{g}]")
        son = f"e{g}"
        uzunluk += sum(parcalar[i]["kare"] for i in gruplar[g]) - d
    f.append(f"[{son}]null[v]")
    return ";".join(f)


def _artiklari_sil(klasor: Path) -> None:
    """Birleştirme sürerken sunucu kapatıldıysa geçici klasör kalır; bir günden eskileri temizlenir."""
    for eski in klasor.glob("_birlestirme_*"):
        try:
            if time.time() - eski.stat().st_mtime > 86400:
                shutil.rmtree(eski, ignore_errors=True)
        except OSError:
            pass


def _yerine_koy(kaynak: Path, hedef: Path) -> None:
    """Windows'ta hedef o an oynatılıyorsa os.replace geçici olarak reddedilir; kısa süre beklenir."""
    for deneme in range(12):
        try:
            os.replace(kaynak, hedef)
            return
        except PermissionError:
            if deneme == 11:
                raise
            time.sleep(0.25)


# --- Birleştirme -----------------------------------------------------------------------------------------

def klipleri_birlestir(
    klip_yollari: list[Path],
    cikti_mp4: Path,
    baglanti_turleri: list[str] | None = None,
    fps: int = 24,
    trim_mask: list[bool] | None = None,
    baslik_karti: dict | None = None,
    genislik: int = 640,
    yukseklik: int = 384,
    ses_esitle: bool = True,
    erime_sn: float | None = None,
    rapor: dict | None = None,
    crf: int = 18,
    onayar: str = "medium",
    ffmpeg: str | None = None,
) -> bool:
    """Klipleri bağlantı türlerine göre (metin, zincir, kesme, erime) tek filmde birleştirir.

    zincir: devir karesi (trim_mask) atılır, sesi o kare boyunca öncekiyle karışır. erime: görüntü ve seste
    çapraz geçiş; film o kadar kısalır. Diğerleri düz kesme. Çıktı önce geçici klasöre yazılır, bitince yerine
    konur; hata olursa eski film kalır, False döner ve neden `rapor["hata"]` ile günlüğe yazılır.
    `rapor` sözlüğünün alanları: _raporu_doldur.
    """
    rapor = rapor if rapor is not None else {}
    rapor.pop("hata", None)
    cikti_mp4 = Path(cikti_mp4)
    try:
        cikti_mp4.parent.mkdir(parents=True, exist_ok=True)
        _artiklari_sil(cikti_mp4.parent)
        with tempfile.TemporaryDirectory(prefix="_birlestirme_", dir=str(cikti_mp4.parent), ignore_cleanup_errors=True) as td:
            _birlestir([Path(k).absolute() for k in klip_yollari], cikti_mp4, baglanti_turleri, round(fps or 24), trim_mask,
                       baslik_karti, int(genislik or 640), int(yukseklik or 384), bool(ses_esitle), erime_sn, rapor, crf, onayar,
                       ffmpeg, Path(td).absolute())
        return True
    except Exception as e:      # beklenmeyen hata da film işini yarıda bırakmasın; neden kullanıcıya ulaşsın
        rapor["hata"] = str(e) or type(e).__name__
        log_yaz(f"Film birleştirilemedi: {e}", "HATA")
        return False


class _Hata(Exception):
    """Kullanıcıya söylenebilir neden."""


def _birlestir(klipler, cikti, turler, fps, trim_mask, kart, gen, yuk, ses_esitle, erime_sn, rapor, crf, onayar, ffmpeg, gecici):
    ffmpeg = film_ses.arac("ffmpeg", ffmpeg)
    if not ffmpeg:
        raise _Hata("FFmpeg bulunamadı. FFmpeg'i kurun ya da VT_FFMPEG ile yolunu gösterin.")
    ffprobe = film_ses.arac("ffprobe", ffmpeg)
    if not klipler:
        raise _Hata("Birleştirilecek klip yok.")
    n = len(klipler)
    turler = ([str(t).lower() for t in turler] if turler and len(turler) == n else ["metin"] + ["zincir"] * (n - 1))
    if trim_mask is None or len(trim_mask) != n:
        trim_mask = [i > 0 and turler[i] == "zincir" for i in range(n)]

    with ThreadPoolExecutor(max_workers=4) as havuz:
        bilgiler = list(havuz.map(lambda k: film_ses.klip_bilgisi(k, fps, ffprobe, ffmpeg), klipler))
    for i, b in enumerate(bilgiler):
        if b is None:
            raise _Hata(f"{i + 1}. klip okunamadı ({klipler[i].name}). Dosya eksik ya da bozuk olabilir.")

    girisler: list[str] = []
    parcalar: list[dict] = []
    if isinstance(kart, dict):
        png, ust, alt = gecici / "kart.png", kart.get("ust_baslik") or kart.get("baslik") or "", kart.get("alt_baslik") or ""
        if not baslik_karti_png_olustur(ust, alt, png, gen, yuk):
            if ust or alt:
                log_yaz("Başlık kartı çizilemedi; film kartsız birleştiriliyor.", "UYARI")
        else:
            kare = round(BASLIK_SN * fps)
            girisler += ["-loop", "1", "-framerate", str(fps), "-t", f"{BASLIK_SN + 1:.3f}", "-i", str(png)]
            parcalar.append({"kart": True, "giris": 0, "kare": kare, "atla": False, "sesli": False, "tur": "kesme"})
    for i, (k, b) in enumerate(zip(klipler, bilgiler)):
        atla = bool(trim_mask[i]) and b["kare"] > 1
        parcalar.append({"sahne": i + 1, "yol": k, "giris": len(parcalar), "kare": b["kare"] - atla, "atla": atla,
                         "sesli": b["sesli"], "video_bas": b["video_bas"], "tur": turler[i]})
        girisler += ["-i", str(k)]
    for p, e in zip(parcalar, erime_kareleri([p["kare"] for p in parcalar], [p["tur"] for p in parcalar], fps, erime_sn)):
        p["erime"] = e
        p["bindirme"] = e or (1 if p["atla"] and p is not parcalar[0] else 0)
        if p["atla"] and (e or p is parcalar[0]):       # atılan karenin sesi geçişte kullanılmıyor; o da atılır
            p["video_bas"] += 1 / fps
        p["kazanc"] = 0.0
    an = 0
    for p in parcalar:
        an -= p["erime"]
        p["bas"] = an
        an += p["kare"]

    komut = [ffmpeg, "-hide_banner", "-v", "error", "-nostdin", "-y"] + girisler
    grafik = _goruntu_grafigi(parcalar, gen, yuk, fps)
    sesli = any(p["sesli"] for p in parcalar)
    film_kazanci = 0.0
    if sesli:
        wav = gecici / "ses.wav"
        film_kazanci, son_kat = _sesi_hazirla(parcalar, wav, fps, ses_esitle, ffmpeg)
        komut += ["-i", str(wav)]
        grafik += f";[{len(parcalar)}:a:0]{son_kat}[a]"
        cikis = ["-map", "[v]", "-map", "[a]", "-c:a", "aac", "-b:a", film_ses.AAC_HIZI, "-ar", str(film_ses.ORNEK_HIZI)]
    else:
        cikis = ["-map", "[v]", "-an"]
    yarim = gecici / "film.yarim"
    cikis += ["-c:v", "libx264", "-preset", onayar, "-crf", str(crf), "-pix_fmt", "yuv420p", "-movflags", "+faststart",
              "-f", "mp4", str(yarim)]
    kod, hata = film_ses.grafikle_calistir(komut, grafik, cikis, gecici / "goruntu.txt", 300 + 10 * an / fps)
    if kod != 0 or not yarim.is_file() or yarim.stat().st_size == 0:
        raise _Hata(f"FFmpeg hata verdi: {film_ses.hata_ozeti(hata, kod)}")
    try:
        _yerine_koy(yarim, cikti)
    except PermissionError:
        raise _Hata(f"{cikti.name} başka bir program tarafından açık. Oynatıcıyı kapatıp yeniden deneyin.") from None
    _raporu_doldur(rapor, parcalar, cikti, fps, an, sesli, ses_esitle, film_kazanci, ffmpeg)


def _sesi_hazirla(parcalar, wav, fps, ses_esitle, ffmpeg):
    """Sahneleri ölçer, kazançları yazar, film sesini (32 bit kayan nokta, tepe kırpılmaz) `wav`'a birleştirir
    ve ölçer. (film kazancı, son kat süzgeci) döner."""
    if ses_esitle:
        def olc(p):
            if not p["sesli"]:
                return None
            uzunluk = film_ses.ornek(p["kare"] + p["bindirme"] - p["erime"], fps)
            return film_ses.olc(ffmpeg, p["yol"], film_ses.hazirla(p["video_bas"], uzunluk), uzunluk)
        with ThreadPoolExecutor(max_workers=4) as havuz:
            olcumler = list(havuz.map(olc, parcalar))
        kazanclar, notlar, beklenen = film_ses.kazanc_hesapla(olcumler, [p["tur"] == "zincir" for p in parcalar])
        for p, o, k, n in zip(parcalar, olcumler, kazanclar, notlar):
            p["olcum"], p["kazanc"], p["not"] = o, k, n
    girisler = []
    sesliler = [p for p in parcalar if p["sesli"]]
    for sira, p in enumerate(sesliler):
        girisler += ["-i", str(p["yol"])]
        p["ses_giris"] = sira
    grafik = film_ses.ses_grafigi([{"giris": p.get("ses_giris"), "kare": p["kare"], "bindirme": p["bindirme"], "erime": p["erime"],
                                    "video_bas": p.get("video_bas", 0.0), "kazanc": p["kazanc"]} for p in parcalar], fps)
    kod, hata = film_ses.grafikle_calistir([ffmpeg, "-hide_banner", "-v", "error", "-nostdin", "-y"] + girisler, grafik,
                                           ["-map", "[ses]", "-c:a", "pcm_f32le", "-f", "wav", str(wav)], wav.with_suffix(".txt"), 900)
    if kod != 0 or not wav.is_file():
        raise _Hata(f"Sahne sesleri birleştirilemedi: {film_ses.hata_ozeti(hata, kod)}")
    if not ses_esitle:
        return 0.0, "anull"
    film = film_ses.olc(ffmpeg, wav) or {}
    kazanc = film_ses.film_duzeltmesi(beklenen, film.get("lufs"), film.get("tp"))
    return kazanc, film_ses.son_kat(kazanc, film.get("tp"))


def _raporu_doldur(rapor, parcalar, cikti, fps, toplam_kare, sesli, ses_esitle, film_kazanci, ffmpeg):
    """Bitmiş dosyayı ölçer; `sonra_lufs`, `film_lufs`, `film_tp` hesap değil, dosyadan okunan değerlerdir."""
    esitlendi = sesli and ses_esitle
    son = (film_ses.olc(ffmpeg, cikti) if esitlendi else None) or {}
    sahneler = []
    for i, p in enumerate(parcalar):
        if p.get("kart"):
            continue
        olcum = p.get("olcum") or {}
        once = olcum.get("lufs")
        kazanc = round(p["kazanc"] + film_kazanci, 1) if once is not None else 0.0
        sonra = None
        if once is not None:
            # Çapraz geçişler ve AAC'nin kenar yayılması dışarıda: komşu sahnenin sesi bu sahneye yazılmaz.
            bas = (p["bas"] + p["bindirme"] + 1) / fps
            bit = (p["bas"] + p["kare"] - 1 - (parcalar[i + 1]["bindirme"] if i + 1 < len(parcalar) else 0)) / fps
            sonra = film_ses.butunlesik([m for t, m in son.get("bloklar", []) if t - 0.4 >= bas - 0.005 and t <= bit + 0.005])
            sonra = sonra if sonra is not None else round(once + kazanc, 1)
        aciklama = p.get("not") or ""
        if once is None and esitlendi:
            aciklama = ("Sesi yok; sessizlik eklendi." if not p["sesli"] else
                        "Tamamen sessiz; dokunulmadı." if olcum else "Ses düzeyi ölçülemedi; olduğu gibi bırakıldı.")
        sahneler.append({"no": p["sahne"], "once_lufs": once, "sonra_lufs": sonra, "kazanc_db": kazanc, "not": aciklama,
                         "bas_sn": round(p["bas"] / fps, 3), "son_sn": round((p["bas"] + p["kare"]) / fps, 3)})
    rapor.update({
        "hedef_lufs": film_ses.HEDEF_LUFS if esitlendi else None,
        "tepe_siniri": film_ses.TEPE_SINIRI if esitlendi else None,
        "sesli": sesli,
        "sahneler": sahneler,
        "film_lufs": son.get("lufs"),
        "film_tp": son.get("tp"),
        "not": ("Filmin geneli çok sessiz; gürültü büyümesin diye ses hedefin altında bırakıldı."
                if son.get("lufs") is not None and son["lufs"] < film_ses.HEDEF_LUFS - 3 else ""),
        "erimeler": [{"sahne": p["sahne"], "sn": round(p["erime"] / fps, 3)}
                     for i, p in enumerate(parcalar) if i and p["tur"] == "erime"],
        "baslik_sn": round(parcalar[0]["kare"] / fps, 3) if parcalar[0].get("kart") else 0.0,
        "kare": toplam_kare,
        "sure_sn": round(toplam_kare / fps, 3),
    })
    sn = f"{toplam_kare / fps:.1f}".replace(".", ",")
    ses = f", ses {son['lufs']:.1f} LUFS".replace(".", ",") if son.get("lufs") is not None else ""
    log_yaz(f"{len(sahneler)} sahne birleştirildi: {sn} sn{ses}.")
