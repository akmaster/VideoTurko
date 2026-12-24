#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_film_rotalari.py: film rotalari gercek HTTP uzerinden, sahte motorla (belge: ortak api/film.md)."""

import errno
import json
import os
import subprocess
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from film_sahte_motor import sahte_birlestir
from film_studyosu import FilmStudyosu, senaryo_govdesi, srv

import film_cekimler as fc

from studio.sunucu import rota_film


def _ozet(film: dict) -> list[tuple]:
    return [(s["durum"], s["etkin_cekim"], s["cekim_sayisi"]) for s in film["sahneler"]]


class TestUretimVeDurum(unittest.TestCase):
    def test_uretim_boyunca_durum(self):
        gorulen = []

        def cekerken(_sira, _p):
            gorulen.append(s.durum(next(s.filmler.iterdir()).name))

        with FilmStudyosu(cekerken=cekerken) as s:
            kod, y = s.post("/api/film/start", senaryo_govdesi(("Rihtim", "Halat", "Fener")))
            self.assertEqual((kod, y["total_scenes"], y["approval_mode"]), (200, 3, False))
            film = s.bitene_kadar(y["film_id"])

        self.assertEqual([[x["durum"] for x in d["sahneler"]] for d in gorulen],
                         [["cekiliyor", "sirada", "sirada"], ["hazir", "cekiliyor", "sirada"], ["hazir", "hazir", "cekiliyor"]])
        for no, d in enumerate(gorulen, start=1):
            self.assertEqual((d["durum"], d["is_active"], d["canli"]["sahne"], d["canli"]["ikinci_deneme"]), ("calisiyor", True, no, False))
            self.assertIn(d["canli"]["evre"], ("hazirlik", "metin"))
            self.assertTrue(d["tahmin"]["kalan_yazi"].endswith(" kaldı"), d["tahmin"])
        yuzdeler = [d["tahmin"]["yuzde"] for d in gorulen]
        self.assertEqual(yuzdeler, sorted(yuzdeler))
        self.assertEqual((film["durum"], film["canli"], film["tahmin"]["kalan_sn"], film["tahmin"]["yuzde"]), ("tamamlandi", None, 0, 100))
        self.assertEqual(_ozet(film), [("hazir", 1, 1)] * 3)
        self.assertEqual(film["surum_sayisi"], 1)
        self.assertIn("_birlesik.mp4?v=", film["video_url"])

    def test_gecersiz_istekler(self):
        with FilmStudyosu() as s:
            for govde, metin in (
                ({"scenes": []}, "en az 1 sahne"),
                (senaryo_govdesi(["a"] * 21), "en çok 20 sahne"),
                (senaryo_govdesi([{"prompt": " "}]), "Sahne 1 istemi boş"),
                (senaryo_govdesi([{"prompt": "x", "frames": 100}]), "100 kare"),
                (senaryo_govdesi([{"prompt": "x", "frames": "abc"}]), "sayı olmalı"),
                (senaryo_govdesi([{"prompt": "x", "seed": 2**31}]), "Tohum 0 ile 2147483647"),
                (senaryo_govdesi([{"prompt": "x", "init_img": "girdi/yok.png"}]), "bulunamadı"),
                (senaryo_govdesi([{"prompt": "x", "init_img": "../../gizli.png"}]), "bulunamadı"),
            ):
                for yol in ("/api/film/start", "/api/film/plan"):
                    with self.subTest(yol=yol, metin=metin):
                        kod, y = s.post(yol, govde)
                        self.assertEqual(kod, 400, y)
                        self.assertIn(metin, y["error"])
            self.assertEqual(list(s.filmler.iterdir()), [])
            for film_id in ("film_yok", "../runs", "", "film_../x"):
                for yol in ("/api/film/retake", "/api/film/take_select", "/api/film/version_select", "/api/film/restitch",
                            "/api/film/resume"):
                    self.assertIn(s.post(yol, {"film_id": film_id, "sahne": 1})[0], (400, 404), (yol, film_id))
                self.assertIn(s.get(f"/api/film/takes?film_id={film_id}")[0], (400, 404))

    def test_ilk_kareli_sahne(self):
        baslangiclar = []
        with FilmStudyosu(cekerken=lambda _sira, p: baslangiclar.append(Path(p["InitImg"]).read_bytes())) as s:
            gorsel = s.kok / "girdi" / "Rıhtım gece.png"
            gorsel.write_bytes(b"\x89PNG rihtim")
            fid = s.film_uret([{"prompt": "Rihtim", "frames": 192, "init_img": "girdi/Rıhtım gece.png"}, "Halat"])
            self.assertEqual(baslangiclar[0], b"\x89PNG rihtim")
            sahne = s.get(f"/api/film/takes?film_id={fid}")[1]["sahneler"][0]
            self.assertEqual(sahne["ilk_kare"], "girdi/Rıhtım gece.png")
            # Gorsel tasinirsa cekimle saklanan kopyasi gosterilir ve yeniden cekimde kullanilir.
            gorsel.unlink()
            sahne = s.get(f"/api/film/takes?film_id={fid}")[1]["sahneler"][0]
            self.assertEqual(sahne["ilk_kare"], f"runs/film_jobs/{fid}/sahne_1/ilk_kare.png")
            self.assertEqual(s.post("/api/film/retake", {"film_id": fid, "sahne": 1})[0], 200)
            self.assertEqual(s.bitene_kadar(fid)["son_islem"]["sonuc"], "tamam")
            self.assertEqual(baslangiclar[2], b"\x89PNG rihtim")

    def test_kart_siniri_ilk_ve_son_karede(self):
        with FilmStudyosu(vram=6144) as s:
            (s.kok / "girdi" / "a.png").write_bytes(b"\x89PNG")
            for alan, kare, sinir in (("init_img", 209, 192), ("end_img", 192, 175)):
                kod, y = s.post("/api/film/plan", senaryo_govdesi([{"prompt": "x", "frames": kare, alan: "girdi/a.png"}]))
                self.assertEqual(kod, 400, y)
                self.assertIn(f"en çok {sinir} kare", y["error"])

    def test_yarim_kalan_film_ve_devam(self):
        with FilmStudyosu(("tamam", "cokme")) as s:
            _kod, y = s.post("/api/film/start", senaryo_govdesi(("Rihtim", "Halat", "Fener")))
            fid = y["film_id"]
            film = s.bitene_kadar(fid)
            self.assertEqual((film["durum"], film["aktif_sahne"], film["hata_turu"]), ("hata", 2, "GENEL_HATA"))
            self.assertEqual([x["durum"] for x in film["sahneler"]], ["hazir", "hata", "sirada"])

            # Studio film uretilirken kapanmis olsun.
            yol = s.filmler / fid / "film_durum.json"
            yol.write_text(json.dumps({**json.loads(yol.read_text(encoding="utf-8")), "durum": "calisiyor", "hata": None}), encoding="utf-8")
            os.utime(yol, (time.time() - 60, time.time() - 60))
            film = s.durum(fid)
            self.assertEqual((film["durum"], film["hata_turu"], film["is_active"]), ("durduruldu", "SUNUCU_RESTART", False))

            self.assertEqual(s.post("/api/film/resume", {"film_id": fid})[0], 200)
            film = s.bitene_kadar(fid)
            self.assertEqual((film["durum"], _ozet(film)), ("tamamlandi", [("hazir", 1, 1)] * 3))
            self.assertEqual(len(s.motor.cekimler), 4, "biten 1. sahne yeniden cekilmez")

    def test_birlestirirken_disk_dolarsa_nedeni_soylenir_ve_surdurulur(self):
        dolu = [True]

        def birlestir(*a, **k):
            if dolu:
                raise OSError(errno.ENOSPC, "No space left on device")
            return sahte_birlestir(*a, **k)

        with FilmStudyosu(birlestir=birlestir) as s:
            fid = s.film_uret()
            film = s.durum(fid)
            self.assertEqual((film["durum"], film["hata"], film["hata_cozum"]),
                             ("hata", "Film tamamlanamadı. Diskte yer kalmadı.", "Yer açıp filmi kaldığı yerden devam ettirin."))
            dolu.clear()
            self.assertEqual(s.post("/api/film/resume", {"film_id": fid})[0], 200)
            self.assertEqual(s.bitene_kadar(fid)["durum"], "tamamlandi")
            self.assertEqual(len(s.motor.cekimler), 4, "biten sahneler yeniden uretilmez")

    def test_studio_kapanip_hemen_acilinca_ekran_cekiliyorda_takilmaz(self):
        """Durum dosyasi bir saniye once yazilmis, yazan Studio artik yok: sonuc belli olana kadar sormaya devam."""
        with FilmStudyosu() as s:
            fid = s.film_uret()
            film_dir = s.filmler / fid
            durum = json.loads((film_dir / "film_durum.json").read_text(encoding="utf-8"))
            onceki = {a: durum.get(a) for a in ("durum", "asama", "aktif_sahne", "hata", "hata_turu", "hata_aciklama", "hata_cozum")}
            durum.update({"durum": "calisiyor", "asama": "sahne_2_uretiliyor", "aktif_sahne": 2})
            (film_dir / "film_durum.json").write_text(json.dumps(durum), encoding="utf-8")
            (film_dir / "film_isi.json").write_text(json.dumps({
                "tur": "yeniden_cek", "asama": "hazirlaniyor", "sahne": 2, "kapsam": "yalniz", "tohum": 7, "istem": "Halat",
                "cekimler": {}, "onceki": onceki}), encoding="utf-8")
            film = s.durum(fid)
            self.assertEqual((film["is_active"], film["durum"]), (True, "calisiyor"))
            once = time.time() - 6
            os.utime(film_dir / "film_durum.json", (once, once))
            film = s.durum(fid)
            self.assertEqual((film["is_active"], film["durum"], film["son_islem"]["sonuc"]), (False, "tamamlandi", "yarida_kaldi"))

    def test_liste(self):
        with FilmStudyosu() as s:
            fid = s.film_uret()
            (s.filmler / "film_bozuk").mkdir()
            (s.filmler / "film_bozuk" / "film_durum.json").write_text("{", encoding="utf-8")
            filmler = s.get("/api/film/list")[1]["films"]
            self.assertEqual([f["film_id"] for f in filmler], [fid])
            f = filmler[0]
            self.assertEqual((f["sahne_sayisi"], f["sure_sn"], f["surum_sayisi"], f["is_active"]), (4, 32.0, 1, False))
            self.assertTrue(f["thumb_url"] and f["video_url"])


class TestPlan(unittest.TestCase):
    def test_hazir_ve_cekilecek_sahneler(self):
        with FilmStudyosu() as s:
            govde = senaryo_govdesi()
            y = s.post("/api/film/plan", govde)[1]
            self.assertEqual((y["hazir_sayisi"], y["cekilecek_sayisi"], {x["neden_kodu"] for x in y["sahneler"]}), (0, 4, {"yok"}))
            self.assertEqual(list(s.filmler.iterdir()), [], "plan hicbir sey baslatmaz")
            fid = s.film_uret()
            y = s.post("/api/film/plan", govde)[1]
            self.assertEqual((y["hazir_sayisi"], [x["tahmini_sn"] for x in y["sahneler"]]), (4, [0] * 4))
            govde["scenes"][1]["prompt"] = "Halat kopar"
            y = s.post("/api/film/plan", {**govde, "film_id": fid})[1]
            self.assertEqual([(x["hazir"], x["neden_kodu"]) for x in y["sahneler"]],
                             [(True, "hazir"), (False, "istem"), (False, "onceki_sahne"), (False, "onceki_sahne")])
            self.assertEqual(y["sahneler"][1]["neden"], "İstem değişti.")
            self.assertGreater(y["toplam_tahmini_sn"], 3 * 60)
            self.assertEqual(s.post("/api/film/plan", {**govde, "onbellek": False})[1]["hazir_sayisi"], 0)
            self.assertEqual(len(s.motor.cekimler), 4)

    def test_ayni_film_ikinci_kez_uretilmeden_gelir(self):
        with FilmStudyosu() as s:
            birinci, ikinci = s.film_uret(), s.film_uret()
            self.assertEqual(len(s.motor.cekimler), 4)
            film = s.durum(ikinci)
            self.assertEqual(film["sahneler"][0]["onbellekten"], {"film_id": birinci, "sahne": 1, "cekim": 1})
            s.film_uret(onbellek=False)
            self.assertEqual(len(s.motor.cekimler), 8)

    def test_sure_modulu_bozulursa_yedek_deger(self):
        with FilmStudyosu() as s, mock.patch.object(srv.sure_tahmini, "film_tahmini", side_effect=RuntimeError("bozuk")):
            y = s.post("/api/film/plan", senaryo_govdesi(("Rihtim",)))[1]
            self.assertEqual((y["sahneler"][0]["tahmini_sn"], y["kaynak"]), (295, "varsayilan"))


class TestYenidenCekim(unittest.TestCase):
    def videolar(self, s, fid) -> list[bytes]:
        return [(s.filmler / fid / f"sahne_{n}" / "video.avi").read_bytes() for n in range(1, 5)]

    def yeniden(self, s, fid, **govde) -> dict:
        kod, y = s.post("/api/film/retake", {"film_id": fid, **govde})
        self.assertEqual(kod, 200, y)
        return {**y, "film": s.bitene_kadar(fid)}

    def test_uc_kapsam(self):
        for kapsam, hedefler, ayni in (("yalniz", [2], [True, False, True, True]), ("bagli", [2, 3, 4], [True, False, False, False]),
                                       ("uc_kilitli", [2], [True, False, True, True])):
            with self.subTest(kapsam=kapsam), FilmStudyosu() as s:
                fid = s.film_uret()
                once = self.videolar(s, fid)
                y = self.yeniden(s, fid, sahne=2, kapsam=kapsam)
                self.assertEqual((y["etkilenen"], y["film"]["durum"]), (hedefler, "tamamlandi"))
                self.assertGreater(y["tahmini_sn"], 60 * len(hedefler))
                self.assertEqual([a == b for a, b in zip(once, self.videolar(s, fid))], ayni)
                son = y["film"]["son_islem"]
                self.assertEqual((son["sonuc"], son["mesaj"], son["tohum"]), ("tamam", "Sahne 2 yeniden çekildi.", y["tohum"]))
                self.assertEqual("EndImg" in s.motor.cekimler[4], kapsam == "uc_kilitli")
                kopuk = [x["gecis_kopuk"] for x in y["film"]["sahneler"]]
                self.assertEqual(kopuk, [False, False, kapsam == "yalniz", False])
                self.assertEqual([x["durum"] for x in y["film"]["sahneler"]], ["hazir"] * 4, "secilen gecis yeniden cekilmez")

    def test_surerken_durum_ve_ikinci_istek(self):
        birak = threading.Event()
        with FilmStudyosu(cekerken=lambda sira, _p: sira <= 4 or birak.wait(10)) as s:
            fid = s.film_uret()
            try:
                self.assertEqual(s.post("/api/film/retake", {"film_id": fid, "sahne": 2, "kapsam": "bagli"})[0], 200)
                film = s.durum(fid)  # hemen ardindan: yeni is gorunur, eski film oynatilabilir
                self.assertEqual((film["durum"], film["is_active"], film["son_islem"]), ("calisiyor", True, None))
                self.assertEqual({a: film["yeniden_cekim"][a] for a in ("sahne", "kapsam", "hedefler", "biten")},
                                 {"sahne": 2, "kapsam": "bagli", "hedefler": [2, 3, 4], "biten": 0})
                self.assertIn("_birlesik.mp4", film["video_url"])
                self.assertEqual([x["durum"] for x in film["sahneler"]], ["hazir", "cekiliyor", "sirada", "sirada"])
                for yol, ek in (("retake", {"sahne": 1}), ("take_select", {"sahne": 2, "cekim": 1}), ("version_select", {"surum": 1}),
                                ("restitch", {})):
                    kod, y = s.post(f"/api/film/{yol}", {"film_id": fid, **ek})
                    self.assertIn(kod, (400, 409), (yol, y))
                self.assertEqual(s.post("/api/film/restitch", {"film_id": fid}),
                                 (409, {"error": "Bu film üzerinde bir iş sürüyor. Bitmesini bekleyin.", "status": 409}))
            finally:
                birak.set()
            self.assertEqual(s.bitene_kadar(fid)["son_islem"]["sonuc"], "tamam")

    def test_reddedilen_istekler(self):
        with FilmStudyosu() as s:
            fid = s.film_uret(["Rihtim", {"prompt": "Halat", "frames": 209, "baglanti": "zincir"}, "Fener"])
            for govde, kod, metin in (
                ({"sahne": 2, "tohum": 42}, 400, "aynı görüntü çıkar"),
                ({"sahne": 2, "tohum": "abc"}, 400, "Tohum"),
                ({"sahne": 2, "tohum": True}, 400, "Tohum"),
                ({"sahne": 2, "kapsam": "hepsi"}, 400, "Kapsam"),
                ({"sahne": 9}, 404, "sahne 9 yok"),
                ({}, 400, "Sahne numarası"),
                ({"sahne": True}, 400, "Sahne numarası"),
                ({"sahne": 2, "istem": "x" * 20001}, 400, "20.000"),
                ({"sahne": 2, "kapsam": "uc_kilitli"}, 400, "209 kare; bu kartta en çok 192"),
                ({"sahne": 3, "kapsam": "uc_kilitli"}, 400, "son sahnesi"),
            ):
                with self.subTest(govde=str(govde)[:60]):
                    k, y = s.post("/api/film/retake", {"film_id": fid, **govde})
                    self.assertEqual(k, kod, y)
                    self.assertIn(metin, y["error"])
            self.assertEqual(len(s.motor.cekimler), 3)
            # Ayni tohum, baska istem gecerlidir.
            self.assertEqual(s.post("/api/film/retake", {"film_id": fid, "sahne": 2, "tohum": 42, "istem": "Halat kopar"})[0], 200)
            self.assertEqual(s.bitene_kadar(fid)["sahneler"][1]["tohum"], 42)

    def test_basarisiz_cekimde_film_degismez(self):
        for sonuc, beklenen, metin in (("vram", "hata", "Ekran kartı belleği"), ("cokme", "hata", "yeniden çekilemedi"),
                                       ("red", "korundu", "görüntü denetiminden geçmedi")):
            with self.subTest(sonuc=sonuc), FilmStudyosu(["tamam"] * 4 + [sonuc] * 2) as s:
                fid = s.film_uret()
                once = self.videolar(s, fid), fc.film_yolu(s.filmler / fid).read_bytes()
                film = self.yeniden(s, fid, sahne=3)["film"]
                self.assertEqual((film["durum"], film["hata"], film["son_islem"]["sonuc"]), ("tamamlandi", None, beklenen))
                self.assertIn(metin, film["son_islem"]["mesaj"])
                self.assertTrue(film["son_islem"]["cozum"])
                self.assertEqual((self.videolar(s, fid), fc.film_yolu(s.filmler / fid).read_bytes()), once)
                if sonuc == "red":
                    self.assertEqual(film["son_islem"]["cekimler"], {"3": 2})
                    self.assertEqual(s.post("/api/film/take_select", {"film_id": fid, "sahne": 3, "cekim": 2})[0], 200)
                    self.assertEqual(s.bitene_kadar(fid)["sahneler"][2]["kapi"], "RED")

    def test_durdurma(self):
        with FilmStudyosu(cekerken=lambda sira, _p: sira != 5 or s.post("/api/film/cancel", {})) as s:
            fid = s.film_uret()
            once = self.videolar(s, fid)
            film = self.yeniden(s, fid, sahne=2, kapsam="bagli")["film"]
            self.assertEqual((film["durum"], film["son_islem"]["sonuc"]), ("tamamlandi", "durduruldu"))
            self.assertEqual(self.videolar(s, fid), once)
            self.assertFalse((s.kok / "DUR").exists(), "arta kalan DUR sonraki uretimi durdururdu")
            self.assertEqual(s.post("/api/film/cancel", {})[1]["stopping"], False)

    def test_arta_kalan_durdurma_yeni_isi_kesmez(self):
        with FilmStudyosu() as s:
            fid = s.film_uret()
            for dur in (s.kok / "DUR", s.filmler / fid / "DUR"):
                dur.write_text("DUR", encoding="ascii")
            self.assertEqual(self.yeniden(s, fid, sahne=4)["film"]["son_islem"]["sonuc"], "tamam")

    def test_film_biterken_gelen_durdurma_iz_birakmaz(self):
        """Istek geldiginde film suruyordu; DUR yazilana kadar bitti ve kendi temizligini yapti."""
        with FilmStudyosu() as s:
            fid, asil = s.film_uret(), Path.write_text

            def yaz(p, *a, **k):
                if p.name == "DUR":
                    srv._active_film_id = None
                return asil(p, *a, **k)

            srv._active_film_id = fid
            with mock.patch.object(Path, "write_text", yaz):
                self.assertEqual(s.post("/api/film/cancel", {})[0], 200)
            self.assertEqual([(s.kok / "DUR").exists(), (s.filmler / fid / "DUR").exists()], [False, False])


class TestOnizleme(unittest.TestCase):
    def test_donusturme_surerken_cekim_degisirse(self):
        """Eski cekimin goruntusu yeni cekimin on izlemesi olarak kalmaz."""
        with FilmStudyosu() as s:
            fid = s.film_uret()
            s.post("/api/film/retake", {"film_id": fid, "sahne": 4})
            s.bitene_kadar(fid)
            avi, kosular = s.filmler / fid / "sahne_4" / "video.avi", []

            def ffmpeg(cmd, **_):
                icerik = avi.read_bytes()
                kosular.append(icerik)
                if len(kosular) == 1:
                    self.assertEqual(s.post("/api/film/take_select", {"film_id": fid, "sahne": 4, "cekim": 1})[0], 200)
                    s.bitene_kadar(fid)
                Path(cmd[-1]).write_bytes(icerik)
                return subprocess.CompletedProcess(cmd, 0, "", "")

            with mock.patch.object(rota_film, "subprocess", mock.Mock(run=ffmpeg)), mock.patch.dict(os.environ, VT_FFMPEG="ffmpeg"):
                kod, y = s.get(f"/api/film/preview?path=/media/runs/film_jobs/{fid}/sahne_4/video.avi")
                self.assertEqual((kod, len(kosular)), (200, 2), y)
                self.assertNotEqual(kosular[0], kosular[1])
                self.assertEqual(avi.with_name("preview.mp4").read_bytes(), avi.read_bytes())


class TestCekimVeSurumSecme(unittest.TestCase):
    def test_cekim_sec_sonra_surume_don(self):
        with FilmStudyosu() as s:
            fid = s.film_uret()
            film_dir = s.filmler / fid
            ilk_film = fc.film_yolu(film_dir).read_bytes()
            s.post("/api/film/retake", {"film_id": fid, "sahne": 2, "tohum": 7, "istem": "Halat kopar", "kapsam": "bagli"})
            s.bitene_kadar(fid)
            ikinci_film = fc.film_yolu(film_dir).read_bytes()

            y = s.get(f"/api/film/takes?film_id={fid}")[1]
            self.assertEqual([(x["etkin_cekim"], [c["no"] for c in x["cekimler"]]) for x in y["sahneler"]],
                             [(1, [1]), (2, [1, 2]), (2, [1, 2]), (2, [1, 2])])
            self.assertEqual([(v["no"], v["etkin"], v["neden"], v["sahne"]) for v in y["surumler"]],
                             [(1, False, "film", None), (2, True, "yeniden_cek", 2)])
            self.assertEqual((y["sahneler"][1]["istem"], y["sahneler"][1]["tohum"]), ("Halat kopar", 7))
            self.assertEqual(y["ayarlar"]["tohum"], 42)

            kod, r = s.post("/api/film/take_select", {"film_id": fid, "sahne": 3, "cekim": 1})
            self.assertEqual(kod, 200, r)
            self.assertIn("sıçrayabilir", r["uyari"])
            self.assertEqual(s.bitene_kadar(fid)["son_islem"]["mesaj"], "Sahne 3, çekim 1 filme alındı.")

            kod, r = s.post("/api/film/version_select", {"film_id": fid, "surum": 1})
            self.assertEqual((kod, r["uyari"]), (200, ""))
            film = s.bitene_kadar(fid)
            self.assertEqual((film["son_islem"]["mesaj"], film["durum"]), ("Sürüm 1 filme alındı.", "tamamlandi"))
            self.assertEqual(fc.film_yolu(film_dir).read_bytes(), ilk_film)
            self.assertEqual([x["etkin_cekim"] for x in film["sahneler"]], [1, 1, 1, 1])
            y = s.get(f"/api/film/takes?film_id={fid}")[1]
            self.assertEqual([(v["no"], v["etkin"]) for v in y["surumler"]], [(1, True), (2, False), (3, False)])
            self.assertEqual((film_dir / "surumler" / "2.mp4").read_bytes(), ikinci_film)
            self.assertEqual((y["sahneler"][1]["istem"], y["sahneler"][1]["tohum"]), ("Halat manzarasi", 42))

            # Surume donulen film surdurulunce hicbir sahne yeniden cekilmez.
            adet = len(s.motor.cekimler)
            s.post("/api/film/resume", {"film_id": fid})
            self.assertEqual(s.bitene_kadar(fid)["durum"], "tamamlandi")
            self.assertEqual(len(s.motor.cekimler), adet)

            for yol, govde, kod in (("take_select", {"sahne": 3, "cekim": 1}, 400), ("take_select", {"sahne": 3, "cekim": 9}, 404),
                                    ("take_select", {"sahne": 3}, 400), ("version_select", {"surum": 9}, 404), ("version_select", {}, 400)):
                self.assertEqual(s.post(f"/api/film/{yol}", {"film_id": fid, **govde})[0], kod, (yol, govde))

    def test_kunyesiz_eski_film(self):
        """Bu ozelliklerden once uretilmis film: kunye ve surum kaydi yok, tek birlesik dosya var."""
        with FilmStudyosu() as s:
            fid = s.film_uret()
            film_dir = s.filmler / fid
            for yol in [*film_dir.glob("sahne_*/cekim.json"), film_dir / "surumler" / "surumler.json"]:
                yol.unlink()
            (film_dir / "surumler").rmdir()
            y = s.get(f"/api/film/takes?film_id={fid}")[1]
            self.assertEqual([len(x["cekimler"]) for x in y["sahneler"]], [1] * 4)
            self.assertEqual([(v["no"], v["etkin"]) for v in y["surumler"]], [(1, True)])
            ilk_film = fc.film_yolu(film_dir).read_bytes()

            self.assertEqual(s.post("/api/film/restitch", {"film_id": fid, "ses_esitle": False})[0], 200)
            film = s.bitene_kadar(fid)
            self.assertEqual((film["son_islem"]["mesaj"], len(s.motor.cekimler)), ("Film yeniden birleştirildi.", 4))
            self.assertFalse(s.get(f"/api/film/takes?film_id={fid}")[1]["ayarlar"]["ses_esitle"])
            self.assertEqual((film_dir / "surumler" / "1.mp4").read_bytes(), ilk_film)

            kod, r = s.post("/api/film/version_select", {"film_id": fid, "surum": 1})
            self.assertEqual(kod, 200, r)
            self.assertIn("kayıtlı değil", r["uyari"])
            s.bitene_kadar(fid)
            self.assertEqual(fc.film_yolu(film_dir).read_bytes(), ilk_film)


class TestOnayliMod(unittest.TestCase):
    def test_yeniden_cek_onayla_burada_bitir(self):
        with FilmStudyosu() as s:
            _kod, y = s.post("/api/film/start", senaryo_govdesi(approval_mode=True))
            fid = y["film_id"]
            eylem = lambda **g: s.post("/api/film/action", {"film_id": fid, **g})
            film = s.durum_olana_kadar(fid, durum="onay_bekliyor")
            self.assertEqual((film["bekleyen_sahne"], film["sahneler"][0]["durum"], film["canli"]), (1, "onay_bekliyor", None))

            kod, r = eylem(action="retry", seed=42)
            self.assertEqual((kod, r["error"][:33]), (400, "Bu istem ve tohumla aynı görüntü "))
            self.assertEqual(eylem(action="retry")[0], 200)
            film = s.bekle(lambda: next((f for f in [s.durum(fid)] if f["durum"] == "onay_bekliyor" and f["sahneler"][0]["cekim_sayisi"] == 2), None))
            self.assertNotEqual(film["sahneler"][0]["tohum"], 42)
            self.assertEqual(eylem(action="retry", prompt="Rihtim gece", seed=5)[0], 200)
            film = s.bekle(lambda: next((f for f in [s.durum(fid)] if f["durum"] == "onay_bekliyor" and f["sahneler"][0]["cekim_sayisi"] == 3), None))
            self.assertEqual(film["sahneler"][0]["tohum"], 5)

            self.assertEqual(eylem(action="approve")[0], 200)
            s.bekle(lambda: s.durum(fid)["bekleyen_sahne"] == 2)
            self.assertEqual(eylem(action="stitch")[0], 200)
            film = s.bitene_kadar(fid)
            self.assertEqual((film["durum"], film["net_sure_sn"]), ("tamamlandi", 16.0))
            self.assertEqual(eylem(action="baska")[0], 400)


if __name__ == "__main__":
    unittest.main()
