"""Gallery routes: GET /api/runs and GET /api/video_thumb.

Split out of studio/server.py. Shared state, constants and every server-level function are
reached through ``srv`` (studio.server, or __main__ when server.py runs directly); server.py
binds it at import time, so patches such as mock.patch.object(srv, "JOBS_DIR") reach this code.

GET /api/runs lists videos, photos, films, film scenes, stitched films and the enhanced, edited or
voiced copies, newest first. A value that is not known is null (or "" for text): the frame count,
size and duration come from the file header (galeri_bilgi.py), the gate result only from the job's
own log. Fields next to the old ones: anahtar (unique, the path under runs/), ad (name to show),
tur (video, sahne, film, foto), kaynak (uretim, film, montaj, iyilestirme, duzenleme, seslendirme),
width, height, thumb_url, surum (changes with the file), klasor, ek_surumler, and for films and
scenes film_id, film_adi, sahne_no, sahne_adi, sahne_sayisi, sahne_anlari.
"""

import hashlib
import re
import subprocess
import time
import traceback
import urllib.parse
import uuid
from pathlib import Path

from studio.sunucu import galeri_bilgi as gb

srv = None  # bound by studio/server.py at import time

ATLANAN_KLASORLER = ("studio_jobs", "mcp_jobs", "kontrol", "film_jobs", "montaj", "enhanced", "series", ".thumbs")
# Output names of the post-processing routes -> (kaynak, name to show)
CIKTI_TURLERI = {
    "enhanced": ("iyilestirme", "İyileştirilmiş video"),
    "edited": ("duzenleme", "Düzenlenmiş video"),
    "voiced": ("seslendirme", "Seslendirilmiş video"),
}
KUCUK_RESIM_KENARI = 640
KARANLIK_ESIK = 18  # mean luma (0-255); a title card or fade-in opens the film with a black frame


# ---------------------------------------------------------------------------
# Records
# ---------------------------------------------------------------------------
def _rel(yol: Path) -> str:
    return yol.relative_to(srv.RUNS_DIR).as_posix()


def _medya(yol: Path) -> str:
    return f"/media/runs/{_rel(yol)}"


def _kayit(dosya: Path, yer: Path, **alanlar) -> dict:
    """The fields every record has. dosya is the video or photo, yer the folder or file that names it."""
    st = dosya.stat()
    olcu = alanlar.pop("olcu", {})
    kare, fps, sure = olcu.get("kare"), olcu.get("fps"), olcu.get("sure")
    surum = f"{st.st_mtime_ns}_{st.st_size}"
    return {
        "id": yer.stem if yer.suffix == ".mp4" else yer.name,
        "anahtar": _rel(yer),
        "name": yer.name,
        "ad": "",
        "tur": "video",
        "kaynak": "uretim",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(st.st_mtime)),
        "frames": kare,
        "fps": fps,
        "duration_sec": sure,
        "duration_s": sure,
        "width": olcu.get("en"),
        "height": olcu.get("boy"),
        "seed": None,
        "file_size_bytes": st.st_size,
        "prompt": "",
        "video_url": None,
        "mp4_url": None,
        "pafta_url": None,
        "thumb_url": f"/api/video_thumb?path={urllib.parse.quote(_medya(dosya), safe='')}&v={surum}",
        "surum": surum,
        "klasor": f"runs/{_rel(dosya.parent)}",
        "ek_surumler": [],
        "has_video": True,
        "has_mp4": False,
        "gate_status": None,
        "gate_noise": None,
        "gate_flow": None,
        "_sira": st.st_mtime,
        **alanlar,
    }


def _klip_olculeri(avi: Path, job: dict, gunluk: dict) -> dict:
    """The file header first, then the job record, the log line and the folder name ("..._141kare")."""
    olcu = gb.onbellekli(avi, gb.avi_olc) or {}
    m = re.search(r"_(\d+)kare", avi.parent.name)
    kare = olcu.get("kare") or gb.tam_sayi(job.get("frames"), 1) or gunluk.get("kare") or (int(m.group(1)) if m else None)
    fps = olcu.get("fps") or gb.tam_sayi(job.get("fps"), 1) or 24
    return {
        "kare": kare,
        "fps": fps,
        "sure": round(kare / fps, 2) if kare else None,
        "en": olcu.get("en") or gb.tam_sayi(job.get("width"), 1) or gunluk.get("en"),
        "boy": olcu.get("boy") or gb.tam_sayi(job.get("height"), 1) or gunluk.get("boy"),
    }


def _tarayici_mp4(avi: Path) -> str | None:
    """The MP4 copy next to the AVI, unless the AVI was replaced after it was made."""
    for ad in ("video.mp4", "preview.mp4"):
        mp4 = avi.with_name(ad)
        try:
            st = mp4.stat()
            if st.st_size and st.st_mtime + 2 >= avi.stat().st_mtime:
                return _medya(mp4)
        except OSError:
            continue
    return None


def _ek_surumler(dosyalar, kaynak: Path) -> list[dict]:
    """The smoother copies /api/fps_boost leaves next to a video, lowest frame rate first, the newest of each rate. A copy
    that is older than the video shows an earlier cut of the film: it is left out (every file stays)."""
    sonuc = {}
    for yol in sorted(dosyalar, key=lambda p: p.stat().st_mtime):
        m = re.search(r"_(\d+)fps\.mp4$", yol.name)
        if m and yol.stat().st_mtime + 2 >= kaynak.stat().st_mtime and gb.onbellekli(yol, gb.mp4_olc):
            sonuc[int(m.group(1))] = {"fps": int(m.group(1)), "url": _medya(yol), "file_size_bytes": yol.stat().st_size}
    return [sonuc[fps] for fps in sorted(sonuc)]


def _klip_kaydi(klasor: Path, olaylar: dict, **alanlar) -> dict | None:
    avi = klasor / "video.avi"
    if not avi.is_file() or not avi.stat().st_size:
        return None
    job = gb.json_sozluk(klasor / "job.json")
    gunluk = gb.onbellekli(klasor / "log.txt", gb.gunluk_oku) or {}
    kapi = gunluk if gunluk.get("sonuc") else olaylar.get(f"{klasor.parent.name}/{klasor.name}") or {}
    istem = alanlar.pop("prompt", "") or str(job.get("prompt") or "").strip() or gb.metin_oku(klasor / "istem.txt")
    paftalar = [klasor / "pafta_video.png"] if (klasor / "pafta_video.png").is_file() else sorted(klasor.glob("pafta_*.png"))
    mp4 = _tarayici_mp4(avi)
    tohum = alanlar.pop("seed", None)
    return _kayit(avi, klasor, **{
        "olcu": _klip_olculeri(avi, job, gunluk),
        "ad": gb.istem_basi(istem) or "Adsız video",
        "seed": tohum if tohum is not None else gb.tam_sayi(job.get("seed")),
        "prompt": istem,
        "video_url": _medya(avi),
        "mp4_url": mp4,
        "has_mp4": bool(mp4),
        "pafta_url": _medya(paftalar[0]) if paftalar else None,
        "ek_surumler": _ek_surumler(klasor.glob("*fps.mp4"), avi),
        "gate_status": kapi.get("sonuc"),
        "gate_noise": kapi.get("gurultu"),
        "gate_flow": kapi.get("akis"),
        **alanlar,
    })


def _foto_kaydi(klasor: Path) -> dict | None:
    foto = next((klasor / ad for ad in ("photo.png", "photo_0.png") if (klasor / ad).is_file()), None)
    if not foto or not foto.stat().st_size:
        return None
    job = gb.json_sozluk(klasor / "job.json")
    istem = str(job.get("prompt") or "").strip() or gb.metin_oku(klasor / "istem.txt")
    dizi = sorted((p for p in klasor.glob("photo_*.png") if re.match(r"^photo_\d+\.png$", p.name)),
                  key=lambda p: int(p.stem.split("_")[1]))
    adres = _medya(foto)
    return _kayit(
        foto, klasor, olcu=gb.onbellekli(foto, gb.png_olc) or {},
        ad=gb.istem_basi(istem) or "Adsız fotoğraf", tur="foto", frames=1, duration_sec=0, duration_s=0,
        seed=gb.tam_sayi(job.get("seed")), prompt=istem, pafta_url=adres, photo_url=adres,
        photo_path=f"runs/{_rel(foto)}", photo_urls=[_medya(p) for p in dizi] or [adres], has_video=False, is_photo=True,
        photo_model=srv.PHOTO_ENGINE_NAMES.get(str(job.get("photo_model") or "").lower(), "Fotoğraf"),
    )


def _film_dosyasi(film_dir: Path, durum: dict) -> Path | None:
    kayitli = str(durum.get("birlesik_film") or "").replace("\\", "/").rsplit("/", 1)[-1]
    adaylar = ([film_dir / kayitli] if kayitli else []) + sorted(film_dir.glob("*_birlesik.mp4")) + [film_dir / "film.mp4"]
    return next((p for p in adaylar if p.is_file() and p.stat().st_size), None)


def _sahne_anlari(rapor) -> list[dict]:
    """Where each scene starts and ends in the joined film, from the join report; [] for films without one."""
    satirlar = rapor.get("sahneler") if isinstance(rapor, dict) else None
    return [{a: s.get(a) for a in ("no", "bas_sn", "son_sn")} for s in satirlar or [] if isinstance(s, dict)]


def _film_kayitlari(film_dir: Path, olaylar: dict):
    """The joined film and each scene that has a video."""
    durum = gb.json_sozluk(film_dir / "film_durum.json")
    senaryo = gb.json_sozluk(film_dir / "senaryo.json")
    baslik = str(durum.get("baslik") or senaryo.get("baslik") or "").strip() or "Adsız film"
    sahneler = senaryo.get("sahneler") if isinstance(senaryo.get("sahneler"), list) else []
    sahneler = [s if isinstance(s, dict) else {} for s in sahneler]
    ortak = {"kaynak": "film", "film_id": film_dir.name, "film_adi": baslik}

    film = _film_dosyasi(film_dir, durum)
    olcu = dict(gb.onbellekli(film, gb.mp4_olc) or {}) if film else {}
    if film and (olcu or durum.get("durum") == "tamamlandi"):  # no readable index: ffmpeg is still writing it
        olcu["kare"] = olcu.get("kare") or gb.tam_sayi(durum.get("toplam_kare"), 1)
        olcu["sure"] = olcu.get("sure") or durum.get("net_sure_sn")
        adres = _medya(film)
        yield _kayit(
            film, film_dir, olcu=olcu, name=baslik, ad=baslik, tur="film",
            seed=gb.tam_sayi(senaryo.get("tohum")), video_url=adres, mp4_url=adres, has_mp4=True, is_film=True,
            sahne_sayisi=gb.tam_sayi(durum.get("toplam_sahne"), 1) or len(sahneler) or None,
            sahne_anlari=_sahne_anlari(durum.get("rapor")),
            ek_surumler=_ek_surumler(film_dir.glob(f"{film.stem}_*fps.mp4"), film), **ortak)

    for klasor in film_dir.glob("sahne_*"):
        m = re.fullmatch(r"sahne_(\d+)", klasor.name)
        if not m:
            continue
        no = int(m.group(1))
        sahne = sahneler[no - 1] if 0 < no <= len(sahneler) else {}
        cekim = gb.json_sozluk(klasor / "cekim.json")  # the take in the film; its prompt and seed can differ
        tohum = next((t for t in (gb.tam_sayi(k.get("tohum")) for k in (cekim, sahne, senaryo)) if t is not None), None)
        ad = f"{baslik}, sahne {no}"
        kayit = _klip_kaydi(
            klasor, olaylar, prompt=str(cekim.get("istem") or "").strip() or gb.metin_oku(klasor / "istem.txt")
            or str(sahne.get("istem") or "").strip(), seed=tohum, name=ad, ad=ad, tur="sahne", sahne_no=no,
            sahne_adi=str(sahne.get("ad") or "").strip(), **ortak)
        if kayit:
            yield kayit


def _cikti_kaydi(mp4: Path, **alanlar) -> dict | None:
    """A stitched film or a post-processed copy. A file without a readable index is still being written."""
    olcu = gb.onbellekli(mp4, gb.mp4_olc)
    if not olcu:
        return None
    adres = _medya(mp4)
    return _kayit(mp4, mp4, olcu=olcu, name=alanlar["ad"], video_url=adres, mp4_url=adres, has_mp4=True, **alanlar)


def _alt_klasorler(kok: Path) -> list[Path]:
    try:
        return [p for p in kok.iterdir() if p.is_dir()]
    except OSError:
        return []


def tek_uretimler() -> list[Path]:
    """Folders directly under runs/ that the gallery shows; "Bütün üretimleri sil" used to leave them there."""
    return [k for k in _alt_klasorler(srv.RUNS_DIR) if k.name not in ATLANAN_KLASORLER and k.name != "yedek" and not k.is_symlink()
            and ((k / "video.avi").is_file() or _foto_kaydi(k))]


def _taranacaklar(olaylar: dict):
    """(function, arguments) for every place that can hold a gallery item."""
    isler = [k for k in _alt_klasorler(srv.RUNS_DIR) if k.name not in ATLANAN_KLASORLER]
    for klasor in [*isler, *_alt_klasorler(srv.JOBS_DIR), *_alt_klasorler(srv.MCP_JOBS_DIR)]:
        yield lambda k=klasor: [_klip_kaydi(k, olaylar) or _foto_kaydi(k)]
    for film_dir in _alt_klasorler(srv.FILM_JOBS_DIR):
        if film_dir.name.startswith("film_"):
            yield lambda f=film_dir: list(_film_kayitlari(f, olaylar))
    for mp4 in sorted(srv.MONTAJ_DIR.glob("*.mp4")):
        if not re.search(r"_\d+fps$", mp4.stem):
            yield lambda m=mp4: [_cikti_kaydi(m, ad="Birleştirilmiş film", tur="film", kaynak="montaj", is_film=True,
                                             ek_surumler=_ek_surumler(m.parent.glob(f"{m.stem}_*fps.mp4"), m))]
    for mp4 in sorted(srv.ENHANCE_DIR.glob("*.mp4")):
        kaynak, ad = CIKTI_TURLERI.get(mp4.name.split("_", 1)[0], CIKTI_TURLERI["enhanced"])
        yield lambda m=mp4, k=kaynak, a=ad: [_cikti_kaydi(m, ad=a, kaynak=k)]


def galeri_kayitlari() -> list[dict]:
    olaylar = gb.onbellekli(srv.OLAYLAR_FILE, gb.olay_kapilari) or {}
    runs = []
    for uret in _taranacaklar(olaylar):
        try:
            runs.extend([k for k in uret() if k])
        except OSError:  # the folder went away or is locked
            continue
        except Exception:  # one broken record must not empty the gallery
            traceback.print_exc()
    runs.sort(key=lambda r: (r["_sira"], r.get("sahne_no") or 0, r["anahtar"]), reverse=True)
    for r in runs:
        del r["_sira"]
    return runs


# ---------------------------------------------------------------------------
# Small images
# ---------------------------------------------------------------------------
def _cv2_kare(dosya: Path, foto: bool):
    """A frame that shows something: the first one, or a later one when the video opens in the dark."""
    import cv2  # type: ignore
    import numpy as np  # type: ignore

    if foto:
        return cv2.imdecode(np.frombuffer(dosya.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
    cap = cv2.VideoCapture(str(dosya))
    try:
        ilk = None
        toplam = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        for no in (0, 24, 60, toplam // 2):
            if no and no >= toplam:
                continue
            if no:
                cap.set(cv2.CAP_PROP_POS_FRAMES, no)
            ok, kare = cap.read()
            if not ok or kare is None:
                break
            ilk = kare if ilk is None else ilk
            if float(kare.mean()) >= KARANLIK_ESIK:
                return kare
        return ilk
    finally:
        cap.release()


def _kucuk_resim_cv2(dosya: Path, hedef: Path, foto: bool) -> bool:
    try:
        import cv2  # type: ignore
        kare = _cv2_kare(dosya, foto)
        if kare is None:
            return False
        boy, en = kare.shape[:2]
        oran = KUCUK_RESIM_KENARI / max(en, boy)
        if oran < 1:
            kare = cv2.resize(kare, (max(1, round(en * oran)), max(1, round(boy * oran))), interpolation=cv2.INTER_AREA)
        ok, tampon = cv2.imencode(".jpg", kare, [int(cv2.IMWRITE_JPEG_QUALITY), 84])
        if ok:
            hedef.write_bytes(tampon.tobytes())
        return bool(ok)
    except Exception:  # cv2 missing, broken or unable to read this codec: ffmpeg is tried next
        return False


def _kucuk_resim_ffmpeg(dosya: Path, hedef: Path, foto: bool) -> bool:
    ffmpeg = srv.find_ffmpeg()
    if not ffmpeg:
        return False
    k = KUCUK_RESIM_KENARI
    kucult = f"scale=w='min({k},iw)':h='min({k},ih)':force_original_aspect_ratio=decrease"
    # The first frame that is not almost black; a video that is dark throughout gives its first frame.
    aydinlik = "blackframe=amount=0:threshold=32,metadata=select:key=lavfi.blackframe.pblack:value=92:function=less"
    for vf in ([] if foto else [f"{aydinlik},{kucult}"]) + [kucult]:
        try:
            subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(dosya), "-vf", vf, "-frames:v", "1", "-q:v", "4", str(hedef)],
                           capture_output=True, timeout=20, check=False, creationflags=srv.CF)
        except (OSError, subprocess.SubprocessError):
            return False
        if hedef.is_file() and hedef.stat().st_size:
            return True
    return False


def kucuk_resim(dosya: Path) -> Path | None:
    """The cached JPEG (longest side 640) for a video or photo; made on first use."""
    klasor = srv.RUNS_DIR / ".thumbs"
    klasor.mkdir(parents=True, exist_ok=True)
    st = dosya.stat()
    ozet = hashlib.sha256(f"{dosya.resolve()}|{st.st_mtime_ns}|{st.st_size}|{KUCUK_RESIM_KENARI}".encode("utf-8")).hexdigest()[:24]
    hedef = klasor / f"{ozet}.jpg"
    if hedef.is_file() and hedef.stat().st_size:
        return hedef
    foto = dosya.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".bmp")
    gecici = klasor / f"{ozet}_{uuid.uuid4().hex[:8]}.gecici.jpg"
    try:
        if not (_kucuk_resim_cv2(dosya, gecici, foto) or _kucuk_resim_ffmpeg(dosya, gecici, foto)):
            return None
        gecici.replace(hedef)
    finally:
        gecici.unlink(missing_ok=True)
    return hedef


class GalleryRoutesMixin:
    """Mixed into studio.server.StudioRequestHandler; the routers call these methods."""

    def handle_get_runs(self):
        runs = galeri_kayitlari()
        self.send_json({"runs": runs, "count": len(runs)})

    def handle_get_video_thumb(self, query_str: str):
        qs = urllib.parse.parse_qs(query_str or "")
        raw_path = (qs.get("path") or [""])[0].strip()
        if not raw_path:
            self.send_error_json("Dosya yolu yazılmamış", 400)
            return
        dosya = srv.resolve_media_path(raw_path, [srv.RUNS_DIR, srv.GIRDI_DIR])
        if not dosya or not dosya.is_file():
            self.send_error_json("Video bulunamadı", 404)
            return
        try:
            resim = kucuk_resim(dosya)
            veri = resim.read_bytes() if resim else b""
        except OSError:
            veri = b""
        if not veri:
            self.send_error_json("Ön izleme karesi çıkarılamadı", 500)
            return
        self.send_response(200)
        self.send_security_headers()
        self.send_header("Content-Type", "image/jpeg")
        self.send_header("Content-Length", str(len(veri)))
        self.send_header("Cache-Control", "public, max-age=86400")
        self.end_headers()
        self.wfile.write(veri)
