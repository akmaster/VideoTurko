"""CHG-123: Qwen-Image-Edit-2511 and RealVisXL V5.0 (SDXL) photo engines."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:   # python -I (discover) puts neither cwd nor the repo root on sys.path
    sys.path.insert(0, str(ROOT_DIR))

import studio.server as srv  # noqa: E402


class _Env:
    """Fake ROOT with engine, model files and job dirs; patches server globals."""

    def __init__(self, tmp: Path):
        self.girdi = tmp / "girdi"
        self.runs = tmp / "runs"
        self.jobs = self.runs / "studio_jobs"
        self.qdir = tmp / "model" / "qwen_image_edit"
        self.rdir = tmp / "model" / "realvis_xl"
        self.ebin = tmp / "engine" / "bin"
        for d in (self.girdi, self.jobs, self.qdir, self.rdir, self.ebin):
            d.mkdir(parents=True, exist_ok=True)
        (self.ebin / "sd-cli.exe").write_bytes(b"exe")
        self.files = {
            "QWEN_EDIT_DIT": self.qdir / "Qwen-Image-Edit-2509-Q4_K_M.gguf",
            "QWEN_EDIT_2511_DIT": self.qdir / "qwen-image-edit-2511-Q4_K_M.gguf",
            "QWEN_EDIT_LLM": self.qdir / "Qwen2.5-VL-7B-Instruct-Q4_K_M.gguf",
            "QWEN_EDIT_MMPROJ": self.qdir / "mmproj-Qwen2.5-VL-7B-Instruct-Q8_0.gguf",
            "QWEN_EDIT_VAE": self.qdir / "qwen_image_vae.safetensors",
            "REALVIS_CKPT": self.rdir / "RealVisXL_V5.0_fp16.safetensors",
            "REALVIS_VAE": self.rdir / "sdxl_vae_fp16_fix.safetensors",
        }
        for f in self.files.values():
            f.write_bytes(b"w")
        fake_proc = mock.MagicMock()
        fake_proc.pid = 99999
        self.patches = [
            mock.patch.object(srv, "ROOT", tmp),
            mock.patch.object(srv, "GIRDI_DIR", self.girdi),
            mock.patch.object(srv, "RUNS_DIR", self.runs),
            mock.patch.object(srv, "JOBS_DIR", self.jobs),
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


class TestFotoModelleriBackend(unittest.TestCase):
    def test_qwen_2511_missing_model_message(self):
        with mock.patch.object(srv, "check_qwen_edit_2511_ready", return_value=False):
            ok, _meta, err = srv.start_generation_job(
                prompt="Turn the person into a vampire", mode="photo",
                photo_model="qwen_edit_2511", ref_images=["girdi/a.png"],
            )
        self.assertFalse(ok)
        self.assertIn("Qwen-Image-Edit-2511", err)
        self.assertIn("indir_foto_modelleri.py", err)

    def test_realvis_missing_model_message(self):
        with mock.patch.object(srv, "check_realvis_ready", return_value=False):
            ok, _meta, err = srv.start_generation_job(prompt="A portrait", mode="photo", photo_model="realvis_xl")
        self.assertFalse(ok)
        self.assertIn("RealVisXL", err)

    def test_qwen_2511_uses_2511_dit_and_zero_cond(self):
        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp)) as env:
            ref = env.girdi / "me.png"
            ref.write_bytes(b"fake")
            ok, meta, err = srv.start_generation_job(
                prompt="Turn the person in image 1 into a vampire", mode="photo",
                photo_model="qwen_edit_2511", ref_images=[str(ref)], width=768, height=1024,
            )
            self.assertTrue(ok, err)
            ps = env.run_ps1(meta)
            self.assertIn("qwen-image-edit-2511-Q4_K_M.gguf", ps)
            self.assertNotIn("Qwen-Image-Edit-2509-Q4_K_M.gguf", ps)
            self.assertIn("'--model-args' 'qwen_image_zero_cond_t=true'", ps)
            self.assertIn(f"'-r' '{ref.resolve()}'", ps)
            self.assertEqual(meta["photo_model"], "qwen_edit_2511")
            self.assertEqual(meta["photo_engine_name"], "Qwen-Image-Edit 2511")

    def test_qwen_2511_requires_reference(self):
        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp)):
            ok, _meta, err = srv.start_generation_job(
                prompt="Vampire", mode="photo", photo_model="qwen_edit_2511", ref_images=[],
            )
            self.assertFalse(ok)
            self.assertIn("en az 1 referans", err)

    def test_qwen_2509_has_no_zero_cond(self):
        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp)) as env:
            ref = env.girdi / "me.png"
            ref.write_bytes(b"fake")
            ok, meta, err = srv.start_generation_job(
                prompt="Edit", mode="photo", photo_model="qwen_edit", ref_images=[str(ref)],
            )
            self.assertTrue(ok, err)
            self.assertNotIn("qwen_image_zero_cond_t", env.run_ps1(meta))

    def test_realvis_builds_sdxl_command_and_snaps_resolution(self):
        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp)) as env:
            ok, meta, err = srv.start_generation_job(
                prompt="Ultra realistic portrait", mode="photo", photo_model="realvis_xl", width=384, height=640,
            )
            self.assertTrue(ok, err)
            ps = env.run_ps1(meta)
            self.assertIn("'-m'", ps)
            self.assertIn("RealVisXL_V5.0_fp16.safetensors", ps)
            self.assertIn("sdxl_vae_fp16_fix.safetensors", ps)
            self.assertIn("'--sampling-method' 'dpm++2m'", ps)
            self.assertIn("'--scheduler' 'karras'", ps)
            self.assertIn("'--negative-prompt'", ps)
            self.assertIn("nudity", ps)
            self.assertNotIn("--diffusion-model", ps)
            self.assertEqual((meta["width"], meta["height"]), (832, 1216))
            self.assertEqual(meta["photo_model"], "realvis_xl")

    def test_realvis_keeps_large_resolution(self):
        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp)):
            ok, meta, err = srv.start_generation_job(
                prompt="Landscape", mode="photo", photo_model="realvis_xl", width=1216, height=832,
            )
            self.assertTrue(ok, err)
            self.assertEqual((meta["width"], meta["height"]), (1216, 832))


class TestFotoGelismisAyarlar(unittest.TestCase):
    """CHG-126: Fotograf Modu gelismis ayarlari (adim, CFG, ornekleyici, zamanlayici, ek negatif istem)."""

    def _ps(self, **kw):
        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp)) as env:
            ok, meta, err = srv.start_generation_job(prompt="A portrait", mode="photo", **kw)
            self.assertTrue(ok, err)
            return env.run_ps1(meta), meta

    def test_defaults_unchanged_when_omitted(self):
        ps, meta = self._ps(photo_model="z_image_turbo")
        self.assertIn("'--steps' '8'", ps)
        self.assertIn("'--cfg-scale' '1.0'", ps)
        self.assertIn("'--sampling-method' 'euler'", ps)
        self.assertIn("'--scheduler' 'simple'", ps)
        self.assertEqual(meta["photo_overrides"], {})
        ps2, _ = self._ps(photo_model="z_image_turbo", photo_overrides=srv.parse_photo_overrides({}))
        self.assertIn("'--steps' '8'", ps2)

    def test_overrides_appear_in_run_ps1(self):
        ov = srv.parse_photo_overrides({"steps": "12", "cfg_scale": 3.5, "sampling_method": "euler_a", "scheduler": "karras"})
        ps, meta = self._ps(photo_model="z_image_turbo", photo_overrides=ov)
        self.assertIn("'--steps' '12'", ps)
        self.assertIn("'--cfg-scale' '3.5'", ps)
        self.assertIn("'--sampling-method' 'euler_a'", ps)
        self.assertIn("'--scheduler' 'karras'", ps)
        self.assertNotIn("'--steps' '8'", ps)
        self.assertEqual(meta["photo_overrides"]["steps"], 12)

    def test_qwen_gets_scheduler_inserted(self):
        with tempfile.TemporaryDirectory() as tmp, _Env(Path(tmp)) as env:
            ref = env.girdi / "a.png"
            ref.write_bytes(b"png")
            ok, meta, err = srv.start_generation_job(
                prompt="x", mode="photo", photo_model="qwen_edit", ref_images=["girdi/a.png"],
                photo_overrides=srv.parse_photo_overrides({"scheduler": "sgm_uniform", "steps": 25}),
            )
            self.assertTrue(ok, err)
            ps = env.run_ps1(meta)
        self.assertIn("'--scheduler' 'sgm_uniform'", ps)
        self.assertIn("'--steps' '25'", ps)
        self.assertIn("'--flow-shift' '3'", ps)

    def test_invalid_values_ignored_or_clamped(self):
        ov = srv.parse_photo_overrides({"steps": 999, "cfg_scale": "-4", "sampling_method": "evil; rm",
                                        "scheduler": "nope", "negative_prompt": "x" * 3000})
        self.assertEqual(ov["steps"], 150)
        self.assertEqual(ov["cfg_scale"], 0.0)
        self.assertIsNone(ov["sampling_method"])
        self.assertIsNone(ov["scheduler"])
        self.assertEqual(len(ov["negative_prompt"]), 2000)
        self.assertIsNone(srv.parse_photo_overrides({"steps": "abc"})["steps"])
        ps, _ = self._ps(photo_model="z_image_turbo", photo_overrides=srv.parse_photo_overrides({"sampling_method": "evil"}))
        self.assertIn("'--sampling-method' 'euler'", ps)

    def test_realvis_negative_is_appended_and_keeps_guard(self):
        ov = srv.parse_photo_overrides({"negative_prompt": "harsh shadows"})
        ps, meta = self._ps(photo_model="realvis_xl", photo_overrides=ov)
        self.assertIn("nsfw, nudity, harsh shadows", ps)
        self.assertIn("deformed hands", ps)
        self.assertEqual(meta["photo_overrides"]["negative_prompt_extra"], "harsh shadows")

    def test_negative_prompt_ignored_for_other_engines(self):
        ov = srv.parse_photo_overrides({"negative_prompt": "harsh shadows"})
        ps, meta = self._ps(photo_model="z_image_turbo", photo_overrides=ov)
        self.assertNotIn("negative-prompt", ps)
        self.assertNotIn("harsh shadows", ps)
        self.assertEqual(meta["photo_overrides"], {})

    def test_dry_line(self):
        self.assertEqual(srv._overrides_dry_line(srv.parse_photo_overrides({}), "z_image_turbo"), "")
        line = srv._overrides_dry_line(srv.parse_photo_overrides({"steps": 10, "cfg_scale": 2}), "z_image_turbo")
        self.assertIn("Adim=10", line)
        self.assertIn("CFG=2", line)


if __name__ == "__main__":
    unittest.main()
