#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VideoTurko - Qwen 2.5 7B LLM Prompt Zenginleştirme API ve Güvenlik Testleri
Test Kapsamı:
1. check_llm_ready() durum tespiti ve şema doğrulaması
2. VRAM Çakışması Kalkanı (Video üretimi sırasında LLM'in bloke edilmesi)
3. Boş ve geçersiz istek girdi doğrulamaları
4. HTTP GET /api/prompt/status uç noktası
5. HTTP POST /api/prompt/enhance uç noktası ve hata yönetimi
"""

import json
import shutil
import subprocess
import time
import socket
import unittest
import threading
import urllib.request
import urllib.error
from pathlib import Path
from unittest.mock import patch

import sys
ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from studio.server import (
    HOST,
    STUDIO_DIR,
    ThreadedHTTPServer,
    StudioRequestHandler,
    find_available_port,
    check_llm_ready,
    enhance_prompt_with_qwen,
    build_qwen_system_prompt,
    ALLOWED_PROMPT_MODES,
    ALLOWED_FRAME_REFS,
    ALLOWED_VISUAL_STYLES,
    ALLOWED_MODEL_VARIANTS,
)

try:  # birleşik index.html / uygulama betikleri / style.css (bkz. tests/_studio_kaynak.py)
    from tests import _studio_kaynak as kaynak
except ImportError:  # unittest discover -s tests
    import _studio_kaynak as kaynak


class TestPromptEnhanceAPI(unittest.TestCase):
    """Qwen 2.5 7B Entegrasyonu Birim ve Entegrasyon Testleri."""

    @classmethod
    def setUpClass(cls):
        cls.port = find_available_port(HOST, 18880, 18999)
        cls.server = ThreadedHTTPServer((HOST, cls.port), StudioRequestHandler)
        cls.server_thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.server_thread.start()
        cls.base_url = f"http://{HOST}:{cls.port}"
        time.sleep(0.1)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_01_check_llm_ready_schema(self):
        """check_llm_ready() fonksiyonu beklenen anahtarları eksiksiz dönmelidir."""
        status = check_llm_ready()
        self.assertIn("ready", status)
        self.assertIn("engine_installed", status)
        self.assertIn("model_installed", status)
        self.assertIn("engine_path", status)
        self.assertIn("model_path", status)
        self.assertIn("model_size", status)

    def test_02_vram_protection_when_job_active(self):
        """VideoTurko video üretirken LLM çalıştırılmamalı, VRAM_BUSY hatası dönmelidir."""
        with patch("studio.server.get_active_job", return_value={"id": "mock_active_job"}):
            res = enhance_prompt_with_qwen("Deniz kenarında koşan at")
            self.assertFalse(res["success"])
            self.assertEqual(res.get("error_code"), "VRAM_BUSY")
            self.assertIn("üret", res.get("error", "").lower())

    def test_03_http_get_prompt_status(self):
        """GET /api/prompt/status uç noktası geçerli JSON ve HTTP 200 dönmelidir."""
        req = urllib.request.Request(f"{self.base_url}/api/prompt/status")
        with urllib.request.urlopen(req, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertIn("ready", data)
            self.assertIn("job_running", data)
            self.assertIsInstance(data["job_running"], bool)

    def test_04_http_post_enhance_empty_prompt_validation(self):
        """POST /api/prompt/enhance boş prompt ile çağrıldığında HTTP 400 dönmelidir."""
        payload = json.dumps({"prompt": "   "}).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/api/prompt/enhance",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req, timeout=5)
        self.assertEqual(ctx.exception.code, 400)

    def test_05_http_post_enhance_vram_conflict_returns_409(self):
        """Aktif iş varken POST /api/prompt/enhance çağrıldığında HTTP 409 dönmelidir."""
        with patch("studio.server.get_active_job", return_value={"id": "mock_running_job"}):
            payload = json.dumps({"prompt": "Gün batımı manzarası"}).encode("utf-8")
            req = urllib.request.Request(
                f"{self.base_url}/api/prompt/enhance",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST"
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req, timeout=5)
            self.assertEqual(ctx.exception.code, 409)

    def test_06_mock_successful_enhancement(self):
        """Başarılı çıkarım simülasyonu doğru veri zarfı dönmelidir."""
        mock_output = (
            "A serene cinematic sunset over the ocean with gentle waves. "
            "audio: calming ocean breeze and distant waves."
        )
        with patch("studio.server.get_active_job", return_value=None):
            with patch("subprocess.run") as mock_run:
                mock_run.return_value.returncode = 0
                mock_run.return_value.stdout = f"> ... (truncated)\n{mock_output}\n[ Prompt: 1000 t/s ]\nExiting..."
                mock_run.return_value.stderr = ""
                
                payload = json.dumps({"prompt": "Deniz ve gün batımı"}).encode("utf-8")
                req = urllib.request.Request(
                    f"{self.base_url}/api/prompt/enhance",
                    data=payload,
                    headers={"Content-Type": "application/json"},
                    method="POST"
                )
                with urllib.request.urlopen(req, timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    data = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(data["success"])
                    self.assertIn("audio:", data["enhanced_prompt"])
                    self.assertEqual(data["enhanced_prompt"], mock_output)

    def test_07_build_qwen_system_prompt_modes(self):
        """Tüm mod, referans kare ve sıfır efekt kuralları doğru sistem istemi üretmelidir."""
        sp_slices = build_qwen_system_prompt(mode="slices", frames=209, include_audio=True)
        self.assertIn("[0 to 2.2 s]", sp_slices)
        self.assertIn("[6.5 to 8.7 s]", sp_slices)
        self.assertIn("audio:", sp_slices.lower())

        sp_photo = build_qwen_system_prompt(mode="photo", frame_ref="init_only", include_audio=True)
        self.assertIn("NO audio", sp_photo)
        self.assertNotIn("FIRST-FRAME ONLY", sp_photo)

        sp_raw = build_qwen_system_prompt(mode="realistic_raw", visual_style="auto", include_audio=True)
        self.assertIn("zero CGI", sp_raw)

        sp_tr_init = build_qwen_system_prompt(mode="translate_only", frame_ref="init_only", include_audio=False)
        self.assertIn("FIRST-FRAME ONLY", sp_tr_init)
        self.assertIn("Do NOT include any 'audio:'", sp_tr_init)

        sp_tr_end = build_qwen_system_prompt(mode="translate_only", frame_ref="end_only", include_audio=False)
        self.assertIn("LAST-FRAME ONLY", sp_tr_end)

    def test_08_whitelist_and_length_validation(self):
        """Beyaz liste dışı mod/stil/kare veya >20000 karakter girdi HTTP 400 ile reddedilmelidir."""
        bad_payloads = [
            {"prompt": "Test", "mode": "hacked_mode"},
            {"prompt": "Test", "mode": "cinematic", "frame_ref": "bad_ref"},
            {"prompt": "Test", "mode": "cinematic", "visual_style": "inject_system"},
            {"prompt": "Test", "mode": "cinematic", "model_variant": "../evil_model"},
            {"prompt": "a" * 20001, "mode": "cinematic"},
        ]
        for body in bad_payloads:
            payload = json.dumps(body).encode("utf-8")
            req = urllib.request.Request(
                f"{self.base_url}/api/prompt/enhance",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST"
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req, timeout=5)
            self.assertEqual(ctx.exception.code, 400)

    def test_09_modal_dom_and_whitelist_parity(self):
        """Arayüz modalındaki mod/referans/stil seçenekleri backend beyaz listeleriyle birebir eşleşmelidir."""
        html = kaynak.index_html()  # partials/ açılmış birleşik sayfa
        js = kaynak.app_js()  # js/NN_*.js parçaları + app.js, sayfa sırasıyla
        self.assertIn('id="aiPromptModal"', html)
        self.assertIn("openAiPromptModal", js)
        for m in ALLOWED_PROMPT_MODES:
            self.assertIn(f'data-ai-mode="{m}"', html)
        for r in ALLOWED_FRAME_REFS:
            self.assertIn(f'data-ai-ref="{r}"', html)
        for s in ALLOWED_VISUAL_STYLES:
            self.assertIn(f'data-ai-style="{s}"', html)
        for v in ALLOWED_MODEL_VARIANTS:
            self.assertIn(f'data-ai-variant="{v}"', html)
        # Sansurlu/sansursuz secici modal govdesinin en ustunde yer almalidir
        self.assertLess(
            html.index('id="aiModelVariantGrid"'),
            html.index('id="aiModalSourceInput"'),
            "Model turu secici modalin en ustunde olmalidir"
        )

    def test_10_js_dom_ready_no_tdz_reference_error(self):
        """Uygulama betikleri (js/NN_*.js + app.js) DOMContentLoaded baslatmasinda TDZ/ReferenceError olusturmamalidir."""
        js = kaynak.app_js()  # sayfa sirasiyla birlesik
        self.assertLess(
            js.index("const AI_MODE_LABELS"),
            js.index("initPromptEvents();"),
            "AI_MODE_LABELS, initPromptEvents() cagrisindan once tanimlanmalidir"
        )
        node_bin = shutil.which("node")
        if node_bin:
            smoke_script = r"""
const fs = require('fs');
const vm = require('vm');
const APP_FILES = __APP_FILES__;  // js/NN_*.js parcalari + app.js, sayfa sirasiyla
let domReadyCb = null;
const mkEl = (id) => ({
  id: id || '', style: {}, value: '', textContent: '', innerHTML: '',
  checked: true, disabled: false, dataset: {},
  classList: { add: () => {}, remove: () => {}, toggle: () => {}, contains: () => false },
  addEventListener: () => {}, appendChild: () => {},
  querySelector: () => mkEl('sub'), querySelectorAll: () => [],
  focus: () => {}, scrollIntoView: () => {},
});
const cache = {};
const stubDoc = {
  addEventListener: (ev, cb) => { if (ev === 'DOMContentLoaded') domReadyCb = cb; },
  getElementById: (id) => (cache[id] = cache[id] || mkEl(id)),
  querySelector: () => mkEl('qs'), querySelectorAll: () => [],
  createElement: (tag) => mkEl(tag), body: mkEl('body'),
};
let openFn = null;
stubDoc.getElementById('btnAiEnhancePrompt').addEventListener = (ev, fn) => { if (ev === 'click') openFn = fn; };
const ctx = {
  document: stubDoc,
  window: { addEventListener: () => {}, location: { origin: 'http://127.0.0.1:7860' } },
  localStorage: { getItem: () => null, setItem: () => {} },
  fetch: async () => ({ ok: true, json: async () => ({ ready: true, frames: 209, runs: [], presets: [], characters: [], queue: [], telemetry: {} }) }),
  setInterval: () => 1, clearInterval: () => {}, setTimeout: () => 1, clearTimeout: () => {},
  console, navigator: {}, URL, JSON, Math, Date, parseInt, parseFloat, isNaN, Number, String, Boolean, Array, Object, Promise, RegExp, Error,
};
vm.createContext(ctx);
for (const f of APP_FILES) vm.runInContext(fs.readFileSync(f, 'utf8'), ctx, { filename: f });
domReadyCb();
openFn();
if (stubDoc.getElementById('aiPromptModal').style.display !== 'flex') throw new Error('Modal acilmadi');
"""
            proc = subprocess.run([node_bin, "-e", kaynak.node_betigi(smoke_script)], cwd=str(ROOT_DIR), capture_output=True, text=True, timeout=10)
            self.assertEqual(proc.returncode, 0, f"Node DOM smoke test hatasi:\n{proc.stderr}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
