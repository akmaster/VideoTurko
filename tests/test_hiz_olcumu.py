"""Kart hiz olcumu: karar kurallari (scripts/hiz_olc.py) ve /api/speed/* rotalari (studio/sunucu/hiz_olcumu.py).
GPU, motor ve model gerekmez: sahte nvidia-smi ve sahte powershell.exe. uret.ps1 / uret.sh tarafi: tests/test_hiz_ayari.py

python -B -m unittest tests/test_hiz_olcumu.py -v"""
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
import studio.server as srv  # noqa: E402
from test_hiz_ayari import KART, SAHTE_SMI, kok_kur, yaz  # noqa: E402

import hiz_ayari  # noqa: E402
import hiz_olc  # noqa: E402

SC = Path(__file__).resolve().parents[1] / "scripts"
try:
    import cv2  # noqa: F401
    import numpy as np
except ImportError:
    cv2 = np = None
BASH = shutil.which("bash") if sys.platform != "win32" else None

# uret.ps1 yerine gecer: "bekle" dosyasi durdukca surer, DUR dosyasiyla durur, her kosuda ayni videoyu yazar.
SAHTE_PS = r"""#!/usr/bin/env bash
cikti=""; while [[ $# -gt 0 ]]; do [[ "$1" == "-Cikti" ]] && cikti="$2"; shift; done
echo "$VT_HIZ_AYARI" >> "$VT_ROOT/verilen_ayarlar.txt"
echo "uret: 192 kare, 640x384, 1 asama, cikti $cikti"
while [[ -e "$VT_ROOT/bekle" ]]; do [[ -e "$VT_ROOT/DUR" ]] && { echo "DURDU (DUR dosyasi)"; exit 2; }; sleep 0.05; done
te=76.40; [[ "$VT_HIZ_AYARI" == *te=gpu* ]] && te=21.30
printf '[I] get_learned_condition completed, taking %ss\n[I] sampling completed, taking 159.00s\n[I] generate_video completed in 273.40s\n' "$te" > "${cikti%/*}/ham_out_video_a1.txt"
head -c 4096 /dev/zero > "$cikti"
echo "KAPI GECTI: kare=192 gurultu=0.53 orta_akis=0.54 pafta=x"
"""
AYNI = {"birebir": False, "ssim": 0.97, "ssim_min": 0.95, "ssim_bolge": 0.93, "psnr": 36.0}
FARKLI = {"birebir": False, "ssim": 0.61, "ssim_min": 0.52, "ssim_bolge": 0.31, "psnr": 17.0}


def kosu(toplam, metin=76.4, ornekleme=159.0, goruntu=AYNI, **ek):
    return {"sonuc": "tamam", "kod": 0, "toplam_sn": toplam, "metin_sn": metin, "ornekleme_sn": ornekleme, "kapi": "GECTI",
            "gurultu": 0.5, "bellek_mb": 7507, "goruntu": goruntu, "klasor": "x", **ek}


class Karar(unittest.TestCase):
    """Bu kartin uc gercek olcumunden: varsayilan 295 sn, bunun 76 sn'si istem, 159 sn'si goruntu hesabi."""

    def durum(self, k, *varsayilanlar):
        return hiz_olc.satir_degerlendir(list(varsayilanlar) or [kosu(295)], k)[0]

    def test_kazanc_olcum_oynamasindan_buyuk_olmali(self):
        self.assertEqual(self.durum(kosu(225)), "uygun")
        self.assertEqual(self.durum(kosu(285)), "yavas")                       # %3: gurultu olabilir
        self.assertEqual(self.durum(kosu(270)), "uygun")
        self.assertEqual(self.durum(kosu(270), kosu(300), kosu(280)), "yavas")  # ayni ayar 20 sn oynadi
        self.assertEqual(self.durum(kosu(310)), "yavas")

    def test_hizli_olsa_da_onerilmeyenler(self):
        self.assertEqual(self.durum(kosu(225, goruntu=FARKLI)), "farkli")
        self.assertEqual(self.durum(kosu(225, goruntu={**AYNI, "ssim_bolge": 0.45})), "farkli")   # tek nesnenin yeri degisti
        self.assertEqual(self.durum(kosu(225, gurultu=0.7)), "basarisiz")
        for sonuc in ("bellek", "kapi", "uzun", "hata"):
            self.assertEqual(self.durum(kosu(40, sonuc=sonuc)), "basarisiz")
        self.assertEqual(hiz_olc.sec([kosu(295)], {"te_gpu": kosu(225, goruntu=FARKLI)}), (None, None))

    def test_en_hizli_uygun_aday_secilir(self):
        ad, kazanc = hiz_olc.sec([kosu(295)], {"te_gpu_butce": kosu(236), "te_gpu": kosu(245), "cekirdek": kosu(200, goruntu=FARKLI)})
        self.assertEqual((ad, kazanc), ("te_gpu_butce", 20.0))

    def sira(self, sonuclar, cekirdek=8):
        """Kosulan adaylar, sirasiyla."""
        liste, kosular, atlanan, sira = hiz_ayari.adaylar(cekirdek), {}, {}, []
        while a := hiz_olc.siradaki(liste, [kosu(295)], kosular, atlanan):
            sira.append(a["aday"])
            kosular[a["aday"]] = sonuclar[a["aday"]]
        self.assertEqual(len(sira) + len(atlanan), len(liste))      # her aday ya kosuldu ya da nedeniyle atlandi
        return sira

    def test_kazanamayacak_aday_hic_kosulmaz(self):
        hizli = {"te_gpu_butce": kosu(225, metin=21.3, ornekleme=146)}
        self.assertEqual(self.sira(hizli), ["te_gpu_butce"])
        sigmadi = {"te_gpu_butce": kosu(40, sonuc="bellek"), "te_gpu": kosu(239, metin=21.3)}
        self.assertEqual(self.sira(sigmadi), ["te_gpu_butce", "te_gpu"])
        # kartta okuma hic calismiyor: islemcide daha cok cekirdek denenir
        ikisi = {**sigmadi, "te_gpu": kosu(40, sonuc="bellek"), "cekirdek_butce": kosu(245, metin=40), "cekirdek": kosu(255, metin=40)}
        self.assertEqual(self.sira(ikisi)[:3], ["te_gpu_butce", "te_gpu", "cekirdek_butce"])
        self.assertEqual(self.sira(sigmadi | {"te_gpu": kosu(40, sonuc="bellek")}, cekirdek=4), ["te_gpu_butce", "te_gpu"])

    def test_disaridan_durdurma_hata_sayilmaz(self):
        basladi = "uret: 192 kare, 640x384\n"
        self.assertTrue(hiz_olc.disaridan_durdu(2, basladi + "DURDU (DUR dosyasi)"))
        self.assertTrue(hiz_olc.disaridan_durdu(1, basladi))                                  # taskkill: neden yazamadan olur
        self.assertFalse(hiz_olc.disaridan_durdu(1, basladi + "[VT-E-VRAM] VRAM yetmedi"))
        self.assertFalse(hiz_olc.disaridan_durdu(1, "ParserError"))                           # hic baslamadi
        self.assertFalse(hiz_olc.disaridan_durdu(5, basladi + "KAPI RED"))

    def test_kosu_gunlugunden_okunanlar(self):
        with tempfile.TemporaryDirectory() as t:
            k = Path(t)
            yaz(k / "ham_out_video_a1.txt", "[I] get_learned_condition completed, taking 76638 ms\n"
                                            "[I] sampling completed, taking 159.21s\n[I] generate_video completed in 275.60s\n")
            (k / "log.txt").write_text("uret: 192 kare\nVRAM tepe (nvidia-smi): tepe 7507 / toplam 8192 MiB\nKAPI GECTI: kare=192 gurultu=0.53 orta_akis=0.54\n", encoding="utf-16")
            yaz(k / "video.avi", "x")
            d = hiz_olc.kosu_sonucu(k, 0, 294.6)
            self.assertEqual((d["sonuc"], d["metin_sn"], d["ornekleme_sn"], d["toplam_sn"]), ("tamam", 76.6, 159.2, 294.6))
            self.assertEqual((d["kapi"], d["gurultu"], d["bellek_mb"]), ("GECTI", 0.53, 7507))
            yaz(k / "log.txt", "uret: 192 kare\n[VT-E-VRAM] VRAM yetmedi")
            self.assertEqual(hiz_olc.kosu_sonucu(k, 1, 40)["sonuc"], "bellek")

    @unittest.skipUnless(cv2, "cv2 yok")
    def test_goruntu_karsilastirmasi(self):
        def video(yol, kayma):
            w = cv2.VideoWriter(str(yol), cv2.VideoWriter_fourcc(*"MJPG"), 24, (320, 192))
            for i in range(8):
                kare = np.full((192, 320, 3), (90, 120, 80), np.uint8)
                cv2.circle(kare, (100 + 4 * i + kayma, 90), 30, (220, 230, 240), -1)
                cv2.rectangle(kare, (0, 150), (320, 192), (40, 60, 50), -1)
                w.write(kare)
            w.release()
            return yol
        with tempfile.TemporaryDirectory() as t:
            a, b, c = (video(Path(t) / f"{i}.avi", k) for i, k in enumerate((0, 0, 60)))
            self.assertTrue(hiz_olc.benzerlik(a, b)["birebir"])
            self.assertTrue(hiz_olc.ayni_goruntu({"goruntu": hiz_olc.benzerlik(a, b)}))
            self.assertFalse(hiz_olc.ayni_goruntu({"goruntu": hiz_olc.benzerlik(a, c)}))
            yaz(Path(t) / "bos.avi", "")
            self.assertFalse(hiz_olc.ayni_goruntu({"goruntu": hiz_olc.benzerlik(a, Path(t) / "bos.avi")}))


class HazirSonuclu(hiz_olc.Olcum):
    """uret.ps1 yerine hazir sonuclar: {aday: kosu ya da istisna}."""

    def __init__(self, kok, sonuclar):
        super().__init__(kok, 192, 295.0, threading.Event())
        self.sonuclar, self.sira, self.liste = sonuclar, [], hiz_ayari.adaylar(8)

    def onkosul(self):
        self.klasor.mkdir(parents=True)

    def isit(self, azami_sn=0):
        pass

    def _karsilastir(self, k):
        pass

    def kos(self, aday):
        ad = aday["aday"] if aday else "varsayilan"
        self.sira.append(ad)
        k = self.sonuclar[ad]
        k = k.pop(0) if isinstance(k, list) else k
        if isinstance(k, type):
            raise k
        return k


class ButunOlcum(unittest.TestCase):
    def olc(self, sonuclar):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        o = HazirSonuclu(Path(t.name), sonuclar)
        return o, lambda: hiz_ayari.json_oku(o.klasor / "olcum.json"), Path(t.name) / "runs" / "hiz_ayari.json"

    def test_onerir_ama_ayari_degistirmez(self):
        o, kayit, ayar = self.olc({"varsayilan": kosu(295), "te_gpu_butce": kosu(225, metin=21.3, ornekleme=146)})
        o.calistir()
        d = kayit()
        self.assertEqual((d["durum"], d["onerilen"], d["kazanc_yuzde"]), ("bitti", "te_gpu_butce", 23.7))
        self.assertEqual([a["durum"] for a in d["adaylar"]], ["uygun", "atlandi", "atlandi", "atlandi"])
        self.assertTrue(all(a["neden"] for a in d["adaylar"][1:]))
        self.assertFalse(ayar.exists())

    def test_kucuk_kazancta_varsayilan_yeniden_olculur(self):
        aday = kosu(272, metin=60, ornekleme=150)
        o, kayit, _ = self.olc({"varsayilan": [kosu(295), kosu(274)], **{a: aday for a in ("te_gpu_butce", "te_gpu", "cekirdek_butce", "cekirdek")}})
        o.calistir()
        self.assertEqual((o.sira[0], o.sira[-1]), ("varsayilan", "varsayilan"))
        self.assertIsNone(kayit()["onerilen"])      # ilk olcum yavas cikmis, kazanc yok

    def test_varsayilan_calismazsa_olculemez(self):
        o, kayit, _ = self.olc({"varsayilan": kosu(40, sonuc="bellek")})
        self.assertRaises(hiz_olc.Olculemedi, o.calistir)
        self.assertEqual(o.sira, ["varsayilan"])
        self.assertNotEqual(kayit()["durum"] if kayit() else "", "bitti")

    def test_kapidan_gecmeyen_deneme_baska_tohumla(self):
        o, kayit, _ = self.olc({"varsayilan": [kosu(295, sonuc="kapi"), kosu(295)], "te_gpu_butce": kosu(225, metin=21, ornekleme=146)})
        o.calistir()
        self.assertEqual((o.sira[:2], kayit()["tohum"]), (["varsayilan", "varsayilan"], hiz_olc.YEDEK_TOHUM))


class Rotalar(unittest.TestCase):
    """Gercek HTTP sunucusu, gecici kok klasor."""

    def setUp(self):
        t = tempfile.TemporaryDirectory(prefix="vt_hiz_")
        self.addCleanup(t.cleanup)
        self.kok = kok_kur(t.name)
        runs = self.kok / "runs"
        self.ayar = runs / "hiz_ayari.json"
        for ad in ("hiz_olc.py", "hiz_ayari.py"):
            yaz(self.kok / "scripts" / ad, (SC / ad).read_text(encoding="utf-8"))
        yaz(self.kok / "bin" / "powershell.exe", SAHTE_PS)
        for ad in ("nvidia-smi", "nvidia-smi.exe"):
            yaz(self.kok / "bin" / ad, SAHTE_SMI)
        self.kart = dict(KART)
        ortam = {"PATH": f"{self.kok / 'bin'}{os.pathsep}{os.environ['PATH']}", "VT_PYTHON": sys.executable}
        for y in (mock.patch.dict(os.environ, ortam), mock.patch.object(hiz_ayari, "kart_oku", lambda: self.kart),
                  mock.patch.object(srv.hiz_olcumu, "ORTAM_OMRU_SN", 0), mock.patch.object(srv, "find_ffmpeg", lambda: None),
                  mock.patch.object(srv, "ROOT", self.kok), mock.patch.object(srv, "RUNS_DIR", runs),
                  mock.patch.object(srv, "JOBS_DIR", runs / "studio_jobs"), mock.patch.object(srv, "MCP_JOBS_DIR", runs / "mcp_jobs"),
                  mock.patch.object(srv, "DUR_FILE", self.kok / "DUR"), mock.patch.object(srv, "GPU_LOCK_FILE", runs / "gpu.kilit"),
                  mock.patch.object(srv, "clean_system_memory"), mock.patch.object(srv.StudioRequestHandler, "log_message")):
            y.start()
            self.addCleanup(y.stop)
        sunucu = srv.ThreadedHTTPServer(("127.0.0.1", 0), srv.StudioRequestHandler)
        self.adres = f"http://127.0.0.1:{sunucu.server_address[1]}"
        threading.Thread(target=sunucu.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.addCleanup(sunucu.server_close)
        self.addCleanup(sunucu.shutdown)
        self.addCleanup(self.durdur)

    def durdur(self):
        srv.hiz_olcumu.durdur()
        self.bekle(lambda: srv.surec.mesgul_bilgisi() is None)

    def bekle(self, kosul, sn=30.0):
        son = time.monotonic() + sn
        while time.monotonic() < son:
            sonuc = kosul()
            if sonuc:
                return sonuc
            time.sleep(0.05)
        self.fail("Beklenen durum olusmadi")

    def iste(self, yol, govde=None):
        istek = urllib.request.Request(self.adres + yol, None if govde is None else json.dumps(govde).encode("utf-8"), {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(istek, timeout=30) as y:
                return y.status, json.loads(y.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def durum(self):
        kod, d = self.iste("/api/speed/status")
        self.assertEqual(kod, 200, d)
        return d

    def uygula(self, aday, **ek):
        return self.iste("/api/speed/apply", {"aday": aday, **ek})

    def olcum_yaz(self, tarih="20261220-140500", **ek):
        """Bitmis bir olcum: te_gpu_butce uygun, te_gpu farkli, cekirdek yavas."""
        satirlar = {"te_gpu_butce": ("uygun", ""), "te_gpu": ("farkli", "Görüntü farklı çıktı, önerilmez."), "cekirdek": ("yavas", "Daha yavaş.")}
        adaylar = [{**a, "durum": d, "neden": n, "toplam_sn": 225.0, "kazanc_yuzde": 23.7, "karsilastirma": f"02_{a['aday']}/karsilastirma.mp4"}
                   for a in hiz_ayari.adaylar(8) for d, n in [satirlar.get(a["aday"], ("atlandi", "gerek kalmadı"))]]
        kayit = {"surum": 1, "tarih": "2026-12-20T14:05:00", "olcum": tarih, "durum": "bitti", "kare": 192, "kart": dict(KART),
                 "motor": hiz_olc.ortam_oku(self.kok)["motor"], "varsayilan": {"toplam_sn": 295.0, "metin_sn": 76.4, "ornekleme_sn": 159.0},
                 "adaylar": adaylar, "onerilen": "te_gpu_butce", "kazanc_yuzde": 23.7, **ek}
        hiz_ayari.json_yaz(self.kok / "runs" / "hiz_olcumu" / tarih / "olcum.json", kayit)

    # ---- durum ve uygulama
    def test_hic_olculmemis(self):
        d = self.durum()
        self.assertEqual((d["kart"], d["etkin"]["aday"], d["son_olcum"], d["son_sonuc"]), (KART, "varsayilan", None, None))
        self.assertEqual((d["olculebilir"], d["olcum_suruyor"], d["ilerleme"]), (True, False, None))
        self.assertGreater(d["tahmini_sn"], 0)
        self.assertEqual(self.uygula("te_gpu_butce")[0], 404)
        self.assertEqual(self.uygula("")[0], 400)
        self.assertEqual(self.iste("/api/speed/cancel", {})[0], 409)

    def test_olculemeyen_kurulum(self):
        (self.kok / "engine" / "stock_cuda12" / "bin" / "sd-cli.exe").unlink()
        d = self.durum()
        self.assertFalse(d["olculebilir"])
        kod, y = self.iste("/api/speed/benchmark", {})
        self.assertEqual((kod, y["error"]), (400, d["neden"]))
        self.kart = None
        self.assertIn("Ekran kartı bilgisi okunamadı", self.durum()["neden"])

    def test_uygula_ve_varsayilana_don(self):
        self.olcum_yaz()
        d = self.durum()["son_olcum"]
        self.assertEqual([a["aday"] for a in d["adaylar"]], ["te_gpu_butce", "te_gpu", "cekirdek"])      # atlananlar listede yok
        self.assertEqual(d["adaylar"][0]["karsilastirma_url"], "/media/runs/hiz_olcumu/20261220-140500/02_te_gpu_butce/karsilastirma.mp4")
        kod, y = self.uygula("te_gpu_butce")
        self.assertEqual((kod, y["etkin"]["aday"], y["etkin"]["kaynak"], y["etkin"]["tarih"]), (200, "te_gpu_butce", "olcum", "2026-12-20T14:05:00"))
        ortam = hiz_olc.ortam_oku(self.kok)
        self.assertEqual(hiz_ayari.coz(hiz_ayari.json_oku(self.ayar), ortam["kart"], ortam["motor"])["ayar"],
                         {"te": "gpu", "is_parcacigi": 4, "dikkat_butcesi": 2})     # uret.sh / uret.ps1 bunu uygular
        self.assertEqual(self.uygula("varsayilan")[0], 200)
        self.assertEqual(self.durum()["etkin"]["kaynak"], "varsayilan")
        self.assertEqual(hiz_ayari.coz(hiz_ayari.json_oku(self.ayar), ortam["kart"], ortam["motor"])["ayar"], None)

    def test_farkli_goruntu_onay_ister_elenen_uygulanmaz(self):
        self.olcum_yaz()
        self.assertEqual(self.uygula("te_gpu")[0], 400)
        self.assertEqual(self.uygula("te_gpu", onay="evet")[0], 400)
        self.assertEqual(self.uygula("cekirdek", onay=True)[0], 400)
        self.assertEqual(self.uygula("cekirdek_butce", onay=True)[0], 400)
        self.assertFalse(self.ayar.exists())
        self.assertEqual(self.uygula("te_gpu", onay=True)[0], 200)
        self.assertEqual(self.durum()["etkin"]["aday"], "te_gpu")

    def test_surucu_ya_da_motor_degisince_ayar_kapanir(self):
        self.olcum_yaz()
        self.uygula("te_gpu_butce")
        self.kart = {**KART, "surucu": "590.10"}
        d = self.durum()
        self.assertEqual((d["etkin"]["aday"], d["son_olcum"]["gecerli"]), ("varsayilan", False))
        self.assertIn("ölçülen ayar kapatıldı", d["etkin"]["uyari"])
        self.assertEqual(self.uygula("te_gpu_butce")[0], 409)
        self.kart = dict(KART)
        self.assertEqual(self.durum()["etkin"]["aday"], "te_gpu_butce")
        yaz(self.kok / "engine" / "stock_cuda12" / "bin" / "ggml-cuda.dll", "x" * 900)
        self.assertIn("ölçülen ayar kapatıldı", self.durum()["etkin"]["uyari"])
        yaz(self.ayar, '{"aday": "te_g')
        self.assertIn("okunamadı", self.durum()["etkin"]["uyari"])

    # ---- olcum: gercek hiz_olc.py, sahte uret.ps1
    @unittest.skipUnless(BASH and cv2, "bash ve cv2 gerekir")
    def test_durdurunca_hicbir_sey_degismez(self):
        self.olcum_yaz()
        self.uygula("te_gpu_butce")
        once = self.ayar.read_bytes()
        yaz(self.kok / "bekle", "")
        self.assertEqual(self.iste("/api/speed/benchmark", {})[0], 200)
        self.bekle(lambda: self.durum()["ilerleme"]["aday"] == "varsayilan")
        d = self.durum()
        self.assertEqual((d["olcum_suruyor"], d["ilerleme"]["no"], d["ilerleme"]["toplam"]), (True, 1, 3))
        self.assertEqual(srv.surec.mesgul_bilgisi()["tur"], "hiz_olcumu")
        kod, y = self.iste("/api/speed/benchmark", {})
        self.assertEqual(kod, 409)
        self.assertIn("kart hız ölçümü sürüyor", y["error"])
        self.assertEqual(self.uygula("varsayilan")[0], 409)
        self.assertEqual(self.iste("/api/speed/cancel", {})[0], 200)
        self.bekle(lambda: not self.durum()["olcum_suruyor"])
        d = self.durum()
        self.assertEqual(d["son_sonuc"]["durum"], "durduruldu")
        self.assertEqual(d["son_olcum"]["tarih"], "2026-12-20T14:05:00")      # eski sonuc durur
        self.assertEqual((self.ayar.read_bytes(), d["etkin"]["aday"]), (once, "te_gpu_butce"))
        self.assertFalse((self.kok / "DUR").exists())                          # siradaki uretimi durdurmasin
        self.assertIsNone(srv.surec.mesgul_bilgisi())

    @unittest.skipUnless(BASH and cv2, "bash ve cv2 gerekir")
    def test_bastan_sona_olcum(self):
        self.assertEqual(self.iste("/api/speed/benchmark", {})[0], 200)
        self.bekle(lambda: not self.durum()["olcum_suruyor"], 60)
        d = self.durum()
        self.assertIsNone(d["son_sonuc"], d["son_sonuc"])
        s = d["son_olcum"]
        self.assertEqual((s["kare"], s["varsayilan"]["metin_sn"], s["varsayilan"]["ornekleme_sn"], s["gecerli"]), (192, 76.4, 159.0, True))
        self.assertEqual((s["adaylar"][0]["aday"], s["adaylar"][0]["durum"], s["adaylar"][0]["goruntu_ayni"]), ("te_gpu_butce", "yavas", True))
        self.assertIsNone(s["onerilen"])              # sahte kosular ayni surede biter
        self.assertFalse(self.ayar.exists())
        verilen = (self.kok / "verilen_ayarlar.txt").read_text().splitlines()
        self.assertEqual(verilen[:2], ["varsayilan", "aday=te_gpu_butce;te=gpu;is_parcacigi=4;dikkat_butcesi=2"])

    def test_olcum_betigi_cokerse_neden_soylenir(self):
        self.olcum_yaz()
        yaz(self.kok / "scripts" / "hiz_olc.py", "raise SystemExit('bozuk')")      # cikis 1, kayit yok
        self.assertEqual(self.iste("/api/speed/benchmark", {})[0], 200)
        self.bekle(lambda: not self.durum()["olcum_suruyor"])
        d = self.durum()
        self.assertEqual(d["son_sonuc"]["durum"], "hata")
        self.assertIn("Ayar değişmedi", d["son_sonuc"]["mesaj"])
        self.assertEqual(d["son_olcum"]["onerilen"], "te_gpu_butce")

    def test_dur_dosyasi_varken_baslamaz(self):
        dur = self.kok / "DUR"
        yaz(self.kok / "scripts" / "hiz_olc.py", "raise SystemExit(0)")
        yaz(dur, "")  # kullanicinin koydugu
        kod, y = self.iste("/api/speed/benchmark", {})
        self.assertEqual((kod, y["error"]), (400, srv.surec.DUR_VAR))
        self.assertTrue(dur.exists())
        self.assertFalse(self.durum()["olcum_suruyor"])
        yaz(dur, "DUR")                                                          # Studio'dan kalmis
        self.assertEqual(self.iste("/api/speed/benchmark", {})[0], 200)
        self.assertFalse(dur.exists())

    def test_kart_mesgulken_olculmez(self):
        self.assertTrue(srv.surec.mesgul_al("film", "Liman", "f1"))
        try:
            kod, y = self.iste("/api/speed/benchmark", {})
            self.assertEqual(kod, 409)
            self.assertIn("film üretimi (Liman) sürüyor", y["error"])
            self.assertFalse(self.durum()["olcum_suruyor"])
        finally:
            srv.surec.mesgul_birak("f1")


if __name__ == "__main__":
    unittest.main(verbosity=2)
