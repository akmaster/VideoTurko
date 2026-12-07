#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_series_live.py: Gerçek RTX 3070 Ti GPU üzerinde Mini Dizi uçtan uca canlı testi.
1) Qwen 2.5 7B ile Cast bağlamlı 2 sahneli bölüm senaryosu üretimi
2) Z-Image-Turbo (Q8_0) ile gerçek Storyboard Hero PNG çizimi
3) otomatik_film.calistir_senaryo(..., kuru=True) ile -InitImg 192f doğrulaması
"""

import json
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import otomatik_film
import studio.server as srv


def _post(url: str, payload: dict, timeout: int = 180) -> tuple[int, dict]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json", "Content-Length": str(len(data))},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"raw": raw}


class TestSeriesLiveGPU(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        llm = srv.check_llm_ready()
        if not llm.get("ready"):
            raise unittest.SkipTest("Qwen LLM hazır değil; canlı seri testi atlanıyor.")
        real_engine_dir = srv.get_engine_dir()
        if not srv.check_z_image_ready() or not (real_engine_dir / "sd-cli.exe").is_file():
            raise unittest.SkipTest("Z-Image-Turbo/sd-cli hazır değil; canlı seri testi atlanıyor.")

        cls.tmp = Path(tempfile.mkdtemp(prefix="vt_live_series_"))
        cls.runs = cls.tmp / "runs"
        cls.series_dir = cls.runs / "series"
        cls.film_dir = cls.runs / "film_jobs"
        cls.girdi = cls.tmp / "girdi"
        cls.series_dir.mkdir(parents=True, exist_ok=True)
        cls.film_dir.mkdir(parents=True, exist_ok=True)
        cls.girdi.mkdir(parents=True, exist_ok=True)

        cls.patches = [
            mock.patch.object(srv, "get_engine_dir", return_value=real_engine_dir),
            mock.patch.object(srv, "ROOT", cls.tmp),
            mock.patch.object(srv, "RUNS_DIR", cls.runs),
            mock.patch.object(srv, "SERIES_DIR", cls.series_dir),
            mock.patch.object(srv, "FILM_JOBS_DIR", cls.film_dir),
            mock.patch.object(srv, "GIRDI_DIR", cls.girdi),
        ]
        for p in cls.patches:
            p.start()

        cls.server = srv.ThreadedHTTPServer(("127.0.0.1", 0), srv.StudioRequestHandler)
        cls.port = cls.server.server_address[1]
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "server"):
            cls.server.shutdown()
            cls.server.server_close()
        for p in reversed(getattr(cls, "patches", [])):
            p.stop()
        if hasattr(cls, "tmp"):
            shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_live_series_qwen_storyboard_and_dry_render(self):
        code, created = _post(
            f"{self.base}/api/series/create",
            {
                "title": "Yağmur Dosyası",
                "logline": "Karanlık limanda kayıp mektubun peşindeki dedektif",
                "visual_style": "cinema_35mm",
                "aspect": "landscape",
                "storyboard_engine": "z_image_turbo",
            },
        )
        self.assertEqual(code, 200)
        sid = created["series"]["series_id"]

        code, cast_res = _post(
            f"{self.base}/api/series/cast",
            {
                "series_id": sid,
                "kind": "character",
                "name": "Dedektif Kerem",
                "identity_en": "38-year-old Turkish detective with tousled wet hair and dark charcoal trench coat",
            },
        )
        self.assertEqual(code, 200)

        code, sc_res = _post(
            f"{self.base}/api/series/episode/script",
            {
                "series_id": sid,
                "episode_no": 1,
                "premise_tr": "Dedektif Kerem yağmurlu sokakta neon ışıklı kafe kapısında durur, sonra içeri girip masadaki zarfı inceler.",
                "scene_count": 2,
                "connection_mode": "storyboard",
                "include_audio": True,
            },
        )
        self.assertEqual(code, 200)
        ep = sc_res["episode"]
        self.assertEqual(len(ep["scenes"]), 2)
        print(f"\n[LIVE SERIES QWEN] ({sc_res.get('duration')}s) ep_title={ep.get('title')!r}")
        for sc in ep["scenes"]:
            self.assertGreater(len(sc["hero_prompt"]), 15)
            self.assertGreater(len(sc["prompt"]), 25)
            print(f"  S{sc['scene_no']} HERO: {sc['hero_prompt'][:95]}...")

        code, sb_res = _post(
            f"{self.base}/api/series/episode/storyboard",
            {"series_id": sid, "episode_no": 1, "scene_no": 1, "engine": "z_image_turbo"},
        )
        self.assertEqual(code, 200)
        img_info = sb_res["image"]
        png_path = self.tmp / img_info["rel_path"]
        self.assertTrue(png_path.is_file() and png_path.stat().st_size > 10000)
        self.assertTrue(png_path.read_bytes().startswith(b"\x89PNG"))
        print(f"[LIVE SERIES STORYBOARD] engine={img_info['engine']} {img_info['width']}x{img_info['height']} dur={img_info['duration']}s size={png_path.stat().st_size}B")

        # Storyboard PNG ile otomatik_film -InitImg kuru doğrulaması
        senaryo = {
            "baslik": f"{created['series']['title']} - B1",
            "genislik": 640,
            "yukseklik": 384,
            "fps": 24,
            "sahneler": [
                {
                    "sahne": 1,
                    "istem": ep["scenes"][0]["prompt"],
                    "kare": 192,
                    "baglanti": "kesme",
                    "ilk_kare": str(png_path),
                }
            ],
        }
        self.assertEqual(otomatik_film.senaryo_dogrula(senaryo), [])
        ok, _, msg = otomatik_film.calistir_senaryo(senaryo, kuru=True)
        self.assertTrue(ok, msg)

    def test_live_blueprint_delete_and_auto_tr_storyboard(self):
        code, bp_res = _post(
            f"{self.base}/api/series/blueprint",
            {
                "story_tr": (
                    "Emekli kaptan Salih ve torunu Deniz, Karadeniz'in sisli fener adasında "
                    "yıllar önce kaybolan pusulanın sırrını araştırır. Limandaki eski antrepo bekçisi onları uyarır."
                ),
                "episode_count": 3,
                "visual_style": "auto",
                "aspect": "landscape",
                "storyboard_engine": "z_image_turbo",
            },
        )
        self.assertEqual(code, 200, bp_res)
        ser = bp_res["series"]
        sid = ser["series_id"]
        self.assertGreaterEqual(len(ser["cast"]), 1)
        self.assertEqual(len(ser["episodes"]), 3)
        self.assertTrue(all(len(e.get("premise_tr", "")) > 5 for e in ser["episodes"]))
        self.assertEqual(ser["episodes"][0].get("scenes", []), [])
        print(f"\n[LIVE BLUEPRINT] ({bp_res.get('duration')}s) title={ser['title']!r} cast={len(ser['cast'])} eps={len(ser['episodes'])}")

        # Bölüm 2 silinip 1..2 kalan taslaklar korunur
        code, del_res = _post(f"{self.base}/api/series/episode/delete", {"series_id": sid, "episode_no": 2})
        self.assertEqual(code, 200, del_res)
        self.assertEqual([e["episode_no"] for e in del_res["series"]["episodes"]], [1, 2])

        # Bölüm 1 sahnesine doğrudan Türkçe storyboard istemi yaz ve gerçek GPU'da otomatik İngilizceye çevirerek PNG çizdir
        srv.series_manager.save_episode_draft(
            self.series_dir,
            sid,
            1,
            scenes=[{
                "scene_no": 1,
                "name": "Sisli İskele",
                "hero_prompt": "Yağmurlu gecede sarı fener ışığı altında eski ahşap iskelede duran yaşlı kaptan",
                "prompt": "One continuous shot, slow dolly-in toward old captain holding amber lantern on misty pier; audio: waves, rain; no music",
                "anlatim_tr": {"ozet": "Kaptan fener ışığında iskeleyi kontrol eder."},
                "frames": 192,
                "baglanti": "kesme",
            }],
        )

        code, sb_res = _post(
            f"{self.base}/api/series/episode/storyboard",
            {"series_id": sid, "episode_no": 1, "scene_no": 1, "engine": "z_image_turbo"},
        )
        self.assertEqual(code, 200, sb_res)
        translated_hero = sb_res["episode"]["scenes"][0]["hero_prompt"]
        self.assertFalse(srv.series_ai.has_turkish_text(translated_hero), f"Hâlâ Türkçe kaldı: {translated_hero}")
        img_info = sb_res["image"]
        png_path = self.tmp / img_info["rel_path"]
        self.assertTrue(png_path.is_file() and png_path.stat().st_size > 10000)
        self.assertTrue(png_path.read_bytes().startswith(b"\x89PNG"))
        print(f"[LIVE AUTO-TR STORYBOARD] EN={translated_hero[:90]!r} size={png_path.stat().st_size}B dur={img_info['duration']}s")


if __name__ == "__main__":
    unittest.main(verbosity=2)
