"""index.html partial includes (studio/sunucu/sayfa.py and the static route) and the module layout
of the real studio/ folder (js/, css/, partials/; see studio/MODULLER.md).

A line `<!-- include partials/NAME.html -->` in studio/index.html is replaced by
studio/partials/NAME.html while the page is served. Python standard library unittest only.
"""

import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import threading
import unittest
from unittest import mock
import urllib.error
import urllib.request

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import studio.server as srv  # noqa: E402
from studio.sunucu import sayfa  # noqa: E402

try:  # birleşik index.html / uygulama betikleri / style.css (bkz. tests/_studio_kaynak.py)
    from tests import _studio_kaynak as kaynak
except ImportError:  # unittest discover -s tests
    import _studio_kaynak as kaynak


class TestRenderIndexHtml(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="vt_partials_"))
        (self.tmp / "partials").mkdir()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write_partial(self, name: str, data: bytes):
        (self.tmp / "partials" / name).write_bytes(data)

    def test_no_markers_returns_identical_bytes(self):
        page = "<!DOCTYPE html>\n<p>Türkçe ğüşiöç</p>\n<!-- include partials -->\n<!-- not an include -->\n".encode("utf-8")
        self.assertEqual(srv.render_index_html(page, self.tmp), page)

    def test_marker_line_is_replaced_by_partial(self):
        self.write_partial("modal_a.html", b'<div id="modalA"></div>\n')
        page = b"<body>\n  <!-- include partials/modal_a.html -->\n</body>\n"
        self.assertEqual(srv.render_index_html(page, self.tmp), b'<body>\n<div id="modalA"></div>\n</body>\n')

    def test_crlf_lines_keep_their_line_endings(self):
        self.write_partial("a.html", b"<i>x</i>\r\n")
        page = b"<b>\r\n<!-- include partials/a.html -->\r\n</b>\r\n"
        self.assertEqual(srv.render_index_html(page, self.tmp), b"<b>\r\n<i>x</i>\r\n</b>\r\n")

    def test_several_markers_and_names_with_digits_dash_underscore(self):
        self.write_partial("m-1.html", b"<one/>\n")
        self.write_partial("m_2.html", b"<two/>")
        page = b"<!-- include partials/m-1.html -->\n<!-- include partials/m_2.html -->\n"
        self.assertEqual(srv.render_index_html(page, self.tmp), b"<one/>\n<two/>\n")

    def test_traversal_and_other_names_are_not_expanded(self):
        (self.tmp / "secret.html").write_bytes(b"SECRET")
        self.write_partial("A.html", b"UPPER")
        page = (b"<!-- include partials/../secret.html -->\n"
                b"<!-- include partials/A.html -->\n"
                b"<!-- include partials/sub/x.html -->\n"
                b"<p><!-- include partials/a.html --></p>\n")
        out = srv.render_index_html(page, self.tmp)
        self.assertEqual(out, page)
        self.assertNotIn(b"SECRET", out)

    def test_missing_partial_raises(self):
        with self.assertRaises(FileNotFoundError):
            srv.render_index_html(b"<!-- include partials/yok.html -->\n", self.tmp)

    def test_includes_are_one_level_only(self):
        self.write_partial("outer.html", b"<!-- include partials/inner.html -->\n")
        self.write_partial("inner.html", b"INNER\n")
        out = srv.render_index_html(b"<!-- include partials/outer.html -->\n", self.tmp)
        self.assertEqual(out, b"<!-- include partials/inner.html -->\n")

    @unittest.skipIf(os.name == "nt", "symlinks need extra rights on Windows")
    def test_partial_link_outside_partials_is_refused(self):
        outside = self.tmp / "outside.html"
        outside.write_bytes(b"OUTSIDE")
        os.symlink(outside, self.tmp / "partials" / "link.html")
        with self.assertRaises(ValueError):
            srv.render_index_html(b"<!-- include partials/link.html -->\n", self.tmp)


class TestServedIndex(unittest.TestCase):
    """The static route expands includes for index.html only."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="vt_partials_http_"))
        (self.tmp / "partials").mkdir()
        (self.tmp / "partials" / "modal_x.html").write_bytes(b'<div id="modalX">ok</div>\n')
        (self.tmp / "index.html").write_bytes(b"<html>\n<!-- include partials/modal_x.html -->\n</html>\n")
        (self.tmp / "other.html").write_bytes(b"<!-- include partials/modal_x.html -->\n")
        self.patch = mock.patch.object(srv, "STUDIO_DIR", self.tmp)
        self.patch.start()
        self.httpd = srv.ThreadedHTTPServer((srv.HOST, 0), srv.StudioRequestHandler)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.patch.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def get(self, path: str):
        return urllib.request.urlopen(f"http://{srv.HOST}:{self.port}{path}", timeout=5)

    def test_root_and_index_are_assembled(self):
        for path in ("/", "/index.html"):
            with self.get(path) as resp:
                body = resp.read()
                self.assertEqual(resp.status, 200)
                self.assertEqual(int(resp.headers["Content-Length"]), len(body))
            self.assertEqual(body, b'<html>\n<div id="modalX">ok</div>\n</html>\n')

    def test_other_pages_and_partials_are_served_as_stored(self):
        with self.get("/other.html") as resp:
            self.assertEqual(resp.read(), b"<!-- include partials/modal_x.html -->\n")
        with self.get("/partials/modal_x.html") as resp:
            self.assertEqual(resp.read(), b'<div id="modalX">ok</div>\n')

    def test_missing_partial_gives_500_json(self):
        (self.tmp / "index.html").write_bytes(b"<!-- include partials/yok.html -->\n")
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.get("/")
        self.assertEqual(ctx.exception.code, 500)
        data = json.loads(ctx.exception.read().decode("utf-8"))
        self.assertEqual(data.get("status"), 500)


class TestStudioModulYapisi(unittest.TestCase):
    """Gerçek studio/ klasörü: birleşik sayfa, parça listeleri ve satır bütçeleri (bkz. studio/MODULLER.md)."""

    SATIR_SINIRI = 500
    # Bölünmeden duran tek bir fonksiyon (initAutoFilm). Bu sınır yükseltilmez; dosya büyürse bölünür.
    ISTISNALAR = {"js/23_oto_film.js": 1514}

    def test_real_index_uses_every_partial_exactly_once(self):
        raw = (kaynak.STUDIO_DIR / "index.html").read_bytes()
        names = [m.group(1).decode("ascii") for m in sayfa.INCLUDE_LINE.finditer(raw)]
        self.assertTrue(names, "index.html içinde include satırı yok")
        self.assertEqual(len(names), len(set(names)), "aynı partial iki kez ekleniyor")
        on_disk = sorted(p.stem for p in (kaynak.STUDIO_DIR / "partials").glob("*.html"))
        self.assertEqual(sorted(names), on_disk, "kullanılmayan ya da eksik partial var")
        page = kaynak.index_html()
        self.assertNotIn("<!-- include partials/", page)
        self.assertIn("</html>", page)

    def test_page_loads_every_js_part_once_in_order_and_app_js_last(self):
        parts = sorted(f"studio/js/{p.name}" for p in (kaynak.STUDIO_DIR / "js").glob("*.js"))
        self.assertTrue(parts)
        self.assertEqual(list(kaynak.app_js_dosyalari()), parts + ["studio/app.js"])

    def test_style_css_imports_every_css_part_once_in_order(self):
        parts = sorted(f"studio/css/{p.name}" for p in (kaynak.STUDIO_DIR / "css").glob("*.css"))
        self.assertTrue(parts)
        self.assertEqual(list(kaynak.css_dosyalari()), parts)
        # style.css yalnızca yorum ve @import satırlarından oluşur (@import kurallardan önce gelmelidir).
        body = re.sub(r"/\*.*?\*/", "", (kaynak.STUDIO_DIR / "style.css").read_text(encoding="utf-8"), flags=re.S)
        lines = [ln.strip() for ln in body.splitlines() if ln.strip()]
        self.assertTrue(lines and all(ln.startswith('@import url("css/') for ln in lines), lines)

    def test_each_css_part_is_complete_on_its_own(self):
        """Her parça ayrı bir stil sayfası olarak ayrıştırılır: yarım kalmış kural ya da seçici listesi olmamalı."""
        for rel in kaynak.css_dosyalari():
            text = re.sub(r"/\*.*?\*/", "", (kaynak.ROOT_DIR / rel).read_text(encoding="utf-8"), flags=re.S).strip()
            self.assertTrue(text.endswith("}"), f"{rel} bir kural bitmeden sona eriyor")
            self.assertEqual(text.count("{"), text.count("}"), f"{rel} süslü parantezleri dengesiz")

    def test_line_budgets(self):
        """Hiçbir arayüz dosyası 500 satırı aşmaz (ISTISNALAR dışında; sınırlar yükseltilmez)."""
        files = [kaynak.STUDIO_DIR / n for n in ("index.html", "app.js", "style.css")]
        for sub, pattern in (("js", "*.js"), ("css", "*.css"), ("partials", "*.html")):
            files += sorted((kaynak.STUDIO_DIR / sub).glob(pattern))
        for path in files:
            rel = path.relative_to(kaynak.STUDIO_DIR).as_posix()
            n = len(path.read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(n, self.ISTISNALAR.get(rel, self.SATIR_SINIRI), f"studio/{rel}: {n} satır")


if __name__ == "__main__":
    unittest.main()
