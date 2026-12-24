"""Character voices and lip-sync for Mini Dizi episodes.

Shared state, constants and every server-level function are reached through ``srv`` (studio.server,
or __main__ when server.py runs directly). Routes are listed in the two tables at the end of the
file and served by ek_rotalar.py. The work itself is in studio/series_voice*.py: voices and layout
(series_voice), speech files (series_voice_store), status and estimates (series_voice_state) and the
background job (series_voice_job).
"""

import threading
import time

from studio import series_manager, series_speech, series_voice, series_voice_job, series_voice_lips, series_voice_state, series_voice_store
from studio.series_voice_state import Bolum, Uygunsuz

import sahne_onbellek  # scripts/; series_voice_audio puts it on sys.path

srv = None  # bound by studio/server.py at import time

DENEME_KIMLIGI = "ses_denemesi"


def _yanitla(handler, islev) -> None:
    """Sends what islev() returns as the success answer; its errors as a Turkish message with the right code."""
    try:
        yanit = islev()
    except Uygunsuz as e:
        handler.send_error_json(str(e), e.kod)
    except srv.surec.MesgulHatasi as e:
        handler.send_error_json(str(e), 409)
    except series_voice_store.Durduruldu:
        handler.send_error_json("Ses denemesi durduruldu.", 409)
    except series_voice_store.SesHatasi as e:
        handler.send_error_json(str(e), 500)
    except ValueError as e:
        handler.send_error_json(str(e), 400)
    except Exception as e:
        print(f"Dizi sesi isteği işlenemedi: {type(e).__name__}: {e}", flush=True)
        handler.send_error_json("İstek işlenemedi. Sayfayı yenileyip yeniden deneyin.", 500)
    else:
        handler.send_json({"success": True, **yanit})


def _dizi(ser: dict) -> dict:
    return srv.series_routes._attach_render_progress(ser, srv)


# ---------------------------------------------------------------------------
# Character voice
# ---------------------------------------------------------------------------
def _karakter(body: dict) -> tuple[str, dict, dict]:
    """(series id, series, character) of the request."""
    sid = str(body.get("series_id") or "").strip()
    ser = series_manager.get_series(srv.SERIES_DIR, sid)
    if not ser:
        raise Uygunsuz("Dizi bulunamadı.", 404)
    karakter = next((c for c in ser.get("cast", []) if c.get("id") == str(body.get("asset_id") or "").strip()), None)
    if not karakter:
        raise Uygunsuz("Karakter bulunamadı.", 404)
    if (karakter.get("kind") or "character") != "character":
        raise Uygunsuz("Ses yalnız karaktere verilir.")
    return sid, ser, karakter


def _ses_oku(sid: str, ser: dict, karakter: dict, ham: dict) -> dict:
    """The voice record of a request. A recording is checked right away, so its problem is not found at the end of a long job."""
    if not isinstance(ham, dict):
        raise Uygunsuz("Ses ayarı okunamadı. Sayfayı yenileyip yeniden deneyin.")
    ham, ozet = dict(ham), ""
    if str(ham.get("ref_wav") or "").strip():
        dosya = srv.resolve_media_path(str(ham["ref_wav"]), [srv.GIRDI_DIR, srv.RUNS_DIR])
        if not dosya or not dosya.is_file():
            raise Uygunsuz("Ses örneğinin dosyası bulunamadı. Örneği yeniden ekleyin.")
        for on_ek, kok in (("girdi", srv.GIRDI_DIR), ("runs", srv.RUNS_DIR)):
            if srv.is_safe_subpath(dosya, [kok]):
                ham["ref_wav"] = f"{on_ek}/{dosya.resolve().relative_to(kok.resolve()).as_posix()}"
        ozet = (sahne_onbellek.dosya_ozeti(dosya) or "")[:16]
    digerleri = [c["ses"] for c in ser.get("cast", []) if c is not karakter and isinstance(c.get("ses"), dict)]
    ses = series_voice.ses_kaydi(ham, karakter.get("ses"), digerleri, ozet)
    if ses["ref_wav"] and ses["motor"] == "chatterbox":
        try:
            series_voice_store.ornegi_hazirla(srv, sid, ses)
        except series_voice_store.SesHatasi as e:
            raise Uygunsuz(str(e)) from None
    return ses


def _ses_kaydet(handler, body):
    def _cevap():
        sid, ser, karakter = _karakter(body)
        if body.get("ses") is None:
            ser = series_manager.set_cast_voice(srv.SERIES_DIR, sid, karakter["id"], None)
            return {"series": _dizi(ser), "ses": None, "message": f"{karakter.get('name')} karakterinin sesi kaldırıldı."}
        ses = _ses_oku(sid, ser, karakter, body["ses"])
        ser = series_manager.set_cast_voice(srv.SERIES_DIR, sid, karakter["id"], ses)
        return {"series": _dizi(ser), "ses": ses, "message": f"Ses kaydedildi. {karakter.get('name')} bütün sahnelerde bu sesle konuşur."}
    _yanitla(handler, _cevap)


def deneme(sid: str, ser: dict, karakter: dict, body: dict) -> tuple[dict, dict]:
    """Says one sentence with the character's voice and waits for it: (answer, voice). The same sentence is not produced twice."""
    kayitli = karakter.get("ses") if isinstance(karakter.get("ses"), dict) else None
    ses = _ses_oku(sid, ser, karakter, body["ses"]) if body.get("ses") is not None else kayitli
    ad = str(karakter.get("name") or "")
    if not ses:
        raise Uygunsuz(f"{ad} için ses seçilmedi.")
    metin = str(body.get("metin") or "").strip() or series_voice.DENEME_METNI[ses["dil"]].format(ad=ad)
    if len(metin) > series_voice.EN_UZUN_REPLIK:
        raise Uygunsuz(f"Deneme cümlesi çok uzun. En çok {series_voice.EN_UZUN_REPLIK} karakter yazın.")
    if not series_speech.soylenir_mi(metin, ses["dil"]):
        raise Uygunsuz("Deneme cümlesinde seslendirilecek sözcük yok.")
    replik = series_voice.replikleri_temizle([{"karakter_id": karakter["id"], "metin": metin, "duygu": body.get("duygu")}])[0]
    istek = {"anahtar": series_voice.satir_anahtari(ses, replik), "ses": ses, "replik": replik}
    satir = series_voice_store.satir_bilgisi(srv, sid, istek["anahtar"]) or _uret(sid, istek, f"{ad} ses denemesi")
    return {"audio_url": series_voice_state.medya_adresi(srv, satir["dosya"]), "sure_sn": satir["sure_sn"], "metin": metin}, ses


def _ses_dene(handler, body):
    def _cevap():
        sid, ser, karakter = _karakter(body)
        yanit, ses = deneme(sid, ser, karakter, body)
        if series_voice.ses_izi(karakter.get("ses")) == series_voice.ses_izi(ses):      # the saved voice was heard: keep it for the cast list
            ser = series_manager.set_cast_voice(srv.SERIES_DIR, sid, karakter["id"], None, series_voice.ses_izi(ses), ornek_url=yanit["audio_url"])
            yanit["series"] = _dizi(ser)
        return yanit
    _yanitla(handler, _cevap)


def _uret(sid: str, istek: dict, ad: str) -> dict:
    ortam = series_voice_store.ses_ortami(srv)
    if not ortam["hazir"]:
        raise Uygunsuz(ortam["neden"])
    if series_voice_lips.disarida_suren(srv):
        raise srv.surec.MesgulHatasi(series_voice_lips.BASKA_IS)
    if not srv.surec.mesgul_al("dizi_sesi", ad, DENEME_KIMLIGI, devredilir=False):
        raise srv.surec.MesgulHatasi(srv.surec.mesgul_mesaji())
    iptal = threading.Event()
    series_voice_job.DENEMELER.add(iptal)
    try:
        series_voice_lips.kart_ayir(srv, True)
        srv.clean_system_memory()
        sonuc = series_voice_store.seslendir(srv, sid, [istek], iptal=iptal)[istek["anahtar"]]
    finally:
        series_voice_job.DENEMELER.discard(iptal)
        series_voice_lips.kart_ayir(srv, False)
        srv.surec.mesgul_birak(DENEME_KIMLIGI)
    if "hata" in sonuc:
        raise series_voice_store.SesHatasi(sonuc["hata"])
    return sonuc


def _hazir_mi(handler, query):
    def _cevap():
        return {"tts": series_voice_store.ses_ortami(srv), "dudak": series_voice_lips.dudak_ortami(srv)}
    _yanitla(handler, _cevap)


# ---------------------------------------------------------------------------
# Lines of a scene
# ---------------------------------------------------------------------------
def _bolum(kaynak: dict) -> Bolum:
    return Bolum(srv, kaynak.get("series_id"), kaynak.get("episode_no"))


def _sorgu(query: dict) -> dict:
    return {a: d[0] for a, d in query.items() if d}


def _replik_kaydet(handler, body):
    def _cevap():
        bolum = _bolum(body)
        n = series_voice_state.tamsayi(body.get("sahne"), "Sahne numarası")
        if not 1 <= n <= len(bolum.sahneler):
            raise Uygunsuz(f"Bu bölümde sahne {n} yok.", 404)
        karakterler = [c for c in bolum.kadro.values() if (c.get("kind") or "character") == "character"]
        replikler = series_voice.replikleri_dogrula(body["replikler"], karakterler) if "replikler" in body else None
        if body.get("kaydet") is False:
            return bolum.tahmin(n, replikler)
        ayar = None
        if "dudak" in body or "ortam_sesi" in body:
            ayar = {**(bolum.sahneler[n - 1].get("seslendirme") or {}), **{a: body[a] for a in ("dudak", "ortam_sesi") if a in body}}
            ayar = series_voice.sahne_ayari_temizle(ayar)
        ser = series_manager.set_scene_dialogue(srv.SERIES_DIR, bolum.series_id, bolum.no, n, replikler, ayar)
        return {**_bolum(body).tahmin(n), "series": _dizi(ser)}
    _yanitla(handler, _cevap)


def _replik_listesi(handler, query):
    def _cevap():
        bolum = _bolum(_sorgu(query))
        sahneler = []
        for n, sahne in enumerate(bolum.sahneler, start=1):
            satir = bolum.tahmin(n)
            ayar = series_voice.sahne_ayari_temizle(sahne.get("seslendirme"))
            satir.update(ad=sahne.get("name") or f"Sahne {n}", dudak=ayar.get("dudak", True), ortam_sesi=ayar.get("ortam_sesi"),
                         kendi_sesinde_konusma=bolum.kendi_sesinde_konusma(n),
                         oneri=[] if satir["satirlar"] else series_speech.replik_onerisi(sahne, list(bolum.kadro.values())))
            sahneler.append(satir)
        return {"sahneler": sahneler, "engel": bolum.film_engeli()}
    _yanitla(handler, _cevap)


# ---------------------------------------------------------------------------
# Voicing an episode
# ---------------------------------------------------------------------------
def _baslat(handler, body):
    def _cevap():
        bolum = _bolum(body)
        ortam = series_voice.sayi(body.get("ortam_sesi"), series_voice_state.VARSAYILAN_ORTAM, 0.0, 1.0)
        is_ = series_voice_job.baslat(srv, bolum, body.get("sahneler"), body.get("dudak") is not False, ortam)
        return {**series_voice_state.cevap(bolum), "hedefler": is_.hedefler, "message": "Seslendirme başladı."}
    _yanitla(handler, _cevap)


def _durum(handler, query):
    _yanitla(handler, lambda: series_voice_state.cevap(_bolum(_sorgu(query))))


def _iptal(handler, body):
    def _cevap():
        bolum = _bolum(body)
        sayi = series_voice_job.iptal_et(bolum.film_id) if bolum.film_id else 0
        son = time.monotonic() + 4
        while sayi and bolum.film_id in series_voice_state.ETKIN and time.monotonic() < son:
            time.sleep(0.1)
        return {**series_voice_state.cevap(bolum), "message": series_voice_job.DURDU if sayi else "Süren seslendirme yok."}
    _yanitla(handler, _cevap)


GET_ROTALARI = {
    "/api/series/voice/ready": _hazir_mi,
    "/api/series/episode/dialogue": _replik_listesi,
    "/api/series/episode/voice_status": _durum,
}
POST_ROTALARI = {
    "/api/series/cast/voice": _ses_kaydet,
    "/api/series/cast/voice/preview": _ses_dene,
    "/api/series/episode/dialogue": _replik_kaydet,
    "/api/series/episode/voice_start": _baslat,
    "/api/series/episode/voice_cancel": _iptal,
}
