"""Route tables of the feature modules (film retake, time estimates, speed test, series voices, library).

Each feature module exposes two dictionaries, GET_ROTALARI and POST_ROTALARI, that map an exact
path to a function. GET functions receive (handler, query) where query is the parse_qs dictionary;
POST functions receive (handler, body) where body is the decoded JSON object. The functions answer
with handler.send_json / handler.send_error_json. server.py asks this module before it falls back
to static files (GET) or 404 (POST), so a new route needs no change in server.py.
"""

import json
import urllib.parse

srv = None  # bound by studio/server.py at import time

AZAMI_GOVDE = 500_000


def _moduller():
    return (srv.film_yeniden, srv.sure_tahmini, srv.hiz_olcumu, srv.dizi_ses, srv.kutuphane, srv.kutuphane_is)


def _bul(tablo_adi: str, path: str):
    for modul in _moduller():
        islev = getattr(modul, tablo_adi, {}).get(path)
        if islev:
            return islev
    return None


def get_yonlendir(handler, path: str, query: str) -> bool:
    """Runs the GET route for path. Returns False when no feature module owns it."""
    islev = _bul("GET_ROTALARI", path)
    if not islev:
        return False
    islev(handler, urllib.parse.parse_qs(query or ""))
    return True


def post_yonlendir(handler, path: str) -> bool:
    """Reads the JSON body and runs the POST route for path. Returns False when no module owns it."""
    islev = _bul("POST_ROTALARI", path)
    if not islev:
        return False
    try:
        uzunluk = int(handler.headers.get("Content-Length", 0))
    except ValueError:
        uzunluk = -1
    if uzunluk < 0 or uzunluk > AZAMI_GOVDE:
        handler.send_error_json("Geçersiz istek boyutu", 400)
        return True
    try:
        body = json.loads(handler.rfile.read(uzunluk).decode("utf-8")) if uzunluk else {}
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        handler.send_error_json(f"JSON çözümlenemedi: {e}", 400)
        return True
    if not isinstance(body, dict):
        handler.send_error_json("İstek gövdesi bir JSON nesnesi olmalıdır", 400)
        return True
    islev(handler, body)
    return True
