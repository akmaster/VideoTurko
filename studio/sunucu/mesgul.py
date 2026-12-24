"""One shared answer to "is the graphics card taken, and by what?".

A single render, a film, a voice-over run and a speed test must never overlap. Checking
get_active_job() alone is not enough: uret.ps1 removes runs/gpu.kilit after every scene, so
between two scenes of a film nothing looks busy and a queued job used to slip in. Work that lasts
longer than one uret.ps1 call therefore reserves the card here for its whole run.

surec.py re-exports the names, so other modules call srv.surec.mesgul_al(...) and friends.
"""

import threading
import time

# A request thread reserves the card and ends right after it starts its worker. For this long the
# reservation survives without a living owner, so the worker has time to take it over.
DEVIR_SURESI_SN = 15.0

TUR_ADLARI = {
    "tekil": "bir üretim",
    "film": "film üretimi",
    "dizi_sesi": "bölüm seslendirme",
    "dizi_gorseli": "ilk kare üretimi",
    "hiz_olcumu": "kart hız ölçümü",
    "sonislem": "video iyileştirme",
    "istem": "yapay zekâ ile metin yazımı",
    "kutuphane": "Karakter sayfasındaki bir iş",
    "birlestirme": "film birleştirme",
    "yeniden_baslatma": "Studio'yu yeniden başlatma",
    "dis": "Studio dışında başlatılan bir üretim",
}
MESGUL_ONEKI = "Ekran kartı meşgul."


class MesgulHatasi(RuntimeError):
    """Other work took the card between the caller's own check and the start (answer 409)."""


_kilit = threading.RLock()
_sahip: dict | None = None


def _srv():
    from studio.sunucu import surec
    return surec.srv


def _sahip_yasiyor() -> bool:
    if _sahip is None:
        return False
    if _sahip["is_parcacigi"].is_alive():
        return True
    return time.monotonic() - _sahip["alindi"] < DEVIR_SURESI_SN


def mesgul_bilgisi() -> dict | None:
    """None when the card is free, otherwise {"tur", "ad", "kimlik"} of the work that holds it."""
    global _sahip
    srv = _srv()
    with _kilit:
        if _sahip is not None:
            if _sahip_yasiyor():
                return {"tur": _sahip["tur"], "ad": _sahip["ad"], "kimlik": _sahip["kimlik"]}
            _sahip = None

        film = srv._active_film_thread
        if film is not None and film.is_alive():
            return {"tur": "film", "ad": "", "kimlik": srv._active_film_id or ""}

        aktif = srv.get_active_job()
        if aktif:
            jid = str(aktif.get("job_id") or "")
            if jid == "external_run":
                return {"tur": "dis", "ad": "", "kimlik": jid}
            return {"tur": "tekil", "ad": "", "kimlik": jid}

        if srv._is_gpu_postprocess_busy():
            return {"tur": "sonislem", "ad": "", "kimlik": "sonislem"}
        # First-frame pictures of a series run sd-cli directly: no job.json, no gpu.kilit.
        if srv.series_routes._ACTIVE_SB:
            return {"tur": "dizi_gorseli", "ad": "", "kimlik": "dizi_gorseli"}
        if srv.surec.metin_yaziliyor():
            return {"tur": "istem", "ad": "", "kimlik": "istem"}
        return None


def mesgul_al(tur: str, ad: str, kimlik: str, devredilir: bool = True) -> bool:
    """Reserves the card. False when other work holds it; of two simultaneous calls only one wins.

    The calling thread becomes the owner. A worker thread takes over by calling once more with the same
    kimlik. That works a single time, so a second request for the same film or episode is refused.
    With devredilir=False no other thread can take over.
    """
    global _sahip
    ben = threading.current_thread()
    with _kilit:
        if mesgul_bilgisi() is not None:
            if _sahip is None or _sahip["kimlik"] != kimlik:
                return False
            if _sahip["is_parcacigi"] is ben:
                return True
            if not _sahip["devredilir"]:
                return False
            devredilir = False
        _sahip = {
            "tur": tur,
            "ad": str(ad or ""),
            "kimlik": kimlik,
            "is_parcacigi": ben,
            "alindi": time.monotonic(),
            "devredilir": devredilir,
        }
        return True


def mesgul_birak(kimlik: str) -> None:
    """Gives the card back. Does nothing when kimlik is not the current owner."""
    global _sahip
    with _kilit:
        if _sahip is not None and _sahip["kimlik"] == kimlik:
            _sahip = None


def mesgul_tutuyor_mu(kimlik: str) -> bool:
    """True while kimlik holds the reservation. Cheap: looks at no process and no folder."""
    with _kilit:
        return _sahip_yasiyor() and _sahip["kimlik"] == kimlik


def mesgul_ne(bilgi: dict | None) -> str:
    """The running work as a Turkish phrase, for messages: 'film çekimi (Film adı)'."""
    bilgi = bilgi or {}
    ne = TUR_ADLARI.get(bilgi.get("tur"), "başka bir iş")
    ad = " ".join(str(bilgi.get("ad") or "").split())
    return f"{ne} ({ad[:60]})" if ad else ne


def mesgul_mesaji(bilgi: dict | None = None) -> str:
    """The Turkish text of a 409 answer: what is running and what to do."""
    bilgi = bilgi or mesgul_bilgisi() or {}
    ya_da = "" if bilgi.get("tur") == "istem" else " ya da onu durdurun"      # a text takes a minute and has no stop button
    return f"{MESGUL_ONEKI} Şu an {mesgul_ne(bilgi)} sürüyor. Bitmesini bekleyin{ya_da}."


def mesgulken_calistir(tur: str, ad: str, kimlik: str, islev) -> threading.Thread | None:
    """Reserves the card and runs islev() in a daemon thread; the card is given back when it ends.

    Returns the thread, or None when other work holds the card (answer 409 with mesgul_mesaji()).
    """
    def _calis():
        try:
            islev()
        finally:
            mesgul_birak(kimlik)

    t = threading.Thread(target=_calis, daemon=True)
    with _kilit:
        if not mesgul_al(tur, ad, kimlik, devredilir=False):
            return None
        _sahip.update({"is_parcacigi": t, "alindi": time.monotonic(), "devredilir": False})
        try:
            t.start()
        except RuntimeError:
            mesgul_birak(kimlik)
            raise
    return t
