#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_kuyruk_film_cakisma.py: kuyruk, film ve yeniden baslatma ekran kartini paylasirken birbirinin arasina giremez."""

import errno
import json
import os
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from film_studyosu import FilmStudyosu, senaryo_govdesi, srv

from studio.sunucu import isler, kuyruk, rota_uretim


class KuyrukIscisi:
    """queue_worker_loop'u kendi is parcaciginda, bekleme suresi kisaltilmis olarak calistirir."""

    class _Dur(BaseException):
        pass

    def __init__(self, baslat):
        self._bitti = threading.Event()
        self._yamalar = [
            mock.patch.object(kuyruk, "time", mock.Mock(wraps=time, sleep=self._bekle)),
            mock.patch.object(srv, "start_generation_job", side_effect=baslat),
        ]

    def _bekle(self, _sn):
        if self._bitti.is_set():
            raise self._Dur
        time.sleep(0.01)

    def _dongu(self):
        try:
            srv.queue_worker_loop()
        except self._Dur:
            pass

    def __enter__(self):
        for y in self._yamalar:
            y.start()
        self._t = threading.Thread(target=self._dongu, daemon=True)
        self._t.start()
        return self

    def __exit__(self, *_):
        self._bitti.set()
        self._t.join(5)
        for y in reversed(self._yamalar):
            y.stop()


def _is_ekle(s: FilmStudyosu, istem: str = "Kuyruktaki video") -> dict:
    kod, y = s.post("/api/queue/add", {"prompt": istem, "frames": 56})
    assert kod == 200, y
    return y["item"]


class TestKuyrukFilmBeklemesi(unittest.TestCase):
    def test_kuyruktaki_is_sahneler_arasinda_baslamaz(self):
        """uret.ps1 her sahnenin sonunda runs/gpu.kilit'i kaldirir: iki sahne arasinda calisan surec yoktur."""
        olaylar = []

        def cekerken(sira, _p):
            olaylar.append(f"sahne {sira}")
            self.assertIsNone(srv.get_active_job(), "sahte motorun sureci yok: tam da iki sahne arasindaki durum")
            time.sleep(0.25)

        def baslat(**kw):
            olaylar.append("kuyruk")
            return True, {"id": "20261223-000000-abcdef", "seed": 1}, None

        with FilmStudyosu(cekerken=cekerken) as s, KuyrukIscisi(baslat):
            kod, y = s.post("/api/film/start", senaryo_govdesi())
            self.assertEqual(kod, 200, y)
            _is_ekle(s)
            self.assertEqual(s.bitene_kadar(y["film_id"])["durum"], "tamamlandi")
            s.bekle(lambda: "kuyruk" in olaylar)
        self.assertEqual(olaylar, ["sahne 1", "sahne 2", "sahne 3", "sahne 4", "kuyruk"])

    def test_onay_bekleyen_filmin_yeri_korunur(self):
        baslat = mock.Mock(return_value=(True, {"id": "20261223-000000-abcdef", "seed": 1}, None))
        with FilmStudyosu() as s, KuyrukIscisi(baslat):
            _kod, y = s.post("/api/film/start", senaryo_govdesi(("Rihtim", "Halat"), approval_mode=True))
            s.durum_olana_kadar(y["film_id"], durum="onay_bekliyor")
            _is_ekle(s)
            time.sleep(0.3)
            self.assertFalse(baslat.called)

    def test_yarista_yeri_kaybeden_is_sirada_kalir(self):
        """Isci "bos mu?" diye baktiktan hemen sonra film baslarsa kuyruktaki is basarisiz sayilmaz."""
        with FilmStudyosu() as s:
            _is_ekle(s)
            with KuyrukIscisi(lambda **_: (False, None, srv.surec.mesgul_mesaji({"tur": "film", "ad": "Liman"}))):
                s.bekle(lambda: srv.start_generation_job.called)
                time.sleep(0.05)
            self.assertEqual((srv._job_queue[0]["status"], srv._job_queue[0]["error"]), ("pending", None))

    def test_baslatirken_cikan_hata_isi_askida_birakmaz(self):
        with FilmStudyosu() as s:
            _is_ekle(s)
            with KuyrukIscisi(OSError(errno.ENOSPC, "No space left on device")):
                s.bekle(lambda: srv._job_queue[0]["status"] == "failed")
            self.assertEqual(srv._job_queue[0]["error"],
                             "Üretim başlatılamadı. Diskte yer kalmadı. Yer açıp yeniden kuyruğa ekleyin.")

    def test_arta_kalan_durdurma_kuyrugu_kilitlemez(self):
        """Studio durdururken kapanirsa DUR kalir. Kullanicinin kendi koydugu DUR ise kuyrugu bekletir."""
        baslat = mock.Mock(return_value=(True, {"id": "20261223-000000-abcdef", "seed": 1}, None))
        eski = time.time() - 300
        for icerik, zaman, baslar in (("DUR", None, True), ("studio_cancel", eski, True), ("studio_cancel", None, False), ("", eski, False)):
            baslat.reset_mock()
            with self.subTest(icerik=icerik, eski=bool(zaman)), FilmStudyosu() as s:
                dur = s.kok / "DUR"
                dur.write_text(icerik, encoding="ascii")
                if zaman:
                    os.utime(dur, (zaman, zaman))
                _is_ekle(s)
                with KuyrukIscisi(baslat):
                    if baslar:
                        s.bekle(lambda: baslat.called)
                    else:
                        time.sleep(0.2)
                self.assertEqual((baslat.called, dur.exists()), (baslar, not baslar))
                kod, y = s.post("/api/generate", {"prompt": "Tek video", "frames": 56}) if not baslar else (400, {"error": srv.surec.DUR_VAR})
                self.assertEqual((kod, y["error"]), (400, srv.surec.DUR_VAR))

    def test_disaridan_baslayan_is_durdurma_isaretini_gorene_kadar_beklenir(self):
        """uret.ps1 DUR dosyasina 5 saniyede bir bakar."""
        saat = [1000.0]

        def suren_is():
            if saat[0] >= 1005.0 and (srv.DUR_FILE.exists() or saat[0] > 1005.0):
                return None
            return {"job_id": "external_run"}

        sahte = mock.Mock(wraps=time, time=lambda: saat[0], sleep=lambda sn: saat.__setitem__(0, saat[0] + sn))
        with FilmStudyosu() as s, mock.patch.object(srv, "get_active_job", suren_is), mock.patch.object(rota_uretim, "time", sahte):
            self.assertEqual(s.post("/api/cancel", {})[0], 200)
            self.assertGreaterEqual(saat[0], 1005.0)
            self.assertFalse(srv.DUR_FILE.exists())

    def test_yeniden_baslarken_acik_kuyruk_dosyasi_beklenir(self):
        with FilmStudyosu() as s:
            _is_ekle(s)
            srv._job_queue, asil, kalan = [], Path.read_text, [2]

            def oku(p, *a, **k):
                if p == srv.QUEUE_FILE and kalan[0]:
                    kalan[0] -= 1
                    raise PermissionError(errno.EACCES, "yaziliyor")
                return asil(p, *a, **k)

            with mock.patch.object(Path, "read_text", oku):
                srv.load_queue_from_disk()
            self.assertEqual([i["status"] for i in srv._job_queue], ["pending"])


class TestKartinTekSahibi(unittest.TestCase):
    def test_film_surerken_hicbir_uretim_baslamaz(self):
        birak = threading.Event()
        with FilmStudyosu(cekerken=lambda *_: birak.wait(10)) as s:
            try:
                biten = s.filmler / "film_biten"
                biten.mkdir()
                _kod, y = s.post("/api/film/start", senaryo_govdesi())
                for yol, govde in (
                    ("/api/film/start", senaryo_govdesi()),
                    ("/api/generate", {"prompt": "Tek video", "frames": 56}),
                ):
                    kod, hata = s.post(yol, govde)
                    self.assertEqual(kod, 409, (yol, hata))
                    self.assertEqual(hata["error"], "Ekran kartı meşgul. Şu an film üretimi (Liman) sürüyor. "
                                                    "Bitmesini bekleyin ya da onu durdurun.")
            finally:
                birak.set()
            self.assertEqual(s.bitene_kadar(y["film_id"])["durum"], "tamamlandi")
        self.assertEqual(len(s.motor.cekimler), 4)

    def test_tekil_uretim_surerken_film_baslamaz(self):
        with FilmStudyosu() as s, mock.patch.object(srv, "get_active_job", return_value={"job_id": "20261223-000000-abcdef"}):
            for yol, govde in (("/api/film/start", senaryo_govdesi()),):
                kod, y = s.post(yol, govde)
                self.assertEqual((kod, y["error"][:19]), (409, "Ekran kartı meşgul."))
            self.assertEqual(list(s.filmler.iterdir()), [], "reddedilen istek klasor birakmaz")

    def test_ayni_anda_gelen_iki_filmden_biri_baslar(self):
        birak = threading.Event()
        with FilmStudyosu(cekerken=lambda *_: birak.wait(10)) as s:
            kapi, sonuclar = threading.Barrier(6), []

            def _baslat():
                kapi.wait()
                sonuclar.append(s.post("/api/film/start", senaryo_govdesi(("Rihtim",)))[0])

            isciler = [threading.Thread(target=_baslat) for _ in range(6)]
            for t in isciler:
                t.start()
            for t in isciler:
                t.join()
            birak.set()
            s.bos_olana_kadar()
        self.assertEqual(sorted(sonuclar), [200] + [409] * 5)
        self.assertEqual(len(s.motor.cekimler), 1)


class TestArtikMotorTemizligi(unittest.TestCase):
    """clean_system_memory, coken bir isten kalan sd-cli surecini kapatir; suren isin motoruna dokunmaz."""

    def temizle(self, listelenirken=lambda: None):
        kapatilan = []

        def kos(komut, **_):
            if komut[0] == "taskkill":
                kapatilan.append(komut[-1])
            else:
                listelenirken()
            return mock.Mock(stdout='"sd-cli.exe","4242","Console","1","5.120 K"\r\n')
        with mock.patch.object(isler.subprocess, "run", kos), \
                mock.patch.object(isler, "_program_yolu", return_value=str(srv.ROOT / "engine" / "bin" / "sd-cli.exe")):
            sayi = isler._artik_motorlari_kapat()
        self.assertEqual(sayi, len(kapatilan))
        return kapatilan

    def test_dizi_gorseli_cizilirken_motor_kapatilmaz(self):
        """Dizinin ilk kareleri ve portreleri sd-cli'yi dogrudan calistirir: job.json da gpu.kilit de yoktur."""
        with FilmStudyosu():
            self.assertEqual(self.temizle(), ["4242"], "sahipsiz surec kapatilir")
            self.assertTrue(srv.surec.mesgul_al("dizi_gorseli", "Liman", "dizi_gorseli", devredilir=False))
            try:
                self.assertEqual(self.temizle(), [])
            finally:
                srv.surec.mesgul_birak("dizi_gorseli")
            self.assertEqual(self.temizle(), ["4242"])

    def test_tam_o_anda_baslayan_cizim_kapatilmaz(self):
        with FilmStudyosu():
            try:
                self.assertEqual(self.temizle(lambda: srv.surec.mesgul_al("dizi_gorseli", "", "dizi_gorseli")), [])
            finally:
                srv.surec.mesgul_birak("dizi_gorseli")

    def test_film_baslarken_artik_motor_kapatilir(self):
        """Kart filme ayrilmis ama motoru henuz calismiyor: listedeki surec onceki coken isten kalmistir."""
        with FilmStudyosu():
            self.assertTrue(srv.surec.mesgul_al("film", "Liman", "film_x"))
            try:
                self.assertEqual(self.temizle(), ["4242"])
            finally:
                srv.surec.mesgul_birak("film_x")

    def test_yeni_yazilan_kilit_silinmez(self):
        """uret.ps1 once bos dosyayi acar, PID'ini sonra yazar: o arada bakan Studio kilidi silmemeli."""
        with FilmStudyosu() as s:
            kilit = s.kok / "runs" / "gpu.kilit"
            kilit.write_text("", encoding="ascii")
            self.assertEqual(srv.get_active_job()["job_id"], "external_run")
            self.assertTrue(kilit.exists())
            os.utime(kilit, (1, 1))
            self.assertIsNone(srv.get_active_job(), "eski ve bos kilit coken bir isten kalmistir")
            self.assertFalse(kilit.exists())
            kilit.write_text("999999999", encoding="ascii")
            self.assertIsNone(srv.get_active_job(), "yazan surec yasamiyor")
            self.assertFalse(kilit.exists())


class TestYenidenBaslatma(unittest.TestCase):
    def setUp(self):
        self.addCleanup(kuyruk._kapaniyor.clear)
        self.addCleanup(srv.surec.mesgul_birak, "yeniden_baslatma")
        self.cikis = threading.Event()
        self.olaylar = []

        def _exit(_kod):
            self.olaylar.append("cikis")
            self.cikis.set()

        for y in (
            mock.patch.object(kuyruk.os, "_exit", _exit),
            mock.patch.object(kuyruk, "subprocess", mock.Mock(Popen=lambda *a, **k: self.olaylar.append("yeni surec"))),
            mock.patch.object(kuyruk, "time", mock.Mock(wraps=time, sleep=lambda sn: time.sleep(min(sn, 0.02)))),
        ):
            y.start()
            self.addCleanup(y.stop)

    def test_filmin_sahneleri_arasinda_kapanmaz(self):
        birak = threading.Event()

        def cekerken(sira, _p):
            self.olaylar.append(f"sahne {sira}")
            if sira == 1:
                birak.wait(10)

        with FilmStudyosu(cekerken=cekerken) as s:
            _kod, y = s.post("/api/film/start", senaryo_govdesi(("Rihtim", "Halat", "Fener")))
            kod, r = s.post("/api/restart", {})
            self.assertEqual((kod, r["waiting"], r["active_job"]), (200, True, y["film_id"]))
            self.assertIn("film üretimi (Liman)", r["message"])
            self.assertEqual(s.post("/api/restart", {})[1]["waiting"], True)
            birak.set()
            self.assertTrue(self.cikis.wait(10))
            self.assertEqual(s.durum(y["film_id"])["durum"], "tamamlandi")
            srv.surec.mesgul_birak("yeniden_baslatma")
        self.assertEqual(self.olaylar, ["sahne 1", "sahne 2", "sahne 3", "yeni surec", "cikis"], "iki istek bir kez baslatir")

    def test_beklerken_kuyruktan_is_baslamaz(self):
        birak = threading.Event()
        baslat = mock.Mock(return_value=(True, {"id": "20261223-000000-abcdef", "seed": 1}, None))
        with FilmStudyosu(cekerken=lambda *_: birak.wait(10)) as s:
            s.post("/api/film/start", senaryo_govdesi(("Rihtim",)))
            _is_ekle(s)
            s.post("/api/restart", {})
            with KuyrukIscisi(baslat):
                birak.set()
                self.assertTrue(self.cikis.wait(10))
                time.sleep(0.1)
            self.assertFalse(baslat.called)
            self.assertEqual(json.loads(srv.QUEUE_FILE.read_text(encoding="utf-8"))[0]["status"], "pending",
                             "is yeni acilan Studio'da baslar")
            srv.surec.mesgul_birak("yeniden_baslatma")

    def test_kapanirken_yeni_is_kabul_edilmez(self):
        with FilmStudyosu() as s:
            kod, r = s.post("/api/restart", {})
            self.assertEqual((kod, r["waiting"]), (200, False))
            self.assertTrue(self.cikis.wait(10))
            kod, y = s.post("/api/film/start", senaryo_govdesi())
            self.assertEqual(kod, 409, y)
            self.assertIn("yeniden başlatma", y["error"])
            srv.surec.mesgul_birak("yeniden_baslatma")

    def test_onay_bekleyen_film_yeniden_baslatmayi_engellemez(self):
        """Film kullaniciyi bekliyor; yeniden acilinca ayni sahneden surer."""
        with FilmStudyosu() as s:
            _kod, y = s.post("/api/film/start", senaryo_govdesi(("Rihtim", "Halat"), approval_mode=True))
            s.durum_olana_kadar(y["film_id"], durum="onay_bekliyor")
            self.assertFalse(s.post("/api/restart", {})[1]["waiting"])
            self.assertTrue(self.cikis.wait(10))


class TestKuyrukDosyasi(unittest.TestCase):
    def _yukle(self, s: FilmStudyosu, *ogeler) -> list[dict]:
        srv.QUEUE_FILE.write_text(json.dumps(list(ogeler)), encoding="utf-8")
        srv.load_queue_from_disk()
        return srv._job_queue

    def test_suren_is_yeniden_acilista_basarisiz_sayilmaz(self):
        """Uretim sureci Studio kapaninca da surer; sonucu is klasorunden okunur."""
        with FilmStudyosu() as s:
            is_klasoru = srv.JOBS_DIR / "20261223-000000-abcdef"
            is_klasoru.mkdir()
            (is_klasoru / "exit.txt").write_text("0", encoding="ascii")
            self._yukle(s, {"queue_id": "q1", "status": "running", "job_id": is_klasoru.name},
                        {"queue_id": "q2", "status": "running", "job_id": "20261223-000000-000000"},
                        {"queue_id": "q3", "status": "running", "job_id": None})
            self.assertEqual([o["status"] for o in srv._job_queue], ["running", "running", "failed"])
            with KuyrukIscisi(mock.Mock()):
                s.bekle(lambda: all(o["status"] != "running" for o in srv._job_queue))
            self.assertEqual([o["status"] for o in srv._job_queue], ["completed", "failed", "failed"])

    def test_yarida_kalan_yazim_kuyrugu_bozmaz(self):
        with FilmStudyosu() as s:
            _is_ekle(s, "Birinci")
            once = srv.QUEUE_FILE.read_bytes()
            srv._job_queue.append({"queue_id": "q", "prompt": "Ikinci"})
            with mock.patch.object(kuyruk.os, "replace", side_effect=OSError("disk dolu")):
                srv.save_queue_to_disk()
            self.assertEqual(srv.QUEUE_FILE.read_bytes(), once)
            with mock.patch.object(kuyruk.os, "replace", side_effect=PermissionError("dosya acik")):
                srv.save_queue_to_disk()
            self.assertEqual(len(json.loads(srv.QUEUE_FILE.read_text(encoding="utf-8"))), 2)
            self.assertEqual([p.name for p in srv.RUNS_DIR.glob(".queue*")], [])


if __name__ == "__main__":
    unittest.main()
