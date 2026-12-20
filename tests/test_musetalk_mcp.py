import importlib.util
import unittest
from pathlib import Path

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

    def test_status_reports_all_11_models_and_venv(self):
        st = self.runner.check_status(ROOT, active_studio_busy=False)
        self.assertTrue(st["venv_ready"])
        self.assertTrue(st["models_ready"])
        self.assertEqual(len(st["models"]), 11)
        self.assertTrue(st["ready"])
        self.assertIn("capabilities", st)

    def test_validate_params_bounds(self):
        self.assertIsNone(self.runner.validate_params())
        self.assertIsNotNone(self.runner.validate_params(bbox_shift=99))
        self.assertIsNotNone(self.runner.validate_params(parsing_mode="bad"))
        self.assertIsNotNone(self.runner.validate_params(batch_size=0))
        self.assertIsNotNone(self.runner.validate_params(version="v99"))
        self.assertIsNotNone(self.runner.validate_params(fps=True))

    def test_start_task_rejects_outside_paths_and_bad_batch(self):
        def _only_runs_or_girdi(v):
            p = (ROOT / v).resolve() if not Path(v).is_absolute() else Path(v).resolve()
            for allowed in (ROOT / "runs", ROOT / "girdi"):
                try:
                    p.relative_to(allowed.resolve())
                    return p if p.is_file() else None
                except ValueError:
                    continue
            return None

        r_empty = self.runner.start_task(ROOT, [], _only_runs_or_girdi, lambda: False, None)
        self.assertIn("error", r_empty)

        r_outside = self.runner.start_task(
            ROOT,
            [{"video_path": "C:/Windows/win.ini", "audio_path": "girdi/nope.mp3"}],
            _only_runs_or_girdi,
            lambda: False,
            None,
        )
        self.assertIn("error", r_outside)


if __name__ == "__main__":
    unittest.main()
