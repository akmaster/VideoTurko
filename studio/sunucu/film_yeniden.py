"""Film retake: new takes of one scene, choosing an earlier take or film version, joining again, render plan.

Shared state, constants and every server-level function are reached through ``srv`` (studio.server,
or __main__ when server.py runs directly). Routes are listed in the two tables at the end of the
file and served by ek_rotalar.py. The work itself is scripts/film_islemleri.py; the answers are put
together in film_bilgi.py and film_durumu.py.
"""

import re
from pathlib import Path

from studio.sunucu import film_bilgi, film_durumu

srv = None  # bound by studio/server.py at import time

_FILM_ID_RE = re.compile(r"^film_[A-Za-z0-9_-]{1,80}$")
SURUM_UYARISI = ("Bu sürümün hangi çekimlerden oluştuğu kayıtlı değil. Yalnız film dosyası değişir, "
                 "sahneler şimdiki hâliyle kalır.")


_Hata = film_bilgi.IstekHatasi


def _yanitla(handler, islev) -> None:
    """Sends what islev() returns as the success answer; its errors as a Turkish message with the right code."""
    try:
        yanit = islev()
    except _Hata as e:
        handler.send_error_json(str(e), e.kod)
    except srv.surec.MesgulHatasi as e:
        handler.send_error_json(str(e), 409)
    except Exception as e:
        if isinstance(e, FileNotFoundError) and e.errno is None:  # raised by film_islemleri.py with its own text
            handler.send_error_json(str(e), 404)
            return
        print(f"[Film] {type(e).__name__}: {e}")
        handler.send_error_json("İşlem başlatılamadı. " + " ".join(srv.otomatik_film.film_kosu.hata_nedeni(e)), 500)
    else:
        handler.send_json({"success": True, **yanit})


def _motor_var() -> None:
    if not srv.otomatik_film:
        raise _Hata("Film motoru yüklenemedi. scripts klasörünün eksiksiz olduğunu denetleyin.", 500)


def _film_ac(film_id) -> tuple[Path, dict, dict]:
    """(folder, scenario, status) of a film that exists on disk."""
    film_id = str(film_id or "").strip()
    film_dir = srv.FILM_JOBS_DIR / film_id
    if not _FILM_ID_RE.match(film_id) or not srv.is_safe_subpath(film_dir, [srv.FILM_JOBS_DIR]):
        raise _Hata(film_bilgi.ISTEK_BOZUK)
    _motor_var()
    if not film_dir.is_dir():
        raise _Hata(film_bilgi.FILM_YOK, 404)
    film_durumu.toparla(srv, film_dir)
    senaryo = srv.otomatik_film.so.json_oku(film_dir / "senaryo.json")
    if not senaryo or not senaryo.get("sahneler"):
        raise _Hata("Filmin senaryosu okunamadı.", 404)
    return film_dir, senaryo, srv.otomatik_film.so.json_oku(film_dir / "film_durum.json") or {}


def _sahne_no(body: dict, senaryo: dict) -> int:
    ham = body.get("sahne")
    if isinstance(ham, bool) or not str(ham if ham is not None else "").strip().isdigit():
        raise _Hata("Sahne numarası gerekli.")
    if not 1 <= int(ham) <= len(senaryo["sahneler"]):
        raise _Hata(f"Bu filmde sahne {int(ham)} yok.", 404)
    return int(ham)


def _is_kur(ad: str, film_dir: Path, *args):
    """The prepare step for surec.film_isi_baslat / film_hafif_is_baslat (see film_islemleri.py)."""
    of = srv.otomatik_film

    def _hazirla():
        return getattr(of.film_islemleri, ad)(
            film_dir, *args, kok=of.KOK, son_kare_cikar=of.son_kare_cikar, klipleri_birlestir=of.klipleri_birlestir)

    return _hazirla


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
def _takes(handler, query):
    def _cevap():
        film_dir, senaryo, durum = _film_ac((query.get("film_id") or [""])[0])
        return film_bilgi.cekim_listesi(srv, film_dir, senaryo, str(durum.get("baslik") or senaryo.get("baslik") or ""))
    _yanitla(handler, _cevap)


def _retake(handler, body):
    def _cevap():
        of, surec = srv.otomatik_film, srv.surec
        film_dir, senaryo, durum = _film_ac(body.get("film_id"))
        no = _sahne_no(body, senaryo)
        kapsam = str(body.get("kapsam") or "yalniz").strip().lower()
        if kapsam not in of.film_islemleri.KAPSAMLAR:
            raise _Hata("Kapsam 'yalniz', 'bagli' ya da 'uc_kilitli' olmalı.")
        if surec.film_etkin_mi(film_dir.name):
            raise surec.MesgulHatasi(surec.FILM_MESGUL)
        etkin = of.fc.etkin_kunye(film_dir, no, senaryo)
        if not etkin:
            raise _Hata(f"Sahne {no} henüz çekilmedi. Filmi kaldığı yerden sürdürün.")
        if kapsam == "uc_kilitli":
            olur, neden = film_bilgi.uc_kilidi(srv, film_dir, senaryo, no, film_bilgi.kart_sinirlari(srv)[1])
            if not olur:
                raise _Hata(f"Çekimin sonu sonraki sahneye bağlanamaz. {neden}")
        istem = str(body.get("istem") or "").strip() or etkin["istem"]
        if len(istem) > film_bilgi.AZAMI_ISTEM:
            raise _Hata(film_bilgi.ISTEM_UZUN)
        tohum = film_bilgi.tohum_oku(body.get("tohum"))
        if tohum is None:
            tohum = of.film_kosu.rastgele_tohum(haric=int(etkin["tohum"]))
        if istem.strip() == etkin["istem"].strip() and tohum == int(etkin["tohum"]) \
                and _ayni_kareler(film_dir, senaryo, no, etkin, kapsam):
            raise _Hata(film_bilgi.AYNI_CEKIM)
        hedefler = of.film_islemleri.hedef_sahneler(film_dir, senaryo, no, kapsam)
        sure = film_durumu.yeniden_cekim_suresi(srv, senaryo, hedefler, kilitli=kapsam == "uc_kilitli")
        surec.film_isi_baslat(film_dir.name, str(durum.get("baslik") or senaryo.get("baslik") or ""),
                              _is_kur("yeniden_cek", film_dir, no, tohum, istem, kapsam))
        ek = f" Ona bağlı {len(hedefler) - 1} sahne de ardından çekilecek." if len(hedefler) > 1 else ""
        return {"film_id": film_dir.name, "sahne": no, "tohum": tohum, "etkilenen": hedefler,
                "tahmini_sn": sure["kalan_sn"], "message": f"Sahne {no} yeniden çekiliyor.{ek}"}
    _yanitla(handler, _cevap)


def _ayni_kareler(film_dir: Path, senaryo: dict, no: int, etkin: dict, kapsam: str) -> bool:
    """Would the new take also start and end on the same pictures as the one in the film?"""
    of = srv.otomatik_film
    if of.fc.zincir_mi(senaryo["sahneler"][no - 1], no) \
            and of.fc.gecis_kopuk(of.fc.etkin_kunye(film_dir, no - 1, senaryo), etkin):
        return False
    yeni = of.so.dosya_ozeti(of.film_islemleri.kilit_karesi(film_dir, no, senaryo)) if kapsam == "uc_kilitli" else None
    return yeni == (etkin.get("son_kare_sha256") if etkin.get("uc_kilitli") else None)


def _take_select(handler, body):
    def _cevap():
        film_dir, senaryo, _durum = _film_ac(body.get("film_id"))
        no = _sahne_no(body, senaryo)
        if body.get("cekim") in (None, ""):
            raise _Hata("Çekim numarası gerekli.")
        cekimler = srv.otomatik_film.fc.cekimleri_listele(film_dir, no, senaryo)
        cekim = next((c for c in cekimler if str(c["no"]) == str(body["cekim"])), None)
        if cekim is None:
            raise _Hata(f"Sahne {no} için çekim {body.get('cekim')} bulunamadı.", 404)
        if cekim["etkin"]:
            raise _Hata(f"Çekim {cekim['no']} zaten filmde.")
        uyari = film_bilgi.sicrama_uyarisi(srv, film_dir, senaryo, no, cekim)
        srv.surec.film_hafif_is_baslat(film_dir.name, _is_kur("cekim_sec", film_dir, no, cekim["no"]))
        return {"film_id": film_dir.name, "sahne": no, "cekim": cekim["no"], "uyari": uyari,
                "message": f"Sahne {no}, çekim {cekim['no']} filme alınıyor."}
    _yanitla(handler, _cevap)


def _version_select(handler, body):
    def _cevap():
        film_dir, senaryo, _durum = _film_ac(body.get("film_id"))
        if body.get("surum") in (None, ""):
            raise _Hata("Sürüm numarası gerekli.")
        of = srv.otomatik_film
        surum = next((s for s in of.fc.surumleri_listele(film_dir) if str(s["no"]) == str(body["surum"])), None)
        if surum is None:
            raise _Hata(f"Sürüm {body.get('surum')} bulunamadı.", 404)
        if surum["etkin"]:
            raise _Hata(f"Sürüm {surum['no']} zaten şimdiki film.")
        uyari = "" if of.film_islemleri.surum_farki(film_dir, senaryo, surum)[1] else SURUM_UYARISI
        srv.surec.film_hafif_is_baslat(film_dir.name, _is_kur("surum_sec", film_dir, surum["no"]))
        return {"film_id": film_dir.name, "surum": surum["no"], "uyari": uyari,
                "message": f"Sürüm {surum['no']} filme alınıyor."}
    _yanitla(handler, _cevap)


def _restitch(handler, body):
    def _cevap():
        film_dir, senaryo, _durum = _film_ac(body.get("film_id"))
        if not any(srv.otomatik_film.fc.etkin_kunye(film_dir, n, senaryo) for n in range(1, len(senaryo["sahneler"]) + 1)):
            raise _Hata("Hazır sahne yok. Önce sahneleri üretin.")
        ses_esitle = bool(body.get("ses_esitle", True))
        srv.surec.film_hafif_is_baslat(film_dir.name, _is_kur("yeniden_birlestir", film_dir, ses_esitle))
        return {"film_id": film_dir.name, "ses_esitle": ses_esitle, "message": "Film yeniden birleştiriliyor."}
    _yanitla(handler, _cevap)


def _plan(handler, body):
    def _cevap():
        film_id = str(body.get("film_id") or "").strip()
        if film_id and not _FILM_ID_RE.match(film_id):
            raise _Hata(film_bilgi.ISTEK_BOZUK)
        _motor_var()
        senaryo = film_bilgi.senaryo_kur(srv, body)
        if film_id and body.get("secilen_cekimler"):        # dizi bolumu: yeni film boyle baslar (series_routes.py)
            srv.otomatik_film.fc.secilen_cekimleri_tasi(srv.FILM_JOBS_DIR / film_id, senaryo)
        return film_durumu.plan(srv, senaryo, film_id)
    _yanitla(handler, _cevap)


GET_ROTALARI = {"/api/film/takes": _takes}
POST_ROTALARI = {
    "/api/film/retake": _retake,
    "/api/film/take_select": _take_select,
    "/api/film/version_select": _version_select,
    "/api/film/restitch": _restitch,
    "/api/film/plan": _plan,
}
