#!/usr/bin/env python3
"""Kullanicinin kaydi ya da gorseli baskasininkinin yerine gecmesin: karakterler, dizi kadrosu, ilk kareler, akici kopyalar.
Hepsi gercek HTTP istekleriyle; resim ve video motorlari sahte."""
import json
import os
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from film_studyosu import FilmStudyosu, srv  # noqa: E402


def sahte_resim(istem, hedef, *_, **__):
    """Her cizim istemini yazar: hangi dosyada hangi cizimin durdugu okunabilsin."""
    hedef.parent.mkdir(parents=True, exist_ok=True)
    hedef.write_bytes(istem.encode("utf-8"))
    return True, None


class Taban(unittest.TestCase):
    def setUp(self):
        self.s = FilmStudyosu()
        self.s.__enter__()
        self.addCleanup(self.s.__exit__)

    def iste(self, yol, govde, beklenen=200):
        kod, y = self.s.post(yol, govde)
        self.assertEqual(kod, beklenen, y)
        return y


class KarakterKutuphanesi(Taban):
    def setUp(self):
        super().setUp()
        self.dosya = self.s.kok / "girdi" / "karakterler.json"
        self.sablon = self.s.kok / "girdi" / "sablonlar.json"
        for ad, yol in (("CHARACTERS_FILE", self.dosya), ("SABLONLAR_FILE", self.sablon)):
            y = mock.patch.object(srv, ad, yol)
            y.start()
            self.addCleanup(y.stop)

    def kaydet(self, ad, tarif, **ek):
        return [(c["name"], c["description"]) for c in self.iste("/api/characters", {"name": ad, "description": tarif, **ek})["characters"]]

    def test_yalniz_turkce_harfi_farkli_adlar_birbirinin_yerine_gecmez(self):
        self.kaydet("Gül", "uzun saçlı")
        self.assertEqual(self.kaydet("Göl", "kısa saçlı"), [("Gül", "uzun saçlı"), ("Göl", "kısa saçlı")])
        self.assertEqual(self.kaydet("Çöl", "yaşlı")[-1], ("Çöl", "yaşlı"))
        self.assertEqual(self.kaydet("gül", "gözlüklü"), [("gül", "gözlüklü"), ("Göl", "kısa saçlı"), ("Çöl", "yaşlı")])      # ayni ad: guncelleme
        kimlikler = [c["id"] for c in json.loads(self.dosya.read_text(encoding="utf-8"))]
        self.assertEqual(len(set(kimlikler)), 3)
        self.iste("/api/characters/delete", {"id": kimlikler[1]})
        self.assertEqual([c["name"] for c in self.s.get("/api/characters")[1]["characters"]], ["gül", "Çöl"])

    def test_not_defterinin_kaydettigi_dosya_okunur(self):
        self.dosya.write_bytes(b"\xef\xbb\xbf" + json.dumps([{"id": "deniz", "name": "Deniz", "description": "a"}]).encode())
        self.sablon.write_bytes(b"\xef\xbb\xbf" + json.dumps([{"id": "p1", "name": "Liman", "prompt": "a"}]).encode())
        self.assertEqual(self.kaydet("Kaptan", "b"), [("Deniz", "a"), ("Kaptan", "b")])
        self.assertEqual([p["name"] for p in self.iste("/api/presets", {"name": "Gece", "prompt": "b"})["presets"]], ["Liman", "Gece"])

    def test_okunamayan_dosyanin_kopyasi_kalir(self):
        yarim = '[{"id": "deniz", "name": "Deniz", "descr'
        self.dosya.write_text(yarim, encoding="utf-8")
        self.kaydet("Kaptan", "b")
        kopya, = self.dosya.parent.glob("karakterler_okunamadi_*.json")
        self.assertEqual(kopya.read_text(encoding="utf-8"), yarim)

    def test_yazilamayan_kayit_kaydedildi_denmez(self):
        self.kaydet("Deniz", "a")
        with mock.patch.object(srv.kayitlar, "_atomic_write_json", side_effect=PermissionError(13, "Access is denied")):
            self.iste("/api/characters", {"name": "Kaptan"}, 500)
            self.iste("/api/characters/delete", {"id": "deniz"}, 500)
            self.iste("/api/presets", {"name": "Gece", "prompt": "b"}, 500)
        self.assertEqual([c["name"] for c in self.s.get("/api/characters")[1]["characters"]], ["Deniz"])


class DiziGorselleri(Taban):
    def setUp(self):
        super().setUp()
        for ad, deger in (("_render_still_image", sahte_resim), ("_translate_to_en_if_needed", lambda metin, *_: (metin, False))):
            y = mock.patch.object(srv.series_routes, ad, deger)
            y.start()
            self.addCleanup(y.stop)
        self.sid = self.iste("/api/series/create", {"title": "Fener"})["series"]["series_id"]

    def kadroya(self, ad, tarif, kimlik="", portre=True):
        y = self.iste("/api/series/cast", {"series_id": self.sid, "asset_id": kimlik, "name": ad, "kind": "character", "identity_en": tarif,
                                           "generate_portrait": portre})
        return y["series"]["cast"]

    def oku(self, yol):
        return (self.s.kok / yol).read_bytes().decode("utf-8")

    def test_iki_karakterin_portresi_yeniden_cizilince_yuzler_karismaz(self):
        """Dosya adi kadro sayisindan geliyordu: ikinci cizim, birincinin yeni portresinin ustune yaziliyordu."""
        self.kadroya("Deniz", "deniz 1")
        kadro = self.kadroya("Kaptan", "kaptan 1")
        ilk = [k["ref_image"] for k in kadro]
        for tur in (2, 3):
            for k in kadro:
                son = self.kadroya(k["name"], f"{k['name'].lower()} {tur}", k["id"])
            self.assertEqual([self.oku(k["ref_image"]) for k in son], [f"deniz {tur}", f"kaptan {tur}"])
        self.assertEqual([self.oku(y) for y in ilk], ["deniz 1", "kaptan 1"])        # onceki portreler duruyor

    def test_yalniz_turkce_harfi_farkli_karakterler_ayri_kalir(self):
        ses = {"motor": "mms", "dil": "tr"}
        gul = self.kadroya("Gül", "woman")[0]
        self.iste("/api/series/cast/voice", {"series_id": self.sid, "asset_id": gul["id"], "ses": ses})
        kadro = self.kadroya("Göl", "girl", portre=False)
        self.assertEqual([(k["name"], k["identity_en"], bool(k.get("ses"))) for k in kadro], [("Gül", "woman", True), ("Göl", "girl", False)])
        self.assertEqual(len({k["id"] for k in kadro}), 2)
        kadro = self.kadroya("gül", "old woman", portre=False)      # ayni ad: ayni karakter guncellenir, sesi ve portresi kalir
        self.assertEqual([(k["name"], bool(k.get("ses")), bool(k["ref_image"])) for k in kadro], [("gül", True, True), ("Göl", False, False)])

    def sahneler(self, no=1):
        dizi = self.s.get(f"/api/series/{self.sid}")[1]["series"]
        return next(b for b in dizi["episodes"] if b["episode_no"] == no)["scenes"]

    def kareler(self, no=1):
        return [(s["name"], self.oku(s["hero_image"]) if s["hero_image"] else "") for s in self.sahneler(no)]

    def test_sahne_silinince_cizilen_kare_baska_sahnenin_karesini_ezmez(self):
        sahne = lambda n: {"name": f"S{n}", "prompt": f"scene {n}", "hero_prompt": f"still {n}", "frames": 56}  # noqa: E731
        self.iste("/api/series/update", {"series_id": self.sid, "episode_no": 1, "scenes": [sahne(n) for n in (1, 2, 3)]})
        ciz = lambda no: self.iste("/api/series/episode/storyboard", {"series_id": self.sid, "episode_no": 1, "scene_no": no})  # noqa: E731
        for no in (1, 2, 3):
            ciz(no)
        self.iste("/api/series/update", {"series_id": self.sid, "episode_no": 1, "scenes": self.sahneler()[1:]})
        ciz(2)
        self.assertEqual(self.kareler(), [("S2", "still 2"), ("S3", "still 3")])
        ciz(2)      # ikinci kez: kendi dosyasinin yerine
        self.assertEqual(self.kareler(), [("S2", "still 2"), ("S3", "still 3")])

    def test_iki_sahnenin_ortak_karesi_birinden_kaldirilinca_dosya_durur(self):
        """Eski surumde kareleri karismis bolumlerde iki sahne ayni dosyayi gosteriyor."""
        sahne = {"name": "S1", "prompt": "a", "hero_prompt": "still", "frames": 56}
        self.iste("/api/series/update", {"series_id": self.sid, "episode_no": 1, "scenes": [sahne, {**sahne, "name": "S2", "prompt": "b"}]})
        self.iste("/api/series/episode/storyboard", {"series_id": self.sid, "episode_no": 1, "scene_no": 1})
        ilk, ikinci = self.sahneler()
        ikinci.update(hero_image=ilk["hero_image"], hero_url=ilk["hero_url"])
        self.iste("/api/series/update", {"series_id": self.sid, "episode_no": 1, "scenes": [ilk, ikinci]})
        sil = {"series_id": self.sid, "episode_no": 1, "scene_no": 1}
        self.assertEqual(self.iste("/api/series/episode/storyboard/delete", sil)["moved_to"], "")
        self.assertEqual(self.kareler(), [("S1", ""), ("S2", "still")])
        self.assertTrue(self.iste("/api/series/episode/storyboard/delete", {**sil, "scene_no": 2})["moved_to"])

    def test_bolum_silinince_kalan_bolumlerin_kareleri_karismaz(self):
        """Kalan bolumler yeniden numaralanir, kareleri eski numarali klasorde kalir: 2. bolumun karesi ep_3 icindedir."""
        def bolum(no, n):
            sahne = {"name": f"S{n}", "prompt": f"scene {n}", "hero_prompt": f"still {n}", "frames": 56}
            self.iste("/api/series/update", {"series_id": self.sid, "episode_no": no, "scenes": [sahne]})
            self.iste("/api/series/episode/storyboard", {"series_id": self.sid, "episode_no": no, "scene_no": 1})
        for no in (1, 2, 3):
            bolum(no, no)
        self.iste("/api/series/episode/delete", {"series_id": self.sid, "episode_no": 1})
        self.assertEqual([self.kareler(no) for no in (1, 2)], [[("S2", "still 2")], [("S3", "still 3")]])
        self.iste("/api/series/update", {"series_id": self.sid, "add_episode": True})
        bolum(3, 4)                                 # yeni 3. bolum
        self.assertEqual([self.kareler(no) for no in (1, 2, 3)], [[("S2", "still 2")], [("S3", "still 3")], [("S4", "still 4")]])
        tasinan = self.iste("/api/series/episode/storyboard/delete", {"series_id": self.sid, "episode_no": 2, "scene_no": 1})["moved_to"]
        self.assertEqual(self.oku(tasinan), "still 3")
        self.assertEqual([self.kareler(no) for no in (1, 2, 3)], [[("S2", "still 2")], [("S3", "")], [("S4", "still 4")]])

    def test_cizim_surerken_sahne_silinince_kare_baska_sahneye_gitmez(self):
        """Cizim dakikalar alir ve sayfa yenilense de surer; o sirada sahne silinebilir, metni duzeltilebilir."""
        def kaydet(*sahneler):
            liste = [{"name": f"S{n}", "prompt": metin, "hero_prompt": f"still {n}", "frames": 56} for n, metin in sahneler]
            self.iste("/api/series/update", {"series_id": self.sid, "episode_no": 1, "scenes": liste})

        def ciz(surerken, beklenen=200):
            kaydet((1, "a"), (2, "b"), (3, "c"))

            def cizen(*a, **k):
                kaydet(*surerken)
                return sahte_resim(*a, **k)
            with mock.patch.object(srv.series_routes, "_render_still_image", cizen):
                return self.iste("/api/series/episode/storyboard", {"series_id": self.sid, "episode_no": 1, "scene_no": 2}, beklenen)
        ciz([(2, "b"), (3, "c")])                               # onundeki sahne silindi
        self.assertEqual(self.kareler(), [("S2", "still 2"), ("S3", "")])
        ciz([(3, "c"), (1, "a"), (2, "b")])                     # yeri degisti
        self.assertEqual(self.kareler(), [("S3", ""), ("S1", ""), ("S2", "still 2")])
        ciz([(1, "a"), (2, "b, rain"), (3, "c")])               # yalniz metni degisti
        self.assertEqual(self.kareler(), [("S1", ""), ("S2", "still 2"), ("S3", "")])
        hata = ciz([(1, "a"), (3, "c")], 409)["error"]          # cizilen sahne silindi
        self.assertEqual(self.kareler(), [("S1", ""), ("S3", "")])
        self.assertEqual(self.oku(hata.split("Dosyası duruyor: ")[1]), "still 2")

    def test_turkce_istemi_cevrilen_bolum_filmine_baglanir(self):
        """Ceviri kaydedilince eldeki bolum eskiyordu: film_id kayda gecmiyor, bolum uretilmemis gorunuyordu."""
        sahneler = [{"name": f"S{n}", "prompt": metin, "frames": 56} for n, metin in ((1, "Gemi limandan ayrılır"), (2, "A gull lands"))]
        self.iste("/api/series/update", {"series_id": self.sid, "episode_no": 1, "scenes": sahneler})

        def cevir(metin, *_):
            if "ı" not in metin:
                return metin, False
            duzelt = [{**s, "name": s["name"] + " yeni"} for s in self.sahneler()]          # ceviri surerken kullanici da yaziyor
            self.iste("/api/series/update", {"series_id": self.sid, "logline": "Sis", "episode_no": 1, "scenes": duzelt})
            return "The ship leaves the harbour", True
        with mock.patch.object(srv.series_routes, "_translate_to_en_if_needed", cevir):
            y = self.iste("/api/series/episode/render", {"series_id": self.sid, "episode_no": 1, "approval_mode": False})
        self.s.bitene_kadar(y["film_id"])
        dizi = self.s.get(f"/api/series/{self.sid}")[1]["series"]
        bolum = dizi["episodes"][0]
        self.assertEqual((bolum["film_id"], bolum["film_ids"]), (y["film_id"], [y["film_id"]]))
        self.assertEqual([s["prompt"] for s in bolum["scenes"]], ["The ship leaves the harbour", "A gull lands"])
        self.assertEqual((dizi["logline"], [s["name"] for s in bolum["scenes"]]), ("Sis", ["S1 yeni", "S2 yeni"]))

    def test_kare_istemi_cevrilirken_yazilan_metin_kaybolmaz(self):
        """Arayuz yazilani 1 saniyede kaydeder; ceviri bitince istegin basindaki sahneler onun ustune yaziliyordu."""
        def sahneler(ikinci):
            return [{"name": "S1", "prompt": "a", "hero_prompt": "sisli iskele", "end_prompt": "boş iskele", "frames": 56},
                    {"name": "S2", "prompt": ikinci, "frames": 56}]
        for hedef, alan in (("hero", "hero_prompt"), ("end", "end_prompt")):
            self.iste("/api/series/update", {"series_id": self.sid, "episode_no": 1, "scenes": sahneler("")})

            def cevir(*_):
                self.iste("/api/series/update", {"series_id": self.sid, "episode_no": 1, "scenes": sahneler("yeni yazilan")})
                return "misty pier", True
            with mock.patch.object(srv.series_routes, "_translate_to_en_if_needed", cevir):
                self.iste("/api/series/episode/storyboard", {"series_id": self.sid, "episode_no": 1, "scene_no": 1, "target": hedef})
            ilk, ikinci = self.sahneler()
            self.assertEqual((ilk[alan], ikinci["prompt"]), ("misty pier", "yeni yazilan"))
            self.assertEqual(self.oku(ilk["end_image" if hedef == "end" else "hero_image"]), "misty pier")

    def test_onceki_filmi_calisan_dizi_silinmez(self):
        """Bolum yeniden uretilince ep.film_id yeni filmi gosterir; eski filmde sahne yeniden cekilirken dizi silinebiliyordu."""
        dosya = srv.SERIES_DIR / self.sid / "series.json"
        dizi = json.loads(dosya.read_text(encoding="utf-8"))
        dizi["episodes"][0].update(film_id="film_b", film_ids=["film_a", "film_b"])
        dosya.write_text(json.dumps(dizi), encoding="utf-8")
        (srv.FILM_JOBS_DIR / "film_a").mkdir(parents=True)
        dur = threading.Event()
        is_ = threading.Thread(target=dur.wait, daemon=True)
        is_.start()
        self.addCleanup(dur.set)
        with mock.patch.object(srv, "_active_film_id", "film_a"), mock.patch.object(srv, "_active_film_thread", is_):
            self.iste("/api/series/delete", {"series_id": self.sid}, 409)
        self.assertTrue((srv.FILM_JOBS_DIR / "film_a").is_dir())


class AkiciKopya(Taban):
    def setUp(self):
        super().setUp()
        self.klasor = srv.JOBS_DIR / "20260101-120000-abcdef"
        self.klasor.mkdir()
        (self.klasor / "video.mp4").write_bytes(b"asil")
        self.basarili = True

        def akicilastir(input_path, output_path, mi_mode, **_):
            output_path.write_bytes(mi_mode.encode())
            return (True, output_path, None) if self.basarili else (False, None, "Bellek yetmedi")
        y = mock.patch.object(srv, "enhance_video", side_effect=akicilastir)
        y.start()
        self.addCleanup(y.stop)

    def iste_fps(self, mod, beklenen=200, **ek):
        return self.iste("/api/fps_boost", {"job_id": self.klasor.name, "mode": mod, "target_fps": 60, **ek}, beklenen)

    def kopyalar(self):
        return {p.name: p.read_text() for p in self.klasor.glob("*fps.mp4")}

    def test_onceki_kopyanin_ustune_yazilmaz(self):
        self.assertEqual(self.iste_fps("rife")["url"], f"/media/runs/studio_jobs/{self.klasor.name}/video_60fps.mp4")
        self.assertTrue(self.iste_fps("blend")["url"].endswith("/video_2_60fps.mp4"))
        self.assertEqual(self.kopyalar(), {"video_60fps.mp4": "rife", "video_2_60fps.mp4": "blend"})
        simdi = time.time()
        os.utime(self.klasor / "video_60fps.mp4", (simdi - 60, simdi - 60))
        os.utime(self.klasor / "video.mp4", (simdi - 90, simdi - 90))
        with mock.patch.object(srv.rota_galeri.gb, "onbellekli", return_value={"fps": 60}):       # galeri: her hizin en yenisi
            kopya, = srv.rota_galeri._ek_surumler(self.klasor.glob("*fps.mp4"), self.klasor / "video.mp4")
        self.assertTrue(kopya["url"].endswith("/video_2_60fps.mp4"))

    def test_basarisiz_deneme_eskisini_bozmaz_ve_yarim_dosya_birakmaz(self):
        self.iste_fps("rife")
        self.basarili = False
        self.iste_fps("blend", 500)
        self.assertEqual(self.kopyalar(), {"video_60fps.mp4": "rife"})
        gorev = self.iste_fps("mci", **{"async": True})["task_id"]
        self.s.bekle(lambda: self.s.get(f"/api/postprocess_status?task_id={gorev}")[1]["status"] == "error")
        self.s.bekle(lambda: self.kopyalar() == {"video_60fps.mp4": "rife"})


if __name__ == "__main__":
    unittest.main()
