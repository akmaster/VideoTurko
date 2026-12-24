#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_dizi_bolumu.py: bolum yeniden uretilirken ya da surdurulurken onayda secilen cekim kalir; istemdeki konusma ceviride bozulmaz."""

import unittest
from unittest import mock

from film_studyosu import FilmStudyosu, srv

KONUSMALI = ("One continuous shot, slow push-in: Deniz walks along the pier at night. audio: soft waves; "
             "the captain on the left says in Turkish: 'Kemal'in eski defteri bende, bir daha sorma.' [3.0 to 5.0 s]; no music")


class Taban(unittest.TestCase):
    def setUp(self):
        self.s = FilmStudyosu()
        self.s.__enter__()
        self.addCleanup(self.s.__exit__)
        self.sid = self.iste("/api/series/create", title="Fener")["series"]["series_id"]
        self.sahneler = [{"name": f"S{n}", "prompt": f"{ad} at dawn", "frames": 192, "baglanti": "kesme"} for n, ad in enumerate(("Pier", "Rope", "Lamp"), 1)]

    def iste(self, yol, beklenen=200, **govde):
        kod, y = self.s.post(yol, govde)
        self.assertEqual(kod, beklenen, y)
        return y

    def yaz(self, sahneler=None):
        return self.iste("/api/series/update", series_id=self.sid, episode_no=1, scenes=sahneler or self.sahneler)

    def uret(self, **ek):
        return self.iste("/api/series/episode/render", series_id=self.sid, episode_no=1, **ek)["film_id"]

    def onayla(self, film, eylemler, *, dur=False):
        """Onayli filmde sirayla kararlari verir: "approve", "retry" ya da {"action": "retry", ...}."""
        cekim = {}
        for karar in eylemler:
            karar = karar if isinstance(karar, dict) else {"action": karar}
            f = self.s.bekle(lambda: next((f for f in [self.s.durum(film)] if f["durum"] == "onay_bekliyor"
                                           and cekim.get(f["bekleyen_sahne"]) != f["sahneler"][f["bekleyen_sahne"] - 1]["cekim_sayisi"]), None))
            cekim[f["bekleyen_sahne"]] = f["sahneler"][f["bekleyen_sahne"] - 1]["cekim_sayisi"]
            self.iste("/api/film/action", film_id=film, **karar)
        if dur:
            self.s.bekle(lambda: self.s.durum(film)["bekleyen_sahne"] == dur)
            self.iste("/api/film/cancel")
        self.s.bitene_kadar(film)

    def tohumlar(self, film):
        return [x["tohum"] for x in self.s.get(f"/api/film/takes?film_id={film}")[1]["sahneler"]]

    def plan(self, film):
        govde = {"title": "x", "seed": 42, "film_id": film, "secilen_cekimler": True,
                 "scenes": [{"name": x["name"], "prompt": x["prompt"], "baglanti": x["baglanti"], "frames": x["frames"]} for x in self.sahneler]}
        return [x["hazir"] for x in self.iste("/api/film/plan", **govde)["sahneler"]]


class SecilenCekim(Taban):
    def test_onayda_secilen_cekim_yeni_uretilen_bolume_gecer(self):
        """Yeni film butun sahneleri 42 tohumuyla istiyor, onbellekten begenilmeyip yeniden cekilen ilk cekim geliyordu."""
        self.yaz()
        ilk = self.uret(approval_mode=True)
        self.onayla(ilk, ["retry", "approve", {"action": "retry", "prompt": "Wet rope at dawn"}, "approve", "approve"])
        t = self.tohumlar(ilk)
        self.assertNotEqual(t[0], 42)
        cekilen = len(self.s.motor.cekimler)

        self.sahneler[2]["prompt"] = "Broken lamp at dawn"
        self.sahneler.insert(0, {"name": "S0", "prompt": "Sea at dawn", "frames": 192, "baglanti": "kesme"})      # sira da kaydi
        self.yaz()
        self.assertEqual(self.plan(ilk), [False, True, True, False])
        yeni = self.uret(approval_mode=False)
        self.s.bitene_kadar(yeni)
        self.assertNotEqual(yeni, ilk)
        self.assertEqual(self.tohumlar(yeni)[1:3], t[:2])
        self.assertEqual(len(self.s.motor.cekimler) - cekilen, 2)       # yalniz yeni ve degisen sahne cekildi
        for n in (1, 2):
            self.assertEqual((self.s.filmler / yeni / f"sahne_{n + 1}" / "video.avi").read_bytes(),
                             (self.s.filmler / ilk / f"sahne_{n}" / "video.avi").read_bytes())

    def test_surdurulen_bolumde_onayda_secilen_cekim_kalir(self):
        self.yaz()
        film = self.uret(approval_mode=True)
        self.onayla(film, ["retry", "approve"], dur=2)
        once, video = self.tohumlar(film)[0], (self.s.filmler / film / "sahne_1" / "video.avi").read_bytes()
        self.assertNotEqual(once, 42)
        self.assertEqual(self.uret(resume=True, approval_mode=False), film)
        self.s.bitene_kadar(film)
        self.assertEqual((self.tohumlar(film)[0], (self.s.filmler / film / "sahne_1" / "video.avi").read_bytes()), (once, video))
        self.assertEqual(self.s.durum(film)["durum"], "tamamlandi")


class Ceviri(Taban):
    def cevir(self, metin, yanit, **ek):
        with mock.patch.object(srv, "_run_qwen_cli", return_value={"success": True, "text": yanit}) as model:
            y = self.iste("/api/series/translate_prompt", series_id=self.sid, text=metin, kind="video_prompt", **ek)
        return y, model

    def test_turkce_konusmali_ingilizce_istem_uretimde_yeniden_yazilmaz(self):
        """Tirnaktaki Turkce konusma yuzunden istem her uretimde dil modeline yeniden yazdiriliyor, konusma siliniyordu."""
        self.sahneler = [{**self.sahneler[0], "prompt": KONUSMALI}]
        self.yaz()
        with mock.patch.object(srv, "_run_qwen_cli", return_value={"success": True, "text": "x"}) as model:
            self.s.bitene_kadar(self.uret(approval_mode=False))
        model.assert_not_called()
        self.assertEqual(self.s.get(f"/api/series/{self.sid}")[1]["series"]["episodes"][0]["scenes"][0]["prompt"], KONUSMALI)
        y, model = self.cevir(KONUSMALI, "x")
        model.assert_not_called()
        self.assertEqual((y["turkish"], y["translated"], y["english_text"]), (False, False, KONUSMALI))

    def test_ceviride_konusma_oldugu_gibi_kalir(self):
        kaynak = "Kaptan kapıya döner ve 'Bu gece gitme.' der"
        y, model = self.cevir(kaynak, "The captain turns to the door and says 'Do not go tonight.'")
        self.assertIn("copy each quoted line word for word", model.call_args[0][0])
        self.assertTrue(y["english_text"].endswith("Spoken line in Turkish: 'Bu gece gitme.'"), y)
        y, _ = self.cevir(kaynak, "The captain turns and says 'Bu gece gitme.'")
        self.assertEqual(y["english_text"], "The captain turns and says 'Bu gece gitme.'")
        self.assertFalse(srv.series_ai.has_turkish_text(y["english_text"]))

    def test_yonergedeki_yer_tutucu_isteme_girmez(self):
        bas = "One continuous shot with no cuts, no edits and no transitions"       # gerçek modelin yanıtı böyle başlıyor
        y, _ = self.cevir("Balıkçı ağını toplar", f"{bas}, [camera move]: The fisherman gathers his net.")
        self.assertEqual(y["english_text"], f"{bas}: The fisherman gathers his net.")

    def test_kullanici_isterse_tek_turkce_sozcuk_de_cevrilir(self):
        karisik = "An old man with a beard is standing at the pier wearing an eski kasket"
        self.assertFalse(self.cevir(karisik, "y")[0]["translated"])
        self.assertTrue(self.cevir(karisik, "y", requested=True)[0]["translated"])


if __name__ == "__main__":
    unittest.main()
