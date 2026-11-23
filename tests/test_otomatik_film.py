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
        self.assertTrue(any("32'nin kati" in h for h in hatalar))

        # Geçersiz kare sayısı
        hatalar = otomatik_film.senaryo_dogrula({
            "sahneler": [
                {"istem": "test 1", "kare": 250},
                {"istem": "test 2", "kare": 195}
            ]
        })
        self.assertTrue(any("243 olabilir" in h for h in hatalar))
        self.assertTrue(any("17k+5" in h or "192 olabilir" in h for h in hatalar))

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

        # 2. Zincirleme türü sahne 2 için 209 kareyi reddetmeli (InitImg tavanı 192)
        sen_zincir_fazla = {
            "sahneler": [
                {"sahne": 1, "istem": "Sahne 1", "kare": 209, "baglanti": "metin"},
                {"sahne": 2, "istem": "Sahne 2", "kare": 209, "baglanti": "zincir"}
            ]
        }
        hatalar_zincir = otomatik_film.senaryo_dogrula(sen_zincir_fazla)
        self.assertTrue(any("Zincirleme devam karesi" in h for h in hatalar_zincir))

        # 3. Geçersiz bağlantı türü hata vermeli
        sen_gecersiz = {
            "sahneler": [
                {"sahne": 1, "istem": "Sahne 1", "kare": 209},
                {"sahne": 2, "istem": "Sahne 2", "kare": 192, "baglanti": "bilinmeyen"}
            ]
        }
        hatalar_gecersiz = otomatik_film.senaryo_dogrula(sen_gecersiz)
        self.assertTrue(any("Gecersiz baglanti turu" in h for h in hatalar_gecersiz))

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


if __name__ == "__main__":
    unittest.main()
