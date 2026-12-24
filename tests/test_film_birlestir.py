#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_film_birlestir.py: ses eşitleme, erime, senkron ve başlık kartı (scripts/film_birlestir.py, film_ses.py).

Bütün klipler sentetiktir. Ses düzeyi modülün kendi ölçümüyle değil, FFmpeg `loudnorm` çözümlemesiyle
bağımsız olarak doğrulanır; kareler ve işaret sesi bitmiş dosyadan okunur.
"""

import array
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import film_birlestir as fb
import film_ses as fs

FF, FP = shutil.which("ffmpeg"), shutil.which("ffprobe")
G, Y, FPS = 160, 96, 24
PEMBE = "anoisesrc=r=48000:c=pink:a=0.25:seed=7"


def calis(*arg) -> subprocess.CompletedProcess:
    r = subprocess.run([str(a) for a in arg], stdin=subprocess.DEVNULL, capture_output=True)
    if r.returncode:
        raise AssertionError(r.stderr.decode("utf-8", "replace")[-800:])
    return r


def duzey(yol, bas=0.0, son=1e6) -> tuple[float, float]:
    """(LUFS, dBTP): loudnorm'un çözümleme geçişi; film_ses'in ebur128 ölçümünden bağımsız."""
    e = calis(FF, "-hide_banner", "-nostats", "-i", yol, "-map", "0:a:0", "-af",
              f"atrim=start={bas}:end={son},loudnorm=print_format=json", "-f", "null", "-").stderr.decode("utf-8", "replace")
    d = json.loads(re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", e).group(0))
    return float(d["input_i"]), float(d["input_tp"])


def akislar(yol) -> dict:
    r = calis(FP, "-v", "error", "-count_frames", "-show_entries",
              "stream=codec_type,nb_read_frames,duration,r_frame_rate,avg_frame_rate,pix_fmt,width,height,sample_rate", "-of", "json", yol)
    return {a["codec_type"]: a for a in json.loads(r.stdout)["streams"]}


def kareler(yol) -> list[bytes]:
    ham = calis(FF, "-v", "error", "-i", yol, "-map", "0:v:0", "-vf", "scale=8:8", "-pix_fmt", "gray", "-f", "rawvideo", "-").stdout
    return [ham[i:i + 64] for i in range(0, len(ham), 64)]


def kare_parlakligi(yol) -> list[float]:
    return [sum(k) / 64 for k in kareler(yol)]


def ornekler(yol) -> array.array:
    x = array.array("f")
    x.frombytes(calis(FF, "-v", "error", "-i", yol, "-map", "0:a:0", "-ac", "1", "-f", "f32le", "-").stdout)
    return x


@unittest.skipUnless(FF and FP, "ffmpeg/ffprobe kurulu değil")
class TestBirlestirme(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.k = Path(tempfile.mkdtemp(prefix="vt_birleştir ğüş "))
        kaynak = cls.k / "pembe.wav"
        calis(FF, "-v", "error", "-y", "-f", "lavfi", "-i", PEMBE, "-t", "4", "-ac", "2", "-c:a", "pcm_f32le", kaynak)
        cls.pembe, cls.pembe_lufs = kaynak, duzey(kaynak)[0]

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.k, ignore_errors=True)

    def klip(self, ad, kare, lufs=None, renk="testsrc2", boyut=(G, Y), hiz=FPS, sessiz=False):
        """MJPEG + PCM AVI (motorun çıktı biçimi). lufs None ve sessiz değilse ses akışı yoktur."""
        yol, sn = self.k / f"{ad}.avi", kare / hiz
        kaynak = f"testsrc2=s={boyut[0]}x{boyut[1]}:r={hiz}" if renk == "testsrc2" else f"color=c={renk}:s={boyut[0]}x{boyut[1]}:r={hiz}"
        komut = [FF, "-v", "error", "-y", "-f", "lavfi", "-i", kaynak]
        ses = []
        if sessiz:
            komut += ["-f", "lavfi", "-t", sn, "-i", "anullsrc=r=48000:cl=stereo"]
            ses = ["-c:a", "pcm_s16le"]
        elif lufs is not None:
            komut += ["-i", self.pembe]
            ses = ["-af", f"volume={lufs - self.pembe_lufs:.3f}dB,atrim=end={sn}", "-c:a", "pcm_s16le"]
        calis(*komut, "-frames:v", kare, "-c:v", "mjpeg", "-q:v", "3", "-pix_fmt", "yuvj420p", *ses, yol)
        return yol

    def isaretli(self, ad, kare, im, ek_sn=0.0):
        """Siyah klip; `im` karesi beyaz ve aynı anda 1 kHz ses. Ses akışı görüntüden ek_sn kadar uzun/kısa."""
        yol = self.k / f"{ad}.avi"
        calis(FF, "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=black:s={G}x{Y}:r={FPS}", "-f", "lavfi", "-i",
              f"aevalsrc='if(between(t,{im}/24,{im + 1}/24),0.5*sin(2*PI*1000*(t-{im}/24)),0)':s=48000:c=mono",
              "-vf", f"drawbox=enable='eq(n,{im})':color=white:t=fill", "-frames:v", kare, "-c:v", "mjpeg", "-pix_fmt", "yuvj420p",
              "-t", kare / FPS + max(0.0, ek_sn), "-af", f"atrim=end={kare / FPS + ek_sn}", "-c:a", "pcm_s16le", yol)
        return yol

    def birlestir(self, klipler, turler, **kw):
        cikti, rapor = self.k / "film.mp4", {}
        self.assertTrue(fb.klipleri_birlestir(klipler, cikti, turler, genislik=G, yukseklik=Y, rapor=rapor, **kw), rapor.get("hata"))
        json.dumps(rapor, allow_nan=False)
        ham = cikti.read_bytes()
        self.assertLess(ham.find(b"moov"), ham.find(b"mdat"), "+faststart: film inmeden oynamaya başlamalı")
        a = akislar(cikti)
        self.assertEqual(int(a["video"]["nb_read_frames"]), rapor["kare"])
        self.assertEqual((a["video"]["r_frame_rate"], a["video"]["avg_frame_rate"], a["video"]["pix_fmt"]), ("24/1", "24/1", "yuv420p"))
        if "audio" in a:
            self.assertEqual(a["audio"]["sample_rate"], "48000")
            self.assertLessEqual(abs(float(a["audio"]["duration"]) - float(a["video"]["duration"])), 1 / FPS)
        return cikti, rapor, a

    def test_ses_esitleme_olcumu(self):
        kl = [self.klip("s18", 72, -18), self.klip("s35", 72, -35), self.klip("s58", 72, -58)]
        film, r, _ = self.birlestir(kl, ["metin", "kesme", "kesme"])
        for s, once in zip(r["sahneler"], (-18, -35, -58)):
            self.assertAlmostEqual(s["once_lufs"], once, delta=0.4)
            bagimsiz = duzey(film, s["bas_sn"] + 0.05, s["son_sn"] - 0.05)[0]
            self.assertAlmostEqual(s["sonra_lufs"], bagimsiz, delta=0.6)
            self.assertAlmostEqual(s["sonra_lufs"], s["once_lufs"] + s["kazanc_db"], delta=0.8)
        yuksek, kisik, ortam = (s["sonra_lufs"] for s in r["sahneler"])
        self.assertLess(yuksek - kisik, 6)  # 17 LU'luk fark duyulur olmaktan çıkar
        self.assertLess(r["sahneler"][2]["kazanc_db"], 15.1)  # 40 dB değil: ortam sesi ortamda kalır
        self.assertLess(ortam, -40)
        i, tp = duzey(film)
        self.assertAlmostEqual(i, fs.HEDEF_LUFS, delta=0.7)
        self.assertAlmostEqual(r["film_lufs"], i, delta=0.3)
        self.assertLessEqual(tp, fs.TEPE_SINIRI)
        _, kapali, _ = self.birlestir(kl, ["metin", "kesme", "kesme"], ses_esitle=False)
        self.assertIsNone(kapali["hedef_lufs"])
        self.assertAlmostEqual(duzey(film, 0.05, 2.95)[0], -18, delta=0.6)

    def test_kare_sayisi_ve_senkron(self):
        # Ses akışı görüntüden uzun ya da kısa: eski sürümde fark her klipte birikip sesi kaydırıyordu.
        kl = [self.isaretli(f"i{i}", k, im, e) for i, (k, im, e) in enumerate([(30, 12, 0.06), (24, 14, 0.06), (36, 20, -0.05), (24, 11, 0.06), (30, 18, 0)])]
        kart = {"baslik": "Dizi", "alt_baslik": "Bölüm"}
        for turler, ek, beklenen_kare, isaret in (
            (["metin", "kesme", "kesme", "kesme", "kesme"], {}, 144, [12, 44, 74, 101, 132]),
            (["metin", "zincir", "zincir", "zincir", "zincir"], {}, 140, [12, 43, 72, 98, 128]),
            (["metin", "erime", "zincir", "kesme", "erime"], {"baslik_karti": kart}, 60 + 144 - 8 - 1 - 8, [72, 96, 125, 152, 175]),
            (["metin", "erime", "erime", "kesme", "kesme"], {"trim_mask": [True, True, False, True, False]}, 141 - 14, [11, 35, 58, 84, 115]),
        ):
            with self.subTest(turler=turler):
                film, r, _ = self.birlestir(kl, turler, ses_esitle=False, erime_sn=0.5, **ek)
                self.assertEqual(r["kare"], beklenen_kare)
                self.assertAlmostEqual(r["sure_sn"], beklenen_kare / FPS, places=2)
                p = kare_parlakligi(film)
                beyaz = [i for i in range(len(p)) if p[i] > 200]
                self.assertEqual([b for b in beyaz if b >= 60 * bool(r["baslik_sn"])], isaret)
                x, sesler, i = ornekler(film), [], 0
                while i < len(x):
                    if abs(x[i]) > 0.1:
                        sesler.append(i / 2000)
                        i += 4000
                    i += 1
                self.assertEqual(len(sesler), len(isaret))
                for s, b in zip(sesler, isaret):
                    self.assertLess(abs(s - b), 0.1, "ses işareti beyaz kareyle aynı anda olmalı")

    def test_erimede_iki_goruntu_karisir(self):
        kl = [self.klip("koyu", 48, -20, "0x202020"), self.klip("acik", 48, -26, "0xd0d0d0")]
        with mock.patch.object(fs, "KOMUT_SINIRI", 0):  # çok sahneli filmdeki gibi süzgeç metni dosyadan okunur
            film, r, _ = self.birlestir(kl, ["metin", "erime"], erime_sn=0.5)
        self.assertEqual((r["kare"], r["erimeler"]), (84, [{"sahne": 2, "sn": 0.5}]))
        p = kare_parlakligi(film)
        a, b = p[30], p[60]
        self.assertGreater(b - a, 120)
        self.assertAlmostEqual(p[42], (a + b) / 2, delta=6)
        orta = kareler(film)[42]
        self.assertLess(max(orta) - min(orta), 8, "ortadaki karenin her yerinde iki görüntü birden olmalı (silme değil, erime)")
        self.assertTrue(all(y2 >= y1 - 1 for y1, y2 in zip(p[34:50], p[35:51])), "parlaklık kesintisiz yükselmeli")
        self.assertAlmostEqual(p[35], a, delta=2)
        self.assertAlmostEqual(p[48], b, delta=2)

    def test_kisa_klipler_ve_ardisik_erime(self):
        self.assertEqual(fb.erime_kareleri([209, 192, 56, 5, 22, 22, 56], ["metin"] + ["erime"] * 6, 24), [0, 18, 18, 0, 0, 7, 7])
        self.assertEqual(fb.erime_kareleri([56, 56], ["metin", "erime"], 24, 0), [0, 0])
        kl = [self.klip("k22", 22, -20), self.klip("k5", 5, -24), self.klip("k22b", 22, -28), self.klip("k22c", 22, -22)]
        _, r, _ = self.birlestir(kl, ["metin", "erime", "erime", "erime"], erime_sn=1.0)
        self.assertEqual(r["kare"], 71 - 7)
        self.assertEqual([e["sn"] for e in r["erimeler"]], [0.0, 0.0, 0.292])
        self.assertAlmostEqual(r["sahneler"][1]["once_lufs"], -24, delta=1.5)  # 0,2 sn'lik sesin de ölçümü olur
        _, r, _ = self.birlestir(kl, ["metin", "zincir", "zincir", "zincir"])
        self.assertEqual(r["kare"], 71 - 3)

    def test_sesli_sessiz_karisim(self):
        kl = [self.klip("sesli", 48, -24), self.klip("akissiz", 48), self.klip("dijital", 48, sessiz=True), self.klip("sesli2", 48, -24)]
        for k in kl:  # ffprobe'suz yedek yol aynı bilgiyi verir
            a, b = fs.klip_bilgisi(k, FPS, FP, FF), fs.klip_bilgisi(k, FPS, None, FF)
            self.assertEqual((a["kare"], a["sesli"]), (b["kare"], b["sesli"]))
        film, r, a = self.birlestir(kl, ["metin", "kesme", "erime", "zincir"], erime_sn=0.5)
        self.assertIn("audio", a)
        self.assertEqual([s["once_lufs"] is None for s in r["sahneler"]], [False, True, True, False])
        self.assertTrue(r["sahneler"][1]["not"] and r["sahneler"][2]["not"])
        x = ornekler(film)
        self.assertLess(max(abs(v) for v in x[int(2.2 * 48000):int(5.3 * 48000)]), 0.001)
        self.assertGreater(max(abs(v) for v in x[int(5.7 * 48000):int(7.2 * 48000)]), 0.05)
        _, r, a = self.birlestir([kl[1], kl[1]], ["metin", "erime"])
        self.assertNotIn("audio", a)
        self.assertFalse(r["sesli"])
        _, r, _ = self.birlestir([kl[2], kl[2]], ["metin", "kesme"])
        self.assertIsNone(r["film_lufs"])

    def test_tepe_siniri_ve_pompalama(self):
        """Sert vuruşlar sınırın altında kalır; vuruş dışındaki kazanç sahne boyunca aynıdır."""
        yol = self.k / "vurus.avi"
        calis(FF, "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s={G}x{Y}:r=24", "-i", self.pembe, "-f", "lavfi", "-i",
              "aevalsrc='0.8*exp(-60*mod(t,1))*sin(2*PI*180*mod(t,1))':s=48000", "-filter_complex",
              f"[1:a]volume={-32 - self.pembe_lufs:.2f}dB[a];[2:a]aformat=channel_layouts=stereo[b];[a][b]amix=2:normalize=0:duration=shortest[s]",
              "-map", "0:v", "-map", "[s]", "-frames:v", 96, "-c:v", "mjpeg", "-pix_fmt", "yuvj420p", "-c:a", "pcm_s16le", yol)
        film, r, _ = self.birlestir([yol, self.klip("duz", 48, -20)], ["metin", "kesme"])
        self.assertLessEqual(duzey(film)[1], fs.TEPE_SINIRI)
        self.assertAlmostEqual(r["sahneler"][1]["sonra_lufs"], -16, delta=2.5)  # vuruşlu sahne filmin geri kalanını kısmaz
        g, c = ornekler(yol), ornekler(film)
        kazanc = []
        for i in range(4):  # her vuruştan sonraki sakin yarım saniye
            a, b = int((i + 0.4) * 48000), int((i + 0.9) * 48000)
            kazanc.append(10 * math.log10(sum(v * v for v in c[a:b]) / sum(v * v for v in g[a:b])))
        self.assertLess(max(kazanc) - min(kazanc), 0.5)
        self.assertAlmostEqual(kazanc[0], r["sahneler"][0]["kazanc_db"], delta=0.6)

    def test_kesimde_tik_yok(self):
        def ton(ad, faz):
            yol = self.k / f"{ad}.avi"
            calis(FF, "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s={G}x{Y}:r=24", "-f", "lavfi", "-t", 1, "-i",
                  f"aevalsrc=0.4*sin(2*PI*100*t+{faz}):s=48000", "-frames:v", 24, "-c:v", "mjpeg", "-pix_fmt", "yuvj420p", "-c:a", "pcm_s16le", yol)
            return yol
        kl = [ton("t1", 1.2), ton("t2", -1.4)]
        for tur in ("kesme", "zincir"):
            film, _, _ = self.birlestir(kl, ["metin", tur], ses_esitle=False)
            x = ornekler(film)
            kivrim = [abs(x[i + 1] - 2 * x[i] + x[i - 1]) for i in range(1, len(x) - 1)]
            self.assertLess(max(kivrim[47000:49000]), 4 * max(kivrim[20000:40000]), f"{tur}: birleşme yerinde tık var")

    def test_hatada_eski_film_kalir(self):
        klasor = self.k / "hata"
        klasor.mkdir()
        hedef = klasor / "film.mp4"
        hedef.write_bytes(b"eski film")
        bozuk = self.k / "bozuk.avi"
        bozuk.write_bytes(b"RIFF" + b"\0" * 5000)
        iyi = self.klip("iyi", 24, -20)
        with mock.patch.object(fb, "log_yaz") as gunluk:
            r = {}
            self.assertFalse(fb.klipleri_birlestir([iyi, bozuk], hedef, rapor=r))
            self.assertIn("2. klip", r["hata"])
            r = {}
            self.assertFalse(fb.klipleri_birlestir([iyi, iyi], hedef, rapor=r, onayar="yok-boyle-ayar"))
            self.assertIn("FFmpeg", r["hata"])
            self.assertEqual(gunluk.call_count, 2)
        self.assertEqual((hedef.read_bytes(), [p.name for p in klasor.iterdir()]), (b"eski film", ["film.mp4"]))

    def test_baslik_karti(self):
        def piksel(png):
            return calis(FF, "-v", "error", "-i", png, "-pix_fmt", "rgb24", "-f", "rawvideo", "-").stdout
        iki, tek = self.k / "iki.png", self.k / "tek.png"
        self.assertTrue(fb.baslik_karti_png_olustur("Sisli Liman", "Kayıp Mektup (ÇŞĞİÖÜ ı)", iki, 640, 384))
        self.assertTrue(fb.baslik_karti_png_olustur("", "Kayıp Mektup (ÇŞĞİÖÜ ı)", tek, 640, 384))
        self.assertNotEqual(piksel(iki), piksel(tek))
        self.assertFalse(fb.baslik_karti_png_olustur("", " ", self.k / "bos.png"))
        b = piksel(iki)
        self.assertEqual(b[:3], b"\0\0\0")
        self.assertTrue(all(abs(b[i] - b[i + 1]) <= 2 and abs(b[i] - b[i + 2]) <= 2 for i in range(0, len(b), 3 * 7)), "kart nötr olmalı")
        if fb._yazi_tipi(True):
            self.assertTrue(fb._kart_ffmpeg("Dizi: 'Adı' %{n}", "İlk, bölüm\\1", self.k / "yedek.png", 640, 384))
            self.assertGreater(max(piksel(self.k / "yedek.png")), 200)
        # Mini Dizi kartı {"baslik", "alt_baslik"} gönderir; dizi adı görünmeli.
        for anahtar in ("baslik", "ust_baslik"):
            with mock.patch.object(fb, "baslik_karti_png_olustur", return_value=False) as ciz:
                self.assertTrue(fb.klipleri_birlestir([self.klip("kisa", 12)], self.k / "k.mp4", genislik=G, yukseklik=Y,
                                                      baslik_karti={anahtar: "Sisli Liman", "alt_baslik": "Kayıp Mektup"}))
            self.assertEqual(ciz.call_args.args[:2], ("Sisli Liman", "Kayıp Mektup"))

    def test_oran_korunur_ve_elle_montaj(self):
        import studio.server as srv
        kare = self.klip("kare_oran", 24, -20, "white", boyut=(128, 128), hiz=30)
        genis = self.klip("genis", 24, -26, "white", boyut=(160, 96))
        cikti, r = self.k / "montaj" / "film.mp4", {}
        sonuc = srv.stitch_video_clips([kare, genis], cikti, ses_esitle=True, gecis="kesme", rapor=r)
        self.assertEqual(sonuc, (True, cikti, None))
        a = akislar(cikti)["video"]
        self.assertEqual((a["width"], a["height"], a["nb_read_frames"]), (1280, 720, "43"))  # 24 kare, 30 fps = 0,8 sn = 19 kare
        ham = calis(FF, "-v", "error", "-i", cikti, "-vf", "select='eq(n,5)+eq(n,30)',crop=1280:2:0:360", "-vsync", "0",
                    "-pix_fmt", "gray", "-f", "rawvideo", "-").stdout
        for i, beklenen in enumerate((720, 1200)):
            satir = ham[i * 2560:i * 2560 + 1280]
            self.assertAlmostEqual(sum(1 for v in satir if v > 128), beklenen, delta=4)
        self.assertEqual(len(r["sahneler"]), 2)
        self.assertEqual(srv.stitch_video_clips([kare], cikti)[0], False)


class TestKazanc(unittest.TestCase):
    @staticmethod
    def olcum(lufs, tp=None, bas=None, son=None):
        return {"lufs": lufs, "tp": lufs + 12 if tp is None else tp, "bas": lufs if bas is None else bas,
                "son": lufs if son is None else son, "bloklar": [(0.4 + i / 10, lufs) for i in range(76)]}

    def test_sinirlar(self):
        self.assertEqual(fs.yukseltme_siniri(-30), fs.YUKSELTME_SINIRI)
        self.assertEqual(fs.yukseltme_siniri(-60), fs.ORTAM_SINIRI)
        duzeyler = [-5, -14, -18, -26, -34, -41, -50, -58, -66]
        k, _, _ = fs.kazanc_hesapla([self.olcum(d) for d in duzeyler], [False] * 9)
        sonra = [d + g for d, g in zip(duzeyler, k)]
        self.assertEqual(sonra, sorted(sonra, reverse=True), "sessiz sahne gürültülü sahneyi geçemez")
        self.assertLessEqual(max(k), fs.YUKSELTME_SINIRI + fs.FILM_SINIRI)
        self.assertLessEqual(k[7], fs.ORTAM_SINIRI + fs.FILM_SINIRI)

    def test_sessiz_ve_olculemeyen(self):
        sessiz = {"lufs": None, "tp": None, "bas": None, "son": None, "bloklar": [(0.4, -120.7)]}
        k, n, _ = fs.kazanc_hesapla([None, sessiz, self.olcum(-20)], [False, True, True])
        self.assertEqual(k[:2], [0.0, 0.0])
        self.assertAlmostEqual(-20 + k[2], fs.HEDEF_LUFS, delta=0.1)
        self.assertEqual(fs.kazanc_hesapla([sessiz], [False]), ([0.0], [""], None))

    def test_erimeye_giren_goruntu_sabit_kare_hizli(self):
        """FFmpeg 7.1'in gelistirme surumunde setpts'nin ciktisi degisken kare hizli sayilir ve xfade'i durdurur: bu
        surum kurulu olmasa da her erime girdisi setpts'den SONRA fps suzgecinden gecmelidir."""
        parca = {"giris": 0, "kare": 49, "atla": False, "erime": 0}
        for parcalar in ([parca, {**parca, "giris": 1, "erime": 12}],
                         [{**parca, "kart": True}, {**parca, "giris": 1, "erime": 12}, {**parca, "giris": 2}, {**parca, "giris": 3, "erime": 12}]):
            zincirler = fb._goruntu_grafigi(parcalar, 640, 384, 24).split(";")
            uretilen = {z[z.rindex("[") + 1:-1]: z for z in zincirler}
            erimeler = [z for z in zincirler if "xfade=" in z]
            self.assertTrue(erimeler)
            for z in erimeler:
                for etiket in z[1:z.index("]xfade")].split("]["):
                    self.assertGreater(uretilen[etiket].rfind("fps="), uretilen[etiket].rfind("setpts="), uretilen[etiket])

    def test_hatanin_nedeni_gosterilir(self):
        cikti = ("[Parsed_xfade_4 @ 0x7f51ac003980] The inputs needs to be a constant frame rate; current rate of 1/0 is invalid\n"
                 "[fc#0 @ 000002206af5ee40] Error reinitializing filters!\n"
                 "[vost#0:0/libx264 @ 0x55e6] [enc:libx264 @ 0x55e6] Could not open encoder before EOF\n")
        self.assertEqual(fs.hata_ozeti(cikti, -22), "Parsed_xfade_4: The inputs needs to be a constant frame rate; current rate of 1/0 is invalid")
        self.assertEqual(fs.hata_ozeti("", -5), "çıkış kodu -5")
        self.assertEqual(fs.hata_ozeti("zaman aşımı (300 sn)", -1), "zaman aşımı (300 sn)")

    def test_tepe_payi(self):
        k, n, _ = fs.kazanc_hesapla([self.olcum(-30, tp=-2)], [False])
        self.assertAlmostEqual(k[0], fs.TEPE_SINIRI + fs.SINIRLAYICI_PAYI + 2, places=2)
        self.assertTrue(n[0])

    def test_zincirde_yeni_sicrama_yaratilmaz(self):
        """Konuşmalı sahne −40'lık ortamla biter, devamı yalnız o ortamdır: ortam sesi geçişte patlamamalı."""
        konusma, ortam = self.olcum(-20, son=-40), self.olcum(-40)
        for sira in ([konusma, ortam], [self.olcum(-40), self.olcum(-20, bas=-40)]):
            kesme, _, _ = fs.kazanc_hesapla(sira, [False, False])
            zincir, _, _ = fs.kazanc_hesapla(sira, [False, True])
            self.assertGreater(abs(kesme[1] - kesme[0]), 10)
            self.assertLessEqual(abs(zincir[1] - zincir[0]), fs.ZINCIR_SICRAMA + 0.1)
        # Gerçekten kısık üretilmiş devam sahnesinde ise eşitleme serbesttir.
        k, _, _ = fs.kazanc_hesapla([self.olcum(-18), self.olcum(-33)], [False, True])
        self.assertLess(abs((-18 + k[0]) - (-33 + k[1])), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
