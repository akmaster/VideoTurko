#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VideoTurko - Canlı Uçtan Uca Qwen 2.5 7B Prompt Entegrasyon Doğrulama Testi
Gerçek yerel sunucu ve gerçek llama-cli GPU çıkarımı ile istemci simülasyonu yapar.
"""

import json
import time
import socket
import unittest
import threading
import urllib.request
import urllib.error
from pathlib import Path

import sys
ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from studio.server import (
    HOST,
    ThreadedHTTPServer,
    StudioRequestHandler,
    find_available_port,
    check_llm_ready,
)


class TestPromptEnhanceLive(unittest.TestCase):
    """Canlı GPU Çıkarım İstemci Simülasyonu."""

    @classmethod
    def setUpClass(cls):
        status = check_llm_ready()
        if not status["ready"]:
            raise unittest.SkipTest("LLM motor veya model hazır değil, canlı test atlanıyor.")
        
        cls.port = find_available_port(HOST, 18900, 18999)
        cls.server = ThreadedHTTPServer((HOST, cls.port), StudioRequestHandler)
        cls.server_thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.server_thread.start()
        cls.base_url = f"http://{HOST}:{cls.port}"
        time.sleep(0.2)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_live_qwen_enhancement(self):
        """Gerçek Türkçe promptun HTTP üzerinden Qwen 2.5 7B ile sinematik İngilizceye çevrilmesi."""
        test_prompt = "Karlı dağ zirveleri üzerinde süzülen yalnız bir kartal"
        payload = json.dumps({"prompt": test_prompt, "style": "cinematic"}).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/api/prompt/enhance",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        start_time = time.time()
        with urllib.request.urlopen(req, timeout=60) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            elapsed = time.time() - start_time

        self.assertTrue(data.get("success"), f"Çıkarım başarısız: {data}")
        enhanced = data.get("enhanced_prompt", "")
        print(f"\n[LIVE TEST] Süre: {elapsed:.2f}s | Üretilen Prompt:\n{enhanced}")
        
        # Standart sinematik kontroller
        self.assertGreater(len(enhanced), 80, "Prompt çok kısa")
        self.assertIn("audio:", enhanced.lower(), "Prompt içinde audio: ses katmanı bulunmalı")
        self.assertIn("eagle", enhanced.lower(), "Kartal (eagle) çevirisi promptta yer almalı")

    def test_live_realistic_raw_and_translate_init_only(self):
        """Sıfır Efekt Gerçekçi ve Birebir Çeviri + İlk Kare modlarının canlı GPU doğrulaması."""
        cases = [
            {
                "name": "realistic_raw",
                "payload": {
                    "prompt": "Sabah güneşinde sokak pazarında yürüyen yaşlı bir adam",
                    "mode": "realistic_raw",
                    "frame_ref": "none",
                    "visual_style": "zero_fx",
                    "include_audio": True,
                },
                "expect_sub": "audio:",
            },
            {
                "name": "translate_only_init",
                "payload": {
                    "prompt": "Masa üzerindeki kahve fincanından hafifçe buhar yükseliyor ve kamera yavaşça yaklaşıyor",
                    "mode": "translate_only",
                    "frame_ref": "init_only",
                    "visual_style": "auto",
                    "include_audio": False,
                },
                "expect_sub": "first frame",
            },
            {
                "name": "uncensored_cinematic",
                "payload": {
                    "prompt": "Karanlık bir ortaçağ kalesinin avlusunda kılıç düellosu yapan iki şövalye",
                    "model_variant": "uncensored",
                    "mode": "cinematic",
                    "frame_ref": "none",
                    "visual_style": "cinema_35mm",
                    "include_audio": True,
                },
                "expect_sub": "audio:",
            },
        ]
        for case in cases:
            req = urllib.request.Request(
                f"{self.base_url}/api/prompt/enhance",
                data=json.dumps(case["payload"]).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=60) as resp:
                self.assertEqual(resp.status, 200)
                data = json.loads(resp.read().decode("utf-8"))
            self.assertTrue(data.get("success"), f"{case['name']} başarısız: {data}")
            out = data.get("enhanced_prompt", "")
            print(f"\n[LIVE {case['name']}] ({data.get('duration')}s):\n{out}")
            self.assertGreater(len(out), 30)
            self.assertIn(case["expect_sub"], out.lower())

    def test_live_film_script_generation(self):
        """Gerçek Qwen 2.5 7B GPU çıkarımı ile 2 sahneli Otomatik Film senaryosu üretimi."""
        payload = json.dumps({
            "story": "Yağmurlu gece sokağında yürüyen dedektif neon ışıklı bir kafenin camında şüpheli bir gölge görür ve kapıyı açıp içeri girer.",
            "scene_count": 2,
            "model_variant": "censored",
            "connection_mode": "zincir",
            "visual_style": "cinema_35mm",
            "include_audio": True,
        }).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/api/film/generate_script",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))

        self.assertTrue(data.get("success"), f"Canlı senaryo üretimi başarısız: {data}")
        scenes = data.get("scenes", [])
        self.assertEqual(len(scenes), 2, f"Beklenen 2 sahne, gelen: {len(scenes)} -> {data}")
        self.assertEqual(scenes[0].get("baglanti"), "metin")
        self.assertEqual(scenes[0].get("frames"), 209)
        self.assertEqual(scenes[1].get("baglanti"), "zincir")
        self.assertEqual(scenes[1].get("frames"), 192)
        self.assertIn("first frame", scenes[1].get("prompt", "").lower())
        self.assertGreater(len(scenes[0].get("prompt", "")), 30)
        self.assertGreater(len(scenes[1].get("prompt", "")), 30)
        print(
            f"\n[LIVE FILM SCRIPT] ({data.get('duration')}s) title={data.get('title')!r} "
            f"char={data.get('character_note')!r}\n"
            f"  S1({scenes[0]['frames']}f): {scenes[0]['prompt'][:110]}...\n"
            f"  S2({scenes[1]['frames']}f): {scenes[1]['prompt'][:110]}..."
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
