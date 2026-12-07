import tempfile
import unittest
from pathlib import Path
from unittest import mock

import studio.server as srv


class TestQwenEditBackend(unittest.TestCase):
    def test_qwen_edit_requires_model_and_refs(self):
        with mock.patch.object(srv, "check_qwen_edit_ready", return_value=False):
            ok, meta, err = srv.start_generation_job(
                prompt="Combine two people",
                mode="photo",
                photo_model="qwen_edit",
                ref_images=["girdi/a.png"],
            )
            self.assertFalse(ok)
            self.assertIn("Qwen-Image-Edit-2509", err)

    def test_qwen_edit_rejects_empty_refs(self):
        with mock.patch.object(srv, "check_qwen_edit_ready", return_value=True), \
             mock.patch.object(srv, "get_active_job", return_value=None), \
             mock.patch.object(srv, "clean_system_memory"):
            ok, meta, err = srv.start_generation_job(
                prompt="Combine two people",
                mode="photo",
                photo_model="qwen_edit",
                ref_images=[],
            )
            self.assertFalse(ok)
            self.assertIn("en az 1 referans", err)

    def test_qwen_edit_rejects_path_traversal(self):
        with mock.patch.object(srv, "check_qwen_edit_ready", return_value=True), \
             mock.patch.object(srv, "get_active_job", return_value=None), \
             mock.patch.object(srv, "clean_system_memory"):
            ok, meta, err = srv.start_generation_job(
                prompt="Combine two people",
                mode="photo",
                photo_model="qwen_edit",
                ref_images=["../../Windows/System32/drivers/etc/hosts"],
            )
            self.assertFalse(ok)
            self.assertIn("geçersiz", err)

    def test_qwen_edit_builds_multi_ref_cli_script(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            girdi = tmp_p / "girdi"
            runs = tmp_p / "runs"
            jobs = runs / "studio_jobs"
            qdir = tmp_p / "model" / "qwen_image_edit"
            ebin = tmp_p / "engine" / "bin"
            for d in (girdi, jobs, qdir, ebin):
                d.mkdir(parents=True, exist_ok=True)
            ref1 = girdi / "p1.png"
            ref2 = girdi / "p2.png"
            ref1.write_bytes(b"fake1")
            ref2.write_bytes(b"fake2")
            (ebin / "sd-cli.exe").write_bytes(b"exe")
            dit = qdir / "Qwen-Image-Edit-2509-Q4_K_M.gguf"
            llm = qdir / "Qwen2.5-VL-7B-Instruct-Q4_K_M.gguf"
            mmp = qdir / "mmproj-Qwen2.5-VL-7B-Instruct-Q8_0.gguf"
            vae = qdir / "qwen_image_vae.safetensors"
            for f in (dit, llm, mmp, vae):
                f.write_bytes(b"w")

            fake_proc = mock.MagicMock()
            fake_proc.pid = 99999

            with mock.patch.object(srv, "ROOT", tmp_p), \
                 mock.patch.object(srv, "GIRDI_DIR", girdi), \
                 mock.patch.object(srv, "RUNS_DIR", runs), \
                 mock.patch.object(srv, "JOBS_DIR", jobs), \
                 mock.patch.object(srv, "QWEN_EDIT_DIT", dit), \
                 mock.patch.object(srv, "QWEN_EDIT_LLM", llm), \
                 mock.patch.object(srv, "QWEN_EDIT_MMPROJ", mmp), \
                 mock.patch.object(srv, "QWEN_EDIT_VAE", vae), \
                 mock.patch.object(srv, "get_engine_dir", return_value=ebin), \
                 mock.patch.object(srv, "get_active_job", return_value=None), \
                 mock.patch.object(srv, "clean_system_memory"), \
                 mock.patch.object(srv, "proc_info", return_value=("powershell.exe", 123456.0)), \
                 mock.patch("subprocess.Popen", return_value=fake_proc):
                ok, meta, err = srv.start_generation_job(
                    prompt="Combine person 1 and person 2",
                    mode="photo",
                    photo_model="qwen_edit",
                    ref_images=[str(ref1), str(ref2)],
                    width=768,
                    height=1024,
                )
                self.assertTrue(ok, err)
                run_ps1 = (jobs / meta["id"] / "run.ps1").read_text(encoding="utf-8-sig")
                self.assertIn("--llm_vision", run_ps1)
                self.assertIn("--flow-shift", run_ps1)
                self.assertIn(f"'-r' '{ref1.resolve()}'", run_ps1)
                self.assertIn(f"'-r' '{ref2.resolve()}'", run_ps1)


if __name__ == "__main__":
    unittest.main()
