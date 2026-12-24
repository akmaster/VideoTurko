"""Karakter alanı (karakter, kıyafet, mekân, nesne, çekim stili): alan listeleri, kayıtlar, otomatik doldurma, fotoğraf işi.

GPU ve model gerekmez: sahte dil modeli (kutuphane_sahte_model.py) ve sahte çizici.
python -B -m unittest tests/test_kutuphane.py -v"""

import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

from film_studyosu import FilmStudyosu, srv  # noqa: E402
from studio.sunucu import kutuphane_alan as alan  # noqa: E402
from studio.sunucu import kutuphane_giyim  # noqa: E402
from studio.sunucu import kutuphane_sozcuk as sozcuk  # noqa: E402
from studio.sunucu import kutuphane_tek  # noqa: E402
from studio.sunucu import kutuphane_tur  # noqa: E402

GERCEK_POPEN = subprocess.Popen          # FilmStudyosu film motoru için değiştirir; sahte dil modeli gerçekten açılır
KADIN = {"tur": "İnsan", "yas_grubu": "Genç yetişkin", "cinsiyet": "Kadın"}
COCUK = {"tur": "İnsan", "yas_grubu": "Çocuk", "cinsiyet": "Erkek"}
SADE = "wearing a plain solid grey T-shirt, plain solid grey full-length trousers and plain white sneakers"
KOPEK = {"tur": "Hayvan", "sinif": "Memeli", "hayvan": "Köpek", "irk": "Kangal", "yas_grubu": "Yavru", "cinsiyet": "Dişi"}


class TestAlanListeleri(unittest.TestCase):
    def test_listeler_tutarli(self):
        for ad, t in alan.tanimlar().items():
            basamaklar = {b["id"] for b in t["agac"]}
            kosullar = [x.get("kosul") for b in t["bolumler"] for x in (b, *b["alanlar"])] + [b["kosul"] for b in t["agac"]]
            for k in filter(None, kosullar):
                for parca in k.split("&"):
                    m = re.fullmatch(r"\s*(\w+)!?=(.+)", parca)
                    self.assertIn(m[1], basamaklar, (ad, k))
                    secenekler = {o["ad"] for b in t["agac"] if b["id"] == m[1] for o in b["secenekler"]}
                    self.assertLessEqual({d.strip() for d in m[2].split(",")}, secenekler, (ad, k))
            for b in t["bolumler"]:
                for a in b["alanlar"]:
                    adlar = [o["ad"] for o in a.get("secenekler", [])]
                    ingilizce = [o.get("en", "none") for o in a.get("secenekler", [])]
                    self.assertEqual(len(adlar), len(set(adlar)), a["id"])
                    self.assertEqual(len(ingilizce), len(set(ingilizce)), a["id"])
                    if a["tur"] == "metin":
                        self.assertTrue(a["anlam"], a["id"])

    def test_her_tur_seciminde_alan_kimligi_tek(self):
        for kol, agac in (("karakter", KADIN), ("karakter", COCUK), ("karakter", KOPEK), ("mekan", {"ortam": "İç mekân"}), ("stil", {})):
            kimlikler = [a["id"] for a in alan.alanlar(kol, agac)]
            self.assertEqual(len(kimlikler), len(set(kimlikler)))
            self.assertIn("ad", kimlikler)

    def test_cocukta_makyaj_sakal_dovme_yok(self):
        kimlikler = {a["id"] for a in alan.alanlar("karakter", COCUK)}
        self.assertFalse(kimlikler & {"makyaj", "ruj", "sakal", "biyik", "dovme", "meslek"})
        self.assertIn("dovme", {a["id"] for a in alan.alanlar("karakter", KADIN)})

    def test_agac_uymayan_secimi_dusurur(self):
        self.assertEqual(alan.agaci_temizle("karakter", {**KOPEK, "sinif": "Kuş"}), {"tur": "Hayvan", "sinif": "Kuş"})
        self.assertEqual(alan.agaci_temizle("karakter", {**KOPEK, "irk": "Çoban köpeği"})["irk"], "Çoban köpeği")       # elle yazılan ırk
        self.assertEqual(alan.agaci_temizle("karakter", {"tur": "Uzaylı"}), {})

    def test_tarif(self):
        d = {"ad": "Lena", "yas": 30, "koken": "İsviçreli", "kulak": "orta", "goz_rengi": "mavi", "ust": "Lacivert kazak", "taki": "Yok", "ses_tonu": "ince"}
        c = {"koken": {"tr": "İsviçreli", "en": "Swiss"}, "ust": {"tr": "Lacivert kazak", "en": "navy sweater"}}
        m = alan.tarif("karakter", KADIN, d, c)
        self.assertEqual(m, "a 30-year-old Swiss woman, blue eyes, wearing navy sweater, high-pitched voice")
        self.assertNotIn("voice", alan.tarif("karakter", KADIN, d, c, "foto"))
        self.assertTrue(alan.tarif("karakter", {**KADIN, "yas_grubu": "Yaşlı"}, {"yas": 80}).startswith("an 80-year-old woman"))
        c["ust"]["tr"] = "Eski kazak"           # alan sonradan değişti: eski çeviri kullanılmaz
        self.assertEqual(alan.cevrilmemis("karakter", KADIN, d, c), {"ust": "Lacivert kazak"})

    def test_dizi_tarifi_sinirda_kalir(self):
        d = {a["id"]: a["secenekler"][0]["ad"] if "secenekler" in a else 100 if a["tur"] == "sayi" else "x" * 60 for a in alan.alanlar("karakter", KADIN)}
        m = alan.tarif("karakter", KADIN, d, {}, "dizi", 800)
        self.assertLessEqual(len(m), 800)
        self.assertIn("hair", m)


class KutuphaneTesti(unittest.TestCase):
    def setUp(self):
        self.s = FilmStudyosu().__enter__()
        self.addCleanup(self.s.__exit__, None, None, None)
        for y in (mock.patch("subprocess.Popen", GERCEK_POPEN),
                  mock.patch.object(srv, "CHARACTERS_FILE", self.s.kok / "girdi" / "karakterler.json"),
                  mock.patch.object(srv.kutuphane_foto, "olanaklar", lambda: {"hizli": True, "koru": True}),
                  mock.patch.object(srv.kutuphane_doldur.Model, "_komut", staticmethod(lambda: [sys.executable, str(Path(__file__).with_name("kutuphane_sahte_model.py"))])),
                  mock.patch.object(srv.series_routes, "_render_still_image", self._ciz)):
            y.start()
            self.addCleanup(y.stop)
        self.cizimler, self.cizerken = [], None

    def _ciz(self, istem, hedef, w, h, motor, srv_mod, ref_image=None, ref_images=None, tohum=None, sure_siniri=300):
        self.cizimler.append({"istem": istem, "dosya": hedef, "boyut": (w, h), "motor": motor, "refler": ref_images or []})
        if self.cizerken:
            self.cizerken(len(self.cizimler))
        hedef.write_bytes(b"\x89PNG" + b"0" * 2000)
        return True, None

    def post(self, adres, **govde):
        return self.s.post(f"/api/library/{adres}", govde)

    def kaydet(self, kol="karakter", agac=KADIN, **alanlar):
        kod, d = self.post("save", koleksiyon=kol, agac=agac, alanlar={"ad": "Lena", **alanlar}, el=["ad"], ceviri={}, anlat="kısa not")
        self.assertEqual(kod, 200, d)
        return d["kayit"]

    def bekle(self, sn=20):
        son = time.monotonic() + sn
        while time.monotonic() < son:
            i = self.s.get("/api/library/job")[1]["is"]
            if i and i["durum"] != "suruyor" and not srv.surec.mesgul_tutuyor_mu("kutuphane"):
                return i
            time.sleep(0.05)
        self.fail("iş bitmedi")

    def kayit(self, kol, kimlik):
        return next(k for k in self.s.get(f"/api/library/records?koleksiyon={kol}")[1]["kayitlar"] if k["id"] == kimlik)


class TestKayitlar(KutuphaneTesti):
    def test_kaydet_degistir_cogalt_sil(self):
        k = self.kaydet(yas=30, goz_rengi="mavi", kulak="olmayan")
        self.assertNotIn("kulak", k["alanlar"])
        self.assertEqual(k["ozet"], "Genç yetişkin, kadın")
        eski = self.s.get("/api/characters")[1]["characters"][0]            # Üret menüsünün okuduğu alanlar
        self.assertEqual((eski["name"], eski["prompt_snippet"]), ("Lena", f"a 30-year-old woman, blue eyes, {SADE}"))
        kod, d = self.post("save", koleksiyon="karakter", id=k["id"], agac=KADIN, alanlar={"ad": "Lena B", "yas": 31})
        self.assertEqual(len(self.s.get("/api/library/records?koleksiyon=karakter")[1]["kayitlar"]), 1)
        kopya = self.post("copy", koleksiyon="karakter", id=k["id"])[1]["kayit"]
        self.assertEqual((kopya["ad"], kopya["alanlar"]["yas"]), ("Lena B 2", 31))
        self.assertEqual(self.post("delete", koleksiyon="karakter", id=k["id"])[0], 200)
        self.assertEqual([x["id"] for x in self.s.get("/api/library/records?koleksiyon=karakter")[1]["kayitlar"]], [kopya["id"]])
        self.assertEqual(self.post("save", koleksiyon="karakter", id="yok", alanlar={"ad": "a"})[0], 404)
        self.assertEqual(self.post("save", koleksiyon="karakter", alanlar={})[0], 400)
        self.assertEqual(self.post("save", koleksiyon="gizli", alanlar={"ad": "a"})[0], 400)

    def test_eski_karakter_bozulmaz(self):
        (self.s.kok / "girdi" / "yuz.png").write_bytes(b"x")
        self.s.post("/api/characters", {"name": "Kaptan", "role": "Rol", "prompt_snippet": "a sea captain", "face_img": "girdi/yuz.png"})
        k = self.s.get("/api/library/records?koleksiyon=karakter")[1]["kayitlar"][0]
        self.assertEqual((k["ad"], k["tarif"], k["elle_tarif"], k["fotolar"]["onden"]["yol"]), ("Kaptan", "a sea captain", True, "girdi/yuz.png"))
        self.post("save", koleksiyon="karakter", id=k["id"], agac={}, alanlar={"ad": "Kaptan"}, tarif_el=k["tarif"])
        c = self.s.get("/api/characters")[1]["characters"][0]
        self.assertEqual((c["prompt_snippet"], c["face_img"], c["role"]), ("a sea captain", "girdi/yuz.png", "Rol"))

    def test_koleksiyonlar_ayri(self):
        self.kaydet("mekan", {"ortam": "Dış mekân", "tur": "Kıyı", "yer": "İskele"})
        self.kaydet("nesne", {"tur": "Eşya", "cesit": "Fener"})
        for kol in ("mekan", "nesne"):
            self.assertEqual(len(self.s.get(f"/api/library/records?koleksiyon={kol}")[1]["kayitlar"]), 1)
        self.assertEqual(self.s.get("/api/library/records?koleksiyon=karakter")[1]["kayitlar"], [])

    def test_foto_yolu_disari_cikamaz(self):
        k = self.kaydet()
        (self.s.kok / "gizli.png").write_bytes(b"x")
        for yol in ("../gizli.png", "girdi/../gizli.png", "girdi/karakterler.json", "girdi/yok.png"):
            self.assertEqual(self.post("photo", koleksiyon="karakter", id=k["id"], aci="onden", yol=yol)[0], 400, yol)

    def test_diziye_ekle_ses_ve_kisa_tarifle(self):
        k = self.kaydet(yas=30, ifade="gülümser", sac_rengi="kumral")
        kod, d = self.post("voice", id=k["id"], ses={"motor": "chatterbox", "dil": "tr", "perde": "ince"})
        self.assertEqual((kod, d["kayit"]["ses"]["perde"]), (200, "ince"))
        sid = self.s.post("/api/series/create", {"title": "Deneme"})[1]["series"]["series_id"]
        kod, d = self.post("to_series", koleksiyon="karakter", id=k["id"], series_id=sid)
        kadro = d["series"]["cast"][0]
        self.assertEqual((kadro["kind"], kadro["identity_en"], kadro["ses"]["perde"]), ("character", f"a 30-year-old woman, light brown hair, {SADE}", "ince"))
        self.post("to_series", koleksiyon="karakter", id=k["id"], series_id=sid)           # yeniden ekleme günceller
        self.assertEqual(len(self.s.get(f"/api/series/{sid}")[1]["series"]["cast"]), 1)
        self.assertEqual(self.post("to_series", koleksiyon="stil", id=k["id"], series_id=sid)[0], 400)


class TestDoldurma(KutuphaneTesti):
    def test_her_sayfa_dolar(self):
        for kol, anlat in (("karakter", "30 yaşında İsviçreli kadın, 172 cm"), ("kiyafet", "balıkçı kıyafeti"), ("mekan", "iskele"), ("nesne", "fener"), ("stil", "sisli")):
            kod, d = self.post("fill", koleksiyon=kol, anlat=anlat, agac={}, alanlar={}, el=[], ceviri={})
            self.assertEqual(kod, 200, d)
            i = self.bekle()
            self.assertEqual(i["durum"], "bitti", i)
            s = i["sonuc"]
            beklenen = {a["id"] for a in alan.alanlar(kol, s["agac"])} - (kutuphane_giyim.giyim_alanlari() if kol == "karakter" else set())       # giysi sorulmaz
            self.assertLessEqual(beklenen ^ set(s["alanlar"]), {"sac_modeli", "sac_tipi", "sakal_rengi"}, kol)  # kazınmış saçın modeli olmaz
            self.assertEqual(alan.cevrilmemis(kol, s["agac"], s["alanlar"], s["ceviri"]), {})
            if kol == "karakter":
                self.assertEqual((s["alanlar"]["yas"], s["alanlar"]["boy_cm"], s["agac"]["yas_grubu"]), (30, 172, "Genç yetişkin"))

    def test_tribun_notu_stadyum_olur_ve_bakis_kaybolmaz(self):
        not_ = "trübünden sahaya bakış sahad futbvolcular var"
        agac = {}
        for _ in range(3):
            b = alan.basamaklar("mekan", agac)[-1]
            agac[b["id"]] = sozcuk.nottaki_tur("mekan", agac, b, not_)
        self.assertEqual(agac, {"ortam": "Dış mekân", "tur": "Spor alanı", "yer": "Stadyum tribünü"})
        self.assertEqual(sozcuk.nottaki_tur("mekan", {"ortam": "İç mekân"}, alan.basamaklar("mekan", {"ortam": "İç mekân"})[-1], not_), "")
        self.post("fill", koleksiyon="mekan", anlat=not_, agac={}, alanlar={}, el=[])
        s = self.bekle()["sonuc"]
        self.assertEqual((s["agac"]["yer"], s["alanlar"]["kadraj"]), ("Stadyum tribünü", "Trübünden sahaya bakış sahad futbvolcular var"))
        for amac, var in (("foto", True), ("gece", True), ("dizi", False)):
            self.assertEqual(s["ceviri"]["kadraj"]["en"] in alan.tarif("mekan", s["agac"], s["alanlar"], s["ceviri"], amac), var, amac)

    def test_kilitli_alan_ve_secilen_tur_kalir(self):
        self.post("fill", koleksiyon="karakter", anlat="yaşlı bir adam", agac=KADIN, alanlar={"ad": "Lena", "goz_rengi": "yeşil", "kulak": "küçük"}, el=["agac", "ad", "goz_rengi"], ceviri={})
        s = self.bekle()["sonuc"]
        self.assertEqual((s["agac"], s["alanlar"]["ad"], s["alanlar"]["goz_rengi"]), (KADIN, "Lena", "yeşil"))

    def test_hayvan_dolar(self):
        self.post("fill", koleksiyon="karakter", anlat="yaşlı köpek", agac=KOPEK, alanlar={}, el=["agac"], ceviri={})
        i = self.bekle()
        self.assertEqual(i["durum"], "bitti", i)
        self.assertEqual({a["id"] for a in alan.alanlar("karakter", KOPEK)}, set(i["sonuc"]["alanlar"]))

    def test_nottaki_sayilar(self):
        self.assertEqual(srv.kutuphane_doldur.notu_oku("8 yaşında, 1,30 boyunda, 28 kilo"), {"yas": 8, "boy_cm": 130, "kilo_kg": 28})
        self.assertEqual([srv.kutuphane_doldur.yas_grubu(y) for y in (1, 8, 15, 30, 50, 90)], ["Bebek", "Çocuk", "Ergen", "Genç yetişkin", "Orta yaşlı", "Yaşlı"])

    def test_model_yoksa_anlasilir_hata(self):
        with mock.patch.object(srv.kutuphane_doldur.Model, "_komut", staticmethod(lambda: [sys.executable, "-c", "print('failed to allocate CUDA0 buffer'); raise SystemExit(1)"])):
            self.post("fill", koleksiyon="stil", anlat="a", agac={}, alanlar={}, el=[], ceviri={})
            i = self.bekle()
        self.assertEqual(i["durum"], "hata")
        self.assertIn("VRAM", i["hata"])


class TestSozcukler(unittest.TestCase):
    def test_parcalardan_duzgun_turkce_yazilir(self):
        b = sozcuk.birlestir
        self.assertEqual(b("ust", {"item": "sweater", "colour": "navy blue", "material": "wool"}), ("Lacivert yün kazak", "navy blue wool sweater"))
        self.assertEqual(b("alt", {"item": "jeans", "colour": "blue", "material": "denim"}), ("Mavi kot pantolon", "blue jeans"))
        self.assertEqual(b("tasma", {"item": "none", "colour": "red"}), ("Yok", "none"))
        self.assertIsNone(b("ust", {"item": sozcuk.BASKA}))

    def test_nottaki_sozcuk_dogrudan_alinir(self):
        n = "sarı balıkçı yağmurluğu, lastik çizme"
        self.assertEqual(sozcuk.nottan("dis_parca", n), {"item": "fisherman's raincoat", "colour": "yellow"})
        self.assertEqual(sozcuk.nottan("ayakkabi", n), {"item": "tall boots", "material": "rubber"})
        self.assertEqual(sozcuk.nottan("koken", "30 yaşında İsviçreli kadın"), {"item": "Swiss"})
        self.assertEqual(sozcuk.birlestir("dovme", {"item": "small anchor tattoo", "place": "on the left forearm"})[1], "small anchor tattoo on the left forearm")

    def test_nottaki_tur(self):
        def tur(kol, agac, metin):
            return sozcuk.nottaki_tur(kol, agac, alan.basamaklar(kol, agac)[-1], metin)
        self.assertEqual(tur("nesne", {}, "paslı eski balıkçı feneri"), "Eşya")
        self.assertEqual(tur("nesne", {"tur": "Eşya"}, "paslı eski balıkçı feneri"), "Fener")
        self.assertEqual(tur("mekan", {"ortam": "Dış mekân"}, "Rize’de eski bir balıkçı iskelesi"), "Kıyı")
        self.assertEqual(tur("karakter", {"tur": "Hayvan"}, "çizgi filmden çıkmış turuncu kedi"), "Memeli")
        self.assertEqual(tur("nesne", {}, "masal kitabındaki şey"), "")

    def test_her_sozcuk_alani_gercek_bir_yazi_alanidir(self):
        yazi = {a["id"] for kol in alan.tanimlar().values() for b in kol["bolumler"] for a in b["alanlar"] if a["tur"] == "metin"}
        self.assertLessEqual(set(sozcuk._oku()[1]), yazi)

    def test_celiskili_secimler_duzelir(self):
        s = {"sac_uzunlugu": "kısa", "sac_modeli": "at kuyruğu", "makyaj": "gece", "ruj": "kırmızı", "kas_stili": "alınmış"}
        srv.kutuphane_doldur.uyumla({"cinsiyet": "Erkek"}, s, "a fisherman")
        yer = {"isik_kaynagi": "ay", "saat": "şafak"}
        srv.kutuphane_doldur.uyumla({}, yer, "")
        self.assertEqual(yer["isik_kaynagi"], "güneş")
        self.assertEqual(sozcuk.nottaki_secenek(alan.tanimlar()["mekan"]["bolumler"][[b["id"] for b in alan.tanimlar()["mekan"]["bolumler"]].index("zaman")]["alanlar"][2], "sisli bir iskele"), "sisli")
        self.assertEqual(s, {"sac_uzunlugu": "kısa", "sac_modeli": "yana taranmış", "makyaj": "yok", "ruj": "yok", "kas_stili": "doğal"})

    def test_pantolon_ve_kazak_boyu_uyumlanir(self):
        s = {"alt_parca": "Koyu gri kot pantolon", "alt_boy": "diz", "ust_parca": "Sarı boğazlı kazak", "kol": "yok"}
        srv.kutuphane_doldur.uyumla({}, s, "yellow fisherman's raincoat")
        self.assertEqual((s["alt_boy"], s["kol"]), ("uzun", "uzun"))
        s = {"alt_parca": "Mavi şort", "alt_boy": "diz", "ust_parca": "Beyaz atlet", "kol": "yok"}
        srv.kutuphane_doldur.uyumla({}, s, "summer outfit")
        self.assertEqual((s["alt_boy"], s["kol"]), ("diz", "yok"))

    def test_mekana_notta_olmayan_deniz_ve_dag_girmez(self):
        s, c = {"konum": "Dış açıda", "su": "deniz", "zemin": "Tozlu beton", "uzak": "Sisli dağlar", "kalabalik": "birkaç kişi"}, {"konum": {"tr": "Dış açıda", "en": "open-air"}}
        kutuphane_tur.mekani_uyumla({"tur": "Spor alanı", "yer": "Stadyum tribünü"}, s, c, "view from the stands to the pitch")
        self.assertEqual(s, {"konum": "Yok", "su": "yok", "zemin": "Yeşil çim saha", "uzak": "Coşkulu kalabalık", "kalabalik": "kalabalık"})
        s = {"konum": "Rize", "su": "deniz", "zemin": "Tahta"}
        kutuphane_tur.mekani_uyumla({"tur": "Kıyı", "yer": "İskele"}, s, {"konum": {"tr": "Rize", "en": "Rize"}}, "a pier in Rize")
        self.assertEqual(s, {"konum": "Rize", "su": "deniz", "zemin": "Tahta"})

    def test_kapali_yerde_agac_manzara_ve_yagmur_olmaz(self):
        s = {"bitki": "Çam ağaçları", "acikliklar": "Yok", "uzak": "Karlı zirveler", "ortam_sesi": "Yağmur", "hava": "açık"}
        kutuphane_tur.mekani_uyumla({"ortam": "İç mekân", "tur": "Spor salonu", "yer": "Buz pisti"}, s, {"one_cikan": {"tr": "Büyük ayna", "en": "large mirror"}}, "people on an ice rink")
        self.assertEqual(s.pop("one_cikan"), "Yok")
        self.assertEqual((s["bitki"], s["uzak"], s["ortam_sesi"]), ("Yok", "Yok", "Havalandırma uğultusu"))

    def test_her_soru_onceki_yanitlari_gorur(self):
        sorular = []

        class Model:
            def sor(self, sistem, soru, sema, *_):
                sorular.append(soru)
                s = sema["answer"]
                return {"answer": s["enum"][0] if "enum" in s else {"item": "helmet", "colour": "red", "material": "leather"} if s.get("type") == "object" else "none"}
        alanlar = [a for a in alan.alanlar("kiyafet", {"kim": "Erkek", "tarz": "Üniforma", "mevsim": "Yaz"}) if a["id"] in ("yaka", "sapka", "ana_renk")]
        s, c, yazilan = kutuphane_tek.doldur(Model(), "outfit", "firefighter outfit", "Note: x", alanlar, "itfaiyeci", {"yaka": "gömlek"})
        self.assertEqual((s["yaka"], s["sapka"], c["sapka"]["en"], yazilan), ("gömlek", "Kırmızı deri kask", "red leather helmet", {}))
        self.assertEqual(len(sorular), 2)                       # hazır alan sorulmaz
        self.assertNotIn("Ana renk: black", sorular[0])
        self.assertIn("Ana renk: black", sorular[1])

    def test_listede_olmayan_giysi_notun_sozcugudur(self):
        class Model:
            def sor(self, sistem, soru, sema, *_):
                if "answer" not in sema:
                    y = {k: {"en": "none", "tr": "none"} for k in sema}
                    return {**y, "ust_parca": {"en": "striped kimono", "tr": "çizgili kimono"}, "dis_parca": {"en": "red bra", "tr": "büstiyer"}, "sapka": {"en": "feather crown", "tr": "taç"}, "alt_parca": {"en": "blue jeans", "tr": "kot"}}
                s = sema["answer"]
                return {"answer": s["enum"][0] if "enum" in s else {"item": "jeans", "colour": "blue", "material": "none"} if s.get("type") == "object" and "jeans" in str(s) else {"item": "none"}}
        alanlar = [a for a in alan.alanlar("kiyafet", {"kim": "Kadın", "tarz": "Günlük", "mevsim": "Yaz"}) if a["id"] in ("ust_parca", "alt_parca", "sapka", "dis_parca")]
        s, c, yazilan = kutuphane_tek.doldur(Model(), "outfit", "x", "Note: x", alanlar, "çizgili kimono", {}, None, "A striped kimono with blue jeans and a red bra")
        self.assertNotIn("bra", str(c))
        self.assertEqual((s["ust_parca"], c["ust_parca"]["en"], s["sapka"]), ("Çizgili kimono", "striped kimono", "Yok"))      # taç notta yok, uydurulmuş
        self.assertIn("jeans", c["alt_parca"]["en"])

    def test_yeni_dil_modeli_varsa_o_kullanilir(self):
        d = srv.kutuphane_doldur
        with tempfile.TemporaryDirectory() as k:
            k = Path(k)
            (k / ("llama-server.exe" if sys.platform == "win32" else "llama-server")).write_bytes(b"x")
            (k / "eski.gguf").write_bytes(b"x")
            with mock.patch.object(d.llm_bridge, "ENGINE_LLM_DIR", k), mock.patch.object(d.llm_bridge, "_find_model_file", lambda _: k / "eski.gguf"), \
                    mock.patch.object(srv, "Z_IMAGE_LLM", k / "yeni.gguf"):
                self.assertIn(str(k / "eski.gguf"), d.Model._komut())
                (k / "yeni.gguf").write_bytes(b"x")
                self.assertIn(str(k / "yeni.gguf"), d.Model._komut())

    def test_yeni_turun_adi_notun_harfleriyle_yazilir(self):
        self.assertEqual(kutuphane_tur.nottaki_yazim("Denizalti icı", "denizaltının içi"), "denizaltı")
        self.assertEqual(kutuphane_tur.nottaki_yazim("Kuaför salonu", "kuafor dükkânı"), "kuaför salonu")

    def test_notun_sozcukleri_modele_verilir(self):
        self.assertEqual(sozcuk.notun_sozlugu("nesne", "Eski pirinç pusula"), {"pusula": "compass", "pirinç": "brass"})
        self.assertEqual(sozcuk.notun_sozlugu("nesne", "büyükannemin dikiş makinesi"), {"dikiş makinesi": "sewing machine"})
        self.assertEqual(sozcuk.notun_sozlugu("mekan", "Rize'de iskelede"), {"iskele": "pier"})

    def test_notta_olmayan_kusurlar_eklenmez(self):
        kusur = {"kirisiklik": "ince göz kenarı", "karin": "hafif göbekli", "goz_alti": "hafif mor", "giysi_durumu": "kullanılmış", "eller": "nasırlı", "yapi": "orta"}
        s = dict(kusur)
        srv.kutuphane_doldur.nota_gore(s, 30, "a beautiful 30-year-old Swiss woman")
        self.assertEqual(s, {"kirisiklik": "yok", "karin": "düz", "goz_alti": "temiz", "giysi_durumu": "yeni", "eller": "orta", "yapi": "orta"})
        s = dict(kusur)
        srv.kutuphane_doldur.nota_gore(s, 60, "a tired old fisherman in worn clothes")
        self.assertEqual(s, kusur)

    def test_spor_kiyafeti_ipek_ve_fular_olmaz_renkler_tutar(self):
        en = {"ust_parca": "black knitted tank top", "alt_parca": "dark grey silk trousers", "ayakkabi": "white canvas sneakers", "sapka": "red cotton headscarf"}
        s = {"ust_parca": "Siyah örgü atlet", "alt_parca": "Koyu gri ipek pantolon", "ayakkabi": "Beyaz bez spor ayakkabı", "sapka": "Kırmızı pamuklu başörtüsü", "kol": "kısa", "kumas": "ipek", "ana_renk": "kırmızı", "ikinci_renk": "beyaz", "desen": "çizgili"}
        srv.kutuphane_doldur.kiyafeti_uyumla(s, {a: {"tr": s[a], "en": e} for a, e in en.items()}, "women's sportswear")
        self.assertEqual(s, {"ust_parca": "Siyah atlet", "alt_parca": "Koyu gri tayt", "ayakkabi": "Beyaz bez spor ayakkabı", "sapka": "Yok", "kol": "yok", "kumas": "sentetik", "ana_renk": "siyah", "ikinci_renk": "gri", "desen": "yok"})

    def test_crop_nottan_okunur_cocukta_tisort_olur(self):
        self.assertIn("crop top", srv.kutuphane_doldur.sozcuk.nottan("ust_parca", "göbeği açık siyah crop")["item"])
        for kim, en in (("Kadın", "black short crop top with its hem at the ribs, a clear gap between the hem and the waistband"), ("Çocuk", "black T-shirt")):
            s, c = {"ust_parca": "Siyah crop"}, {"ust_parca": {"tr": "Siyah crop", "en": "black short crop top with its hem at the ribs, a clear gap between the hem and the waistband"}}
            srv.kutuphane_doldur.kiyafeti_uyumla(s, c, "black cropped top", kim)
            self.assertEqual(c["ust_parca"]["en"], en)

    def test_crop_notu_pantolonu_kisaltmaz_sort_uzun_olmaz(self):
        for parca, boy in (("Bej pantolon", "uzun"), ("Mavi kot şort", "diz üstü")):
            s = {"alt_parca": parca, "alt_boy": "bilek üstü"}
            srv.kutuphane_doldur.uyumla({}, s, "black crop top with a bare midriff")
            self.assertEqual(s["alt_boy"], boy)

    def test_uniformaya_mont_eklenmez_kislikta_kol_uzundur(self):
        s, c = {"ust_parca": "Beyaz üniforma ceketi", "dis_parca": "Pembe pamuklu mont", "kol": "dirsek"}, {"ust_parca": {"tr": "", "en": "white uniform jacket"}, "dis_parca": {"tr": "", "en": "pink padded jacket"}}
        srv.kutuphane_doldur.kiyafeti_uyumla(s, c, "nurse uniform")
        self.assertEqual((s["dis_parca"], s["kol"]), ("Yok", "dirsek"))
        s = {"ust_parca": "Kırmızı kazak", "dis_parca": "Mavi mont", "kol": "kısa"}
        srv.kutuphane_doldur.kiyafeti_uyumla(s, {}, "winter clothes for a child")
        self.assertEqual((s["dis_parca"], s["kol"]), ("Mavi mont", "uzun"))

    def test_nesnede_notun_kendisi_tarife_girer(self):
        s, c = {"model": "Seri üretim", "boyut": "insan boyu", "calisma": "hareketli", "durum": "yeni", "iz": "Sapında çentik"}, {}
        srv.kutuphane_doldur.nesneyi_uyumla({"tur": "Araç"}, s, c, "mavi çocuk bisikleti", "blue children's bicycle")
        self.assertEqual(s, {"model": "Mavi çocuk bisikleti", "calisma": "yok", "durum": "yeni", "iz": "Yok"})
        self.assertEqual(c["model"]["en"], "blue children's bicycle")
        self.assertIn("coffee pot", srv.kutuphane_doldur.sozcuk.sondaki_sozluk("eski bakır cezve"))
        self.assertEqual(srv.kutuphane_doldur.sozcuk.sondaki_sozluk("cezve dolabı"), "")

    def test_dogaya_kulube_eklenmez_karanlik_filmin_sahnesi_gecedir(self):
        s = {"mimari": "köy evi", "mobilya": "Ağ yığınları"}
        srv.kutuphane_doldur.turler.mekani_uyumla({"ortam": "Dış mekân", "tur": "Doğa", "yer": "Göl kıyısı"}, s, {}, "lake shore in the autumn forest")
        self.assertEqual((s["mimari"], s["mobilya"]), ("yok", "Yok"))
        s = {"duzen": "yaşanmış", "ikinci_renk": "kırmızı"}
        srv.kutuphane_doldur.turler.mekani_uyumla({"ortam": "Dış mekân", "tur": "Doğa", "yer": "Orman"}, s, {}, "autumn forest")
        self.assertEqual(s, {"ikinci_renk": "yok"})
        for ruh, gece in (("gergin", True), ("neşeli", False)):
            self.assertEqual("at night" in srv.kutuphane_foto.istem("stil", {"agac": {"tur": "Sinema"}, "alanlar": {"ruh": ruh}}, "ornek", False), gece)

    def test_yara_izi_istenmeden_eklenmez_tatli_nine_gulumser(self):
        s = {"yara_izi": "kaşında", "kirisiklik": "ince göz kenarı", "ifade": "sakin", "gulumseme": "hafif"}
        srv.kutuphane_doldur.nota_gore(s, 70, "a sweet 70-year-old grandmother")
        self.assertEqual(s, {"yara_izi": "yok", "kirisiklik": "belirgin", "ifade": "gülümser", "gulumseme": "geniş"})
        for not_en, renk in (("a sweet 70-year-old grandmother", "gri"), ("a 70-year-old woman with red hair", "kızıl")):
            s = {"sac_rengi": "kızıl"}
            srv.kutuphane_doldur.nota_gore(s, 70, not_en)
            self.assertEqual(s["sac_rengi"], renk)
        self.assertTrue(alan.tarif("karakter", {**KADIN, "yas_grubu": "Orta yaşlı"}, {"yas": 45}).startswith("a middle-aged 45-year-old woman"))

    def test_takim_elbise_elbise_degildir(self):
        self.assertEqual(sozcuk.nottan("ust_parca", "lacivert erkek takım elbise")["item"], "suit jacket with a white shirt and a tie")
        s, c = {"ust_parca": "Lacivert yün takım elbise", "alt_parca": "Yok", "dis_parca": "Blazer"}, {"ust_parca": {"en": "navy blue wool suit jacket with a white shirt and a tie"}}
        srv.kutuphane_doldur.kiyafeti_uyumla(s, c, "a navy suit for men")
        self.assertEqual((s["alt_parca"], s["dis_parca"], c["alt_parca"]["en"]), ("Lacivert yün kumaş pantolon", "Yok", "matching navy blue wool suit trousers"))
        self.assertEqual([kutuphane_tur.temiz_ad(x) for x in ("clock prop”,", "a mountain village location", "pier")], ["clock", "mountain village", "pier"])

    def test_notun_son_sozu_turu_verir(self):
        self.assertEqual(kutuphane_tur.sondaki_ad("mekan", {}, "Modern mutfak.")["yer"], "Mutfak")
        self.assertEqual([kutuphane_tur.sondaki_ad(*x) for x in (("nesne", {}, "kum saati"), ("mekan", {}, "uzun koridor"), ("mekan", {}, "mutfaktaki kedi"))], [{}, {}, {}])

    def test_nine_kopek_olmaz(self):
        for n, tur in (("70 yaşında tatlı nine", "İnsan"), ("genç bir itfaiyeci kadın", "İnsan"), ("adamın köpeği", ""), ("beyaz kedi", ""), ("12 yaşında yaşlı köpek", "")):
            self.assertEqual(sozcuk.insan_mi(n), bool(tur), n)

    def test_kopegin_patisi_kirmizi_olmaz(self):
        s, c = {"ikinci_renk": "Kırmızı patiler", "yukseklik_cm": 10}, {"ikinci_renk": {"tr": "Kırmızı patiler", "en": "red paws"}}
        srv.kutuphane_doldur.hayvani_uyumla({"tur": "Hayvan", "sinif": "Memeli", "hayvan": "Köpek"}, s, c, "a cute white dog")
        self.assertEqual(s, {"ikinci_renk": "Yok", "yukseklik_cm": 18})
        s = {"ana_renk": "siyah", "ikinci_renk": "Siyah çizgiler", "desen": "çizgili", "ortu": "deri"}
        srv.kutuphane_doldur.hayvani_uyumla({"tur": "Hayvan", "sinif": "Memeli", "hayvan": "At"}, s, {}, "a black horse")
        self.assertEqual((s["desen"], s["ortu"]), ("yok", "kürk"))

    def test_elbisenin_pantolonu_olmaz(self):
        s = {"ust_parca": "Kırmızı ipek elbise", "alt_parca": "Yok", "alt_kesim": "düz", "alt_boy": "uzun", "bel": "normal", "kol": "kısa", "topuk": "düz", "atki": "Fular", "canta": "El çantası"}
        c = {"ust_parca": {"tr": s["ust_parca"], "en": "red silk dress"}}
        srv.kutuphane_doldur.kiyafeti_uyumla(s, c, "a long red evening dress")
        self.assertEqual(s, {"ust_parca": "Yere kadar uzanan kırmızı ipek elbise", "alt_parca": "Yok", "kol": "yok", "topuk": "yüksek", "atki": "Yok", "canta": "Yok"})
        self.assertEqual(c["ust_parca"]["en"], "floor-length red silk dress, one piece")

    def test_portrede_bot_ve_yuruyus_yazilmaz(self):
        k = {"agac": {"tur": "İnsan", "yas_grubu": "Yaşlı", "cinsiyet": "Erkek"}, "alanlar": {"yas": 60, "ayakkabi": "Kahverengi bot", "yuruyus": "hızlı", "ust": "Mavi gömlek"},
             "ceviri": {"ayakkabi": {"tr": "Kahverengi bot", "en": "brown boots"}, "ust": {"tr": "Mavi gömlek", "en": "blue shirt"}}}
        onden, tamboy = (srv.kutuphane_foto.istem("karakter", k, a, False) for a in ("onden", "tamboy"))
        self.assertEqual(["brown boots" in onden, "brown boots" in tamboy, "walk" in onden + tamboy, "blue shirt" in onden], [False, True, False, True])

    def test_dukkan_ici_ve_sehir_sokagi(self):
        self.assertEqual(sozcuk.ipucu_yolu("eski kitapçı dükkanı")["yer"], "Kitapçı")
        self.assertEqual(sozcuk.ipucu_yolu("kitapçının önü"), {})
        s, c = {"mimari": "endüstriyel", "bitki": "Yosun", "su": "su birikintisi", "hava": "yağmurlu"}, {}
        kutuphane_tur.mekani_uyumla({"ortam": "Dış mekân", "tur": "Şehir", "yer": "Sokak"}, s, c, "rainy night city street")
        self.assertEqual(s, {"mimari": "modern", "bitki": "Yok", "su": "su birikintisi", "hava": "yağmurlu"})
        s = {"mimari": "derme çatma", "mobilya": "Dükkân rafları", "uzak": "Yeşil tepeler", "su": "su birikintisi", "hava": "açık"}
        kutuphane_tur.mekani_uyumla({"ortam": "Dış mekân", "tur": "Şehir", "yer": "Pazar yeri"}, s, c, "crowded market place")
        self.assertEqual(s, {"mimari": "sade", "mobilya": "Meyve sebze dolu tezgâhlar", "uzak": "Şehir binaları", "su": "yok", "hava": "açık"})

    def test_listede_olmayan_tur_eklenir_ve_sonra_taninir(self):
        class Sirali:                       # sırayla yanıt veren model
            def __init__(self, *yanitlar):
                self.yanitlar = list(yanitlar)

            def sor(self, *_):
                return self.yanitlar.pop(0)
        ceviri = {}
        agac = kutuphane_tur.bul(Sirali({"kind": "space station"}, {"choice": kutuphane_tur.YENI}, {"choice": "interior"}, {"choice": "other"}, {"tr": "uzay istasyonu"}),
                                 "mekan", "a space station orbiting Mars", {}, ceviri, "Mars yörüngesindeki üs", [])
        self.assertEqual((agac, ceviri), ({"ortam": "İç mekân", "tur": "Uzay istasyonu"}, {"agac.tur": {"tr": "Uzay istasyonu", "en": "space station"}}))
        eklenen = kutuphane_tur.eklenenler("mekan", [{"agac": agac, "ceviri": ceviri}, {"agac": {"ortam": "Dış mekân", "tur": "Kıyı", "yer": "İskele"}}])
        self.assertEqual([(e["ad"], e["en"]) for e in eklenen], [("Uzay istasyonu", "space station")])
        self.assertEqual(kutuphane_tur.bul(Sirali(), "mekan", "x", {}, {}, "eski uzay istasyonunda bir koridor", eklenen), agac)      # modele sorulmaz
        self.assertEqual(kutuphane_tur.bul(Sirali({"kind": "jetty"}, {"choice": "pier"}, {"answer": "yes"}), "mekan", "a jetty", {}, {}, "rıhtım", eklenen)["yer"], "İskele")
        y = Sirali({"kind": "submarine"}, {"choice": "metro station"}, {"answer": "no"}, {"choice": "interior"}, {"choice": "other"}, {"tr": "denizaltı"})
        self.assertEqual(kutuphane_tur.bul(y, "mekan", "inside a submarine", {}, {}, "denizaltının içi", [])["tur"], "Denizaltı")

    def test_mekan_acilari_ayni_kareyi_istemez(self):
        k = {"agac": {"ortam": "Dış mekân", "tur": "Spor alanı", "yer": "Stadyum tribünü"}, "alanlar": {"kadraj": "Tribünden saha", "one_cikan": "Futbolcular", "saat": "ikindi"},
             "ceviri": {"kadraj": {"tr": "Tribünden saha", "en": "view from the stands"}, "one_cikan": {"tr": "Futbolcular", "en": "football players"}}}
        m = {a: srv.kutuphane_foto.istem("mekan", k, a, False) for a in ("genel", "karsi", "ayrinti", "gece")}
        self.assertEqual([a for a in m if "from the stands" in m[a]], ["genel", "gece"])
        self.assertTrue(m["ayrinti"].startswith("close-up of football players"))
        self.assertNotIn("afternoon", m["gece"])

    def test_ad_nottan_gelir(self):
        self.assertEqual(srv.kutuphane_doldur.ad_sec("kiyafet", False, "iskelede giyilen yağmurluk, lastik çizme"), "İskelede giyilen yağmurluk, lastik çizme")
        self.assertEqual(srv.kutuphane_doldur.ad_sec("karakter", True, "genç adam"), "")


class TestGiyim(KutuphaneTesti):
    """Karakterin giysisi: sade temel kıyafet, Kıyafet sayfasındaki kayıt ya da eski sürümde yazılmış giysiler."""

    def not_ile(self, anlat, agac=KADIN, **ek):
        kod, d = self.post("save", koleksiyon="karakter", agac=agac, alanlar={"ad": "Lena", "yas": 30}, el=[], ceviri={}, anlat=anlat, **ek)
        self.assertEqual(kod, 200, d)
        return d["kayit"]

    def test_sade_kiyafet_her_yasta_ayni_ve_tam(self):
        for agac in (KADIN, COCUK, {**KADIN, "yas_grubu": "Yaşlı"}):
            k = self.kaydet(agac=agac)
            self.assertEqual((k["giyim"], k["tarif"].endswith(SADE)), ("sade", True))
            onden, tamboy = (srv.kutuphane_foto.istem("karakter", srv.kutuphane.bul("karakter", k["id"]), a, False) for a in ("onden", "tamboy"))
            self.assertEqual(["grey T-shirt" in onden, "sneakers" in onden, "sneakers" in tamboy, "fully clothed" in onden], [True, False, True, True])
        self.assertNotIn("T-shirt", self.kaydet(agac=KOPEK)["tarif"])
        self.assertNotIn("firefighter", srv.kutuphane.tarif("karakter", {"agac": KADIN, "alanlar": {"meslek": "İtfaiyeci"}, "ceviri": {"meslek": {"tr": "İtfaiyeci", "en": "firefighter"}}}, "foto"))

    def test_doldurma_giysi_sormaz_eski_giysiyi_silmez(self):
        eski = {"ust": "Mavi gömlek", "taki": "İnce kolye"}
        self.post("fill", koleksiyon="karakter", anlat="genç kadın", agac=KADIN, alanlar={"ad": "Lena", **eski}, el=["agac"], ceviri={"ust": {"tr": "Mavi gömlek", "en": "blue shirt"}})
        s = self.bekle()["sonuc"]
        self.assertEqual({a: d for a, d in s["alanlar"].items() if a in kutuphane_giyim.giyim_alanlari()}, eski)
        self.assertEqual(s["ceviri"]["ust"]["en"], "blue shirt")

    def test_eski_karakterin_yazili_giysisi_calisir_ve_kalir(self):
        k = self.kaydet(yas=30, ust="Mavi gömlek")
        self.assertEqual((k["giyim"], k["yazili_giysi"], k["tarif"]), ("yazili", True, "a 30-year-old woman, wearing Mavi gömlek"))
        govde = {"koleksiyon": "karakter", "id": k["id"], "agac": KADIN, "alanlar": k["alanlar"]}
        k = self.post("save", **govde, giyim="sade")[1]["kayit"]
        self.assertEqual((k["giyim"], k["alanlar"]["ust"], k["tarif"]), ("sade", "Mavi gömlek", f"a 30-year-old woman, {SADE}"))
        self.assertIn("Mavi gömlek", self.post("save", **govde, giyim="yazili")[1]["kayit"]["tarif"])

    def test_nottaki_giysi_yalniz_dugmeyle_ve_bir_kez_eklenir(self):
        k = self.not_ile("kırmızı montlu kadın")
        self.assertEqual(k["not_giysisi"], {"ad": "Kırmızı mont", "kayitli": False, "giyili": False})
        self.assertEqual(self.s.get("/api/library/records?koleksiyon=kiyafet")[1]["kayitlar"], [])           # kendiliğinden kayıt açılmaz
        kod, d = self.post("outfit_from_note", id=k["id"])
        self.assertEqual((kod, d["kiyafet"]["ad"], d["kiyafet"]["agac"]["kim"], d["kayit"]["giyili"]), (200, "Kırmızı mont", "Kadın", d["kiyafet"]["id"]))
        for parca in ("red padded jacket", "grey T-shirt", "trousers", "sneakers"):
            self.assertIn(parca, d["kayit"]["tarif"])
        self.assertEqual(d["kiyafet"]["cevrilmemis"], 0)
        self.post("save", koleksiyon="karakter", id=k["id"], agac=KADIN, alanlar={"ad": "Lena", "yas": 30}, anlat="kırmızı montlu kadın", giyili="", giyim="sade")
        d = self.post("outfit_from_note", id=k["id"])[1]
        self.assertEqual((d["kayit"]["not_giysisi"]["giyili"], len(self.s.get("/api/library/records?koleksiyon=kiyafet")[1]["kayitlar"])), (True, 1))
        self.assertEqual(self.post("outfit_from_note", id=self.not_ile("tatlı kadın")["id"])[0], 400)

    def test_notta_giysi_bulma(self):
        def ad(n, agac=KADIN):
            return kutuphane_giyim.not_giysisi({"anlat": n, "agac": agac})
        self.assertEqual([ad(n) for n in ("mavi gözlü montlu adam", "kırmızı saçlı mavi montlu kız", "çizmeleri siyah, sarı yağmurluklu balıkçı", "sarı şapka takan kadın")],
                         ["Mont", "Mavi mont", "Sarı yağmurluk, siyah çizme", "Sarı şapka"])
        self.assertEqual({ad(n) for n in ("kemerli burunlu adam", "dağ eteğinde yaşayan çoban", "botta oturan balıkçı", "genç atlet kadın", "70 yaşında tatlı nine")}, {""})
        self.assertEqual(ad("kırmızı tasmalı, sarı montlu köpek", KOPEK), "")
        g = kutuphane_giyim.nottan_kiyafet({"anlat": "beyaz elbiseli kız", "agac": COCUK})
        self.assertEqual((g["agac"]["kim"], g["alanlar"]["alt_parca"], g["alanlar"]["ayakkabi"]), ("Çocuk", "Yok", "Sade beyaz spor ayakkabı"))

    def test_dizi_secilen_giysiyi_tasir(self):
        sid = self.s.post("/api/series/create", {"title": "Deneme"})[1]["series"]["series_id"]

        def kadro(k):
            kod, d = self.post("to_series", koleksiyon="karakter", id=k["id"], series_id=sid)
            self.assertEqual(kod, 200, d)
            return next(c["identity_en"] for c in d["series"]["cast"] if c["id"] == d["asset_id"])
        k = self.not_ile("kırmızı montlu kadın")
        self.assertIn(SADE, kadro(k))
        self.post("outfit_from_note", id=k["id"])
        metin = kadro(k)
        self.assertIn("red padded jacket", metin)
        self.assertNotIn(SADE, metin)
        self.s.post("/api/characters", {"name": "Kaptan", "prompt_snippet": "a sea captain"})        # elle yazılmış tarif
        eski = next(x for x in self.s.get("/api/library/records?koleksiyon=karakter")[1]["kayitlar"] if x["ad"] == "Kaptan")
        self.assertEqual(kadro(eski), "a sea captain")
        self.post("save", koleksiyon="karakter", id=eski["id"], agac={}, alanlar={"ad": "Kaptan"}, tarif_el="a sea captain", giyili=self.kayit("karakter", k["id"])["giyili"])
        self.assertTrue(kadro(eski).startswith("a sea captain, wearing") and "red padded jacket" in kadro(eski))

    def test_giydirilmis_fotograf_oteki_acilara_ornek_olur(self):
        k = self.not_ile("kırmızı montlu kadın")
        self.post("photos", koleksiyon="karakter", id=k["id"], yol="koru", acilar=["onden"])
        self.bekle()
        kiyafet = self.post("outfit_from_note", id=k["id"])[1]["kiyafet"]
        self.post("dress", karakter_id=k["id"], kiyafet_id=kiyafet["id"])
        self.bekle()
        self.post("photos", koleksiyon="karakter", id=k["id"], yol="koru", acilar=["tamboy"])
        self.assertEqual(self.bekle()["durum"], "bitti")
        self.assertEqual(self.cizimler[-1]["refler"], [self.cizimler[-2]["dosya"]])
        self.assertIn("red padded jacket", self.cizimler[-1]["istem"])


class TestFotograf(KutuphaneTesti):
    def test_ayni_kalsin_yolu_ilk_fotografa_bakar(self):
        k = self.kaydet(yas=30)
        self.post("photos", koleksiyon="karakter", id=k["id"], yol="koru", acilar=[])
        self.assertEqual(self.bekle()["durum"], "bitti")
        self.assertEqual([c["motor"] for c in self.cizimler], ["z_image_turbo"] + ["qwen_edit_2511"] * 4)
        self.assertTrue(all(c["refler"] == [self.cizimler[0]["dosya"]] for c in self.cizimler[1:]))
        self.assertTrue(all("fully clothed" in c["istem"] for c in self.cizimler))
        y = self.kayit("karakter", k["id"])
        self.assertEqual((len(y["fotolar"]), y["cekim"]["bekleyen"]), (5, []))
        self.assertEqual(self.s.get("/api/characters")[1]["characters"][0]["face_img"], y["fotolar"]["onden"]["yol"])

    def test_durdurunca_bitenler_kalir_sonra_devam_eder(self):
        k = self.kaydet(yas=30)
        self.cizerken = lambda n: n == 3 and self.post("job/cancel")
        self.post("photos", koleksiyon="karakter", id=k["id"], yol="koru", acilar=[])
        self.assertEqual(self.bekle()["durum"], "durduruldu")
        y = self.kayit("karakter", k["id"])
        self.assertEqual((list(y["fotolar"]), y["cekim"]["bekleyen"]), (["onden", "capraz"], ["yandan", "arkadan", "tamboy"]))
        self.cizerken = None
        self.post("photos", koleksiyon="karakter", id=k["id"], yol="hizli", acilar=y["cekim"]["bekleyen"])
        self.bekle()
        self.assertEqual({c["motor"] for c in self.cizimler[3:]}, {"qwen_edit_2511"})        # ilk fotoğraf duruyor: yüz aynı kalmalı
        self.assertEqual(len(self.kayit("karakter", k["id"])["fotolar"]), 5)

    def test_is_surerken_ikincisi_baslamaz_ve_elle_degisen_alan_kaybolmaz(self):
        k = self.kaydet(yas=30)
        dur = threading.Event()
        self.cizerken = lambda n: dur.wait(10)
        self.post("photos", koleksiyon="karakter", id=k["id"], yol="koru", acilar=["onden"])
        kod, d = self.post("fill", koleksiyon="stil", anlat="a")
        self.assertEqual((kod, "Karakter sayfasındaki" in d["error"]), (409, True))
        self.post("save", koleksiyon="karakter", id=k["id"], agac=KADIN, alanlar={"ad": "Yeni ad", "yas": 31})
        dur.set()
        self.bekle()
        y = self.kayit("karakter", k["id"])
        self.assertEqual((y["ad"], list(y["fotolar"])), ("Yeni ad", ["onden"]))

    def test_mekan_ve_giydirme(self):
        m = self.kaydet("mekan", {"ortam": "Dış mekân", "tur": "Kıyı", "yer": "İskele"}, saat="öğle", zemin="Tahta")
        self.post("photos", koleksiyon="mekan", id=m["id"], yol="hizli", acilar=[])
        self.bekle()
        gece = self.cizimler[-1]["istem"]
        self.assertIn("at night", gece)
        self.assertNotIn("midday", gece)
        self.assertEqual({c["boyut"] for c in self.cizimler}, {(1344, 768)})
        kiyafet = self.kaydet("kiyafet", {"kim": "Kadın", "tarz": "Günlük", "mevsim": "Kış"}, kumas="yün")
        k = self.kaydet(yas=30, giysi_durumu="kirli")
        self.assertEqual(self.post("dress", karakter_id=k["id"], kiyafet_id=kiyafet["id"])[0], 400)       # fotoğrafı yok
        self.post("photos", koleksiyon="karakter", id=k["id"], yol="koru", acilar=["onden"])
        self.bekle()
        self.assertEqual(self.post("dress", karakter_id=k["id"], kiyafet_id=kiyafet["id"])[0], 200)
        self.assertEqual(self.bekle()["durum"], "bitti")
        self.assertIn("Change only the clothes of the woman in image 1: a winter casual outfit, wool", self.cizimler[-1]["istem"])
        y = self.kayit("karakter", k["id"])
        self.assertEqual((y["giyili"], len(y["giydirmeler"])), (kiyafet["id"], 1))
        self.assertIn("wearing a winter casual outfit for a woman, wool", y["tarif"])
        self.assertNotIn("dirty", y["tarif"])
        self.assertIn("onden", y["fotolar"])

    def test_giydirmede_manken_giysi_sayilmaz(self):
        k = self.kaydet(yas=30)
        self.post("photos", koleksiyon="karakter", id=k["id"], yol="koru", acilar=["onden"])
        self.bekle()
        kiyafet = self.kaydet("kiyafet", {"kim": "Kadın", "tarz": "Günlük", "mevsim": "Yaz"}, kumas="pamuk", ana_renk="kırmızı")
        self.post("photos", koleksiyon="kiyafet", id=kiyafet["id"], yol="hizli", acilar=["kumas"])
        self.bekle()
        self.assertNotRegex(self.cizimler[-1]["istem"], "mannequin|outfit")     # yakın çekime manken yapışıyordu
        giydir = lambda: (self.post("dress", karakter_id=k["id"], kiyafet_id=kiyafet["id"]), self.bekle(), self.cizimler[-1])[-1]
        c = giydir()
        self.assertEqual((len(c["refler"]), "Image 2" in c["istem"]), (1, False))       # kumaş yakın çekimi örnek olmaz
        self.post("photos", koleksiyon="kiyafet", id=kiyafet["id"], yol="hizli", acilar=["onden"])
        self.bekle()
        with mock.patch.object(srv.kutuphane_foto, "_ffmpeg", side_effect=lambda *a: Path(a[-1]).write_bytes(b"x")):
            c = giydir()
        self.assertEqual(len(c["refler"]), 2)
        self.assertIn("natural skin of the woman in image 1", c["istem"])

    def test_giydirilmemis_kiyafette_eski_giysi_korunmaz(self):
        foto, kiyafet = srv.kutuphane_foto, self.kaydet("kiyafet", {"kim": "Kadın", "tarz": "Günlük", "mevsim": "Kış"}, kumas="yün")
        k = {**self.kaydet(yas=30), "giyili": kiyafet["id"]}
        self.assertIn("skin and clothes exactly", foto.istem("karakter", k, "yandan", True))
        self.assertIn("hair and skin exactly", foto.istem("karakter", k, "yandan", True, False))

    def test_figurler_bas_hizasindan_ayrilir(self):
        en, boy, foto = 512, 256, srv.kutuphane_foto

        def kare(baslar, omuz):
            g = bytearray([200]) * (en * boy)
            for y in range(24, boy):
                for a, b in (baslar if y < boy * 0.45 else omuz):
                    g[y * en + a:y * en + b] = bytes([60]) * (b - a)
            return bytes(g)
        # Omuzlar birbirine değiyor, üçüncü figür boydan (başı küçük)
        f = foto.figurleri_bul(kare([(20, 90), (120, 200), (330, 360)], [(0, 250), (320, 370)]), en, boy)
        self.assertEqual([x[:2] for x in f], [(20, 90), (120, 200), (330, 360)])
        self.assertEqual(foto.acilari_adlandir(f), ["onden", "yandan", "tamboy"])
        self.assertEqual(foto.acilari_adlandir([(0, 1, 60)] * 3 + [(0, 1, 28)] * 2), ["onden", "capraz", "yandan", "tamboy", None])
        self.assertEqual(foto.kesim_yerleri(kare([(20, 90), (120, 200)], [(20, 90), (110, 220)]), en, boy, f[:2]), [(5, 100), (100, 235)])
        self.assertEqual(foto.acilari_adlandir([(0, 1, 60)] * 4, "hayvan"), ["onden", "capraz", "arkadan", "tamboy"])
        self.assertEqual(foto.acilari_adlandir([(0, 1, 60)] * 5), ["onden", "capraz", "yandan", "arkadan", "tamboy"])


if __name__ == "__main__":
    unittest.main()
