"""Galeri: GET /api/runs ve GET /api/video_thumb. Bilinmeyen değer uydurulmaz; kare, ölçü ve süre dosyanın
başlığından, denetim sonucu yalnız işin kendi günlüğünden okunur. Bütün veriler sentetiktir, motor gerekmez."""
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import studio.server as srv  # noqa: E402
from studio.sunucu import galeri_bilgi as gb  # noqa: E402
from studio.sunucu import rota_galeri  # noqa: E402

GECTI = "uret: {k} kare, 640x384, 1 asama, cikti X\nKAPI GECTI: kare={k} gurultu=0.53 orta_akis=0.71 pafta=X\nTAMAM 200 sn: X\n"
RED = ("uret: 124 kare, 640x384, 1 asama, cikti X\nKAPI RED: kare=124 (beklenen 124) gurultu=1.92 (<=1,5) orta_akis=0.40 (>0,05); "
       "gonderim gitmez; pafta=X\nKAPI RED: [VT-E-KAPI-RED] klip kabul edilmez, karar kullanicinindir\n")


def avi(kare=124, fps=24, en=640, boy=384) -> bytes:
    avih = struct.pack("<14I", round(1_000_000 / fps), 0, 0, 0, kare, 0, 2, 0, en, boy, 0, 0, 0, 0)
    return b"RIFF" + struct.pack("<I", 4096) + b"AVI LIST" + struct.pack("<I", 192) + b"hdrlavih" + struct.pack("<I", 56) + avih + b"\0" * 900


def kutu(ad: bytes, govde: bytes) -> bytes:
    return struct.pack(">I", len(govde) + 8) + ad + govde


def mp4(kare=240, fps=24, en=640, boy=384, sesli=True) -> bytes:
    def iz(tur, genislik, yukseklik, ornek):
        tkhd = kutu(b"tkhd", b"\0" * 76 + struct.pack(">II", genislik << 16, yukseklik << 16))
        mdhd = kutu(b"mdhd", struct.pack(">IIIII", 0, 0, 0, 12288, round(kare / fps * 12288)) + b"\0" * 4)
        hdlr = kutu(b"hdlr", b"\0" * 8 + tur + b"\0" * 12)
        stbl = kutu(b"stbl", kutu(b"stsz", struct.pack(">III", 0, 0, ornek)))
        return kutu(b"trak", tkhd + kutu(b"mdia", mdhd + hdlr + kutu(b"minf", stbl)))
    izler = (iz(b"soun", 0, 0, 999) if sesli else b"") + iz(b"vide", en, boy, kare)
    return kutu(b"ftyp", b"isom" + b"\0" * 4) + kutu(b"mdat", b"\0" * 64) + kutu(b"moov", kutu(b"mvhd", b"\0" * 100) + izler)


def png(en=1344, boy=768) -> bytes:
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", en, boy) + b"\x08\x02\0\0\0" + b"\0" * 64


class Kok(unittest.TestCase):
    def setUp(self):
        self.kok = Path(tempfile.mkdtemp(prefix="galeri_test_"))
        self.addCleanup(shutil.rmtree, self.kok, ignore_errors=True)
        runs = self.kok / "runs"
        yerler = {
            "ROOT": self.kok, "RUNS_DIR": runs, "JOBS_DIR": runs / "studio_jobs", "MCP_JOBS_DIR": runs / "mcp_jobs",
            "FILM_JOBS_DIR": runs / "film_jobs", "MONTAJ_DIR": runs / "montaj", "ENHANCE_DIR": runs / "enhanced",
            "GIRDI_DIR": self.kok / "girdi", "OLAYLAR_FILE": runs / "olaylar.txt",
        }
        for ad, yol in yerler.items():
            if ad.endswith("_DIR"):
                yol.mkdir(parents=True, exist_ok=True)
            yama = mock.patch.object(srv, ad, yol)
            yama.start()
            self.addCleanup(yama.stop)
        self.runs = runs

    def is_yaz(self, ad, video=None, gunluk="", **job):
        klasor = self.runs / ad
        klasor.mkdir(parents=True)
        if video is not None:
            (klasor / "video.avi").write_bytes(video)
        if job:
            (klasor / "job.json").write_text(json.dumps(job, ensure_ascii=False), encoding="utf-8")
        if gunluk:
            (klasor / "log.txt").write_text(gunluk, encoding="utf-8")
        return klasor

    def liste(self):
        yanitlar = []

        class Istek(rota_galeri.GalleryRoutesMixin):
            def send_json(self, veri, status=200):
                yanitlar.append(json.loads(json.dumps(veri)))
        Istek().handle_get_runs()
        self.assertEqual(yanitlar[0]["count"], len(yanitlar[0]["runs"]))
        return yanitlar[0]["runs"]

    def tek(self, **kosul):
        bulunan = [r for r in self.liste() if all(r.get(k) == v for k, v in kosul.items())]
        self.assertEqual(len(bulunan), 1, kosul)
        return bulunan[0]


class BaslikTesti(unittest.TestCase):
    def olc(self, islev, veri):
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d) / "x"
            yol.write_bytes(veri)
            return islev(yol)

    def test_avi(self):
        self.assertEqual(self.olc(gb.avi_olc, avi(141, 24, 384, 640)), {"kare": 141, "fps": 24, "sure": 5.88, "en": 384, "boy": 640})
        self.assertEqual(self.olc(gb.avi_olc, avi(120, 12))["sure"], 10.0)
        self.assertIsNone(self.olc(gb.avi_olc, avi(0))["kare"])

    def test_mp4_goruntu_izini_okur(self):
        self.assertEqual(self.olc(gb.mp4_olc, mp4(600, 60, 1920, 1080)), {"kare": 600, "fps": 60, "sure": 10.0, "en": 1920, "boy": 1080})

    def test_bozuk_dosya_bos_doner(self):
        for veri in (b"", b"RIFF", b"\0" * 400, mp4()[:90], b"RIFF\0\0\0\0AVI LIST", kutu(b"moov", b"\0\0\0\x05trak")):
            self.assertEqual(self.olc(gb.avi_olc, veri), {})
            self.assertEqual(self.olc(gb.mp4_olc, veri), {})

    def test_kapi_satirlari(self):
        self.assertEqual(gb.kapi_oku(RED), {"sonuc": "RED", "gurultu": 1.92, "akis": 0.4})
        self.assertEqual(gb.kapi_oku("KAPI GECTI: kare=192 gurultu=0.80 (<=1,5) orta_akis=2.10\n")["akis"], 2.1)
        self.assertEqual(gb.kapi_oku("VIDEO URETILDI ama KAPI CALISMADI [VT-E-PY]")["sonuc"], "CALISMADI")
        self.assertEqual(gb.kapi_oku("6/6 - 14.77s/it")["sonuc"], None)


class GaleriTesti(Kok):
    def test_tekil_video(self):
        self.is_yaz("studio_jobs/20260101-000000-aaaaaa", avi(), GECTI.format(k=124), prompt="  Kıyıda  yürüyen   bir kedi, akşam  ",
                    frames=999, seed=7, fps=24)
        r = self.tek(id="20260101-000000-aaaaaa")
        self.assertEqual((r["ad"], r["tur"], r["kaynak"]), ("Kıyıda yürüyen bir kedi, akşam", "video", "uretim"))
        self.assertEqual((r["frames"], r["fps"], r["duration_s"], r["width"], r["height"], r["seed"]), (124, 24, 5.17, 640, 384, 7))
        self.assertEqual((r["gate_status"], r["gate_noise"], r["gate_flow"]), ("GECTI", 0.53, 0.71))
        self.assertEqual(r["anahtar"], "studio_jobs/20260101-000000-aaaaaa")
        self.assertEqual((r["has_mp4"], r["mp4_url"], r["pafta_url"]), (False, None, None))

    def test_bilinmeyen_deger_uydurulmaz(self):
        self.is_yaz("eski_kosu", b"\0" * 2000)
        r = self.tek(id="eski_kosu")
        for alan in ("frames", "seed", "duration_s", "width", "height", "gate_status", "gate_noise", "gate_flow"):
            self.assertIsNone(r[alan], alan)
        self.assertEqual((r["ad"], r["prompt"]), ("Adsız video", ""))

    def test_rastgele_tohum_bilinmiyor_sayilir(self):
        self.is_yaz("studio_jobs/a", avi(), prompt="x", seed=-1)
        self.assertIsNone(self.tek(id="a")["seed"])

    def test_denetim_baska_isten_alinmaz(self):
        self.is_yaz("studio_jobs/gecen", avi())
        self.is_yaz("studio_jobs/kalan", avi(), RED)
        (self.runs / "olaylar.txt").write_text(
            "10:00:00 | KAPI RED: kare=124 gurultu=9 orta_akis=9 pafta=C:\\VT\\runs\\studio_jobs\\baska\\pafta_video.png\n"
            "10:05:00 | KAPI GECTI: kare=124 gurultu=0.5 orta_akis=0.6 pafta=C:\\VT\\runs\\studio_jobs\\gecen\\pafta_video.png\n", encoding="utf-8")
        self.assertEqual((self.tek(id="gecen")["gate_status"], self.tek(id="gecen")["gate_noise"]), ("GECTI", 0.5))
        self.assertEqual((self.tek(id="kalan")["gate_status"], self.tek(id="kalan")["gate_noise"]), ("RED", 1.92))

    def test_powershell_utf16_gunlugu(self):
        klasor = self.is_yaz("studio_jobs/u", avi())
        (klasor / "log.txt").write_bytes(b"\xff\xfe" + RED.encode("utf-16-le"))
        self.assertEqual(self.tek(id="u")["gate_status"], "RED")

    def test_eskimis_mp4_verilmez(self):
        klasor = self.is_yaz("studio_jobs/m", avi())
        (klasor / "video.mp4").write_bytes(mp4())
        self.assertTrue(self.tek(id="m")["has_mp4"])
        eski = time.time() - 500
        os.utime(klasor / "video.mp4", (eski, eski))
        self.assertEqual((self.tek(id="m")["has_mp4"], self.tek(id="m")["mp4_url"]), (False, None))

    def test_akici_surumler(self):
        klasor = self.is_yaz("studio_jobs/f", avi())
        for fps in (120, 60):
            (klasor / f"video_{fps}fps.mp4").write_bytes(mp4(60, fps))
        self.assertEqual([s["fps"] for s in self.tek(id="f")["ek_surumler"]], [60, 120])

    def test_foto(self):
        klasor = self.is_yaz("studio_jobs/foto", prompt="Eski bir liman", seed=3, photo_model="realvis_xl")
        for i in (0, 1, 10, 2):
            (klasor / f"photo_{i}.png").write_bytes(png())
        r = self.tek(id="foto")
        self.assertEqual((r["ad"], r["tur"], r["is_photo"], r["width"], r["height"]), ("Eski bir liman", "foto", True, 1344, 768))
        self.assertEqual([u.rsplit("_", 1)[1] for u in r["photo_urls"]], ["0.png", "1.png", "2.png", "10.png"])
        self.assertEqual((r["gate_status"], r["gate_noise"]), (None, None))
        self.assertEqual(r["photo_model"], "RealVisXL V5.0 (SDXL)")

    def test_film_ve_sahneleri(self):
        film = self.runs / "film_jobs" / "film_1"
        film.mkdir()
        sahneler = [{"sahne": n, "ad": f"Ad {n}", "istem": f"istem {n}", "kare": 192, "tohum": 50 + n} for n in range(1, 11)]
        (film / "senaryo.json").write_text(json.dumps({"baslik": "Deneme Filmi", "tohum": 42, "sahneler": sahneler}), encoding="utf-8")
        (film / "film_durum.json").write_text(json.dumps({
            "baslik": "Deneme Filmi", "durum": "tamamlandi", "toplam_sahne": 10, "birlesik_film": "runs/film_jobs/film_1/film_1_birlesik.mp4",
            "rapor": {"sahneler": [{"no": 1, "bas_sn": 0.0, "son_sn": 8.0, "not": ""}]}}), encoding="utf-8")
        (film / "film_1_birlesik.mp4").write_bytes(mp4(1920))
        for n in (1, 2, 10):
            self.is_yaz(f"film_jobs/film_1/sahne_{n}", avi(192), GECTI.format(k=192))
        (film / "sahne_2" / "cekim.json").write_text(json.dumps({"no": 3, "istem": "yeni istem", "tohum": 900}), encoding="utf-8")
        self.is_yaz("film_jobs/film_1/sahne_2/cekimler/1", avi(192))

        f = self.tek(tur="film")
        self.assertEqual((f["ad"], f["name"], f["is_film"], f["frames"], f["duration_s"], f["sahne_sayisi"]), ("Deneme Filmi", "Deneme Filmi", True, 1920, 80.0, 10))
        self.assertEqual((f["gate_status"], f["gate_noise"], f["gate_flow"], f["prompt"], f["pafta_url"]), (None, None, None, "", None))
        self.assertEqual(f["sahne_anlari"], [{"no": 1, "bas_sn": 0.0, "son_sn": 8.0}])
        self.assertEqual(sorted(r["sahne_no"] for r in self.liste() if r["tur"] == "sahne"), [1, 2, 10])
        s = self.tek(sahne_no=2)
        self.assertEqual((s["ad"], s["film_id"], s["sahne_adi"], s["prompt"], s["seed"]), ("Deneme Filmi, sahne 2", "film_1", "Ad 2", "yeni istem", 900))
        self.assertEqual(self.tek(sahne_no=10)["seed"], 60)

    def test_birlestirilen_ve_islenen_videolar(self):
        for yol, veri in (("montaj/film_20260101_000000_aaaaaa.mp4", mp4()), ("enhanced/enhanced_1.mp4", mp4(600, 60, 1920, 1080)),
                          ("enhanced/edited_1.mp4", mp4()), ("enhanced/voiced_1.mp4", mp4()), ("enhanced/edited_bos.mp4", b"")):
            (self.runs / yol).write_bytes(veri)
        self.assertEqual({r["anahtar"]: (r["tur"], r["kaynak"]) for r in self.liste()}, {
            "montaj/film_20260101_000000_aaaaaa.mp4": ("film", "montaj"), "enhanced/enhanced_1.mp4": ("video", "iyilestirme"),
            "enhanced/edited_1.mp4": ("video", "duzenleme"), "enhanced/voiced_1.mp4": ("video", "seslendirme")})
        self.assertEqual((self.tek(id="enhanced_1")["fps"], self.tek(id="enhanced_1")["height"]), (60, 1080))

    def test_adlarda_emoji_yok_anahtarlar_benzersiz(self):
        for film in ("film_a", "film_b"):
            for n in (1, 2):
                self.is_yaz(f"film_jobs/{film}/sahne_{n}", avi())
        self.is_yaz("studio_jobs/v", avi(), prompt="x")
        runs = self.liste()
        self.assertEqual(len({r["anahtar"] for r in runs}), 5)
        self.assertNotRegex("".join(f"{r['name']}{r['ad']}{r['gate_status']}" for r in runs), r"[\U0001F000-\U0001FAFF\u2600-\u27BF]")

    def test_yeni_eskiye_siralanir(self):
        for i, ad in enumerate(("a", "b", "c")):
            yol = self.is_yaz(f"studio_jobs/{ad}", avi()) / "video.avi"
            os.utime(yol, (1_700_000_000 + i * 60,) * 2)
        self.assertEqual([r["id"] for r in self.liste()], ["c", "b", "a"])


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg yok")
class KucukResimTesti(Kok):
    def video(self, suzgec, ad="v.mp4"):
        yol = self.runs / ad
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", suzgec, "-pix_fmt", "yuv420p", str(yol)], check=True)
        return yol

    def olc(self, resim):
        cikti = subprocess.run(["ffmpeg", "-v", "error", "-i", str(resim), "-vf", "scale=1:1", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                               capture_output=True, check=True).stdout
        bilgi = subprocess.run(["ffmpeg", "-i", str(resim)], capture_output=True).stderr.decode()
        return cikti[0], bilgi

    def test_kucultur_ve_onbellege_alir(self):
        yol = self.video("color=c=white:s=1920x1080:d=0.5:r=24")
        resim = rota_galeri.kucuk_resim(yol)
        self.assertIn("640x360", self.olc(resim)[1])
        self.assertEqual(rota_galeri.kucuk_resim(yol), resim)
        self.assertEqual(len(list((self.runs / ".thumbs").iterdir())), 1)

    def test_siyah_acilisi_atlar(self):
        yol = self.video("color=c=black:s=640x384:d=0.6:r=24[a];color=c=white:s=640x384:d=2:r=24[b];[a][b]concat")
        self.assertGreater(self.olc(rota_galeri.kucuk_resim(yol))[0], 150)

    def test_bastan_sona_karanlik_video_ilk_kareyi_verir(self):
        self.assertIsNotNone(rota_galeri.kucuk_resim(self.video("color=c=black:s=320x192:d=0.5:r=24")))

    def test_foto(self):
        yol = self.runs / "p.png"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=white:s=768x1344", "-frames:v", "1", str(yol)], check=True)
        self.assertIn("366x640", self.olc(rota_galeri.kucuk_resim(yol))[1])

    def test_bozuk_dosya(self):
        yol = self.runs / "x.mp4"
        yol.write_bytes(b"bozuk")
        self.assertIsNone(rota_galeri.kucuk_resim(yol))
        self.assertEqual(list((self.runs / ".thumbs").iterdir()), [])


if __name__ == "__main__":
    unittest.main()
