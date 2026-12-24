#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_sahne_onbellek.py: hazir sahne (cekim kunyesi, anahtar, kopyalama) ve filmi surdurme."""

import json
import shutil
import struct
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import film_sahte_motor as sahte
from film_sahte_motor import SahteMotor, motorla, ornek_senaryo, otomatik_film

import film_cekimler as fc
import sahne_onbellek as so


class FilmTestTabani(unittest.TestCase):
    def setUp(self):
        self.kok = Path(tempfile.mkdtemp(prefix="vt_onbellek_"))
        self.addCleanup(shutil.rmtree, self.kok, ignore_errors=True)
        self.filmler = self.kok / "runs" / "film_jobs"

    def uret(self, ad: str, senaryo: dict, sonuclar=(), cekerken=None, **ek):
        """Filmi sahte motorla uretir: (ok, SahteMotor, film klasoru)."""
        motor = SahteMotor(sonuclar, cekerken)
        yamalar = motorla(self.kok, motor)
        for y in yamalar:
            y.start()
        try:
            ok, _yol, self.hata = otomatik_film.calistir_senaryo(senaryo, film_dir=self.filmler / ad, **ek)
        finally:
            for y in reversed(yamalar):
                y.stop()
        return ok, motor, self.filmler / ad

    def durum(self, film_dir: Path) -> dict:
        return json.loads((film_dir / "film_durum.json").read_text(encoding="utf-8"))

    def video(self, film_dir: Path, no: int) -> bytes:
        return (film_dir / f"sahne_{no}" / "video.avi").read_bytes()


class TestAnahtar(unittest.TestCase):
    KIMLIK = {"motor": "m1", "motor_turu": "stock_x", "model": "w1"}

    def girdi(self, **ek):
        temel = dict(istem="Fener", tohum=42, kare=192, genislik=640, yukseklik=384, fps=24, tek_asama=True, kimlik=self.KIMLIK)
        return so.girdi_hazirla(**{**temel, **ek})

    def test_her_girdi_anahtari_degistirir(self):
        with tempfile.TemporaryDirectory() as t:
            a, b = Path(t, "a.png"), Path(t, "b.png")
            a.write_bytes(b"a")
            b.write_bytes(b"b")
            temel = so.anahtar(self.girdi(ilk_kare=a))
            self.assertEqual(temel, so.anahtar(self.girdi(ilk_kare=a)))
            kopya = Path(t, "kopya.png")
            kopya.write_bytes(b"a")
            self.assertEqual(temel, so.anahtar(self.girdi(ilk_kare=kopya)), "yol degil icerik onemli")
            for ek in (dict(istem="Fener "), dict(tohum=43), dict(kare=175), dict(genislik=704), dict(yukseklik=448),
                       dict(fps=30), dict(ilk_kare=b), dict(ilk_kare=None), dict(son_kare=b),
                       dict(kimlik={**self.KIMLIK, "motor": "m2"}), dict(kimlik={**self.KIMLIK, "model": "w2"})):
                self.assertNotEqual(temel, so.anahtar(self.girdi(**{"ilk_kare": a, **ek})), ek)

    def test_asama_motor_turune_gore(self):
        # Stock motor her zaman tek gecis yapar; yamali motorda buyuk video iki asamadir.
        self.assertEqual(self.girdi(kare=209, tek_asama=False)["asama"], 1)
        yamali = {**self.KIMLIK, "motor_turu": "release"}
        self.assertEqual(self.girdi(kare=209, tek_asama=False, kimlik=yamali)["asama"], 2)
        self.assertEqual(self.girdi(kare=209, tek_asama=True, kimlik=yamali)["asama"], 1)

    def test_klip_saglam(self):
        with tempfile.TemporaryDirectory() as t:
            avi = Path(t, "video.avi")
            govde = b"x" * 200_000
            def yaz(uzunluk, son=b""):
                avi.write_bytes(b"RIFF" + struct.pack("<I", uzunluk) + b"AVI " + govde + son)
            yaz(len(govde) + 4)
            self.assertTrue(so.klip_saglam(avi))
            yaz(0)
            self.assertFalse(so.klip_saglam(avi), "yazimi yarida kalmis")
            yaz(0, b"idx1" + b"\0" * 64)
            self.assertTrue(so.klip_saglam(avi), "dizini yazilmis dosya tamamdir")
            yaz(len(govde) * 2)
            self.assertFalse(so.klip_saglam(avi), "dosya kesilmis")
            avi.write_bytes(b"RIFF" + b"\0" * 1000)
            self.assertFalse(so.klip_saglam(avi), "cok kucuk")
            self.assertFalse(so.klip_saglam(Path(t, "yok.avi")))


class TestHazirSahne(FilmTestTabani):
    def test_ayni_senaryo_ikinci_kez_uretilmez(self):
        ok, motor, f1 = self.uret("film_1", ornek_senaryo())
        self.assertTrue(ok, self.hata)
        self.assertEqual(len(motor.cekimler), 4)
        ok, motor, f2 = self.uret("film_2", ornek_senaryo())
        self.assertTrue(ok, self.hata)
        self.assertEqual(motor.cekimler, [])
        for n in range(1, 5):
            self.assertEqual(self.video(f1, n), self.video(f2, n))
        kunye = so.kunye_oku(f2 / "sahne_3")
        self.assertEqual(kunye["onbellekten"], {"film_id": "film_1", "sahne": 3, "cekim": 1})
        self.assertTrue((f2 / "sahne_3" / "devir_kare_3.png").is_file())

    def test_degisen_istemden_sonraki_zincir_yeniden_cekilir(self):
        _, _, f1 = self.uret("film_1", ornek_senaryo())
        senaryo = ornek_senaryo()
        senaryo["sahneler"][1]["istem"] = "Fener, firtina"
        ok, motor, f2 = self.uret("film_2", senaryo)
        self.assertTrue(ok, self.hata)
        self.assertEqual([Path(c["Cikti"]).parent.name for c in motor.cekimler], ["sahne_2", "sahne_3", "sahne_4"])
        self.assertEqual(self.video(f1, 1), self.video(f2, 1))
        self.assertNotEqual(self.video(f1, 4), self.video(f2, 4))

    def test_kesme_sahnesi_onceki_degisse_de_hazir(self):
        senaryo = ornek_senaryo()
        senaryo["sahneler"][2]["baglanti"] = "kesme"
        self.uret("film_1", json.loads(json.dumps(senaryo)))
        senaryo["sahneler"][1]["tohum"] = 7
        _, motor, _ = self.uret("film_2", senaryo)
        self.assertEqual([c["Seed"] for c in motor.cekimler], ["7"])

    def test_denetimden_kalan_ve_bozuk_cekim_kullanilmaz(self):
        senaryo = ornek_senaryo(2)
        self.uret("film_1", ornek_senaryo(2), ["tamam", "red"])
        _, motor, _ = self.uret("film_2", senaryo)
        self.assertEqual(len(motor.cekimler), 1, "RED cekim kopyalanmaz")
        shutil.rmtree(self.filmler / "film_2")
        avi = self.filmler / "film_1" / "sahne_1" / "video.avi"
        icerik = bytearray(avi.read_bytes())
        icerik[5000] ^= 1
        avi.write_bytes(icerik)
        self.assertEqual(so.hazir_cekim_bul(self.filmler, so.kunye_oku(avi.parent)["anahtarlar"][0]), (None, "bozuk"))
        _, motor, _ = self.uret("film_3", ornek_senaryo(2))
        self.assertEqual(len(motor.cekimler), 2)

    def test_kullanici_onbellegi_kapatabilir(self):
        self.uret("film_1", ornek_senaryo(2))
        _, motor, _ = self.uret("film_2", ornek_senaryo(2, onbellek=False))
        self.assertEqual(len(motor.cekimler), 2)

    def test_motor_degisince_baska_filmden_alinmaz(self):
        motor_dizini = self.kok / "engine" / "bin"
        motor_dizini.mkdir(parents=True)
        (motor_dizini / "sd-cli.exe").write_bytes(b"surum 1")
        self.uret("film_1", ornek_senaryo(2))
        (motor_dizini / "sd-cli.exe").write_bytes(b"surum iki")
        _, motor, _ = self.uret("film_2", ornek_senaryo(2))
        self.assertEqual(len(motor.cekimler), 2)
        # Yarim kalan filmin bitmis sahneleri ise motor guncellenince bosa cikmaz.
        (motor_dizini / "sd-cli.exe").write_bytes(b"surum uc!")
        _, motor, _ = self.uret("film_2", ornek_senaryo(2))
        self.assertEqual(motor.cekimler, [])


class TestTohum(FilmTestTabani):
    def test_sahne_tohumu_ve_rastgele(self):
        senaryo = ornek_senaryo(3, tohum=-1)
        senaryo["sahneler"][1]["tohum"] = 1234
        senaryo["sahneler"][2]["tohum"] = -1
        ok, motor, film = self.uret("film_1", senaryo)
        self.assertTrue(ok, self.hata)
        kayitli = json.loads((film / "senaryo.json").read_text(encoding="utf-8"))
        tohumlar = [int(c["Seed"]) for c in motor.cekimler]
        self.assertGreater(tohumlar[0], 0)
        self.assertEqual(tohumlar[1], 1234)
        self.assertEqual(tohumlar, [kayitli["tohum"], 1234, kayitli["sahneler"][2]["tohum"]])
        self.assertEqual(self.durum(film)["tohum"], tohumlar[0])
        _, motor, _ = self.uret("film_1", kayitli)
        self.assertEqual(motor.cekimler, [], "surdururken ayni tohumlar")

    def test_gecersiz_tohum(self):
        for t in (-2, 2**31, "abc"):
            self.assertTrue(otomatik_film.senaryo_dogrula(ornek_senaryo(1, tohum=t)), t)
            senaryo = ornek_senaryo(1)
            senaryo["sahneler"][0]["tohum"] = t
            self.assertTrue(otomatik_film.senaryo_dogrula(senaryo), t)


class TestSurdurme(FilmTestTabani):
    def eski_film(self, ad="film_eski", adet=3):
        """Kunye tutulmadan once uretilmis filmin diskteki hali."""
        _, _, film = self.uret(ad, ornek_senaryo(adet))
        for n in range(1, adet + 1):
            (film / f"sahne_{n}" / "cekim.json").unlink()
            for kare in (film / f"sahne_{n}").glob("ilk_kare.*"):
                kare.unlink()
        shutil.rmtree(film / "surumler")
        return film

    def test_kunyesiz_film_surdurulur_ama_baska_filme_kopyalanmaz(self):
        film = self.eski_film()
        shutil.rmtree(film / "sahne_3")
        _, motor, _ = self.uret("film_eski", ornek_senaryo(3))
        self.assertEqual([Path(c["Cikti"]).parent.name for c in motor.cekimler], ["sahne_3"])
        shutil.rmtree(film / "sahne_3")
        _, motor, _ = self.uret("film_yeni", ornek_senaryo(3))
        self.assertEqual(len(motor.cekimler), 3)

    def test_kunyesiz_sahnenin_istemi_degisince_yeniden_cekilir_eskisi_saklanir(self):
        film = self.eski_film()
        onceki = self.video(film, 2)
        senaryo = ornek_senaryo(3)
        senaryo["sahneler"][1]["istem"] = "Fener, sis"
        ok, motor, _ = self.uret("film_eski", senaryo)
        self.assertTrue(ok, self.hata)
        # 3. sahne kunyesiz ama yenilenen 2. sahnenin eski son karesinden basliyordu.
        self.assertEqual(len(motor.cekimler), 2)
        self.assertEqual((film / "sahne_2" / "cekimler" / "1" / "video.avi").read_bytes(), onceki)
        self.assertEqual((film / "sahne_2" / "istem.txt").read_text(encoding="utf-8"), "Fener, sis")
        self.assertEqual([c["no"] for c in fc.cekimleri_listele(film, 2)], [1, 2])

    def test_durdurulan_film_kaldigi_yerden_surer(self):
        def dur(sira, _p):
            if sira == 2:
                (self.filmler / "film_1" / "DUR").write_text("DUR", encoding="ascii")
        ok, motor, film = self.uret("film_1", ornek_senaryo(3), cekerken=dur)
        self.assertFalse(ok)
        self.assertEqual(self.durum(film)["durum"], "durduruldu")
        (film / "DUR").unlink()
        ok, motor, _ = self.uret("film_1", ornek_senaryo(3))
        self.assertTrue(ok, self.hata)
        self.assertEqual([Path(c["Cikti"]).parent.name for c in motor.cekimler], ["sahne_3"])
        self.assertEqual(self.durum(film)["durum"], "tamamlandi")

    def test_vram_hatasi_filmi_durdurur_biten_sahneler_kalir(self):
        ok, motor, film = self.uret("film_1", ornek_senaryo(3), ["tamam", "vram", "vram"])
        self.assertFalse(ok)
        self.assertEqual(len(motor.cekimler), 3, "tek asama yetmezse bir kez iki asamali denenir")
        self.assertNotIn("TekAsama", motor.cekimler[2])
        d = self.durum(film)
        self.assertEqual((d["durum"], d["hata_turu"]), ("hata", "VRAM_YETSIZLIGI"))
        ok, motor, _ = self.uret("film_1", ornek_senaryo(3))
        self.assertTrue(ok, self.hata)
        self.assertEqual(len(motor.cekimler), 2)

    def test_dizi_bolumu_surdurulunce_degisiklikler_korunur(self):
        # Dizi, senaryoyu bolumden yeniden kurar: tohum ve yeniden cekimde degisen istem yalniz film klasorundedir.
        senaryo = ornek_senaryo(3, tohum=555)
        _, _, film = self.uret("film_1", senaryo)
        kayit = json.loads((film / "senaryo.json").read_text(encoding="utf-8"))
        kayit["sahneler"][1].update({"ozgun_istem": kayit["sahneler"][1]["istem"], "istem": "Fener, gece"})
        so.json_yaz(film / "senaryo.json", kayit)
        so.kunyeye_ekle(film / "sahne_2", istem="Fener, gece")
        shutil.rmtree(film / "sahne_3")
        _, motor, _ = self.uret("film_1", ornek_senaryo(3, tohum=42))
        self.assertEqual([(Path(c["Cikti"]).parent.name, c["Seed"]) for c in motor.cekimler], [("sahne_3", "42")])

    def test_secilen_gorsel_yoksa_bosa_uretilmez(self):
        senaryo = ornek_senaryo(1)
        senaryo["sahneler"][0].update({"ilk_kare": str(self.kok / "silinmis.png"), "kare": 192})
        ok, motor, film = self.uret("film_1", senaryo)
        self.assertFalse(ok)
        self.assertEqual(motor.cekimler, [])
        self.assertEqual(self.durum(film)["hata_turu"], "GORSEL_YOK")
        self.assertIn("silinmis.png", self.hata)


class TestOnayliMod(FilmTestTabani):
    def kararlar(self, film_dir: Path, islevler: list, gorulen: list):
        """Her onay beklemesinde siradaki islevi calistirir."""
        def _izle():
            for islev in islevler:
                for _ in range(200):
                    time.sleep(0.05)
                    d = so.json_oku(film_dir / "film_durum.json") or {}
                    if d.get("durum") == "onay_bekliyor" and d.get("bekleyen_video_url") not in [g[0] for g in gorulen]:
                        gorulen.append((d["bekleyen_video_url"], d.get("uyari")))
                        islev(film_dir)
                        break
        t = threading.Thread(target=_izle, daemon=True)
        t.start()
        return t

    @staticmethod
    def sinyal(ad, **dosyalar):
        def _yap(film_dir):
            for dosya, metin in dosyalar.items():
                (film_dir / f"{dosya}.txt").write_text(metin, encoding="utf-8")
            (film_dir / f"{ad}.signal").write_text("X", encoding="ascii")
        return _yap

    def test_yeniden_cek_yeni_tohum_eski_cekim_saklanir(self):
        film_dir, gorulen = self.filmler / "film_1", []
        t = self.kararlar(film_dir, [
            self.sinyal("retry"),
            self.sinyal("retry", guncel_tohum="77", guncel_istem="Fener, yeni"),
            self.sinyal("onay"), self.sinyal("onay")], gorulen)
        ok, motor, film = self.uret("film_1", ornek_senaryo(2), onayli_mod=True)
        t.join(timeout=5)
        self.assertTrue(ok, self.hata)
        self.assertEqual(len(gorulen), 4, "her yeni cekimin adresi farkli olmali")
        tohumlar = [c["Seed"] for c in motor.cekimler]
        self.assertEqual(tohumlar[0], "42")
        self.assertNotEqual(tohumlar[1], "42")
        self.assertEqual(tohumlar[2:], ["77", "42"])
        cekimler = fc.cekimleri_listele(film, 1)
        self.assertEqual([(c["no"], c["etkin"], c["istem"]) for c in cekimler],
                         [(1, False, "Fener, bolum 1"), (2, False, "Fener, bolum 1"), (3, True, "Fener, yeni")])
        kayit = json.loads((film / "senaryo.json").read_text(encoding="utf-8"))
        self.assertEqual((kayit["sahneler"][0]["istem"], kayit["sahneler"][0]["tohum"]), ("Fener, yeni", 77))

    def test_yeniden_cekim_cikmazsa_onceki_cekim_onayda_kalir(self):
        film_dir, gorulen = self.filmler / "film_1", []
        ilk = []
        def sonra(film_dir):
            for _ in range(100):  # adres ayni kaldigi icin uyariyi bekle
                time.sleep(0.05)
                d = so.json_oku(film_dir / "film_durum.json") or {}
                if d.get("durum") == "onay_bekliyor" and d.get("uyari"):
                    ilk.append(d["uyari"])
                    (film_dir / "onay.signal").write_text("X", encoding="ascii")
                    return
        def once(film_dir):
            self.sinyal("retry")(film_dir)
            sonra(film_dir)
        t = self.kararlar(film_dir, [once], gorulen)
        ok, motor, film = self.uret("film_1", ornek_senaryo(1), ["tamam", "cokme"], onayli_mod=True)
        t.join(timeout=5)
        self.assertTrue(ok, self.hata)
        self.assertIn("Önceki çekim duruyor", ilk[0])
        self.assertEqual(fc.etkin_kunye(film, 1)["no"], 1)

    def test_onaylanmadan_kapanan_sahne_yeniden_sorulur(self):
        def dur(film_dir):
            (film_dir / "DUR").write_text("DUR", encoding="ascii")
        film_dir = self.filmler / "film_1"
        t = self.kararlar(film_dir, [dur], [])
        ok, _, film = self.uret("film_1", ornek_senaryo(2), onayli_mod=True)
        t.join(timeout=5)
        self.assertFalse(ok)
        (film / "DUR").unlink()
        gorulen = []
        t = self.kararlar(film_dir, [self.sinyal("onay"), self.sinyal("onay")], gorulen)
        ok, motor, _ = self.uret("film_1", ornek_senaryo(2), onayli_mod=True)
        t.join(timeout=5)
        self.assertTrue(ok, self.hata)
        self.assertEqual((len(gorulen), len(motor.cekimler)), (2, 1))


if __name__ == "__main__":
    unittest.main()
