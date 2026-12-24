#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_dizi_ses_hesap.py: Mini Dizi seslendirmesinin parcalari: soylenecek metin, istemden replik onerisi, karakter sesi kaydi,
repliklerin sahneye yerlesimi, dizi kaydinda korunan alanlar, ses ve goruntu isleme. Butun akis test_dizi_ses.py dosyasinda."""

import math
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave
from array import array
from pathlib import Path

import dizi_studyosu as ds

from studio import series_manager, series_scenes, series_speech, series_voice, series_voice_audio


class TestKonusmaMetni(unittest.TestCase):
    def test_turkce(self):
        for yazi, soz in (
            ("Işık İzmir'de söndü.", "ışık izmirde söndü."),
            ("[fısıldayarak] Gel (gülerek) buraya!", "Gel buraya!"),
            ("1.250 kişi, %50 indirim, 3,5 metre", "bin iki yüz elli kişi, yüzde elli indirim, üç virgül beş metre"),
            ("2. kat, saat 14:30'da, 5'te", "ikinci kat, saat on dört otuzda, beşte"),
            ("Saat 5. Gidelim!", "Saat beş. Gidelim!"),
            ("-5 derece, 0532, 3D", "eksi beş derece, sıfır beş üç iki, üç D"),
            ("“Kaptan” — dedi", "Kaptan, dedi"),
        ):
            with self.subTest(yazi=yazi):
                self.assertEqual(series_speech.konusma_metni(yazi).lower(), soz.lower())

    def test_ingilizce(self):
        self.assertEqual(series_speech.konusma_metni("I waited 21 days, 5%.", "en"), "I waited twenty one days, five percent.")

    def test_sure_hece_sayisiyla_artar_olculen_hiz_kullanilir(self):
        kisa, uzun = (series_speech.sure_tahmini(m) for m in ("Merhaba.", "Merhaba, bugün hava çok güzel."))
        self.assertLess(kisa, uzun)
        self.assertAlmostEqual(kisa, 3 / 5.6 + 0.12, delta=0.02)
        self.assertGreater(series_speech.sure_tahmini("Merhaba.", hece_sn=3.0), kisa)
        self.assertEqual((series_speech.sure_tahmini("[susar] ..."), series_speech.soylenir_mi("[susar] ...")), (0.0, False))


class TestReplikOnerisi(unittest.TestCase):
    KADRO = [{"id": "d", "name": "Deniz", "identity_en": "young woman"}, {"id": "r", "name": "Rıza", "identity_en": "old man, 70"},
             {"id": "f", "kind": "location", "name": "Fener"}]

    def _oneri(self, istem: str) -> list[tuple]:
        return [(r["karakter_id"], r["metin"]) for r in series_speech.replik_onerisi({"prompt": istem}, self.KADRO)]

    def test_konusma_alinir_tabela_alinmaz(self):
        for istem, sonuc in (
            ('Deniz opens the door and says, "Is anyone here?" A sign reads "LIGHTHOUSE".', [("d", "Is anyone here?")]),
            ('The old man whispers: "Leave now." She replies "Never."', [("r", "Leave now."), ("d", "Never.")]),
            ("[Erkek]: Kim var orada?\n[Kadın]: Benim.", [("r", "Kim var orada?"), ("d", "Benim.")]),
            ("Deniz: Merhaba dede.\nMusic: soft piano", [("d", "Merhaba dede.")]),
            ("Waves crash, no speech, audio: wind", []),
        ):
            with self.subTest(istem=istem):
                self.assertEqual(self._oneri(istem), sonuc)
                self.assertEqual(series_speech.kendi_sesinde_konusma({"prompt": istem}, self.KADRO), bool(sonuc))

    def test_zaman_araligi_baslangic_olur(self):
        satirlar = series_speech.replik_onerisi({"prompt": "0-3s: Rıza asks 'Who's there?'; 3-6s: Deniz answers 'It's me.'"}, self.KADRO)
        self.assertEqual([(r["metin"], r["bas_sn"]) for r in satirlar], [("Who's there?", 0.0), ("It's me.", 3.0)])


class TestKarakterSesi(unittest.TestCase):
    def test_gecersiz_ayarlar(self):
        for ham, metin in (({"motor": "x"}, "Ses modeli"), ({"dil": "de"}, "Seslendirme dili"), ({"perde": "tiz"}, "Ses tonu"),
                           ({"ref_wav": "girdi/a.wav"}, "izin kutusunu"), ({"ref_wav": "girdi/a.wav", "izin_onayi": "evet"}, "izin kutusunu"), ("x", "okunamadı")):
            with self.subTest(ham=ham), self.assertRaisesRegex(ValueError, metin):
                series_voice.ses_kaydi(ham, None, [])

    def test_ayni_tonu_alan_karakterler_ayrilir_ses_ayni_kalir(self):
        ilk = series_voice.ses_kaydi({"perde": "kalin"}, None, [])
        ikinci = series_voice.ses_kaydi({"perde": "kalin"}, None, [ilk])
        self.assertEqual((ilk["perde_orani"], ikinci["perde_orani"]), (0.84, 0.8))
        self.assertNotEqual(series_voice.ses_izi(ilk), series_voice.ses_izi(ikinci))
        ikinci.update(ornek_url="/media/a.wav", hece_sn=5.1)
        yine = series_voice.ses_kaydi({"perde": "kalin", "duygu": 0.9}, ikinci, [ilk])
        self.assertEqual((yine["perde_orani"], yine["ornek_url"], yine["hece_sn"], yine["duygu"]), (0.8, "/media/a.wav", 5.1, 0.9))
        self.assertNotIn("hece_sn", series_voice.ses_kaydi({"perde": "ince"}, ikinci, [ilk]))

    def test_satirin_kimligi_yalniz_duyulani_izler(self):
        ses = series_voice.ses_kaydi({}, None, [])
        r = {"karakter_id": "d", "metin": "Merhaba.", "duygu": None}
        kimlik = series_voice.satir_anahtari(ses, r)
        self.assertEqual(kimlik, series_voice.satir_anahtari({**ses, "tarih": "x", "ornek_url": "y"}, {**r, "karakter_id": "baska", "bas_sn": 2.0}))
        for ses2, r2 in ((ses, {**r, "metin": "Selam."}), (ses, {**r, "duygu": 0.9}), (ses, {**r, "tohum": 3}), ({**ses, "perde_orani": 0.95}, r), ({**ses, "ref_ozet": "ab"}, r)):
            self.assertNotEqual(kimlik, series_voice.satir_anahtari(ses2, r2))


class TestYerlesim(unittest.TestCase):
    def test_bosluklar_kisalir_sonra_hizlanir_sonra_sigmaz(self):
        durumlar = []
        for sahne in (8.0, 5.0, 4.4, 4.15, 3.9, 3.5):
            y = series_voice.yerlestir([1.8, 1.8], sahne, konusanlar=["a", "b"])
            durumlar.append(y["durum"])
            if y["durum"] == "sigmaz":
                self.assertEqual((y["baslar"], y["gerekli_sn"]), ([], 4.15))
                self.assertIn("4,2 sn konuşma, sahne", series_voice.sigma_notu({**y, "gerekli_sn": 4.2}, sahne))
                continue
            (a, b), t = y["baslar"], y["tempo"]
            self.assertGreaterEqual(a, series_voice.KENAR_SN)
            self.assertGreaterEqual(b - (a + 1.8 / t), series_voice.EN_AZ_ARA_SN - 0.002)
            self.assertLessEqual(b + 1.8 / t, sahne - series_voice.KENAR_SN + 0.002)
            self.assertLessEqual(t, 1.12)
        self.assertEqual(durumlar, ["sigar", "sigar", "sigar", "sigar", "hizlandirilir", "sigmaz"])

    def test_erimede_konusma_karisan_bolgeye_girmez(self):
        self.assertEqual(series_voice.kenar_paylari(["metin", "erime", "kesme"], 0), (0.2, 0.8))
        self.assertEqual(series_voice.kenar_paylari(["metin", "erime", "kesme"], 1), (0.8, 0.2))
        self.assertEqual((series_voice.kenar_paylari(["erime"], 0), series_voice.kenar_paylari(["erime"], 0, kart=True)), ((0.2, 0.2), (0.8, 0.2)))

    def test_istenen_an_yer_varsa_uyulur(self):
        self.assertEqual(series_voice.yerlestir([1.0], 8.0, istenen=[4.0])["baslar"], [4.0])
        self.assertEqual(series_voice.yerlestir([1.0], 4.0, istenen=[6.0])["durum"], "sigar")
        self.assertEqual(series_voice.yerlestir([], 4.0)["durum"], "bos")


class TestDiziKaydi(unittest.TestCase):
    def setUp(self):
        self.kok = Path(tempfile.mkdtemp(prefix="vt_dizi_kaydi_"))
        self.addCleanup(shutil.rmtree, self.kok, ignore_errors=True)
        self.sid = series_manager.create_series(self.kok, title="Fener")["series_id"]
        series_manager.upsert_cast_asset(self.kok, self.sid, "character", "Deniz", "keeper", asset_id="deniz")

    def test_kadro_duzenlenince_ses_kalir(self):
        ses = series_voice.ses_kaydi({}, None, [])
        series_manager.set_cast_voice(self.kok, self.sid, "deniz", ses)
        dizi = series_manager.upsert_cast_asset(self.kok, self.sid, "character", "Deniz Hanım", "keeper, 34", asset_id="deniz")
        self.assertEqual((dizi["cast"][0]["name"], dizi["cast"][0]["ses"]), ("Deniz Hanım", ses))
        baska = series_voice.ses_izi({**ses, "perde_orani": 0.8})
        self.assertNotIn("hece_sn", series_manager.set_cast_voice(self.kok, self.sid, "deniz", None, baska, hece_sn=4.0)["cast"][0]["ses"])
        self.assertEqual(series_manager.set_cast_voice(self.kok, self.sid, "deniz", None, series_voice.ses_izi(ses), hece_sn=4.0)["cast"][0]["ses"]["hece_sn"], 4.0)

    def test_eski_arayuz_kaydi_replikleri_silmez(self):
        r = [{"karakter_id": "deniz", "metin": "Merhaba.", "duygu": None}]
        sahneler = [{"name": "Bir", "prompt": "a", "replikler": r, "seslendirme": {"dudak": False}, "not": "ek alan"}, {"name": "İki", "prompt": "b"}]
        series_manager.save_episode_draft(self.kok, self.sid, 1, scenes=sahneler)
        gelen = [{"name": "Yeni"}, {"name": "Bir", "prompt": "a"}, {"name": "İki", "prompt": "b", "replikler": []}]        # sahne araya eklendi
        yeni = series_manager.save_episode_draft(self.kok, self.sid, 1, scenes=gelen)["episodes"][0]["scenes"]
        self.assertEqual([s.get("replikler") for s in yeni], [None, r, None])
        self.assertEqual((yeni[1]["seslendirme"], yeni[1]["not"]), ({"dudak": False}, "ek alan"))
        yeni = series_manager.save_episode_draft(self.kok, self.sid, 1, scenes=[{**yeni[1], "replikler": []}])["episodes"][0]["scenes"]
        self.assertNotIn("replikler", yeni[0])

    def test_ek_alan_siniri(self):
        self.assertNotIn("cop", series_scenes.sahneleri_duzenle([{"prompt": "a", "cop": "x" * 30_000}])[0])


@unittest.skipUnless(ds.HAZIR, ds.NEDEN)
class TestSesVeGoruntu(unittest.TestCase):
    def setUp(self):
        self.kok = Path(tempfile.mkdtemp(prefix="vt_dizi_ses_isleme_"))
        self.addCleanup(shutil.rmtree, self.kok, ignore_errors=True)

    def _satir(self, ad: str, f: float, bas: float, sn: float, son: float) -> dict:
        """Başında ve sonunda sessizlik olan "konuşma"; konusma_izi'nin istediği ölçülerle."""
        hiz, yol = 24000, self.kok / f"{ad}.wav"
        a = array("h", [0] * int(bas * hiz) + [int(9000 * math.sin(2 * math.pi * f * i / hiz)) for i in range(int(sn * hiz))] + [0] * int(son * hiz))
        with wave.open(str(yol), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(hiz); w.writeframes(a.tobytes())
        b, e, d = series_voice_audio.konusma_araligi(yol)
        self.assertAlmostEqual(b, bas - 0.04, delta=0.02)
        self.assertAlmostEqual(e, bas + sn + 0.13, delta=0.03)
        return {"dosya": yol, "bas": b, "son": e, "duzey": d}

    def test_konusma_yerinde_ortam_altinda_kisilir(self):
        video, hedef, uzunluk = self.kok / "v.avi", self.kok / "sahne.wav", 5 * 48000
        ds.ff("-f", "lavfi", "-i", "color=black:s=64x64:r=24:d=5", "-f", "lavfi", "-i", "sine=frequency=1000:sample_rate=48000:duration=5", "-c:v", "mjpeg", "-c:a", "pcm_s16le", video)
        satirlar = [{**self._satir("a", 150, 0.3, 1.0, 0.5), "yer": 0.5}, {**self._satir("b", 210, 0.1, 0.8, 0.2), "yer": 3.0}]
        aralik = series_voice_audio.konusma_izi(ds.FFMPEG, satirlar, 1.0, self.kok / "konusma.wav", uzunluk)
        self.assertEqual([round(a, 2) for a, _ in aralik], [0.5, 3.0])
        for ortam in (0.25, 0.0):
            series_voice_audio.karistir(ds.FFMPEG, video, {"sesli": True, "video_bas": 0.0}, self.kok / "konusma.wav", aralik, ortam, hedef, uzunluk)
            a, hiz = ds.wav(hedef)
            self.assertEqual((len(a), hiz), (uzunluk, 48000))
            parca = lambda t, f: ds.ton(a[int(t * hiz):int((t + 0.2) * hiz)], hiz, f)  # noqa: E731
            konusma, sessiz = parca(1.0, 1000), parca(2.3, 1000)
            if ortam:
                self.assertAlmostEqual(konusma / sessiz, 0.25, delta=0.02)
                self.assertGreater(parca(1.0, 150), 2 * sessiz, "konusma ortamdan belirgin yuksek")
            else:
                self.assertLess(sessiz, 5)
            self.assertLess(parca(0.2, 150) + parca(2.3, 210), 30, "konusma yalniz yerinde")
            self.assertGreater(parca(3.3, 210), 1000)

    def test_hizlandirma_sureyi_kisaltir_tonu_degistirmez(self):
        s = {**self._satir("a", 200, 0.2, 2.0, 0.2), "yer": 0.2}
        (bas, son), = series_voice_audio.konusma_izi(ds.FFMPEG, [s], 1.12, self.kok / "k.wav", 3 * 48000)
        self.assertAlmostEqual(son - bas, (s["son"] - s["bas"]) / 1.12, delta=0.001)

    def test_dudak_penceresi_disinda_goruntu_asil_cekimle_ayni(self):
        """Pencere dışındaki kareler dudaksız yazılan sahneyle bayt bayt aynı, içerideki yalnız ağız bölgesinde farklı."""
        video, ses = self.kok / "v.avi", self.kok / "s.wav"
        ds.klip_yaz(video)
        ds.ff("-i", video, "-vn", "-c:a", "pcm_s16le", ses)
        dudak = self.kok / "dudak.mp4"
        ds.ff("-i", video, "-an", "-vf", "trim=start_frame=20:end_frame=50,setpts=PTS-STARTPTS,drawbox=x=64:y=48:w=32:h=20:color=black:t=fill", "-c:v", "libx264", "-crf", 18, dudak)
        kareler = {}
        for ad, d in (("sade", []), ("dudakli", [{"dosya": dudak, "ilk": 20, "kare": 30}])):
            hedef = self.kok / f"{ad}.mp4"
            series_voice_audio.sahneyi_yaz(ds.FFMPEG, video, ses, hedef, ds.KARE, ds.FPS, d)
            self.assertEqual(ds.kare_sayisi(hedef), ds.KARE)
            r = subprocess.run([ds.FFMPEG, "-v", "error", "-i", str(hedef), "-map", "0:v:0", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True)
            kareler[ad] = ds.numpy.frombuffer(r.stdout, dtype="u1").reshape(-1, ds.H, ds.W).astype(int)
        fark = abs(kareler["sade"] - kareler["dudakli"])
        self.assertLess(max(fark[:18].mean(), fark[52:].mean()), 1.0)
        orta = fark[30:40].mean(axis=0)
        self.assertGreater(orta[52:64, 70:90].mean(), 30)
        self.assertLess(orta[:30].mean(), 2.0)

    def test_ornek_en_sessiz_yerde_kesilir(self):
        kaynak = self.kok / "uzun.wav"
        ds.ff("-f", "lavfi", "-i", "sine=frequency=200:duration=20", "-af", "volume='if(between(t,10.4,10.8),0,0.5)':eval=frame", kaynak)
        self.assertAlmostEqual(series_voice_audio.ornek_hazirla(ds.FFMPEG, kaynak, self.kok / "ornek.wav", 1.0), 10.6, delta=0.35)

    def test_musetalk_kaymasi(self):
        self.assertEqual((series_voice_audio.musetalk_kaymasi(25), round(series_voice_audio.musetalk_kaymasi(24), 2)), (0.0, 0.04))


@unittest.skipUnless(ds.HAZIR, ds.NEDEN)
class TestSesUretBetigi(unittest.TestCase):
    def test_tek_satir_kullanimi_degismedi(self):
        """Üret ekranındaki tekil seslendirme eski argümanlarla çalışır; Chatterbox açılmazsa orada MMS yedeği sürer."""
        with ds.DiziStudyosu() as s:
            import os
            python = next(p for p in ((s.kok / ".venv" / "bin" / "python"), (s.kok / ".venv" / "Scripts" / "python.exe")) if p.is_file())
            for no, (ek, frekans) in enumerate((({}, 150), ({"SAHTE_MODEL_YOK": "1"}, 220))):
                hedef = s.kok / f"tek_{no}.wav"
                r = subprocess.run([str(python), str(s.kok / "scripts" / "ses_uret.py"), "--mode", "tts", "--text", "Merhaba dünya.", "--out", str(hedef)],
                                   capture_output=True, text=True, encoding="utf-8", env={**os.environ, **ek})
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertIn("TAMAM:", r.stdout)
                self.assertAlmostEqual(ds.frekans(hedef), frekans, delta=3)


if __name__ == "__main__":
    unittest.main()
