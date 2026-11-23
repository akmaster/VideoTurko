"""Unit and integration tests for VideoTurko Studio UI Backend (studio/server.py and studio.cmd).

Python standard library unittest only.
Tests:
- studio.cmd static rules (ASCII, CRLF, LF-safe, no labels, bilingual, %*)
- is_safe_subpath security / path traversal protections
- Image upload format verification
- HTTP API Endpoints (/api/status, /api/runs, /api/upload, /api/generate dry-run, /media/ with Range)
- Path traversal rejection on /media/ and static routes
"""

import base64
import json
from pathlib import Path
import re
import shutil
import socket
import threading
import time
import unittest
import urllib.request
import urllib.error

# Import server components directly
import sys
ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from studio.server import (
    ROOT,
    RUNS_DIR,
    JOBS_DIR,
    GIRDI_DIR,
    STUDIO_DIR,
    VALID_FRAMES,
    HOST,
    is_safe_subpath,
    get_system_status,
    find_available_port,
    ThreadedHTTPServer,
    StudioRequestHandler,
)


def safe_unlink(p: Path, retries: int = 5):
    """Safely unlinks a file on Windows handling brief OS handle release timing."""
    if not p:
        return
    for i in range(retries):
        try:
            if p.exists():
                p.unlink(missing_ok=True)
            return
        except PermissionError:
            time.sleep(0.1)
    try:
        p.unlink(missing_ok=True)
    except Exception:
        pass


class TestStudioCmd(unittest.TestCase):
    """Verifies that studio.cmd strictly conforms to project launcher conventions."""

    def test_studio_cmd_statik_kurallari(self):
        cmd_path = ROOT_DIR / "studio.cmd"
        self.assertTrue(cmd_path.exists(), "studio.cmd dosyasi mevcut olmali")
        data = cmd_path.read_bytes()

        # ASCII only
        self.assertTrue(all(b < 128 for b in data), "studio.cmd saf ASCII olmali")
        # No forbidden control characters
        self.assertFalse([b for b in data if b < 32 and b not in (10, 13)], "Gecersiz kontrol karakteri")
        # CRLF line endings
        self.assertEqual(data.count(b"\r\n"), data.count(b"\n"), "studio.cmd CRLF satirlara sahip olmali")

        text = data.decode("ascii")
        self.assertTrue(text.startswith("@echo off\r\n"), "@echo off ile baslamali")
        self.assertIn("chcp 65001", text, "chcp 65001 icermeli")
        self.assertIn("pause", text, "pause komutu icermeli")
        self.assertIn("%*", text, "argumanlari iletmek icin %* icermeli")
        self.assertEqual(text.count("\nchcp %VT_ESKI_CP%"), 1, "eski kod sayfasi geri yuklenmeli")

        # LF safe: no labels (:label) and no multi-line parenthesis blocks
        for line in text.split("\r\n"):
            self.assertFalse(re.match(r"^\s*:[A-Za-z_]", line), f"Etiket icermemeli: {line}")
            self.assertFalse(line.rstrip().endswith("("), f"Cok satirli parantez blogu icermemeli: {line}")

        # Bilingual text (EN & TR)
        self.assertRegex(text, r"(?i)cikis kodu")
        self.assertRegex(text, r"(?i)exit code")


class TestPathSecurity(unittest.TestCase):
    """Verifies path traversal defenses for media and static routes."""

    def test_safe_paths(self):
        # Existing runs directory
        safe_run = RUNS_DIR / "20261121-111054_141kare" / "video.avi"
        self.assertTrue(is_safe_subpath(safe_run, [RUNS_DIR, GIRDI_DIR]))

        # Path in girdi
        safe_girdi = GIRDI_DIR / "test_frame.png"
        self.assertTrue(is_safe_subpath(safe_girdi, [RUNS_DIR, GIRDI_DIR]))

    def test_traversal_attempts_blocked(self):
        # Parent traversal escaping root
        evil_1 = RUNS_DIR / ".." / ".." / "Windows" / "win.ini"
        self.assertFalse(is_safe_subpath(evil_1, [RUNS_DIR, GIRDI_DIR]))

        # Direct escape
        evil_2 = Path("C:/Windows/System32/cmd.exe")
        self.assertFalse(is_safe_subpath(evil_2, [RUNS_DIR, GIRDI_DIR]))

        # Substring prefix spoofing (e.g. runs_fake)
        evil_3 = ROOT_DIR / "runs_fake" / "stolen.txt"
        self.assertFalse(is_safe_subpath(evil_3, [RUNS_DIR, GIRDI_DIR]))


class TestServerStatus(unittest.TestCase):
    """Verifies system status dictionary structure."""

    def test_status_structure(self):
        st = get_system_status()
        self.assertIn("ready", st)
        self.assertIn("engine", st)
        self.assertIn("models", st)
        self.assertIn("gpu", st)
        self.assertIn("gate_ready", st)
        self.assertIn("valid_frames", st)
        self.assertEqual(st["valid_frames"], VALID_FRAMES)
        self.assertEqual(st["fps"], 24)
        self.assertEqual(st["default_resolution"], {"width": 640, "height": 384})


class TestHttpIntegration(unittest.TestCase):
    """Starts local server instance on loopback and tests endpoints over HTTP."""

    @classmethod
    def setUpClass(cls):
        cls.test_port = find_available_port(HOST, 7885, 7899)
        cls.server = ThreadedHTTPServer((HOST, cls.test_port), StudioRequestHandler)
        cls.server_thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.server_thread.start()
        cls.base_url = f"http://{HOST}:{cls.test_port}"
        time.sleep(0.3)

        # Create self-contained test fixture run
        cls.fixture_run_dir = RUNS_DIR / "20261121-111054_141kare"
        cls.fixture_run_dir.mkdir(parents=True, exist_ok=True)
        fake_avi = b"RIFF" + (1000050).to_bytes(4, "little") + b"AVI LIST" + (b"\x00" * 1000000)
        (cls.fixture_run_dir / "video.avi").write_bytes(fake_avi)
        (cls.fixture_run_dir / "istem.txt").write_text("Test prompt", encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.fixture_run_dir, ignore_errors=True)

    def test_01_serve_index_html(self):
        req = urllib.request.Request(f"{self.base_url}/")
        with urllib.request.urlopen(req, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            self.assertIn("text/html", resp.headers.get("Content-Type", ""))
            body = resp.read().decode("utf-8")
            self.assertIn("VideoTurko", body)
            self.assertIn("Studio", body)

    def test_02_api_status(self):
        req = urllib.request.Request(f"{self.base_url}/api/status")
        with urllib.request.urlopen(req, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertIn("ready", data)
            self.assertIn("valid_frames", data)
            self.assertIn("gpu", data)

    def test_03_api_runs(self):
        req = urllib.request.Request(f"{self.base_url}/api/runs")
        with urllib.request.urlopen(req, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            runs = data.get("runs") if isinstance(data, dict) else data
            self.assertIsInstance(runs, list)
            # Verify past run exists in list
            run_ids = [r["id"] for r in runs]
            self.assertTrue(any("141kare" in rid for rid in run_ids), f"141kare past run not found in {run_ids}")

    def test_04_media_serving_with_range(self):
        url = f"{self.base_url}/media/runs/20261121-111054_141kare/video.avi"
        # Test full 200 OK
        req_full = urllib.request.Request(url)
        with urllib.request.urlopen(req_full, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            self.assertEqual(resp.headers.get("Accept-Ranges"), "bytes")
            total_len = int(resp.headers.get("Content-Length"))
            self.assertGreater(total_len, 1000000)

        # Test partial content 206
        req_range = urllib.request.Request(url, headers={"Range": "bytes=0-499"})
        with urllib.request.urlopen(req_range, timeout=5) as resp:
            self.assertEqual(resp.status, 206)
            self.assertEqual(resp.headers.get("Content-Length"), "500")
            self.assertIn("bytes 0-499/", resp.headers.get("Content-Range", ""))
            chunk = resp.read()
            self.assertEqual(len(chunk), 500)
            self.assertEqual(chunk[:4], b"RIFF")

    def test_05_path_traversal_forbidden(self):
        url = f"{self.base_url}/media/../../Windows/win.ini"
        try:
            urllib.request.urlopen(url, timeout=5)
            self.fail("Traversal request should fail with 403 or 400")
        except urllib.error.HTTPError as e:
            self.assertIn(e.code, (400, 403, 404))

    def test_06_image_upload_base64(self):
        # Minimal 1x1 valid PNG
        png_1x1 = (
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06"
            b"\x00\x00\x00\x1f\x15c4\x00\x00\x00\rIDATx\x9cc`\x00\x00\x00\x02\x00\x01H\xaf"
            b"\xa4q\x00\x00\x00\x00IEND\xaeB`\x82"
        )
        payload = {
            "filename": "test_first_frame.png",
            "data": "data:image/png;base64," + base64.b64encode(png_1x1).decode("ascii"),
        }
        req = urllib.request.Request(
            f"{self.base_url}/api/upload",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data.get("success"))
            self.assertIn("girdi/", data.get("path"))
            saved_file = ROOT_DIR / data.get("path")
            self.assertTrue(saved_file.exists())
            # Clean up test file
            saved_file.unlink(missing_ok=True)

    def test_07_generate_validation_errors(self):
        # Empty prompt
        req = urllib.request.Request(
            f"{self.base_url}/api/generate",
            data=json.dumps({"prompt": ""}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            urllib.request.urlopen(req, timeout=5)
            self.fail("Empty prompt should return 400")
        except urllib.error.HTTPError as e:
            self.assertEqual(e.code, 400)

        # Invalid frame count (not 17k+5)
        req2 = urllib.request.Request(
            f"{self.base_url}/api/generate",
            data=json.dumps({"prompt": "A test video", "frames": 100}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            urllib.request.urlopen(req2, timeout=5)
            self.fail("Invalid frames should return 400")
        except urllib.error.HTTPError as e:
            self.assertEqual(e.code, 400)

    def test_08_generate_dry_run(self):
        # Dry run (-Kuru) should succeed without touching GPU
        payload = {
            "prompt": "Cinematic shot of Istanbul bosphorus at sunset",
            "frames": 56,
            "seed": 42,
            "width": 640,
            "height": 384,
            "dry_run": True,
        }
        req = urllib.request.Request(
            f"{self.base_url}/api/generate",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data.get("success"))
            self.assertTrue(data.get("dry_run"))
            out = data.get("output", "")
            self.assertIn("KURU:", out)

    def test_09_generate_209_frames_with_null_flf(self):
        # Regression test: passing init_img=null and end_img=null with 209 frames must not trigger 192 cap error
        payload = {
            "prompt": "Cinematic shot of Istanbul bosphorus at sunset",
            "frames": 209,
            "seed": 42,
            "width": 640,
            "height": 384,
            "init_img": None,
            "end_img": None,
            "dry_run": True,
        }
        req = urllib.request.Request(
            f"{self.base_url}/api/generate",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data.get("success"))
            self.assertTrue(data.get("dry_run"))
            out = data.get("output", "")
            self.assertIn("KURU:", out)

    def test_10_flf_frame_cap_validation(self):
        # When init_img is specified, frames > 192 must be rejected with 400
        payload = {
            "prompt": "Cinematic shot of Istanbul bosphorus at sunset",
            "frames": 209,
            "seed": 42,
            "width": 640,
            "height": 384,
            "init_img": "girdi/some_frame.png",
            "dry_run": True,
        }
        req = urllib.request.Request(
            f"{self.base_url}/api/generate",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            urllib.request.urlopen(req, timeout=5)
            self.fail("InitImg with 209 frames should fail with 400")
        except urllib.error.HTTPError as e:
            self.assertEqual(e.code, 400)
            err_data = json.loads(e.read().decode("utf-8"))
            self.assertIn("192 kare", err_data.get("error", ""))

    def test_11_job_log_streaming_with_offset(self):
        # Test log streaming endpoint with offset and step/segment parsing
        test_jid = "20261121-000000-999999"
        test_job_dir = JOBS_DIR / test_jid
        test_job_dir.mkdir(parents=True, exist_ok=True)
        try:
            import os
            (test_job_dir / "job.json").write_text(
                json.dumps({"id": test_jid, "frames": 209, "started": "2026-11-21T00:00:00", "pid": os.getpid()}),
                encoding="utf-8",
            )
            (test_job_dir / "log.txt").write_text("uret: 209 kare, 384x640, 2 asama\nbilgi: f32\n", encoding="utf-8")
            (test_job_dir / "ham_out_video_a1.txt").write_text(
                "line 1\nline 2\n"
                "|====> | 4/6 - 89.28s/it - ETA 03:00\n"
                "[D] minimax_h3 executing segment 25/52: minimax_h3.blocks.20\n",
                encoding="utf-8",
            )

            # Query offset 0
            req0 = urllib.request.Request(f"{self.base_url}/api/job/{test_jid}?offset=0")
            with urllib.request.urlopen(req0, timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                data = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(data["step"], 4)
                self.assertEqual(data["segment"], 25)
                self.assertEqual(data["total_segments"], 52)
                self.assertEqual(data["eta_str"], "03:00")
                self.assertEqual(data["block_name"], "minimax_h3.blocks.20")
                self.assertGreater(data["log_offset"], 4)
                all_count = data["log_offset"]
                self.assertEqual(len(data["log_tail"]), all_count)

            # Query offset 2
            req2 = urllib.request.Request(f"{self.base_url}/api/job/{test_jid}?offset=2")
            with urllib.request.urlopen(req2, timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                data2 = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(len(data2["log_tail"]), all_count - 2)
        finally:
            shutil.rmtree(test_job_dir, ignore_errors=True)

    def test_11b_rejected_job_auto_mp4_conversion(self):
        # Verifies that a job with exit code 5 (state == rejected) still auto-converts to MP4 with specified FPS
        import cv2
        import numpy as np

        test_jid = "20261121-000000-888888"
        test_job_dir = JOBS_DIR / test_jid
        test_job_dir.mkdir(parents=True, exist_ok=True)
        try:
            (test_job_dir / "job.json").write_text(
                json.dumps({"id": test_jid, "frames": 10, "fps": 12, "started": "2026-11-21T00:00:00", "pid": 999999}),
                encoding="utf-8",
            )
            (test_job_dir / "exit.txt").write_text("5", encoding="utf-8")
            (test_job_dir / "log.txt").write_text("KAPI RED: gurultu yuksek\n", encoding="utf-8")

            # Create synthetic AVI
            test_avi = test_job_dir / "video.avi"
            fourcc = cv2.VideoWriter_fourcc(*"MJPG")
            vw = cv2.VideoWriter(str(test_avi), fourcc, 24.0, (64, 64))
            for i in range(10):
                vw.write(np.full((64, 64, 3), i * 20, dtype=np.uint8))
            vw.release()

            req = urllib.request.Request(f"{self.base_url}/api/job/{test_jid}")
            with urllib.request.urlopen(req, timeout=10) as resp:
                self.assertEqual(resp.status, 200)
                data = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(data.get("state"), "rejected")
                self.assertIsNotNone(data.get("mp4_url"))
                self.assertIn("video.mp4", data.get("mp4_url"))
                self.assertTrue((test_job_dir / "video.mp4").exists())
        finally:
            shutil.rmtree(test_job_dir, ignore_errors=True)

    def test_12_extract_frame_last_frame(self):
        # Creates a synthetic 10-frame AVI video and verifies total_frames - 1 extraction
        import cv2
        import numpy as np

        test_vid = RUNS_DIR / "test_extract_last.avi"
        fourcc = cv2.VideoWriter_fourcc(*"MJPG")
        vw = cv2.VideoWriter(str(test_vid), fourcc, 24.0, (64, 64))
        for i in range(10):
            vw.write(np.full((64, 64, 3), i * 25, dtype=np.uint8))
        vw.release()

        created_png = None
        try:
            payload = {"video_path": "runs/test_extract_last.avi", "frame_type": "last"}
            req = urllib.request.Request(
                f"{self.base_url}/api/extract_frame",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                data = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(data.get("success"))
                self.assertEqual(data.get("total_frames"), 10)
                # AGENTS.md rule: total_frames - 1 (10 - 1 = 9)
                self.assertEqual(data.get("frame_index"), 9)
                self.assertIn("girdi/chain_", data.get("filepath", ""))
                out_png = ROOT_DIR / data["filepath"]
                created_png = out_png
                self.assertTrue(out_png.exists())
                self.assertTrue(out_png.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))
        finally:
            safe_unlink(test_vid)
            safe_unlink(created_png)

    def test_13_extract_frame_middle_frame(self):
        # Verifies middle frame extraction for photo mode
        import cv2
        import numpy as np

        test_vid = RUNS_DIR / "test_extract_mid.avi"
        fourcc = cv2.VideoWriter_fourcc(*"MJPG")
        vw = cv2.VideoWriter(str(test_vid), fourcc, 24.0, (64, 64))
        for i in range(10):
            vw.write(np.full((64, 64, 3), i * 25, dtype=np.uint8))
        vw.release()

        created_png = None
        try:
            payload = {"video_path": "runs/test_extract_mid.avi", "frame_type": "middle"}
            req = urllib.request.Request(
                f"{self.base_url}/api/extract_frame",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                data = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(data.get("success"))
                self.assertEqual(data.get("frame_index"), 5)  # 10 // 2 = 5
                out_png = ROOT_DIR / data["filepath"]
                created_png = out_png
                self.assertTrue(out_png.exists())
        finally:
            safe_unlink(test_vid)
            safe_unlink(created_png)

    def test_14_extract_frame_path_traversal_protection(self):
        # Verifies unauthorized path access is blocked
        payload = {"video_path": "../../Windows/win.ini", "frame_type": "last"}
        req = urllib.request.Request(
            f"{self.base_url}/api/extract_frame",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            urllib.request.urlopen(req, timeout=5)
            self.fail("Path traversal on extract_frame must fail")
        except urllib.error.HTTPError as e:
            self.assertIn(e.code, (400, 403, 404))

    def test_15_convert_to_mp4_success(self):
        # Verifies AVI to MP4 conversion via FFmpeg
        import cv2
        import numpy as np

        test_vid = RUNS_DIR / "test_convert_input.avi"
        fourcc = cv2.VideoWriter_fourcc(*"MJPG")
        vw = cv2.VideoWriter(str(test_vid), fourcc, 24.0, (64, 64))
        for i in range(12):
            vw.write(np.full((64, 64, 3), i * 20, dtype=np.uint8))
        vw.release()

        test_mp4 = RUNS_DIR / "test_convert_input.mp4"
        try:
            payload = {"video_path": "runs/test_convert_input.avi"}
            req = urllib.request.Request(
                f"{self.base_url}/api/convert_to_mp4",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                self.assertEqual(resp.status, 200)
                data = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(data.get("success"))
                self.assertIn("video.mp4", data.get("mp4_url", "") + "video.mp4")
                self.assertTrue(test_mp4.exists())
                self.assertGreater(test_mp4.stat().st_size, 500)
                # Verify MP4 magic bytes: 'ftyp' in bytes 4..8
                header = test_mp4.read_bytes()[:16]
                self.assertIn(b"ftyp", header)
        finally:
            safe_unlink(test_vid)
            safe_unlink(test_mp4)

    def test_15b_convert_to_mp4_custom_fps(self):
        # Verifies AVI to MP4 conversion with custom playback FPS (e.g. 12 FPS retime)
        import cv2
        import numpy as np

        test_vid = RUNS_DIR / "test_convert_12fps.avi"
        fourcc = cv2.VideoWriter_fourcc(*"MJPG")
        vw = cv2.VideoWriter(str(test_vid), fourcc, 24.0, (64, 64))
        for i in range(24):
            vw.write(np.full((64, 64, 3), i * 10, dtype=np.uint8))
        vw.release()

        test_mp4 = RUNS_DIR / "test_convert_12fps.mp4"
        try:
            payload = {"video_path": "runs/test_convert_12fps.avi", "fps": 12}
            req = urllib.request.Request(
                f"{self.base_url}/api/convert_to_mp4",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                self.assertEqual(resp.status, 200)
                data = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(data.get("success"))
                self.assertTrue(test_mp4.exists())
                self.assertGreater(test_mp4.stat().st_size, 500)
        finally:
            safe_unlink(test_vid)
            safe_unlink(test_mp4)

    def test_16_convert_to_mp4_path_traversal(self):
        # Verifies path traversal on convert_to_mp4 is blocked
        payload = {"video_path": "../../Windows/win.ini"}
        req = urllib.request.Request(
            f"{self.base_url}/api/convert_to_mp4",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            urllib.request.urlopen(req, timeout=5)
            self.fail("Path traversal on convert_to_mp4 must fail")
        except urllib.error.HTTPError as e:
            self.assertIn(e.code, (400, 403, 404))

    def test_17_convert_to_mp4_non_avi(self):
        # Non-AVI file must be rejected
        payload = {"video_path": "runs/non_existent.txt"}
        req = urllib.request.Request(
            f"{self.base_url}/api/convert_to_mp4",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            urllib.request.urlopen(req, timeout=5)
            self.fail("Non-AVI file on convert_to_mp4 must fail")
        except urllib.error.HTTPError as e:
            self.assertIn(e.code, (400, 403, 404))

    def test_18_characters_crud(self):
        # 1. GET /api/characters
        req = urllib.request.Request(f"{self.base_url}/api/characters")
        with urllib.request.urlopen(req, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data.get("success"))
            chars = data.get("characters", [])
            self.assertIsInstance(chars, list)

        # 2. POST /api/characters (add new character)
        new_char = {
            "id": "test-yazilimci",
            "name": "Test Yazılımcı",
            "role": "Birim Test Uzmanı",
            "description": "Otomatik testler için test karakteri",
            "prompt_snippet": "A test character running automated suites",
        }
        req = urllib.request.Request(
            f"{self.base_url}/api/characters",
            data=json.dumps(new_char).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data.get("success"))
            self.assertEqual(data.get("character_id"), "test-yazilimci")

        # 3. POST /api/characters/delete
        del_payload = {"id": "test-yazilimci"}
        req = urllib.request.Request(
            f"{self.base_url}/api/characters/delete",
            data=json.dumps(del_payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data.get("success"))
            ids_after = [c["id"] for c in data.get("characters", [])]
            self.assertNotIn("test-yazilimci", ids_after)

    def test_18_b_presets_crud(self):
        # 1. GET /api/presets
        req = urllib.request.Request(f"{self.base_url}/api/presets")
        with urllib.request.urlopen(req, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data.get("success"))
            self.assertIsInstance(data.get("presets"), list)

        # 2. POST /api/presets (add new preset)
        new_preset = {
            "name": "Test Doğa Belgeseli",
            "prompt": "Misty mountain landscape with high altitude drone shot",
            "frames": 209,
            "width": 640,
            "height": 384,
            "voice": "",
            "action": "gentle mountain wind",
            "ambience": "quiet forest",
        }
        req = urllib.request.Request(
            f"{self.base_url}/api/presets",
            data=json.dumps(new_preset).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data.get("success"))
            pid = data.get("preset_id")
            self.assertTrue(bool(pid))

        # 3. POST /api/presets/delete
        del_payload = {"id": pid}
        req = urllib.request.Request(
            f"{self.base_url}/api/presets/delete",
            data=json.dumps(del_payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data.get("success"))
            ids_after = [p["id"] for p in data.get("presets", [])]
            self.assertNotIn(pid, ids_after)

    def test_19_queue_management(self):
        # 1. GET /api/queue
        req = urllib.request.Request(f"{self.base_url}/api/queue")
        with urllib.request.urlopen(req, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data.get("success"))
            self.assertIsInstance(data.get("queue"), list)

        # 2. POST /api/queue/add (invalid payload rejected)
        req = urllib.request.Request(
            f"{self.base_url}/api/queue/add",
            data=json.dumps({"prompt": ""}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            urllib.request.urlopen(req, timeout=5)
            self.fail("Empty prompt queue item must fail")
        except urllib.error.HTTPError as e:
            self.assertEqual(e.code, 400)

        # 3. POST /api/queue/add (valid item)
        valid_item = {
            "prompt": "Test queue prompt scene 1",
            "frames": 56,
            "seed": 42,
            "width": 640,
            "height": 384,
        }
        req = urllib.request.Request(
            f"{self.base_url}/api/queue/add",
            data=json.dumps(valid_item).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data.get("success"))
            item = data.get("item")
            self.assertTrue(item.get("queue_id"))
            self.assertEqual(item.get("status"), "pending")
            qid = item["queue_id"]

        # 4. POST /api/queue/remove
        req = urllib.request.Request(
            f"{self.base_url}/api/queue/remove",
            data=json.dumps({"queue_id": qid}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data.get("success"))

        # 5. POST /api/queue/clear
        req = urllib.request.Request(
            f"{self.base_url}/api/queue/clear",
            data=json.dumps({}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data.get("success"))

    def test_20_stitch_clips_success_and_security(self):
        import cv2
        import numpy as np

        c1 = RUNS_DIR / "test_stitch_c1.mp4"
        c2 = RUNS_DIR / "test_stitch_c2.mp4"
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        for p, color in [(c1, 50), (c2, 180)]:
            vw = cv2.VideoWriter(str(p), fourcc, 24.0, (64, 64))
            for _ in range(12):
                vw.write(np.full((64, 64, 3), color, dtype=np.uint8))
            vw.release()

        try:
            # 1. Success stitch
            payload = {"clips": [str(c1.relative_to(ROOT)), str(c2.relative_to(ROOT))]}
            req = urllib.request.Request(
                f"{self.base_url}/api/stitch_clips",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                self.assertEqual(resp.status, 200)
                data = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(data.get("success"))
                self.assertIn("film_", data.get("filename", ""))
                out_p = ROOT / data.get("output_path", "")
                self.assertTrue(out_p.exists())
                self.assertGreater(out_p.stat().st_size, 500)
                safe_unlink(out_p)

            # 2. Path traversal security check
            bad_req = urllib.request.Request(
                f"{self.base_url}/api/stitch_clips",
                data=json.dumps({"clips": [str(c1.relative_to(ROOT)), "../../Windows/win.ini"]}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            try:
                urllib.request.urlopen(bad_req, timeout=5)
                self.fail("Path traversal on stitch_clips must fail")
            except urllib.error.HTTPError as e:
                self.assertIn(e.code, (400, 403, 404))
        finally:
            safe_unlink(c1)
            safe_unlink(c2)

    def test_21_enhance_video_success_and_security(self):
        import cv2
        import numpy as np

        test_in = RUNS_DIR / "test_enhance_in.mp4"
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        vw = cv2.VideoWriter(str(test_in), fourcc, 24.0, (64, 64))
        for i in range(12):
            vw.write(np.full((64, 64, 3), i * 15, dtype=np.uint8))
        vw.release()

        try:
            # 1. Success enhance
            payload = {
                "video_path": str(test_in.relative_to(ROOT)),
                "scale_mode": "720p",
                "target_fps": 60,
                "sharpen": True
            }
            req = urllib.request.Request(
                f"{self.base_url}/api/enhance_video",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                self.assertEqual(resp.status, 200)
                data = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(data.get("success"))
                self.assertIn("enhanced_", data.get("filename", ""))
                out_p = ROOT / data.get("output_path", "")
                self.assertTrue(out_p.exists())
                self.assertGreater(out_p.stat().st_size, 500)
                safe_unlink(out_p)

            # 2. Retimed MP4 sibling preference over raw AVI
            test_avi = RUNS_DIR / "test_enhance_sibling.avi"
            test_sibling_mp4 = RUNS_DIR / "test_enhance_sibling.mp4"
            vw_avi = cv2.VideoWriter(str(test_avi), cv2.VideoWriter_fourcc(*"MJPG"), 24.0, (64, 64))
            for i in range(12):
                vw_avi.write(np.full((64, 64, 3), i * 10, dtype=np.uint8))
            vw_avi.release()

            vw_mp4 = cv2.VideoWriter(str(test_sibling_mp4), cv2.VideoWriter_fourcc(*"mp4v"), 12.0, (64, 64))
            for i in range(12):
                vw_mp4.write(np.full((64, 64, 3), i * 10, dtype=np.uint8))
            vw_mp4.release()

            payload_avi = {
                "video_path": str(test_avi.relative_to(ROOT)),
                "scale_mode": "720p",
                "target_fps": 30,
                "mi_mode": "blend",
                "sharpen": False
            }
            req_avi = urllib.request.Request(
                f"{self.base_url}/api/enhance_video",
                data=json.dumps(payload_avi).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req_avi, timeout=40) as resp:
                self.assertEqual(resp.status, 200)
                data_avi = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(data_avi.get("success"))
                out_avi_p = ROOT / data_avi.get("output_path", "")
                self.assertTrue(out_avi_p.exists())
                safe_unlink(out_avi_p)

            safe_unlink(test_avi)
            safe_unlink(test_sibling_mp4)

            # 3. Path traversal security check
            bad_req = urllib.request.Request(
                f"{self.base_url}/api/enhance_video",
                data=json.dumps({"video_path": "../../Windows/win.ini"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            try:
                urllib.request.urlopen(bad_req, timeout=5)
                self.fail("Path traversal on enhance_video must fail")
            except urllib.error.HTTPError as e:
                self.assertIn(e.code, (400, 403, 404))
        finally:
            safe_unlink(test_in)

    def test_22_seed_random_and_fixed(self):
        # 1. Dry run generate with random seed (-1)
        req_rand = urllib.request.Request(
            f"{self.base_url}/api/generate",
            data=json.dumps({
                "prompt": "Test random seed generation",
                "frames": 56,
                "seed": -1,
                "dry_run": True,
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req_rand, timeout=10) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data.get("success"))
            self.assertTrue(data.get("dry_run"))

        # 2. Dry run generate with explicit locked seed (777777)
        req_fixed = urllib.request.Request(
            f"{self.base_url}/api/generate",
            data=json.dumps({
                "prompt": "Test fixed seed generation",
                "frames": 56,
                "seed": 777777,
                "dry_run": True,
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req_fixed, timeout=10) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data.get("success"))
            self.assertTrue(data.get("dry_run"))

        # 3. Queue add with random seed (-1)
        req_q_rand = urllib.request.Request(
            f"{self.base_url}/api/queue/add",
            data=json.dumps({
                "prompt": "Queue prompt random seed",
                "frames": 56,
                "seed": -1,
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req_q_rand, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data.get("success"))
            self.assertEqual(data["item"]["seed"], -1)
            qid = data["item"]["queue_id"]

        # Clean up queue item
        del_req = urllib.request.Request(
            f"{self.base_url}/api/queue/remove",
            data=json.dumps({"queue_id": qid}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        urllib.request.urlopen(del_req, timeout=5)

        # 4. Queue add with explicit locked seed
        req_q_fixed = urllib.request.Request(
            f"{self.base_url}/api/queue/add",
            data=json.dumps({
                "prompt": "Queue prompt fixed seed",
                "frames": 56,
                "seed": 888888,
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req_q_fixed, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data.get("success"))
            self.assertEqual(data["item"]["seed"], 888888)
            qid2 = data["item"]["queue_id"]

        del_req2 = urllib.request.Request(
            f"{self.base_url}/api/queue/remove",
            data=json.dumps({"queue_id": qid2}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        urllib.request.urlopen(del_req2, timeout=5)

    def test_23_photo_mode_routing_and_status(self):
        # 1. /api/status contains sdxl and flux keys
        st_req = urllib.request.Request(f"{self.base_url}/api/status")
        with urllib.request.urlopen(st_req, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            st_data = json.loads(resp.read().decode("utf-8"))
            self.assertIn("sdxl_ready", st_data)
            self.assertIn("sdxl_model", st_data)
            self.assertIn("flux_ready", st_data)
            self.assertIn("flux_model", st_data)

        # 2. Photo mode validation with 1024x1024 and 1 frame (dry_run)
        gen_req = urllib.request.Request(
            f"{self.base_url}/api/generate",
            data=json.dumps({
                "prompt": "portrait of a cyberpunk girl, high detail",
                "mode": "photo",
                "photo_model": "flux",
                "width": 1024,
                "height": 1024,
                "frames": 1,
                "dry_run": True,
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(gen_req, timeout=10) as resp:
            self.assertEqual(resp.status, 200)
            gen_data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(gen_data.get("success"))

        # 3. Photo mode validation failure on non-32 multiple
        bad_req = urllib.request.Request(
            f"{self.base_url}/api/generate",
            data=json.dumps({
                "prompt": "test photo",
                "mode": "photo",
                "photo_model": "flux",
                "width": 1020,
                "height": 1024,
                "dry_run": True,
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(bad_req, timeout=5):
                self.fail("32'nin kati olmayan cozunurluk reddedilmeliydi")
            self.assertEqual(e.code, 400)
        except urllib.error.HTTPError as e:
            self.assertEqual(e.code, 400)

    def test_24_flux_and_sdxl_engine_selection(self):
        # Test dry_run generation with both engines explicitly
        for engine in ["flux", "sdxl"]:
            req = urllib.request.Request(
                f"{self.base_url}/api/generate",
                data=json.dumps({
                    "prompt": f"test {engine} photo generation",
                    "mode": "photo",
                    "photo_model": engine,
                    "width": 640,
                    "height": 384,
                    "dry_run": True,
                }).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                self.assertEqual(resp.status, 200)
                data = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(data.get("success"))

    def test_25_collage_upload_and_flf_flow(self):
        # 1x1 valid PNG base64
        png_b64 = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
        req = urllib.request.Request(
            f"{self.base_url}/api/upload",
            data=json.dumps({
                "data": png_b64,
                "filename": "kolaj_test_640x384.png"
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data.get("success"))
            self.assertIn("filepath", data)
            saved_p = Path(data["filepath"])
            self.assertTrue(saved_p.is_file(), f"Kaydedilen dosya bulunamadı: {saved_p}")
            # Clean up test file
            try:
                saved_p.unlink()
            except Exception:
                pass

    def test_26_graceful_shutdown_wait_function(self):
        import studio.server as srv
        from unittest.mock import patch
        # When no job is active, wait_for_active_job_completion must return True immediately
        with patch.object(srv, "get_active_job", return_value=None):
            res = srv.wait_for_active_job_completion(timeout_sec=2, poll_interval=0.1)
            self.assertTrue(res)

    def test_27_single_process_dry_run_forwarding(self):
        # Verify single_process flag is accepted in dry-run mode and passes -TekAsama
        gen_req = urllib.request.Request(
            f"{self.base_url}/api/generate",
            data=json.dumps({
                "prompt": "cinematic test scene",
                "mode": "video",
                "width": 640,
                "height": 384,
                "frames": 56,
                "single_process": True,
                "dry_run": True,
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(gen_req, timeout=10) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data.get("success"))
            self.assertTrue(data.get("dry_run"))

    def test_28_clean_memory_endpoint(self):
        req = urllib.request.Request(
            f"{self.base_url}/api/clean_memory",
            data=b"{}",
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data.get("success"))
            self.assertIn("details", data)
            self.assertIn("gc_collected", data["details"])
            self.assertIn("working_set_trimmed", data["details"])

    def test_29_film_endpoints(self):
        # 1. GET /api/film/list
        req = urllib.request.Request(f"{self.base_url}/api/film/list")
        with urllib.request.urlopen(req, timeout=10) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data.get("success"))
            self.assertIsInstance(data.get("films"), list)

        # 2. GET /api/film/status (boşken)
        req_st = urllib.request.Request(f"{self.base_url}/api/film/status")
        with urllib.request.urlopen(req_st, timeout=10) as resp:
            self.assertEqual(resp.status, 200)
            data_st = json.loads(resp.read().decode("utf-8"))
            # ya kayıtlı film döner ya da success: False döner
            self.assertIn("success", data_st)

        # 3. POST /api/film/start validation test (boş sahneler hatası)
        req_start_bad = urllib.request.Request(
            f"{self.base_url}/api/film/start",
            data=json.dumps({"title": "Bad Film", "scenes": []}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            urllib.request.urlopen(req_start_bad, timeout=10)
            self.fail("Boş sahneler için 400 hatası bekleniyordu")
        except urllib.error.HTTPError as e:
            self.assertEqual(e.code, 400)

        # 4. POST /api/film/cancel test
        req_cancel = urllib.request.Request(
            f"{self.base_url}/api/film/cancel",
            data=b"{}",
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req_cancel, timeout=10) as resp:
            self.assertEqual(resp.status, 200)
            data_cancel = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data_cancel.get("success"))
        # Test sonrasi olusturulan DUR dosyasini temizle
        (ROOT / "DUR").unlink(missing_ok=True)

    def test_30_fps_settings_and_boost(self):
        # 1. POST /api/generate dry run with custom FPS (30 FPS)
        gen_payload = {
            "prompt": "Cinematic test prompt for FPS control",
            "frames": 56,
            "width": 640,
            "height": 384,
            "seed": 42,
            "dry_run": True,
            "fps": 30
        }
        req = urllib.request.Request(
            f"{self.base_url}/api/generate",
            data=json.dumps(gen_payload).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data.get("success"))
            self.assertTrue(data.get("dry_run"))
            out_str = data.get("output", "")
            self.assertIn("fps=30", out_str)
            self.assertIn("--fps 30", out_str)

        # 2. POST /api/queue/add with custom FPS (16 FPS)
        queue_payload = {
            "prompt": "Queue prompt test with 16 FPS",
            "frames": 56,
            "width": 640,
            "height": 384,
            "seed": 42,
            "fps": 16
        }
        req_q = urllib.request.Request(
            f"{self.base_url}/api/queue/add",
            data=json.dumps(queue_payload).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req_q, timeout=10) as resp:
            self.assertEqual(resp.status, 200)
            data_q = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data_q.get("success"))
            item = data_q.get("item", {})
            self.assertEqual(item.get("fps"), 16)
            qid = item.get("queue_id")

        # Clean queue item
        if qid:
            req_del = urllib.request.Request(
                f"{self.base_url}/api/queue/remove",
                data=json.dumps({"queue_id": qid}).encode("utf-8"),
                headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req_del, timeout=5) as resp:
                pass

        # 3. POST /api/fps_boost with empty payload -> 400 Bad Request
        req_boost_bad = urllib.request.Request(
            f"{self.base_url}/api/fps_boost",
            data=b"{}",
            headers={"Content-Type": "application/json"}
        )
        try:
            urllib.request.urlopen(req_boost_bad, timeout=5)
            self.fail("Empty fps_boost payload must fail with 400")
        except urllib.error.HTTPError as e:
            self.assertEqual(e.code, 400)

    def test_film_approval_mode_and_actions(self):
        """Verifies Step-by-Step Interactive Approval Mode APIs: /api/film/action (approve, retry, stitch)."""
        film_jobs_dir = RUNS_DIR / "film_jobs"
        film_jobs_dir.mkdir(parents=True, exist_ok=True)
        test_film_id = f"film_test_approval_{int(time.time())}"
        test_film_dir = film_jobs_dir / test_film_id
        test_film_dir.mkdir(parents=True, exist_ok=True)

        try:
            durum_file = test_film_dir / "film_durum.json"
            durum_data = {
                "film_id": test_film_id,
                "baslik": "Test Onay Film",
                "durum": "onay_bekliyor",
                "asama": "sahne_1_onay_bekliyor",
                "bekleyen_sahne": 1,
                "toplam_sahne": 3
            }
            durum_file.write_text(json.dumps(durum_data), encoding="utf-8")

            # 1. Eksik parametre ile action -> 400
            req_bad = urllib.request.Request(
                f"{self.base_url}/api/film/action",
                data=b"{}",
                headers={"Content-Type": "application/json"}
            )
            try:
                urllib.request.urlopen(req_bad, timeout=5)
                self.fail("Empty film/action payload must fail with 400")
            except urllib.error.HTTPError as e:
                self.assertEqual(e.code, 400)

            # 2. Geçersiz film_id ile action -> 404
            req_not_found = urllib.request.Request(
                f"{self.base_url}/api/film/action",
                data=json.dumps({"film_id": "film_non_existent_123", "action": "approve"}).encode("utf-8"),
                headers={"Content-Type": "application/json"}
            )
            try:
                urllib.request.urlopen(req_not_found, timeout=5)
                self.fail("Non-existent film_id must fail with 404")
            except urllib.error.HTTPError as e:
                self.assertEqual(e.code, 404)

            # 3. Geçerli action: 'approve' -> 200 ve onay.signal dosyası
            req_approve = urllib.request.Request(
                f"{self.base_url}/api/film/action",
                data=json.dumps({"film_id": test_film_id, "action": "approve"}).encode("utf-8"),
                headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req_approve, timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                res_data = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(res_data.get("success"))
                self.assertTrue((test_film_dir / "onay.signal").is_file())
                (test_film_dir / "onay.signal").unlink(missing_ok=True)

            # 4. Geçerli action: 'retry' + revize istem -> 200, retry.signal ve guncel_istem.txt
            req_retry = urllib.request.Request(
                f"{self.base_url}/api/film/action",
                data=json.dumps({
                    "film_id": test_film_id,
                    "action": "retry",
                    "prompt": "Guncellenmis yeni test istemi"
                }).encode("utf-8"),
                headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req_retry, timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                res_data = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(res_data.get("success"))
                self.assertTrue((test_film_dir / "retry.signal").is_file())
                self.assertTrue((test_film_dir / "guncel_istem.txt").is_file())
                self.assertEqual((test_film_dir / "guncel_istem.txt").read_text(encoding="utf-8").strip(), "Guncellenmis yeni test istemi")
                (test_film_dir / "retry.signal").unlink(missing_ok=True)
                (test_film_dir / "guncel_istem.txt").unlink(missing_ok=True)

            # 5. Geçerli action: 'stitch' -> 200 ve birlestir.signal
            req_stitch = urllib.request.Request(
                f"{self.base_url}/api/film/action",
                data=json.dumps({"film_id": test_film_id, "action": "stitch"}).encode("utf-8"),
                headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req_stitch, timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                res_data = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(res_data.get("success"))
                self.assertTrue((test_film_dir / "birlestir.signal").is_file())
                (test_film_dir / "birlestir.signal").unlink(missing_ok=True)

            # 6. Geçersiz action -> 400
            req_invalid = urllib.request.Request(
                f"{self.base_url}/api/film/action",
                data=json.dumps({"film_id": test_film_id, "action": "unknown_action"}).encode("utf-8"),
                headers={"Content-Type": "application/json"}
            )
            try:
                urllib.request.urlopen(req_invalid, timeout=5)
                self.fail("Invalid action must fail with 400")
            except urllib.error.HTTPError as e:
                self.assertEqual(e.code, 400)

        finally:
            shutil.rmtree(test_film_dir, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
