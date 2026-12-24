"""Ready-made Turkish and English words for the text fields that the local model fills (studio/kutuphane/sozcuk.txt).

The model writes poor Turkish ("Yıkılmış denim jeket"). For clothes, colours, walls and sounds it therefore only
picks the parts, and the phrase is put together here: navy blue + wool + sweater = "Lacivert yün kazak".
Pure functions, no server state.
"""

import re
from functools import lru_cache

from studio.sunucu import kutuphane_alan as alan

BASKA = "something else"
ANAHTAR = {"huy": "also", "kol_bacak": "place", "govde": "place", "renk": "colour", "kumas": "material", "deri": "material", "maden": "material", "hal": "condition", "ton": "tone"}


@lru_cache(maxsize=1)
def _oku() -> tuple[dict, dict, set]:
    """(lists, fields, fields read from the note): {"renk": [(tr, en)]}, {"ust": ([sign + list name], [(tr, en)])}, {"ust"}"""
    listeler, alanlar, nottan = {}, {}, set()
    for satir in (alan.KLASOR / "sozcuk.txt").read_text(encoding="utf-8").splitlines():
        satir = satir.strip()
        if not satir or satir[0] == ";":
            continue
        p = [x.strip() for x in satir.lstrip("=* ").split("|")]
        secenek = [(o["ad"], o.get("en") or ("none" if o["ad"] == "yok" else o["ad"])) for o in alan._secenekler(p[-1])]
        if satir[0] == "=":
            listeler[p[0]] = secenek
        else:
            for a in p[0].split(","):
                alanlar[a.strip()] = ([x.strip() for x in p[1].split(",") if x.strip()], secenek)
                if satir[0] == "*":
                    nottan.add(a.strip())
    return listeler, alanlar, nottan


def var_mi(a: dict) -> bool:
    return a["tur"] == "metin" and a["id"] in _oku()[1]


def nottan_mi(kimlik: str) -> bool:
    return kimlik in _oku()[2]


def listede_mi(kimlik: str, en: str) -> bool:
    """Whether the thing itself (the last word, "jeans" of "blue jeans") is among the items of the field."""
    son = en.split()[-1].rstrip("s")
    return any(son == w.rstrip("s") for _, o in _oku()[1][kimlik][1] for w in re.findall(r"[a-z'-]+", o.casefold()))


def liste(ad: str) -> list[str]:
    return [tr for tr, _ in _oku()[0][ad]]


def sema(kimlik: str) -> dict:
    """The item comes first, so that colour and material are chosen for it."""
    listeler, alanlar, _ = _oku()
    onler, son = alanlar[kimlik]
    ozellik = {"item": {"type": "string", "enum": [en for _, en in son] + [BASKA]}}
    ozellik.update({ANAHTAR[x[1:]]: {"type": "string", "enum": [en for _, en in listeler[x[1:]]] + ["none"]} for x in onler})
    return {"type": "object", "properties": ozellik, "required": list(ozellik)}


def ek_listeler(alanlar: list[dict]) -> str:
    adlar = dict.fromkeys(x[1:] for a in alanlar for x in _oku()[1][a["id"]][0])
    return "\n".join(f"{ANAHTAR[x]}: {' | '.join(en for _, en in _oku()[0][x])}" for x in adlar)


def birlestir(kimlik: str, yanit: dict | None) -> tuple[str, str] | None:
    """(Turkish, English) of the chosen parts; None when nothing on the list fits."""
    listeler, alanlar, _ = _oku()
    onler, son = alanlar[kimlik]
    yanit = yanit if isinstance(yanit, dict) else {}
    parca = next((x for x in son if x[1] == yanit.get("item")), None)
    if not parca:
        return None
    if parca[0] == "yok":
        return "Yok", "none"
    tr, en = parca
    for x in reversed(onler):
        o = next((o for o in listeler[x[1:]] if o[1] == yanit.get(ANAHTAR[x[1:]])), None)
        if not o or set(o[0].split()) & set(tr.split()) or set(o[1].split()) & set(en.split()) - {"the", "on"}:
            continue
        tr = f"{o[0]}{',' if x[0] == '+' else ''} {tr}"
        en = f"{en} {o[1]}" if x[0] == ">" else f"{o[1]}{',' if x[0] == '+' else ''} {en}"
    return alan.buyuk_bas(tr), en


def _kucuk(metin: str) -> str:
    return metin.replace("İ", "i").replace("I", "ı").lower()


# Turkish endings after a noun, so that "fil" is not found in "film" nor "masa" in "masal"
EK = r"(?:y?[ıiuüae]|[dt][ea]n?|n?[ıiuü]n|s[ıiuü]\w{0,3}|l[ae]r\w*|[ıiuü]nd?[ae]n?|nd?[ae]n?)?(?!\w)"


def _kok(sozcuk: str) -> str:
    """A pattern that also finds the softened form: yağmurluk, yağmurluğu."""
    son = {"k": "[kğ]", "t": "[td]", "ç": "[çc]", "p": "[pb]"}.get(sozcuk[-1], re.escape(sozcuk[-1]))
    return r"(?<!\w)" + re.escape(sozcuk[:-1]) + son


def gecer_mi(ad: str, metin: str) -> bool:
    """Whether the note names this thing, with a Turkish ending or without."""
    return len(ad) > 2 and bool(re.search(_kok(_kucuk(ad)) + EK, _kucuk(metin)))


def sondaki_sozluk(metin: str) -> str:
    """The English of the dictionary word that closes the note; "" when there is none."""
    son = " " + " ".join(re.findall(r"\w+", _kucuk(metin)))
    return next((en for tr, en in sorted(_oku()[0]["sozluk"], key=lambda x: -len(x[0])) if son.endswith(f" {_kucuk(tr)}")), "")


INSAN = ("nine", "nene", "babaanne", "anneanne", "büyükanne", "dede", "büyükbaba", "teyze", "hala", "amca", "dayı", "anne", "baba", "abla", "ağabey", "abi", "kadın", "adam", "erkek", "kız", "oğlan", "çocuk", "bebek",
         "genç", "delikanlı", "gelin", "damat", "polis", "asker", "doktor", "hemşire", "öğretmen", "öğrenci", "itfaiyeci", "balıkçı", "çiftçi", "köylü", "şoför", "aşçı", "garson", "müzisyen", "şarkıcı", "kral", "kraliçe")


def insan_mi(metin: str) -> bool:
    """Whether the note is about a person: "tatlı nine" became a Labrador. An animal named in the note leaves it to the model."""
    if any(gecer_mi(o["ad"], metin) for b in alan.tanimlar()["karakter"]["agac"] if b["id"] in ("hayvan", "irk", "sinif") for o in b["secenekler"]):
        return False
    return any(gecer_mi(x, metin) for x in INSAN)


def notun_sozlugu(koleksiyon: str, metin: str) -> dict:
    """{Turkish: English} of the words of the note that stand in our lists: "pirinç pusula" is a brass compass, not rice."""
    listeler, alanlar, _ = _oku()
    kimlikler = {a["id"] for b in alan.tanimlar()[koleksiyon]["bolumler"] for a in b["alanlar"]}
    cift = [*listeler["sozluk"], *(x for ad in ("maden", "kumas", "renk") for x in listeler[ad])]
    cift += [(o["ad"], o["en"]) for b in alan.tanimlar()[koleksiyon]["agac"] for o in b["secenekler"] if o.get("en")]
    cift += [x for k, (_, son) in alanlar.items() if k in kimlikler for x in son]
    uyan = {}
    for tr, en in cift:
        if len(tr) > 3 and tr != "yok" and gecer_mi(tr, metin):
            uyan.setdefault(_kucuk(tr), en)
    # "dikiş makinesi" makes "makine" superfluous
    return {tr: en for tr, en in list(uyan.items())[:14] if not any(tr != x and tr in x for x in uyan)}


# A colour before one of these belongs to it: "mavi gözlü montlu adam" wears no blue coat
BEDEN = r"\b(?:göz|saç|ten|cilt|sakal|bıyı|kaş|burun|yüz|dudak)\w*"
GIYSI = ("ust", "alt", "dis_giyim", "ayakkabi", "sapka", "canta", "atki", "eldiven", "kemer", "corap")


@lru_cache(maxsize=1)
def _engel() -> re.Pattern:
    adlar = {_kok(_kucuk(tr)) for a in GIYSI for tr, _ in _oku()[1][a][1] if len(tr) > 2 and tr != "yok"}
    return re.compile("|".join([BEDEN, *sorted(adlar)]))


def _sifat(secenekler: list, parca: str, bas: int, son: int) -> tuple | None:
    """The colour or material that belongs to the thing at parca[bas:son]: the nearest one before it, or one that closes the clause ("çizmeleri siyah")."""
    gecen = [(m, o) for o in secenekler for m in re.finditer(_kok(o[0]) + r"(?!\w)", parca)]
    once = [(m.end(), len(o[0]), o) for m, o in gecen if m.end() <= bas and not _engel().search(parca[m.end():bas])]
    sonra = [(m.end(), len(o[0]), o) for m, o in gecen if m.start() >= son and not parca[m.end():].strip() and not _engel().search(parca[son:m.start()])]
    return max(once or sonra, key=lambda x: x[:2])[2] if once or sonra else None


def nottan(kimlik: str, metin: str) -> dict:
    """What the user's own words already say about a field, as answer parts: {"item": "raincoat", "colour": "yellow"}."""
    return nottaki_parca(kimlik, metin)[0] if kimlik in _oku()[2] else {}


def nottaki_parca(kimlik: str, metin: str) -> tuple[dict, str]:
    """(answer parts, the Turkish word that was found)"""
    listeler, alanlar, _ = _oku()
    onler, son = alanlar[kimlik]
    for parca in re.split(r"[,.;\n]| ve ", _kucuk(metin)):
        uyan = [(x, m) for x in son if len(x[0]) > 2 and x[0] != "yok" and (m := re.search(_kok(_kucuk(x[0])) + rf"(?:l[ıiuü])?{EK}", parca))]
        if uyan:
            (tr, en), m = max(uyan, key=lambda u: len(u[0][0]))
            sonuc = {"item": en}
            for x in onler:
                if o := _sifat(listeler[x[1:]], parca, m.start(), m.end()):
                    sonuc[ANAHTAR[x[1:]]] = o[1]
            return sonuc, tr
    return {}, ""


def nottaki_secenek(a: dict, metin: str) -> str | None:
    """The option of a weather, hour or season field that the note names ("sisli bir iskele")."""
    if a["id"] not in ("hava", "saat", "mevsim"):
        return None
    return next((o["ad"] for o in a["secenekler"] if o["ad"] != "açık" and re.search(_kok(o["ad"]) + EK, _kucuk(metin))), None)


def ipucu_yolu(metin: str) -> dict:
    """The whole tree path of a place that the note names by an everyday word: "tribün" is an outdoor sports venue."""
    yer = next((y for sozcuk, y in _oku()[0]["yer_ipucu"] if re.search(_kok(sozcuk) + EK, _kucuk(metin))), None)
    for b in alan.tanimlar()["mekan"]["agac"] if yer else []:
        if b["id"] == "yer" and any(o["ad"] == yer for o in b["secenekler"]):
            tur = b["kosul"].removeprefix("tur=")
            ortam = next(x["kosul"].removeprefix("ortam=") for x in alan.tanimlar()["mekan"]["agac"] if x["id"] == "tur" and any(o["ad"] == tur for o in x["secenekler"]))
            if ortam == "İç mekân" and re.search(r"\b(önü|önünde|dışı|dıştan|dışarıdan|cephesi|vitrini)", _kucuk(metin)):      # the shop seen from the street
                return {}
            return {"ortam": ortam, "tur": tur, "yer": yer}
    return {}


def nottaki_tur(koleksiyon: str, agac: dict, basamak: dict, metin: str) -> str:
    """The option of a tree level that the note names, itself or through a deeper level: "fener" means a tool. "" when none does."""
    metin = _kucuk(metin)
    if not metin.strip() or basamak["id"] in ("yas_grubu", "cinsiyet"):
        return ""
    if koleksiyon == "mekan":
        yol = ipucu_yolu(metin)
        if yol and all(yol.get(k) == d for k, d in agac.items()):
            return yol[basamak["id"]]

    def gecen(b):
        uyan = [o["ad"] for o in b["secenekler"] if len(o["ad"]) > 2 and re.search(_kok(_kucuk(o["ad"])) + EK, metin)]
        return max(uyan, key=len) if uyan else ""

    if ad := gecen(basamak):
        return ad
    for o in basamak["secenekler"]:
        alt = alan.basamaklar(koleksiyon, {**agac, basamak["id"]: o["ad"]})
        if alt[-1]["id"] != basamak["id"] and alt[-1]["id"] in ("hayvan", "cesit", "yer") and gecen(alt[-1]):
            return o["ad"]
    return ""
