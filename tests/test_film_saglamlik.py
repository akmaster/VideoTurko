#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_film_saglamlik.py: acik dosya (Windows), dolu disk, bozuk kayit ve yarista filmin ve cekimlerin korunmasi."""

import builtins
import contextlib
import errno
import json
import os
import shutil
import unittest
from pathlib import Path
from unittest.mock import patch

from film_sahte_motor import SahteMotor, motorla, ornek_senaryo, otomatik_film, sahte_avi, sahte_birlestir, sahte_son_kare
from test_film_yeniden import FilmDegisiklikTabani
from test_sahne_onbellek import FilmTestTabani

import film_cekimler as fc
import film_islemleri as fi
import film_kosu
import sahne_onbellek as so


def dolu(*_, **__):
    raise OSError(errno.ENOSPC, "No space left on device")


@contextlib.contextmanager
def acik(*yollar, yazilamaz=False, ne_zaman=lambda: True):
    """Windows: dosya baska bir programda acik. Yeri degistirilemez, silinemez; yazilamaz=True ise yazmaya da acilamaz."""
    yollar = {str(y) for y in yollar}
    asil_replace, asil_unlink, asil_open = os.replace, Path.unlink, builtins.open

    def _kilitli(*y):
        return bool({str(x) for x in y} & yollar) and ne_zaman()

    def _replace(k, h):
        if _kilitli(k, h):
            raise PermissionError(errno.EACCES, "acik", str(h))
        return asil_replace(k, h)

    def _unlink(p, missing_ok=False):
        if _kilitli(p) and p.exists():
            raise PermissionError(errno.EACCES, "acik", str(p))
        return asil_unlink(p, missing_ok=missing_ok)

    def _open(yol, kip="r", *a, **k):
        if yazilamaz and set(str(kip)) & set("wa+") and _kilitli(yol):
            raise PermissionError(errno.EACCES, "acik", str(yol))
        return asil_open(yol, kip, *a, **k)

    with patch.object(os, "replace", _replace), patch.object(Path, "unlink", _unlink), \
            patch.object(builtins, "open", _open), patch.object(fc, "_BEKLEMELER", (0.0,)):
        yield


class TestAcikDosya(FilmDegisiklikTabani):
    def uygulaniyor(self):
        return (so.json_oku(self.film / fi.ISLEM_ADI) or {}).get("asama") == "uygulaniyor"

    def test_film_baska_programda_acikken_acik_hata_ve_eski_film(self):
        """Oynatici filmi yazmaya da kapatmis: hicbir sey degismez, yeni cekim saklanir, nedeni soylenir."""
        with acik(fc.film_yolu(self.film), yazilamaz=True):
            r = self.yeniden()
        self.assertEqual(r["sonuc"], "hata")
        for cumle in ("Bir dosya başka bir programda açık.", "Film eski hâliyle duruyor.", "sahne 3"):
            self.assertIn(cumle, r["mesaj"])
        self.assertIn("kapatıp yeniden deneyin", r["cozum"])
        self.assertEqual(self.hal(), self.ilk_hal)
        self.assertEqual(self.durum(self.film)["durum"], "tamamlandi")
        self.assertFalse((self.film / fi.ISLEM_ADI).exists())
        self.assertFalse(fc.surum_yolu(self.film).exists())
        r = self.yap(fi.cekim_sec, 3, r["cekimler"]["3"])
        self.assertEqual((r["sonuc"], self.motor.cekimler), ("tamam", []), "saklanan cekim yeniden uretilmeden filme girer")

    def test_yer_degistirirken_acilan_dosya_kapaninca_degisiklik_tamamlanir(self):
        with acik(fc.film_yolu(self.film), yazilamaz=True, ne_zaman=self.uygulaniyor):
            r = self.yeniden()
            d = self.durum(self.film)
            self.assertEqual((r["sonuc"], d["durum"], d["son_islem"]), ("yarida_kaldi", "tamamlandi", r))
            self.assertIn("yarım kaldı", r["mesaj"])
            self.assertIn("başka bir programda açık", r["mesaj"])
            self.assertEqual(fc.film_yolu(self.film).read_bytes(), self.ilk_hal[1], "film dosyasi bozulmaz")
            with self.assertRaises(PermissionError):
                fi.kurtar(self.film, kok=self.kok)
        self.assertTrue(fi.kurtar(self.film, kok=self.kok))
        self.assertEqual(self.durum(self.film)["son_islem"]["mesaj"], "Sahne 3 yeniden çekildi.")
        self.assertNotEqual(self.video(self.film, 3), self.ilk_hal[0][2])
        self.assertNotEqual(fc.film_yolu(self.film).read_bytes(), self.ilk_hal[1])
        self.assertEqual(fc.surumleri_listele(self.film)[0]["dosya"].read_bytes(), self.ilk_hal[1])

    def test_surume_donerken_iki_dosya_da_acik(self):
        """Film ve donulen surum tarayicida oynuyor: icerik yerinde yazilir, iki surum de durur."""
        self.yeniden()
        yeni_film = fc.film_yolu(self.film).read_bytes()
        with acik(fc.film_yolu(self.film), self.film / "surumler" / "1.mp4"):
            self.assertEqual(self.yap(fi.surum_sec, 1)["sonuc"], "tamam")
        self.assertEqual(self.hal()[:2], self.ilk_hal[:2])
        self.assertEqual([(s["no"], s["etkin"], s["dosya"].read_bytes()) for s in fc.surumleri_listele(self.film)],
                         [(1, True, self.ilk_hal[1]), (2, False, yeni_film)])
        self.assertEqual(self.yap(fi.surum_sec, 2)["sonuc"], "tamam")
        self.assertEqual([s["dosya"].read_bytes() for s in fc.surumleri_listele(self.film)], [self.ilk_hal[1], yeni_film])

    def test_bosaltilan_kaynak_sonraki_denemede_iyi_videoyu_ezmez(self):
        """Saklanan cekimin videosu indirilirken filme alinir: silinemeyen kaynak bosaltilir. Ayni anda baska bir
        dosya yuzunden is yarida kalirsa ikinci deneme bos dosyayi videonun ustune koymamali."""
        self.yeniden()
        saklanan = self.film / "sahne_3" / "cekimler" / "1" / "video.avi"
        with acik(saklanan), acik(self.film / "sahne_3" / "cekim.json", yazilamaz=True, ne_zaman=self.uygulaniyor):
            self.assertEqual(self.yap(fi.cekim_sec, 3, 1)["sonuc"], "yarida_kaldi")
        fi.kurtar(self.film, kok=self.kok)
        self.assertEqual(self.video(self.film, 3), self.ilk_hal[0][2])
        self.assertTrue(so.klip_saglam(self.film / "sahne_3" / "video.avi", so.kunye_oku(self.film / "sahne_3")))

    def test_cekim_degistirilirken_biten_onizleme_yeni_cekimin_sanilmaz(self):
        self.yeniden()
        onizleme, asil = self.film / "sahne_3" / "preview.mp4", fc._kopyala
        def _kopyala(kaynak, hedef):
            asil(kaynak, hedef)
            if kaynak.name == "video.avi":
                onizleme.write_bytes(b"onceki cekim" * 2000)
        with patch.object(fc, "_kopyala", _kopyala):
            self.assertEqual(self.yap(fi.cekim_sec, 3, 1)["sonuc"], "tamam")
        self.assertFalse(onizleme.exists())

    def test_degistirilmekte_olan_durum_dosyasi_yok_sayilmaz(self):
        asil, kalan = Path.read_text, [3]
        def _oku(p, *a, **k):
            if p.name == "film_durum.json" and kalan[0]:
                kalan[0] -= 1
                raise PermissionError(errno.EACCES, "degistiriliyor")
            return asil(p, *a, **k)
        with patch.object(Path, "read_text", _oku):
            self.assertEqual((so.json_oku(self.film / "film_durum.json") or {}).get("durum"), "tamamlandi")


class TestDiskDolu(FilmDegisiklikTabani):
    def test_eskiyi_saklayacak_yer_yoksa_hicbir_sey_degismez(self):
        with patch.object(shutil, "disk_usage", lambda _: shutil._ntuple_diskusage(10**12, 10**12 - 1000, 1000)), \
                patch.object(film_kosu, "EN_AZ_BOS_YER", 0, create=True):
            r = self.yeniden()
        self.assertEqual(r["sonuc"], "hata")
        self.assertIn("Diskte yer kalmadı.", r["mesaj"])
        self.assertIn("sahne 3", r["mesaj"])
        self.assertEqual(self.hal(), self.ilk_hal)
        self.assertFalse(fc.surum_yolu(self.film).exists(), "yarim film yer kaplamaz")
        self.assertFalse((self.film / fi.ISLEM_ADI).exists())

    def test_yer_yokken_dakikalarca_uretilmez(self):
        with patch.object(shutil, "disk_usage", lambda _: shutil._ntuple_diskusage(10**12, 10**12 - 1000, 1000)):
            r = self.yeniden()
        self.assertEqual((r["sonuc"], r["hata_turu"], self.motor.cekimler), ("hata", "DISK_DOLU", []))
        self.assertIn("Diskte yer kalmadı", r["mesaj"])
        self.assertEqual(self.hal(), self.ilk_hal)

    def test_yer_degistirirken_disk_dolarsa_yer_acilinca_tamamlanir(self):
        asil = shutil.copy2
        def _kopyala(k, h, **ek):
            if so.json_oku(self.film / fi.ISLEM_ADI)["asama"] == "uygulaniyor":
                Path(h).write_bytes(b"yarim")
                dolu()
            return asil(k, h, **ek)
        with patch.object(shutil, "copy2", _kopyala):
            r = self.yeniden()
        self.assertEqual((r["sonuc"], self.durum(self.film)["durum"]), ("yarida_kaldi", "tamamlandi"))
        self.assertIn("Diskte yer kalmadı.", r["mesaj"])
        self.assertTrue(fi.kurtar(self.film, kok=self.kok))
        self.assertEqual(self.durum(self.film)["son_islem"]["sonuc"], "tamam")
        self.assertEqual((self.film / "sahne_3" / "cekimler" / "1" / "video.avi").read_bytes(), self.ilk_hal[0][2])
        self.assertEqual(fc.surumleri_listele(self.film)[0]["dosya"].read_bytes(), self.ilk_hal[1])

    def test_durum_yazilamazsa_biten_film_yarim_kaldi_sayilmaz(self):
        """Disk tam dolunca is de durumu da yazilamaz. Yer acilinca film yine "tamamlandi" gorunmeli."""
        asil, doldu = so.json_yaz, []
        def _yaz(yol, veri):
            if doldu:
                dolu()
            return asil(yol, veri)
        def birlestir(*_, **__):
            doldu.append(1)
            dolu()
        with patch.object(so, "json_yaz", _yaz):
            self.yeniden(birlestir=birlestir)
        fi.kurtar(self.film, kok=self.kok)
        d = self.durum(self.film)
        self.assertEqual((d["durum"], d["hata"]), ("tamamlandi", None))
        self.assertEqual(self.hal(), self.ilk_hal)

    def test_acik_film_yerine_yazilirken_yer_yetmezse_eskisi_bozulmaz(self):
        film, yeni = fc.film_yolu(self.film), self.kok / "yeni.mp4"
        yeni.write_bytes(b"Y" * (film.stat().st_size + 5000))
        asil = builtins.open
        class Dolu:
            """Buyutulemeyen dosya: var olan bayta yazilir, sonrasina yer yoktur."""
            def __init__(self, f):
                self.f, self.boy = f, os.fstat(f.fileno()).st_size
            def __enter__(self):
                return self
            def __exit__(self, *_):
                self.f.close()
            def __getattr__(self, ad):
                return getattr(self.f, ad)
            def truncate(self, n=None):
                return dolu() if (self.f.tell() if n is None else n) > self.boy else self.f.truncate(n)
            def write(self, b):
                sigan = max(0, self.boy - self.f.tell())
                self.f.write(b[:sigan])
                return dolu() if len(b) > sigan else len(b)
        def _open(yol, kip="r", *a, **k):
            f = asil(yol, kip, *a, **k)
            return Dolu(f) if str(yol) == str(film) and "+" in kip else f
        with acik(film), patch.object(builtins, "open", _open):
            with self.assertRaises(OSError):
                fc.yerine_koy(yeni, film)
        self.assertEqual(film.read_bytes(), self.ilk_hal[1])
        self.assertTrue(yeni.is_file())


class TestBozukKayit(FilmDegisiklikTabani):
    def test_surum_kaydi_bozulunca_eski_surum_ezilmez(self):
        self.yeniden(tohum=99)
        ikinci = fc.film_yolu(self.film).read_bytes()
        (self.film / "surumler" / "surumler.json").write_text("{yarim", encoding="utf-8")
        self.yeniden(tohum=100)
        self.assertEqual([(s["no"], s["etkin"], s["dosya"].read_bytes()) for s in fc.surumleri_listele(self.film)],
                         [(1, False, self.ilk_hal[1]), (2, False, ikinci), (3, True, fc.film_yolu(self.film).read_bytes())])

    def test_senaryo_okunamazsa_ustune_yazilmaz(self):
        """Dosya tam o anda kilitli diye bos senaryo yazilirsa filmin istemleri kaybolur."""
        asil = so.json_oku
        def _oku(yol):
            if yol.name == "senaryo.json" and (asil(self.film / fi.ISLEM_ADI) or {}).get("asama") == "uygulaniyor":
                return None
            return asil(yol)
        with patch.object(so, "json_oku", _oku):
            r = self.yap(fi.yeniden_birlestir, False)
        self.assertEqual(r["sonuc"], "yarida_kaldi")
        self.assertEqual(self.senaryo(), self.ilk_hal[2])
        fi.kurtar(self.film, kok=self.kok)
        self.assertEqual(self.senaryo(), {**self.ilk_hal[2], "ses_esitle": False})

    def test_kunyesi_kaybolan_cekim_baska_cekimin_yerine_saklanmaz(self):
        self.yeniden(tohum=99)
        ikinci = self.video(self.film, 3)
        (self.film / "sahne_3" / "cekim.json").unlink()
        self.yeniden(tohum=100)
        kalan = {c["klasor"].joinpath("video.avi").read_bytes() for c in fc.cekimleri_listele(self.film, 3)}
        self.assertEqual(kalan, {self.ilk_hal[0][2], ikinci, self.video(self.film, 3)})

    def test_cekimi_silinmis_gunluk_filmi_kilitlemez(self):
        """Yer degistirirken Studio kapandi, kullanici yer acmak icin cekim klasorunu sildi: is tamamlanamaz ama
        film bir daha dokunulamaz hale gelmemeli."""
        so.json_yaz(self.film / fi.ISLEM_ADI, {
            "tur": "cekim_sec", "sahne": 3, "cekim": 2, "hedefler": [3], "asama": "uygulaniyor", "etkinlesecek": {"3": 2},
            "girdiler": {}, "ses_esitle": True, "film": None, "uyari": None, "onceki": {"durum": "tamamlandi"}})
        self.assertTrue(fi.kurtar(self.film, kok=self.kok))
        d = self.durum(self.film)
        self.assertEqual((d["durum"], d["son_islem"]["sonuc"]), ("tamamlandi", "hata"))
        self.assertIn("çekim 2 bulunamadı", d["son_islem"]["mesaj"])
        self.assertEqual(self.hal(), self.ilk_hal)
        self.assertEqual(self.yeniden()["sonuc"], "tamam")

    def test_ortadaki_sahne_eksikse_zincir_orada_biter(self):
        shutil.rmtree(self.film / "sahne_3")
        self.assertEqual(fi.hedef_sahneler(self.film, self.senaryo(), 2, "bagli"), [2])


class TestKullanilmayanVideo(FilmTestTabani):
    """Motor hata verse de diskte bir video.avi birakabilir."""

    def test_bozuk_yazilan_video_surdurunce_hazir_sayilmaz(self):
        ok, _, film = self.uret("film_1", ornek_senaryo(2), ["karolu", "karolu"])
        self.assertFalse(ok)
        self.assertEqual(self.durum(film)["hata_turu"], "TILING_HATASI")
        self.assertIsNone(fc.etkin_kunye(film, 1), "kullanilmayan video filmdeki cekim degildir")
        ok, motor, film = self.uret("film_1", ornek_senaryo(2))
        self.assertTrue(ok, self.hata)
        self.assertEqual(len(motor.cekimler), 2)
        self.assertEqual([p.name for p in film.rglob("*bozuk*")], [], "artik kalmaz")

    def test_yarim_devir_karesi_kullanilmaz(self):
        """FFmpeg son kareyi yarida birakirsa (disk dolu) sonraki sahne bozuk goruntuden baslamamali."""
        def yarim(_video, png):
            Path(png).write_bytes(b"\x89PNG yarim")
            return False
        motor = SahteMotor()
        with contextlib.ExitStack() as yigin:
            for y in motorla(self.kok, motor):
                yigin.enter_context(y)
            yigin.enter_context(patch.object(otomatik_film, "son_kare_cikar", yarim))
            ok, _, hata = otomatik_film.calistir_senaryo(ornek_senaryo(2), film_dir=self.filmler / "film_1")
        self.assertFalse(ok)
        self.assertIn("son karesi alınamadı", hata)
        self.assertEqual(len(motor.cekimler), 1)

    def test_son_karesi_sonradan_cikarilan_cekimin_gecisi_kopuk_sayilmaz(self):
        """Kaynak filmde son kare cikarilamamisti; kopyada cikarildi. Kunye bunu bilmeli."""
        _, _, f1 = self.uret("film_1", ornek_senaryo(1))
        (f1 / "sahne_1" / "devir_kare_1.png").unlink()
        so.kunyeye_ekle(f1 / "sahne_1", devir_kare_sha256=None)
        ok, motor, f2 = self.uret("film_2", ornek_senaryo(2))
        self.assertTrue(ok, self.hata)
        self.assertEqual(len(motor.cekimler), 1)
        self.assertFalse(fc.gecis_kopuk(fc.etkin_kunye(f2, 1), fc.etkin_kunye(f2, 2)))

    def test_silinmesi_geciken_istem_dosyasi_yok_sayilmaz(self):
        """Virus tarayicisi yeni yazilan dosyayi kisa sure tutar: kullanicinin duzelttigi istem kaybolmamali."""
        yol = self.kok / "guncel_istem.txt"
        yol.write_text("Yeni istem", encoding="utf-8")
        asil, kalan = Path.unlink, [2]
        def _unlink(p, missing_ok=False):
            if p == yol and kalan[0]:
                kalan[0] -= 1
                raise PermissionError(errno.EACCES, "taraniyor")
            return asil(p, missing_ok=missing_ok)
        with patch.object(Path, "unlink", _unlink):
            self.assertEqual(otomatik_film._sinyal_al(yol), "Yeni istem")
        self.assertFalse(yol.exists())


if __name__ == "__main__":
    unittest.main()
