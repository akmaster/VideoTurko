"""Süre tahmini: günlüklerden sayı çıkarma, artımlı arşiv, dayanıklı model, bağlam değişimi, rotalar.
Bütün günlükler sentetiktir; motorun ve uret.ps1'in gerçek satır biçimlerini kullanır."""
import json
import math
import os
from pathlib import Path
import random
import shutil
import sys
import tempfile
import time
import types
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from studio.sunucu import sure_kayitlari as sk  # noqa: E402
from studio.sunucu import sure_tahmini as st  # noqa: E402
from studio.sunucu.sure_modeli import Ayar, SureModeli, yanit  # noqa: E402

KARELER = [56, 73, 90, 107, 124, 141, 158, 175, 192, 209, 226, 243]
GIZLI = "gizli istem metni"
# Bir RTX 3070 Ti'nin ortalamalari: 192 karede 84 uretim, 209 ve 56 karede ucer uretim
METIN, ORNEKLEME, MOTOR, DUVAR = 76.6, 159.2, 275.6, 294.9
DUVAR_209, DUVAR_56 = 325.0, 163.0


def ham_gunluk(metin=METIN, ornekleme=ORNEKLEME, motor=MOTOR, ilk=False):
    s = ["[I] loading diffusion model from 'x' --- diffusion_engine.cpp:697"]
    if ilk:
        s.append("[I] preprocess init[0]: 640x384 crop=(0,0,640,384) resize=640x384 --- image_preprocess.cpp:304")
    s.append("[D] qwen3vl executing segment 1/1: graph --- execution_engine.cpp:694")
    if metin:
        s.append(f"[I] get_learned_condition completed, taking {metin:.2f}s --- video.cpp:1263")
    if ornekleme:
        for i in range(1, 7):
            s.append(f"[D] minimax_h3 executing segment 26/51: minimax_h3.blocks.25 --- execution_engine.cpp:694")
            s.append(f"  |{'=' * i}>{' ' * (6 - i)}| {i}/6 - {ornekleme / 6:.2f}s/it - ETA 00:00")
        s.append(f"[I] sampling completed, taking {ornekleme:.2f}s --- video.cpp:1400")
    if motor:
        s.append(f"[I] generate_video completed in {motor:.2f}s --- video.cpp:1500")
    return "\n".join(s) + "\n"


def uret_gunluk(kare=192, w=640, h=384, asama=1, sn="295", son="tamam", stock=True, vram=8192, ek=()):
    s = []
    if stock:
        s.append("bilgi: stable-diffusion.cpp stock motoru (stock_cuda12); kart sinifi ampere (durum: topluluk); motor klasoru X. Tek surec")
    s += list(ek)
    s.append(f"uret: {kare} kare, {w}x{h}, {asama} asama, cikti X")
    if son in ("tamam", "red"):
        s.append(f"VRAM tepe (nvidia-smi, tum kart, 5 sn ornek): tepe 7507 / toplam {vram} MiB, bos 685 MiB, baslangic kullanimi 822 MiB")
    if son == "tamam":
        s += ["KAPI GECTI", f"TAMAM {sn} sn: X"]
    elif son == "red":
        s.append("KAPI RED: [VT-E-KAPI-RED] klip kabul edilmez, karar kullanicinindir")
    elif son == "dur":
        s.append("DURDU (DUR dosyasi) asama_a1")
    elif son == "vram":
        s.append("[VT-E-VRAM] VRAM yetmedi olabilir (kesin degil): logda bellek ayirma/agirlik hazirlama hatasi var.")
    return "\r\n".join(s) + "\r\n"


class Kok:
    """Gecici studyo koku ve sentetik is klasorleri."""

    def __init__(self):
        self._t = tempfile.TemporaryDirectory(prefix="vt_sure_")
        self.kok = Path(self._t.name)
        self.runs = self.kok / "runs"
        for ad in ("studio_jobs", "mcp_jobs", "film_jobs"):
            (self.runs / ad).mkdir(parents=True)
        self.sayac = 0
        self.an = time.time() - 500 * 86400     # kayitlar bu andan baslayip 400 sn arayla dizilir

    def kapat(self):
        self._t.cleanup()

    def _yaz(self, d: Path, log, ham, a2=None, kodlama="utf-8", zaman=None):
        self.sayac += 1
        zaman = zaman or self.an + self.sayac * 400
        if log is not None:
            (d / "log.txt").write_bytes(log.encode(kodlama))
        if ham is not None:
            (d / "ham_out_video_a1.txt").write_text(ham, encoding="utf-8")
        if a2 is not None:
            (d / "ham_out_video_a2.txt").write_text(a2, encoding="utf-8")
        (d / "istem.txt").write_text(GIZLI, encoding="utf-8")
        (d / "video.avi").write_bytes(b"x")
        for f in d.iterdir():
            os.utime(f, (zaman, zaman))
        return d

    def is_(self, log=None, ham=None, kod="0", kodlama="utf-8", kok="studio_jobs", zaman=None, **meta):
        d = self.runs / kok / f"20260101-{self.sayac:06d}-abc{self.sayac % 4096:03x}"
        d.mkdir(parents=True)
        self._yaz(d, log, ham, kodlama=kodlama, zaman=zaman)
        meta = {"id": d.name, "frames": 192, "width": 640, "height": 384, "started": "2026-01-01T00:00:00", "prompt": GIZLI, **meta}
        (d / "job.json").write_text(json.dumps(meta), encoding="utf-8")
        if kod is not None:
            (d / "exit.txt").write_text(kod + "\r\n", encoding="ascii")
        return d

    def sahne(self, film="film_1", no=1, log=None, ham=None, a2=None, kunye=None, alt="", zaman=None):
        d = self.runs / "film_jobs" / film / f"sahne_{no}"
        d = d / alt if alt else d
        d.mkdir(parents=True, exist_ok=True)
        self._yaz(d, log, ham, a2, zaman=zaman)
        if kunye is not None:
            (d / "cekim.json").write_text(json.dumps({"istem": GIZLI, "kare": 192, "onbellekten": None, **kunye}), encoding="utf-8")
        return d

    def uretim(self, kare=192, duvar=DUVAR, metin=METIN, ornekleme=ORNEKLEME, motor=MOTOR, w=640, h=384, ilk=False, **ek):
        return self.is_(uret_gunluk(kare, w, h, sn=f"{duvar:.0f}", ek=ek.pop("satirlar", ())),
                        ham_gunluk(metin, ornekleme, motor, ilk), frames=kare, width=w, height=h, **ek)

    def arsiv(self) -> sk.Arsiv:
        return sk.Arsiv(self.runs, self.runs / "studio_jobs", self.runs / "mcp_jobs", self.runs / "film_jobs")

    def kayitlar(self) -> list[dict]:
        a = self.arsiv()
        a.tara()
        return a.kayitlar(5, 5)


def cikar(klasor, tur="is"):
    return sk.kayit_cikar(str(klasor), tur, {e.name: e.stat() for e in os.scandir(klasor) if e.is_file()})


class KayitCikarma(unittest.TestCase):
    def setUp(self):
        self.k = Kok()
        self.addCleanup(self.k.kapat)

    def test_utf8_ve_utf16_ayni_sonucu_verir(self):
        beklenen = None
        for kodlama in ("utf-8", "utf-8-sig", "utf-16", "utf-16-le"):
            with self.subTest(kodlama):
                r = cikar(self.k.is_(uret_gunluk(), ham_gunluk(ilk=True), kodlama=kodlama))
                r.pop("zaman"), r.pop("yer", None)
                self.assertEqual((r["kare"], r["w"], r["h"], r["asama"]), (192, 640, 384, 1))
                self.assertEqual((r["metin"], r["ornekleme"], r["motor_sn"], r["duvar"]), (METIN, ORNEKLEME, MOTOR, 295.0))
                self.assertEqual((r["motor"], r["kart"], r["vram"], r["ilk"]), ("stock_cuda12", "ampere", 8192, True))
                beklenen = beklenen or r
                self.assertEqual(r, beklenen)

    def test_binlik_ayirac(self):
        for yazi in ("3.420", "3,420", "3\u00a0420", "3\u202f420", "3420"):
            with self.subTest(yazi):
                r = cikar(self.k.is_(uret_gunluk(209, asama=2, sn=yazi, stock=False, vram=4096), ham_gunluk(70, 2500, None)))
                self.assertEqual(r["duvar"], 3420.0)

    def test_bitmeyen_ve_hatali_isler_disarida(self):
        for ad, d in {
            "suren": self.k.is_(uret_gunluk(son=""), ham_gunluk(motor=None), kod=None),
            "yarim gunluk": self.k.is_(uret_gunluk(son=""), ham_gunluk(ornekleme=None, motor=None), kod="1"),
            "iptal": self.k.is_(uret_gunluk(son="dur"), ham_gunluk(motor=None), kod="2"),
            "iptal bayragi": self.k.is_(uret_gunluk(), ham_gunluk(), cancelled=True),
            "bellek hatasi": self.k.is_(uret_gunluk(son="vram"), ham_gunluk(motor=None), kod="1"),
            "gunluk yok": self.k.is_(None, None),
        }.items():
            with self.subTest(ad):
                self.assertIsNone(cikar(d))
        for ad, d in {
            "suren sahne": self.k.sahne(no=1, log=uret_gunluk(son=""), ham=ham_gunluk(motor=None)),
            "durdurulan sahne": self.k.sahne(no=2, log=uret_gunluk(son="dur"), ham=ham_gunluk(motor=None)),
            "onbellekten": self.k.sahne(no=3, log=uret_gunluk(), ham=ham_gunluk(), kunye={"onbellekten": {"film_id": "film_0"}}),
        }.items():
            with self.subTest(ad):
                self.assertIsNone(cikar(d, "sahne"))

    def test_kapidan_kalan_uretim_sayilir(self):
        r = cikar(self.k.is_(uret_gunluk(son="red"), ham_gunluk(), kod="5"))
        self.assertEqual(r["motor_sn"], MOTOR)
        self.assertNotIn("duvar", r)
        r = cikar(self.k.sahne(log=uret_gunluk(son="red"), ham=ham_gunluk(), kunye={"sure_sn": 299.4}), "sahne")
        self.assertEqual(r["duvar"], 299.4)

    def test_ikinci_deneme_duvar_suresini_bozmaz(self):
        r = cikar(self.k.is_(uret_gunluk(son="vram") + uret_gunluk(sn="640"), ham_gunluk()))
        self.assertNotIn("duvar", r)
        self.assertEqual(r["motor_sn"], MOTOR)

    def test_hiz_ayari_satiri(self):
        for satir, beklenen in {
            "bilgi: hiz ayari: aday=te_gpu (olcum 2026-12-20)": "te_gpu",
            "bilgi: hiz ayari uygulandi (metin kodlayici kartta)": "?",
            "bilgi: olculmus hiz ayari: aday=te_gpu": "te_gpu",
            "bilgi: hiz ayari yok sayildi: kart farkli": None,
            "uyari: hiz ayari uygulanamadi: aday=te_gpu, kart farkli": None,
            "bilgi: hiz ayari devre disi: motor yenilendi": None,
            "bilgi: hiz ayari okunamadi, varsayilan ayar kullaniliyor": None,
        }.items():
            with self.subTest(satir):
                self.assertEqual(cikar(self.k.is_(uret_gunluk(ek=[satir]), ham_gunluk())).get("hiz"), beklenen)
                # kunyedeki ad ayar dosyasindan gelir; gunluk uygulanmadigini soyluyorsa gunluk gecerli
                d = self.k.sahne(no=self.k.sayac, log=uret_gunluk(ek=[satir]), ham=ham_gunluk(), kunye={"hiz_ayari": {"aday": "te_gpu"}})
                self.assertEqual(cikar(d, "sahne").get("hiz"), beklenen)

    def test_hizli_ayardan_varsayilana_donus(self):
        """Bellek yetmeyince ayni iste varsayilan ayara donulur: evre sureleri varsayilanin, toplam iki kosunun."""
        hizli = "bilgi: hiz ayari: aday=te_gpu"
        for ad, metin in {
            "motor hatasi": uret_gunluk(son="vram", ek=[hizli]) + uret_gunluk(sn="420"),
            "tek uret satiri": uret_gunluk(sn="420", ek=[hizli, "uyari: hiz ayariyla bellek yetmedi, varsayilan ayarla yeniden deneniyor"]),
        }.items():
            with self.subTest(ad):
                r = cikar(self.k.is_(metin, ham_gunluk()))
                self.assertNotIn("hiz", r)
                self.assertNotIn("duvar", r)
                self.assertEqual(r["metin"], METIN)

    def test_hiz_olcumu_kosulari(self):
        def kosu(ad, metin, ek=(), son="tamam"):
            d = self.k.runs / "hiz_olcumu" / "20260101-120000" / ad
            d.mkdir(parents=True)
            self.k._yaz(d, uret_gunluk(56, sn="100", son=son, ek=ek), ham_gunluk(metin, 52, metin + 70))
        kosu("1_varsayilan", 76)
        kosu("2_te_gpu", 21, ["bilgi: hiz ayari: aday=te_gpu"])
        kosu("3_belirsiz", 40)                          # hangi ayarla cekildigi yazmiyor
        kosu("4_yarim", 30, ["bilgi: hiz ayari: aday=x"], son="")
        r = self.k.kayitlar()
        self.assertEqual({(k.get("hiz"), k["metin"], k["olcum"]) for k in r}, {(None, 76, True), ("te_gpu", 21, True)})

    def test_uyku_ve_sacma_sureler(self):
        r = cikar(self.k.is_(uret_gunluk(sn="29.000"), ham_gunluk()))
        self.assertNotIn("duvar", r)            # bilgisayar uyumus: evreler dogru, duvar suresi degil
        self.assertIsNone(cikar(self.k.is_(uret_gunluk(sn="3"), ham_gunluk(0.5, 1.0, 2.0))))
        self.assertIsNone(cikar(self.k.is_(uret_gunluk(kare=200), ham_gunluk())))

    def test_iki_asama_ve_mcp(self):
        d = self.k.sahne(log=uret_gunluk(209, asama=2, sn="3420", stock=False, vram=4096), ham=ham_gunluk(70, 2500, None), a2=ham_gunluk(None, None, 700))
        r = cikar(d, "sahne")
        self.assertEqual((r["asama"], r["metin"], r["ornekleme"], r["duvar"], r["motor"]), (2, 70, 2500, 3420.0, "release"))
        d = self.k.is_(uret_gunluk(141), ham_gunluk(), kok="mcp_jobs", frames=141, init_image="x.png")
        r = cikar(d)
        self.assertEqual((r["kare"], r["ilk"]), (141, True))

    def test_elle_baslatilan_uretim(self):
        d = self.k.runs / "20260101-000000_107kare"
        d.mkdir()
        self.k._yaz(d, None, ham_gunluk())
        self.assertEqual((cikar(d, "elle")["kare"], cikar(d, "elle")["motor_sn"]), (107, MOTOR))
        (d / "ham_out_video_a1.txt").write_text(ham_gunluk(motor=None), encoding="utf-8")
        self.assertIsNone(cikar(d, "elle"))     # yarida kalmis

    def test_fotograf(self):
        log = ("[INFO ] stable-diffusion.cpp:1 - get_learned_condition completed, taking 2100 ms\n"
               "  |====>| 8/8 - 1.90s/it\n[INFO ] x:1 - sampling completed, taking 15.20s\n"
               "  |====>| 8/8 - 1.90s/it\n[INFO ] x:1 - sampling completed, taking 15.40s\n"
               "[INFO ] x:1 - generate_image completed in 40.10s\n")
        d = self.k.is_(log, None, mode="photo", is_photo=True, photo_model="z_image_turbo", batch_count=2, width=1344, height=768,
                       frames=1, kodlama="utf-16")
        r = cikar(d)
        self.assertEqual((r["mod"], r["foto"], r["metin"], r["ornekleme"], r["motor_sn"], r["adet"], r["adim"]),
                         ("photo", "z_image_turbo", 2.1, 30.6, 40.1, 2, 8))


class ArsivTaramasi(unittest.TestCase):
    def setUp(self):
        self.k = Kok()
        self.addCleanup(self.k.kapat)

    def test_degismeyen_klasor_yeniden_okunmaz(self):
        for _ in range(6):
            self.k.uretim()
        a = self.k.arsiv()
        a.tara()
        self.assertEqual((a.okunan, len(a.kayitlar(5, 5))), (6, 6))
        surum = a.surum
        a.tara()
        self.assertEqual((a.okunan, a.surum), (0, surum))
        self.k.uretim(209)
        a.tara()
        self.assertEqual((a.okunan, len(a.kayitlar(5, 5)), a.surum > surum), (1, 7, True))
        b = self.k.arsiv()                       # sunucu yeniden basladi: onbellekten
        b.tara()
        self.assertEqual((b.okunan, b.kayitlar(5, 5)), (0, a.kayitlar(5, 5)))
        self.assertEqual([p.name for p in self.k.runs.glob("*.tmp")], [])

    def test_onbellek_yalniz_sayi_icerir(self):
        self.k.uretim()
        self.k.sahne("film_1", log=uret_gunluk(), ham=ham_gunluk(), kunye={"sure_sn": 300})
        d = self.k.runs / "Cok gizli film adi"
        d.mkdir()
        self.k._yaz(d, uret_gunluk(), ham_gunluk())
        self.assertEqual(len(self.k.kayitlar()), 3)
        ham = (self.k.runs / sk.DOSYA_ADI).read_text(encoding="utf-8")
        for yasak in (GIZLI, "gizli", "film", "sahne", str(self.k.kok)):
            self.assertNotIn(yasak, ham)

    def test_tasinan_ve_kopyalanan_cekim_bir_kez_sayilir(self):
        d = self.k.sahne("film_1", 2, log=uret_gunluk(), ham=ham_gunluk(), kunye={"no": 1})
        a = self.k.arsiv()
        a.tara()
        eski = d / "cekimler" / "1"
        eski.mkdir(parents=True)
        for f in list(d.iterdir()):
            if f.is_file():
                shutil.copy2(f, eski / f.name)
        self.k.sahne("film_1", 2, log=uret_gunluk(sn="301"), ham=ham_gunluk(80), kunye={"no": 2})
        a.tara()
        self.assertEqual(sorted(k["metin"] for k in a.kayitlar(5, 5)), [METIN, 80.0])

    def test_silinen_klasorun_suresi_kalir_bozuk_onbellek_yeniden_kurulur(self):
        d = self.k.uretim()
        self.k.uretim(56, 163, 76, 53, 150)
        a = self.k.arsiv()
        a.tara()
        shutil.rmtree(d)
        a.tara()
        self.assertEqual(len(a.kayitlar(5, 5)), 2)
        for bozuk in ("{yarim", "[]", '{"surum": 1, "klasorler": {"a": {"i": "x", "k": {"mod": "video"}}}}', '{"surum": 99, "klasorler": {}}'):
            with self.subTest(bozuk):
                (self.k.runs / sk.DOSYA_ADI).write_text(bozuk, encoding="utf-8")
                self.assertEqual([k["kare"] for k in self.k.kayitlar()], [56])

    def test_bes_yuz_klasor(self):
        r = random.Random(1)
        for i in range(500):
            self.k.uretim(r.choice(KARELER), ilk=bool(i % 2), metin=70 + r.random() * 20)
        a = self.k.arsiv()
        t = time.perf_counter()
        a.tara()
        ilk = time.perf_counter() - t
        t = time.perf_counter()
        a.tara()
        sonraki = time.perf_counter() - t
        self.assertEqual(len(a.kayitlar(5, 5)), 500)
        self.assertLess(ilk, 20)
        self.assertLess(sonraki, 3)
        self.assertEqual(a.okunan, 0)


def kosular(n, kare=192, duvar=DUVAR, metin=METIN, ornekleme=ORNEKLEME, motor=MOTOR, gurultu=0.04, tohum=1, bas=0.0, **ek):
    """Olculen ortalamalar cevresinde n sentetik kayit, yeniden eskiye."""
    r = random.Random(tohum)
    s = []
    for i in range(n):
        m, o, c, e = (x * math.exp(r.gauss(0, gurultu)) for x in (metin, ornekleme, motor - metin - ornekleme, duvar - motor))
        s.append({"zaman": 1.79e9 + bas + i * 400, "mod": "video", "kare": kare, "w": 640, "h": 384, "asama": 1, "metin": round(m, 2),
                  "ornekleme": round(o, 2), "motor_sn": round(m + o + c, 2), "duvar": round(m + o + c + e, 1),
                  "motor": "stock_cuda12", "kart": "ampere", "vram": 8192, **ek})
    return s[::-1]


def video(kare=192, alan=640 * 384, ilk=False, son=False, iki=False):
    return Ayar("video", "", kare, alan, ilk, son, iki, "", 6, 1, False)


class Model(unittest.TestCase):
    def yakin(self, deger, beklenen, yuzde):
        self.assertLess(abs(deger / beklenen - 1) * 100, yuzde, f"{deger} beklenen {beklenen}")

    def test_gercek_ortalamalarla_geriye_donuk(self):
        m = SureModeli(kosular(84, ilk=True))
        t = m.tahmin(video(192, ilk=True))
        self.assertEqual(t["kaynak"], "kayitlar")
        self.yakin(t["sn"], DUVAR, 3)
        self.assertTrue(t["alt_sn"] < t["sn"] < t["ust_sn"])
        self.yakin(m.tahmin(video(56))["sn"], DUVAR_56, 6)      # bu uzunluklarda kayit yok: yalniz model
        self.yakin(m.tahmin(video(209))["sn"], DUVAR_209, 8)
        self.assertEqual(m.tahmin(video(209))["kaynak"], "benzer")

    def test_parcalar_toplami_ve_sirali_uzunluk(self):
        m = SureModeli(kosular(20) + kosular(3, 56, DUVAR_56, 76, 52, 148, tohum=2))
        onceki = 0
        for kare in KARELER:
            t = m.tahmin(video(kare))
            self.assertEqual(t["metin_sn"] + t["ornekleme_sn"] + t["diger_sn"], t["sn"])
            self.assertLessEqual(t["alt_sn"], t["sn"])
            self.assertGreaterEqual(t["ust_sn"], t["sn"])
            self.assertGreater(t["sn"], onceki)
            onceki = t["sn"]
        r = random.Random(1)
        for _ in range(3000):
            metin, ornekleme, diger = r.random() * 4, r.random() * 4, r.random() * 4
            t = yanit(metin + ornekleme + diger, 1, 9, 1, "benzer", metin, ornekleme)
            self.assertEqual(t["metin_sn"] + t["ornekleme_sn"] + t["diger_sn"], t["sn"])
            self.assertGreaterEqual(min(t["metin_sn"], t["ornekleme_sn"], t["diger_sn"]), 0)

    def test_aykiri_deger_ortancayi_kaydirmaz(self):
        s = kosular(12)
        for i in (0, 5, 9):
            s[i] = {**s[i], "duvar": s[i]["duvar"] * 3, "motor_sn": s[i]["motor_sn"] * 3, "ornekleme": s[i]["ornekleme"] * 4}
        t = SureModeli(s).tahmin(video())
        self.yakin(t["sn"], DUVAR, 6)

    def test_tek_ornek_genis_aralik(self):
        m = SureModeli(kosular(1, gurultu=0))
        t = m.tahmin(video())
        self.assertEqual((t["kaynak"], t["ornek"]), ("kayitlar", 1))
        self.yakin(t["sn"], DUVAR, 2)
        self.assertGreater(t["ust_sn"] - t["alt_sn"], 0.2 * t["sn"])
        t = m.tahmin(video(56))
        self.assertEqual((t["kaynak"], t["ornek"]), ("benzer", 1))

    def test_iki_ornek_olceklemeyle_uzlasir(self):
        aykiri = kosular(1, 209, 700, 80, 500, 640, gurultu=0)
        t = SureModeli(kosular(30) + aykiri).tahmin(video(209))
        self.assertLess(t["sn"], 400)           # tek aykiri kayit tahmini ele gecirmez
        self.assertGreater(t["sn"], 300)

    def test_boyut_ve_bayrak_etkisi_kayittan_ogrenilir(self):
        genis = [{**k, "w": 832, "h": 480, "kare": 124, "ornekleme": 260.0, "metin": 77.0, "motor_sn": 385.0, "duvar": 405.0} for k in kosular(4, tohum=3)]
        m = SureModeli(kosular(20) + genis)
        self.yakin(m.tahmin(video(124, 832 * 480))["sn"], 405, 3)
        self.yakin(m.tahmin(video(141, 832 * 480))["ornekleme_sn"], 260 * 1.17, 8)
        self.yakin(m.tahmin(video(124, 480 * 832))["sn"], 405, 3)       # dikey ayni is yuku
        son = [{**k, "son": True, "ilk": True, "ornekleme": 200.0, "motor_sn": 325.0, "duvar": 345.0, "metin": 77.0} for k in kosular(5, tohum=4)]
        m = SureModeli(kosular(20, ilk=True) + son)
        self.assertGreater(m.tahmin(video(175, ilk=True, son=True))["sn"], m.tahmin(video(175, ilk=True))["sn"] * 1.08)

    def test_sureler_topluca_kayinca_yeniler_gecerli(self):
        yeni = kosular(5, tohum=5, duvar=DUVAR * 0.8, metin=METIN * 0.4, bas=1e6)
        m = SureModeli(yeni + kosular(60))
        t = m.tahmin(video())
        self.yakin(t["sn"], sorted(k["duvar"] for k in yeni)[2], 4)
        self.assertEqual(t["ornek"], 5)
        t = SureModeli(kosular(60, gurultu=0.06)).tahmin(video())       # olagan oynama kayma sayilmaz
        self.assertEqual(t["ornek"], 40)

    def test_yeni_ortamda_tek_uretim_butun_uzunluklari_duzeltir(self):
        """Hizli ayar yalniz metin kodlamayi kisaltir (77 -> 21 sn): 56 kare 163 yerine yaklasik 108 sn surer."""
        eski = kosular(40) + kosular(5, 56, DUVAR_56, 76, 52, 148, tohum=2)
        m = SureModeli([], eski)
        t = m.tahmin(video())
        self.assertEqual(t["kaynak"], "benzer")                 # yeni ayarda uretim yok: aralik genis
        self.yakin(t["sn"], DUVAR, 4)
        self.assertGreater(t["ust_sn"] / t["sn"], 1.2)
        yeni = kosular(1, duvar=DUVAR - 55.6, metin=21, motor=MOTOR - 55.6, gurultu=0.01, bas=1e7)
        m = SureModeli(yeni, eski)
        self.yakin(m.tahmin(video())["sn"], DUVAR - 55.6, 6)
        t = m.tahmin(video(56))
        self.yakin(t["sn"], DUVAR_56 - 55, 12)
        self.assertLess(t["metin_sn"], 35)
        self.yakin(t["ornekleme_sn"], 52, 8)
        yeni = kosular(3, duvar=DUVAR - 55.6, metin=21, motor=MOTOR - 55.6, gurultu=0.01, bas=1e7)
        t = SureModeli(yeni, eski).tahmin(video())
        self.assertEqual((t["kaynak"], t["ornek"]), ("kayitlar", 3))
        self.yakin(SureModeli(yeni, eski).tahmin(video(56))["sn"], DUVAR_56 - 55, 7)
        # nedeni bilinmeyen kayma: gunlukte iz yok, yeni sureler yine 56 kareye tasinir
        yeni = kosular(5, duvar=DUVAR - 55.6, metin=21, motor=MOTOR - 55.6, bas=1e7)
        self.yakin(SureModeli(yeni + eski).tahmin(video(56))["sn"], DUVAR_56 - 55, 8)

    def test_istem_boyunun_etkisi_kayitta_varsa_ogrenilir(self):
        def film(boy, tohum, bas):
            return [{**k, "istem": boy + i * 7} for i, k in enumerate(kosular(10, metin=8 + 0.066 * boy, motor=8 + 0.066 * boy + 199,
                                                                              duvar=8 + 0.066 * boy + 218.3, tohum=tohum, bas=bas))]
        m = SureModeli(film(1700, 1, 9e5) + film(700, 2, 6e5) + film(1300, 3, 3e5) + film(1000, 4, 0))
        self.assertEqual(sum(len(g) for g in m.gruplar.values()), 40)       # uzun istemli film topluca kayma sayilmaz
        for boy in (700, 1200, 1700):
            self.yakin(m.tahmin(video(), boy)["sn"], 8 + 0.066 * boy + 218.3, 5)
        self.assertEqual(m.tahmin(video())["sn"], m.tahmin(video(), 0)["sn"])
        sabit = [{**k, "istem": 500 + 97 * (i * 7 % 23)} for i, k in enumerate(kosular(40))]
        m = SureModeli(sabit)                                                # boyla ilgisiz sureler: etki yok
        self.assertEqual(m.tahmin(video(), 500)["sn"], m.tahmin(video(), 2500)["sn"])


class Yanit:
    def send_json(self, veri, kod=200):
        self.veri, self.kod = json.loads(json.dumps(veri)), kod

    def send_error_json(self, mesaj, kod=400):
        self.veri, self.kod = {"error": mesaj}, kod


class Hizmet(unittest.TestCase):
    """sure_tahmini.py: baglam, film, kalan sure ve rotalar."""

    KART = ("ampere", "NVIDIA GeForce RTX 3070 Ti", 8192)

    def setUp(self):
        self.k = Kok()
        self.addCleanup(self.k.kapat)
        motor = self.k.kok / "engine" / "stock_cuda12" / "bin"
        motor.mkdir(parents=True)
        self.sd = motor / "sd-cli.exe"
        self.sd.write_bytes(b"x")
        (self.k.kok / "engine" / "secili_motor.json").write_text('{"motor": "stock_cuda12", "bin": "engine/stock_cuda12/bin"}', encoding="utf-8")
        eski = st.srv, dict(st._kart)
        runs = self.k.runs
        self.k.an = time.time()                 # motor kurulduktan sonra
        st.srv = types.SimpleNamespace(
            ROOT=self.k.kok, RUNS_DIR=runs, JOBS_DIR=runs / "studio_jobs", MCP_JOBS_DIR=runs / "mcp_jobs", FILM_JOBS_DIR=runs / "film_jobs",
            VALID_FRAMES=KARELER, get_engine_dir=lambda: motor, get_gpu_info=lambda: {"available": False},
            get_job_meta=lambda j: json.loads(p.read_text(encoding="utf-8")) if (p := runs / "studio_jobs" / (j or "yok") / "job.json").exists() else None,
            get_job_state=lambda m: m.get("durum", "done"))
        st._kart.update(zaman=time.monotonic(), bilgi=self.KART)
        st._kart["hazir"].set()

        def geri():
            st.srv = eski[0]
            st._kart.update(eski[1])
        self.addCleanup(geri)

    def tara(self):
        st._arsiv().tara()

    def hiz_ayari(self, aday):
        """Ayar dosyasi, kayitlarin sentetik saatiyle simdi yazilmis gibi."""
        f = self.k.runs / "hiz_ayari.json"
        f.write_text(json.dumps({"aday": aday}), encoding="utf-8")
        os.utime(f, (self.k.an + self.k.sayac * 400 + 1,) * 2)

    def iste(self, yol, **sorgu):
        y = Yanit()
        st.GET_ROTALARI[yol](y, {a: [str(d)] for a, d in sorgu.items()})
        return y

    def test_kayit_yokken_varsayilan(self):
        t = st.tahmin_et(192)
        self.assertEqual((t["kaynak"], t["ornek"]), ("varsayilan", 0))
        self.assertAlmostEqual(t["sn"], DUVAR, delta=15)
        self.assertIn("henüz üretim yok", t["yazi"]["ipucu"])
        for bilgi, kare, olculen in ((("pascal", "NVIDIA GeForce GTX 1050 Ti", 4096), 56, 641), (("pascal", "NVIDIA GeForce GTX 1050 Ti", 4096), 209, 3420)):
            st._kart["bilgi"] = bilgi
            self.assertLess(abs(st.tahmin_et(kare)["sn"] / olculen - 1), 0.15)
        st._kart["bilgi"] = ("", "", 0)         # kart okunamadi: temkinli
        self.assertGreater(st.tahmin_et(192)["sn"], DUVAR * 1.3)

    def test_kayitlardan_ogrenir(self):
        for i in range(5):
            self.k.uretim(duvar=300 + i, ilk=bool(i % 2))
        self.tara()
        t = st.tahmin_et(192)
        self.assertEqual((t["kaynak"], t["ornek"]), ("kayitlar", 5))
        self.assertAlmostEqual(t["sn"], 302, delta=4)
        self.assertEqual(t["yazi"], {"gorunen": "yaklaşık 5 dk", "ipucu": "Son 5 üretime göre."})
        self.assertEqual(st.tahmin_et(56)["kaynak"], "benzer")
        self.assertEqual(st.tahmin_et(192, tek_asama=False)["sn"], t["sn"])      # hazir motorda iki asama yok

    def test_hiz_ayari_degisince_eski_kayitlar_yaniltmaz(self):
        for _ in range(12):
            self.k.uretim()
        self.hiz_ayari("te_gpu")
        self.tara()
        t = st.tahmin_et(192)
        self.assertEqual(t["kaynak"], "benzer")          # eski ayarin sureleri kesin sayilmaz
        for i in range(3):
            self.k.sahne("film_9", i + 1, log=uret_gunluk(sn="240"), ham=ham_gunluk(21, 159, 221), kunye={"hiz_ayari": {"aday": "te_gpu"}})
        self.tara()
        t = st.tahmin_et(192)
        self.assertEqual((t["kaynak"], t["ornek"], t["sn"]), ("kayitlar", 3, 240))
        for _ in range(2):                               # adi yazmayan gunluk satiri: tarihten eslesir
            self.k.uretim(duvar=240, metin=21, motor=221, satirlar=["bilgi: hiz ayari uygulandi"])
        self.tara()
        self.assertEqual(st.tahmin_et(192)["ornek"], 5)
        self.hiz_ayari("varsayilan")
        self.assertEqual((st.tahmin_et(192)["ornek"], st.tahmin_et(192)["sn"]), (12, 295))

    def test_uygulanmayan_hiz_ayari(self):
        """Surucu ya da motor degisince uret.ps1 ayari yok sayar, dosya yerinde kalir."""
        for _ in range(4):
            self.k.uretim()
        self.hiz_ayari("te_gpu")
        for _ in range(3):
            self.k.uretim(duvar=240, metin=21, motor=221, satirlar=["bilgi: hiz ayari: aday=te_gpu"])
        self.tara()
        self.assertEqual((st.tahmin_et(192)["ornek"], st.tahmin_et(192)["sn"]), (3, 240))
        for _ in range(2):
            self.k.uretim(satirlar=["bilgi: hiz ayari yok sayildi: surucu degismis"])
        self.tara()
        t = st.tahmin_et(192)
        self.assertEqual((t["kaynak"], t["ornek"], t["sn"]), ("kayitlar", 6, 295))
        self.k.uretim(duvar=240, metin=21, motor=221, satirlar=["bilgi: hiz ayari: aday=te_gpu"])
        self.tara()
        self.assertEqual((st.tahmin_et(192)["ornek"], st.tahmin_et(192)["sn"]), (4, 240))     # yeniden uygulaniyor
        b = st._baglam()._replace(motor_zamani=time.time() + 86400 * 30)       # motor ayardan sonra yenilendi
        self.assertEqual(st._uygulanan([], b).hiz, "")

    def test_hiz_olcumu_ilk_tahmini_duzeltir(self):
        """56 karelik olcum, ayar uygulanir uygulanmaz 192 karenin suresini de duzeltir."""
        for _ in range(12):
            self.k.uretim()
        for ad, metin, ek in (("1_varsayilan", 76, []), ("2_te_gpu", 21, ["bilgi: hiz ayari: aday=te_gpu"]), ("3_iki", 60, ["bilgi: hiz ayari: aday=iki"])):
            d = self.k.runs / "hiz_olcumu" / "20260101-120000" / ad
            d.mkdir(parents=True)
            self.k._yaz(d, uret_gunluk(56, sn=str(metin + 87), ek=ek), ham_gunluk(metin, 52, metin + 70))
        self.hiz_ayari("te_gpu")
        self.tara()
        t = st.tahmin_et(192)
        self.assertEqual(t["kaynak"], "benzer")
        self.assertLess(abs(t["sn"] / 240 - 1), 0.08)
        self.assertLess(t["metin_sn"], 35)

    def test_motor_ve_kart_degisimi(self):
        for _ in range(4):
            self.k.uretim(zaman=time.time() - 90 * 86400)
        for d in (self.k.runs / "studio_jobs").iterdir():       # klasorun kendisi de eski
            pass
        self.tara()
        st._modeller.clear()
        kayitlar = st._arsiv().kayitlar(5, 5)
        self.assertEqual(st._uygunluk({**kayitlar[0], "yer": 0}, st._baglam()), 1)       # motor sonradan yenilendi
        self.assertEqual(st._uygunluk(kayitlar[0], st._baglam()), 2)                     # klasor motorla birlikte kopyalandi
        st._kart["bilgi"] = ("ada", "NVIDIA GeForce RTX 4090", 24564)
        self.assertEqual(st.tahmin_et(192)["kaynak"], "varsayilan")                      # baska kartin sureleri kullanilmaz

    def test_fotograf(self):
        self.assertEqual(st.tahmin_et(1, 1024, 1024, mod="photo", foto_model="z_image_turbo")["kaynak"], "varsayilan")
        log = "[I] get_learned_condition completed, taking 2.10s\n[I] sampling completed, taking 15.00s\n[I] generate_image completed in 30.00s\n"
        for _ in range(3):
            d = self.k.is_(log, None, mode="photo", is_photo=True, photo_model="z_image_turbo", width=1024, height=1024, frames=1)
            basla = time.mktime(time.strptime("2026-01-01T00:00:00", "%Y-%m-%dT%H:%M:%S"))
            os.utime(d / "exit.txt", (basla + 34, basla + 34))
        self.tara()
        t = st.tahmin_et(1, 1024, 1024, mod="photo", foto_model="z_image_turbo")
        self.assertEqual((t["kaynak"], t["ornek"], t["sn"], t["yazi"]["gorunen"]), ("kayitlar", 3, 34, "yaklaşık 35 sn"))
        self.assertGreater(st.tahmin_et(1, 1344, 1344, mod="photo", foto_model="z_image_turbo")["sn"], 38)
        self.assertEqual(st.tahmin_et(1, 1024, 1024, mod="photo", foto_model="realvis_xl")["kaynak"], "varsayilan")
        self.assertEqual(st._foto_boyutu("z_image_turbo", 640, 384), (640, 384))         # uretim.py ile ayni kurallar
        self.assertEqual(st._foto_boyutu("z_image_turbo", 100, 300), (768, 1344))
        self.assertEqual(st._foto_boyutu("realvis_xl", 640, 384), (1216, 832))
        v = st.tahmin_et(1, 1024, 1024, mod="photo", foto_model="minimax_h3")
        self.assertEqual(v["sn"], st.tahmin_et(56)["sn"])

    def test_film(self):
        for i in range(6):
            self.k.uretim(ilk=True)
        self.k.uretim(209, DUVAR_209, 77, 177, 305)
        self.tara()
        sahneler = [{"kare": 209}] + [{"baglanti": "zincir"}] * 11
        f = st.film_tahmini(sahneler)
        self.assertEqual(len(f["sahneler"]), 12)
        self.assertLess(abs(f["sn"] / 3420 - 1), 0.10)          # olculen: 12 sahne 57 dk
        self.assertLess((f["ust_sn"] - f["sn"]) / f["sn"], (st.tahmin_et(209)["ust_sn"] / st.tahmin_et(209)["sn"] - 1))
        self.assertGreater(f["birlestirme_sn"], 0)
        kalan = st.film_tahmini([{**s, "hazir": i < 5, "sure_sn": 300} for i, s in enumerate(sahneler)], aktif=6, aktif_gecen_sn=100)
        self.assertLess(kalan["kalan_sn"], f["sn"] * 7 / 12)
        self.assertAlmostEqual(kalan["toplam_sn"], f["toplam_sn"], delta=60)
        self.assertEqual(st.film_tahmini([{**s, "hazir": True} for s in sahneler])["kalan_sn"], f["birlestirme_sn"])
        self.assertEqual(st.film_tahmini([])["sn"], 0)

    def test_kalan_sure_evreye_gore_azalir(self):
        for _ in range(3):
            self.k.uretim()
        self.tara()
        d = self.k.is_(uret_gunluk(son=""), "", kod=None)
        tam = ham_gunluk().splitlines(True)
        onceki, evreler = 1e9, []
        for n in range(1, len(tam) + 1):
            (d / "ham_out_video_a1.txt").write_text("".join(tam[:n]), encoding="utf-8")
            r = st.kalan_tahmini(d, kare=192)
            self.assertLessEqual(r["kalan_sn"], onceki)
            onceki = r["kalan_sn"]
            evreler.append(r["evre"])
        self.assertEqual(sorted(set(evreler), key=evreler.index), ["metin", "ornekleme", "cozme", "kapi"])
        (d / "log.txt").write_text(uret_gunluk(), encoding="utf-8")
        self.assertEqual(st.kalan_sn(d, kare=192), 0)
        self.assertGreater(st.kalan_sn(None, 5000, kare=192), 0)                         # sifira ya da eksiye dusmez
        r = st.kalan_tahmini(None, 5000, kare=192)
        self.assertEqual((r["asildi"], r["yazi"]), (True, "Beklenenden uzun sürüyor"))

    def test_evrenin_ortasinda_baslayan_izleme(self):
        """Sayfa cozme evresinin ortasinda acildi: evrede gecen sure toplam gecenden cikar, dosya saatine bakilmaz."""
        for _ in range(3):
            self.k.uretim()
        self.tara()
        d = self.k.is_(uret_gunluk(son=""), ham_gunluk(motor=None), kod=None, zaman=time.time() - 600)
        yeni, gec = st.kalan_sn(d, 252, kare=192), st.kalan_sn(d, 275, kare=192)
        self.assertGreater(yeni, 35)
        self.assertAlmostEqual(yeni - gec, 23, delta=2)
        st._evreler.clear()
        (d / "ham_out_video_a1.txt").write_text(ham_gunluk(ornekleme=None, motor=None), encoding="utf-8")
        st.kalan_sn(d, 100, kare=192)
        (d / "ham_out_video_a1.txt").write_text(ham_gunluk(motor=None), encoding="utf-8")
        self.assertGreater(st.kalan_sn(d, 330, kare=192), 40)           # gecis goruldu: yavas kosuda da evre yeni basladi

    def test_yavas_kosuda_kalan_olculen_adimdan(self):
        for _ in range(3):
            self.k.uretim()
        self.tara()
        d = self.k.is_(uret_gunluk(son=""), "[I] get_learned_condition completed, taking 76.40s\n  |==>  | 3/6 - 53.00s/it - ETA 02:39\n", kod=None)
        self.assertGreater(st.kalan_sn(d, kare=192), 3 * 48)

    def test_rotalar(self):
        for _ in range(4):
            self.k.uretim()
        self.tara()
        y = self.iste("/api/estimate", kare=192, genislik=640, yukseklik=384, tek_asama=1, ilk_kare=0, mod="video", foto_model="")
        self.assertEqual((y.kod, y.veri["success"], y.veri["tahmin"]["kaynak"]), (200, True, "kayitlar"))
        self.assertLessEqual({"sn", "alt_sn", "ust_sn", "ornek", "kaynak", "metin_sn", "ornekleme_sn", "diger_sn"}, set(y.veri["tahmin"]))
        y = self.iste("/api/estimate/table", genislik=640, yukseklik=384, tek_asama=1, ilk_kare=0)
        self.assertEqual(list(y.veri["kareler"]), [str(k) for k in KARELER])
        self.assertEqual((y.veri["kayit_sayisi"], y.veri["taraniyor"]), (4, False))
        self.assertRegex(y.veri["guncelleme"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d$")
        for bozuk in ({"kare": "abc"}, {"kare": 0}, {"genislik": 10}, {"mod": "ses"}, {"yukseklik": "nan"}):
            with self.subTest(bozuk):
                self.assertEqual(self.iste("/api/estimate", **bozuk).kod, 400)
        self.assertEqual(self.iste("/api/estimate/table", genislik="x").kod, 400)

    def test_suren_is_rotasi(self):
        d = self.k.is_(uret_gunluk(son=""), ham_gunluk(ornekleme=None, motor=None), kod=None, durum="running",
                       started=time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - 80)))
        y = self.iste("/api/estimate/job", job_id=d.name)
        self.assertEqual((y.veri["calisiyor"], y.veri["tahmin"]["evre"]), (True, "ornekleme"))
        self.assertIn("kaldı", y.veri["tahmin"]["yazi"])
        self.assertEqual(self.iste("/api/estimate/job", job_id="yok").kod, 404)
        self.assertIsNone(self.iste("/api/estimate/job", job_id=self.k.uretim().name).veri["tahmin"])

    def test_istek_suresi(self):
        r = random.Random(2)
        for _ in range(300):
            self.k.uretim(r.choice(KARELER), metin=70 + r.random() * 20)
        self.tara()
        self.iste("/api/estimate/table")
        t = time.perf_counter()
        for _ in range(20):
            self.iste("/api/estimate/table")
        self.assertLess((time.perf_counter() - t) / 20, 0.25)


if __name__ == "__main__":
    unittest.main()
