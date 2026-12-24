"""Records of the library pages: characters, outfits, places, objects and shooting styles.

Characters stay in girdi/karakterler.json, where older versions and the Üret menu read them; the page adds its
own keys next to the old ones, so a character saved before keeps working. The other collections share
girdi/kutuphane.json. Field lists and the English description come from kutuphane_alan.py.

GET  /api/library/fields            tree and field lists of all pages
GET  /api/library/records           ?koleksiyon=  records, newest first
POST /api/library/save              {koleksiyon, id, anlat, agac, alanlar, el, ceviri, tarif?, giyili?, giyim?: sade | yazili}
POST /api/library/describe          same body, nothing is stored: the English text
POST /api/library/copy | delete     {koleksiyon, id}
POST /api/library/photo             {koleksiyon, id, aci, yol | yeni_aci}  own picture, removal (yol: ""), other angle name
POST /api/library/to_series         {koleksiyon, id, series_id}
POST /api/library/outfit_from_note  {id}  the clothes in the character's note become an outfit record that it wears
POST /api/library/voice[/preview]   {id, ses, metin}
"""

import re
import threading
import time
import uuid

from studio import series_manager, series_voice, series_voice_store
from studio.sunucu import kutuphane_alan as alan
from studio.sunucu import kutuphane_giyim as giyim
from studio.sunucu import kutuphane_tur

srv = None  # bound by studio/server.py at import time

ACILAR = {
    "karakter": {"onden": "Önden", "capraz": "Çapraz", "yandan": "Yandan", "arkadan": "Arkadan", "tamboy": "Tam boy"},
    "kiyafet": {"onden": "Önden", "arkadan": "Arkadan", "kumas": "Kumaş"},
    "mekan": {"genel": "Genel", "karsi": "Karşı açı", "ayrinti": "Ayrıntı", "gece": "Gece"},
    "nesne": {"onden": "Önden", "yandan": "Yandan", "arkadan": "Arkadan", "yakin": "Yakın"},
    "stil": {"ornek": "Örnek kare"},
}
DIZI_TURU = {"karakter": "character", "mekan": "location", "nesne": "prop", "kiyafet": "prop"}
SES_KLASORU = "_kutuphane"      # runs/series/_kutuphane/ses; not a series id, so it is never listed as one
AZAMI_TARIF = 4000
_kilit = threading.RLock()


class Hata(Exception):
    """A request that cannot be done, with its HTTP code."""

    def __init__(self, mesaj: str, kod: int = 400):
        super().__init__(mesaj)
        self.kod = kod


def yanitla(handler, islev) -> None:
    try:
        yanit = islev()
    except (Hata, srv.dizi_ses.Uygunsuz) as e:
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
        print(f"Karakter sayfası isteği işlenemedi: {type(e).__name__}: {e}", flush=True)
        handler.send_error_json("İstek işlenemedi. Sayfayı yenileyip yeniden deneyin.", 500)
    else:
        handler.send_json({"success": True, **yanit})


# ---------------------------------------------------------------------------
# Storage
# ---------------------------------------------------------------------------
def _dosya():
    return srv.GIRDI_DIR / "kutuphane.json"


def koleksiyon_oku(deger) -> str:
    k = str(deger or "")
    if k not in alan.KOLEKSIYONLAR:
        raise Hata("Sayfa tanınmadı. Sayfayı yenileyip yeniden deneyin.")
    return k


def _hepsi(koleksiyon: str) -> list[dict]:
    """The stored list that holds this collection (characters have their own file)."""
    return srv.load_characters() if koleksiyon == "karakter" else srv.kayitlar._liste_oku(_dosya()) or []


def _yaz(koleksiyon: str, liste: list[dict]) -> None:
    if not (srv.save_characters(liste) if koleksiyon == "karakter" else srv.kayitlar._liste_yaz(_dosya(), liste)):
        raise Hata("Kaydedilemedi. Diskte yer kalmamış ya da dosya başka bir programda açık olabilir.", 500)


def _bul(liste: list[dict], koleksiyon: str, kimlik) -> dict:
    kimlik = str(kimlik or "")
    k = next((k for k in liste if str(k.get("id")) == kimlik and (koleksiyon == "karakter" or k.get("koleksiyon") == koleksiyon)), None)
    if not kimlik or k is None:
        raise Hata("Kayıt bulunamadı. Silinmiş olabilir.", 404)
    return k


def bul(koleksiyon: str, kimlik) -> dict:
    with _kilit:
        return _bul(_hepsi(koleksiyon), koleksiyon, kimlik)


def eklenen_turler(koleksiyon: str) -> list[dict]:
    """Types that the records added to the lists (kutuphane_tur.eklenenler)."""
    with _kilit:
        return kutuphane_tur.eklenenler(koleksiyon, [k for k in _hepsi(koleksiyon) if koleksiyon == "karakter" or k.get("koleksiyon") == koleksiyon])


def degistir(koleksiyon: str, kimlik, islev) -> dict:
    """Reads the record again, runs islev(record) and writes the file: a job and the page never undo each other's change."""
    with _kilit:
        liste = _hepsi(koleksiyon)
        k = _bul(liste, koleksiyon, kimlik)
        islev(k)
        _eski_alanlari_yaz(koleksiyon, k)
        _yaz(koleksiyon, liste)
        return k


def fotolar(koleksiyon: str, k: dict) -> dict:
    """Angle -> path. A character from an older version has only face_img; that is its front photo."""
    f = {a: y for a, y in (k.get("fotolar") or {}).items() if a in ACILAR[koleksiyon] and y}
    if koleksiyon == "karakter" and "fotolar" not in k and k.get("face_img"):
        f = {"onden": k["face_img"]}
    return f


def kapak(koleksiyon: str, k: dict) -> str:
    f = fotolar(koleksiyon, k)
    return next((f[a] for a in ACILAR[koleksiyon] if f.get(a)), "")


def _eski_alanlari_yaz(koleksiyon: str, k: dict) -> None:
    """The keys that the Üret menu and older versions read."""
    if koleksiyon != "karakter":
        return
    if k.get("agac"):
        k["role"] = alan.ozet(koleksiyon, k["agac"])
    k["prompt_snippet"] = tarif(koleksiyon, k)
    k["fotolar"] = fotolar(koleksiyon, k)       # before face_img changes: an older record has its photo only there
    k["face_img"] = giydirme_fotosu(k) or kapak(koleksiyon, k)
    k["avatar_url"] = f"/media/{k['face_img']}" if k["face_img"] else ""


def giyili(k: dict) -> dict | None:
    """The outfit record the character wears, if it still exists."""
    if not k.get("giyili"):
        return None
    try:
        return bul("kiyafet", k["giyili"])
    except Hata:
        return None


def giydirme_fotosu(k: dict) -> str:
    """The photo of the character in the outfit it wears."""
    return next((d["yol"] for d in k.get("giydirmeler") or [] if d.get("kiyafet_id") == k.get("giyili")), "") if k.get("giyili") else ""


def tarif(koleksiyon: str, k: dict, amac: str = "tam", sinir: int | None = None) -> str:
    """The English text of a record. Text typed by hand wins over the fields."""
    if k.get("tarif_el") or (koleksiyon == "karakter" and not k.get("agac")):
        metin = str(k.get("tarif_el") or k.get("prompt_snippet") or "").strip()
        if amac == "dizi" and (kiyafet := giyili(k) if koleksiyon == "karakter" else None) and sinir:    # the page shows the text as typed; the cast gets the chosen outfit too
            ek = f", wearing {tarif('kiyafet', kiyafet, amac, 300)}"
            return (metin if len(metin) + len(ek) <= sinir else metin[:sinir - len(ek)].rsplit(",", 1)[0]) + ek
        return metin[:sinir].rsplit(",", 1)[0] if sinir and len(metin) > sinir else metin
    degerler, kiyafet, ek = dict(k.get("alanlar") or {}), giyili(k) if koleksiyon == "karakter" else None, ""
    if koleksiyon == "karakter" and (kiyafet or giyim.secim(k) == "sade"):
        for a in (*giyim.giyim_alanlari(), *(giyim.GIYSI_CAGIRAN if amac != "tam" else ())):
            degerler.pop(a, None)
        ek = f"wearing {tarif('kiyafet', kiyafet, amac, 300 if sinir else None)}" if kiyafet else giyim.sade_en(amac)
        ek = f", {ek}"
    return alan.tarif(koleksiyon, k.get("agac") or {}, degerler, k.get("ceviri"), amac, sinir - len(ek) if sinir else None) + ek


def gorunum(koleksiyon: str, k: dict) -> dict:
    """The record as the page gets it."""
    agac = k.get("agac") or {}
    degerler = k.get("alanlar") or ({"ad": k["name"]} if koleksiyon == "karakter" and k.get("name") else {})
    g = {
        "id": k.get("id"), "koleksiyon": koleksiyon, "ad": (k.get("name") if koleksiyon == "karakter" else k.get("ad")) or "",
        "ozet": alan.ozet(koleksiyon, agac) or str(k.get("role") or ""), "anlat": k.get("anlat", k.get("description") or ""),
        "agac": agac, "alanlar": degerler, "el": k.get("el") or [], "ceviri": k.get("ceviri") or {},
        "tarif": tarif(koleksiyon, k), "elle_tarif": bool(k.get("tarif_el")) or (not agac and bool(k.get("prompt_snippet"))),
        "cevrilmemis": len(alan.cevrilmemis(koleksiyon, agac, degerler, k.get("ceviri"))),
        "fotolar": {a: {"yol": y, "url": f"/media/{y}"} for a, y in fotolar(koleksiyon, k).items()},
        "kendi": k.get("kendi") or [], "cekim": k.get("cekim"),
    }
    if koleksiyon == "karakter":
        g.update(ses=k.get("ses"), giyili=k.get("giyili") or "", name=g["ad"], giyim=giyim.secim(k), yazili_giysi=giyim.yazili_mi(k), not_giysisi=not_giysisi(k),
                 giydirmeler=[{**d, "url": f"/media/{d['yol']}"} for d in k.get("giydirmeler") or []])
    return g


def liste(koleksiyon: str) -> list[dict]:
    with _kilit:
        kayitlar = [k for k in _hepsi(koleksiyon) if koleksiyon == "karakter" or k.get("koleksiyon") == koleksiyon]
    return [gorunum(koleksiyon, k) for k in reversed(kayitlar)]


# ---------------------------------------------------------------------------
# Saving
# ---------------------------------------------------------------------------
def istekten(koleksiyon: str, body: dict) -> dict:
    """The part of a record that the page sends, cleaned."""
    agac = alan.agaci_temizle(koleksiyon, body.get("agac"))
    degerler = alan.alanlari_temizle(koleksiyon, agac, body.get("alanlar"))
    ad = alan.tek_satir((body.get("alanlar") or {}).get("ad") if isinstance(body.get("alanlar"), dict) else "", 60)
    if ad:
        degerler["ad"] = ad
    izinli = {"agac", *degerler}
    ceviri = {str(a): {"tr": alan.tek_satir(c.get("tr")), "en": alan.tek_satir(c.get("en"), 200)}
              for a, c in (body.get("ceviri") or {}).items() if isinstance(c, dict) and (a in degerler or str(a).startswith("agac."))} \
        if isinstance(body.get("ceviri"), dict) else {}
    return {"anlat": str(body.get("anlat") or "").strip()[:600], "agac": agac, "alanlar": degerler, "ceviri": ceviri,
            "el": [a for a in dict.fromkeys(body.get("el") if isinstance(body.get("el"), list) else []) if a in izinli],
            "tarif_el": str(body.get("tarif_el") or "").strip()[:AZAMI_TARIF]}


def kaydet(koleksiyon: str, body: dict) -> dict:
    veri = istekten(koleksiyon, body)
    ad = veri["alanlar"].get("ad")
    if not ad:
        raise Hata("Ad boş, bir ad yazın.")
    with _kilit:
        kayitlar = _hepsi(koleksiyon)
        if body.get("id"):
            k = _bul(kayitlar, koleksiyon, body["id"])
            if koleksiyon == "karakter" and veri["agac"] and not k.get("agac") and k.get("prompt_snippet"):
                k.setdefault("eski_tarif", k["prompt_snippet"])     # typed in an older version; the fields replace it, the text is kept
        else:
            k = {"id": f"{koleksiyon}-{uuid.uuid4().hex[:10]}"}
            if koleksiyon != "karakter":
                k["koleksiyon"] = koleksiyon
            kayitlar.append(k)
        k.update(veri, tarih=time.strftime("%Y-%m-%dT%H:%M:%S"))
        if koleksiyon == "karakter":
            k["name"] = ad
            k["description"] = veri["anlat"]
            if "giyili" in body:
                k["giyili"] = str(body.get("giyili") or "")
            if body.get("giyim") in giyim.SECIMLER:
                k["giyim"] = body["giyim"]
        else:
            k["ad"] = ad
        _eski_alanlari_yaz(koleksiyon, k)
        _yaz(koleksiyon, kayitlar)
        return k


def _nottan_gelen(k: dict, ad: str) -> dict | None:
    """The outfit that was already made from this note of this character."""
    return next((x for x in _hepsi("kiyafet") if x.get("koleksiyon") == "kiyafet" and x.get("nottan") == {"karakter": k.get("id"), "giysi": ad}), None) if ad and k.get("id") else None


def not_giysisi(k: dict) -> dict | None:
    """The clothes that the note names, for the button of the page. giyili: the character already wears them; kayitli: the outfit record exists."""
    ad = giyim.not_giysisi(k)
    with _kilit:
        x = _nottan_gelen(k, ad)
    return {"ad": ad, "kayitli": bool(x), "giyili": bool(x) and x["id"] == k.get("giyili")} if ad else None


def nottan_giydir(kimlik) -> tuple[dict, dict]:
    """(character, outfit). A second call wears the same outfit record again and makes no other one."""
    with _kilit:
        k = bul("karakter", kimlik)
        ad = giyim.not_giysisi(k)
        if not ad:
            raise Hata("Notta giysi bulunamadı. Örnek: kırmızı montlu adam.")
        x = _nottan_gelen(k, ad)
        if x is None:
            x = kaydet("kiyafet", giyim.nottan_kiyafet(k))
            x = degistir("kiyafet", x["id"], lambda y: y.update(nottan={"karakter": k["id"], "giysi": ad}))
        return degistir("karakter", k["id"], lambda y: y.update(giyili=x["id"])), x


def kopyala(koleksiyon: str, kimlik) -> dict:
    with _kilit:
        kayitlar = _hepsi(koleksiyon)
        asil = _bul(kayitlar, koleksiyon, kimlik)
        ad_alani = "name" if koleksiyon == "karakter" else "ad"
        adlar = {str(k.get(ad_alani)).casefold() for k in kayitlar}
        kok = re.sub(r" \d+$", "", str(asil.get(ad_alani) or "Kayıt"))[:54]
        ad = next(f"{kok} {n}" for n in range(2, 10000) if f"{kok} {n}".casefold() not in adlar)
        k = {**asil, "id": f"{koleksiyon}-{uuid.uuid4().hex[:10]}", ad_alani: ad, "alanlar": {**(asil.get("alanlar") or {}), "ad": ad}}
        kayitlar.append(k)
        _yaz(koleksiyon, kayitlar)
        return k


def sil(koleksiyon: str, kimlik) -> None:
    """Removes the record only. The picture files stay: videos and series may use them."""
    with _kilit:
        kayitlar = _hepsi(koleksiyon)
        k = _bul(kayitlar, koleksiyon, kimlik)
        _yaz(koleksiyon, [x for x in kayitlar if x is not k])


def medya_yolu(yol) -> str:
    """girdi/... or runs/... for a file inside those folders; anything else is refused."""
    dosya = srv.resolve_media_path(str(yol or ""), [srv.GIRDI_DIR, srv.RUNS_DIR])
    if not dosya or not dosya.is_file() or dosya.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp"):
        raise Hata("Fotoğraf bulunamadı. Yeniden ekleyin.")
    for on_ek, kok in (("girdi", srv.GIRDI_DIR), ("runs", srv.RUNS_DIR)):
        if srv.is_safe_subpath(dosya, [kok]):
            return f"{on_ek}/{dosya.resolve().relative_to(kok.resolve()).as_posix()}"
    raise Hata("Fotoğraf bulunamadı. Yeniden ekleyin.")


def foto_yaz(koleksiyon: str, kimlik, aci: str, yol: str, kendi: bool = False) -> dict:
    def _islev(k):
        f = fotolar(koleksiyon, k)
        f.pop(aci, None)
        if yol:
            f[aci] = yol
        k["fotolar"] = f
        k["kendi"] = [a for a in k.get("kendi") or [] if a != aci] + ([aci] if kendi and yol else [])
        if yol and k.get("cekim"):
            k["cekim"]["bekleyen"] = [a for a in k["cekim"].get("bekleyen", []) if a != aci]
    return degistir(koleksiyon, kimlik, _islev)


def _foto(body: dict) -> dict:
    koleksiyon = koleksiyon_oku(body.get("koleksiyon"))
    aci = str(body.get("aci") or "")
    if aci not in ACILAR[koleksiyon]:
        raise Hata("Açı tanınmadı.")
    yeni = body.get("yeni_aci")
    if yeni is None:
        return foto_yaz(koleksiyon, body.get("id"), aci, medya_yolu(body["yol"]) if body.get("yol") else "", kendi=True)
    if yeni not in ACILAR[koleksiyon]:
        raise Hata("Açı tanınmadı.")

    def _degis(k):
        f = fotolar(koleksiyon, k)
        f[aci], f[yeni] = f.get(yeni), f.get(aci)
        k["fotolar"] = {a: y for a, y in f.items() if y}
        k["kendi"] = [{aci: yeni, yeni: aci}.get(a, a) for a in k.get("kendi") or []]
        if k.get("cekim"):
            k["cekim"]["bekleyen"] = [a for a in ACILAR[koleksiyon] if a in {{aci: yeni, yeni: aci}.get(b, b) for b in k["cekim"].get("bekleyen", [])}]
    return degistir(koleksiyon, body.get("id"), _degis)


# ---------------------------------------------------------------------------
# Mini dizi and voice
# ---------------------------------------------------------------------------
def _diziye_ekle(body: dict) -> dict:
    koleksiyon = koleksiyon_oku(body.get("koleksiyon"))
    if koleksiyon not in DIZI_TURU:
        raise Hata("Çekim stili kadroya eklenmez.")
    k = bul(koleksiyon, body.get("id"))
    sid = str(body.get("series_id") or "")
    if not series_manager.get_series(srv.SERIES_DIR, sid):
        raise Hata("Dizi bulunamadı.", 404)
    ad, metin = str(k.get("name") or k.get("ad") or ""), tarif(koleksiyon, k, "dizi", alan.DIZI_SINIRI)
    if not metin:
        raise Hata("Tarif boş. Önce alanları doldurun.")
    ser = series_manager.upsert_cast_asset(
        srv.SERIES_DIR, sid, kind=DIZI_TURU[koleksiyon], name=ad, identity_en=metin, ref_image=giydirme_fotosu(k) or kapak(koleksiyon, k), asset_id="",
        allowed_roots=[srv.GIRDI_DIR, srv.RUNS_DIR], base_root=srv.ROOT, description_tr=str(k.get("anlat") or k.get("description") or ""))
    kadro = next(c for c in ser["cast"] if c["kind"] == DIZI_TURU[koleksiyon] and c["name"].casefold() == ad[:80].casefold())
    if isinstance(k.get("ses"), dict):
        ses = srv.dizi_ses._ses_oku(sid, ser, kadro, k["ses"])
        ser = series_manager.set_cast_voice(srv.SERIES_DIR, sid, kadro["id"], ses)
    return {"series": srv.series_routes._attach_render_progress(ser, srv), "asset_id": kadro["id"]}


def _ses_kaydet(body: dict) -> dict:
    k = bul("karakter", body.get("id"))
    ses = None if body.get("ses") is None else srv.dizi_ses._ses_oku(SES_KLASORU, {"cast": []}, k, body["ses"])

    def _islev(kayit):
        kayit.pop("ses", None)
        if ses:
            kayit["ses"] = ses
    return {"kayit": gorunum("karakter", degistir("karakter", k["id"], _islev))}


def _ses_dene(body: dict) -> dict:
    k = bul("karakter", body.get("id"))
    yanit, ses = srv.dizi_ses.deneme(SES_KLASORU, {"cast": []}, k, body)
    if series_voice.ses_izi(k.get("ses")) == series_voice.ses_izi(ses):
        degistir("karakter", k["id"], lambda x: x["ses"].update(ornek_url=yanit["audio_url"]) if x.get("ses") else None)
    return yanit


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
def _alanlar(handler, query):
    yanitla(handler, lambda: {"koleksiyonlar": {k: {**t, "acilar": [{"id": a, "ad": ad} for a, ad in ACILAR[k].items()]} for k, t in alan.tanimlar().items()},
                              "cekim": srv.kutuphane_foto.olanaklar()})


def _kayitlar(handler, query):
    yanitla(handler, lambda: {"kayitlar": liste(koleksiyon_oku((query.get("koleksiyon") or [""])[0]))})


def _kayit_yaniti(handler, islev):
    """Runs islev() -> (collection, record) and answers with the record as the page shows it."""
    def _cevap():
        koleksiyon, k = islev()
        return {"kayit": gorunum(koleksiyon, k)}
    yanitla(handler, _cevap)


def _kaydet(handler, body):
    _kayit_yaniti(handler, lambda: (k := koleksiyon_oku(body.get("koleksiyon")), kaydet(k, body)))


def _kopyala(handler, body):
    _kayit_yaniti(handler, lambda: (k := koleksiyon_oku(body.get("koleksiyon")), kopyala(k, body.get("id"))))


def _foto_yaz(handler, body):
    _kayit_yaniti(handler, lambda: (koleksiyon_oku(body.get("koleksiyon")), _foto(body)))


def _sil(handler, body):
    def _cevap():
        sil(koleksiyon_oku(body.get("koleksiyon")), body.get("id"))
        return {}
    yanitla(handler, _cevap)


def _tarif(handler, body):
    def _cevap():
        k = koleksiyon_oku(body.get("koleksiyon"))
        veri = {**istekten(k, body), "giyili": body.get("giyili"), "giyim": body.get("giyim"), "id": body.get("id")}
        return {"not_giysisi": not_giysisi(veri) if k == "karakter" else None, "tarif": tarif(k, veri), "cevrilmemis": len(alan.cevrilmemis(k, veri["agac"], veri["alanlar"], veri["ceviri"])), "ozet": alan.ozet(k, veri["agac"])}
    yanitla(handler, _cevap)


def _nottan_giydir(handler, body):
    def _cevap():
        k, x = nottan_giydir(body.get("id"))
        return {"kayit": gorunum("karakter", k), "kiyafet": gorunum("kiyafet", x)}
    yanitla(handler, _cevap)


GET_ROTALARI = {"/api/library/fields": _alanlar, "/api/library/records": _kayitlar}
POST_ROTALARI = {
    "/api/library/save": _kaydet,
    "/api/library/describe": _tarif,
    "/api/library/copy": _kopyala,
    "/api/library/delete": _sil,
    "/api/library/photo": _foto_yaz,
    "/api/library/outfit_from_note": _nottan_giydir,
    "/api/library/to_series": lambda h, b: yanitla(h, lambda: _diziye_ekle(b)),
    "/api/library/voice": lambda h, b: yanitla(h, lambda: _ses_kaydet(b)),
    "/api/library/voice/preview": lambda h, b: yanitla(h, lambda: _ses_dene(b)),
}
