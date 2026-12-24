"""The one background job of the library pages: autofill, translation, photos, dressing.

Only one runs at a time because each needs the graphics card; it holds the card for its whole run. The page
asks GET /api/library/job while it runs. A photo job writes each finished picture into the record at once,
so a stopped job loses nothing and the page offers the angles that are left.

GET  /api/library/job          state of the running or last job
POST /api/library/job/cancel   {}  stops it
POST /api/library/fill         {koleksiyon, id, anlat, agac, alanlar, el, ceviri}
POST /api/library/translate    {koleksiyon, id}
POST /api/library/photos       {koleksiyon, id, yol: hizli | koru, acilar: [...]}
POST /api/library/dress        {karakter_id, kiyafet_id}
"""

import threading
import time
import traceback

srv = None  # bound by studio/server.py at import time

KIMLIK = "kutuphane"
_kilit = threading.Lock()


class Durduruldu(Exception):
    """The user stopped the job."""


class IsHatasi(Exception):
    """A problem with a message for the user."""


class Is:
    """State of one job. islev(is_) reports through adim() and asks durdu_mu() between steps."""

    def __init__(self, gorev: str, koleksiyon: str, kayit_id: str, ad: str, toplam: int):
        self.no = time.time_ns()
        self.gorev, self.koleksiyon, self.kayit_id, self.ad = gorev, koleksiyon, kayit_id, ad
        self.durum, self.asama, self.hata = "suruyor", "", ""
        self.biten, self.toplam, self.basladi, self.bitti = 0, toplam, time.time(), None
        self.sonuc = None
        self.dur = threading.Event()
        self.surec = None           # process that durdur() ends; pictures are ended by series_routes

    def adim(self, asama: str, biten: int | None = None) -> None:
        self.durdu_mu()
        self.asama = asama
        if biten is not None:
            self.biten = biten

    def durdu_mu(self) -> None:
        if self.dur.is_set():
            raise Durduruldu()

    def bilgi(self) -> dict:
        return {"no": str(self.no), "gorev": self.gorev, "koleksiyon": self.koleksiyon, "id": self.kayit_id, "ad": self.ad, "durum": self.durum,
                "asama": self.asama, "biten": self.biten, "toplam": self.toplam, "gecen_sn": round((self.bitti or time.time()) - self.basladi), "hata": self.hata,
                "sonuc": self.sonuc}


_son: Is | None = None


def baslat(is_: Is, islev) -> Is:
    """Runs islev(is_) in the background. Raises MesgulHatasi when other work holds the card."""
    global _son

    def _calis():
        try:
            is_.sonuc = islev(is_)
            is_.durum = "bitti"
        except Durduruldu:
            is_.durum = "durduruldu"
        except IsHatasi as e:
            is_.durum, is_.hata = ("durduruldu", "") if is_.dur.is_set() else ("hata", str(e))
        except Exception as e:
            print(f"Karakter sayfası işi durdu: {type(e).__name__}: {e}\n{traceback.format_exc(limit=-4)}", flush=True)
            is_.durum, is_.hata = ("durduruldu", "") if is_.dur.is_set() else ("hata", "İş tamamlanamadı. Yeniden deneyin.")
        finally:
            is_.bitti = time.time()

    with _kilit:
        if srv.surec.mesgulken_calistir("kutuphane", is_.ad, KIMLIK, _calis) is None:
            raise srv.surec.MesgulHatasi(srv.surec.mesgul_mesaji())
        _son = is_
    return is_


def etkin() -> Is | None:
    return _son if _son is not None and _son.durum == "suruyor" else None


def durdur() -> bool:
    """Asks the running job to stop and ends its process. False when nothing runs."""
    is_ = etkin()
    if is_ is None:
        return False
    is_.dur.set()
    if is_.surec is not None and is_.surec.poll() is None:
        srv.series_routes._kill_proc_tree(is_.surec)
    if is_.gorev in ("foto", "giydir"):
        srv.series_routes.cancel_active_still_renders()
    return True


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
def _yanitla(handler, islev) -> None:
    srv.kutuphane.yanitla(handler, islev)


def _durum(handler, query):
    _yanitla(handler, lambda: {"is": _son.bilgi() if _son else None})


def _durdur(handler, body):
    _yanitla(handler, lambda: {"durduruldu": durdur()})


def _basladi(is_: Is) -> dict:
    return {"is": is_.bilgi()}


GET_ROTALARI = {"/api/library/job": _durum}
POST_ROTALARI = {
    "/api/library/job/cancel": _durdur,
    "/api/library/fill": lambda h, b: _yanitla(h, lambda: _basladi(srv.kutuphane_doldur.baslat(b))),
    "/api/library/translate": lambda h, b: _yanitla(h, lambda: _basladi(srv.kutuphane_doldur.ceviri_baslat(b))),
    "/api/library/photos": lambda h, b: _yanitla(h, lambda: _basladi(srv.kutuphane_foto.baslat(b))),
    "/api/library/dress": lambda h, b: _yanitla(h, lambda: _basladi(srv.kutuphane_foto.giydir_baslat(b))),
}
