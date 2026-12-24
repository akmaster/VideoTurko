"""Field lists of the library pages (Karakter, Kıyafet, Mekân, Nesne, Çekim stili).

Pure: reads the text files in studio/kutuphane/ and computes with them. Three jobs: which type-tree levels
and fields are visible for a record, cleaning what the browser or the text model sends, and building the
English description from the chosen values. The page gets the same lists from GET /api/library/fields.

File format (one definition per line, columns separated by "|", ";" starts a comment):
  %  tree level: id | label | condition | option=English ; ... ("*": another value may be typed)
  #  section: id | label | condition
     field: id | label | secim, renk, sayi or metin | options, limits or English meaning | example | English pattern | condition
A "!" after a field id puts the field first in the short description. A pattern "-" keeps it out of the text.
Conditions look at the tree only: "tur=İnsan & yas_grubu!=Bebek,Çocuk".
"""

from functools import lru_cache
from pathlib import Path
import re

KLASOR = Path(__file__).resolve().parents[1] / "kutuphane"
KOLEKSIYONLAR = {"karakter": "Karakter", "kiyafet": "Kıyafet", "mekan": "Mekân", "nesne": "Nesne", "stil": "Çekim stili"}
AZAMI_METIN = 120
DIZI_SINIRI = 800           # identity_en of a series cast record
SONUC_YOK = {"", "yok", "none", "no", "n/a"}
SIRADAN = re.compile(r"^(medium|average|normal|evenly spaced|regular|proportionate|moderate)\b")
# Sections left out of the text for a purpose. foto: cannot be seen. dizi: changes from scene to scene. gece: belongs to the day. karsi: the main view.
DISARIDA = {
    "foto": {"ses"},
    "foto_ust": {"ses"},
    "dizi": {"ses", "ifade", "zaman", "h_davranis", "kadraj"},
    "gece": {"ses", "zaman", "isik"},
    "karsi": {"ses", "kadraj"},
}
GORUNMEZ = {"ses", "nesne_sesi", "ortam_sesi", "kisilik"}
# A studio portrait shows no walk, and boots in a waist-up portrait gave a huge head on a small body (seen on the real card)
FOTODA_YOK = {"foto": {"yuruyus", "jest", "hareket"}, "foto_ust": {"yuruyus", "jest", "hareket", "bacak", "alt", "alt_parca", "alt_boy", "alt_kesim", "ayakkabi", "corap", "topuk"}}


def _secenekler(ham: str) -> list[dict]:
    sonuc = []
    for parca in ham.split(" ; "):
        m = re.fullmatch(r"([^=]+?)(?:=(.+?))?(?::(#[0-9a-f]{6}))?", parca.strip())
        o = {"ad": m[1]}
        if m[2]:
            o["en"] = m[2]
        if m[3]:
            o["renk"] = m[3]
        sonuc.append(o)
    return sonuc


def _alan(p: list[str]) -> dict:
    a = {"id": p[0].rstrip("!"), "ad": p[1], "tur": p[2]}
    if p[0].endswith("!"):
        a["esas"] = True
    if p[2] in ("secim", "renk"):
        a["secenekler"] = _secenekler(p[3])
    elif p[2] == "sayi":
        m = re.fullmatch(r"(\d+)-(\d+) (\S+)", p[3])
        a.update(en_az=int(m[1]), en_cok=int(m[2]), birim=m[3])
    elif p[2] == "metin":
        a["anlam"] = p[3]
    else:
        raise ValueError(f"{p[0]}: bilinmeyen alan türü {p[2]}")
    a.update({k: d for k, d in zip(("ornek", "kalip", "kosul"), p[4:7]) if d})
    return a


def oku(dosya: Path) -> dict:
    agac, bolumler = [], []
    for satir in dosya.read_text(encoding="utf-8").splitlines():
        satir = satir.strip()
        if not satir or satir[0] == ";":
            continue
        p = [x.strip() for x in satir.lstrip("%# ").split("|")]
        p += [""] * (7 - len(p))
        if satir[0] == "%":
            secenek = _secenekler(p[3])
            agac.append({"id": p[0], "ad": p[1], "kosul": p[2], "secenekler": [o for o in secenek if o["ad"] != "*"],
                         "elle": any(o["ad"] == "*" for o in secenek)})
        elif satir[0] == "#":
            bolumler.append({"id": p[0], "ad": p[1], "kosul": p[2], "alanlar": []})
        else:
            bolumler[-1]["alanlar"].append(_alan(p))
    return {"agac": agac, "bolumler": bolumler}


@lru_cache(maxsize=1)
def tanimlar() -> dict:
    return {k: {"ad": ad, **oku(KLASOR / f"{k}.txt")} for k, ad in KOLEKSIYONLAR.items()}


# ---------------------------------------------------------------------------
# What is visible
# ---------------------------------------------------------------------------
def kosul_uyar(kosul: str | None, agac: dict) -> bool:
    for parca in (kosul or "").split("&"):
        if not parca.strip():
            continue
        m = re.fullmatch(r"\s*(\w+)(!?=)(.+)", parca)
        degerler = [d.strip() for d in m[3].split(",")]
        if (agac.get(m[1]) in degerler) != (m[2] == "="):
            return False
    return True


def basamaklar(koleksiyon: str, agac: dict) -> list[dict]:
    """The tree levels that apply, up to and including the first one that is not chosen yet."""
    sonuc, gorulen = [], set()
    for b in tanimlar()[koleksiyon]["agac"]:
        if b["id"] in gorulen or not kosul_uyar(b["kosul"], agac):
            continue
        gorulen.add(b["id"])
        sonuc.append(b)
        if not agac.get(b["id"]):
            break
    return sonuc


def bolumler(koleksiyon: str, agac: dict) -> list[dict]:
    sonuc = []
    for b in tanimlar()[koleksiyon]["bolumler"]:
        if kosul_uyar(b["kosul"], agac):
            alanlar = [a for a in b["alanlar"] if kosul_uyar(a.get("kosul"), agac)]
            if alanlar:
                sonuc.append({**b, "alanlar": alanlar})
    return sonuc


def alanlar(koleksiyon: str, agac: dict) -> list[dict]:
    return [a for b in bolumler(koleksiyon, agac) for a in b["alanlar"]]


# ---------------------------------------------------------------------------
# Cleaning
# ---------------------------------------------------------------------------
def buyuk_bas(metin: str) -> str:
    return metin[:1].replace("i", "İ").upper() + metin[1:]


def tek_satir(deger, sinir: int = AZAMI_METIN) -> str:
    return " ".join(str(deger if deger is not None else "").split())[:sinir].strip()


def _basamaga_uyar(koleksiyon: str, b: dict, deger: str) -> bool:
    """A listed option, or a typed value that is not an option of another branch (a dog is no bird)."""
    if any(o["ad"] == deger for o in b["secenekler"]):
        return True
    return b["elle"] and all(o["ad"] != deger for x in tanimlar()[koleksiyon]["agac"] if x["id"] == b["id"] for o in x["secenekler"])


def agaci_temizle(koleksiyon: str, ham) -> dict:
    """Keeps the choices that fit together; everything below a wrong or missing choice goes."""
    ham, agac = ham if isinstance(ham, dict) else {}, {}
    while True:
        b = basamaklar(koleksiyon, agac)[-1]
        deger = tek_satir(ham.get(b["id"]), 40)
        if b["id"] in agac or not deger or not _basamaga_uyar(koleksiyon, b, deger):
            return agac
        agac[b["id"]] = deger


def degeri_temizle(a: dict, ham):
    """The value as it is stored, or None when it does not fit the field."""
    if a["tur"] == "sayi":
        try:
            n = round(float(str(ham).replace(",", ".")))
        except (TypeError, ValueError, OverflowError):
            return None
        return n if a["en_az"] <= n <= a["en_cok"] else None
    metin = tek_satir(ham)
    if a["tur"] == "metin":
        return metin or None
    return metin if any(o["ad"] == metin for o in a["secenekler"]) else None


def alanlari_temizle(koleksiyon: str, agac: dict, ham) -> dict:
    ham = ham if isinstance(ham, dict) else {}
    sonuc = {}
    for a in alanlar(koleksiyon, agac):
        if ham.get(a["id"]) is not None:
            d = degeri_temizle(a, ham[a["id"]])
            if d is not None:
                sonuc[a["id"]] = d
    return sonuc


# ---------------------------------------------------------------------------
# English description
# ---------------------------------------------------------------------------
def _ceviri(ceviri: dict, anahtar: str, deger: str) -> str | None:
    c = (ceviri or {}).get(anahtar)
    return c["en"] if isinstance(c, dict) and c.get("tr") == deger and c.get("en") else None


def agac_en(koleksiyon: str, agac: dict, ceviri: dict | None = None) -> dict:
    sonuc = {}
    for b in basamaklar(koleksiyon, agac):
        d = agac.get(b["id"])
        if d:
            sonuc[b["id"]] = next((o["en"] for o in b["secenekler"] if o["ad"] == d), None) or _ceviri(ceviri or {}, f"agac.{b['id']}", d) or d
    return sonuc


def cevrilmemis(koleksiyon: str, agac: dict, degerler: dict, ceviri: dict | None) -> dict:
    """Hand-written values whose English text is missing: {key: Turkish text}."""
    ceviri, sonuc = ceviri or {}, {}
    for b in basamaklar(koleksiyon, agac):
        d = agac.get(b["id"])
        if d and all(o["ad"] != d for o in b["secenekler"]) and not _ceviri(ceviri, f"agac.{b['id']}", d):
            sonuc[f"agac.{b['id']}"] = d
    for a in alanlar(koleksiyon, agac):
        d = degerler.get(a["id"])
        if a["tur"] == "metin" and a.get("kalip") != "-" or a["id"] == "koken":
            if d and str(d).casefold() not in SONUC_YOK and not _ceviri(ceviri, a["id"], d):
                sonuc[a["id"]] = d
    return sonuc


def _parca(a: dict, deger, ceviri: dict) -> str:
    if a.get("kalip") == "-":
        return ""
    if a["tur"] in ("secim", "renk"):
        en = next((o.get("en", "") for o in a["secenekler"] if o["ad"] == deger), "")
        if SIRADAN.match(en):           # an average ear says nothing and only makes the text longer
            return ""
    elif a["tur"] == "metin":
        if str(deger).casefold() in SONUC_YOK:
            return ""
        en = _ceviri(ceviri, a["id"], deger) or str(deger)
        if en.casefold() in SONUC_YOK:
            return ""
    else:
        en = str(deger)
    return a.get("kalip", "{}").format(en) if en else ""


def _bas(koleksiyon: str, t: dict, degerler: dict, ceviri: dict) -> str:
    """The opening words, from the type tree."""
    if koleksiyon == "karakter" and t.get("tur") == "human":
        kadin, grup = t.get("cinsiyet") == "female", t.get("yas_grubu")
        kim = {"baby": "baby girl" if kadin else "baby boy", "child": "girl" if kadin else "boy",
               "teenager": "teenage girl" if kadin else "teenage boy"}.get(grup, ("woman" if kadin else "man") if t.get("cinsiyet") else "person")
        yas = degerler.get("yas")
        sifat = f"{'middle-aged ' if grup == 'middle-aged' else ''}{yas}-year-old" if yas else {"elderly": "elderly", "middle-aged": "middle-aged", "young adult": "young"}.get(grup, "")
        koken = degerler.get("koken") or ""
        koken = "" if koken.casefold() in SONUC_YOK else _ceviri(ceviri, "koken", koken) or koken
        if re.search(r"\b(of|region|coast|from)\b", koken):        # "Black Sea region of Turkey" cannot stand before the noun
            kim, koken = f"{kim} from {koken.removeprefix('from ')}", ""
        return " ".join(x for x in ("a", sifat, koken, kim) if x)
    if koleksiyon == "karakter":
        yas = {"baby": "young", "old": "old"}.get(t.get("yas_grubu"), "")
        return " ".join(x for x in ("a", yas, t.get("cinsiyet"), t.get("irk") or t.get("hayvan") or t.get("sinif") or "animal") if x)
    if koleksiyon == "kiyafet":
        kim = t.get("kim")
        return " ".join(x for x in ("a", t.get("mevsim"), t.get("tarz"), "outfit", f"for a {kim}" if kim else "") if x)
    if koleksiyon == "mekan":
        yer, ic = t.get("yer") or t.get("tur") or "place", t.get("ortam") == "interior"
        return f"{'interior of ' if ic else ''}a {yer}"
    if koleksiyon == "nesne":
        return f"a {t.get('cesit') or t.get('tur') or 'object'}"
    return f"{t['tur']} style" if t.get("tur") else ""


def _tanimlik(metin: str) -> str:
    return re.sub(r"\ba (?=(?:[aeio]|8\d*-|1[18]-)\w*)", "an ", metin, count=1, flags=re.I)


def tarif(koleksiyon: str, agac: dict, degerler: dict, ceviri: dict | None = None, amac: str = "tam", sinir: int | None = None) -> str:
    """The English description. amac: "tam" for prompts, "foto" without sounds, "foto_ust" from the waist up, "dizi" only what stays the same in every scene,
    "gece" for the night view of a place, "karsi" for views that turn away from the main one.

    With a limit the fields marked "!" are taken first, then the others in order while they fit.
    """
    ceviri, disarida, gorunmez = ceviri or {}, DISARIDA.get(amac, set()), GORUNMEZ | FOTODA_YOK.get(amac, set())
    bas = _tanimlik(_bas(koleksiyon, agac_en(koleksiyon, agac, ceviri), degerler, ceviri))
    parcalar = []
    for b in bolumler(koleksiyon, agac):
        if b["id"] in disarida:
            continue
        for a in b["alanlar"]:
            if degerler.get(a["id"]) is None or (amac != "tam" and a["id"] in gorunmez):
                continue
            p = _parca(a, degerler[a["id"]], ceviri)
            if p:
                parcalar.append((bool(a.get("esas")), p))
    if sinir:
        secili, uzunluk = set(), len(bas)
        for i in sorted(range(len(parcalar)), key=lambda i: not parcalar[i][0]):
            if uzunluk + 2 + len(parcalar[i][1]) <= sinir:
                secili.add(i)
                uzunluk += 2 + len(parcalar[i][1])
        parcalar = [p for i, p in enumerate(parcalar) if i in secili]
    return ", ".join(x for x in [bas, *(p for _, p in parcalar)] if x)


def ozet(koleksiyon: str, agac: dict) -> str:
    """The Turkish line under the name in lists: 'Kadın, genç yetişkin'."""
    d = [agac[b["id"]] for b in basamaklar(koleksiyon, agac) if agac.get(b["id"])]
    if koleksiyon == "karakter" and d:
        d = d[1:][-2:] if d[0] == "İnsan" else [agac.get("irk") or agac.get("hayvan") or agac.get("sinif") or d[0]] + ([agac["yas_grubu"]] if agac.get("yas_grubu") else [])
    elif koleksiyon in ("mekan", "nesne"):
        d = d[-2:]
    return ", ".join([d[0], *(x[0].replace("İ", "i").replace("I", "ı").lower() + x[1:] for x in d[1:])]) if d else ""
