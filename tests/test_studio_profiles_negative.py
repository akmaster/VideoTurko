"""Studio backend: optional video speed profiles (uret.ps1 -Profil), the built-in Qwen negative prompt,
the qwen flow_shift override and the new /api/status keys (profiles, photo_engines, photo_engine_params).
Temp dirs and mock.patch only: no GPU, no real girdi/ or runs/, no engine.

python -B -m pytest -q tests/test_studio_profiles_negative.py"""
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import studio.server as srv

_ENV_KEYS = ("VT_ENGINE_BIN", "VT_ENGINE_TYPE", "VT_HIZ_MOTOR")


class _Env:
    """Fake ROOT with engine, photo model files and job dirs; patches server globals and clears engine env vars."""

    def __init__(self, tmp: Path, engine: str = "release", hiz: str | None = "0021 0023 0024"):
        self.tmp = tmp
        self.girdi = tmp / "girdi"
        self.runs = tmp / "runs"
        self.jobs = self.runs / "studio_jobs"
        self.qdir = tmp / "model" / "qwen_image_edit"
        self.rdir = tmp / "model" / "realvis_xl"
        self.zdir = tmp / "model" / "z_image_turbo"
        self.ebin = tmp / "engine" / "bin"
        for d in (self.girdi, self.jobs, self.qdir, self.rdir, self.zdir, self.ebin):
            d.mkdir(parents=True, exist_ok=True)
        (self.ebin / "sd-cli.exe").write_bytes(b"exe")
        if hiz is not None:
            (self.ebin / "HIZ_PAKETI.txt").write_text(hiz, encoding="utf-8")
        if engine == "stock":
            sbin = tmp / "engine" / "stock_cuda12" / "bin"
            sbin.mkdir(parents=True, exist_ok=True)
            (tmp / "engine" / "secili_motor.json").write_text(
                json.dumps({"motor": "stock_cuda12", "bin": "engine/stock_cuda12/bin"}), encoding="utf-8")
        self.files = {
            "QWEN_EDIT_DIT": self.qdir / "Qwen-Image-Edit-2509-Q4_K_M.gguf",
            "QWEN_EDIT_2511_DIT": self.qdir / "qwen-image-edit-2511-Q4_K_M.gguf",
            "QWEN_EDIT_LLM": self.qdir / "Qwen2.5-VL-7B-Instruct-Q4_K_M.gguf",
            "QWEN_EDIT_MMPROJ": self.qdir / "mmproj-Qwen2.5-VL-7B-Instruct-Q8_0.gguf",
            "QWEN_EDIT_VAE": self.qdir / "qwen_image_vae.safetensors",
            "REALVIS_CKPT": self.rdir / "RealVisXL_V5.0_fp16.safetensors",
            "REALVIS_VAE": self.rdir / "sdxl_vae_fp16_fix.safetensors",
            "Z_IMAGE_DIT": self.zdir / "z_image_turbo-Q8_0.gguf",
            "Z_IMAGE_LLM": self.zdir / "Qwen3-4B-Instruct-2507-Q8_0.gguf",
            "Z_IMAGE_VAE": self.zdir / "ae.safetensors",
        }
        for f in self.files.values():
            f.write_bytes(b"w")
        fake_proc = mock.MagicMock()
        fake_proc.pid = 99999
        clean_env = {k: v for k, v in os.environ.items() if k not in _ENV_KEYS}
        self.patches = [
            mock.patch.dict(os.environ, clean_env, clear=True),
            mock.patch.object(srv, "ROOT", tmp),
            mock.patch.object(srv, "GIRDI_DIR", self.girdi),
            mock.patch.object(srv, "RUNS_DIR", self.runs),
            mock.patch.object(srv, "JOBS_DIR", self.jobs),
            mock.patch.object(srv, "DUR_FILE", tmp / "DUR"),
            mock.patch.object(srv, "QUEUE_FILE", self.runs / "queue.json"),
            mock.patch.object(srv, "_job_queue", []),
            mock.patch.object(srv, "get_engine_dir", return_value=self.ebin),
            mock.patch.object(srv, "get_active_job", return_value=None),
            mock.patch.object(srv, "clean_system_memory"),
            mock.patch.object(srv, "proc_info", return_value=("powershell.exe", 123456.0)),
            mock.patch("subprocess.Popen", return_value=fake_proc),
        ] + [mock.patch.object(srv, k, v) for k, v in self.files.items()]

    def __enter__(self):
        for p in self.patches:
            p.start()
        return self

    def __exit__(self, *exc):
        for p in reversed(self.patches):
            p.stop()

    def run_ps1(self, meta) -> str:
        return (self.jobs / meta["id"] / "run.ps1").read_text(encoding="utf-8-sig")

    def uret_line(self, meta) -> str:
        return next(l for l in self.run_ps1(meta).splitlines() if "uret.ps1" in l)


class _Handler(srv.StudioRequestHandler):
    """Request handler without a socket: records the JSON reply."""

    def __init__(self, body: dict):  # noqa: D401 - no BaseHTTPRequestHandler.__init__ (no socket)
        raw = json.dumps(body).encode("utf-8")
        self.headers = {"Content-Length": str(len(raw))}
        self.rfile = io.BytesIO(raw)
        self.reply = None
        self.status = None

    def send_json(self, data, status_code: int = 200):
        self.reply, self.status = data, status_code


def _post(method: str, body: dict) -> _Handler:
    h = _Handler(body)
    getattr(h, method)()
    return h


class TestResolveVideoProfile(unittest.TestCase):
    def test_no_profile_is_passthrough(self):
        for raw in (None, "", "  ", "none", "null"):
            self.assertEqual(srv.resolve_video_profile(raw, 209, 384, 640), (None, "", 209, 384, 640))

    def test_unknown_profile(self):
        err, *_ = srv.resolve_video_profile("ultra4k", 141, 832, 480)
        self.assertIn("Bilinmeyen video profili", err)
        self.assertIn("yuksek832", err)

    def test_profile_forbids_init_end_single(self):
        for kw in ({"init_img": "a.png"}, {"end_img": "b.png"}, {"single_process": True}):
            err, *_ = srv.resolve_video_profile("yuksek832", 141, 832, 480, **kw)
            self.assertIsNotNone(err, kw)
            self.assertIn("birlikte kullanılamaz", err)

    def test_frames_must_be_in_profile_list(self):
        err, *_ = srv.resolve_video_profile("yuksek832", 209, 832, 480)
        self.assertIn("124 / 141", err)
        err, *_ = srv.resolve_video_profile("yuksek896", 141, 896, 512)
        self.assertIn("124", err)
        self.assertIsNone(srv.resolve_video_profile("uzun260", 260, 640, 384)[0])
        self.assertNotIn(260, srv.VALID_FRAMES)   # 260 stays profile-only

    def test_size_from_profile_or_must_match(self):
        self.assertEqual(srv.resolve_video_profile("yuksek832", 124, 640, 384), (None, "yuksek832", 124, 832, 480))
        self.assertEqual(srv.resolve_video_profile("YUKSEK896", 124, 896, 512), (None, "yuksek896", 124, 896, 512))
        err, *_ = srv.resolve_video_profile("yuksek832", 141, 384, 640)
        self.assertIn("832x480", err)

    def test_default_frames_when_not_given(self):
        self.assertEqual(srv.resolve_video_profile("yuksek832", 209, 640, 384, frames_given=False)[2], 141)
        self.assertEqual(srv.resolve_video_profile("uzun260", 209, 640, 384, frames_given=False)[2], 260)


class TestProfileAvailability(unittest.TestCase):
    def test_stock_engine_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp), engine="stock"):
            why = srv.video_profile_unavailable_reason("yuksek832", 124)
            st = srv.get_video_profiles_status()
        self.assertIn("stock", why)
        self.assertFalse(st["available"])
        self.assertIn("stock", st["reason"])
        self.assertEqual(st["engine_type"], "stock")
        self.assertTrue(all(not i["available"] for i in st["list"]))

    def test_engine_type_env_overrides(self):
        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp), engine="stock"):
            with mock.patch.dict(os.environ, {"VT_ENGINE_TYPE": "release"}):
                # release type, but the selected engine folder (engine/stock_cuda12/bin) has no speed pack: same as uret.ps1
                why = srv.video_profile_unavailable_reason("uzun260", 260)
                self.assertNotIn("stock", why)
                self.assertIn("HIZ_PAKETI", why)
                (Path(tmp) / "engine" / "stock_cuda12" / "bin" / "HIZ_PAKETI.txt").write_text("0021 0023", encoding="utf-8")
                self.assertEqual(srv.video_profile_unavailable_reason("uzun260", 260), "")
        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp)):
            with mock.patch.dict(os.environ, {"VT_ENGINE_TYPE": "stock"}):
                self.assertIn("stock", srv.video_profile_unavailable_reason("uzun260", 260))

    def test_release_engine_with_speed_pack(self):
        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp)):
            st = srv.get_video_profiles_status()
        self.assertTrue(st["available"])
        self.assertEqual(st["reason"], "")
        ids = [i["id"] for i in st["list"]]
        self.assertEqual(ids, ["yuksek832", "yuksek896", "uzun260"])
        y832 = st["list"][0]
        for k in ("id", "label", "width", "height", "frames", "default_frames", "available", "frames_available", "reason"):
            self.assertIn(k, y832)
        self.assertEqual((y832["width"], y832["height"], y832["frames"], y832["default_frames"]), (832, 480, [124, 141], 141))

    def test_missing_speed_pack(self):
        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp), hiz=None):
            self.assertIn("HIZ_PAKETI", srv.video_profile_unavailable_reason("yuksek832", 141))
            self.assertEqual(srv.video_profile_unavailable_reason("yuksek832", 124), "")   # measured without flags
            st = srv.get_video_profiles_status()
            with mock.patch.dict(os.environ, {"VT_HIZ_MOTOR": "1"}):
                self.assertEqual(srv.video_profile_unavailable_reason("uzun260", 260), "")
        by_id = {i["id"]: i for i in st["list"]}
        self.assertEqual(by_id["yuksek832"]["frames_available"], [124])
        self.assertFalse(by_id["yuksek896"]["available"])
        self.assertFalse(by_id["uzun260"]["available"])
        self.assertTrue(st["available"])


class TestVideoCommand(unittest.TestCase):
    def test_no_profile_command_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp)) as env:
            ok, meta, err = srv.start_generation_job(prompt="A lake at dawn", frames=209, seed=42)
            self.assertTrue(ok, err)
            job = env.jobs / meta["id"]
            expected = (f"    & '{Path(tmp) / 'scripts' / 'uret.ps1'}' -Istem '{job / 'istem.txt'}' -Kare '209' -Seed '42' "
                        f"-W '640' -H '384' -Cikti '{job / 'video.avi'}' *> '{job / 'log.txt'}'")
            self.assertEqual(env.uret_line(meta), expected)
            self.assertNotIn("profile", meta)
            self.assertNotIn("-Profil", env.run_ps1(meta))

    def test_profile_in_command_without_w_h(self):
        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp)) as env:
            ok, meta, err = srv.start_generation_job(prompt="A lake", frames=141, seed=7, profile="yuksek832")
            self.assertTrue(ok, err)
            line = env.uret_line(meta)
        self.assertIn("-Kare '141' -Seed '7' -Profil 'yuksek832' -Cikti", line)
        self.assertNotIn(" -W ", line)
        self.assertNotIn(" -H ", line)
        self.assertEqual((meta["profile"], meta["width"], meta["height"], meta["frames"]), ("yuksek832", 832, 480, 141))

    def test_uzun260_accepts_260(self):
        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp)) as env:
            ok, meta, err = srv.start_generation_job(prompt="A lake", frames=260, profile="uzun260")
            self.assertTrue(ok, err)
            self.assertIn("-Kare '260'", env.uret_line(meta))
            ok2, _m, err2 = srv.start_generation_job(prompt="A lake", frames=260)
        self.assertFalse(ok2)
        self.assertIn("listesinden", err2)

    def test_profile_rejected_on_stock_engine(self):
        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp), engine="stock") as env:
            ok, _m, err = srv.start_generation_job(prompt="A lake", frames=124, profile="yuksek896")
            self.assertFalse(ok)
            self.assertIn("stock", err)
            self.assertEqual(list(env.jobs.iterdir()), [])   # no job folder created

    def test_profile_with_init_rejected(self):
        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp)) as env:
            (env.girdi / "a.png").write_bytes(b"x")
            ok, _m, err = srv.start_generation_job(prompt="A lake", frames=141, profile="yuksek832",
                                                   width=832, height=480, init_img="girdi/a.png")
        self.assertFalse(ok)
        self.assertIn("birlikte kullanılamaz", err)

    def test_profile_ignored_in_photo_mode(self):
        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp)) as env:
            ok, meta, err = srv.start_generation_job(prompt="A portrait", mode="photo",
                                                     photo_model="z_image_turbo", profile="yuksek832")
            self.assertTrue(ok, err)
            self.assertNotIn("Profil", env.run_ps1(meta))


class TestProfileHttp(unittest.TestCase):
    def test_generate_validation_errors(self):
        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp)):
            for body, needle in (
                ({"prompt": "x", "profile": "nope"}, "Bilinmeyen"),
                ({"prompt": "x", "profile": "yuksek832", "frames": 209}, "124 / 141"),
                ({"prompt": "x", "profile": "yuksek832", "single_process": True}, "birlikte"),
                ({"prompt": "x", "profile": "yuksek832", "width": 384, "height": 640}, "832x480"),
            ):
                h = _post("handle_post_generate", body)
                self.assertEqual(h.status, 400, body)
                self.assertIn(needle, h.reply["error"])
                h = _post("handle_post_queue_add", body)
                self.assertEqual(h.status, 400, body)

    def test_generate_with_profile_defaults(self):
        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp)) as env:
            h = _post("handle_post_generate", {"prompt": "A lake", "profile": "yuksek832", "seed": 3})
            self.assertEqual(h.status, 200, h.reply)
            self.assertEqual((h.reply["profile"], h.reply["frames"], h.reply["width"], h.reply["height"]),
                             ("yuksek832", 141, 832, 480))
            meta = json.loads((env.jobs / h.reply["job_id"] / "job.json").read_text(encoding="utf-8"))
            self.assertIn("-Profil 'yuksek832'", env.uret_line(meta))

    def test_generate_profile_unavailable_is_400(self):
        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp), engine="stock"):
            h = _post("handle_post_generate", {"prompt": "A lake", "profile": "uzun260"})
            self.assertEqual(h.status, 400)
            self.assertIn("stock", h.reply["error"])
            h = _post("handle_post_queue_add", {"prompt": "A lake", "profile": "uzun260"})
            self.assertEqual(h.status, 400)

    def test_generate_without_profile_reply_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp)):
            h = _post("handle_post_generate", {"prompt": "A lake", "frames": 56})
        self.assertEqual(h.status, 200, h.reply)
        self.assertEqual(set(h.reply), {"success", "job_id", "state", "mode", "frames", "fps", "seconds", "output"})

    def test_dry_run_passes_profile_to_uret(self):
        fake = mock.MagicMock(stdout="KURU ok\n", stderr="")
        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp)), \
                mock.patch.object(srv.subprocess, "run", return_value=fake) as run:
            h = _post("handle_post_generate", {"prompt": "A lake", "profile": "yuksek896", "dry_run": True})
            cmd = run.call_args[0][0]
        self.assertEqual(h.status, 200, h.reply)
        self.assertIn("-Profil", cmd)
        self.assertEqual(cmd[cmd.index("-Profil") + 1], "yuksek896")
        self.assertEqual(cmd[cmd.index("-Kare") + 1], "124")
        self.assertNotIn("-W", cmd)
        self.assertIn("-Kuru", cmd)
        self.assertTrue(h.reply["profile_available"])

    def test_dry_run_without_profile_keeps_w_h(self):
        fake = mock.MagicMock(stdout="KURU ok\n", stderr="")
        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp)), \
                mock.patch.object(srv.subprocess, "run", return_value=fake) as run:
            h = _post("handle_post_generate", {"prompt": "A lake", "frames": 56, "dry_run": True})
            cmd = run.call_args[0][0]
        self.assertEqual(h.status, 200, h.reply)
        i = cmd.index("-Kare")
        self.assertEqual(cmd[i:i + 9], ["-Kare", "56", "-Seed", cmd[i + 3], "-W", "640", "-H", "384", "-Kuru"])
        self.assertNotIn("profile", h.reply)

    def test_queue_add_stores_profile_and_worker_forwards_it(self):
        class _Stop(BaseException):
            pass

        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp)):
            h = _post("handle_post_queue_add", {"prompt": "A lake", "profile": "uzun260"})
            self.assertEqual(h.status, 200, h.reply)
            item = h.reply["item"]
            self.assertEqual((item["profile"], item["frames"], item["width"], item["height"]), ("uzun260", 260, 640, 384))
            h2 = _post("handle_post_queue_add", {"prompt": "No profile", "frames": 56})
            self.assertNotIn("profile", h2.reply["item"])
            calls = {"n": 0}

            def fake_sleep(_s):
                calls["n"] += 1
                if calls["n"] > 1:
                    raise _Stop()

            starter = mock.MagicMock(return_value=(True, {"id": "20261220-000000-abcdef", "seed": 1}, None))
            with mock.patch.object(srv.time, "sleep", side_effect=fake_sleep), \
                    mock.patch.object(srv, "start_generation_job", starter):
                with self.assertRaises(_Stop):
                    srv.queue_worker_loop()
        kw = starter.call_args.kwargs
        self.assertEqual((kw["profile"], kw["frames"], kw["width"], kw["height"]), ("uzun260", 260, 640, 384))


class TestQwenNegativeAndFlowShift(unittest.TestCase):
    def _photo(self, env, model, **kw):
        (env.girdi / "a.png").write_bytes(b"png")
        ok, meta, err = srv.start_generation_job(prompt="Edit the photo", mode="photo", photo_model=model,
                                                 ref_images=["girdi/a.png"], **kw)
        self.assertTrue(ok, err)
        return env.run_ps1(meta), meta

    def test_builtin_negative_always_present_for_both_qwen_engines(self):
        for model in ("qwen_edit", "qwen_edit_2511"):
            with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp)) as env:
                ps, meta = self._photo(env, model)
                self.assertIn(f"'--negative-prompt' '{srv.QWEN_NEGATIVE}'", ps, model)
                self.assertIn("nudity", srv.QWEN_NEGATIVE)
                self.assertEqual(meta["photo_overrides"], {})
                ps2, _ = self._photo(env, model, photo_overrides=srv.parse_photo_overrides({"negative_prompt": ""}))
                self.assertIn(f"'--negative-prompt' '{srv.QWEN_NEGATIVE}'", ps2, model)

    def test_user_negative_appended_after_builtin(self):
        for model in ("qwen_edit", "qwen_edit_2511"):
            with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp)) as env:
                ov = srv.parse_photo_overrides({"photo_overrides": {"negative_prompt": "blurry, watermark"}})
                ps, meta = self._photo(env, model, photo_overrides=ov)
            self.assertIn(f"'--negative-prompt' '{srv.QWEN_NEGATIVE}, blurry, watermark'", ps, model)
            self.assertEqual(meta["photo_overrides"]["negative_prompt_extra"], "blurry, watermark")

    def test_realvis_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp)) as env:
            ok, meta, err = srv.start_generation_job(
                prompt="Portrait", mode="photo", photo_model="realvis_xl",
                photo_overrides=srv.parse_photo_overrides({"negative_prompt": "harsh", "flow_shift": 5}))
            self.assertTrue(ok, err)
            ps = env.run_ps1(meta)
        self.assertIn(srv.REALVIS_NEGATIVE + ", harsh", ps)
        self.assertNotIn(srv.QWEN_NEGATIVE, ps)
        self.assertNotIn("--flow-shift", ps)
        self.assertNotIn("flow_shift", meta["photo_overrides"])

    def test_z_image_has_no_negative_and_no_flow_shift(self):
        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp)) as env:
            ok, meta, err = srv.start_generation_job(
                prompt="Portrait", mode="photo", photo_model="z_image_turbo",
                photo_overrides=srv.parse_photo_overrides({"negative_prompt": "harsh", "flow_shift": 5}))
            self.assertTrue(ok, err)
            ps = env.run_ps1(meta)
        self.assertNotIn("--negative-prompt", ps)
        self.assertNotIn("--flow-shift", ps)
        self.assertEqual(meta["photo_overrides"], {})

    def test_flow_shift_applied_to_qwen(self):
        for model in ("qwen_edit", "qwen_edit_2511"):
            with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp)) as env:
                ps, meta = self._photo(env, model, photo_overrides=srv.parse_photo_overrides({"flow_shift": "5.5"}))
            self.assertIn("'--flow-shift' '5.5'", ps, model)
            self.assertNotIn("'--flow-shift' '3'", ps, model)
            self.assertEqual(meta["photo_overrides"]["flow_shift"], 5.5)
        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp)) as env:
            ps, _ = self._photo(env, "qwen_edit")
        self.assertIn("'--flow-shift' '3'", ps)

    def test_flow_shift_parse_bounds(self):
        p = srv.parse_photo_overrides
        self.assertIsNone(p({})["flow_shift"])
        self.assertIsNone(p({"flow_shift": ""})["flow_shift"])
        self.assertIsNone(p({"flow_shift": "abc"})["flow_shift"])
        self.assertIsNone(p({"flow_shift": float("nan")})["flow_shift"])
        self.assertEqual(p({"flow_shift": 100})["flow_shift"], 12.0)
        self.assertEqual(p({"flow_shift": 0.1})["flow_shift"], 0.5)
        self.assertEqual(p({"photo_overrides": {"flow_shift": 2.25}})["flow_shift"], 2.25)

    def test_dry_line_mentions_qwen_extras(self):
        line = srv._overrides_dry_line(srv.parse_photo_overrides({"flow_shift": 4, "negative_prompt": "x"}), "qwen_edit_2511")
        self.assertIn("FlowShift=4", line)
        self.assertIn("Ek negatif", line)
        self.assertEqual(srv._overrides_dry_line(srv.parse_photo_overrides({"flow_shift": 4}), "z_image_turbo"), "")

    def test_flow_shift_survives_queue(self):
        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp)):
            h = _post("handle_post_queue_add", {"prompt": "x", "mode": "photo", "photo_model": "qwen_edit",
                                                "photo_overrides": {"flow_shift": 6, "negative_prompt": "blur"}})
        self.assertEqual(h.status, 200, h.reply)
        self.assertEqual(h.reply["item"]["photo_overrides"], {"flow_shift": 6.0, "negative_prompt": "blur"})


class TestStatusKeys(unittest.TestCase):
    def _status(self, engine="release"):
        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp), engine=engine), \
                mock.patch.object(srv, "MODEL_DIR", Path(tmp) / "model"), \
                mock.patch.object(srv, "get_gate_ready", return_value=(True, "ok")), \
                mock.patch.object(srv, "get_gpu_info", return_value={}), \
                mock.patch.object(srv, "get_system_telemetry", return_value={
                    "cpu_pct": 1.0, "ram_load_pct": 2.0, "ram_used_gb": 3.0, "ram_total_gb": 16.0}):
            return srv.get_system_status()

    def test_existing_keys_kept_and_new_keys_present(self):
        st = self._status()
        for k in ("ready", "engine", "engine_ready", "engine_path", "models", "models_ready", "z_image_ready",
                  "z_image_model", "qwen_edit_ready", "qwen_edit_model", "qwen_edit_2511_ready", "realvis_ready",
                  "gpu", "cpu", "ram", "telemetry", "gate_ready", "gate_message", "active_job", "active_film_id",
                  "valid_frames", "default_resolution", "fps", "max_frames",
                  "profiles", "photo_engines", "photo_engine_params"):
            self.assertIn(k, st)
        self.assertEqual(st["valid_frames"], srv.VALID_FRAMES)
        self.assertEqual(set(st["profiles"]), {"available", "reason", "engine_type", "list"})
        ids = [e["id"] for e in st["photo_engines"]]
        self.assertEqual(ids, ["z_image_turbo", "qwen_edit", "qwen_edit_2511", "realvis_xl", "minimax_h3"])
        by_id = {e["id"]: e for e in st["photo_engines"]}
        self.assertTrue(by_id["qwen_edit"]["ready"])
        self.assertTrue(by_id["realvis_xl"]["ready"])
        self.assertFalse(by_id["minimax_h3"]["ready"])   # no MiniMax files in the fake model dir
        self.assertEqual(by_id["minimax_h3"]["ready"], st["models_ready"])
        self.assertEqual(set(st["photo_engine_params"]), set(ids))
        json.dumps(st)   # serialisable

    def test_engine_params_match_code(self):
        pp = srv.PHOTO_ENGINE_PARAMS
        self.assertEqual(pp["qwen_edit"]["refs"], 4)
        self.assertTrue(pp["qwen_edit_2511"]["negative"])
        self.assertTrue(pp["qwen_edit"]["flow_shift"])
        self.assertFalse(pp["qwen_edit"]["strength"])
        self.assertFalse(pp["z_image_turbo"]["negative"])
        self.assertTrue(pp["realvis_xl"]["negative"])
        self.assertFalse(pp["minimax_h3"]["advanced"])
        self.assertFalse(pp["minimax_h3"]["batch"])

    def test_stock_status_profiles_unavailable(self):
        st = self._status(engine="stock")
        self.assertFalse(st["profiles"]["available"])
        self.assertIn("stock", st["profiles"]["reason"])


if __name__ == "__main__":
    unittest.main()
