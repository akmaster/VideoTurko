#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_film_yeniden.py: biten filmde sahneyi yeniden cekme, cekim secme, surumler, yarida kalan isi toparlama."""

import json
import os
import shutil
import unittest
from pathlib import Path
from unittest.mock import patch

from film_sahte_motor import SahteMotor, motorla, ornek_senaryo, otomatik_film, sahte_birlestir
from test_sahne_onbellek import FilmTestTabani

import film_cekimler as fc
import film_islemleri as fi
import sahne_onbellek as so


class FilmDegisiklikTabani(FilmTestTabani):
    def setUp(self):
        super().setUp()
        _, _, self.film = self.uret("film_1", ornek_senaryo(4))
        self.ilk_hal = self.hal()

    def yap(self, islev, *args, sonuclar=(), cekerken=None, birlestir=sahte_birlestir):
        """film_islemleri islevini sahte motorla calistirir; motoru self.motor'a koyar."""
        self.motor = SahteMotor(sonuclar, cekerken)
        yamalar = motorla(self.kok, self.motor, birlestir)
        for y in yamalar:
            y.start()
        try:
            return islev(self.film, *args, kok=self.kok, son_kare_cikar=otomatik_film.son_kare_cikar,
                         klipleri_birlestir=otomatik_film.klipleri_birlestir)()
        finally:
            for y in reversed(yamalar):
                y.stop()

    def yeniden(self, sahne=3, tohum=99, istem=None, kapsam="yalniz", **ek):
        istem = istem or self.senaryo()["sahneler"][sahne - 1]["istem"]
        return self.yap(fi.yeniden_cek, sahne, tohum, istem, kapsam, **ek)

    def senaryo(self):
        return json.loads((self.film / "senaryo.json").read_text(encoding="utf-8"))

    def hal(self):
        """Kullanicinin izledigi her sey: filmdeki klipler, birlesik film, senaryo."""
        return ([self.video(self.film, n) for n in range(1, 5)], fc.film_yolu(self.film).read_bytes(), self.senaryo())

    def dosyalar(self):
        return {str(p.relative_to(self.film)): p.read_bytes() for p in self.film.rglob("*") if p.is_file()}

    def cekilenler(self):
        return [Path(c["Cikti"]).relative_to(self.film).parts[0] for c in self.motor.cekimler]


class TestKapsamlar(FilmDegisiklikTabani):
    def test_yalniz(self):
        r = self.yeniden(kapsam="yalniz")
        self.assertEqual((r["sonuc"], r["cekimler"]), ("tamam", {"3": 2}))
        self.assertEqual(self.cekilenler(), ["sahne_3"])
        videolar, film, senaryo = self.hal()
        self.assertEqual([a == b for a, b in zip(videolar, self.ilk_hal[0])], [True, True, False, True])
        self.assertNotEqual(film, self.ilk_hal[1])
        self.assertEqual(senaryo["sahneler"][2]["tohum"], 99)
        # Onceki cekim ve onceki film duruyor.
        self.assertEqual((self.film / "sahne_3" / "cekimler" / "1" / "video.avi").read_bytes(), self.ilk_hal[0][2])
        surumler = fc.surumleri_listele(self.film)
        self.assertEqual([(s["no"], s["etkin"]) for s in surumler], [(1, False), (2, True)])
        self.assertEqual(surumler[0]["dosya"].read_bytes(), self.ilk_hal[1])
        self.assertEqual(list(self.film.glob("*_birlesik.mp4")), [fc.film_yolu(self.film)], "kokte tek film")
        # 4. sahne artik 3. sahnenin son karesinden baslamiyor.
        self.assertTrue(fc.gecis_kopuk(fc.etkin_kunye(self.film, 3), fc.etkin_kunye(self.film, 4)))
        d = self.durum(self.film)
        self.assertEqual((d["durum"], d["yeniden_cekim"], d["son_islem"]["sonuc"]), ("tamamlandi", None, "tamam"))

    def test_yalniz_sonrasi_surdurme_sonraki_sahneyi_cekmez(self):
        self.yeniden(kapsam="yalniz")
        once = self.hal()[0]
        _, motor, _ = self.uret("film_1", self.senaryo())
        self.assertEqual(motor.cekimler, [])
        self.assertEqual(self.hal()[0], once)
        # Senaryo sonradan degisirse kabul edilen kopukluk gecersizdir: zincir yeniden kurulur.
        senaryo = self.senaryo()
        senaryo["sahneler"][2]["tohum"] = 100
        _, motor, _ = self.uret("film_1", senaryo)
        self.assertEqual(len(motor.cekimler), 2)

    def test_bagli_zinciri_da_ceker(self):
        r = self.yeniden(sahne=2, kapsam="bagli")
        self.assertEqual(r["cekimler"], {"2": 2, "3": 2, "4": 2})
        self.assertEqual(self.cekilenler(), ["sahne_2", "sahne_3", "sahne_4"])
        self.assertEqual([c["Seed"] for c in self.motor.cekimler], ["99", "42", "42"], "yalniz istenen sahnenin tohumu degisir")
        self.assertEqual(self.video(self.film, 1), self.ilk_hal[0][0])
        for n in (3, 4):
            self.assertFalse(fc.gecis_kopuk(fc.etkin_kunye(self.film, n - 1), fc.etkin_kunye(self.film, n)))

    def test_bagli_kesmede_durur(self):
        senaryo = ornek_senaryo(5)
        senaryo["sahneler"][3]["baglanti"] = "kesme"
        _, _, self.film = self.uret("film_2", senaryo)
        self.yeniden(sahne=2, kapsam="bagli")
        self.assertEqual(self.cekilenler(), ["sahne_2", "sahne_3"])

    def test_uc_kilitli(self):
        ilk4 = (self.film / "sahne_4" / "ilk_kare.png").read_bytes()
        r = self.yeniden(kapsam="uc_kilitli")
        self.assertEqual(r["sonuc"], "tamam")
        self.assertEqual(self.cekilenler(), ["sahne_3"])
        self.assertEqual((self.film / "sahne_3" / "son_kare.png").read_bytes(), ilk4)
        self.assertIn("EndImg", self.motor.cekimler[0])
        self.assertFalse(fc.gecis_kopuk(fc.etkin_kunye(self.film, 3), fc.etkin_kunye(self.film, 4)))
        _, motor, _ = self.uret("film_1", self.senaryo())
        self.assertEqual(motor.cekimler, [], "kilitli cekim ve sonrasi surdururken hazir")

    def test_istem_degisir(self):
        self.yeniden(istem="Fener, gun batimi", tohum=42)
        s = self.senaryo()["sahneler"][2]
        self.assertEqual((s["istem"], s["ozgun_istem"], s["tohum"]), ("Fener, gun batimi", "Fener, bolum 3", 42))

    def test_kunyesiz_eski_film(self):
        for n in range(1, 5):
            (self.film / f"sahne_{n}" / "cekim.json").unlink()
            for kare in (self.film / f"sahne_{n}").glob("ilk_kare.*"):
                kare.unlink()
        shutil.rmtree(self.film / "surumler")
        kare3 = (self.film / "sahne_3" / "devir_kare_3.png").read_bytes()
        self.yeniden(kapsam="yalniz")
        self.assertEqual([c["no"] for c in fc.cekimleri_listele(self.film, 3)], [1, 2])
        self.assertEqual([s["no"] for s in fc.surumleri_listele(self.film)], [1, 2])
        # Ucu kilitli cekim, 4. sahnenin gercekte basladigi eski kareye kilitlenir.
        self.yeniden(kapsam="uc_kilitli", tohum=101)
        self.assertEqual((self.film / "sahne_3" / "son_kare.png").read_bytes(), kare3)
        _, motor, _ = self.uret("film_1", self.senaryo())
        self.assertEqual(motor.cekimler, [])


class TestBasarisizlik(FilmDegisiklikTabani):
    def degismedi(self, r, sonuc):
        self.assertEqual(r["sonuc"], sonuc)
        self.assertEqual(self.hal(), self.ilk_hal)
        d = self.durum(self.film)
        self.assertEqual((d["durum"], d["hata"], d["yeniden_cekim"]), ("tamamlandi", None, None))
        self.assertEqual(d["son_islem"], r)
        self.assertFalse((self.film / fi.ISLEM_ADI).exists())
        self.assertEqual([s["no"] for s in fc.surumleri_listele(self.film)], [1])

    def test_vram(self):
        r = self.yeniden(sonuclar=["vram", "vram"])
        self.degismedi(r, "hata")
        self.assertEqual(r["hata_turu"], "VRAM_YETSIZLIGI")
        self.assertIn("eski hâliyle", r["mesaj"])

    def test_zincirin_ortasinda_hata_sonra_ayni_tohumla_kaldigi_yerden(self):
        r = self.yeniden(sahne=2, kapsam="bagli", sonuclar=["tamam", "cokme"])
        self.degismedi(r, "hata")
        self.assertIn("sahne 2", r["mesaj"])
        r = self.yeniden(sahne=2, kapsam="bagli", tohum=r["tohum"])
        self.assertEqual(r["sonuc"], "tamam")
        self.assertEqual(self.cekilenler(), ["sahne_3", "sahne_4"], "biten sahne bir daha cekilmez")
        self.assertEqual(r["cekimler"], {"2": 2, "3": 2, "4": 2})

    def test_denetimden_kalan_cekim_filme_girmez_ama_saklanir(self):
        r = self.yeniden(sonuclar=["red"])
        self.degismedi(r, "korundu")
        self.assertEqual([(c["no"], c["kapi"]["sonuc"]) for c in fc.cekimleri_listele(self.film, 3)], [(1, "GECTI"), (2, "RED")])
        r = self.yap(fi.cekim_sec, 3, 2)
        self.assertEqual(r["sonuc"], "tamam")
        self.assertEqual(fc.etkin_kunye(self.film, 3)["no"], 2)

    def test_durdurma(self):
        def dur(sira, _p):
            (self.film / "DUR").write_text("DUR", encoding="ascii")
        r = self.yeniden(sahne=2, kapsam="bagli", cekerken=dur)
        (self.film / "DUR").unlink()
        self.degismedi(r, "durduruldu")

    def test_birlestirme_hatasi(self):
        def bozuk(klipler, cikti, rapor=None, **_):
            Path(cikti).write_bytes(b"yarim")
            rapor["hata"] = "Disk dolu."
            return False
        r = self.yeniden(birlestir=bozuk)
        self.degismedi(r, "hata")
        self.assertIn("Disk dolu.", r["mesaj"])
        self.assertEqual(len(fc.cekimleri_listele(self.film, 3)), 2, "yeni cekim saklanir")

    def test_beklenmeyen_hata(self):
        def patla(*_, **__):
            raise OSError("aygitta yer kalmadi")
        self.degismedi(self.yeniden(birlestir=patla), "hata")

    def test_bozuk_klip_sessizce_atlanmaz(self):
        avi = self.film / "sahne_2" / "video.avi"
        avi.write_bytes(b"\0" * 300_000)
        r = self.yap(fi.yeniden_birlestir, True)
        self.assertEqual(r["sonuc"], "hata")
        self.assertIn("Sahne 2", r["mesaj"])
        self.assertEqual(fc.film_yolu(self.film).read_bytes(), self.ilk_hal[1])


class TestSecmeVeSurum(FilmDegisiklikTabani):
    def test_eski_cekime_donunce_film_eskisiyle_ayni(self):
        self.yeniden()
        r = self.yap(fi.cekim_sec, 3, 1)
        self.assertEqual(self.motor.cekimler, [])
        self.assertEqual(r["mesaj"], "Sahne 3, çekim 1 filme alındı.")
        videolar, film, senaryo = self.hal()
        self.assertEqual((videolar, film), self.ilk_hal[:2])
        self.assertEqual(senaryo["sahneler"][2]["tohum"], 42)
        self.assertEqual([(c["no"], c["etkin"]) for c in fc.cekimleri_listele(self.film, 3)], [(1, True), (2, False)])
        self.assertFalse(fc.gecis_kopuk(fc.etkin_kunye(self.film, 3), fc.etkin_kunye(self.film, 4)))
        self.assertEqual([s["no"] for s in fc.surumleri_listele(self.film) if s["etkin"]], [3])

    def test_yeniden_birlestir_ses_ayarini_saklar(self):
        r = self.yap(fi.yeniden_birlestir, False)
        self.assertEqual(r["sonuc"], "tamam")
        self.assertIn(b"ses_esitle=False", fc.film_yolu(self.film).read_bytes())
        self.assertFalse(self.senaryo()["ses_esitle"])
        self.assertEqual(self.durum(self.film)["rapor"]["film_lufs"], -16.0)

    def test_yarim_filmde_yalniz_cekim_degisir(self):
        shutil.rmtree(self.film / "sahne_4")
        fc.film_yolu(self.film).unlink()
        shutil.rmtree(self.film / "surumler")
        so.json_yaz(self.film / "film_durum.json", {**self.durum(self.film), "durum": "durduruldu", "birlesik_film": None})
        r = self.yeniden(sahne=2)
        self.assertEqual(r["sonuc"], "tamam")
        self.assertFalse(fc.film_yolu(self.film).exists())
        self.assertEqual(self.durum(self.film)["durum"], "durduruldu")
        _, motor, _ = self.uret("film_1", self.senaryo())
        self.assertEqual([Path(c["Cikti"]).parent.name for c in motor.cekimler], ["sahne_4"])


class TestSurumeDonme(FilmDegisiklikTabani):
    """Onceki surume donunce o gunku birlesik dosya ve onu olusturan cekimler geri gelir; hicbir sey uretilmez."""

    def surume(self, no, **ek):
        def birlestirme_yok(*_, **__):
            raise AssertionError("surume donerken film yeniden birlestirilmez")
        return self.yap(fi.surum_sec, no, birlestir=birlestirme_yok, **ek)

    def surumler(self):
        return [(s["no"], s["etkin"]) for s in fc.surumleri_listele(self.film)]

    def girdiler(self):
        s = self.senaryo()
        return [(x["istem"], fc.sahne_tohumu(s, x)) for x in s["sahneler"]]

    def test_gidis_ve_donus(self):
        ilk_girdiler, ilk_durum = self.girdiler(), self.durum(self.film)
        self.yeniden(sahne=2, kapsam="bagli", istem="Fener, firtina")
        yeni_hal, yeni_girdiler = self.hal(), self.girdiler()

        r = self.surume(1)
        self.assertEqual((r["sonuc"], r["tur"], r["mesaj"]), ("tamam", "surum_sec", "Sürüm 1 filme alındı."))
        self.assertEqual(r["cekimler"], {"2": 1, "3": 1, "4": 1})
        self.assertEqual(self.motor.cekimler, [])
        self.assertEqual(self.hal()[:2], self.ilk_hal[:2])
        self.assertEqual(self.girdiler(), ilk_girdiler)
        self.assertEqual(self.surumler(), [(1, True), (2, False)], "donmek yeni surum olusturmaz")
        self.assertEqual(list(self.film.glob("*_birlesik.mp4")), [fc.film_yolu(self.film)], "kokte tek film")
        d = self.durum(self.film)
        self.assertEqual((d["durum"], d["son_islem"], d["rapor"]), ("tamamlandi", r, ilk_durum["rapor"]))
        self.assertFalse((self.film / fi.ISLEM_ADI).exists())
        _, motor, _ = self.uret("film_1", self.senaryo())
        self.assertEqual(motor.cekimler, [], "surdurunce hicbir sahne yeniden cekilmez")

        self.surume(2)
        self.assertEqual(self.hal()[:2], yeni_hal[:2])
        self.assertEqual(self.girdiler(), yeni_girdiler)

    def test_eski_surumden_devam_edilince_hicbir_surum_ezilmez(self):
        self.yeniden(tohum=99)
        ikinci = fc.film_yolu(self.film).read_bytes()
        self.surume(1)
        self.yeniden(tohum=100)
        self.assertEqual(self.surumler(), [(1, False), (2, False), (3, True)])
        self.assertEqual([s["dosya"].read_bytes() for s in fc.surumleri_listele(self.film)],
                         [self.ilk_hal[1], ikinci, fc.film_yolu(self.film).read_bytes()])
        self.assertEqual([(c["no"], c["tohum"], c["etkin"]) for c in fc.cekimleri_listele(self.film, 3)],
                         [(1, 42, False), (2, 99, False), (3, 100, True)])

    def test_kayittan_onceki_filmin_yalniz_dosyasi_doner(self):
        shutil.rmtree(self.film / "surumler")  # surum kaydi tutulmadan once birlestirilmis film
        self.yeniden()
        klipler = self.hal()[0]
        self.assertEqual(fi.surum_farki(self.film, self.senaryo(), fc.surumleri_listele(self.film)[0]), ({}, False))
        self.assertEqual(self.surume(1)["sonuc"], "tamam")
        self.assertEqual(self.hal()[:2], (klipler, self.ilk_hal[1]))

    def test_cekimi_silinmis_surumde_kalanlar_doner(self):
        self.yeniden(sahne=2, kapsam="bagli")
        shutil.rmtree(self.film / "sahne_3" / "cekimler" / "1")
        (self.film / "sahne_4" / "cekimler" / "1" / "cekim.json").unlink()  # kunyesi olmayan cekim filme alinamaz
        self.assertEqual(fi.surum_farki(self.film, self.senaryo(), fc.surumleri_listele(self.film)[0]), ({2: 1}, False))
        r = self.surume(1)
        self.assertEqual((r["sonuc"], r["cekimler"]), ("tamam", {"2": 1}))
        self.assertEqual(fc.film_yolu(self.film).read_bytes(), self.ilk_hal[1])
        self.assertEqual([fc.etkin_kunye(self.film, n)["no"] for n in range(1, 5)], [1, 1, 2, 2])

    def test_olmayan_ya_da_simdiki_surum(self):
        once = self.dosyalar()
        for no in (1, 7):
            with self.assertRaisesRegex(FileNotFoundError, f"Sürüm {no} bulunamadı"):
                self.surume(no)
        self.assertEqual(self.dosyalar(), once)


class _Kapandi(BaseException):
    """Studio tam o anda kapandi."""


class TestKurtarma(FilmDegisiklikTabani):
    def her_adimda_kapat(self, islem, sonrasi=lambda neresi: None):
        """islem() diske dokundugu her adimda kesilir. Sonuc ya tamamen eski ya tamamen yeni film olmali."""
        eski_hal = self.hal()
        yedek = self.kok / "yedek"
        shutil.copytree(self.film, yedek)
        islem()
        yeni_hal = self.hal()
        self.assertNotEqual(yeni_hal[1], eski_hal[1])
        islevler = [(os, "replace"), (os, "fsync"), (Path, "unlink"), (Path, "rmdir"), (shutil, "copy2")]
        gorulen = {"eski": 0, "yeni": 0}
        adim = 0
        while True:
            adim += 1
            shutil.rmtree(self.film)
            shutil.copytree(yedek, self.film)
            sayac = [0]
            def kesici(asil):
                def _cagri(*a, **k):
                    sayac[0] += 1
                    if sayac[0] == adim:
                        raise _Kapandi()
                    return asil(*a, **k)
                return _cagri
            yamalar = [patch.object(m, ad, kesici(getattr(m, ad))) for m, ad in islevler]
            for y in yamalar:
                y.start()
            kesildi = False
            try:
                islem()
            except _Kapandi:
                kesildi = True
            finally:
                for y in yamalar:
                    y.stop()
            if not kesildi:
                break
            fi.kurtar(self.film, kok=self.kok)
            hal = self.hal()
            neresi = f"{adim}. adimda kesildi"
            self.assertIn(hal[:2], (eski_hal[:2], yeni_hal[:2]), neresi)
            yeni_mi = hal[1] == yeni_hal[1]
            gorulen["yeni" if yeni_mi else "eski"] += 1
            self.assertEqual(hal, yeni_hal if yeni_mi else eski_hal, neresi)
            if yeni_mi:
                sonrasi(neresi)
            d = self.durum(self.film)
            self.assertEqual((d["durum"], d["yeniden_cekim"]), ("tamamlandi", None), neresi)
            self.assertFalse((self.film / fi.ISLEM_ADI).exists(), neresi)
            self.assertFalse(fi.kurtar(self.film, kok=self.kok), "ikinci kez yapacak is kalmaz")
        self.assertGreater(gorulen["eski"], 5)
        self.assertGreater(gorulen["yeni"], 5)

    def test_yeniden_cekerken_kapansa_da_film_butun(self):
        def eskiler_duruyor(neresi):
            self.assertEqual([c["no"] for c in fc.cekimleri_listele(self.film, 3)], [1, 2], neresi)
            self.assertEqual((self.film / "sahne_3" / "cekimler" / "1" / "video.avi").read_bytes(), self.ilk_hal[0][2], neresi)
            self.assertEqual(fc.surumleri_listele(self.film)[0]["dosya"].read_bytes(), self.ilk_hal[1], neresi)
        self.her_adimda_kapat(lambda: self.yeniden(kapsam="bagli"), eskiler_duruyor)

    def test_surume_donerken_kapansa_da_film_butun(self):
        self.yeniden(kapsam="bagli")
        cekilen, film = self.hal()[0][2], fc.film_yolu(self.film).read_bytes()
        def yenileri_duruyor(neresi):
            self.assertEqual([(c["no"], c["etkin"]) for c in fc.cekimleri_listele(self.film, 3)], [(1, True), (2, False)], neresi)
            self.assertEqual((self.film / "sahne_3" / "cekimler" / "2" / "video.avi").read_bytes(), cekilen, neresi)
            self.assertEqual([(s["no"], s["etkin"]) for s in fc.surumleri_listele(self.film)], [(1, True), (2, False)], neresi)
            self.assertEqual(fc.surumleri_listele(self.film)[1]["dosya"].read_bytes(), film, neresi)
        self.her_adimda_kapat(lambda: self.yap(fi.surum_sec, 1), yenileri_duruyor)

    def test_is_surerken_dokunulmaz(self):
        so.json_yaz(self.film / fi.ISLEM_ADI, {"tur": "yeniden_cek", "asama": "hazirlaniyor", "onceki": {}})
        self.assertFalse(fi.kurtar(self.film, kok=self.kok, etkin_mi=lambda: True))
        self.assertTrue((self.film / fi.ISLEM_ADI).exists())

    def test_yarida_kalan_uretim_durduruldu_olur(self):
        yol = self.film / "film_durum.json"
        so.json_yaz(yol, {**self.durum(self.film), "durum": "calisiyor"})
        self.assertFalse(fi.kurtar(self.film, kok=self.kok, etkin_mi=lambda: False), "komut satirindan uretiliyor olabilir")
        os.utime(yol, (1, 1))
        self.assertTrue(fi.kurtar(self.film, kok=self.kok, etkin_mi=lambda: False))
        self.assertEqual((self.durum(self.film)["durum"], self.durum(self.film)["hata_turu"]), ("durduruldu", "SUNUCU_RESTART"))

    def test_windows_acik_dosya(self):
        """Tarayici filmi oynatirken dosya acik: yer degistirme reddedilir, icerik yerinde yazilir."""
        kilitli = {fc.film_yolu(self.film), self.film / "sahne_3" / "video.avi"}
        asil_replace, asil_unlink = os.replace, Path.unlink
        def _replace(k, h):
            if {Path(k), Path(h)} & kilitli:
                raise PermissionError(13, "acik")
            return asil_replace(k, h)
        def _unlink(p, missing_ok=False):
            if p in kilitli:
                raise PermissionError(13, "acik")
            return asil_unlink(p, missing_ok=missing_ok)
        with patch.object(os, "replace", _replace), patch.object(Path, "unlink", _unlink), \
             patch.object(fc, "_BEKLEMELER", (0.0,)):
            r = self.yeniden()
        self.assertEqual(r["sonuc"], "tamam")
        videolar, film, _ = self.hal()
        self.assertNotEqual(videolar[2], self.ilk_hal[0][2])
        self.assertNotEqual(film, self.ilk_hal[1])
        self.assertTrue(so.klip_saglam(self.film / "sahne_3" / "video.avi", so.kunye_oku(self.film / "sahne_3")))
        self.assertEqual((self.film / "sahne_3" / "cekimler" / "1" / "video.avi").read_bytes(), self.ilk_hal[0][2])


if __name__ == "__main__":
    unittest.main()
