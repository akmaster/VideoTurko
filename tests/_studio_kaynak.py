"""Studio arayüz kaynaklarını tarayıcının gördüğü biçimde birleştiren test yardımcısı.

Arayüz dosyaları modüllere bölündü (bkz. studio/MODULLER.md):
  * studio/index.html içindeki `<!-- include partials/AD.html -->` satırları, sayfa sunulurken
    studio/partials/AD.html ile değiştirilir (studio/sunucu/sayfa.py, render_index_html);
  * studio/style.css yalnızca css/NN_ad.css parçalarını sırayla @import eder;
  * uygulama betiği js/NN_ad.js parçaları ve en sonda app.js (başlatıcı) olarak yüklenir.

Testler bu kaynakları buradan okur; böylece eski tek dosyalara yazılmış denetimler aynı içeriği
görmeye devam eder. Yalnızca Python standart kütüphanesi.
"""

from __future__ import annotations

import atexit
import json
import os
import re
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
STUDIO_DIR = ROOT_DIR / "studio"
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# Sayfanın yüklediği uygulama betikleri: js/NN_ad.js parçaları ve app.js (?v= sürüm sorgusuyla).
_APP_SCRIPT = re.compile(r'<script src="((?:js/[A-Za-z0-9_.-]+\.js)|app\.js)(?:\?v=[^"]*)?"></script>')
_CSS_IMPORT = re.compile(r'^@import url\("([^"]+)"\);[ \t]*$', re.MULTILINE)


@lru_cache(maxsize=None)
def index_html() -> str:
    """Sunucunun gönderdiği birleşik index.html metni (include satırları açılmış)."""
    import studio.server as srv  # render_index_html sunucu modülü üzerinden bağlanır

    data = (STUDIO_DIR / "index.html").read_bytes()
    return srv.render_index_html(data, STUDIO_DIR).decode("utf-8")


@lru_cache(maxsize=None)
def app_js_dosyalari() -> tuple:
    """Uygulama betikleri, sayfadaki yüklenme sırasıyla: ("studio/js/01_....js", ..., "studio/app.js")."""
    names = _APP_SCRIPT.findall(index_html())
    if not names or names[-1] != "app.js" or names.count("app.js") != 1:
        raise AssertionError(f"index.html içindeki uygulama betik sırası beklenmedik: {names}")
    return tuple(f"studio/{name}" for name in names)


@lru_cache(maxsize=None)
def app_js() -> str:
    """Uygulama betiklerinin sayfa sırasıyla birleşimi (eski tek app.js'in yerine)."""
    return "".join((ROOT_DIR / rel).read_text(encoding="utf-8") for rel in app_js_dosyalari())


@lru_cache(maxsize=None)
def css_dosyalari() -> tuple:
    """style.css'in @import ettiği parçalar, sırasıyla: ("studio/css/01_....css", ...)."""
    text = (STUDIO_DIR / "style.css").read_text(encoding="utf-8")
    return tuple(f"studio/{name}" for name in _CSS_IMPORT.findall(text))


@lru_cache(maxsize=None)
def style_css() -> str:
    """CSS parçalarının @import sırasıyla birleşimi (eski tek style.css'in yerine)."""
    return "".join((ROOT_DIR / rel).read_text(encoding="utf-8") for rel in css_dosyalari())


@lru_cache(maxsize=None)
def index_html_yolu() -> str:
    """Birleşik index.html'in geçici bir kopyasının yolu (node betikleri okusun diye; çıkışta silinir)."""
    fd, path = tempfile.mkstemp(prefix="vt_index_", suffix=".html")
    with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
        f.write(index_html())

    def _sil() -> None:
        try:
            os.remove(path)
        except OSError:
            pass

    atexit.register(_sil)
    return path


def node_betigi(script: str) -> str:
    """Node duman testi metnindeki yer tutucuları doldurur.

    __APP_FILES__  -> uygulama betiklerinin sayfa sırasındaki listesi (JSON dizi),
    __INDEX_HTML__ -> birleşik index.html kopyasının yolu (JSON dize).
    Betik depo kökünden çalıştırılmalıdır (yollar "studio/..." biçimindedir).
    """
    return (script.replace("__APP_FILES__", json.dumps(list(app_js_dosyalari())))
                  .replace("__INDEX_HTML__", json.dumps(index_html_yolu())))
