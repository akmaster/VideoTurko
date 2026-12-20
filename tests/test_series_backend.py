#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_series_backend.py: Faz 2 REST API & Z-Image-Turbo Storyboard entegrasyon testleri.
"""

import json
import shutil
import subprocess
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

import studio.server as srv

try:  # birleşik index.html / uygulama betikleri / style.css (bkz. tests/_studio_kaynak.py)
    from tests import _studio_kaynak as kaynak
except ImportError:  # unittest discover -s tests
    import _studio_kaynak as kaynak


def _req(url: str, method: str = "GET", payload: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json", "Content-Length": str(len(data))} if data is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"raw": raw}


class TestSeriesBackendAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = srv.ThreadedHTTPServer(("127.0.0.1", 0), srv.StudioRequestHandler)
        cls.port = cls.server.server_address[1]
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="vt_test_sb_"))
        self.runs = self.tmp / "runs"
        self.series_dir = self.runs / "series"
        self.film_dir = self.runs / "film_jobs"
        self.girdi = self.tmp / "girdi"
        self.series_dir.mkdir(parents=True, exist_ok=True)
        self.film_dir.mkdir(parents=True, exist_ok=True)
        self.girdi.mkdir(parents=True, exist_ok=True)

        self.patches = [
            mock.patch.object(srv, "ROOT", self.tmp),
            mock.patch.object(srv, "RUNS_DIR", self.runs),
            mock.patch.object(srv, "SERIES_DIR", self.series_dir),
            mock.patch.object(srv, "FILM_JOBS_DIR", self.film_dir),
            mock.patch.object(srv, "GIRDI_DIR", self.girdi),
            mock.patch.object(srv, "_is_gpu_busy_for_llm", return_value=False),
            mock.patch.object(srv, "get_active_job", return_value=None),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_01_http_series_crud_lifecycle(self):
        code, empty_res = _req(f"{self.base}/api/series")
        self.assertEqual(code, 200)
        self.assertTrue(empty_res["success"])
        self.assertEqual(empty_res["series"], [])

        code, bad_res = _req(f"{self.base}/api/series/create", "POST", {"title": ""})
        self.assertEqual(code, 400)

        code, created = _req(
            f"{self.base}/api/series/create",
            "POST",
            {
                "title": "Yağmurun İzinde",
                "logline": "Gizli mektubu arayan dedektif",
                "visual_style": "cinema_35mm",
                "aspect": "landscape",
                "storyboard_engine": "z_image_turbo",
            },
        )
        self.assertEqual(code, 200)
        sid = created["series"]["series_id"]

        code, detail = _req(f"{self.base}/api/series/{sid}")
        self.assertEqual(code, 200)
        self.assertEqual(detail["series"]["title"], "Yağmurun İzinde")

        code, miss = _req(f"{self.base}/api/series/../secret")
        self.assertEqual(miss.get("status"), 404)

        code, upd = _req(
            f"{self.base}/api/series/update",
            "POST",
            {"series_id": sid, "aspect": "portrait", "add_episode": True},
        )
        self.assertEqual(code, 200)
        self.assertEqual(upd["series"]["width"], 384)
        self.assertEqual(upd["series"]["height"], 640)
        self.assertEqual(len(upd["series"]["episodes"]), 2)

        code, deleted = _req(f"{self.base}/api/series/delete", "POST", {"series_id": sid})
        self.assertEqual(code, 200)
        code, after = _req(f"{self.base}/api/series/{sid}")
        self.assertEqual(code, 404)

    def test_02_http_cast_upsert_and_portrait_gen(self):
        _, created = _req(f"{self.base}/api/series/create", "POST", {"title": "Cast Test"})
        sid = created["series"]["series_id"]

        # Path traversal reddi
        outside = self.tmp / "secret.png"
        outside.write_bytes(b"PNG")
        code, _ = _req(
            f"{self.base}/api/series/cast",
            "POST",
            {
                "series_id": sid,
                "kind": "character",
                "name": "Kerem",
                "identity_en": "Detective in coat",
                "ref_image": str(outside),
            },
        )
        self.assertEqual(code, 400)

        # Mock sd-cli ile portre üretimi
        fake_sd = self.tmp / "engine" / "sd-cli.exe"
        fake_sd.parent.mkdir(parents=True, exist_ok=True)
        fake_sd.write_bytes(b"EXE")
        fake_zimg = self.tmp / "z_image_turbo-Q8_0.gguf"
        fake_zimg.write_bytes(b"ZIMG")

        def _fake_subproc(cmd, **kwargs):
            m = mock.MagicMock()
            m.returncode = 0
            m.stderr = ""
            if "nvidia-smi" in str(cmd[0]).lower():
                m.stdout = "NVIDIA GeForce RTX 3070 Ti, 500, 8192, 8.6, 560.0, 0, 0"
                return m
            out_idx = cmd.index("-o") + 1
            Path(cmd[out_idx]).write_bytes(b"\x89PNG\r\n\x1a\nFAKEPORTRAIT")
            m.stdout = "done"
            return m

        def _fake_tracked(cmd, **kwargs):
            m = _fake_subproc(cmd, **kwargs)
            return m.returncode, m.stdout, m.stderr

        with mock.patch.object(srv, "get_engine_dir", return_value=fake_sd.parent), \
             mock.patch.object(srv, "check_z_image_ready", return_value=True), \
             mock.patch("studio.series_routes._run_tracked_cmd", side_effect=_fake_tracked):
            code, res = _req(
                f"{self.base}/api/series/cast",
                "POST",
                {
                    "series_id": sid,
                    "kind": "character",
                    "name": "Dedektif Kerem",
                    "identity_en": "Middle-aged Turkish detective in charcoal coat",
                    "generate_portrait": True,
                },
            )
        self.assertEqual(code, 200, res)
        cast_list = res["series"]["cast"]
        self.assertEqual(len(cast_list), 1)
        self.assertTrue(cast_list[0]["ref_url"].startswith("/media/runs/series/"))

    def test_03_http_episode_script_vram_and_mock(self):
        _, created = _req(f"{self.base}/api/series/create", "POST", {"title": "Senaryo Test"})
        sid = created["series"]["series_id"]

        code, _ = _req(f"{self.base}/api/series/episode/script", "POST", {"series_id": sid, "premise_tr": ""})
        self.assertEqual(code, 400)

        with mock.patch.object(srv, "_is_gpu_busy_for_llm", return_value=True):
            code, _ = _req(
                f"{self.base}/api/series/episode/script",
                "POST",
                {"series_id": sid, "episode_no": 1, "premise_tr": "Dedektif kafeye girer", "scene_count": 2},
            )
            self.assertEqual(code, 409)

        fake_qwen = """EPISODE_TITLE: Yağmurlu Kafe
CONTINUITY_OUT: Kerem zarfı masada buldu.
---SCENE 1---
NAME: Giriş
LINK: kesme
CAMERA: dolly_in
CAST_REFS: none
HERO_PROMPT: Moody wet street outside glowing cafe window at night.
SUMMARY_TR: Kerem kafenin önünde durur.
PROMPT: One continuous shot with no cuts, no edits and no transitions, slow dolly-in: detective walks toward glowing cafe glass; audio: rain droplets, footsteps; no music.
---SCENE 2---
NAME: Zarf
LINK: kesme
CAMERA: tracking
CAST_REFS: none
HERO_PROMPT: Close-up moody wooden cafe table under warm pendant lamp with sealed brown envelope.
SUMMARY_TR: Masada gizli zarfı görür.
PROMPT: One continuous shot with no cuts, no edits and no transitions, tracking shot: hand picks up sealed envelope from wet coat table; audio: cafe murmur, paper rustle; no music.
"""
        with mock.patch.object(
            srv,
            "_run_qwen_cli",
            return_value={"success": True, "text": fake_qwen, "duration": 2.1, "model_variant": "censored"},
        ):
            code, res = _req(
                f"{self.base}/api/series/episode/script",
                "POST",
                {
                    "series_id": sid,
                    "episode_no": 1,
                    "premise_tr": "Kerem yağmurlu gecede kafedeki zarfı bulur.",
                    "scene_count": 2,
                    "connection_mode": "storyboard",
                },
            )
        self.assertEqual(code, 200, res)
        ep = res["episode"]
        self.assertEqual(ep["title"], "Yağmurlu Kafe")
        self.assertEqual(len(ep["scenes"]), 2)
        self.assertEqual([s["frames"] for s in ep["scenes"]], [192, 192])

    def test_04_http_storyboard_render_and_img2img_ref(self):
        _, created = _req(f"{self.base}/api/series/create", "POST", {"title": "Storyboard Test"})
        sid = created["series"]["series_id"]

        cast_png = self.girdi / "kerem_hero.png"
        cast_png.write_bytes(b"\x89PNG\r\n\x1a\nCASTHERO")
        _req(
            f"{self.base}/api/series/cast",
            "POST",
            {
                "series_id": sid,
                "asset_id": "char_kerem",
                "kind": "character",
                "name": "Kerem",
                "identity_en": "Detective Kerem in coat",
                "ref_image": "girdi/kerem_hero.png",
            },
        )
        _req(
            f"{self.base}/api/series/update",
            "POST",
            {
                "series_id": sid,
                "episode_no": 1,
                "scenes": [
                    {
                        "name": "Sokak",
                        "baglanti": "kesme",
                        "frames": 192,
                        "cast_ids": ["char_kerem"],
                        "hero_prompt": "Detective standing in rainy alley",
                        "prompt": "One continuous shot with no cuts, walking down rainy alley",
                    }
                ],
            },
        )

        captured_cmds = []
        fake_sd = self.tmp / "engine" / "sd-cli.exe"
        fake_sd.parent.mkdir(parents=True, exist_ok=True)
        fake_sd.write_bytes(b"EXE")
        fake_zimg = self.tmp / "z_image_turbo-Q8_0.gguf"
        fake_zimg.write_bytes(b"ZIMG")

        def _fake_sd_run(cmd, **kwargs):
            m = mock.MagicMock()
            m.returncode = 0
            m.stderr = ""
            if "nvidia-smi" in str(cmd[0]).lower():
                m.stdout = "NVIDIA GeForce RTX 3070 Ti, 500, 8192, 8.6, 560.0, 0, 0"
                return m
            captured_cmds.append(cmd)
            out_idx = cmd.index("-o") + 1
            Path(cmd[out_idx]).write_bytes(b"\x89PNG\r\n\x1a\nSTORYBOARD")
            m.stdout = ""
            return m

        def _fake_sd_tracked(cmd, **kwargs):
            m = _fake_sd_run(cmd, **kwargs)
            return m.returncode, m.stdout, m.stderr

        with mock.patch.object(srv, "get_engine_dir", return_value=fake_sd.parent), \
             mock.patch.object(srv, "check_z_image_ready", return_value=True), \
             mock.patch.object(srv, "Z_IMAGE_DIT", fake_zimg), \
             mock.patch("studio.series_routes._run_tracked_cmd", side_effect=_fake_sd_tracked):
            code, sb_res = _req(
                f"{self.base}/api/series/episode/storyboard",
                "POST",
                {"series_id": sid, "episode_no": 1, "scene_no": 1, "engine": "z_image_turbo"},
            )
        self.assertEqual(code, 200, sb_res)
        self.assertTrue(sb_res["image"]["url"].startswith("/media/runs/series/"))
        self.assertEqual(len(captured_cmds), 1)
        self.assertIn("-i", captured_cmds[0])
        self.assertIn(str(cast_png.resolve()), captured_cmds[0])

        captured_senaryo = {}

        def _fake_launch(senaryo, **kwargs):
            captured_senaryo.update(senaryo)
            return "film_20261125_112000_112233"

        with mock.patch.object(srv, "_launch_film_job", side_effect=_fake_launch), \
             mock.patch.object(srv, "_active_film_thread", None):
            code, rnd = _req(
                f"{self.base}/api/series/episode/render",
                "POST",
                {"series_id": sid, "episode_no": 1, "approval_mode": True},
            )
        self.assertEqual(code, 200, rnd)
        self.assertEqual(rnd["film_id"], "film_20261125_112000_112233")
        self.assertEqual(captured_senaryo["sahneler"][0]["kare"], 192)
        self.assertTrue(captured_senaryo["sahneler"][0]["ilk_kare"].endswith("sb_scene_1.png"))
        self.assertIn("baslik_karti", captured_senaryo)

    def test_05_ui_module_budgets_syntax_and_dom_smoke(self):
        series_js = Path("studio/series.js").read_text(encoding="utf-8")
        series_auto_js = Path("studio/series_auto.js").read_text(encoding="utf-8")
        clip_js = Path("studio/clipboard_upload.js").read_text(encoding="utf-8")
        series_css = Path("studio/series.css").read_text(encoding="utf-8")
        style_css = kaynak.style_css()  # css/NN_*.css parçaları, @import sırasıyla
        html = kaynak.index_html()  # partials/ açılmış birleşik sayfa

        self.assertLessEqual(len(series_js.splitlines()), 500, f"series.js sınırı aşıldı: {len(series_js.splitlines())}")
        self.assertLessEqual(len(series_auto_js.splitlines()), 250, f"series_auto.js sınırı aşıldı: {len(series_auto_js.splitlines())}")
        self.assertLessEqual(len(clip_js.splitlines()), 250, f"clipboard_upload.js sınırı aşıldı: {len(clip_js.splitlines())}")
        self.assertLessEqual(len(series_css.splitlines()), 550, f"series.css sınırı aşıldı: {len(series_css.splitlines())}")
        self.assertIn("series.css?v=20261220_0315", html)
        self.assertIn("clipboard_upload.js?v=20261126_0125", html)
        self.assertIn("series.js?v=20261220_0315", html)
        self.assertIn("series_auto.js?v=20261126_0125", html)
        self.assertIn('id="btnSubmodeMiniSeries"', html)
        self.assertIn('id="miniSeriesContainer"', html)
        self.assertIn('id="btnSeriesAutoSetup"', html)
        self.assertIn('id="seriesAutoSetupModal"', html)
        self.assertIn('id="btnSeriesDeleteEpisode"', html)

        all_css = style_css + "\n" + series_css
        for cls in (
            ".studio-select", ".checkbox-inline", ".form-group", ".form-label",
            ".btn-modal-cancel", ".btn-modal-primary", ".badge-accent", ".badge-neutral",
            ".vt-paste-zone", ".vt-paste-flash", ".btn-paste-mini", ".btn-paste-clipboard", ".upload-mini-thumb",
            ".series-cast-form", ".series-cast-desc-tr", ".sb-tr-ozet", ".series-ep-title-row",
            ".series-auto-hint", ".btn-tr-translate", ".series-ep-video-box",
            "#seriesNewModal .modal-body", "#seriesAutoSetupModal .modal-body", "#seriesCastIdentity",
        ):
            self.assertIn(cls, all_css, f"CSS tanımı eksik: {cls}")

        node = shutil.which("node")
        if not node:
            self.skipTest("node ikilisi yüklü değil")

        for js_file in ("studio/clipboard_upload.js", *kaynak.app_js_dosyalari(), "studio/series.js", "studio/series_refs.js", "studio/series_auto.js"):
            p = subprocess.run([node, "-c", js_file], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, f"{js_file} sözdizimi hatası: {p.stderr}")

        smoke_js = r"""
const fs = require('fs');
const vm = require('vm');
const assert = require('assert');

const APP_FILES = __APP_FILES__;  // js/NN_*.js parçaları + app.js, sayfa sırasıyla
const seriesCode = fs.readFileSync('studio/series.js', 'utf8');
const seriesAutoCode = fs.readFileSync('studio/series_auto.js', 'utf8');
const html = fs.readFileSync(__INDEX_HTML__, 'utf8');  // birleşik index.html

function createClassList(node) {
  const getSet = () => new Set((node._className || '').split(/\s+/).filter(Boolean));
  const sync = (set) => { node._className = [...set].join(' '); };
  return {
    add: (...c) => { const s = getSet(); c.forEach(x => s.add(x)); sync(s); },
    remove: (...c) => { const s = getSet(); c.forEach(x => s.delete(x)); sync(s); },
    toggle: (c, f) => {
      const s = getSet();
      const res = f === undefined ? (s.has(c) ? (s.delete(c), false) : (s.add(c), true)) : (f ? (s.add(c), true) : (s.delete(c), false));
      sync(s); return res;
    },
    contains: (c) => getSet().has(c),
  };
}
const elements = new Map();
function makeEl(id = '', tag = 'div', attrs = {}) {
  const listeners = {};
  let _innerHTML = '';
  const node = {
    id, tagName: tag.toUpperCase(), _className: '',
    get className() { return this._className; }, set className(v) { this._className = String(v || ''); },
    value: attrs.value ?? '', checked: Boolean(attrs.checked), disabled: false, textContent: '',
    get innerHTML() { return _innerHTML; },
    set innerHTML(v) { _innerHTML = String(v); if (_innerHTML === '') this.children = []; },
    dataset: {}, style: {}, children: [],
    appendChild(c) { this.children.push(c); return c; },
    removeChild(c) { this.children = this.children.filter(x => x !== c); return c; },
    addEventListener(t, fn) { (listeners[t] = listeners[t] || []).push(fn); },
    dispatchEvent(evt) { evt = evt || {}; evt.target = evt.target || this; (listeners[evt.type] || []).forEach(fn => fn.call(this, evt)); return true; },
    click() { return this.dispatchEvent({ type: 'click' }); },
    focus() {}, scrollIntoView() {}, select() {}, closest() { return null; },
    querySelector() { return makeEl(); }, querySelectorAll() { return []; },
    setAttribute() {}, getAttribute() { return null; }, removeAttribute() {},
  };
  node.classList = createClassList(node);
  return node;
}
let m; const re = /\bid="([^"]+)"/g;
while ((m = re.exec(html)) !== null) {
  const el = makeEl(m[1]);
  if (m[1] === 'seriesEpSceneCount') el.value = '2';
  if (m[1] === 'seriesEpConnMode') el.value = 'storyboard';
  if (m[1] === 'chkSeriesTitleCard' || m[1] === 'chkSeriesIncludeAudio' || m[1] === 'chkSeriesSingleProcess' || m[1] === 'chkSeriesApprovalMode') el.checked = true;
  elements.set(m[1], el);
}
const docListeners = {}, store = new Map();
const document = {
  getElementById(id) { if (!elements.has(id)) elements.set(id, makeEl(id)); return elements.get(id); },
  querySelector(sel) { return sel.startsWith('#') ? this.getElementById(sel.slice(1)) : makeEl(); },
  querySelectorAll() { return []; },
  createElement(t) { return makeEl('', t); },
  addEventListener(t, fn) { (docListeners[t] = docListeners[t] || []).push(fn); },
  removeEventListener() {}, body: makeEl('body', 'body'), documentElement: makeEl('html', 'html'),
};
const calls = [];
let seriesMock = {
  series_id: 'series_20261125_112000_abcdef',
  title: 'Sisli Liman',
  logline: 'Gizem',
  visual_style: 'cinema_35mm',
  aspect: 'landscape',
  model_variant: 'censored',
  storyboard_engine: 'z_image_turbo',
  include_title_card: true,
  cast: [],
  episodes: [{ episode_no: 1, title: 'Bölüm 1', premise_tr: '', scenes: [] }],
};
const sandbox = {
  console, setTimeout, clearTimeout, setInterval: () => 1, clearInterval: () => {}, URLSearchParams, AbortController,
  confirm: () => true,
  localStorage: { getItem: k => store.get(k) ?? null, setItem: (k, v) => store.set(k, String(v)), removeItem: k => store.delete(k) },
  document, navigator: { clipboard: { writeText: async () => {} } },
  EventSource: function () { return { addEventListener() {}, close() {} }; },
  IntersectionObserver: function () { return { observe() {}, disconnect() {} }; },
  fetch: async (url, opts) => {
    const body = opts && opts.body ? JSON.parse(opts.body) : null;
    calls.push({ url, body });
    if (url === '/api/series') return { ok: true, json: async () => ({ success: true, series: [] }) };
    if (url === '/api/series/blueprint') {
      seriesMock.episodes = [
        { episode_no: 1, title: 'İlk İpucu', premise_tr: 'Türkçe bölüm 1 açıklaması.', scenes: [] },
        { episode_no: 2, title: 'Karanlık Gece', premise_tr: 'Türkçe bölüm 2 açıklaması.', scenes: [] },
      ];
      seriesMock.cast = [{ id: 'char_kerem', kind: 'character', name: 'Kerem', description_tr: 'Türkçe dedektif', identity_en: 'Detective Kerem', ref_url: '' }];
      return { ok: true, json: async () => ({ success: true, series: seriesMock }) };
    }
    if (url === '/api/series/create') return { ok: true, json: async () => ({ success: true, series: seriesMock }) };
    if (url === '/api/series/episode/delete') {
      seriesMock.episodes = seriesMock.episodes
        .filter(e => Number(e.episode_no) !== Number(body.episode_no))
        .map((e, i) => ({ ...e, episode_no: i + 1 }));
      return { ok: true, json: async () => ({ success: true, series: seriesMock }) };
    }
    if (url === '/api/series/translate_prompt') {
      return { ok: true, json: async () => ({ success: true, translated: true, english_text: 'English translated prompt' }) };
    }
    if (url === '/api/series/cast') {
      seriesMock.cast = [{ id: 'char_kerem', kind: 'character', name: body.name, description_tr: body.description_tr || '', identity_en: body.identity_en || 'Detective Kerem', ref_url: '/media/g/k.png' }];
      return { ok: true, json: async () => ({ success: true, series: seriesMock }) };
    }
    if (url === '/api/series/update') return { ok: true, json: async () => ({ success: true, series: seriesMock }) };
    if (url === '/api/series/episode/script') {
      seriesMock.episodes[0].scenes = [
        { scene_no: 1, name: 'S1', baglanti: 'kesme', frames: 192, hero_prompt: 'H1', prompt: 'P1', anlatim_tr: { ozet: 'Türkçe olay özeti' } },
        { scene_no: 2, name: 'S2', baglanti: 'kesme', frames: 192, hero_prompt: 'H2', prompt: 'P2' },
      ];
      return { ok: true, json: async () => ({ success: true, series: seriesMock, episode: seriesMock.episodes[0] }) };
    }
    if (url === '/api/series/episode/storyboard') {
      seriesMock.episodes[0].scenes[body.scene_no - 1].hero_image = `runs/series/sb_${body.scene_no}.png`;
      seriesMock.episodes[0].scenes[body.scene_no - 1].hero_url = `/media/runs/series/sb_${body.scene_no}.png`;
      return { ok: true, json: async () => ({ success: true, series: seriesMock, image: { duration: 1.5, url: `/media/runs/series/sb_${body.scene_no}.png` } }) };
    }
    if (url === '/api/series/episode/render') {
      return { ok: true, json: async () => ({ success: true, film_id: 'film_20261125_112000_aaaaaa', series: seriesMock, message: 'Basladi' }) };
    }
    return { ok: true, json: async () => ({ success: true, ready: true, variants: { censored: { ready: true }, uncensored: { ready: true } } }) };
  },
};
sandbox.window = sandbox; sandbox.globalThis = sandbox;
vm.createContext(sandbox);
for (const f of APP_FILES) vm.runInContext(fs.readFileSync(f, 'utf8'), sandbox, { filename: f });
vm.runInContext(seriesCode, sandbox, { filename: 'studio/series.js' });
vm.runInContext(seriesAutoCode, sandbox, { filename: 'studio/series_auto.js' });
docListeners['DOMContentLoaded'].forEach(fn => fn());

(async () => {
  await new Promise(r => setTimeout(r, 30));
  document.getElementById('btnSubmodeMiniSeries').click();
  assert.strictEqual(document.getElementById('miniSeriesContainer').style.display, 'block');
  assert.strictEqual(document.getElementById('autoFilmContainer').style.display, 'none');

  document.getElementById('btnSeriesAutoSetupEmpty').click();
  assert.strictEqual(document.getElementById('seriesAutoSetupModal').style.display, 'flex');
  document.getElementById('autoSetupStoryInput').value = 'İki dost gizli hazine arar.';
  document.getElementById('btnConfirmAutoSetup').click();
  await new Promise(r => setTimeout(r, 30));
  assert(calls.some(c => c.url === '/api/series/blueprint'));
  assert.strictEqual(document.getElementById('seriesWorkspaceBody').style.display, 'flex');
  assert.strictEqual(document.getElementById('seriesEpisodePremise').value, 'Türkçe bölüm 1 açıklaması.');

  document.getElementById('btnSeriesDeleteEpisode').click();
  await new Promise(r => setTimeout(r, 30));
  assert(calls.some(c => c.url === '/api/series/episode/delete'));
  assert.strictEqual(seriesMock.episodes.length, 1);

  document.getElementById('seriesCastName').value = 'Kerem';
  document.getElementById('seriesCastDescTr').value = 'Yorgun dedektif';
  document.getElementById('seriesCastIdentity').value = 'Detective Kerem in coat';
  document.getElementById('btnSeriesCastSave').click();
  await new Promise(r => setTimeout(r, 30));
  assert.strictEqual(document.getElementById('seriesCastCountBadge').textContent, '1 Varlık');

  document.getElementById('seriesEpisodePremise').value = 'Kerem limana gider';
  document.getElementById('btnSeriesWriteScript').click();
  await new Promise(r => setTimeout(r, 40));
  assert.strictEqual(document.getElementById('seriesScenesBoard').children.length, 2);

  const firstCard = document.getElementById('seriesScenesBoard').children[0];
  const footer = firstCard.children[firstCard.children.length - 1];
  const trBtn = footer.children.find(x => x._className.includes('btn-tr-translate'));
  assert(trBtn, 'TR -> EN butonu sahne kartında bulunamadı');
  trBtn.click();
  await new Promise(r => setTimeout(r, 40));
  assert(calls.some(c => c.url === '/api/series/translate_prompt'));

  document.getElementById('btnSeriesDrawAllStoryboards').click();
  await new Promise(r => setTimeout(r, 60));
  assert.strictEqual(calls.filter(c => c.url === '/api/series/episode/storyboard').length, 2);

  document.getElementById('btnSeriesRenderEpisode').click();
  await new Promise(r => setTimeout(r, 40));
  assert.strictEqual(document.getElementById('autoFilmContainer').style.display, 'block');
  assert.strictEqual(document.getElementById('miniSeriesContainer').style.display, 'none');
  assert(calls.some(c => c.url.includes('film_id=film_20261125_112000_aaaaaa')));
})().catch(e => { console.error(e); process.exit(1); });
"""
        p = subprocess.run([node, "-e", kaynak.node_betigi(smoke_js)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, f"Mini Dizi DOM smoke hatası:\n{p.stderr}\n{p.stdout}")

    def test_06_http_blueprint_ep_delete_and_auto_tr_translate(self):
        fake_bp_raw = """TITLE: Kül ve Deniz
LOGLINE: Genç dalgıç Deniz, batık gemide ailesine ait sırrı keşfeder.
STYLE: cinema_35mm
---CAST---
character | Dalgıç Deniz | Cesur ve inatçı genç dalgıç | Young woman diver in wet dark neoprene suit, rain-slicked face, cinematic amber harbor light
location | Batık Güverte | Derin sulardaki yosunlu batık | Underwater rusted sunken ship deck, volumetric teal rays
---EPISODES---
EP 1 | Derin Çağrı | Deniz batıkta eski bir pusula bulur ve kasabadaki yaşlı kaptana götürür.
EP 2 | Fırtına Öncesi | Kaptan sırrı gizlemeye çalışırken limanda gece baskını yaşanır.
EP 3 | Son Dalış | Deniz gerçeği gün yüzüne çıkarmak için son kez karanlık suya iner.
"""

        # 1) Oto-Showrunner blueprint uç noktası doğrulama & üretim (PNG çizmez)
        code_err, res_err = _req(f"{self.base}/api/series/blueprint", "POST", {"story": ""})
        self.assertEqual(code_err, 400, res_err)
        code_over, _ = _req(f"{self.base}/api/series/blueprint", "POST", {"story": "Deneme", "episode_count": 99})
        self.assertEqual(code_over, 400)

        with mock.patch.object(srv, "_run_qwen_cli", return_value={"success": True, "text": fake_bp_raw, "duration": 2.4}):
            code, bp_res = _req(
                f"{self.base}/api/series/blueprint",
                "POST",
                {"story": "Genç bir dalgıç batık gemide sır keşfeder.", "episode_count": 0, "visual_style": "auto"},
            )
        self.assertEqual(code, 200, bp_res)
        series_obj = bp_res["series"]
        sid = series_obj["series_id"]
        self.assertEqual(series_obj["title"], "Kül ve Deniz")
        self.assertEqual(len(series_obj["cast"]), 2)
        self.assertEqual(series_obj["cast"][0]["description_tr"], "Cesur ve inatçı genç dalgıç")
        self.assertEqual([e["episode_no"] for e in series_obj["episodes"]], [1, 2, 3])
        self.assertIn("pusula bulur", series_obj["episodes"][0]["premise_tr"])

        # 2) Bölüm silme (2'yi sil, kalanları 1..2 yap; son 1 bölüm kalınca 400)
        code, del_res = _req(f"{self.base}/api/series/episode/delete", "POST", {"series_id": sid, "episode_no": 2})
        self.assertEqual(code, 200, del_res)
        self.assertEqual([e["episode_no"] for e in del_res["series"]["episodes"]], [1, 2])
        self.assertEqual(del_res["series"]["episodes"][1]["title"], "Son Dalış")

        code, del_res2 = _req(f"{self.base}/api/series/episode/delete", "POST", {"series_id": sid, "episode_no": 2})
        self.assertEqual(code, 200, del_res2)
        code_last, last_err = _req(f"{self.base}/api/series/episode/delete", "POST", {"series_id": sid, "episode_no": 1})
        self.assertEqual(code_last, 400, last_err)

        # 3) Manuel TR -> EN çeviri uç noktası
        with mock.patch.object(srv, "_run_qwen_cli", return_value={"success": True, "text": "Static 35mm harbor dock at night, heavy mist"}):
            code, tr_res = _req(
                f"{self.base}/api/series/translate_prompt",
                "POST",
                {"series_id": sid, "text": "Gece sisli liman iskelesi, dramatik ışık", "kind": "hero_image"},
            )
        self.assertEqual(code, 200, tr_res)
        self.assertTrue(tr_res["translated"])
        self.assertEqual(tr_res["english_text"], "Static 35mm harbor dock at night, heavy mist")

        code, en_res = _req(
            f"{self.base}/api/series/translate_prompt",
            "POST",
            {"series_id": sid, "text": "Wide shot of sunken iron ship deck", "kind": "hero_image"},
        )
        self.assertEqual(code, 200, en_res)
        self.assertFalse(en_res["translated"])

        # 4) Cast kaydında Türkçe tarifi otomatik İngilizceye çevir (description_tr korunur)
        with mock.patch.object(srv, "_run_qwen_cli", return_value={"success": True, "text": "Old weathered Turkish captain with white beard and knit cap"}):
            code, cast_res = _req(
                f"{self.base}/api/series/cast",
                "POST",
                {"series_id": sid, "kind": "character", "name": "Kaptan Salih", "description_tr": "Beyaz sakallı yorgun yaşlı kaptan"},
            )
        self.assertEqual(code, 200, cast_res)
        salih = next(c for c in cast_res["series"]["cast"] if c["name"] == "Kaptan Salih")
        self.assertEqual(salih["description_tr"], "Beyaz sakallı yorgun yaşlı kaptan")
        self.assertIn("Old weathered Turkish captain", salih["identity_en"])

        # 5) Storyboard ve Render öncesi Türkçe sahne istemi otomatik İngilizceye çevrilir
        srv.series_manager.save_episode_draft(
            self.series_dir,
            sid,
            1,
            scenes=[{
                "scene_no": 1,
                "name": "İskele Sahnesi",
                "hero_prompt": "Yağmurlu gecede yaşlı kaptan iskele fenerinin altında durur",
                "prompt": "Yağmurlu gecede yaşlı kaptan kameraya yürür, yağmur ve dalga sesi; müzik yok",
                "anlatim_tr": {"ozet": "Kaptan limana gelir."},
                "frames": 192,
                "baglanti": "kesme",
            }],
        )

        fake_sd = self.tmp / "sd-cli.exe"
        fake_sd.write_bytes(b"fake")
        fake_zimg = self.tmp / "z_image_turbo-Q8_0.gguf"
        fake_zimg.write_bytes(b"fake")
        captured_cmds = []

        def _fake_sd_run(cmd, **kwargs):
            m = mock.MagicMock()
            m.returncode = 0
            m.stderr = ""
            if "nvidia-smi" in str(cmd[0]).lower():
                m.stdout = "NVIDIA GeForce RTX 3070 Ti, 500, 8192, 8.6, 560.0, 0, 0"
                return m
            captured_cmds.append(cmd)
            Path(cmd[cmd.index("-o") + 1]).write_bytes(b"\x89PNG\r\n\x1a\nSB_TR")
            m.stdout = ""
            return m

        def _fake_tr_tracked(cmd, **kwargs):
            m = _fake_sd_run(cmd, **kwargs)
            return m.returncode, m.stdout, m.stderr

        with mock.patch.object(srv, "_run_qwen_cli", return_value={"success": True, "text": "Old captain standing beneath harbor lantern on a rainy night"}), \
             mock.patch.object(srv, "get_engine_dir", return_value=fake_sd.parent), \
             mock.patch.object(srv, "check_z_image_ready", return_value=True), \
             mock.patch.object(srv, "Z_IMAGE_DIT", fake_zimg), \
             mock.patch("studio.series_routes._run_tracked_cmd", side_effect=_fake_tr_tracked):
            code, sb_tr = _req(
                f"{self.base}/api/series/episode/storyboard",
                "POST",
                {"series_id": sid, "episode_no": 1, "scene_no": 1, "engine": "z_image_turbo"},
            )
        self.assertEqual(code, 200, sb_tr)
        p_idx = captured_cmds[0].index("-p") + 1
        self.assertIn("Old captain standing beneath harbor lantern", captured_cmds[0][p_idx])
        self.assertNotIn("yağmurlu", captured_cmds[0][p_idx].lower())
        self.assertIn("Old captain standing beneath harbor lantern", sb_tr["episode"]["scenes"][0]["hero_prompt"])

        captured_senaryo = {}
        def _fake_launch(senaryo, **kwargs):
            captured_senaryo.update(senaryo)
            return "film_20261125_114000_tr2en"

        with mock.patch.object(srv, "_run_qwen_cli", return_value={"success": True, "text": "One continuous shot: old captain walks on rainy pier; audio: rain, waves; no music"}), \
             mock.patch.object(srv, "_launch_film_job", side_effect=_fake_launch), \
             mock.patch.object(srv, "_active_film_thread", None):
            code, rnd_tr = _req(
                f"{self.base}/api/series/episode/render",
                "POST",
                {"series_id": sid, "episode_no": 1, "approval_mode": True},
            )
        self.assertEqual(code, 200, rnd_tr)
        self.assertIn("One continuous shot: old captain walks", captured_senaryo["sahneler"][0]["istem"])
        self.assertNotIn("yağmurlu", captured_senaryo["sahneler"][0]["istem"].lower())
        self.assertIn("One continuous shot: old captain walks", rnd_tr["series"]["episodes"][0]["scenes"][0]["prompt"])

    def test_07_clipboard_paste_all_upload_zones(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node ikilisi yüklü değil")

        paste_smoke_js = r"""
const fs = require('fs');
const vm = require('vm');
const assert = require('assert');

const clipCode = fs.readFileSync('studio/clipboard_upload.js', 'utf8');
const APP_FILES = __APP_FILES__;  // js/NN_*.js parçaları + app.js, sayfa sırasıyla
const seriesCode = fs.readFileSync('studio/series.js', 'utf8');
const seriesRefsCode = fs.readFileSync('studio/series_refs.js', 'utf8');
const html = fs.readFileSync(__INDEX_HTML__, 'utf8');  // birleşik index.html

function createClassList(node) {
  const getSet = () => new Set((node._className || '').split(/\s+/).filter(Boolean));
  const sync = (set) => { node._className = [...set].join(' '); };
  return {
    add: (...c) => { const s = getSet(); c.forEach(x => s.add(x)); sync(s); },
    remove: (...c) => { const s = getSet(); c.forEach(x => s.delete(x)); sync(s); },
    toggle: (c, f) => {
      const s = getSet();
      const res = f === undefined ? (s.has(c) ? (s.delete(c), false) : (s.add(c), true)) : (f ? (s.add(c), true) : (s.delete(c), false));
      sync(s); return res;
    },
    contains: (c) => getSet().has(c),
  };
}
const elements = new Map();
function makeEl(id = '', tag = 'div') {
  const listeners = {};
  const attrs = {};
  const node = {
    id, tagName: tag.toUpperCase(), nodeType: 1, _className: '',
    get className() { return this._className; }, set className(v) { this._className = String(v || ''); },
    value: '', checked: false, disabled: false, textContent: '', innerHTML: '', src: '',
    style: {}, dataset: {}, children: [], parentNode: null, parentElement: null,
    appendChild(c) { c.parentNode = this; c.parentElement = this; this.children.push(c); return c; },
    removeChild(c) { this.children = this.children.filter(x => x !== c); return c; },
    remove() { if (this.parentNode && this.parentNode.removeChild) this.parentNode.removeChild(this); },
    contains(t) { if (t === this) return true; return this.children.some(c => c.contains ? c.contains(t) : c === t); },
    closest() { return null; },
    addEventListener(t, fn) { (listeners[t] = listeners[t] || []).push(fn); },
    dispatchEvent(evt) { evt = evt || {}; evt.target = evt.target || this; (listeners[evt.type] || []).forEach(fn => fn.call(this, evt)); return true; },
    click() { return this.dispatchEvent({ type: 'click', preventDefault() {}, stopPropagation() {} }); },
    focus() { document.activeElement = this; }, scrollIntoView() {}, select() {},
    getContext() { return { clearRect(){}, fillRect(){}, drawImage(){}, save(){}, restore(){}, beginPath(){}, clip(){}, rect(){}, stroke(){}, fillStyle: '', strokeStyle: '' }; },
    toDataURL() { return 'data:image/png;base64,iVBORw=='; },
    setAttribute(k, v) { attrs[k] = String(v); }, getAttribute(k) { return attrs[k] ?? null; }, removeAttribute(k) { delete attrs[k]; },
    querySelector() { return makeEl(); }, querySelectorAll() { return []; },
  };
  node.classList = createClassList(node);
  return node;
}
let m; const re = /\bid="([^"]+)"/g;
while ((m = re.exec(html)) !== null) elements.set(m[1], makeEl(m[1]));

const g = (id) => { if (!elements.has(id)) elements.set(id, makeEl(id)); return elements.get(id); };
g('collageModal').style.display = 'none';
g('characterModal').style.display = 'none';
g('miniSeriesContainer').style.display = 'none';
g('seriesWorkspaceBody').style.display = 'none';
g('collageModal').appendChild(g('collageDropzone0'));
g('collageModal').appendChild(g('collageDropzone1'));
g('collageModal').appendChild(g('collageDropzone2'));
g('collageModal').appendChild(g('collageDropzone3'));
g('characterModal').appendChild(g('charFaceDropzone'));
g('miniSeriesContainer').appendChild(g('seriesWorkspaceBody'));
g('seriesWorkspaceBody').appendChild(g('seriesCastDropzone'));

const docListeners = {}, store = new Map(), uploads = [];
const document = {
  activeElement: null,
  body: makeEl('body', 'body'), documentElement: makeEl('html', 'html'),
  getElementById: g,
  querySelector(sel) { return sel.startsWith('#') ? g(sel.slice(1)) : makeEl(); },
  querySelectorAll() { return []; },
  createElement(t) { return makeEl('', t); },
  addEventListener(t, fn) { (docListeners[t] = docListeners[t] || []).push(fn); },
  removeEventListener() {},
};

class MockFormData { constructor() { this.fields = {}; } append(k, v) { this.fields[k] = v; } }
class MockFileReader { readAsDataURL() { setTimeout(() => this.onload && this.onload({ target: { result: 'data:image/png;base64,iVBORw==' } }), 2); } }
class MockImage {
  constructor() { this.naturalWidth = 640; this.naturalHeight = 384; this.width = 640; this.height = 384; }
  set src(v) { this._src = v; setTimeout(() => this.onload && this.onload(), 2); }
  get src() { return this._src; }
}
class MockFile {
  constructor(parts, name, opts = {}) { this.parts = parts; this.name = name || ''; this.type = opts.type || 'image/png'; }
}

const sandbox = {
  console, setTimeout, clearTimeout, setInterval: () => 1, clearInterval: () => {}, URLSearchParams, AbortController,
  FormData: MockFormData, FileReader: MockFileReader, Image: MockImage, File: MockFile,
  URL: { createObjectURL: () => 'blob:mock', revokeObjectURL: () => {} },
  getComputedStyle: (n) => n.style || {},
  localStorage: { getItem: k => store.get(k) ?? null, setItem: (k, v) => store.set(k, String(v)), removeItem: k => store.delete(k) },
  document,
  navigator: {
    clipboard: {
      writeText: async () => {},
      read: async () => [{ types: ['image/png'], getType: async () => new MockFile(['x'], 'clip_api.png', { type: 'image/png' }) }],
    },
  },
  EventSource: function () { return { addEventListener() {}, close() {} }; },
  IntersectionObserver: function () { return { observe() {}, disconnect() {} }; },
  fetch: async (url, opts) => {
    if (url === '/api/upload') {
      const isJson = typeof opts?.body === 'string';
      const parsed = isJson ? JSON.parse(opts.body) : opts.body.fields;
      const idx = uploads.length + 1;
      uploads.push({ isJson, parsed });
      return { ok: true, json: async () => ({ success: true, path: `girdi/p_${idx}.png`, filepath: `girdi/p_${idx}.png`, preview_url: `/media/girdi/p_${idx}.png` }) };
    }
    if (url === '/api/series') {
      return {
        ok: true,
        json: async () => ({
          success: true,
          series: [{ series_id: 'series_20261126_012500_abcdef', title: 'Test', cast: [], episodes: [{ episode_no: 1, title: 'B1', scenes: [] }] }],
        }),
      };
    }
    return { ok: true, json: async () => ({ success: true, ready: true, variants: { censored: { ready: true }, uncensored: { ready: true } } }) };
  },
};
sandbox.window = sandbox; sandbox.globalThis = sandbox;
vm.createContext(sandbox);
vm.runInContext(clipCode, sandbox, { filename: 'studio/clipboard_upload.js' });
for (const f of APP_FILES) vm.runInContext(fs.readFileSync(f, 'utf8'), sandbox, { filename: f });
vm.runInContext(seriesCode, sandbox, { filename: 'studio/series.js' });
vm.runInContext(seriesRefsCode, sandbox, { filename: 'studio/series_refs.js' });
docListeners['DOMContentLoaded'].forEach(fn => fn());

const firePaste = (items) => {
  let prevented = false;
  const evt = { clipboardData: { items, files: [] }, preventDefault() { prevented = true; } };
  (docListeners['paste'] || []).forEach(fn => fn(evt));
  return prevented;
};

(async () => {
  await new Promise(r => setTimeout(r, 30));
  assert.deepStrictEqual(
    [...sandbox.vtImageClipboard.getRegisteredZones()],
    ['init', 'end', 'char_face', 'collage_0', 'collage_1', 'collage_2', 'collage_3', 'series_cast']
  );

  // 1. Metin yapıştırma engellenmemeli
  const textPrev = firePaste([{ kind: 'string', type: 'text/plain', getAsFile: () => null }]);
  assert.strictEqual(textPrev, false);

  // 2. İlk Kare boşken Ctrl+V -> init
  assert.strictEqual(firePaste([{ kind: 'file', type: 'image/png', getAsFile: () => new MockFile(['a'], 'init.png') }]), true);
  await new Promise(r => setTimeout(r, 20));
  assert.strictEqual(g('initPreviewBox').style.display, 'block');
  assert.strictEqual(uploads.length, 1);

  // 3. İlk Kare doluyken Ctrl+V -> end
  assert.strictEqual(firePaste([{ kind: 'file', type: 'image/png', getAsFile: () => new MockFile(['b'], 'end.png') }]), true);
  await new Promise(r => setTimeout(r, 20));
  assert.strictEqual(g('endPreviewBox').style.display, 'block');
  assert.strictEqual(uploads.length, 2);

  // 4. Hover üstünlüğü -> initDropzone üzerine gelince yeniden init güncellenir
  g('initDropzone').dispatchEvent({ type: 'mouseenter' });
  firePaste([{ kind: 'file', type: 'image/png', getAsFile: () => new MockFile(['c'], 'hover_init.png') }]);
  await new Promise(r => setTimeout(r, 20));
  assert.strictEqual(uploads.length, 3);
  g('initDropzone').dispatchEvent({ type: 'mouseleave' });

  // 5. Kolaj modalı açıkken Ctrl+V -> 0. ve 1. yuvaya, Panodan butonuyla 2. yuvaya doldurur
  g('collageModal').style.display = 'flex';
  assert.strictEqual(firePaste([{ kind: 'file', type: 'image/png', getAsFile: () => new MockFile(['k0'], 'k0.png') }]), true);
  await new Promise(r => setTimeout(r, 25));
  assert.strictEqual(g('slotPreview0').style.display, 'block');
  assert.strictEqual(firePaste([{ kind: 'file', type: 'image/png', getAsFile: () => new MockFile(['k1'], 'k1.png') }]), true);
  await new Promise(r => setTimeout(r, 25));
  assert.strictEqual(g('slotPreview1').style.display, 'block');
  g('btnPasteCollageClipboard').click();
  await new Promise(r => setTimeout(r, 25));
  assert.strictEqual(g('slotPreview2').style.display, 'block');
  g('collageModal').style.display = 'none';

  // 6. Karakter modalı açıkken Ctrl+V -> char_face
  g('characterModal').style.display = 'flex';
  assert.strictEqual(firePaste([{ kind: 'file', type: 'image/png', getAsFile: () => new MockFile(['cf'], 'face.png') }]), true);
  await new Promise(r => setTimeout(r, 25));
  assert.strictEqual(uploads.length, 4);
  assert.strictEqual(g('charFacePreviewImg').style.display, 'inline-block');
  g('characterModal').style.display = 'none';

  // 7. Mini Dizi Stüdyosu içinde odaklıyken Ctrl+V -> series_cast
  g('miniSeriesContainer').style.display = 'block';
  g('seriesWorkspaceBody').style.display = 'flex';
  g('seriesCastDropzone').focus();
  assert.strictEqual(firePaste([{ kind: 'file', type: 'image/png', getAsFile: () => new MockFile(['sc'], 'cast.png') }]), true);
  await new Promise(r => setTimeout(r, 25));
  assert.strictEqual(uploads.length, 5);
  assert.strictEqual(uploads[4].isJson, true);
  assert.strictEqual(g('seriesCastPreviewImg').style.display, 'inline-block');
  process.exit(0);
})().catch(e => { console.error(e); process.exit(1); });
"""
        p = subprocess.run([node, "-e", kaynak.node_betigi(paste_smoke_js)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, f"Pano/Ctrl+V DOM testi hatası:\n{p.stderr}\n{p.stdout}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
