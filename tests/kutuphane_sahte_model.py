#!/usr/bin/env python3
"""llama-server yerine geçen sahte dil modeli: şemaya uyan yanıtlar verir. tests/test_kutuphane.py ve elle deneme için.

İstemde "Kangal" gibi bir sözcük aramaz; şemadaki ilk seçeneği (kaydırarak) seçer. Türkçe metin alanlarına "Deneme <alan>" yazar."""

import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer


def uydur(ad, sema, n):
    if "enum" in sema:
        return sema["enum"][n % len(sema["enum"])]
    if sema.get("type") == "integer":
        return (sema["minimum"] + sema["maximum"]) // 2
    if sema.get("type") == "object":
        return {k: uydur(f"{ad} {k}" if ad else k, s, n + i) for i, (k, s) in enumerate(sema["properties"].items())}
    if ad.startswith("tr_"):
        return f"deneme {ad[3:]}"
    return {"en": f"sample {ad.split()[0]}", "tr": f"deneme {ad.split()[0]}"}.get(ad.split()[-1], f"sample {ad}")


class Yanitlayici(BaseHTTPRequestHandler):
    def _gonder(self, veri):
        govde = json.dumps(veri).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(govde)))
        self.end_headers()
        self.wfile.write(govde)

    def do_GET(self):
        self._gonder({"status": "ok"})

    def do_POST(self):
        istek = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        sema = istek.get("json_schema")
        metin = json.dumps(uydur("", sema, 0 if "choice" in sema["properties"] else 1)) if sema else "A calm person with a kind face."
        self._gonder({"content": metin})

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    HTTPServer(("127.0.0.1", int(sys.argv[sys.argv.index("--port") + 1])), Yanitlayici).serve_forever()
