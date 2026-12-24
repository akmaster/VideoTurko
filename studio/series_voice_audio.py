# -*- coding: utf-8 -*-
"""
studio/series_voice_audio.py: seslendirmenin ses ve görüntü işlemleri (FFmpeg + standart kütüphane).

Ses örneğini hazırlama, satırları sahneye dizme, ortam sesini konuşma altında kısma, dudak senkronuna
verilecek pencereleri kesme ve dönen görüntüden yalnız ağız çevresini asıl çekime yerleştirme.
"""

from __future__ import annotations

import array
import functools
import math
import re
import sys
import wave
from pathlib import Path

_SCRIPTS = str(Path(__file__).resolve().parents[1] / "scripts")
if _SCRIPTS not in sys.path:
    sys.path.append(_SCRIPTS)
import film_ses  # noqa: E402

HIZ = film_ses.ORNEK_HIZI
KONUSMA_LUFS = -18.0         # sahne dosyasında; filmin genel düzeyini birleştirme ayarlar
ORTAM_FARKI_LU = 6.0         # konuşma yokken bile ortam sesi konuşmadan en az bu kadar kısık
KISMA_BAS_SN, KISMA_SON_SN = 0.2, 0.5       # ortam sesi bu sürelerde kısılır ve geri açılır
KISMA_BIRLESTIR_SN = 0.9     # iki konuşma arası bundan kısaysa ortam sesi arada açılıp kapanmaz
PENCERE_ON_SN, PENCERE_SON_SN, PENCERE_BIRLESTIR_SN = 0.25, 0.35, 0.8
GECIS_KARESI = 4             # dudak senkronu penceresi asıl görüntüye bu kadar karede girer ve çıkar


class SesHatasi(RuntimeError):
    """Kullanıcıya gösterilebilir neden."""


def _ff(ffmpeg: str, *arg: str | Path, sure: float = 300) -> str:
    kod, _, hata = film_ses.calistir([ffmpeg, "-hide_banner", "-nostdin", "-y", *[str(a) for a in arg]], sure)
    if kod != 0:
        raise SesHatasi(f"FFmpeg hata verdi: {film_ses.hata_ozeti(hata, kod)}")
    return hata


# ---------------------------------------------------------------------------
# WAV
# ---------------------------------------------------------------------------
def wav_oku(yol: Path) -> tuple[array.array, int]:
    """16 bit WAV'ın ilk kanalı ve örnek hızı."""
    try:
        with wave.open(str(yol), "rb") as w:
            if w.getsampwidth() != 2:
                raise SesHatasi(f"Ses dosyası okunamadı ({yol.name}).")
            kanal, hiz = w.getnchannels(), w.getframerate()
            veri = array.array("h", w.readframes(w.getnframes()))
    except (OSError, EOFError, wave.Error) as e:
        raise SesHatasi(f"Ses dosyası okunamadı ({yol.name}).") from e
    if sys.byteorder == "big":
        veri.byteswap()
    return veri[::kanal] if kanal > 1 else veri, hiz


def _guc(veri: array.array, hiz: int) -> list[float]:
    """10 ms'lik dilimlerin etkin değeri."""
    n = max(1, hiz // 100)
    return [math.sqrt(sum(x * x for x in veri[i:i + n]) / n) for i in range(0, len(veri) - n + 1, n)]


def konusma_araligi(yol: Path) -> tuple[float, float, float]:
    """(başlangıç, bitiş, etkin düzey dBFS): baştaki ve sondaki sessizlik dışarıda. Sessiz dosyada SesHatasi."""
    guc = _guc(*wav_oku(yol))
    esik = max(max(guc, default=0.0) * 0.015, 20.0)
    dolu = [i for i, g in enumerate(guc) if g > esik]
    if not dolu:
        raise SesHatasi("Üretilen ses boş.")
    bas, son = max(0.0, dolu[0] / 100 - 0.04), min(len(guc) / 100, dolu[-1] / 100 + 0.13)
    yuksek = [g * g for g in guc if g > max(guc) * 0.1]
    return bas, son, 10 * math.log10(sum(yuksek) / len(yuksek) / 32768 ** 2)


@functools.lru_cache(maxsize=4096)
def _olculen_sn(yol: str, bayt: int, damga: int) -> float:
    bas, son, _ = konusma_araligi(Path(yol))
    return son - bas


def konusma_sn(yol: Path) -> float:
    """Satırın sahnede tutacağı süre: konusma_araligi uzunluğu. Dosya değişmedikçe yeniden ölçülmez."""
    st = yol.stat()
    return _olculen_sn(str(yol), st.st_size, st.st_mtime_ns)


def sil(yol: Path) -> None:
    """Ara dosyayı kaldırır. O anda başka bir program (virüs tarayıcı gibi) tutuyorsa iş bozulmaz, dosya sonraki işte kalkar."""
    try:
        yol.unlink(missing_ok=True)
    except OSError:
        pass


def _ton_suzgeci(oran: float, hiz: int) -> str:
    return "" if abs(oran - 1.0) < 0.005 else f",asetrate={round(hiz * oran)},aresample={hiz},atempo={1 / oran:.4f}"


def ornek_hazirla(ffmpeg: str, kaynak: Path, hedef: Path, oran: float) -> float:
    """Kullanıcının kaydından ses örneği: tek kanal, 24 kHz, baştaki sessizlik atılmış, en çok 12 sn, eşit düzey,
    seçilen ton. Model ilk 10 saniyeyi dinler; kayıt o civardaki en sessiz anda kesilir ki sözcük bölünmesin."""
    hedef.parent.mkdir(parents=True, exist_ok=True)
    ham = hedef.with_name(hedef.stem + ".ham.wav")
    hiz = 24000
    try:
        try:
            _ff(ffmpeg, "-v", "error", "-t", "90", "-i", kaynak, "-map", "0:a:0", "-ac", "1", "-ar", str(hiz), "-c:a", "pcm_s16le", ham)
        except SesHatasi:
            raise SesHatasi("Ses örneği açılamadı. WAV, MP3 ya da M4A kullanın.") from None
        try:
            bas, son, _ = konusma_araligi(ham)
        except SesHatasi:
            raise SesHatasi("Ses örneğinde konuşma duyulmuyor. Başka bir kayıt ekleyin.") from None
        if son - bas < 3.0:
            raise SesHatasi(f"Ses örneği çok kısa ({son - bas:.1f} sn). Yaklaşık 10 saniyelik bir kayıt ekleyin.".replace(".", ",", 1))
        if son - bas > 12.0:
            guc = _guc(*wav_oku(ham))
            i0, i1 = int((bas + 9.0) * 100), int((bas + 12.0) * 100)
            orta = [sum(guc[max(0, i - 6):i + 6]) for i in range(i0, i1)]
            son = (i0 + orta.index(min(orta))) / 100
        duzey = konusma_araligi_duzeyi(ham, bas, son)
        gecici = hedef.with_name(hedef.stem + ".yeni.wav")
        _ff(ffmpeg, "-v", "error", "-i", ham, "-af",
            f"atrim=start={bas:.3f}:end={son:.3f},asetpts=PTS-STARTPTS,highpass=f=60,volume={max(-20.0, min(20.0, -21.0 - duzey)):.2f}dB"
            f"{_ton_suzgeci(oran, hiz)},alimiter=limit=0.89:level=disabled,afade=t=in:d=0.01", "-ar", str(hiz), "-c:a", "pcm_s16le", gecici)
        gecici.replace(hedef)
        return round(son - bas, 2)
    finally:
        sil(ham)


def konusma_araligi_duzeyi(yol: Path, bas: float, son: float) -> float:
    guc = _guc(*wav_oku(yol))[int(bas * 100):int(son * 100)]
    yuksek = [g * g for g in guc if g > max(guc) * 0.1]
    return 10 * math.log10(sum(yuksek) / len(yuksek) / 32768 ** 2)


# ---------------------------------------------------------------------------
# Sahnenin sesi
# ---------------------------------------------------------------------------
def konusma_izi(ffmpeg: str, satirlar: list[dict], tempo: float, hedef: Path, uzunluk: int) -> list[tuple[float, float]]:
    """Satırları yerlerine koyup tek kanallı 48 kHz konuşma izini yazar; her satırın sahnedeki (başlangıç, bitiş) anını döndürür.

    Satır: {"dosya", "bas", "son", "duzey" (konusma_araligi çıktısı), "yer" (sahnedeki başlangıç)}.
    """
    giris, grafik, araliklar = [], [], []
    for i, s in enumerate(satirlar):
        sure = (s["son"] - s["bas"]) / tempo
        araliklar.append((s["yer"], s["yer"] + sure))
        giris += ["-i", str(s["dosya"])]
        hizlandir = f",atempo={tempo:.4f}" if tempo > 1.001 else ""
        grafik.append(
            f"[{i}:a:0]atrim=start={s['bas']:.3f}:end={s['son']:.3f},asetpts=PTS-STARTPTS{hizlandir},"
            f"volume={-23.0 - s['duzey']:.2f}dB,aresample={HIZ},aformat=sample_fmts=fltp:channel_layouts=mono,"
            f"afade=t=in:d=0.01,afade=t=out:st={max(0.0, sure - 0.04):.3f}:d=0.04,adelay={round(s['yer'] * HIZ)}S:all=1[k{i}]")
    etiket = "".join(f"[k{i}]" for i in range(len(satirlar)))
    grafik.append(f"{etiket}amix=inputs={len(satirlar)}:normalize=0:dropout_transition=0,apad=whole_len={uzunluk},"
                  f"atrim=end_sample={uzunluk},asetpts=N/SR/TB[ses]")
    kod, hata = film_ses.grafikle_calistir([ffmpeg, "-hide_banner", "-v", "error", "-nostdin", "-y", *giris], ";".join(grafik),
                                           ["-map", "[ses]", "-c:a", "pcm_f32le", str(hedef)], hedef.with_suffix(".txt"), 300)
    if kod != 0:
        raise SesHatasi(f"Replikler birleştirilemedi: {hata.strip()[-300:]}")
    return araliklar


def _birlestir(araliklar: list[tuple[float, float]], bosluk: float) -> list[tuple[float, float]]:
    sonuc: list[tuple[float, float]] = []
    for a, b in sorted(araliklar):
        if sonuc and a - sonuc[-1][1] < bosluk:
            sonuc[-1] = (sonuc[-1][0], max(sonuc[-1][1], b))
        else:
            sonuc.append((a, b))
    return sonuc


def _kisma_egrisi(araliklar: list[tuple[float, float]], taban: float, ortam: float) -> str:
    """Ortam sesinin zamana göre kazancı (volume süzgeci ifadesi): konuşma yokken taban, konuşurken taban x ortam."""
    parcalar = [f"clip((t-{a - KISMA_BAS_SN - 0.05:.3f})/{KISMA_BAS_SN},0,1)*clip(({b + 0.1 + KISMA_SON_SN:.3f}-t)/{KISMA_SON_SN},0,1)"
                for a, b in _birlestir(araliklar, KISMA_BIRLESTIR_SN)]
    return f"{taban:.5f}*(1-{1 - ortam:.4f}*min(1,{'+'.join(parcalar)}))"


def karistir(ffmpeg: str, video: Path, bilgi: dict, konusma: Path, araliklar: list[tuple[float, float]], ortam: float,
             hedef: Path, uzunluk: int) -> None:
    """Sahnenin sesi: konuşma + çekimin kendi sesi. ortam: konuşma sırasında çekimin sesinden ne kadar kalacağı (0-1);
    0 ise çekimin sesi hiç kullanılmaz (kendi sesinde konuşma olan çekimde iki ses üst üste binmesin)."""
    stereo = "pan=stereo|c0=c0|c1=c0"
    olcum = film_ses.olc(ffmpeg, konusma, stereo) or {}
    kazanc = KONUSMA_LUFS - (olcum.get("lufs") or KONUSMA_LUFS)
    grafik = [f"[0:a:0]volume={max(-20.0, min(20.0, kazanc)):.2f}dB,{stereo}[k]"]
    giris, son = ["-i", str(konusma)], "[k]"
    if bilgi["sesli"] and ortam > 0:
        hazirlik = film_ses.hazirla(bilgi["video_bas"], uzunluk)
        ortam_lufs = (film_ses.olc(ffmpeg, video, hazirlik, uzunluk) or {}).get("lufs")
        if ortam_lufs is not None:
            taban = 10 ** (min(0.0, KONUSMA_LUFS - ORTAM_FARKI_LU - ortam_lufs) / 20)
            giris += ["-i", str(video)]
            # Kazanç 1,3 ms'lik adımlarla değişir; varsayılan 21 ms'lik adımlar geçişte pürüz yapar.
            grafik.append(f"[1:a:0]{hazirlik},apad=whole_len={uzunluk},asetnsamples=n=64:p=0,"
                          f"volume='{_kisma_egrisi(araliklar, taban, ortam)}':eval=frame[o]")
            grafik.append("[k][o]amix=inputs=2:normalize=0:dropout_transition=0[m]")
            son = "[m]"
    grafik.append(f"{son}alimiter=limit=0.84:level=disabled:latency=1,apad=whole_len={uzunluk},atrim=end_sample={uzunluk},asetpts=N/SR/TB[ses]")
    gecici = hedef.with_name(hedef.stem + ".yeni.wav")
    _ff(ffmpeg, "-v", "error", *giris, "-filter_complex", ";".join(grafik), "-map", "[ses]", "-ar", str(HIZ), "-c:a", "pcm_s16le", gecici)
    gecici.replace(hedef)


# ---------------------------------------------------------------------------
# Dudak senkronu
# ---------------------------------------------------------------------------
def pencereler(araliklar: list[tuple[float, float]], kare: int, fps: float) -> list[tuple[int, int]]:
    """Konuşulan kare aralıkları [ilk, son). Yalnız bunlar işlenir: hem süre kısalır hem de konuşmasız kareler
    asıl çekimdeki gibi kalır, zincir geçişinde sahnenin son karesi değişmez."""
    genis = _birlestir([(a - PENCERE_ON_SN, b + PENCERE_SON_SN) for a, b in araliklar], PENCERE_BIRLESTIR_SN)
    sonuc = []
    for a, b in genis:
        ilk, son = max(0, math.floor(a * fps)), min(kare, math.ceil(b * fps))
        eksik = min(kare, math.ceil(fps)) - (son - ilk)
        if eksik > 0:
            ilk = max(0, ilk - eksik)
            son = min(kare, son + max(0, min(kare, math.ceil(fps)) - (son - ilk)))
        sonuc.append((ilk, son))
    return sonuc


def musetalk_kaymasi(fps: float, sol: int = 2, sag: int = 2) -> float:
    """MuseTalk'ın dudağı sese göre kaç saniye geç oynattığı. Ses penceresini 50/fps'yi yukarı yuvarlayarak doldurduğu için
    25 fps'te 0, 24 fps'te 0,04 sn kayar. Ses bu kadar erken verilince dudak yerine oturur."""
    adim = 50 / fps
    return max(0.0, (math.ceil(adim) * sol - (2 * (sol + sag + 1) - adim) / 2) / 50)


def pencere_hazirla(ffmpeg: str, video: Path, konusma: Path, ilk: int, son: int, fps: int, v_hedef: Path, a_hedef: Path) -> None:
    """MuseTalk'ın girdileri: kayıpsız görüntü penceresi ve yalnız konuşma (ortam sesi dudağı yanıltır).
    MuseTalk sesin süresi kadar kare üretir; yarım kare pay, yuvarlamada son karenin düşmemesi içindir."""
    n = son - ilk
    _ff(ffmpeg, "-v", "error", "-i", video, "-map", "0:v:0", "-vf",
        f"{_duzgun(fps)},trim=start_frame={ilk}:end_frame={son},setpts=PTS-STARTPTS", "-an", "-r", str(fps),
        "-c:v", "libx264", "-preset", "veryfast", "-qp", "0", v_hedef)
    uzunluk = math.ceil((n + 0.5) / fps * 16000)
    _ff(ffmpeg, "-v", "error", "-i", konusma, "-af",
        f"atrim=start={ilk / fps + musetalk_kaymasi(fps):.5f},asetpts=PTS-STARTPTS,volume=5dB,alimiter=limit=0.9:level=disabled,"
        f"aresample=16000,apad=whole_len={uzunluk},atrim=end_sample={uzunluk}", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", a_hedef)


def _duzgun(fps: int) -> str:
    return f"setpts=PTS-STARTPTS,fps={fps},scale=out_color_matrix=bt601:out_range=tv,format=yuv420p,settb=1/{fps}"


def _benzerlik(ffmpeg: str, pencere: Path, sonuc: Path, kaydir: int, kare: int, fps: int) -> float:
    hata = _ff(ffmpeg, "-v", "info", "-i", pencere, "-i", sonuc, "-filter_complex",
               f"[0:v]trim=start_frame={kaydir}:end_frame={kaydir + kare},setpts=N,format=yuv420p,settb=1/{fps}[a];"
               f"[1:v]trim=end_frame={kare},setpts=N,format=yuv420p,settb=1/{fps}[b];[a][b]psnr", "-f", "null", "-")
    m = re.search(r"PSNR.*?\by:([\d.]+|inf)", hata)
    return 99.0 if m and m.group(1) == "inf" else float(m.group(1)) if m else 0.0


def kullanilir_kareler(ffmpeg: str, pencere: Path, sonuc: Path, kare: int, fps: int) -> tuple[int, int]:
    """Dudak senkronu sonucu pencerenin kaçıncı karesinden başlıyor, kaç karesi kullanılabilir? (0, 0): kullanılamaz.

    MuseTalk yüz bulamadığı kareyi yazmaz; FFmpeg de numarası eksik ilk karede durur. Yüz sonradan kaybolursa çıktı orada
    biter, o ana kadarki kareler doğrudur. Yüz ilk 1-4 karede yoksa çıktı o kadar kare geç başlar (daha fazlasında hiç yazılmaz).
    """
    bilgi = film_ses.klip_bilgisi(sonuc, fps, film_ses.arac("ffprobe", ffmpeg), ffmpeg) if sonuc.is_file() else None
    n = min(kare, bilgi["kare"]) if bilgi else 0
    if n == kare:
        return 0, n
    if n < fps // 2:
        return 0, 0
    adaylar = [0, kare - n] if kare - n <= 4 else [0]
    puan = {k: _benzerlik(ffmpeg, pencere, sonuc, k, n, fps) for k in adaylar}
    atla = max(adaylar, key=lambda k: puan[k])
    return (atla, n) if puan[atla] >= 15.0 else (0, 0)


def sahneyi_yaz(ffmpeg: str, video: Path, ses: Path, hedef: Path, kare: int, fps: int, dudaklar: list[dict]) -> None:
    """Seslendirilmiş sahne: asıl çekimin görüntüsü + yeni ses. dudaklar: [{"dosya", "ilk", "kare"}].

    Dudak senkronu çıktısı bütün kareyi yeniden sıkıştırır. Yalnız asıl görüntüden belirgin ayrılan bölge (ağız ve çene)
    alınır, kalanı asıl çekimden gelir; pencerenin iki ucunda kısa geçiş yapılır.
    """
    giris, grafik, taban = ["-i", str(video), "-i", str(ses)], [], "t0"
    dallar = "".join(f"[f{i}]" for i in range(len(dudaklar)))
    grafik.append(f"[0:v:0]{_duzgun(fps)},tpad=stop=-1:stop_mode=clone,trim=end_frame={kare},setpts=N,settb=1/{fps}"
                  + (f",split={len(dudaklar) + 1}[t0]{dallar}" if dudaklar else "[t0]"))
    for i, d in enumerate(dudaklar):
        giris += ["-i", str(d["dosya"])]
        n, g = d["kare"], min(GECIS_KARESI, d["kare"] // 3)
        grafik += [
            f"[f{i}]trim=start_frame={d['ilk']}:end_frame={d['ilk'] + n},setpts=N,settb=1/{fps}[a{i}]",
            f"[{i + 2}:v:0]{_duzgun(fps)},trim=end_frame={n},setpts=N,settb=1/{fps},split[b{i}][c{i}]",
            f"[a{i}][b{i}]blend=all_mode=difference,extractplanes=y,gblur=sigma=2.5,lut=y='if(gt(val,4),255,0)',gblur=sigma=7,"
            f"lut=y='min(255,val*3)',lagfun=decay=0.97[m{i}]",
            f"[c{i}][m{i}]alphamerge,fade=t=in:s=0:n={g}:alpha=1,fade=t=out:s={n - g}:n={g}:alpha=1,setpts=N+{d['ilk']}[d{i}]",
            f"[{taban}][d{i}]overlay=eof_action=pass:repeatlast=0:format=yuv420,format=yuv420p[t{i + 1}]",
        ]
        taban = f"t{i + 1}"
    gecici = hedef.with_name(hedef.stem + ".yeni.mp4")
    kod, hata = film_ses.grafikle_calistir(
        [ffmpeg, "-hide_banner", "-v", "error", "-nostdin", "-y", *giris], ";".join(grafik),
        ["-map", f"[{taban}]", "-map", "1:a:0", "-r", str(fps), "-frames:v", str(kare), "-c:v", "libx264", "-preset", "medium", "-crf", "10",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", film_ses.AAC_HIZI, "-movflags", "+faststart", str(gecici)],
        hedef.with_suffix(".txt"), 600)
    if kod != 0:
        sil(gecici)
        raise SesHatasi(f"Seslendirilmiş sahne yazılamadı: {hata.strip()[-300:]}")
    gecici.replace(hedef)
