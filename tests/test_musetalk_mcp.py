"""test_musetalk_mcp.py: mcp/musetalk_runner.py. Kurulum gecici bir kokte taklit edilir; MuseTalk calistirilmaz.
Calistiricinin gercek sureclerle denemesi test_dizi_ses.py dosyasindadir."""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent


def _load_runner():
    spec = importlib.util.spec_from_file_location("vt_mt_test", ROOT / "mcp" / "musetalk_runner.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestMuseTalkMCP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runner = _load_runner()
        bitmis = subprocess.Popen([sys.executable, "-c", ""])
        bitmis.wait()
        cls.olu_pid, cls.canli_pid = bitmis.pid, os.getppid()

    def setUp(self):
        gecici = tempfile.TemporaryDirectory(prefix="vt_musetalk_")
        self.addCleanup(gecici.cleanup)
        self.kok = Path(gecici.name)
        _, py, self.modeller, self.isler = self.runner._dirs(self.kok)
        ffmpeg = self.kok / "engine" / "bin" / ("ffmpeg.exe" if self.runner.IS_WIN else "ffmpeg")
        self.video, self.ses = self.kok / "runs" / "a.mp4", self.kok / "girdi" / "a.wav"
        for dosya in (py, ffmpeg, self.video, self.ses, *(self.modeller / m for m in self.runner.REQUIRED_MODELS)):
            dosya.parent.mkdir(parents=True, exist_ok=True)
            dosya.write_bytes(b"x")

    def _baslat(self) -> dict:
        return self.runner.start_task(self.kok, [{"video_path": str(self.video), "audio_path": str(self.ses)}], Path, lambda: False, None)

    def test_status_reports_all_11_models_and_venv(self):
        st = self.runner.check_status(self.kok, active_studio_busy=False)
        self.assertTrue(st["venv_ready"])
        self.assertTrue(st["models_ready"])
        self.assertEqual(len(st["models"]), 11)
        self.assertTrue(st["ready"])
        self.assertIn("capabilities", st)

    def test_missing_model_is_reported(self):
        (self.modeller / "whisper/config.json").unlink()
        st = self.runner.check_status(self.kok)
        self.assertFalse(st["ready"])
        self.assertEqual([ad for ad, m in st["models"].items() if not m["ready"]], ["whisper/config.json"])
        self.assertEqual(self._baslat(), {"error": "eksik MuseTalk modeli: whisper/config.json"})

    def test_validate_params_bounds(self):
        self.assertIsNone(self.runner.validate_params())
        self.assertIsNotNone(self.runner.validate_params(bbox_shift=99))
        self.assertIsNotNone(self.runner.validate_params(parsing_mode="bad"))
        self.assertIsNotNone(self.runner.validate_params(batch_size=0))
        self.assertIsNotNone(self.runner.validate_params(version="v99"))
        self.assertIsNotNone(self.runner.validate_params(fps=True))

    def test_start_task_rejects_outside_paths_and_bad_batch(self):
        def _only_runs_or_girdi(v):
            p = (self.kok / v).resolve() if not Path(v).is_absolute() else Path(v).resolve()
            for allowed in (self.kok / "runs", self.kok / "girdi"):
                try:
                    p.relative_to(allowed.resolve())
                    return p if p.is_file() else None
                except ValueError:
                    continue
            return None

        self.assertIn("1..20", self.runner.start_task(self.kok, [], _only_runs_or_girdi, lambda: False, None)["error"])
        for video, ses, alan in (("C:/Windows/win.ini", "girdi/a.wav", "video_path"), ("runs/a.mp4", "girdi/yok.mp3", "audio_path")):
            r = self.runner.start_task(self.kok, [{"video_path": video, "audio_path": ses}], _only_runs_or_girdi, lambda: False, None)
            self.assertIn(f"tasks[0].{alan}", r["error"])

    def test_job_of_another_process_blocks_start(self):
        kayit = self.isler / "lip_1" / "meta.json"
        kayit.parent.mkdir(parents=True)
        for durum, pid, once, surer in (("running", self.canli_pid, 60, True), ("running", self.olu_pid, 60, False),
                                        ("done", self.canli_pid, 60, False), ("running", self.canli_pid, 7 * 3600, False)):
            with self.subTest(durum=durum, once=once, surer=surer):
                kayit.write_text(json.dumps({"state": durum, "pid": pid, "started_ts": time.time() - once}), encoding="utf-8")
                self.assertEqual(self.runner.running_task(self.kok), "lip_1" if surer else "")
                if surer:
                    self.assertEqual(self._baslat(), {"error": "aktif MuseTalk isi zaten calisiyor: lip_1"})

    def test_dead_process_on_turkish_windows(self):
        """tasklist'in Turkce "gorev yok" satiri UTF-8 ya da cp1254 ile cozulemez; surec olu sayilmali, hata vermemeli."""
        gercek = subprocess.run
        for satir, canli in (("BİLGİ: Belirtilen ölçütlere uyan görev çalışmıyor.", False), ("python.exe      42 Console    1    90.000 K", True),
                             ("notepad.exe      42 Console    1    9.000 K", False)):
            betik = f"import sys; sys.stdout.buffer.write({satir.encode('cp857')!r})"

            def tasklist(komut, creationflags=0, **ayar):
                self.assertEqual(komut[0], "tasklist")
                return gercek([sys.executable, "-c", betik], **ayar)

            with self.subTest(satir=satir), mock.patch.object(self.runner, "IS_WIN", True), mock.patch.object(self.runner.subprocess, "run", tasklist):
                self.assertEqual(self.runner._pid_alive(42), canli)

    def test_studio_holds_the_card_while_voicing(self):
        isaret = self.isler / self.runner.STUDIO_HOLD
        self.runner.studio_hold(self.kok, True)
        self.assertFalse(self.runner._held_by_studio(self.kok), "Studio kendi isini engellemez")
        for pid, once, tutar in ((self.canli_pid, 60, True), (self.olu_pid, 60, False), (self.canli_pid, 7 * 3600, False)):
            with self.subTest(once=once, tutar=tutar):
                isaret.write_text(json.dumps({"pid": pid, "started_ts": time.time() - once}), encoding="utf-8")
                self.assertEqual(self.runner._held_by_studio(self.kok), tutar)
                if tutar:
                    self.assertEqual(self._baslat(), {"error": "Studio baska bir GPU uretim isi calistiriyor; bitmesini bekleyin"})
        self.assertEqual(self.runner.list_tasks(self.kok), {"tasks": []})
        self.runner.studio_hold(self.kok, False)
        self.runner.studio_hold(self.kok, False)
        self.assertFalse(isaret.exists())

    def test_iptal_ve_bitis_kaydi_birbirini_bozmaz(self):
        """Isi iptal eden ve bittigini yazan is parcaciklari meta.json'u ayni anda yazar. Windows'ta gorulen hata: ikisi ayni
        gecici dosyayi kullaniyordu; iptal edilen is de sira tutmazsa "failed" gorunuyordu."""
        gorev = self.isler / "lip_iptal"
        gorev.mkdir(parents=True)
        oku = self.runner._read_json
        for _ in range(3):
            surec = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
            self.runner._write_json(gorev / "meta.json", {"state": "running", "pid": surec.pid, "started_ts": time.time()})
            self.runner._active.update(task_id=gorev.name, proc=surec)
            bitis = threading.Thread(target=self.runner._finalize, args=(gorev, surec))
            with mock.patch.object(self.runner, "_read_json", side_effect=lambda yol: (oku(yol), time.sleep(0.05))[0]):
                bitis.start()
                self.assertEqual(self.runner.cancel_task(self.kok, gorev.name)["state"], "cancelled")
                bitis.join()
            meta = oku(gorev / "meta.json")
            self.assertEqual((meta["state"], "exit_code" in meta), ("cancelled", True), meta)

        hatalar = []

        def yaz(no):
            try:
                for i in range(40):
                    self.runner._write_json(gorev / "meta.json", {"no": no, "i": i})
            except OSError as e:
                hatalar.append(e)

        isler = [threading.Thread(target=yaz, args=(no,)) for no in (1, 2)]
        for t in isler:
            t.start()
        for t in isler:
            t.join()
        self.assertEqual(hatalar, [])
        self.assertEqual([p.name for p in gorev.iterdir()], ["meta.json"])

    def test_degistirilmekte_olan_kayit_yok_sayilmaz(self):
        kayit = self.kok / "meta.json"
        self.runner._write_json(kayit, {"state": "running"})
        asil, kalan = Path.read_text, [2]

        def oku(yol, *a, **k):        # Windows: dosya o anda degistiriliyorsa okuma kisa sure reddedilir
            if kalan[0]:
                kalan[0] -= 1
                raise PermissionError(13, "Permission denied")
            return asil(yol, *a, **k)

        with mock.patch.object(Path, "read_text", oku):
            self.assertEqual(self.runner._read_json(kayit), {"state": "running"})

    def test_cli_path_is_relative_only_when_needed(self):
        mt = self.kok / "toolchain" / "MuseTalk"
        duz, turkce = self.kok / "runs" / "a_1.mp4", self.kok / "runs" / "gece yarısı" / "a.mp4"
        self.assertEqual(self.runner._cli_path(duz, mt), str(duz))
        self.assertEqual(self.runner._cli_path(turkce, mt), os.path.join("..", "..", "runs", "gece yarısı", "a.mp4"))


if __name__ == "__main__":
    unittest.main()
