#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_otomatik_film.py: Unit tests for scripts/otomatik_film.py
"""

import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import otomatik_film
from film_sahte_motor import SahteMotor, sahte_son_kare


class TestOtomatikFilm(unittest.TestCase):
    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp(prefix="vt_test_film_"))

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_kare_gecerli(self):
        self.assertTrue(otomatik_film.kare_gecerli(209))
        self.assertTrue(otomatik_film.kare_gecerli(192))
        self.assertTrue(otomatik_film.kare_gecerli(56))
        self.assertTrue(otomatik_film.kare_gecerli(5))
        self.assertFalse(otomatik_film.kare_gecerli(0))
        self.assertFalse(otomatik_film.kare_gecerli(100))
        self.assertFalse(otomatik_film.kare_gecerli(210))

    def test_ornek_senaryo_dict(self):
        sen = otomatik_film.ornek_senaryo_dict()
        self.assertIn("sahneler", sen)
        self.assertEqual(len(sen["sahneler"]), 3)
        self.assertEqual(sen["sahneler"][0]["kare"], 209)
        self.assertEqual(sen["sahneler"][1]["kare"], 192)

        hatalar = otomatik_film.senaryo_dogrula(sen)
        self.assertEqual(hatalar, [])

    def test_senaryo_dogrula_hatalar(self):
        # Boş sahneler
        hatalar = otomatik_film.senaryo_dogrula({"sahneler": []})
        self.assertTrue(any("en az 1 sahne" in h for h in hatalar))

        # Geçersiz çözünürlük
        hatalar = otomatik_film.senaryo_dogrula({
            "genislik": 500,
            "yukseklik": 300,
            "sahneler": [{"istem": "test", "kare": 209}]
        })
        self.assertIn("Genişlik ve yükseklik 32'nin katı olmalı, görüntü 640x384'ten küçük olmamalı.", hatalar)

        # Geçersiz kare sayısı
        hatalar = otomatik_film.senaryo_dogrula({
            "sahneler": [
                {"istem": "test 1", "kare": 250},
                {"istem": "test 2", "kare": 195}
            ]
        })
        self.assertEqual(hatalar, [
            "Sahne 1 çok uzun (250 kare). Tek sahnede en çok 243 kare üretilir.",
            "Sahne 2 için 195 kare seçilemez, en yakın uzunluk 192 kare.",
        ])

    def test_senaryo_dosyasi_ayristir_json(self):
        json_file = self.temp_dir / "senaryo.json"
        data = {
            "baslik": "Test Film",
            "tek_asama": True,
            "sahneler": [
                {"sahne": 1, "istem": "Sahne 1 istemi", "kare": 209},
                {"sahne": 2, "istem": "Sahne 2 istemi", "kare": 192}
            ]
        }
        json_file.write_text(json.dumps(data), encoding="utf-8")

        parsed = otomatik_film.senaryo_dosyasi_ayristir(json_file)
        self.assertEqual(parsed["baslik"], "Test Film")
        self.assertEqual(len(parsed["sahneler"]), 2)
        self.assertEqual(parsed["sahneler"][0]["kare"], 209)

    def test_senaryo_dosyasi_ayristir_txt(self):
        txt_file = self.temp_dir / "senaryo.txt"
        txt_content = (
            "# Yorum satiri\n"
            "One continuous shot... Sahne 1\n"
            "---\n"
            "One continuous shot... Sahne 2\n"
        )
        txt_file.write_text(txt_content, encoding="utf-8")

        parsed = otomatik_film.senaryo_dosyasi_ayristir(txt_file)
        self.assertEqual(len(parsed["sahneler"]), 2)
        self.assertEqual(parsed["sahneler"][0]["kare"], 209)
        self.assertEqual(parsed["sahneler"][1]["kare"], 192)
        self.assertIn("Sahne 1", parsed["sahneler"][0]["istem"])

    def test_calistir_senaryo_kuru(self):
        sen = otomatik_film.ornek_senaryo_dict()
        ok, res, msg = otomatik_film.calistir_senaryo(sen, kuru=True)
        self.assertTrue(ok)
        self.assertIn("Kuru test basariyla tamamlandi", msg)

    def test_senaryo_baglanti_turleri(self):
        # 1. Kesme türü sahne 2 için 209 kareye izin vermeli
        sen_kesme = {
            "sahneler": [
                {"sahne": 1, "istem": "Sahne 1 genis aci", "kare": 209, "baglanti": "metin"},
                {"sahne": 2, "istem": "Sahne 2 yakin cekim", "kare": 209, "baglanti": "kesme"}
            ]
        }
        hatalar = otomatik_film.senaryo_dogrula(sen_kesme)
        self.assertEqual(hatalar, [])

        # 2. Zincirleme türü sahne 2 için 226 kareyi reddetmeli (InitImg tavanı 209)
        sen_zincir_fazla = {
            "sahneler": [
                {"sahne": 1, "istem": "Sahne 1", "kare": 209, "baglanti": "metin"},
                {"sahne": 2, "istem": "Sahne 2", "kare": 226, "baglanti": "zincir"}
            ]
        }
        hatalar_zincir = otomatik_film.senaryo_dogrula(sen_zincir_fazla)
        self.assertEqual(hatalar_zincir, ["Sahne 2 çok uzun (226 kare). Zincirde en çok 209 kare üretilir."])

        # 3. Geçersiz bağlantı türü hata vermeli
        sen_gecersiz = {
            "sahneler": [
                {"sahne": 1, "istem": "Sahne 1", "kare": 209},
                {"sahne": 2, "istem": "Sahne 2", "kare": 192, "baglanti": "bilinmeyen"}
            ]
        }
        hatalar_gecersiz = otomatik_film.senaryo_dogrula(sen_gecersiz)
        self.assertEqual(hatalar_gecersiz, ["Sahne 2 geçişi zincir, kesme ya da erime olmalı."])

        # 4. Kuru çalıştırma karma senaryoda başarıyla doğrulanmalı
        sen_karma = {
            "baslik": "Karma Senaryo",
            "sahneler": [
                {"sahne": 1, "istem": "Sahne 1", "kare": 209, "baglanti": "metin"},
                {"sahne": 2, "istem": "Sahne 2", "kare": 209, "baglanti": "kesme"},
                {"sahne": 3, "istem": "Sahne 3", "kare": 192, "baglanti": "zincir"},
                {"sahne": 4, "istem": "Sahne 4", "kare": 209, "baglanti": "erime"}
            ]
        }
        ok, res, msg = otomatik_film.calistir_senaryo(sen_karma, kuru=True)
        self.assertTrue(ok)
        self.assertIn("Kuru test basariyla tamamlandi", msg)

    def test_onayli_mod_akisi(self):
        import threading
        import time
        from unittest.mock import patch

        film_dir = self.temp_dir / "film_onay_test"
        film_dir.mkdir(parents=True, exist_ok=True)

        sen = {
            "baslik": "Onay Test Film",
            "onayli_mod": True,
            "sahneler": [
                {"sahne": 1, "istem": "Sahne 1 istemi", "kare": 209},
                {"sahne": 2, "istem": "Sahne 2 istemi", "kare": 192}
            ]
        }

        # Arka plan thread ile onay döngüsünü simüle et
        def sinyal_gonderici():
            durum_dosyasi = film_dir / "film_durum.json"
            retry_yapildi = False

            for _ in range(50):
                time.sleep(0.15)
                if not durum_dosyasi.is_file():
                    continue
                try:
                    durum = json.loads(durum_dosyasi.read_text(encoding="utf-8"))
                except Exception:
                    continue

                if durum.get("durum") == "onay_bekliyor":
                    sahne_no = durum.get("bekleyen_sahne")
                    if sahne_no == 1 and not retry_yapildi:
                        # 1. Sahneyi önce beğenmeyip retry sinyali gönderelim
                        (film_dir / "guncel_istem.txt").write_text("Revize edilmis istem 1", encoding="utf-8")
                        (film_dir / "retry.signal").write_text("RETRY", encoding="ascii")
                        retry_yapildi = True
                    elif sahne_no == 1 and retry_yapildi:
                        # Yeniden üretildi, şimdi onayla
                        (film_dir / "onay.signal").write_text("APPROVE", encoding="ascii")
                    elif sahne_no == 2:
                        # 2. Sahnede erken birleştirme sinyali gönder
                        (film_dir / "birlestir.signal").write_text("STITCH", encoding="ascii")
                        break

        t = threading.Thread(target=sinyal_gonderici, daemon=True)
        t.start()

        motor = SahteMotor()
        with patch("subprocess.Popen", motor), \
             patch("otomatik_film.klipleri_birlestir", return_value=True), \
             patch("otomatik_film.son_kare_cikar", sahte_son_kare):

            fake_mp4 = film_dir / "test_birlesik.mp4"
            fake_mp4.write_bytes(b"FAKE_MP4_CONTENT")

            ok, final_yol, err = otomatik_film.calistir_senaryo(
                sen,
                film_dir=film_dir,
                cikti_film=fake_mp4,
                onayli_mod=True
            )

            self.assertTrue(ok, f"calistir_senaryo başarısız oldu: {err}")
            t.join(timeout=3)

            # Durum dosyasını oku ve doğrula
            durum_file = film_dir / "film_durum.json"
            self.assertTrue(durum_file.is_file())
            durum_son = json.loads(durum_file.read_text(encoding="utf-8"))
            self.assertEqual(durum_son["durum"], "tamamlandi")
            self.assertTrue(durum_son.get("onayli_mod"))
            self.assertEqual(len(motor.cekimler), 3)
            # Begenilmeyen cekim silinmez, saklanir.
            eski = film_dir / "sahne_1" / "cekimler" / "1"
            self.assertEqual((eski / "istem.txt").read_text(encoding="utf-8"), "Sahne 1 istemi")
            self.assertTrue((eski / "video.avi").is_file())

    def test_sahne_hata_teshis_kapi_red(self):
        sahne_dir = self.temp_dir / "sahne_teshis_test"
        sahne_dir.mkdir(parents=True, exist_ok=True)
        log_f = sahne_dir / "log.txt"
        log_f.write_text("KAPI RED: kare=107 gurultu=1.72 (<=1,5) orta_akis=1.47\n[VT-E-KAPI-RED] klip kabul edilmez", encoding="utf-8")

        teshis = otomatik_film.sahne_hata_teshis(sahne_dir, ret=5)
        self.assertEqual(teshis["tur"], "KAPI_RED")
        self.assertEqual(teshis["aciklama"], "Görüntü denetiminden geçmedi. Görüntü fazla gürültülü (1,7; sınır 1,5).")
        self.assertIn("İzleyip karar verin.", teshis["cozum"])

    def test_onayli_mod_kapi_red_toleransi(self):
        import threading
        import time
        from unittest.mock import patch

        film_dir = self.temp_dir / "film_kapi_red_test"
        film_dir.mkdir(parents=True, exist_ok=True)

        sen = {
            "baslik": "Kapi Red Tolerans Testi",
            "onayli_mod": True,
            "sahneler": [
                {"sahne": 1, "istem": "Sahne 1 istemi", "kare": 209},
                {"sahne": 2, "istem": "Sahne 2 istemi", "kare": 192}
            ]
        }

        # Arka plan onaylayıcı
        def onayla_arka_plan():
            durum_dosyasi = film_dir / "film_durum.json"
            for _ in range(40):
                time.sleep(0.1)
                if not durum_dosyasi.is_file():
                    continue
                try:
                    durum = json.loads(durum_dosyasi.read_text(encoding="utf-8"))
                except Exception:
                    continue

                if durum.get("durum") == "onay_bekliyor":
                    sahne_no = durum.get("bekleyen_sahne")
                    if sahne_no == 1:
                        # Exit 5 gelse bile onay_bekliyor durumuna düşmüş olmalı ve uyarı içermeli
                        self.assertIsNotNone(durum.get("uyari"))
                        (film_dir / "onay.signal").write_text("APPROVE", encoding="ascii")
                    elif sahne_no == 2:
                        (film_dir / "birlestir.signal").write_text("STITCH", encoding="ascii")
                        break

        t = threading.Thread(target=onayla_arka_plan, daemon=True)
        t.start()

        with patch("subprocess.Popen", SahteMotor(["red", "tamam"])), \
             patch("otomatik_film.klipleri_birlestir", return_value=True), \
             patch("otomatik_film.son_kare_cikar", sahte_son_kare):

            fake_mp4 = film_dir / "test_kapi_red_birlesik.mp4"
            fake_mp4.write_bytes(b"FAKE_MP4_CONTENT")

            ok, final_yol, err = otomatik_film.calistir_senaryo(
                sen,
                film_dir=film_dir,
                cikti_film=fake_mp4,
                onayli_mod=True
            )

            self.assertTrue(ok, f"calistir_senaryo Exit 5 toleransında başarısız oldu: {err}")
            t.join(timeout=3)

            durum_file = film_dir / "film_durum.json"
            self.assertTrue(durum_file.is_file())
            durum_son = json.loads(durum_file.read_text(encoding="utf-8"))
            self.assertEqual(durum_son["durum"], "tamamlandi")

    def test_storyboard_ilk_kare_ve_son_kare_dogrulama(self):
        hero_png = self.temp_dir / "hero_s1.png"
        hero_png.write_bytes(b"\x89PNG\r\n\x1a\n")

        sen_gecerli = {
            "baslik": "Storyboard Hero Testi",
            "sahneler": [
                {"sahne": 1, "istem": "One continuous shot, hero start", "kare": 192, "baglanti": "kesme", "ilk_kare": str(hero_png)},
                {"sahne": 2, "istem": "One continuous shot, second hero", "kare": 192, "baglanti": "kesme", "ilk_kare": str(hero_png)},
            ],
        }
        self.assertEqual(otomatik_film.senaryo_dogrula(sen_gecerli), [])

        sen_fazla = {
            "baslik": "Taşan Kare Testi",
            "sahneler": [
                {"sahne": 1, "istem": "One continuous shot", "kare": 226, "baglanti": "kesme", "ilk_kare": str(hero_png)},
            ],
        }
        hatalar = otomatik_film.senaryo_dogrula(sen_fazla)
        self.assertTrue(any("209" in h for h in hatalar), f"209 uyarısı bekleniyordu: {hatalar}")

        ok, _, msg = otomatik_film.calistir_senaryo(sen_gecerli, kuru=True)
        self.assertTrue(ok, msg)

        card_png = self.temp_dir / "baslik_karti.png"
        ok_card = otomatik_film.baslik_karti_png_olustur("BÖLÜM 1", "Kayıp Mektup (ÇŞĞİÖÜ)", card_png, 640, 384)
        self.assertTrue(ok_card)
        self.assertTrue(card_png.is_file() and card_png.stat().st_size > 0)

    def test_resume_onayli_mod_hazir_sahne_onay_beklemez(self):
        import threading
        import time
        from unittest.mock import patch

        film_dir = self.temp_dir / "film_resume_test"
        s1_dir = film_dir / "sahne_1"
        s1_dir.mkdir(parents=True, exist_ok=True)
        (s1_dir / "video.avi").write_bytes(b"RIFF" + b"\x00" * 150000)
        (s1_dir / "devir_kare_1.png").write_bytes(b"\x89PNG\r\n\x1a\n")

        sen = {
            "baslik": "Resume Test",
            "onayli_mod": True,
            "sahneler": [
                {"sahne": 1, "istem": "Sahne 1 hazir", "kare": 209},
                {"sahne": 2, "istem": "Sahne 2 uretilecek", "kare": 192},
            ],
        }
        seen_approvals = []

        def onayla():
            durum_file = film_dir / "film_durum.json"
            for _ in range(40):
                time.sleep(0.08)
                if not durum_file.is_file():
                    continue
                try:
                    d = json.loads(durum_file.read_text(encoding="utf-8"))
                except Exception:
                    continue
                if d.get("durum") == "onay_bekliyor":
                    seen_approvals.append(d.get("bekleyen_sahne"))
                    (film_dir / "onay.signal").write_text("APPROVE", encoding="ascii")
                    if d.get("bekleyen_sahne") == 2:
                        break

        t = threading.Thread(target=onayla, daemon=True)
        t.start()

        motor = SahteMotor()
        with patch("subprocess.Popen", motor), \
             patch("otomatik_film.klipleri_birlestir", return_value=True), \
             patch("otomatik_film.son_kare_cikar", sahte_son_kare):
            out_mp4 = film_dir / "resume_birlesik.mp4"
            out_mp4.write_bytes(b"MP4")
            ok, _, err = otomatik_film.calistir_senaryo(sen, film_dir=film_dir, cikti_film=out_mp4, onayli_mod=True)
            t.join(timeout=3)
            self.assertTrue(ok, err)
            self.assertEqual(seen_approvals, [2], f"Hazır Sahne 1 onay beklememeliydi, görülen: {seen_approvals}")
            self.assertEqual(len(motor.cekimler), 1)


if __name__ == "__main__":
    unittest.main()
