"""Dizi sesi testleri icin gercek HTTP sunuculu Studio: gecici kok klasor, gercek FFmpeg; internet ve ekran karti yok.

Ses ve dudak ortamlari gercek sanal Python ortamlaridir (venv), yalniz torch, chatterbox, transformers, soundfile ve
MuseTalk'in cikarim betigi sahtedir: gercek scripts/ses_uret.py ve mcp/musetalk_runner.py alt surec olarak calisir.
Sahte Chatterbox bir sinus tonu "soyler": frekansi ses orneginden olcer, suresi hece sayisina gore degisir.

    with DiziStudyosu() as s:
        b = s.bolum_kur({1: [("deniz", "Merhaba kaptan.")]})
        s.seslendir(b)
"""

import atexit
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import venv
import wave
from array import array
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import studio.server as srv  # noqa: E402
from studio import series_manager  # noqa: E402

FFMPEG = srv.find_ffmpeg()
try:
    import numpy
except ImportError:
    numpy = None
HAZIR = bool(FFMPEG and numpy)
NEDEN = "FFmpeg ve numpy gerekli"
W, H, FPS, KARE = 160, 96, 24, 66
_KLIPLER = Path(tempfile.mkdtemp(prefix="vt_dizi_klipleri_"))      # ayni klip ve film her testte yeniden kodlanmasin
atexit.register(shutil.rmtree, _KLIPLER, ignore_errors=True)

_TORCH = """
import numpy as np, types
tohum = [0]
def manual_seed(t): tohum[0] = int(t)
class no_grad:
    def __enter__(self): return self
    def __exit__(self, *_): return False
cuda = types.SimpleNamespace(is_available=lambda: False, empty_cache=lambda: None)
class Dizi:
    def __init__(self, a): self.a = np.asarray(a, dtype=np.float32)
    squeeze = detach = cpu = lambda self, *_: self
    def numpy(self): return self.a
def konus(metin, f0, sr):
    import os, re, time
    if os.environ.get("SAHTE_SES_BEKLE"): time.sleep(float(os.environ["SAHTE_SES_BEKLE"]))
    with open(os.environ["SAHTE_SES_GUNLUK"], "a", encoding="utf-8") as g: g.write(metin.strip() + chr(10))
    if "patla" in metin.lower(): raise ValueError("sahte satir hatasi")
    t = np.arange(int(sr * len(re.findall("[aeıioöuü]", metin.lower())) / 5.6)) / sr
    return Dizi(np.concatenate([np.zeros(sr // 4), 0.4 * np.sin(2 * np.pi * f0 * t), np.zeros(sr // 4)]))
"""
_CHATTERBOX = """
import os, types, wave, torch, numpy as np
class ChatterboxMultilingualTTS:
    sr = 24000
    def __init__(self): self.conds = types.SimpleNamespace(f0=150.0)
    @classmethod
    def from_pretrained(cls, device):
        if os.environ.get("SAHTE_MODEL_YOK"): raise OSError("couldn't connect to huggingface.co")
        return cls()
    def prepare_conditionals(self, yol, exaggeration=0.5):
        w = wave.open(yol, "rb"); a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float)
        yuksek = np.abs(a) > 0.2 * np.abs(a).max(); ilk, son = np.flatnonzero(yuksek)[[0, -1]]
        a = a[ilk:son]; self.conds = types.SimpleNamespace(f0=((a[:-1] < 0) & (a[1:] >= 0)).sum() / (len(a) / w.getframerate()))
    def generate(self, text, language_id, exaggeration=0.5, cfg_weight=0.5): return torch.konus(text, self.conds.f0, self.sr)
"""
_TRANSFORMERS = """
import types, torch
class AutoTokenizer:
    @classmethod
    def from_pretrained(cls, ad): return lambda metin, return_tensors=None: type("G", (dict,), {"to": lambda s, d: s})(metin=metin)
class VitsModel:
    config = types.SimpleNamespace(sampling_rate=16000)
    @classmethod
    def from_pretrained(cls, ad): return cls()
    def to(self, d): return self
    def eval(self): return self
    def __call__(self, metin): return types.SimpleNamespace(waveform=torch.konus(metin, 220.0, 16000))
"""
_SOUNDFILE = """
import wave, numpy as np
def write(yol, a, sr, subtype=None):
    with wave.open(str(yol), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((np.clip(a, -1, 1) * 32767).astype("<i2").tobytes())
"""
# Sesin suresi kadar kare uretir, agzin yerine koyu bir kutu cizer. SAHTE_YUZ=yok: gercek betikteki gibi hata yazip gecer.
_MUSETALK = """
import argparse, os, re, subprocess, time, wave
from pathlib import Path
p = argparse.ArgumentParser()
for a in ("inference_config", "result_dir", "version", "ffmpeg_path", "fps"): p.add_argument("--" + a)
o, _ = p.parse_known_args()
metin = Path(o.inference_config).read_text(encoding="utf-8")
klasor = Path(o.result_dir) / o.version; klasor.mkdir(parents=True, exist_ok=True)
for v, a in re.findall(r'video_path: "(.*?)"[^"]*audio_path: "(.*?)"', metin):
    time.sleep(float(os.environ.get("SAHTE_DUDAK_BEKLE", "0")))
    if os.environ.get("SAHTE_YUZ") == "yok":
        print("Error occurred during processing: division by zero", flush=True); continue
    w = wave.open(a, "rb"); n = int(w.getnframes() / w.getframerate() * int(o.fps)); w.close()
    cikti = klasor / f"{Path(v).stem}_{Path(a).stem}.mp4"
    subprocess.run([str(Path(o.ffmpeg_path) / "ffmpeg"), "-y", "-v", "error", "-i", v, "-i", a, "-vf",
                    "drawbox=x=iw*0.4:y=ih*0.5:w=iw*0.2:h=ih*0.2:color=black:t=fill", "-frames:v", str(n), "-c:v", "libx264",
                    "-crf", "18", "-c:a", "aac", str(cikti)], check=True)
    print(f"Results saved to {cikti}", flush=True)
"""


BIRLESTIR = srv.otomatik_film.klipleri_birlestir


def hizli_birlestir(klipler, cikti, rapor=None, **_) -> bool:
    """Film birlestirmenin yerine gecer (kendi testleri test_film_birlestir.py dosyasinda): hangi klipler verildiyse onlari yazar."""
    Path(cikti).write_text("\n".join(map(str, klipler)), encoding="utf-8")
    rapor.update({"sure_sn": 1.0})
    return True


def ff(*arg: object) -> None:
    subprocess.run([FFMPEG, "-y", "-v", "error", "-nostdin", *map(str, arg)], check=True, timeout=120)


def ozet(yol: Path) -> str:
    return hashlib.sha256(Path(yol).read_bytes()).hexdigest()


def klip_yaz(yol: Path, kare: int = KARE, tohum: int = 1) -> None:
    """Motorun ciktisi gibi AVI: MJPEG goruntu, 48 kHz stereo PCM ortam sesi."""
    yol.parent.mkdir(parents=True, exist_ok=True)
    kopya = _KLIPLER / f"{kare}_{tohum}.avi"
    if kopya.is_file():
        shutil.copy2(kopya, yol)
        return
    sn = kare / FPS
    ff("-f", "lavfi", "-i", f"testsrc2=size={W}x{H}:rate={FPS}:duration={sn},hue=h={tohum * 40}", "-f", "lavfi", "-i",
       f"anoisesrc=color=pink:amplitude=0.05:seed={tohum}:sample_rate=48000:duration={sn}", "-frames:v", kare, "-c:v", "mjpeg", "-q:v", 2,
       "-c:a", "pcm_s16le", "-ac", 2, yol)
    shutil.copy2(yol, kopya)


def kare_sayisi(yol: Path) -> int:
    r = subprocess.run([FFMPEG, "-v", "error", "-stats", "-i", str(yol), "-map", "0:v:0", "-f", "null", "-"], capture_output=True, text=True)
    return int(r.stderr.rsplit("frame=", 1)[1].split()[0])


def wav(yol: Path) -> tuple[array, int]:
    with wave.open(str(yol), "rb") as w:
        a, kanal = array("h", w.readframes(w.getnframes())), w.getnchannels()
        return a[::kanal], w.getframerate()


def ton(ornekler, hiz: int, f: float) -> float:
    """Verilen frekansin genligi (Goertzel)."""
    k = 2 * math.cos(2 * math.pi * f / hiz)
    s1 = s2 = 0.0
    for x in ornekler:
        s1, s2 = x + k * s1 - s2, s1
    return 2 * math.sqrt(max(0.0, s1 * s1 + s2 * s2 - k * s1 * s2)) / max(1, len(ornekler))


def frekans(yol: Path) -> float:
    a, hiz = wav(yol)
    esik = 0.2 * max(map(abs, a))
    dolu = [i for i, x in enumerate(a) if abs(x) > esik]
    b = a[dolu[0]:dolu[-1]]
    return sum(1 for x, y in zip(b, b[1:]) if x < 0 <= y) / (len(b) / hiz)


class DiziStudyosu:
    def __init__(self):
        self.kok = Path(tempfile.mkdtemp(prefix="vt_dizi_studyosu_"))
        runs = self.kok / "runs"
        self.gunluk = self.kok / "soylenenler.txt"
        klasorler = {"RUNS_DIR": runs, "JOBS_DIR": runs / "studio_jobs", "MCP_JOBS_DIR": runs / "mcp_jobs", "FILM_JOBS_DIR": runs / "film_jobs",
                     "SERIES_DIR": runs / "series", "GIRDI_DIR": self.kok / "girdi"}
        for k in klasorler.values():
            k.mkdir(parents=True, exist_ok=True)
        self._ortam_kur()
        self._yamalar = [mock.patch.object(srv, ad, k) for ad, k in klasorler.items()] + [
            mock.patch.object(srv, "ROOT", self.kok),
            mock.patch.object(srv, "DUR_FILE", self.kok / "DUR"),
            mock.patch.object(srv, "GPU_LOCK_FILE", runs / "gpu.kilit"),
            mock.patch.object(srv, "QUEUE_FILE", runs / "queue.json"),
            mock.patch.object(srv, "_job_queue", []),
            mock.patch.object(srv, "_active_film_id", None),
            mock.patch.object(srv, "_active_film_thread", None),
            mock.patch.object(srv, "clean_system_memory"),
            mock.patch.object(srv.otomatik_film, "klipleri_birlestir", hizli_birlestir),
            mock.patch.object(srv, "find_ffmpeg", return_value=FFMPEG),
            mock.patch.object(srv, "_is_gpu_postprocess_busy", return_value=False),
            mock.patch.object(srv.StudioRequestHandler, "log_message"),
            mock.patch.dict(os.environ, {"SAHTE_SES_GUNLUK": str(self.gunluk), "PATH": f"{Path(FFMPEG).parent}{os.pathsep}{os.environ['PATH']}"}),
        ]

    def _ortam_kur(self) -> None:
        (self.kok / "scripts").mkdir()
        shutil.copy2(ROOT / "scripts" / "ses_uret.py", self.kok / "scripts")
        mt = self.kok / "toolchain" / "MuseTalk"
        for klasor in (self.kok / ".venv", mt / ".venv"):
            venv.EnvBuilder(with_pip=False, symlinks=os.name != "nt").create(klasor)
        paketler = next(p for d in ("Lib/site-packages", "lib/python*/site-packages") for p in (self.kok / ".venv").glob(d))
        for ad, kaynak in (("torch", _TORCH), ("chatterbox", ""), ("transformers", _TRANSFORMERS)):
            (paketler / ad).mkdir()
            (paketler / ad / "__init__.py").write_text(kaynak, encoding="utf-8")
        (paketler / "chatterbox" / "mtl_tts.py").write_text(_CHATTERBOX, encoding="utf-8")
        (paketler / "soundfile.py").write_text(_SOUNDFILE, encoding="utf-8")
        (paketler / "numpy_yolu.pth").write_text(str(Path(numpy.__file__).resolve().parents[1]), encoding="utf-8")
        (mt / "scripts").mkdir()
        (mt / "scripts" / "__init__.py").write_text("", encoding="utf-8")
        (mt / "scripts" / "inference.py").write_text(_MUSETALK, encoding="utf-8")
        from studio import series_voice_lips
        for model in series_voice_lips.musetalk().check_status(self.kok)["models"]:
            yol = mt / "models" / model
            yol.parent.mkdir(parents=True, exist_ok=True)
            yol.write_bytes(b"x")

    def __enter__(self):
        for y in self._yamalar:
            y.start()
        self._sunucu = srv.ThreadedHTTPServer(("127.0.0.1", 0), srv.StudioRequestHandler)
        self.adres = f"http://127.0.0.1:{self._sunucu.server_address[1]}"
        threading.Thread(target=self._sunucu.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        return self

    def __exit__(self, *_):
        from studio import series_voice_job
        series_voice_job.iptal_et()
        self.bekle(lambda: srv.surec.mesgul_bilgisi() is None)
        self._sunucu.shutdown()
        self._sunucu.server_close()
        for y in reversed(self._yamalar):
            y.stop()
        shutil.rmtree(self.kok, ignore_errors=True)

    # --- istekler ------------------------------------------------------------
    def _iste(self, istek) -> tuple[int, dict]:
        try:
            with urllib.request.urlopen(istek, timeout=60) as y:
                return y.status, json.loads(y.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode("utf-8"))

    def get(self, yol: str, **sorgu) -> tuple[int, dict]:
        return self._iste(f"{self.adres}{yol}?{urllib.parse.urlencode(sorgu)}")

    def post(self, yol: str, **govde) -> tuple[int, dict]:
        return self._iste(urllib.request.Request(self.adres + yol, json.dumps(govde).encode("utf-8"), {"Content-Type": "application/json"}))

    def bekle(self, kosul, sn: float = 60.0):
        son = time.monotonic() + sn
        while time.monotonic() < son:
            sonuc = kosul()
            if sonuc:
                return sonuc
            time.sleep(0.03)
        raise AssertionError("Beklenen durum olusmadi")

    # --- dizi ----------------------------------------------------------------
    def bolum_kur(self, replikler: dict[int, list[tuple[str, str]]], turler=("metin", "zincir", "kesme"), sesler=("dogal", "kalin")) -> dict:
        """Filmi hazir bir bolum: {"series_id", "episode_no"}; karakterler "deniz" ve "kaptan". replikler: {sahne: [(karakter, metin)]}."""
        dizi = series_manager.create_series(srv.SERIES_DIR, title="Fener")
        sid = dizi["series_id"]
        for no, (kimlik, ad) in enumerate((("deniz", "Deniz"), ("kaptan", "Kaptan"))):
            series_manager.upsert_cast_asset(srv.SERIES_DIR, sid, "character", ad, "lighthouse keeper", asset_id=kimlik)
            if no < len(sesler):
                self.ses_ver(sid, kimlik, perde=sesler[no])
        sahneler = [{"name": f"Sahne {n}", "prompt": f"scene {n}, sea", "baglanti": t, "frames": KARE,
                     "replikler": [{"karakter_id": k, "metin": m} for k, m in replikler.get(n, [])]} for n, t in enumerate(turler, start=1)]
        dizi = series_manager.save_episode_draft(srv.SERIES_DIR, sid, 1, title="Gece", scenes=sahneler)
        film_id = f"film_test_{sid[-6:]}"
        dizi["episodes"][0]["film_id"] = film_id
        series_manager.save_series(srv.SERIES_DIR, dizi)
        film = srv.FILM_JOBS_DIR / film_id
        film.mkdir()
        for n in range(1, len(turler) + 1):
            klip_yaz(film / f"sahne_{n}" / "video.avi", tohum=n)
        senaryo = {"baslik": "Fener - Gece", "genislik": W, "yukseklik": H, "fps": FPS, "tohum": 1, "baslik_karti": {"baslik": "Fener", "alt_baslik": "Gece"},
                   "sahneler": [{"sahne": n, "ad": s["name"], "istem": s["prompt"], "kare": KARE, "baglanti": s["baglanti"]} for n, s in enumerate(sahneler, start=1)]}
        (film / "senaryo.json").write_text(json.dumps(senaryo, ensure_ascii=False), encoding="utf-8")
        (film / "film_durum.json").write_text(json.dumps({"film_id": film_id, "durum": "tamamlandi"}), encoding="utf-8")
        birlesik = _KLIPLER / f"{'_'.join(turler)}.mp4"
        assert birlesik.is_file() or BIRLESTIR(
            [film / f"sahne_{n}" / "video.avi" for n in range(1, len(turler) + 1)], birlesik, baglanti_turleri=list(turler), genislik=W, yukseklik=H,
            baslik_karti=senaryo["baslik_karti"])
        shutil.copy2(birlesik, film / f"{film_id}_birlesik.mp4")
        return {"series_id": sid, "episode_no": 1}

    def ses_ver(self, sid: str, karakter: str, **ses) -> tuple[int, dict]:
        return self.post("/api/series/cast/voice", series_id=sid, asset_id=karakter, ses=ses)

    def replik_yaz(self, bolum: dict, sahne: int, *satirlar: tuple[str, str], **ek) -> tuple[int, dict]:
        return self.post("/api/series/episode/dialogue", **bolum, sahne=sahne, replikler=[{"karakter_id": k, "metin": m} for k, m in satirlar], **ek)

    def durum(self, bolum: dict) -> dict:
        kod, y = self.get("/api/series/episode/voice_status", **bolum)
        assert kod == 200, y
        return y

    def basla(self, bolum: dict, **secenek) -> dict:
        kod, y = self.post("/api/series/episode/voice_start", **bolum, **secenek)
        assert kod == 200, y
        return y

    def bitene_kadar(self, bolum: dict) -> dict:
        return self.bekle(lambda: (d := self.durum(bolum))["durum"] != "calisiyor" and d)

    def seslendir(self, bolum: dict, **secenek) -> dict:
        self.basla(bolum, **secenek)
        return self.bitene_kadar(bolum)

    def film(self, bolum: dict) -> Path:
        return srv.FILM_JOBS_DIR / series_manager.get_series(srv.SERIES_DIR, bolum["series_id"])["episodes"][0]["film_id"]

    def dosya(self, adres: str) -> Path:
        """/media/... adresinin diskteki dosyasi."""
        return self.kok / urllib.parse.unquote(adres.split("?")[0].removeprefix("/media/"))

    def soylenenler(self) -> list[str]:
        return self.gunluk.read_text(encoding="utf-8").splitlines() if self.gunluk.is_file() else []
