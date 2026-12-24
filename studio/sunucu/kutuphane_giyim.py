"""What a character wears: the plain basic outfit, an outfit of the Kıyafet page, or clothes written in an older version.

A person has one choice. The outfit record in "giyili" wins; without one the record's "giyim" says "sade" (plain
basic outfit) or "yazili" (the clothing fields of an older version, which stay in the record). A character saved
before this choice existed keeps its written clothes.

The second half reads clothes out of a note ("kırmızı montlu adam") and makes an outfit record of them. What the
note leaves open is the basic outfit, so the character is always fully dressed. Pure functions, no server state.
"""

import re

from studio.sunucu import kutuphane_alan as alan
from studio.sunucu import kutuphane_sozcuk as sozcuk

SADE = {"ust": ("Düz gri tişört", "plain solid grey T-shirt"), "alt": ("Düz gri uzun pantolon", "plain solid grey full-length trousers"),
        "ayakkabi": ("Sade beyaz spor ayakkabı", "plain white sneakers")}
SECIMLER = ("sade", "yazili")
# A job draws its uniform and a rich background its suit, whatever else the text says the person wears
GIYSI_CAGIRAN = ("meslek", "yasam")
_PARCALAR = ("ust", "alt", "dis_giyim", "ayakkabi")


def giyim_alanlari() -> set[str]:
    return {a["id"] for b in alan.tanimlar()["karakter"]["bolumler"] if b["id"] == "giyim" for a in b["alanlar"]}


def insan_mi(k: dict) -> bool:
    return (k.get("agac") or {}).get("tur") == "İnsan"


def yazili_mi(k: dict) -> bool:
    """Whether clothes are written in the record's own fields."""
    d = k.get("alanlar") or {}
    return insan_mi(k) and any(str(d.get(a) or "").casefold() not in alan.SONUC_YOK for a in _PARCALAR)


def secim(k: dict) -> str:
    """"sade" or "yazili": what the character wears when no outfit record is chosen."""
    if not insan_mi(k):
        return ""
    return "yazili" if yazili_mi(k) and k.get("giyim") != "sade" else "sade"


def sade_en(amac: str = "tam") -> str:
    """The basic outfit in English. Shoes and trousers in a waist-up portrait give a small body with a huge head."""
    en = {a: e for a, (_, e) in SADE.items()}
    return f"wearing a {en['ust']}" if amac == "foto_ust" else f"wearing a {en['ust']}, {en['alt']} and {en['ayakkabi']}"


# ---------------------------------------------------------------------------
# Clothes named in a note
# ---------------------------------------------------------------------------
# Fields of the outfit page, outermost first: "yelek" stands in two lists and counts once
GIYSI_ALANLARI = ("dis_parca", "ust_parca", "alt_parca", "ayakkabi", "sapka", "eldiven", "atki", "kemer", "canta", "taki", "corap")
GIYER = re.compile(r"\b(giy\w*|tak(?:an|ıyor|mış|ar|ılı)\w*|üzerinde\w*|üstünde\w*|ayağında\w*|başında\w*|boynunda\w*|kıyafet\w*)")
BURUN = re.compile(r"\bkemerli\s+(?=burun)")


def nottaki_giysiler(anlat: str) -> dict:
    """{field: (Turkish, English)} of the clothes the note puts on the person.

    "bot" is also a boat and "atlet" an athlete, so a bare word counts only with a colour, a material, the ending -li
    ("botlu"), or a verb of wearing somewhere in the note.
    """
    metin, sonuc, gorulen = BURUN.sub("", sozcuk._kucuk(anlat)), {}, set()
    for a in GIYSI_ALANLARI:
        parca, bulunan = sozcuk.nottaki_parca(a, metin)
        if not parca or bulunan in gorulen:
            continue
        lu = re.search(sozcuk._kok(bulunan) + r"l[ıiuü](?!\w)", metin)
        if len(parca) == 1 and not lu and not GIYER.search(metin):
            continue
        gorulen.add(bulunan)
        sonuc[a] = sozcuk.birlestir(a, parca)
    return sonuc


def _ad(giysiler: dict) -> str:
    adlar = [tr for tr, _ in giysiler.values()]
    return ", ".join([adlar[0], *(x[:1].replace("İ", "i").replace("I", "ı").lower() + x[1:] for x in adlar[1:])])[:60].rstrip(" ,")


def not_giysisi(k: dict) -> str:
    """The clothes in the note of a human character, as a name for an outfit: "Kırmızı mont". "" when there are none."""
    g = nottaki_giysiler(k.get("anlat") or "") if insan_mi(k) else {}
    return _ad(g) if g else ""


def _kime(agac: dict) -> str:
    return "Çocuk" if agac.get("yas_grubu") in ("Bebek", "Çocuk") else agac.get("cinsiyet") or "Erkek"


def nottan_kiyafet(k: dict) -> dict:
    """A body for kutuphane.kaydet("kiyafet", ...): the clothes of the note, the rest from the basic outfit."""
    g = nottaki_giysiler(k.get("anlat") or "")
    d = {"ust_parca": SADE["ust"], "alt_parca": SADE["alt"], "ayakkabi": SADE["ayakkabi"], **g}
    ust = d["ust_parca"][1]
    if ust.endswith("overalls"):            # nobody wears them on bare skin
        d["ust_parca"] = (d["ust_parca"][0], f"{ust} over a {SADE['ust'][1]}")
    if "alt_parca" not in g:
        if re.search(r"\b(dress|overalls|kaftan)$", ust):
            d["alt_parca"] = ("Yok", "none")
        elif "suit jacket" in ust:
            renk = ust.split(" suit jacket")[0] if " suit jacket" in ust else ""
            d["alt_parca"] = ("Takım elbisenin pantolonu", " ".join(["matching", renk, "suit trousers"]).replace("  ", " "))
        elif "uniform" in ust:
            d["alt_parca"] = ("Üniforma pantolonu", "matching uniform trousers")
    if "ayakkabi" not in g and "suit jacket" in ust:
        d["ayakkabi"] = ("Siyah deri ayakkabı", "black leather shoes")
    en = " ".join(e for _, e in g.values())
    tarz = "İş" if "suit jacket" in en else "Üniforma" if "uniform" in en else "Günlük"
    mevsim = "Kış" if re.search(r"padded|overcoat|\bcoat\b|parka|\bscarf|gloves|beanie", en) else "Dört mevsim"
    alanlar = {"ad": _ad(g), **{a: tr for a, (tr, _) in d.items()}}
    return {"anlat": _ad(g), "agac": {"kim": _kime(k.get("agac") or {}), "tarz": tarz, "mevsim": mevsim}, "alanlar": alanlar, "el": [],
            "ceviri": {a: {"tr": tr, "en": e} for a, (tr, e) in d.items()}}
