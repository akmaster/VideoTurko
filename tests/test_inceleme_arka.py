"""Arka uc incelemesinde bulunan hatalarin geri gelmemesi icin. Sahte motor; ekran karti, model ve internet gerekmez.

python -B -m unittest tests/test_inceleme_arka.py -v"""
import ast
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
from film_sahte_motor import ornek_senaryo  # noqa: E402
from film_studyosu import FilmStudyosu, senaryo_govdesi, srv  # noqa: E402
from test_sahne_onbellek import FilmTestTabani, fc  # noqa: E402

KOK = Path(__file__).resolve().parents[1]
PP = srv.postprocess_parallel


def betik_sayilari(dosya: str, kalip: str) -> dict[str, int]:
    return {ad: int(d) for ad, d in re.findall(kalip, (KOK / "scripts" / dosya).read_text(encoding="utf-8"), re.M)}


def mcp_modulu():
    """mcp/videoturko_studio_mcp.py, "mcp" paketi kurulu olmadan: araclar duz islev olarak kalir."""
    sahte = types.ModuleType("mcp.server.fastmcp")
    bezek = lambda self, *a, **k: (lambda islev: islev)  # noqa: E731
    sahte.FastMCP = type("FastMCP", (), {"__init__": lambda self, ad: None, "tool": bezek, "resource": bezek, "prompt": bezek})
    with mock.patch.dict(sys.modules, {"mcp": types.ModuleType("mcp"), "mcp.server": types.ModuleType("mcp.server"), "mcp.server.fastmcp": sahte}):
        spec = importlib.util.spec_from_file_location("vt_studio_mcp_deneme", KOK / "mcp" / "videoturko_studio_mcp.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
    return m


class KartSiniri(unittest.TestCase):
    """8 GB kartlarin bir bolumu 8192 degil 8188 ya da 8151 MiB bildirir: sinir motorla ayni yerde (8000) olmali."""

    def test_sayilar_motor_betikleriyle_ayni(self):
        ps = betik_sayilari("uret.ps1", r"^\$(\w+) = (\d+)\b")
        sh = betik_sayilari("uret.sh", r"^([A-Z_0-9]+)=(\d+)\b")
        p = srv.profiller
        self.assertEqual((p.KUCUK_KART_MIB, p.KUCUK_KART_MIB), (ps["KucukKartMiB"], sh["KUCUK_KART_MIB"]))
        self.assertEqual(p.kare_sinirlari(ps["KucukKartMiB"] - 1), {"metin": ps["KareSabit"], "ilk": ps["KareInit"], "son": ps["KareEnd4GB"]})
        self.assertEqual(p.kare_sinirlari(ps["KucukKartMiB"]), {"metin": ps["KareTavan8GB"], "ilk": ps["KareInit8GB"], "son": ps["KareInit"]})
        self.assertEqual((sh["KARE_END_4GB"], sh["KARE_INIT"]), (ps["KareEnd4GB"], ps["KareInit"]))

    def test_son_kareli_video_8188_mib_kartta_192_kare(self):
        for vram, sinir in ((8188, 192), (8151, 192), (7999, 175), (0, 175)):
            with self.subTest(vram=vram), FilmStudyosu(vram=vram) as s:
                istek = {"prompt": "Deniz", "frames": 192, "end_img": "girdi/yok.png", "init_img": ""}
                beklenen = "tavan 175" if sinir == 175 else "Son kare görseli bulunamadı"      # siniri gecen istek gorseli arar
                kod, y = s.post("/api/generate", istek)
                self.assertEqual(kod, 400)
                self.assertIn(beklenen, y["error"])
                ok, _, hata = srv.start_generation_job("Deniz", frames=192, end_img="girdi/yok.png")
                self.assertFalse(ok)
                self.assertIn(beklenen, hata)
                with mock.patch.object(srv, "get_gpu_info", return_value={"vram_total": vram, "vram_total_mb": vram}):
                    self.assertEqual(s.get("/api/status")[1]["max_frames"]["end_img"], sinir)


class NvencSinamasi(unittest.TestCase):
    """ffmpeg h264_nvenc'i her bilgisayarda listeler; calistigi ancak bir kare kodlanarak anlasilir."""

    def setUp(self):
        y = mock.patch.object(PP, "_NVENC_CACHE", {})
        y.start()
        self.addCleanup(y.stop)

    def test_gercek_kare_kodlanir_ve_sonuc_saklanir(self):
        for kod, sonuc in ((1, False), (0, True)):
            with self.subTest(kod=kod), mock.patch.object(PP, "_NVENC_CACHE", {}), \
                    mock.patch.object(PP.subprocess, "run", return_value=subprocess.CompletedProcess([], kod)) as calis:
                self.assertEqual([PP.has_nvenc("ffmpeg"), PP.has_nvenc("ffmpeg")], [sonuc, sonuc])
                calis.assert_called_once()
                komut = calis.call_args.args[0]
                self.assertNotIn("-encoders", komut)
                self.assertEqual(komut[komut.index("-c:v") + 1], "h264_nvenc")
                self.assertEqual(komut[komut.index("-frames:v") + 1], "1")

    def test_kart_doluyken_alinan_hayir_kalici_degil(self):
        with mock.patch.object(PP.subprocess, "run", side_effect=[subprocess.CompletedProcess([], 1), subprocess.CompletedProcess([], 0)]):
            self.assertFalse(PP.has_nvenc("ffmpeg"))
            with mock.patch.object(PP, "_NVENC_YOK_SN", 0.0):
                self.assertTrue(PP.has_nvenc("ffmpeg"))

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg gerekli")
    def test_duzenlenen_video_nvenc_olmasa_da_kaydedilir(self):
        with tempfile.TemporaryDirectory() as td:
            kok = Path(td)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=320x192:d=1:r=24", str(kok / "a.mp4")], check=True)
            ok, yol, hata = srv.media_editor.edit_media_video("ffmpeg", kok / "a.mp4", kok / "b.mp4", 1.0, False, PP.has_nvenc("ffmpeg"), speed=1.5)
            self.assertTrue(ok, hata)
            self.assertGreater(yol.stat().st_size, 200)


class SuresiDolanRife(unittest.TestCase):
    def test_surec_kapatilir(self):
        """Zaman asiminda surec acik kaliyordu: karti ve gecici klasoru tutar."""
        surecler, gercek = [], subprocess.Popen

        def uyuyan(*_a, **k):
            p = gercek([sys.executable, "-c", "import time; time.sleep(60)"], **k)
            asil = p.communicate
            p.communicate = lambda timeout=None: asil(timeout=0.2 if timeout else None)
            surecler.append(p)
            return p

        def ayir(komut, **_):                 # kareler ayrilmis gibi
            for n in range(1, 4):
                Path(komut[-1].replace("%08d", f"{n:08d}")).write_bytes(b"x")
            return subprocess.CompletedProcess(komut, 0)

        with mock.patch.object(PP, "find_rife_paths", return_value=(Path("rife"), Path("model"))), \
                mock.patch.object(PP.subprocess, "run", side_effect=ayir), mock.patch.object(PP.subprocess, "Popen", side_effect=uyuyan):
            ok, _, hata = PP.run_rife_gpu(Path("."), "ffmpeg", Path("a.mp4"), Path("b.mp4"), 60, 24, 1, False, [])
        self.assertFalse(ok)
        self.assertIn("60 dakikada bitmedi", hata)
        self.assertIsNotNone(surecler[0].poll(), "surec calismaya devam ediyor")


class MesgulKart(unittest.TestCase):
    def setUp(self):
        self.s = FilmStudyosu()
        self.s.__enter__()
        self.addCleanup(self.s.__exit__)
        y = mock.patch.object(srv, "_postprocess_tasks", {})
        y.start()
        self.addCleanup(y.stop)

    def test_yarida_kalan_iyilestirme_karti_mesgul_birakmaz(self):
        """Disk dolunca ya da sure asilinca is parcacigi oluyor, gorev "running" kaliyor, kart hic bosalmiyordu."""
        (self.s.kok / "runs" / "a.mp4").write_bytes(b"x" * 64)
        with mock.patch.object(srv, "enhance_video", side_effect=OSError(28, "No space left on device")), mock.patch("builtins.print"):
            kod, y = self.s.post("/api/fps_boost", {"video_path": "runs/a.mp4", "mode": "rife", "target_fps": 60, "async": True})
            self.assertEqual(kod, 200, y)
            d = self.s.bekle(lambda: (g := self.s.get(f"/api/postprocess_status?task_id={y['task_id']}")[1])["status"] != "running" and g)
        self.assertEqual((d["status"], d["error"]), ("error", "İşlem yarıda kaldı. Diskte yer kalmadı. Yer açıp yeniden deneyin."))
        self.assertIsNone(srv.surec.mesgul_bilgisi())

    def test_sonucu_beklenen_iyilestirme_de_karti_tutar(self):
        """async verilmeyen istek kayda girmiyordu: kuyruk ayni anda ikinci bir isi karta veriyordu."""
        (self.s.kok / "runs" / "a.mp4").write_bytes(b"x" * 64)
        gorulen = []

        def iyilestir(*_a, **_k):
            gorulen.append((srv.surec.mesgul_bilgisi() or {}).get("tur"))
            return False, None, "olmadi"
        with mock.patch.object(srv, "enhance_video", side_effect=iyilestir):
            self.s.post("/api/fps_boost", {"video_path": "runs/a.mp4", "mode": "rife"})
            self.s.post("/api/fps_boost", {"video_path": "runs/a.mp4", "mode": "blend"})
            self.s.post("/api/enhance_video", {"video_path": "runs/a.mp4", "ai_upscale": True, "target_fps": 24})
        self.assertEqual(gorulen, ["sonislem", None, "sonislem"])
        self.assertEqual(srv._postprocess_tasks, {})

    def test_iyilestirme_surerken_onay_yeni_cekim_baslatmaz(self):
        """Film onay beklerken kart bostur, RIFE baslayabilir; o surerken verilen onay ikinci isi karta bindiriyordu."""
        fid = self.s.post("/api/film/start", senaryo_govdesi(("Rihtim", "Halat"), approval_mode=True))[1]["film_id"]
        self.s.durum_olana_kadar(fid, durum="onay_bekliyor", bekleyen_sahne=1)
        srv._postprocess_tasks["pp_1"] = {"status": "running", "uses_gpu": True}
        for eylem in ("approve", "retry"):
            kod, y = self.s.post("/api/film/action", {"film_id": fid, "action": eylem})
            self.assertEqual((kod, "video iyileştirme sürüyor" in y["error"]), (409, True), y)
        srv._postprocess_tasks.clear()
        self.assertEqual(self.s.post("/api/film/action", {"film_id": fid, "action": "approve"})[0], 200)
        self.s.durum_olana_kadar(fid, durum="onay_bekliyor", bekleyen_sahne=2)
        srv._postprocess_tasks["pp_1"] = {"status": "running", "uses_gpu": True}
        self.assertEqual(self.s.post("/api/film/action", {"film_id": fid, "action": "approve"})[0], 200)     # son sahne: cekim yok
        srv._postprocess_tasks.clear()
        self.assertEqual(self.s.bitene_kadar(fid)["durum"], "tamamlandi")

    def test_dil_modeli_karttayken_uretim_baslamaz(self):
        """llama-cli modeli ekran kartina yukler (-ngl 99). Tersi zaten engelliydi: uretim surerken dil modeli baslamiyordu."""
        yaziyor, bitir = threading.Event(), threading.Event()
        self.addCleanup(bitir.set)

        def yazan(*_a, **_k):
            yaziyor.set()
            bitir.wait(20)
            return {"success": True, "text": "a ship leaves the harbour"}

        def yazdir():
            yaziyor.clear()
            bitir.clear()
            t = threading.Thread(target=self.s.post, args=("/api/prompt/enhance", {"prompt": "gemi"}), daemon=True)
            t.start()
            self.assertTrue(yaziyor.wait(20))
            return t
        fid = self.s.post("/api/film/start", senaryo_govdesi(("Rihtim", "Halat"), approval_mode=True))[1]["film_id"]
        self.s.durum_olana_kadar(fid, durum="onay_bekliyor", bekleyen_sahne=1)
        sid = self.s.post("/api/series/create", {"title": "Fener"})[1]["series"]["series_id"]
        self.s.post("/api/series/update", {"series_id": sid, "add_episode": True})
        with mock.patch.object(srv.surec.llm_bridge, "run_qwen_cli", yazan):
            t = yazdir()                                        # film onay beklerken yardim alinabilir
            for eylem in ("approve", "retry"):
                kod, y = self.s.post("/api/film/action", {"film_id": fid, "action": eylem})
                self.assertEqual((kod, "metin yazımı sürüyor" in y["error"]), (409, True), y)
            bitir.set()
            t.join(20)
            self.assertEqual(self.s.post("/api/film/action", {"film_id": fid, "action": "stitch"})[0], 200)
            self.s.bitene_kadar(fid)
            self.s.bos_olana_kadar()
            t = yazdir()
            self.assertEqual(self.s.get("/api/status")[1]["mesgul"]["tur"], "istem")
            for yol, govde in (("/api/generate", {"prompt": "a", "frames": 56}), ("/api/film/start", senaryo_govdesi(("Rihtim",))),
                               ("/api/series/episode/delete", {"series_id": sid, "episode_no": 1})):
                kod, y = self.s.post(yol, govde)
                self.assertEqual((kod, "metin yazımı sürüyor" in y["error"]), (409, True), (yol, y))
            self.assertFalse(srv._is_gpu_busy_for_llm())        # iki metin istegi eskisi gibi birlikte calisabilir
            bitir.set()
            t.join(20)
        self.assertIsNone(srv.surec.mesgul_bilgisi())
        self.assertEqual(self.s.post("/api/series/episode/delete", {"series_id": sid, "episode_no": 1})[0], 200)

    def test_uretim_surerken_dizideki_ceviri_dil_modelini_baslatmaz(self):
        """Karakter kaydetmek, ilk kare istemek ve cevirmek denetimsizdi: model, suren videonun bellegine yukleniyordu."""
        sid = self.s.post("/api/series/create", {"title": "Fener"})[1]["series"]["series_id"]
        self.s.post("/api/series/update", {"series_id": sid, "episode_no": 1, "scenes": [{"name": "S1", "prompt": "Gemi yanaşır"}]})
        cevir = ("/api/series/translate_prompt", {"series_id": sid, "text": "Gemi yanaşır"})
        kadro = ("/api/series/cast", {"series_id": sid, "name": "Deniz", "kind": "character", "description_tr": "uzun boylu, kır saçlı"})
        kare = ("/api/series/episode/storyboard", {"series_id": sid, "episode_no": 1, "scene_no": 1})
        yazar = mock.Mock(return_value={"success": True, "text": "in English"})
        self.assertTrue(srv.surec.mesgul_al("tekil", "", "is_1"))
        self.addCleanup(srv.surec.mesgul_birak, "is_1")
        with mock.patch.object(srv.surec.llm_bridge, "run_qwen_cli", yazar):
            for yol, govde in (cevir, kare):
                kod, y = self.s.post(yol, govde)
                self.assertEqual((kod, "bir üretim sürüyor" in y["error"]), (409, True), (yol, y))
            self.assertEqual(self.s.post(cevir[0], {**cevir[1], "text": "a ship"})[0], 200)       # cevrilecek bir sey yok
            self.assertEqual(self.s.post(*kadro)[1]["series"]["cast"][0]["identity_en"], "uzun boylu, kır saçlı")
            yazar.assert_not_called()
            srv.surec.mesgul_birak("is_1")
            self.assertEqual(self.s.post(*cevir)[1]["english_text"], "in English")
            self.assertEqual(self.s.post(*kadro)[1]["series"]["cast"][0]["identity_en"], "in English")

    def test_durum_yaniti_karti_tutan_isi_soyler(self):
        self.assertIsNone(self.s.get("/api/status")[1]["mesgul"])
        self.assertTrue(srv.surec.mesgul_al("dizi_sesi", "Fener - Gece", "ses_x"))
        self.addCleanup(srv.surec.mesgul_birak, "ses_x")
        self.assertEqual(self.s.get("/api/status")[1]["mesgul"], {"tur": "dizi_sesi", "ad": "Fener - Gece", "kimlik": "ses_x"})
        m = mcp_modulu()
        with mock.patch.object(m, "_get", side_effect=lambda yol: self.s.get(yol)[1]):
            self.assertTrue(m._studio_gpu_busy())        # MCP dudak senkronu seslendirmeyle ust uste binmesin
            srv.surec.mesgul_birak("ses_x")
            self.assertFalse(m._studio_gpu_busy())

    def test_hepsini_durdur_hiz_olcumunu_ve_seslendirmeyi_de_durdurur(self):
        hiz, ses = srv.hiz_olcumu, srv.series_routes.series_voice_job
        hiz._is["dur"] = threading.Event()
        self.assertIsNotNone(srv.surec.mesgulken_calistir("hiz_olcumu", "", hiz.KIMLIK, lambda: hiz._is["dur"].wait(20)))
        kod, y = self.s.post("/api/cancel_all", {})
        self.assertEqual((kod, y["stopped_speed_test"], y["stopped_voice"], y["stopped_job"]), (200, True, False, False), y)
        self.assertEqual(y["message"], "İptal edildi: kart hız ölçümü")
        self.s.bos_olana_kadar()

        suren = mock.Mock(iptal=threading.Event())
        with mock.patch.dict(ses.ETKIN, {"film_x": suren}):
            y = self.s.post("/api/cancel_all", {})[1]
        self.assertTrue(suren.iptal.is_set())
        self.assertEqual((y["stopped_voice"], y["stopped_still"], y["message"]), (True, 0, "İptal edildi: bölüm seslendirme"))
        y = self.s.post("/api/cancel_all", {})[1]        # eski alanlar yerinde
        self.assertEqual((y["success"], y["stopped_still"], y["stopped_job"], y["stopped_film"], y["cleared_queue"]), (True, 0, False, False, 0))


class EskiSurumFilmi(FilmTestTabani):
    """Onceki surumun yaptigi filmler: cekim.json yok, onayda degistirilen istem yalniz istem.txt'de."""

    def eski_film(self) -> Path:
        _, _, film = self.uret("film_eski", ornek_senaryo(3))
        for n in (1, 2):
            (film / f"sahne_{n}" / "cekim.json").unlink()
            for kare in (film / f"sahne_{n}").glob("ilk_kare.*"):
                kare.unlink()
        shutil.rmtree(film / "sahne_3")
        shutil.rmtree(film / "surumler")
        (film / "sahne_1" / "istem.txt").write_text("Kullanicinin onayda yazdigi istem", encoding="utf-8")
        return film

    def senaryo(self, film: Path) -> dict:
        return fc.json_oku(film / "senaryo.json")

    def hazirlar(self, film: Path) -> list[bool]:
        senaryo, sonuc, onceki = self.senaryo(film), [], None
        for n in (1, 2, 3):
            kunye = fc.etkin_kunye(film, n, senaryo)
            sonuc.append(fc.sahne_guncel(senaryo, n, kunye, onceki))
            onceki = kunye
        return sonuc

    def test_onayda_degistirilen_sahneler_surdurunce_yeniden_cekilmez(self):
        """Begenilmeyip degistirilen sahne ile ondan devam eden sahne, reddedilen istemle yeniden cekiliyordu."""
        film = self.eski_film()
        self.assertEqual(self.hazirlar(film), [True, True, False])
        videolar = [self.video(film, n) for n in (1, 2)]
        ok, motor, _ = self.uret("film_eski", self.senaryo(film))        # "Devam et"
        self.assertTrue(ok, self.hata)
        self.assertEqual([Path(c["Cikti"]).parent.name for c in motor.cekimler], ["sahne_3"])
        self.assertEqual([self.video(film, n) for n in (1, 2)], videolar)
        self.assertEqual(self.hazirlar(film), [True] * 3)
        s1 = self.senaryo(film)["sahneler"][0]
        self.assertEqual((s1["istem"], s1["ozgun_istem"]), ("Kullanicinin onayda yazdigi istem", "Fener, bolum 1"))
        _, motor, _ = self.uret("film_eski", ornek_senaryo(3))           # dizi bolumu: senaryo bolumden yeniden kurulur
        self.assertEqual(motor.cekimler, [])

    def test_simdi_degistirilen_istem_eskisine_donmez(self):
        film = self.eski_film()
        yeni = ornek_senaryo(3)
        yeni["sahneler"][0]["istem"] = "Bolumde simdi yazilan istem"
        def dur(_sira, _p):
            (film / "DUR").write_text("DUR", encoding="ascii")
        self.uret("film_eski", yeni, sonuclar=["cokme"], cekerken=dur)   # ilk sahne cekilemeden durduruldu
        (film / "DUR").unlink()
        self.assertEqual(self.hazirlar(film)[0], False)
        _, motor, _ = self.uret("film_eski", self.senaryo(film))
        self.assertEqual(len(motor.cekimler), 3)
        self.assertEqual((film / "sahne_1" / "istem.txt").read_text(encoding="utf-8"), "Bolumde simdi yazilan istem")


class SahneKlasorleri(FilmTestTabani):
    def test_elle_kopyalanmis_sahne_klasoru_yeni_filmi_durdurmaz(self):
        """Gezgin'de alinan "sahne_2 - Kopya" yedegi hazir cekim sayilinca film ValueError ile duruyordu."""
        _, _, film = self.uret("film_1", ornek_senaryo(3))
        (film / "sahne_2").rename(film / "sahne_2 - Kopya")
        ok, motor, _ = self.uret("film_2", ornek_senaryo(3))
        self.assertTrue(ok, self.hata)
        self.assertEqual([Path(c["Cikti"]).parent.name for c in motor.cekimler], ["sahne_2"])
        self.assertTrue((film / "sahne_2 - Kopya" / "video.avi").is_file())


    def test_durdururken_kapanan_motor_cekim_hatasi_sayilmaz(self):
        """"Hepsini durdur" uret.ps1'i kapatir (kod 1); film "durduruldu" yerine "cekilemedi" diye bitebiliyordu."""
        def dur(_sira, p):
            (self.kok / "DUR").write_text("DUR", encoding="ascii")
        ok, motor, film = self.uret("film_1", ornek_senaryo(2), sonuclar=["cokme"], cekerken=dur)
        (self.kok / "DUR").unlink()
        self.assertEqual((ok, len(motor.cekimler), self.durum(film)["durum"], self.durum(film).get("hata")), (False, 1, "durduruldu", None))


class DurumYoklamalari(unittest.TestCase):
    def test_durum_sorulari_ayni_yoklamayi_paylasir(self):
        """/api/status her soruldugunda nvidia-smi iki kez, cv2 yukleyen bir Python bir kez aciliyordu."""
        t, sayac = srv.telemetri, {}

        def calistir(komut, **_):
            sayac[komut[0]] = sayac.get(komut[0], 0) + 1
            return types.SimpleNamespace(returncode=0 if komut[0] == "nvidia-smi" else 1, stdout="RTX, 100, 8192, 8.6, 560, 3, 1", stderr="")
        with mock.patch.object(t, "_yoklamalar", {}), mock.patch.object(t.subprocess, "run", calistir), \
                mock.patch.object(t.time, "monotonic", return_value=1000.0) as saat, mock.patch.dict(os.environ, VT_PYTHON="py"):
            for _ in range(5):
                self.assertEqual(srv.get_gpu_info()["vram_total"], 8192)
                self.assertFalse(srv.get_gate_ready()[0])
            self.assertEqual(sayac, {"nvidia-smi": 1, "py": 1})
            saat.return_value = 1011.0      # paket bu arada kurulmus olabilir
            srv.get_gpu_info()
            srv.get_gate_ready()
            self.assertEqual(sayac, {"nvidia-smi": 2, "py": 2})


class KuyrukDosyasi(unittest.TestCase):
    def test_okunamayan_kuyrugun_kopyasi_kalir(self):
        """Yarida kesilmis queue.json okunamayinca ilk kayit bos listeyi ustune yaziyor, bekleyen istemler gidiyordu."""
        kayit = [{"queue_id": f"q{i}", "status": "pending", "prompt": f"Istem {i}"} for i in range(3)]
        tam = json.dumps(kayit, ensure_ascii=False)
        for ad, icerik, kalan in (("yarim", tam[:-9], 0), ("satiri bozuk", json.dumps([*kayit, None]), 3), ("BOM", tam, 3)):
            with self.subTest(ad), FilmStudyosu() as s, mock.patch("builtins.print"):
                srv.QUEUE_FILE.write_text(icerik, encoding="utf-8-sig" if ad == "BOM" else "utf-8")
                srv.load_queue_from_disk()
                srv.save_queue_to_disk()
                self.assertEqual((len(srv._job_queue), len(json.loads(srv.QUEUE_FILE.read_text(encoding="utf-8")))), (kalan, kalan))
                sakli = [p.read_text(encoding="utf-8") for p in (s.kok / "runs").glob("queue_okunamadi_*.json")]
                self.assertEqual(sakli, [] if ad == "BOM" else [icerik])
                srv._job_queue = []


class GaleriKopyalari(unittest.TestCase):
    def test_eski_filmin_akici_kopyasi_yeni_filme_yazilmaz(self):
        """Sahne yeniden cekilince film yenilenir; onceki filmden yapilmis 60 fps kopya yeni filmin sanilirdi."""
        with FilmStudyosu() as s, mock.patch.object(srv.rota_galeri.gb, "onbellekli", return_value={"kare": 10}):
            film, kopya = s.kok / "f_birlesik.mp4", s.kok / "f_birlesik_60fps.mp4"
            film.write_bytes(b"x")
            kopya.write_bytes(b"x")
            with mock.patch.object(srv.rota_galeri, "_medya", return_value="/media/x"):
                self.assertEqual([k["fps"] for k in srv.rota_galeri._ek_surumler([kopya], film)], [60])
                os.utime(kopya, (time.time() - 60,) * 2)
                self.assertEqual(srv.rota_galeri._ek_surumler([kopya], film), [])
            self.assertTrue(kopya.is_file())


class SeslendirmeSureci(unittest.TestCase):
    def test_sonuc_yazilamazsa_model_acik_kalmaz(self):
        depo, pidler = srv.series_routes.series_voice_job.series_voice_store, []

        def satir(_):
            raise OSError(28, "No space left on device")
        with self.assertRaises(OSError):
            depo.calistir([sys.executable, "-c", "import time; print('SATIR', flush=True); time.sleep(60)"], satir,
                          threading.Event(), pidler.append, lambda: 900)
        son = time.monotonic() + 5
        while srv.proc_info(pidler[0])[0] and time.monotonic() < son:
            time.sleep(0.05)
        self.assertFalse(srv.proc_info(pidler[0])[0], "ses modeli kartta calismaya devam ediyor")


class DiziKaydi(unittest.TestCase):
    def setUp(self):
        self.kok = Path(tempfile.mkdtemp(prefix="vt_dizi_"))
        self.addCleanup(shutil.rmtree, self.kok, ignore_errors=True)
        self.sm = srv.series_manager
        self.sid = self.sm.create_series(self.kok, title="Fener")["series_id"]

    def test_on_sahneyi_gecen_bolum_son_sahnenin_karesini_devreder(self):
        """Ada gore siralamada sahne_9 en sonda kaliyor, sonraki bolum yanlis kareden basliyordu."""
        filmler = self.kok / "runs" / "film_jobs"
        for n in range(1, 13):                                            # 12: onceki, daha uzun denemeden kalan
            (filmler / "film_1" / f"sahne_{n}").mkdir(parents=True)
            (filmler / "film_1" / f"sahne_{n}" / f"devir_kare_{n}.png").write_bytes(b"x")
        (filmler / "film_1" / "film.mp4").write_bytes(b"x")
        (filmler / "film_1" / "film_durum.json").write_text(json.dumps(
            {"durum": "tamamlandi", "toplam_sahne": 11, "birlesik_film": "runs/film_jobs/film_1/film.mp4"}), encoding="utf-8")
        self.sm.ensure_episode(self.kok, self.sid, 2)
        dizi = self.sm.get_series(self.kok, self.sid)
        dizi["episodes"][0]["film_id"] = "film_1"
        self.sm.save_series(self.kok, dizi)
        dizi = self.sm.sync_episode_film_completion(self.kok, self.sid, 1, filmler, self.kok)
        son = "runs/film_jobs/film_1/sahne_11/devir_kare_11.png"
        self.assertEqual((dizi["episodes"][0]["final_frame"], dizi["episodes"][1]["carryover_frame"]), (son, son))

    def test_dosya_o_an_okunuyorsa_kayit_yeniden_denenir(self):
        """Windows, baska bir istegin ya da virus tarayicinin actigi dosyanin yerine yenisini koydurmaz."""
        gercek, deneme = os.replace, []

        def replace(kaynak, hedef):
            deneme.append(hedef)
            if len(deneme) < 3:
                raise PermissionError(13, "Access is denied")
            gercek(kaynak, hedef)
        with mock.patch.object(self.sm.os, "replace", side_effect=replace):
            self.sm.update_series_meta(self.kok, self.sid, {"title": "Halat"})
        self.assertEqual(self.sm.get_series(self.kok, self.sid)["title"], "Halat")
        self.assertEqual([p.name for p in (self.kok / self.sid).glob(".tmp_*")], [])


class AltSurecler(unittest.TestCase):
    def test_turkce_yollu_cikti_okunurken_cokmez(self):
        """Kodlama verilmezse Windows cp1254 ile katı okur: "Masaüstü" yolu ya da "ş" harfi okuma sırasında hata verir."""
        eksik = []
        for yol in [*(KOK / "studio").rglob("*.py"), *(KOK / "scripts").glob("film_*.py"), KOK / "scripts" / "otomatik_film.py"]:
            for cagri in (d for d in ast.walk(ast.parse(yol.read_text(encoding="utf-8"))) if isinstance(d, ast.Call)):
                adlar = {k.arg for k in cagri.keywords}
                if "text" in adlar and getattr(cagri.func, "attr", "") in ("run", "Popen") and not {"encoding", "errors"} <= adlar:
                    eksik.append(f"{yol.relative_to(KOK)}:{cagri.lineno}")
        self.assertEqual(eksik, [])


class KartKilidi(unittest.TestCase):
    """runs/gpu.kilit ve sahipsiz sd-cli: elektrik kesintisi ve baska programlar."""

    def setUp(self):
        s = FilmStudyosu()
        s.__enter__()
        self.addCleanup(s.__exit__)

    def test_kesintiden_kalan_kilit_numarayi_alan_programla_gecerli_olmaz(self):
        kilit, dun = srv.GPU_LOCK_FILE, time.time() - 86400
        for acilis, mesgul in ((time.time() - 600, False), (dun - 3, True)):
            kilit.write_text("4321\n", encoding="ascii")
            os.utime(kilit, (dun, dun))
            with self.subTest(mesgul=mesgul), mock.patch.object(srv, "proc_info", return_value=(True, int((acilis + 11644473600) * 1e7))):
                self.assertEqual(bool(srv.surec.mesgul_bilgisi()), mesgul)
                self.assertEqual(kilit.exists(), mesgul)
        kilit.unlink()

    def test_bitmis_is_numarasini_alan_programla_yeniden_calisir_gorunmez(self):
        """job.json'da baslangic saati (ctime) yoksa numara tek basina yetmez: "Hepsini durdur" o programi kapatirdi."""
        jid, saat = "20260101-120000-abcdef", 133_000_000_000_000_000
        d = srv.JOBS_DIR / jid
        d.mkdir(parents=True)
        (d / "video.avi").write_bytes(b"RIFF")
        for ctime, simdiki, bitti, calisiyor in ((None, saat, True, False), (0, 0, True, False), (None, saat, False, True),
                                                 (saat, saat, True, True), (saat, saat + 1, False, False)):
            meta = {"id": jid, "pid": 4321, "ctime": ctime}
            (d / "job.json").write_text(json.dumps(meta), encoding="utf-8")
            (d / "exit.txt").unlink(missing_ok=True)
            if bitti:
                (d / "exit.txt").write_text("0", encoding="utf-8")
            with self.subTest(ctime=ctime, bitti=bitti), mock.patch.object(srv, "proc_info", return_value=(True, simdiki)):
                self.assertEqual(srv.is_process_alive(meta), calisiyor)
                self.assertEqual(bool(srv.get_active_job()), calisiyor)
                if bitti and not calisiyor:
                    self.assertEqual(srv.get_job_state(meta), "done")

    def test_yalniz_bu_kopyanin_motoru_kapatilir(self):
        """sd-cli herkesin kullandigi bir program: ikinci bir Studio kopyasi da ayni anda uretiyor olabilir."""
        isler, kapatilan = srv.isler, []
        yollar = {10: str(srv.ROOT / "engine" / "bin" / "sd-cli.exe"), 20: "/baska/VideoTurko/engine/bin/sd-cli.exe", 30: ""}

        def kos(komut, **_):
            if komut[0] == "taskkill":
                kapatilan.append(int(komut[-1]))
            return mock.Mock(stdout="".join(f'"sd-cli.exe","{pid}","Console","1","5.120 K"\r\n' for pid in yollar))
        with mock.patch.object(isler.subprocess, "run", kos), mock.patch.object(isler, "_program_yolu", side_effect=yollar.get):
            self.assertEqual(isler._artik_motorlari_kapat(), 1)
        self.assertEqual(kapatilan, [10])


class KapiOlculeri(unittest.TestCase):
    def test_reddedilen_videonun_olculeri_baska_videodan_gelmez(self):
        """/api/job eskiden runs/olaylar.txt'deki ilk sonucu (en eski videoyu) gosteriyordu: ret satirini tanimiyordu."""
        t = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, t, ignore_errors=True)
        pafta = "pafta=C:\\VT\\runs\\studio_jobs\\{}\\pafta_video.png"
        (t / "olaylar.txt").write_text(
            "10:00:00 | DOKU_NORM (bilgi, kapi degil): video.avi kare=209 ham=9.1 doku=99.0 N=0.990 ilkCeyrek=0.1\n"
            f"10:00:01 | KAPI GECTI: kare=209 gurultu=0.33 orta_akis=2.75 {pafta.format('eski')}\n"
            f"11:00:00 | KAPI GECTI: kare=56 gurultu=0.61 orta_akis=1.5 {pafta.format('gunluksuz')}\n", encoding="utf-8")
        gunluk = ["uret: 56 kare, 640x384, 1 asama", "DOKU_NORM (bilgi, kapi degil): video.avi kare=56 ham=1.2 doku=14.0 N=0.071 ilkCeyrek=0.1"]
        ret = [f"KAPI RED: kare=56 (beklenen 56) gurultu=1.83 (<=1,5) orta_akis=0.41 (>0,05); gonderim gitmez; {pafta.format('ret')}",
               "KAPI RED: [VT-E-KAPI-RED] klip kabul edilmez, karar kullanicinindir"]
        with mock.patch.object(srv, "OLAYLAR_FILE", t / "olaylar.txt"):
            for klasor, satirlar, beklenen in (("ret", gunluk + ret, ("RED", 1.83, 0.41, 0.071)), ("suren", gunluk[:1], (None,) * 4),
                                               ("gunluksuz", [], ("GECTI", 0.61, 1.5, None))):
                r = srv.parse_progress_and_gate(t / "studio_jobs" / klasor, satirlar)
                with self.subTest(klasor):
                    self.assertEqual(tuple(r[a] for a in ("gate_status", "gate_noise", "gate_flow", "gate_texture")), beklenen)


class McpAraclari(unittest.TestCase):
    def test_yeni_araclar_rotalarin_bekledigini_yollar(self):
        m = mcp_modulu()
        with FilmStudyosu() as s:
            with mock.patch.object(m, "_api", side_effect=lambda yontem, yol, body=None, query=None, timeout=0: (
                    s.post(yol, body) if yontem == "POST" else s.get(f"{yol}?film_id={(query or {}).get('film_id', '')}"))[1]):
                film_id = s.film_uret(("Rihtim", "Halat"))
                y = m.film_retake(film_id, 2, seed=777)
                self.assertTrue(y.get("success"), y)
                s.bitene_kadar(film_id)
                cekimler = m.film_takes(film_id)["sahneler"][1]["cekimler"]
                self.assertEqual(sorted((c["no"], c["tohum"], c["etkin"]) for c in cekimler), [(1, 42, False), (2, 777, True)])
                y = m.film_take_select(film_id, 2, 1)
                self.assertTrue(y.get("success"), y)
                s.bitene_kadar(film_id)
                self.assertEqual([c["no"] for c in m.film_takes(film_id)["sahneler"][1]["cekimler"] if c["etkin"]], [1])
            with mock.patch.object(m, "_post", side_effect=lambda yol, govde, timeout=0: (yol, govde)):
                self.assertEqual(m.stitch_clips(["a", "b"], gecis="erime"), ("/api/stitch_clips", {"clips": ["a", "b"], "ses_esitle": True, "gecis": "erime"}))
                self.assertEqual(m.film_action("f", "retry", seed=0)[1], {"film_id": "f", "action": "retry", "seed": 0})


if __name__ == "__main__":
    unittest.main()
