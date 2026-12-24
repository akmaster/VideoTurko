#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_dizi_ses.py: Mini Dizi seslendirmesi gercek HTTP, gercek FFmpeg ve sahte ses/dudak modelleriyle (belge: api/dizi_ses.md).
Saf hesaplar (metin, ses kaydi, yerlesim, ses isleme) test_dizi_ses_hesap.py dosyasindadir."""

import json
import math
import os
import shutil
import subprocess
import sys
import threading
import unittest
import wave
from array import array
from pathlib import Path
from unittest import mock

import dizi_studyosu as ds
from dizi_studyosu import DiziStudyosu, frekans, kare_sayisi, ozet, srv

from studio import series_manager, series_voice, series_voice_lips, series_voice_state


@unittest.skipUnless(ds.HAZIR, ds.NEDEN)
class TestDiziSesi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = DiziStudyosu().__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.s.__exit__(None, None, None)

    def tearDown(self):
        self.s.bekle(lambda: srv.surec.mesgul_bilgisi() is None)
        self.s.gunluk.unlink(missing_ok=True)

    def _hata(self, yanit: tuple[int, dict], kod: int, metin: str) -> None:
        self.assertEqual(yanit[0], kod, yanit[1])
        self.assertIn(metin, yanit[1]["error"])

    def _ozet(self, d: dict) -> list[tuple]:
        return [(s["sahne"], s["durum"], s["dudak"], s["guncel"]) for s in d["sahneler"]]

    # --- bastan sona ---------------------------------------------------------
    def test_bolum_seslendirilir_asil_dosyalar_degismez(self):
        s = self.s
        b = s.bolum_kur({1: [("deniz", "Merhaba kaptan.")], 2: [("kaptan", "Hoş geldin."), ("deniz", "Nasılsın?")]}, turler=("metin", "zincir", "erime"))
        asil = [*sorted(s.film(b).glob("sahne_*/video.avi")), *s.film(b).glob("*_birlesik.mp4")]
        once = [ozet(y) for y in asil]

        with mock.patch.object(srv.otomatik_film, "klipleri_birlestir", ds.BIRLESTIR):
            y = s.basla(b)
            self.assertEqual((y["durum"], y["asama"], y["toplam"], y["hedefler"]), ("calisiyor", "ses", 2, [1, 2]))
            d = s.bitene_kadar(b)
        self.assertEqual((d["durum"], d["biten"], d["yuzde"], d["hata"]), ("tamamlandi", 2, 100, None), d)
        self.assertEqual(d["mesaj"], "Seslendirilmiş bölüm hazır. Asıl bölüm de duruyor.")
        self.assertEqual(self._ozet(d), [(1, "hazir", "yapildi", True), (2, "hazir", "yapildi", True)])
        self.assertEqual((d["guncel"], d["guncel_degil"]), (True, []))

        self.assertEqual([ozet(y) for y in asil], once)
        self.assertEqual(kare_sayisi(s.dosya(d["film_url"])), kare_sayisi(s.dosya(d["asil_film_url"])))     # gecisler ve kart aynen
        self.assertEqual([kare_sayisi(s.dosya(x["video_url"])) for x in d["sahneler"]], [ds.KARE] * 2)
        bolum = series_manager.get_series(srv.SERIES_DIR, b["series_id"])["episodes"][0]
        self.assertEqual((s.kok / bolum["voiced_video"], bolum["voiced_film_id"], bolum["final_video"]), (s.dosya(d["film_url"]), bolum["film_id"], ""))
        self.assertFalse(list((s.kok / "runs" / "lipsync").glob("*")) or list(s.film(b).glob("seslendirme/_*")), "ara dosya kaldi")

    def test_karakterin_sesi_butun_sahnelerde_ayni(self):
        s = self.s
        b = s.bolum_kur({1: [("deniz", "Bu birinci cümle.")], 2: [("kaptan", "Bu da ikinci.")], 3: [("deniz", "Bu üçüncü cümle.")]})
        s.seslendir(b, dudak=False)
        self.assertEqual(sum(x.startswith("Merhaba. Bugün") for x in s.soylenenler()), 2, "her karakterin ornegi bir kez uretilir")
        sesler = {json.loads(j.read_text(encoding="utf-8"))["metin"]: frekans(j.with_suffix(".wav"))
                  for j in (srv.SERIES_DIR / b["series_id"] / "ses").glob("satir_*.json")}
        self.assertAlmostEqual(sesler["Bu birinci cümle."], sesler["Bu üçüncü cümle."], delta=2)
        self.assertGreater(sesler["Bu birinci cümle."] - sesler["Bu da ikinci."], 15)

    def test_yeniden_seslendirince_yalniz_degisen_sahne_uretilir(self):
        s = self.s
        b = s.bolum_kur({1: [("deniz", "Birinci sahne.")], 2: [("deniz", "İkinci sahne.")], 3: [("deniz", "Üçüncü sahne.")]})
        ilk = s.seslendir(b, dudak=False)
        s.gunluk.unlink()
        ayni = s.seslendir(b, dudak=False)
        self.assertEqual((ayni["film_url"], s.soylenenler()), (ilk["film_url"], []))

        s.replik_yaz(b, 2, ("deniz", "Başka bir söz."))
        d = s.durum(b)
        self.assertEqual(d["guncel_degil"], [{"sahne": 2, "neden": "Sahne 2: replikler değişti."}])
        self.assertEqual([x["guncel"] for x in d["sahneler"]], [True, False, True])
        yeni = s.seslendir(b, dudak=False)
        self.assertEqual(s.soylenenler(), ["Başka bir söz."])
        self.assertEqual([a["video_url"] == c["video_url"] for a, c in zip(ilk["sahneler"], yeni["sahneler"])], [True, False, True])
        self.assertTrue(yeni["guncel"] and s.dosya(ilk["film_url"]).is_file(), "onceki seslendirilmis film saklanir")

        s.replik_yaz(b, 3)
        yeni = s.seslendir(b, dudak=False)
        self.assertEqual([x["sahne"] for x in yeni["sahneler"]], [1, 2])

    def test_bir_sahne_baska_secenekle_otekileri_eskitmez(self):
        s = self.s
        b = s.bolum_kur({1: [("deniz", "Birinci sahne.")], 2: [("deniz", "İkinci sahne.")]})
        s.seslendir(b)
        d = s.seslendir(b, sahneler=[1], dudak=False, ortam_sesi=0.6)
        self.assertEqual(self._ozet(d), [(1, "hazir", "kapali", True), (2, "hazir", "yapildi", True)])
        self.assertTrue(d["guncel"], d["guncel_degil"])

    # --- durdurma, surdurme --------------------------------------------------
    def test_durdur_ve_devam_et(self):
        s = self.s
        b = s.bolum_kur({n: [("deniz", f"Bu {ad} cümle.")] for n, ad in ((1, "birinci"), (2, "ikinci"), (3, "üçüncü"))})
        with mock.patch.dict(os.environ, {"SAHTE_SES_BEKLE": "0.4"}):
            s.basla(b)
            s.bekle(lambda: (s.durum(b)["adim"] or {}).get("biten"))
            self._hata(s.post("/api/series/episode/voice_start", **b), 409, "Bu bölüm zaten seslendiriliyor.")
            self._hata(s.post("/api/series/episode/render", **b), 409, "Ekran kartı meşgul. Şu an bölüm seslendirme (Fener - Gece) sürüyor.")
            self._hata(s.post("/api/series/episode/storyboard", **b, scene_no=1), 409, "Ekran kartı meşgul.")
            self._hata(s.post("/api/series/cast/voice/preview", series_id=b["series_id"], asset_id="deniz"), 409, "Ekran kartı meşgul.")
            self._hata(s.post("/api/series/delete", series_id=b["series_id"]), 409, "seslendiriliyor. Önce durdurun.")
            self._hata(s.post("/api/series/episode/delete", **b), 409, "Bu bölüm seslendiriliyor. Önce durdurun.")
            kod, y = s.post("/api/series/episode/voice_cancel", **b)
        self.assertEqual((kod, y["durum"], y["message"]), (200, "durduruldu", "Seslendirme durduruldu. Hazır sahneler duruyor."))
        self.assertIsNone(srv.surec.mesgul_bilgisi())
        self.assertEqual(s.post("/api/series/episode/voice_cancel", **b)[1]["message"], "Süren seslendirme yok.")

        with mock.patch.dict(os.environ, {"SAHTE_DUDAK_BEKLE": "0.5"}):       # bu kez dudak senkronunda durdur
            s.basla(b)
            s.bekle(lambda: (d := s.durum(b))["asama"] == "dudak" and d["biten"])
            self.assertEqual(s.post("/api/cancel_all")[0], 200)
            d = s.bitene_kadar(b)
        self.assertEqual((d["durum"], d["biten"]), ("durduruldu", 1))
        biten = d["sahneler"][0]["video_url"]

        d = s.seslendir(b)
        self.assertEqual((d["durum"], d["sahneler"][0]["video_url"]), ("tamamlandi", biten))
        satirlar = [x for x in s.soylenenler() if x.startswith("Bu ")]
        self.assertLessEqual(len(satirlar), 4, f"yalniz yarida kesilen satir yeniden uretilir: {satirlar}")

    def test_sunucu_kapanirsa_kayit_yarim_kaldi_olur(self):
        s = self.s
        b = s.bolum_kur({1: [("deniz", "Merhaba.")]})
        klasor = s.film(b) / "seslendirme"
        klasor.mkdir()
        (s.kok / "runs" / "lipsync" / "lip_1").mkdir(parents=True)
        (klasor / "durum.json").write_text(json.dumps({"durum": "calisiyor", "asama": "dudak", "surecler": [{"pid": os.getpid(), "damga": 5, "gorev": "lip_1"}]}), encoding="utf-8")
        d = s.durum(b)
        self.assertEqual((d["durum"], d["mesaj"]), ("durduruldu", "Seslendirme yarım kaldı. Hazır sahneler duruyor."))
        self.assertFalse((s.kok / "runs" / "lipsync" / "lip_1").exists())      # damga tutmadigi icin surec kapatilmadi, klasor kalkti
        self.assertEqual(s.seslendir(b)["durum"], "tamamlandi")

    def test_ekran_karti_doluysa_baslamaz(self):
        b = self.s.bolum_kur({1: [("deniz", "Merhaba.")]})
        self.assertTrue(srv.surec.mesgul_al("film", "Liman gecesi", "film_x"))
        try:
            self._hata(self.s.post("/api/series/episode/voice_start", **b), 409, "Şu an film üretimi (Liman gecesi) sürüyor.")
        finally:
            srv.surec.mesgul_birak("film_x")
        self.assertEqual(self.s.durum(b)["durum"], "yok")

    def test_mcp_dudak_senkronuyla_ayni_anda_calismaz(self):
        s = self.s
        b = s.bolum_kur({1: [("deniz", "Merhaba.")], 2: [("deniz", "Hoş geldin.")]})
        ses = s.kok / "girdi" / "konusma.wav"
        ds.ff("-f", "lavfi", "-i", "sine=300:d=1", ses)
        pencere = [{"video_path": str(s.film(b) / "sahne_1" / "video.avi"), "audio_path": str(ses)}]
        betik = "import json, sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); import musetalk_runner as m; " \
                "print(json.dumps(m.start_task(Path(sys.argv[2]), json.loads(sys.argv[3]), Path, lambda: False, None)))"
        with mock.patch.object(series_voice_lips, "_modul", None):
            eski_mcp = series_voice_lips.musetalk()         # Studio'nun isaretine bakmayan (guncellenmemis) bir MCP sureci yerine gecer

        def disaridan_baslat() -> None:
            with mock.patch.dict(os.environ, {"SAHTE_DUDAK_BEKLE": "60"}):
                self.assertTrue(eski_mcp.start_task(s.kok, pencere, Path, lambda: False, None).get("success"))
            self.addCleanup(eski_mcp.cancel_task, s.kok)

        disaridan_baslat()
        self._hata(s.post("/api/series/episode/voice_start", **b), 409, "Dudak senkronu şu an başka bir iş için çalışıyor.")
        self._hata(s.post("/api/series/cast/voice/preview", series_id=b["series_id"], asset_id="deniz"), 409, "Dudak senkronu şu an başka bir iş için")
        eski_mcp.cancel_task(s.kok)
        with mock.patch.dict(os.environ, {"SAHTE_SES_BEKLE": "0.6"}):
            s.basla(b)
            y = subprocess.run([sys.executable, "-c", betik, str(ds.ROOT / "mcp"), str(s.kok), json.dumps(pencere)], capture_output=True, text=True)
            self.assertEqual(json.loads(y.stdout or "{}").get("error"), "Studio baska bir GPU uretim isi calistiriyor; bitmesini bekleyin", y.stderr)
            disaridan_baslat()
            s.bekle(lambda: s.durum(b)["mesaj"] == "Başka bir dudak senkronu işinin bitmesi bekleniyor.")
        eski_mcp.cancel_task(s.kok)
        d = s.bitene_kadar(b)
        self.assertEqual((d["durum"], self._ozet(d)), ("tamamlandi", [(1, "hazir", "yapildi", True), (2, "hazir", "yapildi", True)]))
        self.assertFalse((s.kok / "runs" / "lipsync" / eski_mcp.STUDIO_HOLD).exists())
        shutil.rmtree(s.kok / "runs" / "lipsync")

    # --- sorunlu sahneler ----------------------------------------------------
    def test_sigmayan_ve_uretilemeyen_sahne_atlanir_film_tamamlanir(self):
        s = self.s
        b = s.bolum_kur({1: [("deniz", "Kısa söz.")], 2: [("deniz", "Bu cümle öyle uzun ki iki buçuk saniyelik sahneye hiçbir biçimde sığması mümkün değil.")],
                         3: [("deniz", "Patla.")]})
        kod, y = s.get("/api/series/episode/dialogue", **b)
        self.assertEqual([x["durum"] for x in y["sahneler"]], ["sigar", "sigmaz", "sigar"])
        self.assertRegex(y["sahneler"][1]["not"], r"^Replikler sığmıyor: [\d,]+ sn konuşma, sahne 2,8 sn\. Kısaltın ya da sahneyi uzatın\.$")
        d = s.seslendir(b, dudak=False)
        self.assertEqual([(x["sahne"], x["durum"]) for x in d["sahneler"]], [(1, "hazir"), (2, "atlandi"), (3, "hata")])
        self.assertEqual(d["mesaj"], "Bölüm hazır, 2 sahne seslendirilmedi: nedeni sahnenin altında yazıyor.")
        self.assertEqual(d["sahneler"][2]["not"], "1. replik: Bu satır seslendirilemedi. Metni değiştirip yeniden deneyin.")
        self.assertEqual([Path(k).name.split("_")[0] for k in s.dosya(d["film_url"]).read_text(encoding="utf-8").splitlines()], ["sahne", "video.avi", "video.avi"])

    def test_sayfadaki_sigma_sonucu_isin_yerlesimiyle_ayni(self):
        """Konuşma dosyanın sonuna dek sürünce arkasındaki pay kısalır: iş satırı sığdırıyor, sayfa "sığmıyor" diyordu."""
        s = self.s
        b = s.bolum_kur({1: [("deniz", "Kısa söz.")]})
        s.seslendir(b, dudak=False)
        satir = next((srv.SERIES_DIR / b["series_id"] / "ses").glob("satir_*.wav"))
        konusma = (ds.KARE / ds.FPS - 2 * series_voice.KENAR_SN) * series_voice.EN_COK_HIZ - 0.1
        ornekler = array("h", [0] * 1440 + [int(9000 * math.sin(i / 17)) for i in range(int(konusma * 24000))])
        with wave.open(str(satir), "wb") as w:
            w.setparams((1, 2, 24000, 0, "NONE", ""))
            w.writeframes(ornekler.tobytes())
        satir.with_suffix(".json").write_text(json.dumps({"sure_sn": round(konusma, 2), "metin": "Kısa söz."}), encoding="utf-8")

        sayfa = s.get("/api/series/episode/dialogue", **b)[1]["sahneler"][0]
        self.assertEqual((sayfa["durum"], sayfa["sigar"], sayfa["satirlar"][0]["olculdu"]), ("hizlandirilir", True, True), sayfa)
        d = s.seslendir(b, dudak=False)["sahneler"][0]
        self.assertEqual((d["durum"], d["hiz"]), ("hazir", sayfa["hiz"]), d)

    def test_yuz_bulunamazsa_ses_eklenir(self):
        s = self.s
        b = s.bolum_kur({1: [("deniz", "Beni gör.")], 2: [("deniz", "Beni duy.")]})
        with mock.patch.dict(os.environ, {"SAHTE_YUZ": "yok"}):
            d = s.seslendir(b)
        self.assertEqual(self._ozet(d), [(1, "hazir", "yuz_yok", True), (2, "hazir", "yuz_yok", True)])
        self.assertEqual(d["uyari"], "Sahne 1, 2: yüz bulunamadı. Ses eklendi, dudak senkronu yapılmadı.")

    def test_model_indirilemezse_neden_soylenir(self):
        s = self.s
        b = s.bolum_kur({1: [("deniz", "Merhaba.")]})
        with mock.patch.dict(os.environ, {"SAHTE_MODEL_YOK": "1"}):
            d = s.seslendir(b)
        self.assertEqual((d["durum"], d["film_url"]), ("hata", ""))
        self.assertEqual(d["hata"], "Chatterbox ilk kullanımda indirilir, ama indirilemedi. İnternet bağlantısını denetleyip yeniden deneyin.")

    # --- kurulu olmayan ortam ------------------------------------------------
    def test_dudak_ya_da_ses_kurulu_degil(self):
        s = self.s
        b = s.bolum_kur({1: [("deniz", "Merhaba.")]})
        mt, ses = s.kok / "toolchain" / "MuseTalk", s.kok / ".venv"
        shutil.move(mt, mt.with_name("yok"))
        try:
            dudak = s.get("/api/series/voice/ready")[1]["dudak"]
            self.assertEqual((dudak["hazir"], dudak["neden"]), (False, "Dudak senkronu kurulu değil. Bölüm yalnız sesle hazırlanabilir."))
            self._hata(s.post("/api/series/episode/voice_start", **b), 400, dudak["neden"])
            self.assertEqual(self._ozet(s.seslendir(b, dudak=False)), [(1, "hazir", "kapali", True)])
            s.replik_yaz(b, 1, ("deniz", "Selam."), dudak=False)                   # kullanici sahnede kapattiysa kurulu olmasi gerekmez
            self.assertEqual(s.seslendir(b)["durum"], "tamamlandi")
        finally:
            shutil.move(mt.with_name("yok"), mt)
        shutil.move(ses, ses.with_name("venv_yok"))
        try:
            neden = "Ses modeli kurulu değil, seslendirme yapılamaz."
            self.assertEqual(s.get("/api/series/voice/ready")[1]["tts"]["neden"], neden)
            self._hata(s.post("/api/series/episode/voice_start", **b), 400, neden)
            self._hata(s.post("/api/series/cast/voice/preview", series_id=b["series_id"], asset_id="deniz"), 400, neden)
        finally:
            shutil.move(ses.with_name("venv_yok"), ses)

    # --- guncellik -----------------------------------------------------------
    def test_cekim_degisince_guncel_degil(self):
        s = self.s
        b = s.bolum_kur({2: [("deniz", "Merhaba.")]})
        ilk = s.seslendir(b, dudak=False)
        for n, neden in ((2, "Sahne 2 yeniden çekildi, seslendirme eski görüntüde kaldı."), (3, "Sahne 3 yeniden çekildi, seslendirilmiş bölümde eski çekim duruyor.")):
            klasor = s.film(b) / f"sahne_{n}"
            ds.klip_yaz(klasor / "video.avi", tohum=n + 4)
            (klasor / "cekim.json").write_text(json.dumps({"no": 2, "video_bayt": (klasor / "video.avi").stat().st_size}), encoding="utf-8")
            d = s.durum(b)
            self.assertEqual((d["guncel"], d["guncel_degil"]), (False, [{"sahne": n, "neden": neden}]))
            self.assertEqual(d["film_url"], ilk["film_url"], "eski seslendirme izlenmeye devam eder")
            ilk = s.seslendir(b, dudak=False)
            self.assertTrue(ilk["guncel"], ilk["guncel_degil"])

    def test_ses_ayar_ve_gecis_degisince_guncel_degil(self):
        s = self.s
        b = s.bolum_kur({1: [("deniz", "Merhaba.")]})
        s.seslendir(b, dudak=False)
        nedenler = []
        for degistir in (lambda: s.ses_ver(b["series_id"], "deniz", perde="ince"), lambda: s.post("/api/series/episode/dialogue", **b, sahne=1, ortam_sesi=0.8)):
            self.assertEqual(degistir()[0], 200)
            nedenler += [x["neden"] for x in s.durum(b)["guncel_degil"]]
            s.seslendir(b, dudak=False)
        senaryo = s.film(b) / "senaryo.json"
        senaryo.write_text(senaryo.read_text(encoding="utf-8").replace('"kesme"', '"erime"'), encoding="utf-8")
        nedenler += [x["neden"] for x in s.durum(b)["guncel_degil"]]
        self.assertEqual(nedenler, ["Sahne 1: karakterin sesi değişti.", "Sahne 1: seslendirme ayarı değişti.", "Bölümün geçişleri ya da başlık kartı değişti."])

    def test_film_yoksa_ve_sahneler_degistiyse_engel(self):
        s = self.s
        b = s.bolum_kur({1: [("deniz", "Merhaba.")]})
        dizi = series_manager.get_series(srv.SERIES_DIR, b["series_id"])
        s.post("/api/series/update", **b, scenes=dizi["episodes"][0]["scenes"][:2])
        self._hata(s.post("/api/series/episode/voice_start", **b), 400, "Bölümün sahneleri film üretildikten sonra değişti.")
        s.post("/api/series/update", series_id=b["series_id"], add_episode=True)
        engel = s.get("/api/series/episode/dialogue", series_id=b["series_id"], episode_no=2)[1]["engel"]
        self.assertEqual(engel, "Bölümün filmi henüz hazır değil. Önce bölümü üretin.")

    # --- karakterin sesi, replik kaydi ---------------------------------------
    def test_ses_ornegi_ve_dinleme(self):
        s = self.s
        sid = s.bolum_kur({}, turler=("metin",), sesler=())["series_id"]
        for ad, sn, hacim in (("ornek", 6, 0.4), ("kisa", 1, 0.4), ("sessiz", 6, 0)):
            ds.ff("-f", "lavfi", "-i", f"sine=frequency=200:duration={sn}", "-af", f"volume={hacim}", srv.GIRDI_DIR / f"{ad}.wav")
        self._hata(s.ses_ver(sid, "deniz", ref_wav="girdi/ornek.wav"), 400, "Ses örneğini kullanmak için izin kutusunu işaretleyin.")
        self._hata(s.ses_ver(sid, "deniz", ref_wav="girdi/kisa.wav", izin_onayi=True), 400, "Ses örneği çok kısa (1")
        self._hata(s.ses_ver(sid, "deniz", ref_wav="girdi/sessiz.wav", izin_onayi=True), 400, "Ses örneğinde konuşma duyulmuyor.")
        self._hata(s.ses_ver(sid, "deniz", ref_wav="../soylenenler.txt", izin_onayi=True), 400, "dosyası bulunamadı")
        kod, y = s.ses_ver(sid, "deniz", ref_wav="girdi/ornek.wav", izin_onayi=True)
        self.assertEqual((kod, y["ses"]["ref_wav"], y["ses"]["izin_onayi"], y["ses"]["ornek_url"]), (200, "girdi/ornek.wav", True, ""))

        self._hata(s.post("/api/series/cast/voice/preview", series_id=sid, asset_id="kaptan"), 400, "Kaptan için ses seçilmedi.")
        kod, y = s.post("/api/series/cast/voice/preview", series_id=sid, asset_id="deniz", metin="Bu benim sesim.")
        self.assertEqual(kod, 200, y)
        self.assertAlmostEqual(frekans(s.dosya(y["audio_url"])), 200, delta=4)
        self.assertEqual(y["series"]["cast"][0]["ses"]["ornek_url"], y["audio_url"])
        s.gunluk.unlink()
        self.assertEqual(s.post("/api/series/cast/voice/preview", series_id=sid, asset_id="deniz", metin="Bu benim sesim.")[1]["audio_url"], y["audio_url"])
        kod, y = s.post("/api/series/cast/voice/preview", series_id=sid, asset_id="deniz", metin="Kaydetmeden.", ses={"motor": "mms"})
        self.assertEqual((kod, "series" in y, s.soylenenler()), (200, False, ["Kaydetmeden."]))
        kod, y = s.post("/api/series/cast/voice", series_id=sid, asset_id="deniz", ses=None)
        self.assertEqual((kod, "ses" in y["series"]["cast"][0]), (200, False))

    def test_replik_kaydi_hesap_ve_oneri(self):
        s = self.s
        b = s.bolum_kur({1: [("deniz", "Merhaba.")]})
        kod, y = s.replik_yaz(b, 1, ("deniz", "Yalnız hesapla."), kaydet=False)
        self.assertEqual((kod, y["sigar"], y["satirlar"][0]["olculdu"], "series" in y), (200, True, False, False))
        self.assertEqual(s.get("/api/series/episode/dialogue", **b)[1]["sahneler"][0]["satirlar"][0]["metin"], "Merhaba.")
        kod, y = s.replik_yaz(b, 1, ("deniz", "Selam."), ("kaptan", "Selam."), dudak=False, ortam_sesi=0.5)
        self.assertEqual(y["series"]["episodes"][0]["scenes"][0]["seslendirme"], {"dudak": False, "ortam_sesi": 0.5})
        kod, y = s.post("/api/series/episode/dialogue", **b, sahne=1, dudak=True, ortam_sesi=None)
        sahne = y["series"]["episodes"][0]["scenes"][0]
        self.assertEqual((len(sahne["replikler"]), "seslendirme" in sahne), (2, False))
        self.assertIn("birden çok karakter", y["uyarilar"][0])

        sahne["prompt"] = 'Shot 1: Deniz turns and says "The light went out."'
        s.post("/api/series/update", **b, scenes=[{**sahne, "replikler": []}])
        sahne = s.get("/api/series/episode/dialogue", **b)[1]["sahneler"][0]
        self.assertEqual((sahne["kendi_sesinde_konusma"], sahne["satirlar"]), (True, []))
        self.assertEqual([(r["karakter_id"], r["metin"]) for r in sahne["oneri"]], [("deniz", "The light went out.")])

    def test_hatali_istekler(self):
        s = self.s
        b = s.bolum_kur({})
        for yol, ek, kod, metin in (
            ("voice_start", {}, 400, "Bölümde replik yok. Önce sahnelere replik yazın."),
            ("voice_start", {"sahneler": [9]}, 404, "Bu bölümde sahne 9 yok."),
            ("voice_start", {"sahneler": "hepsi"}, 400, "Seslendirilecek sahneler okunamadı."),
            ("voice_start", {"episode_no": 5}, 404, "Bölüm bulunamadı."),
            ("voice_start", {"series_id": "../x"}, 404, "Dizi bulunamadı."),
            ("dialogue", {"replikler": []}, 400, "Sahne numarası gerekli."),
            ("dialogue", {"sahne": 9, "replikler": []}, 404, "Bu bölümde sahne 9 yok."),
            ("dialogue", {"sahne": 1, "replikler": "x"}, 400, "Replikler okunamadı."),
            ("dialogue", {"sahne": 1, "replikler": [{"karakter_id": "yok", "metin": "a"}]}, 400, "1. repliğin karakteri kadroda yok."),
            ("dialogue", {"sahne": 1, "replikler": [{"karakter_id": "deniz", "metin": "a" * 401}]}, 400, "1. replik çok uzun."),
        ):
            with self.subTest(yol=yol, metin=metin):
                self._hata(s.post(f"/api/series/episode/{yol}", **{**b, **ek}), kod, metin)
        for satir, metin in ((("", "Kim konuşuyor?"), "Sahne 1: 1. repliğin karakteri seçilmedi."), (("deniz", "[susar] ..."), "Sahne 1: 1. replikte seslendirilecek sözcük yok.")):
            s.replik_yaz(b, 1, satir)
            self._hata(s.post("/api/series/episode/voice_start", **b), 400, metin)
        self.assertEqual(s.get("/api/series/yok")[0], 404)

    # --- kayitlarin yarismasi ------------------------------------------------
    def test_is_surerken_degisen_replik_ve_ses(self):
        s = self.s
        b = s.bolum_kur({1: [("deniz", "Bu eski cümle burada duruyor.")], 2: [("kaptan", "Bu değişmeyen cümle burada duruyor.")]})
        with mock.patch.dict(os.environ, {"SAHTE_SES_BEKLE": "0.3"}):
            s.basla(b, dudak=False)
            self.assertEqual(s.replik_yaz(b, 1, ("deniz", "Yeni cümle."))[0], 200)
            self.assertEqual(s.ses_ver(b["series_id"], "deniz", perde="ince")[0], 200)
            d = s.bitene_kadar(b)
        self.assertEqual(self._ozet(d), [(1, "hazir", "kapali", False), (2, "hazir", "kapali", True)])
        self.assertEqual(d["guncel_degil"], [{"sahne": 1, "neden": "Sahne 1: replikler değişti."}])
        deniz, kaptan = [c["ses"] for c in series_manager.get_series(srv.SERIES_DIR, b["series_id"])["cast"]]
        self.assertEqual((deniz["perde"], deniz["ornek_url"], "hece_sn" in deniz), ("ince", "", False), "eski sesin olcumu yeni sese yazilmaz")
        self.assertTrue(kaptan["ornek_url"])

    def test_is_surerken_kaydedilen_taslak_ezilmez(self):
        s = self.s
        b = s.bolum_kur({1: [("deniz", "Merhaba kaptan nasılsın.")]})
        dizi = series_manager.get_series(srv.SERIES_DIR, b["series_id"])
        dur = threading.Event()

        def kaydet():
            i = 0
            while not dur.is_set():
                i += 1
                series_manager.save_episode_draft(srv.SERIES_DIR, b["series_id"], 1, title=f"Gece {i}", scenes=[{**x, "replikler": None} for x in dizi["episodes"][0]["scenes"]])

        t = threading.Thread(target=kaydet)
        t.start()
        try:
            d = s.seslendir(b, dudak=False)
        finally:
            dur.set()
            t.join()
        bolum = series_manager.get_series(srv.SERIES_DIR, b["series_id"])["episodes"][0]
        self.assertEqual((d["durum"], d["guncel"]), ("tamamlandi", True), d)
        self.assertTrue(bolum["title"].startswith("Gece ") and bolum["voiced_video"] and bolum["scenes"][0]["replikler"])


class TestGuncellikMetni(unittest.TestCase):
    def test_eski_cekime_donus(self):
        bolum = mock.Mock(film_dir="x", film_engeli=lambda: "", yeni_izler=lambda n, eski: {**eski, "cekim": "1-100"}, birlestirme_izi=lambda: "b")
        film = {"sahneler": {"2": {"cekim": "3-120", "sesli": True}}, "birlestirme": "b"}
        self.assertEqual(series_voice_state.guncel_degil(bolum, {"film": film}),
                         [{"sahne": 2, "neden": "Sahne 2 için başka bir çekim seçildi, seslendirme eski görüntüde kaldı."}])


if __name__ == "__main__":
    unittest.main()
