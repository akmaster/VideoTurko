import json
import re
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


HOST = "127.0.0.1"


def _http_post_json(url: str, payload: dict, timeout: int = 10) -> tuple[int, dict]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json", "Content-Length": str(len(data))},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            body = json.loads(raw)
        except Exception:
            body = {"raw": raw}
        return e.code, body


class TestOtomatikFilmAI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = srv.ThreadedHTTPServer((HOST, 0), srv.StudioRequestHandler)
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://{HOST}:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_01_parse_qwen_film_script_blocks_zincir(self):
        raw = """TITLE: Yağmurlu Takip
CHARACTER: Young Turkish detective in a dark wet trench coat and scarf
---SCENE 1---
NAME: Sokak Açılışı
LINK: metin
FRAMES: 209
SUMMARY_TR: Dedektif yağmurlu ara sokakta yürümeye başlar.
PROMPT: One continuous shot with no cuts, no edits and no transitions, tracking shot: a wet cobblestone alley at night, warm streetlamp glow. [0 to 2.2 s] Detective steps forward. [2.2 to 4.4 s] Coat collar turns up. [4.4 to 6.5 s] Looks toward neon corner. [6.5 to 8.7 s] Walks deeper into mist; natural rain soundscape, distant footsteps; no music.
---SCENE 2---
NAME: Köşe Dönüşü
LINK: zincir
FRAMES: 192
SUMMARY_TR: Aynı kıyafetlerle köşeden dönerek gölgeyi izler.
PROMPT: One continuous shot with no cuts, no edits and no transitions, medium tracking shot: camera stays behind the detective turning the corner into the bright neon passage; footsteps on wet stone; no music.
---SCENE 3---
NAME: Kapı Önü
LINK: kesme
FRAMES: 209
SUMMARY_TR: Ahşap kapının önünde durur.
PROMPT: One continuous shot with no cuts, no edits and no transitions, slow push-in: pauses before an iron-studded wooden door; heavy rain droplets; no music.
"""
        parsed = srv.parse_qwen_film_script(raw, scene_count=3, connection_mode="zincir")
        self.assertEqual(parsed["title"], "Yağmurlu Takip")
        self.assertIn("trench coat", parsed["character_note"])
        self.assertEqual(len(parsed["scenes"]), 3)

        s1, s2, s3 = parsed["scenes"]
        self.assertEqual(s1["baglanti"], "metin")
        self.assertEqual(s1["frames"], 209)
        self.assertEqual(s1["anlatim_tr"]["ozet"], "Dedektif yağmurlu ara sokakta yürümeye başlar.")

        # zincir modunda sahne 2 ve 3 zincir/192 kare olur ve "first frame" bağlamı zorlanır
        self.assertEqual(s2["baglanti"], "zincir")
        self.assertEqual(s2["frames"], 192)
        self.assertIn("first frame", s2["prompt"].lower())
        self.assertEqual(s3["baglanti"], "zincir")
        self.assertEqual(s3["frames"], 192)
        self.assertIn("first frame", s3["prompt"].lower())

    def test_02_parse_qwen_film_script_kesme_karma_and_json_fallback(self):
        raw_karma = """TITLE: Karma Sahne Testi
CHARACTER: Female astronaut in white reflective suit
---SCENE 1---
NAME: Kask Açılışı
LINK: metin
FRAMES: 209
SUMMARY_TR: Astronot yüzünü gösterir.
PROMPT: One continuous shot with no cuts, dolly forward in white lab.
---SCENE 2---
NAME: Koridor Geçişi
LINK: kesme
FRAMES: 209
SUMMARY_TR: Geniş koridorda yürür.
PROMPT: One continuous shot with no cuts, wide camera across silver corridor.
---SCENE 3---
NAME: Hava Kilidi
LINK: zincir
FRAMES: 192
SUMMARY_TR: Aynı kare devamında hava kilidine girer.
PROMPT: One continuous shot with no cuts, enters airlock steadily.
"""
        res_karma = srv.parse_qwen_film_script(raw_karma, scene_count=3, connection_mode="karma")
        self.assertEqual([s["baglanti"] for s in res_karma["scenes"]], ["metin", "kesme", "zincir"])
        self.assertEqual([s["frames"] for s in res_karma["scenes"]], [209, 209, 192])

        res_kesme = srv.parse_qwen_film_script(raw_karma, scene_count=3, connection_mode="kesme")
        self.assertEqual([s["baglanti"] for s in res_kesme["scenes"]], ["metin", "kesme", "kesme"])
        self.assertEqual([s["frames"] for s in res_kesme["scenes"]], [209, 209, 209])

        raw_json = """```json
{
  "baslik": "JSON Yedek Film",
  "karakter": "Old watchmaker wearing brass loupe",
  "sahneler": [
    {"ad": "Başlangıç", "baglanti": "metin", "ozet": "Saatçi masada çalışır", "istem": "One continuous shot with no cuts, close-up watch gears."},
    {"ad": "Final", "baglanti": "zincir", "ozet": "Saati kaldırır", "istem": "One continuous shot with no cuts, lifts golden pocket watch."}
  ]
}
```"""
        res_json = srv.parse_qwen_film_script(raw_json, scene_count=2, connection_mode="zincir")
        self.assertEqual(res_json["title"], "JSON Yedek Film")
        self.assertIn("watchmaker", res_json["character_note"])
        self.assertEqual(len(res_json["scenes"]), 2)
        self.assertEqual(res_json["scenes"][0]["frames"], 209)
        self.assertEqual(res_json["scenes"][1]["baglanti"], "zincir")
        self.assertEqual(res_json["scenes"][1]["frames"], 192)
        self.assertIn("first frame", res_json["scenes"][1]["prompt"].lower())

    def test_03_build_qwen_system_prompt_character_context(self):
        sys_without = srv.build_qwen_system_prompt(mode="slices", character_context="")
        self.assertNotIn("CHARACTER & WORLD CONTINUITY", sys_without)

        sys_with = srv.build_qwen_system_prompt(
            mode="slices",
            character_context="Detective Kerem wearing dark trench coat in rainy Istanbul",
        )
        self.assertIn("CHARACTER & SCENE CONTINUITY REFERENCE", sys_with)
        self.assertIn("Detective Kerem wearing dark trench coat", sys_with)

    def test_04_is_gpu_busy_for_llm_respects_onay_bekliyor(self):
        fake_thread_alive = mock.MagicMock()
        fake_thread_alive.is_alive.return_value = True

        with tempfile.TemporaryDirectory() as td:
            film_root = Path(td)
            job_dir = film_root / "film_test_01"
            job_dir.mkdir(parents=True, exist_ok=True)
            durum_file = job_dir / "film_durum.json"

            with mock.patch.object(srv, "get_active_job", return_value=None), \
                 mock.patch.object(srv, "FILM_JOBS_DIR", film_root), \
                 mock.patch.object(srv, "_active_film_id", "film_test_01"), \
                 mock.patch.object(srv, "_active_film_thread", fake_thread_alive):
                durum_file.write_text(json.dumps({"durum": "onay_bekliyor"}), encoding="utf-8")
                self.assertFalse(srv._is_gpu_busy_for_llm(), "LLM must be allowed during onay_bekliyor pause")

                durum_file.write_text(json.dumps({"durum": "calisiyor"}), encoding="utf-8")
                self.assertTrue(srv._is_gpu_busy_for_llm(), "LLM must be blocked while film actively runs")

            with mock.patch.object(srv, "get_active_job", return_value={"job_id": "job_123"}), \
                 mock.patch.object(srv, "_active_film_id", None), \
                 mock.patch.object(srv, "_active_film_thread", None):
                self.assertTrue(srv._is_gpu_busy_for_llm())

    def test_05_http_film_generate_script_validation_and_vram_guard(self):
        code, body = _http_post_json(f"{self.base_url}/api/film/generate_script", {"story": "   "})
        self.assertEqual(code, 400)
        self.assertEqual(body.get("status"), 400)
        self.assertIn("error", body)

        code, _ = _http_post_json(f"{self.base_url}/api/film/generate_script", {"story": "x" * 10001})
        self.assertEqual(code, 400)

        for bad_payload in [
            {"story": "kısa hikaye", "scene_count": 1},
            {"story": "kısa hikaye", "scene_count": 9},
            {"story": "kısa hikaye", "scene_count": 3, "connection_mode": "invalid"},
            {"story": "kısa hikaye", "scene_count": 3, "model_variant": "unknown"},
            {"story": "kısa hikaye", "scene_count": 3, "visual_style": "invalid_style"},
        ]:
            code, _ = _http_post_json(f"{self.base_url}/api/film/generate_script", bad_payload)
            self.assertEqual(code, 400, f"Expected 400 for {bad_payload}")

        with mock.patch.object(srv, "_is_gpu_busy_for_llm", return_value=True):
            code, body = _http_post_json(
                f"{self.base_url}/api/film/generate_script",
                {"story": "Gece sokakta yürüyen dedektif", "scene_count": 3},
            )
            self.assertEqual(code, 409)
            self.assertEqual(body.get("status"), 409)
            self.assertIn("error", body)

    def test_06_http_film_generate_script_mock_success(self):
        fake_raw = """TITLE: Sisli Liman
CHARACTER: Captain Ahmet in navy peacoat
---SCENE 1---
NAME: İskele
LINK: metin
FRAMES: 209
SUMMARY_TR: Kaptan iskelede yürür.
PROMPT: One continuous shot with no cuts, tracking along misty pier at dawn; foghorn audio; no music.
---SCENE 2---
NAME: Tekne
LINK: zincir
FRAMES: 192
SUMMARY_TR: Aynı kare devamında tekneye biner.
PROMPT: One continuous shot with no cuts, steps onto wooden boat deck; creaking wood and waves; no music.
"""
        with mock.patch.object(
            srv,
            "_run_qwen_cli",
            return_value={"success": True, "text": fake_raw, "duration": 2.4, "model_variant": "uncensored"},
        ):
            code, data = _http_post_json(
                f"{self.base_url}/api/film/generate_script",
                {
                    "story": "Sisli limanda sabah tekneye binen kaptan.",
                    "scene_count": 2,
                    "model_variant": "uncensored",
                    "connection_mode": "zincir",
                    "visual_style": "cinema_35mm",
                    "include_audio": True,
                },
            )
        self.assertEqual(code, 200)
        self.assertTrue(data.get("success"))
        self.assertEqual(data.get("title"), "Sisli Liman")
        self.assertEqual(data.get("model_variant"), "uncensored")
        self.assertEqual(len(data.get("scenes", [])), 2)
        self.assertEqual(data["scenes"][0]["frames"], 209)
        self.assertEqual(data["scenes"][1]["frames"], 192)
        self.assertEqual(data["scenes"][1]["baglanti"], "zincir")
        self.assertIn("first frame", data["scenes"][1]["prompt"].lower())

    def test_07_dom_ids_cache_buster_and_node_smoke(self):
        html = kaynak.index_html()  # partials/ açılmış birleşik sayfa
        app_js = kaynak.app_js()  # js/NN_*.js parçaları + app.js, sayfa sırasıyla

        # Damga her arayüz değişikliğinde yükselir (birden çok kişi yazar): sabit değer değil, yeni tasarımdan eski olmaması aranır
        for dosya, en_eski in (("style.css", "20261223_0000"), ("app.js", "20261220_0330"), ("js/23_oto_film.js", "20261223_0000")):
            damga = re.search(re.escape(dosya) + r'\?v=(\d{8}_\d{4})"', html)
            self.assertIsNotNone(damga, f"{dosya}: sürüm damgası yok")
            self.assertGreaterEqual(damga.group(1), en_eski, dosya)
        self.assertEqual(html.count("Bütün sahneler için not"), 1)

        with urllib.request.urlopen(f"{self.base_url}/favicon.ico", timeout=5) as fav:
            self.assertEqual(fav.status, 200)
            self.assertIn("image/svg+xml", fav.headers.get("Content-Type", ""))
            self.assertIn(b"<svg", fav.read())

        required_ids = [
            "autoFilmCharacterNote",
            "btnAutoFilmAiWriter",
            "btnAutoFilmBatchEnhance",
            "filmSahneIstem",
            "btnFilmIstemCevir",
            "btnApproveScene",
            "btnRetryScene",
            "autoFilmAiWriterModal",
            "aiFilmVariantGrid",
            "aiFilmStoryInput",
            "aiFilmSceneCount",
            "aiFilmConnectionMode",
            "aiFilmVisualStyle",
            "chkAiFilmIncludeAudio",
            "btnCloseAutoFilmAiWriterModal",
            "btnCancelAutoFilmAiWriterModal",
            "btnConfirmAutoFilmAiWriter",
            "btnConfirmAutoFilmAiWriterText",
        ]
        for eid in required_ids:
            self.assertIn(f'id="{eid}"', html)
            self.assertIn(eid, app_js)

        node = shutil.which("node")
        if not node:
            self.skipTest("node ikilisi yüklü değil")

        for js_file in kaynak.app_js_dosyalari():
            syntax = subprocess.run([node, "-c", js_file], capture_output=True, text=True)
            self.assertEqual(syntax.returncode, 0, f"{js_file}: {syntax.stderr}")

    def test_08_node_dom_film_ai_flows(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node ikilisi yüklü değil")

        smoke_js = r"""
const fs = require('fs');
const vm = require('vm');
const assert = require('assert');

const APP_FILES = __APP_FILES__;  // js/NN_*.js parçaları + app.js, sayfa sırasıyla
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
      sync(s);
      return res;
    },
    contains: (c) => getSet().has(c),
  };
}

const elements = new Map();
function walkFind(root, predicate, out = []) {
  for (const ch of root.children || []) {
    if (predicate(ch)) out.push(ch);
    walkFind(ch, predicate, out);
  }
  return out;
}

function makeElement(id = '', tag = 'div', attrs = {}) {
  const listeners = {};
  const qsCache = new Map();
  let _innerHTML = '';
  const node = {
    id,
    tagName: tag.toUpperCase(),
    _className: (attrs.classes || []).join(' '),
    get className() { return this._className; },
    set className(v) { this._className = String(v || ''); },
    value: attrs.value ?? '',
    checked: Boolean(attrs.checked),
    disabled: false,
    textContent: '',
    get innerHTML() { return _innerHTML; },
    set innerHTML(v) {
      _innerHTML = String(v);
      if (_innerHTML === '') {
        this.children = [];
        qsCache.clear();
      }
    },
    dataset: { ...attrs.dataset },
    style: { setProperty(k, v) { this[k] = v; }, removeProperty(k) { delete this[k]; } },
    children: [],
    parentNode: null,
    _closestMap: {},
    appendChild(child) { this.children.push(child); child.parentNode = this; return child; },
    removeChild(child) { this.children = this.children.filter(x => x !== child); return child; },
    insertAdjacentHTML() {},
    insertAdjacentElement(yer, oge) { return oge; },
    remove() { if (this.parentNode) this.parentNode.removeChild(this); },
    contains(oge) { return oge === this || this.children.some(c => c.contains(oge)); },
    addEventListener(type, fn) { (listeners[type] = listeners[type] || []).push(fn); },
    removeEventListener(type, fn) { if (listeners[type]) listeners[type] = listeners[type].filter(x => x !== fn); },
    dispatchEvent(evt) {
      evt = evt || {};
      evt.target = evt.target || this;
      evt.currentTarget = this;
      evt.preventDefault = evt.preventDefault || (() => {});
      evt.stopPropagation = evt.stopPropagation || (() => {});
      (listeners[evt.type] || []).forEach(fn => fn.call(this, evt));
      return true;
    },
    click() { return this.dispatchEvent({ type: 'click' }); },
    focus() {},
    scrollIntoView() {},
    select() {},
    closest(sel) { return this._closestMap[sel] || null; },
    querySelector(sel) {
      if (id === 'aiFilmVariantGrid') return aiFilmPills[0];
      if (id === 'aiModelVariantGrid') return aiMainVariantPills[0];
      if (id === 'aiModeGrid') return aiModePills[0];
      if (id === 'aiFrameRefGrid') return aiFrameRefPills[0];
      if (id === 'aiVisualStyleGrid') return aiStylePills[0];
      if (sel.startsWith('.')) {
        const cls = sel.slice(1);
        const found = walkFind(this, ch => (ch._className || '').split(/\s+/).includes(cls));
        if (found.length > 0) return found[0];
      }
      if (!qsCache.has(sel)) qsCache.set(sel, makeElement('', 'div'));
      return qsCache.get(sel);
    },
    querySelectorAll(sel) {
      if (id === 'aiFilmVariantGrid' || sel.includes('aiFilmVariantGrid')) return aiFilmPills;
      if (id === 'aiModelVariantGrid' || sel.includes('aiModelVariantGrid')) return aiMainVariantPills;
      if (id === 'aiModeGrid' || sel.includes('aiModeGrid')) return aiModePills;
      if (id === 'aiFrameRefGrid' || sel.includes('aiFrameRefGrid')) return aiFrameRefPills;
      if (id === 'aiVisualStyleGrid' || sel.includes('aiVisualStyleGrid')) return aiStylePills;
      if (sel.startsWith('.')) {
        const cls = sel.slice(1);
        return walkFind(this, ch => (ch._className || '').split(/\s+/).includes(cls));
      }
      return [];
    },
    getBoundingClientRect() { return { top: 0, left: 0, width: 100, height: 30 }; },
    setAttribute(k, v) { attrs[k] = v; },
    getAttribute(k) { return attrs[k] ?? null; },
    removeAttribute(k) { delete attrs[k]; },
    toggleAttribute(k, f) { if (f === undefined ? k in attrs : !f) delete attrs[k]; else attrs[k] = ''; }
  };
  node.classList = createClassList(node);
  return node;
}

const aiMainVariantPills = [
  makeElement('', 'button', { dataset: { aiVariant: 'censored' }, classes: ['btn-ai-pill', 'active'] }),
  makeElement('', 'button', { dataset: { aiVariant: 'uncensored' }, classes: ['btn-ai-pill'] })
];
const aiFilmPills = [
  makeElement('', 'button', { dataset: { aiFilmVariant: 'censored' }, classes: ['btn-ai-pill', 'active'] }),
  makeElement('', 'button', { dataset: { aiFilmVariant: 'uncensored' }, classes: ['btn-ai-pill'] })
];
const aiModePills = [
  makeElement('', 'button', { dataset: { aiMode: 'cinematic' }, classes: ['btn-ai-pill', 'active'] }),
  makeElement('', 'button', { dataset: { aiMode: 'slices' }, classes: ['btn-ai-pill'] }),
  makeElement('', 'button', { dataset: { aiMode: 'short' }, classes: ['btn-ai-pill'] })
];
const aiFrameRefPills = [
  makeElement('', 'button', { dataset: { aiRef: 'none' }, classes: ['btn-ai-pill', 'active'] }),
  makeElement('', 'button', { dataset: { aiRef: 'init_only' }, classes: ['btn-ai-pill'] })
];
const aiStylePills = [
  makeElement('', 'button', { dataset: { aiStyle: 'auto' }, classes: ['btn-ai-pill', 'active'] })
];

const sourceFormGroup = makeElement('', 'div', { classes: ['form-group'] });
const idRegex = /\bid="([^"]+)"/g;
let m;
while ((m = idRegex.exec(html)) !== null) {
  const eid = m[1];
  if (!elements.has(eid)) {
    const el = makeElement(eid);
    if (eid === 'aiFilmSceneCount') el.value = '2';
    if (eid === 'aiFilmConnectionMode') el.value = 'zincir';
    if (eid === 'aiFilmVisualStyle') el.value = 'auto';
    if (eid === 'chkAiFilmIncludeAudio') el.checked = true;
    if (eid === 'aiModalSourceInput') el._closestMap['.alan'] = sourceFormGroup;
    elements.set(eid, el);
  }
}

const docListeners = {};
const store = new Map();
const document = {
  getElementById(id) {
    if (!elements.has(id)) elements.set(id, makeElement(id));
    return elements.get(id);
  },
  querySelector(sel) {
    if (sel.startsWith('#')) return this.getElementById(sel.slice(1));
    return makeElement('', 'div');
  },
  querySelectorAll(sel) {
    if (sel.includes('aiFilmVariantGrid')) return aiFilmPills;
    if (sel.includes('aiModelVariantGrid')) return aiMainVariantPills;
    if (sel.includes('aiModeGrid')) return aiModePills;
    if (sel.includes('aiFrameRefGrid')) return aiFrameRefPills;
    if (sel.includes('aiVisualStyleGrid')) return aiStylePills;
    return [];
  },
  createElement(tag) { return makeElement('', tag); },
  addEventListener(type, fn) { (docListeners[type] = docListeners[type] || []).push(fn); },
  removeEventListener() {},
  body: makeElement('body', 'body'),
  documentElement: makeElement('html', 'html')
};

const fetchCalls = [];
const debugErrors = [];
const sandbox = {
  console: { ...console, debug: (...args) => { if (args.some(a => a instanceof Error)) debugErrors.push(args.map(String).join(' ')); } },
  setTimeout,
  clearTimeout,
  setInterval: () => 1,
  clearInterval: () => {},
  URLSearchParams,
  AbortController,
  localStorage: {
    getItem: (k) => (store.has(k) ? store.get(k) : null),
    setItem: (k, v) => store.set(k, String(v)),
    removeItem: (k) => store.delete(k)
  },
  window: null,
  addEventListener() {},
  removeEventListener() {},
  document,
  navigator: { clipboard: { writeText: async () => {} } },
  EventSource: function () { return { addEventListener() {}, close() {} }; },
  IntersectionObserver: function () { return { observe() {}, disconnect() {} }; },
  fetch: async (url, opts) => {
    const body = opts && opts.body ? JSON.parse(opts.body) : null;
    fetchCalls.push({ url, body });
    if (url.includes('/api/prompt/status')) {
      return { ok: true, json: async () => ({ ready: true, variants: { censored: { ready: true }, uncensored: { ready: true } }, llama_cli: true }) };
    }
    if (url === '/api/film/status' || url.startsWith('/api/film/status?film_id=')) {
      return {
        ok: true,
        json: async () => ({
          success: true,
          is_active: true,
          film: {
            film_id: 'film_active_test', durum: 'onay_bekliyor', asama: 'sahne_1_onay_bekliyor', aktif_sahne: 1, toplam_sahne: 2, bekleyen_sahne: 1,
            sahneler: [
              { sahne: 1, ad: 'Kapi', baglanti: 'metin', kare: 192, sure_sn: 8, tohum: 42, durum: 'onay_bekliyor', cekim_sayisi: 1, etkin_cekim: 1, kapi: 'GECTI', preview_url: '', thumb_url: '' },
              { sahne: 2, ad: 'Oda', baglanti: 'zincir', kare: 192, sure_sn: 8, tohum: 42, durum: 'sirada', cekim_sayisi: 0, etkin_cekim: null, kapi: '', preview_url: '', thumb_url: '' }
            ]
          }
        })
      };
    }
    if (url.startsWith('/api/film/takes?film_id=')) {
      return {
        ok: true,
        json: async () => ({
          success: true, film_id: 'film_active_test', baslik: 'Suren film', ayarlar: { genislik: 640, yukseklik: 384, fps: 24, onayli_mod: true }, surumler: [],
          sahneler: [
            { sahne: 1, ad: 'Kapi', istem: 'Kapi acilir', kare: 192, baglanti: 'metin', tohum: 42, ilk_kare: '', bagli_sahneler: [], cekimler: [{ no: 1, etkin: true, tohum: 42, istem: 'Kapi acilir', kapi: 'GECTI', video_url: '', preview_url: '', preview_mp4_url: '/media/runs/x/preview.mp4', thumb_url: '' }] },
            { sahne: 2, ad: 'Oda', istem: 'Oda bostur', kare: 192, baglanti: 'zincir', tohum: 42, ilk_kare: '', bagli_sahneler: [], cekimler: [] }
          ]
        })
      };
    }
    if (url === '/api/film/action') {
      return { ok: true, json: async () => ({ success: true, film_id: 'film_active_test', message: '' }) };
    }
    if (url.includes('/api/prompt/enhance')) {
      return { ok: true, json: async () => ({ success: true, enhanced_prompt: 'ENHANCED_EN: ' + (body.prompt || ''), duration: 1.0 }) };
    }
    if (url.includes('/api/film/generate_script')) {
      return {
        ok: true,
        json: async () => ({
          success: true,
          title: 'Test Film',
          character_note: 'Detective Kerem in trench coat',
          scenes: [
            { id: 1, name: 'Opening', frames: 209, baglanti: 'metin', prompt: 'Sahne 1 Turkce metin', anlatim_tr: 'Sahne 1 ozeti' },
            { id: 2, name: 'Chase', frames: 192, baglanti: 'zincir', prompt: '', anlatim_tr: 'Sahne 2 ozeti' }
          ]
        })
      };
    }
    if (url.startsWith('/api/speed')) return { ok: false, status: 404, json: async () => ({ error: 'yok' }) };
    return { ok: true, json: async () => ({}) };
  }
};
sandbox.window = sandbox;
sandbox.globalThis = sandbox;
vm.createContext(sandbox);
for (const f of APP_FILES) vm.runInContext(fs.readFileSync(f, 'utf8'), sandbox, { filename: f });
docListeners['DOMContentLoaded'].forEach(fn => fn());

(async () => {
  const masa = (kod) => vm.runInContext(kod, sandbox);
  const bekle = (ms) => new Promise(r => setTimeout(r, ms));
  await bekle(60);

  // Sayfa açılınca süren film masaya gelir; onay bekleyen sahnenin istemi çevrilip sahne yeniden çekilir
  assert.strictEqual(document.getElementById('autoFilmTitle').value, 'Suren film');
  assert.strictEqual(document.getElementById('btnApproveScene').hidden, false);
  document.getElementById('btnFilmIstemCevir').click();
  assert.strictEqual(sourceFormGroup.style.display || '', '');
  assert.strictEqual(document.getElementById('aiModalSourceInput').value, 'Kapi acilir');
  document.getElementById('btnConfirmAiEnhance').click();
  await bekle(40);
  assert.strictEqual(document.getElementById('filmSahneIstem').value, 'ENHANCED_EN: Kapi acilir');
  document.getElementById('btnRetryScene').click();
  await bekle(20);
  const karar = fetchCalls.find(c => c.url === '/api/film/action');
  assert.strictEqual(karar.body.action, 'retry');
  assert.strictEqual(karar.body.prompt, 'ENHANCED_EN: Kapi acilir');
  assert(Number.isInteger(karar.body.seed) && karar.body.seed !== 42, 'yeni tohum gitmedi');

  // Senaryoyu yaz: sahneler masaya gelir, süren film etkilenmez
  const writerModal = document.getElementById('autoFilmAiWriterModal');
  document.getElementById('btnAutoFilmAiWriter').click();
  assert.strictEqual(writerModal.style.display, 'flex');
  aiFilmPills[1].click();
  document.getElementById('aiFilmStoryInput').value = 'Yagmurlu sokakta dedektif kosuyor.';
  document.getElementById('btnConfirmAutoFilmAiWriter').click();
  await bekle(40);
  assert.strictEqual(fetchCalls.find(c => c.url === '/api/film/generate_script').body.model_variant, 'uncensored');
  assert.strictEqual(document.getElementById('autoFilmTitle').value, 'Test Film');
  assert.strictEqual(document.getElementById('autoFilmCharacterNote').value, 'Detective Kerem in trench coat');
  assert.strictEqual(masa('state.autoFilmScenes.length'), 2);
  assert.strictEqual(masa('filmMasa.id'), null);

  // Tek sahnenin istemi: zincir sahnesi önceki sahnenin son karesinden başlar
  masa('filmSahneSec(1)');
  document.getElementById('btnFilmIstemCevir').click();
  assert.strictEqual(aiFrameRefPills[1].classList.contains('active'), true);
  document.getElementById('aiModalSourceInput').value = 'Dedektif arka sokaga sapar';
  document.getElementById('btnConfirmAiEnhance').click();
  await bekle(40);
  assert.strictEqual(document.getElementById('filmSahneIstem').value, 'ENHANCED_EN: Dedektif arka sokaga sapar');

  // Bütün sahneler
  document.getElementById('btnAutoFilmBatchEnhance').click();
  assert.strictEqual(sourceFormGroup.style.display, 'none');
  document.getElementById('btnConfirmAiEnhance').click();
  await bekle(50);

  const enh = fetchCalls.filter(c => c.url === '/api/prompt/enhance');
  assert.strictEqual(enh.length, 4);
  assert.strictEqual(enh[0].body.frame_ref, 'none');
  assert.strictEqual(enh[1].body.frame_ref, 'init_only');
  assert.strictEqual(enh[1].body.character_context, 'Detective Kerem in trench coat');
  assert.strictEqual(enh[2].body.frame_ref, 'none');
  assert.strictEqual(enh[3].body.frame_ref, 'init_only');
  assert.strictEqual(debugErrors.length, 0, 'Unexpected console.debug error: ' + debugErrors.join('; '));
  assert(fetchCalls.some(c => c.url === '/api/film/status?film_id=film_active_test'), 'süren filmin durumu sorulmadı');
})().catch(e => {
  console.error(e);
  process.exit(1);
});
"""
        proc = subprocess.run([node, "-e", kaynak.node_betigi(smoke_js)], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, f"DOM smoke hatası:\n{proc.stderr}\n{proc.stdout}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
