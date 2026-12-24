#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_series_kare_sil.py: Mini Dizi sahne karesi silme (_silinen/'e tasima) ve
guvenli yeniden uretim (once gecici dosya, basariliysa degistir) testleri.
Gercek girdi/ ve runs/ klasorlerine dokunmaz: her test gecici bir klasor kullanir."""

import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from studio import series_manager, series_routes


class _Handler:
    def __init__(self):
        self.status = None
        self.body = None

    def send_json(self, data, status=200):
        self.status, self.body = status, data

    def send_error_json(self, msg, status=400):
        self.status, self.body = status, {"error": msg}


class TestSeriesKareSil(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="vt_test_kare_sil_"))
        self.runs = self.tmp / "runs"
        self.root = self.runs / "series"
        self.root.mkdir(parents=True)
        ser = series_manager.create_series(self.root, "Test Dizi", include_title_card=False)
        self.sid = ser["series_id"]
        scenes = [{"scene_no": i, "name": f"S{i}", "hero_prompt": "a quiet street at night", "prompt": "x"} for i in (1, 2)]
        series_manager.save_episode_draft(self.root, self.sid, 1, scenes=scenes)
        self.ep_dir = self.root / self.sid / "ep_1"
        self.ep_dir.mkdir(parents=True, exist_ok=True)
        self.srv = SimpleNamespace(
            SERIES_DIR=self.root, RUNS_DIR=self.runs, GIRDI_DIR=self.tmp / "girdi", FILM_JOBS_DIR=self.runs / "film_jobs",
            ROOT=self.tmp, resolve_media_path=lambda *a, **k: None,
            surec=SimpleNamespace(mesgul_al=lambda *a, **k: True, mesgul_birak=lambda kimlik: None, mesgul_mesaji=lambda *a: "Ekran kartı meşgul."),
        )
        series_routes._ACTIVE_SB.clear()

    def tearDown(self):
        series_routes._ACTIVE_SB.clear()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _put_hero(self, scene_no=1, data=b"OLD"):
        f = self.ep_dir / f"sb_scene_{scene_no}.png"
        f.write_bytes(data)
        series_manager.set_scene_storyboard_image(self.root, self.sid, 1, scene_no, f"runs/series/{self.sid}/ep_1/{f.name}")
        return f

    def _scene(self, n):
        ser = series_manager.get_series(self.root, self.sid)
        return ser["episodes"][0]["scenes"][n - 1]

    def test_delete_moves_to_trash_and_clears_state(self):
        f = self._put_hero(1)
        h = _Handler()
        series_routes.handle_series_post(h, "/api/series/episode/storyboard/delete",
                                         {"series_id": self.sid, "episode_no": 1, "scene_no": 1}, self.srv)
        self.assertEqual(h.status, 200, h.body)
        self.assertFalse(f.exists())
        trash = list((self.root / self.sid / "_silinen").iterdir())
        self.assertEqual(len(trash), 1)
        self.assertEqual(trash[0].read_bytes(), b"OLD")
        self.assertIn("_silinen/", h.body["moved_to"])
        self.assertEqual(self._scene(1)["hero_image"], "")
        self.assertEqual(self._scene(1)["hero_url"], "")

    def test_delete_end_frame_only(self):
        self._put_hero(1)
        end = self.ep_dir / "sb_scene_1_end.png"
        end.write_bytes(b"END")
        series_manager.set_scene_end_image(self.root, self.sid, 1, 1, f"runs/series/{self.sid}/ep_1/{end.name}")
        h = _Handler()
        series_routes.handle_series_post(h, "/api/series/episode/storyboard/delete",
                                         {"series_id": self.sid, "episode_no": 1, "scene_no": 1, "target": "end"}, self.srv)
        self.assertEqual(h.status, 200, h.body)
        sc = self._scene(1)
        self.assertEqual(sc["end_image"], "")
        self.assertFalse(sc["use_flf"])
        self.assertTrue(sc["hero_image"])  # hero dokunulmadi
        self.assertTrue((self.ep_dir / "sb_scene_1.png").exists())

    def test_delete_refused_while_scene_is_rendering(self):
        f = self._put_hero(1)
        series_routes._ACTIVE_SB.update({"series_id": self.sid, "episode_no": 1, "scene_no": 1, "target": "hero"})
        h = _Handler()
        series_routes.handle_series_post(h, "/api/series/episode/storyboard/delete",
                                         {"series_id": self.sid, "episode_no": 1, "scene_no": 1}, self.srv)
        self.assertEqual(h.status, 409)
        self.assertTrue(f.exists())

    def test_delete_bad_scene_and_unknown_series(self):
        h = _Handler()
        series_routes.handle_series_post(h, "/api/series/episode/storyboard/delete",
                                         {"series_id": self.sid, "episode_no": 1, "scene_no": 9}, self.srv)
        self.assertEqual(h.status, 400)
        h = _Handler()
        series_routes.handle_series_post(h, "/api/series/episode/storyboard/delete",
                                         {"series_id": "yok", "episode_no": 1, "scene_no": 1}, self.srv)
        self.assertEqual(h.status, 404)

    def test_trash_refuses_file_outside_episode(self):
        outside = self.tmp / "baska.png"
        outside.write_bytes(b"X")
        self.assertEqual(series_manager.trash_series_file(self.root, self.sid, 1, outside), "")
        self.assertTrue(outside.exists())

    def test_regenerate_success_replaces_and_keeps_old(self):
        f = self._put_hero(1, b"OLD")

        def fake_render(prompt, out_path, *a, **k):
            Path(out_path).write_bytes(b"NEW")
            return True, None

        h = _Handler()
        with mock.patch.object(series_routes, "_render_still_image", side_effect=fake_render):
            series_routes.handle_series_post(h, "/api/series/episode/storyboard",
                                             {"series_id": self.sid, "episode_no": 1, "scene_no": 1, "engine": "z_image_turbo"}, self.srv)
        self.assertEqual(h.status, 200, h.body)
        self.assertEqual(f.read_bytes(), b"NEW")
        trash = list((self.root / self.sid / "_silinen").iterdir())
        self.assertEqual([t.read_bytes() for t in trash], [b"OLD"])
        self.assertFalse(list(self.ep_dir.glob("*.yeni.png")))
        self.assertTrue(self._scene(1)["hero_image"])
        self.assertEqual(series_routes._ACTIVE_SB, {})

    def test_regenerate_failure_keeps_old(self):
        f = self._put_hero(1, b"OLD")
        h = _Handler()
        with mock.patch.object(series_routes, "_render_still_image", return_value=(False, "motor hatasi")):
            series_routes.handle_series_post(h, "/api/series/episode/storyboard",
                                             {"series_id": self.sid, "episode_no": 1, "scene_no": 1}, self.srv)
        self.assertEqual(h.status, 500)
        self.assertEqual(f.read_bytes(), b"OLD")
        self.assertFalse((self.root / self.sid / "_silinen").exists())
        self.assertEqual(series_routes._ACTIVE_SB, {})

    def test_second_draw_while_busy_gets_409(self):
        series_routes._ACTIVE_SB.update({"series_id": self.sid, "episode_no": 1, "scene_no": 2, "target": "hero"})
        h = _Handler()
        with mock.patch.object(series_routes, "_render_still_image") as r:
            series_routes.handle_series_post(h, "/api/series/episode/storyboard",
                                             {"series_id": self.sid, "episode_no": 1, "scene_no": 1}, self.srv)
            r.assert_not_called()
        self.assertEqual(h.status, 409)

    def test_gpu_lock_error_becomes_409(self):
        h = _Handler()
        with mock.patch.object(series_routes, "_render_still_image",
                               return_value=(False, "[VT-E-KILIT] GPU baska bir uret.ps1 tarafindan kullaniliyor (PID 1).")):
            series_routes.handle_series_post(h, "/api/series/episode/storyboard",
                                             {"series_id": self.sid, "episode_no": 1, "scene_no": 1}, self.srv)
        self.assertEqual(h.status, 409)
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_series_kare_sil.py: Mini Dizi sahne karesi silme (_silinen/'e tasima) ve
guvenli yeniden uretim (once gecici dosya, basariliysa degistir) testleri.
Gercek girdi/ ve runs/ klasorlerine dokunmaz: her test gecici bir klasor kullanir."""

import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from studio import series_manager, series_routes


class _Handler:
    def __init__(self):
        self.status = None
        self.body = None

    def send_json(self, data, status=200):
        self.status, self.body = status, data

    def send_error_json(self, msg, status=400):
        self.status, self.body = status, {"error": msg}


class TestSeriesKareSil(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="vt_test_kare_sil_"))
        self.runs = self.tmp / "runs"
        self.root = self.runs / "series"
        self.root.mkdir(parents=True)
        ser = series_manager.create_series(self.root, "Test Dizi", include_title_card=False)
        self.sid = ser["series_id"]
        scenes = [{"scene_no": i, "name": f"S{i}", "hero_prompt": "a quiet street at night", "prompt": "x"} for i in (1, 2)]
        series_manager.save_episode_draft(self.root, self.sid, 1, scenes=scenes)
        self.ep_dir = self.root / self.sid / "ep_1"
        self.ep_dir.mkdir(parents=True, exist_ok=True)
        self.srv = SimpleNamespace(
            SERIES_DIR=self.root, RUNS_DIR=self.runs, GIRDI_DIR=self.tmp / "girdi", FILM_JOBS_DIR=self.runs / "film_jobs",
            ROOT=self.tmp, resolve_media_path=lambda *a, **k: None,
            surec=SimpleNamespace(mesgul_al=lambda *a, **k: True, mesgul_birak=lambda kimlik: None, mesgul_mesaji=lambda *a: "Ekran kartı meşgul."),
        )
        series_routes._ACTIVE_SB.clear()

    def tearDown(self):
        series_routes._ACTIVE_SB.clear()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _put_hero(self, scene_no=1, data=b"OLD"):
        f = self.ep_dir / f"sb_scene_{scene_no}.png"
        f.write_bytes(data)
        series_manager.set_scene_storyboard_image(self.root, self.sid, 1, scene_no, f"runs/series/{self.sid}/ep_1/{f.name}")
        return f

    def _scene(self, n):
        ser = series_manager.get_series(self.root, self.sid)
        return ser["episodes"][0]["scenes"][n - 1]

    def test_delete_moves_to_trash_and_clears_state(self):
        f = self._put_hero(1)
        h = _Handler()
        series_routes.handle_series_post(h, "/api/series/episode/storyboard/delete",
                                         {"series_id": self.sid, "episode_no": 1, "scene_no": 1}, self.srv)
        self.assertEqual(h.status, 200, h.body)
        self.assertFalse(f.exists())
        trash = list((self.root / self.sid / "_silinen").iterdir())
        self.assertEqual(len(trash), 1)
        self.assertEqual(trash[0].read_bytes(), b"OLD")
        self.assertIn("_silinen/", h.body["moved_to"])
        self.assertEqual(self._scene(1)["hero_image"], "")
        self.assertEqual(self._scene(1)["hero_url"], "")

    def test_delete_end_frame_only(self):
        self._put_hero(1)
        end = self.ep_dir / "sb_scene_1_end.png"
        end.write_bytes(b"END")
        series_manager.set_scene_end_image(self.root, self.sid, 1, 1, f"runs/series/{self.sid}/ep_1/{end.name}")
        h = _Handler()
        series_routes.handle_series_post(h, "/api/series/episode/storyboard/delete",
                                         {"series_id": self.sid, "episode_no": 1, "scene_no": 1, "target": "end"}, self.srv)
        self.assertEqual(h.status, 200, h.body)
        sc = self._scene(1)
        self.assertEqual(sc["end_image"], "")
        self.assertFalse(sc["use_flf"])
        self.assertTrue(sc["hero_image"])  # hero dokunulmadi
        self.assertTrue((self.ep_dir / "sb_scene_1.png").exists())

    def test_delete_refused_while_scene_is_rendering(self):
        f = self._put_hero(1)
        series_routes._ACTIVE_SB.update({"series_id": self.sid, "episode_no": 1, "scene_no": 1, "target": "hero"})
        h = _Handler()
        series_routes.handle_series_post(h, "/api/series/episode/storyboard/delete",
                                         {"series_id": self.sid, "episode_no": 1, "scene_no": 1}, self.srv)
        self.assertEqual(h.status, 409)
        self.assertTrue(f.exists())

    def test_delete_bad_scene_and_unknown_series(self):
        h = _Handler()
        series_routes.handle_series_post(h, "/api/series/episode/storyboard/delete",
                                         {"series_id": self.sid, "episode_no": 1, "scene_no": 9}, self.srv)
        self.assertEqual(h.status, 400)
        h = _Handler()
        series_routes.handle_series_post(h, "/api/series/episode/storyboard/delete",
                                         {"series_id": "yok", "episode_no": 1, "scene_no": 1}, self.srv)
        self.assertEqual(h.status, 404)

    def test_trash_refuses_file_outside_episode(self):
        outside = self.tmp / "baska.png"
        outside.write_bytes(b"X")
        self.assertEqual(series_manager.trash_series_file(self.root, self.sid, 1, outside), "")
        self.assertTrue(outside.exists())

    def test_regenerate_success_replaces_and_keeps_old(self):
        f = self._put_hero(1, b"OLD")

        def fake_render(prompt, out_path, *a, **k):
            Path(out_path).write_bytes(b"NEW")
            return True, None

        h = _Handler()
        with mock.patch.object(series_routes, "_render_still_image", side_effect=fake_render):
            series_routes.handle_series_post(h, "/api/series/episode/storyboard",
                                             {"series_id": self.sid, "episode_no": 1, "scene_no": 1, "engine": "z_image_turbo"}, self.srv)
        self.assertEqual(h.status, 200, h.body)
        self.assertEqual(f.read_bytes(), b"NEW")
        trash = list((self.root / self.sid / "_silinen").iterdir())
        self.assertEqual([t.read_bytes() for t in trash], [b"OLD"])
        self.assertFalse(list(self.ep_dir.glob("*.yeni.png")))
        self.assertTrue(self._scene(1)["hero_image"])
        self.assertEqual(series_routes._ACTIVE_SB, {})

    def test_regenerate_failure_keeps_old(self):
        f = self._put_hero(1, b"OLD")
        h = _Handler()
        with mock.patch.object(series_routes, "_render_still_image", return_value=(False, "motor hatasi")):
            series_routes.handle_series_post(h, "/api/series/episode/storyboard",
                                             {"series_id": self.sid, "episode_no": 1, "scene_no": 1}, self.srv)
        self.assertEqual(h.status, 500)
        self.assertEqual(f.read_bytes(), b"OLD")
        self.assertFalse((self.root / self.sid / "_silinen").exists())
        self.assertEqual(series_routes._ACTIVE_SB, {})

    def test_second_draw_while_busy_gets_409(self):
        series_routes._ACTIVE_SB.update({"series_id": self.sid, "episode_no": 1, "scene_no": 2, "target": "hero"})
        h = _Handler()
        with mock.patch.object(series_routes, "_render_still_image") as r:
            series_routes.handle_series_post(h, "/api/series/episode/storyboard",
                                             {"series_id": self.sid, "episode_no": 1, "scene_no": 1}, self.srv)
            r.assert_not_called()
        self.assertEqual(h.status, 409)

    def test_gpu_lock_error_becomes_409(self):
        h = _Handler()
        with mock.patch.object(series_routes, "_render_still_image",
                               return_value=(False, "[VT-E-KILIT] GPU baska bir uret.ps1 tarafindan kullaniliyor (PID 1).")):
            series_routes.handle_series_post(h, "/api/series/episode/storyboard",
                                             {"series_id": self.sid, "episode_no": 1, "scene_no": 1}, self.srv)
        self.assertEqual(h.status, 409)


class TestSeriesYeniMotorlar(unittest.TestCase):
    """CHG-125: storyboard cizimine qwen_edit_2511 ve realvis_xl motorlari."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="vt_test_sb_motor_"))
        eng = self.tmp / "engine"
        eng.mkdir()
        f = lambda n: self.tmp / n  # noqa: E731
        self.srv = SimpleNamespace(
            get_engine_dir=lambda: eng,
            QWEN_EDIT_DIT=f("2509.gguf"), QWEN_EDIT_2511_DIT=f("2511.gguf"), QWEN_EDIT_VAE=f("vae.st"),
            QWEN_EDIT_LLM=f("llm.gguf"), QWEN_EDIT_MMPROJ=f("mmproj.gguf"),
            REALVIS_CKPT=f("realvis.st"), REALVIS_VAE=f("sdxlvae.st"), REALVIS_NEGATIVE="neg",
            check_qwen_edit_ready=lambda: True, check_qwen_edit_2511_ready=lambda: True, check_realvis_ready=lambda: True,
        )
        self.ref = self.tmp / "ref.png"
        self.ref.write_bytes(b"x")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run(self, eng, fake):
        calls = []

        def tracked(cmd, **kw):
            calls.append(cmd)
            return fake(cmd)

        out = self.tmp / "ep_1" / "sb_scene_1.png"
        with mock.patch.object(series_routes, "_run_tracked_cmd", side_effect=tracked):
            res = series_routes._render_still_image("a street", out, 640, 384, eng, self.srv, ref_images=[self.ref])
        return res, calls, out

    @staticmethod
    def _write_png(cmd):
        Path(cmd[cmd.index("-o") + 1]).write_bytes(b"png")
        return 0, "", ""

    def test_qwen_2511_uses_2511_dit_and_zero_cond(self):
        (ok, err), calls, _ = self._run("qwen_edit_2511", self._write_png)
        self.assertTrue(ok, err)
        cmd = calls[0]
        self.assertIn(str(self.srv.QWEN_EDIT_2511_DIT.resolve()), cmd)
        self.assertNotIn(str(self.srv.QWEN_EDIT_DIT.resolve()), cmd)
        self.assertEqual(cmd[cmd.index("--model-args") + 1], "qwen_image_zero_cond_t=true")
        self.assertIn("-r", cmd)

    def test_qwen_2509_has_no_zero_cond(self):
        (ok, _), calls, _ = self._run("qwen_edit", self._write_png)
        self.assertTrue(ok)
        self.assertNotIn("--model-args", calls[0])

    def test_qwen_2511_not_ready_message(self):
        self.srv.check_qwen_edit_2511_ready = lambda: False
        (ok, err), calls, _ = self._run("qwen_edit_2511", self._write_png)
        self.assertFalse(ok)
        self.assertIn("indir_foto_modelleri.py --qwen2511", err)
        self.assertEqual(calls, [])

    def test_realvis_renders_sdxl_bucket_then_fits_scene_size(self):
        import cv2
        import numpy as np

        def fake(cmd):
            w, h = int(cmd[cmd.index("-W") + 1]), int(cmd[cmd.index("-H") + 1])
            cv2.imwrite(cmd[cmd.index("-o") + 1], np.full((h, w, 3), 128, np.uint8))
            return 0, "", ""
        (ok, err), calls, out = self._run("realvis_xl", fake)
        self.assertTrue(ok, err)
        cmd = calls[0]
        self.assertEqual((cmd[cmd.index("-W") + 1], cmd[cmd.index("-H") + 1]), ("1344", "768"))
        for flag, val in (("--cfg-scale", "5.0"), ("--steps", "30"), ("--sampling-method", "dpm++2m"),
                          ("--scheduler", "karras"), ("--negative-prompt", "neg")):
            self.assertEqual(cmd[cmd.index(flag) + 1], val)
        self.assertIn(str(self.srv.REALVIS_CKPT.resolve()), cmd)
        self.assertNotIn("-r", cmd)
        img = cv2.imread(str(out))
        self.assertEqual(img.shape[:2], (384, 640))
        self.assertFalse(list(out.parent.glob("*.sdxl.png")))

    def test_realvis_not_ready_message(self):
        self.srv.check_realvis_ready = lambda: False
        (ok, err), calls, _ = self._run("realvis_xl", self._write_png)
        self.assertFalse(ok)
        self.assertIn("--realvis", err)
        self.assertEqual(calls, [])

    def test_allowed_engines(self):
        for e in ("qwen_edit_2511", "realvis_xl"):
            self.assertIn(e, series_manager.ALLOWED_SB_ENGINES)


if __name__ == "__main__":
    unittest.main()

    unittest.main()
