"""Finds the type of a place or an object from the note, and adds a new type when the lists have none.

Walking the tree from the top went wrong on the real card: "from the stands to the pitch" became an interior, then a
historical building. So the thing is named first, then looked up among all types at once; only when none is the same
kind of thing does it become a new type under the group that fits. New types are not stored anywhere else: they are
read back from the saved records, so they appear in the lists and are recognised in later notes.

The second half (mekani_uyumla) takes out of a finished place what does not belong there.
No server state: the caller passes the text model and the records.
"""

import re

from studio.sunucu import kutuphane_alan as alan
from studio.sunucu import kutuphane_sozcuk as sozcuk

NE = {"mekan": "film location", "nesne": "film prop"}
YENI = "none of these"
ORNEK = {"mekan": "Balo salonu, Lunapark, Uzay istasyonu, Tren garı, Buz pisti", "nesne": "Pusula, Dikiş makinesi, Kar küresi, Daktilo, Madalya"}


def dallar(koleksiyon: str, agac: dict | None = None) -> list[tuple[dict, str]]:
    """Every complete path of the lists that agrees with agac, with its English name: ({"ortam": .., "tur": .., "yer": ..}, "kitchen")"""
    agac, sonuc = agac or {}, []

    def yuru(yol):
        b = alan.basamaklar(koleksiyon, yol)[-1]
        if yol.get(b["id"]):
            sonuc.append((yol, alan.agac_en(koleksiyon, yol)[b["id"]]))
            return
        for o in b["secenekler"]:
            if agac.get(b["id"]) in (None, o["ad"]):
                yuru({**yol, b["id"]: o["ad"]})
    yuru({})
    return sonuc


def eklenenler(koleksiyon: str, kayitlar: list[dict]) -> list[dict]:
    """Types that are in the saved records but not in the lists: [{"agac", "basamak", "ad", "en"}], newest first."""
    sonuc, gorulen = [], set()
    for k in reversed(kayitlar):
        agac, yol = alan.agaci_temizle(koleksiyon, k.get("agac")), {}
        for b in alan.basamaklar(koleksiyon, agac):
            ad = agac.get(b["id"])
            if not ad:
                break
            yol[b["id"]] = ad
            if all(o["ad"] != ad for o in b["secenekler"]) and tuple(yol.items()) not in gorulen:
                gorulen.add(tuple(yol.items()))
                sonuc.append({"agac": dict(yol), "basamak": b["id"], "ad": ad, "en": alan.agac_en(koleksiyon, agac, k.get("ceviri")).get(b["id"], ad)})
    return sonuc


def _uyar(yol: dict, agac: dict) -> bool:
    return all(yol.get(a) == d for a, d in agac.items())


def nottaki_eklenen(eklenen: list[dict], agac: dict, anlat: str) -> dict | None:
    """The added type whose name is in the note; the longest name wins."""
    uyan = [e for e in eklenen if _uyar(e["agac"], agac) and sozcuk.gecer_mi(e["ad"], anlat)]
    return max(uyan, key=lambda e: len(e["ad"])) if uyan else None


def bul(model, koleksiyon: str, not_en: str, agac: dict, ceviri: dict, anlat: str, eklenen: list[dict]) -> dict:
    """The whole tree path for the note. New English names go into ceviri. What is already in agac stays."""
    def ekle(e):
        ceviri[f"agac.{e['basamak']}"] = {"tr": e["ad"], "en": e["en"]}
        return dict(e["agac"])

    if e := nottaki_eklenen(eklenen, agac, anlat):
        return ekle(e)
    if koleksiyon == "mekan" and (yol := sozcuk.ipucu_yolu(anlat)) and _uyar(yol, agac):
        return yol
    if yol := sondaki_ad(koleksiyon, agac, anlat):
        return yol
    if koleksiyon == "nesne" and (en := sozcuk.sondaki_sozluk(anlat)):       # a word of our dictionary is a kind of its own: a cezve became a teapot
        return _yeni(model, koleksiyon, not_en, agac, ceviri, anlat, en)
    ad = model.sor(f"Name the kind of {NE[koleksiyon]} that the note describes, as a dictionary headword of 1 to 3 English words. Name the {'place' if koleksiyon == 'mekan' else 'object'} itself, "
                   "not the people, the view, the weather, and without age, colour, material or owner. Answer as JSON.", f"Note: {not_en}\nOriginal in Turkish: {anlat}", {"kind": {"type": "string", "maxLength": 40}}, 40, 0.0)
    ad = temiz_ad(ad.get("kind"))
    secenek = {}
    for e in eklenen:
        if _uyar(e["agac"], agac):
            secenek.setdefault(e["en"], lambda e=e: ekle(e))
    for yol, en in dallar(koleksiyon, agac):
        secenek.setdefault(en, lambda yol=yol: dict(yol))
    y = model.sor(f"Is the {NE[koleksiyon]} on the list? Choose the item only when it is the same kind of thing as the {NE[koleksiyon]}; a related or similar thing is not enough. Otherwise choose "
                  f"\"{YENI}\". Answer as JSON.\n\nList: {' | '.join(secenek)}", f"Note: {not_en}\nKind: {ad}", {"choice": {"type": "string", "enum": [*secenek, YENI]}}, 40, 0.0)
    secilen = y.get("choice")
    if secilen in secenek and secilen.casefold() != ad.casefold():      # "submarine" was taken for a subway station
        y = model.sor("Answer yes or no, as JSON.", f"Note: {not_en}\nQuestion: could a {ad} correctly be called \"{secilen}\"?", {"answer": {"type": "string", "enum": ["yes", "no"]}}, 20, 0.0)
        secilen = secilen if y.get("answer") == "yes" else None
    if secilen in secenek:
        return secenek[secilen]()
    return _yeni(model, koleksiyon, not_en, agac, ceviri, anlat, ad)


def sondaki_ad(koleksiyon: str, agac: dict, anlat: str) -> dict:
    """The type whose name closes the note as it stands: in Turkish "modern mutfak" is a mutfak. "kum saati" is no saat."""
    kucuk = lambda s: " ".join(re.findall(r"\w+", s.replace("İ", "i").replace("I", "ı").lower()))
    son, uyan = f" {kucuk(anlat)}", {}
    for yol, _ in dallar(koleksiyon, agac):
        ad = list(yol.values())[-1]
        if len(ad) > 2 and son.endswith(f" {kucuk(ad)}"):
            uyan.setdefault(kucuk(ad), []).append(yol)
    en_uzun = max(uyan, key=len) if uyan else ""
    return dict(uyan[en_uzun][0]) if en_uzun and len(uyan[en_uzun]) == 1 else {}


def temiz_ad(ad) -> str:
    """The headword alone: the model wrote "clock prop" with a stray quote mark, and "mountain village location"."""
    ad = " ".join(re.sub(r"[^\w\s'-]|\d{3,}", " ", alan.tek_satir(ad, 40)).split())        # "village cafe location1234567890123"
    return re.sub(r"^(a|an|the) | (film )?(prop|location|type)s?$", "", ad, flags=re.I) or "place"


def nottaki_yazim(ad: str, anlat: str) -> str:
    """The name with the Turkish letters of the note: "Denizalti icı" from "denizaltının içi" is "Denizaltı"."""
    duz = str.maketrans("çğıöşüâî", "cgiosuai")
    kelimeler, sonuc = [k.replace("İ", "i").replace("I", "ı").lower() for k in re.findall(r"\w+", anlat)], []
    for w in ad.replace("İ", "i").replace("I", "ı").lower().split():
        sonuc.append(next((k[:len(w)] for k in kelimeler if len(w) > 2 and k.translate(duz).startswith(w.translate(duz))
                               and sum(h in "çğıöşü" for h in k[:len(w)]) >= sum(h in "çğıöşü" for h in w)), w))
    return " ".join(sonuc[:-1] if len(sonuc) > 1 and sonuc[-1] == "içi" else sonuc)


def _yeni(model, koleksiyon: str, not_en: str, agac: dict, ceviri: dict, anlat: str, en: str) -> dict:
    """A new type under the group that fits: the last level of the path is typed text."""
    agac = dict(agac)
    while True:
        b = alan.basamaklar(koleksiyon, agac)[-1]
        if agac.get(b["id"]):
            return agac
        alt = b["elle"] and all(alan.basamaklar(koleksiyon, {**agac, b["id"]: o["ad"]})[-1]["id"] == b["id"] for o in b["secenekler"])
        if not alt:
            gruplar = {o["en"]: o["ad"] for o in b["secenekler"]}
            y = model.sor(f"Which group does this {NE[koleksiyon]} belong to?{' Choose other when it fits none of them.' if b['elle'] else ''} Answer as JSON.\nGroups: {' | '.join(gruplar)}",
                          f"Kind: {en}\nNote: {not_en}", {"choice": {"type": "string", "enum": [*gruplar, *(["other"] if b["elle"] else [])]}}, 40, 0.0)
            if y.get("choice") in gruplar:
                agac[b["id"]] = gruplar[y["choice"]]
                continue
        y = model.sor(f"Write the usual Turkish name of this kind of {NE[koleksiyon]}, in 1 to 3 words, as in a Turkish dictionary. Use the words of the Turkish note when they name it, without its age, colour, material or owner. Answer as JSON."
                      f"\nExamples of the style: {ORNEK[koleksiyon]}", f"English: {en}\nTurkish note: {anlat}", {"tr": {"type": "string", "maxLength": 40}}, 40, 0.0)
        tr = alan.buyuk_bas(nottaki_yazim(alan.tek_satir(y.get("tr"), 40).rstrip("."), anlat)) or alan.buyuk_bas(en)
        # A name that is an option of another branch belongs there
        for yol, _ in dallar(koleksiyon):
            if yol.get(b["id"]) == tr:
                return dict(yol)
        agac[b["id"]] = tr
        ceviri[f"agac.{b['id']}"] = {"tr": tr, "en": en}


# What a stadium is made of. The model added a sea, misty mountains and rustling leaves to it (seen on the real card).
STADYUM = {"zemin": ("Yeşil çim saha", "green grass pitch"), "mobilya": ("Seyirciyle dolu tribünler", "stands packed with thousands of spectators, every seat taken"), "bitki": ("Yok", "none"),
           "uzak": ("Coşkulu kalabalık", "a dense crowd of fans in colourful clothes"), "ortam_sesi": ("Tribün tezahüratı", "a cheering stadium crowd")}
STADYUM_BOS = {**STADYUM, "mobilya": ("Tribün koltukları", "rows of empty stadium seats"), "uzak": ("Boş tribünler", "empty stadium stands"), "ortam_sesi": ("Rüzgâr", "wind")}


def mekani_uyumla(agac: dict, s: dict, ceviri: dict, not_en: str) -> None:
    """Takes out of a place what neither the note nor the kind of place says, in place."""
    konum = (ceviri.get("konum") or {}).get("en", "")
    if "konum" in s and (not konum[:1].isupper() or konum.casefold() in ("city", "town", "village", "country", "outdoor", "indoor", "unknown")):
        s["konum"], ceviri["konum"] = "Yok", {"tr": "Yok", "en": "none"}        # "open-air" and "city" are no place names
    if s.get("su") in ("deniz", "göl", "dere", "havuz") and agac.get("tur") != "Kıyı" and not re.search(r"sea|coast|beach|shore|harbou?r|pier|lake|river|stream|water|pool|swim|boat|ship|island|bosphorus", not_en, re.I):
        s["su"] = "yok"
    def yaz(a, tr, en):
        s[a], ceviri[a] = tr, {"tr": tr, "en": en}
    ic = agac.get("ortam") == "İç mekân"
    nesne = (ceviri.get("one_cikan") or {}).get("en", "").split()
    if not_en and nesne and nesne[-1].casefold().rstrip("s") not in not_en.casefold():     # only what the note names: no mirror in a stadium, no window on a hill
        yaz("one_cikan", "Yok", "none")
    if ic and re.search(r"ağaçları?$|^palmiyeler$|bahçeleri$", s.get("bitki", "").lower()):
        yaz("bitki", "Yok", "none")
    zemin = (ceviri.get("zemin") or {}).get("en", "")
    if (ic or s.get("hava") not in ("yağmurlu", "fırtınalı")) and zemin.startswith("wet ") and not re.search(r"wet|flood|water|bath|pool|leak|rain", not_en, re.I):       # puddles in a bookshop
        yaz("zemin", alan.buyuk_bas(re.sub(r"^ıslak ", "", s["zemin"][:1].replace("I", "ı").lower() + s["zemin"][1:])), zemin[4:])
    if ic and s.get("acikliklar") == "Yok" and "uzak" in s:             # a view needs a window
        yaz("uzak", "Yok", "none")
    if s.get("ortam_sesi") == "Yağmur" and s.get("hava") not in ("yağmurlu", "fırtınalı"):
        yaz("ortam_sesi", *(("Havalandırma uğultusu", "a ventilation hum") if ic else ("Rüzgâr", "wind")))
    if agac.get("tur") == "Şehir" and s.get("mimari") in ("endüstriyel", "yok") and agac.get("yer") != "Park" and not re.search(r"industr|factory|warehouse", not_en, re.I):
        s["mimari"] = "modern"      # "city street" became a road along a warehouse wall
    if agac.get("tur") == "Doğa" and not re.search(r"house|cabin|hut|village|building|cottage|barn|tent|camp|bench|pier|ruin|farm|cafe|boat|fish", not_en, re.I):     # huts and nets by a forest lake
        if "mimari" in s:
            s["mimari"] = "yok"
        if "mobilya" in s:
            yaz("mobilya", "Yok", "none")
        s.pop("duzen", None)                # "lived-in" and "red accents" drew red rubbish between the trees
        if "ikinci_renk" in s:
            s["ikinci_renk"] = "yok"
    if agac.get("yer") == "Pazar yeri":                                 # the stalls were bare huts below green hills
        for a, tr, en in (("mobilya", "Meyve sebze dolu tezgâhlar", "market stalls piled high with fresh fruit, vegetables and spices"), ("uzak", "Şehir binaları", "city buildings")):
            if a in s and not (a == "uzak" and re.search(r"village|mountain|sea|hill", not_en, re.I)):
                yaz(a, tr, en)
        if s.get("mimari") == "derme çatma":
            s["mimari"] = "sade"
    if agac.get("tur") == "Şehir" and agac.get("yer") != "Park" and "bitki" in s and not re.search(r"\btrees?\b|plant|flower|green|garden|weed", not_en, re.I):
        yaz("bitki", "Yok", "none")
    if s.get("hava") == "karlı" and "mevsim" in s:
        s["mevsim"] = "kış"
    if s.get("su") == "su birikintisi" and s.get("hava") not in ("yağmurlu", "fırtınalı") and not re.search(r"puddle|wet|rain", not_en, re.I):
        s["su"] = "yok"
    if agac.get("yer") in ("Stadyum", "Stadyum tribünü", "Olimpik stadyum"):
        bos = bool(re.search(r"empty|deserted|abandoned", not_en, re.I))
        for a, (tr, en) in (STADYUM_BOS if bos else STADYUM).items():
            if a in s:
                s[a], ceviri[a] = tr, {"tr": tr, "en": en}
        if "one_cikan" in s and re.search(r"player|match|game", not_en, re.I):
            tr, en = "Maç yapan futbolcular", "two teams of football players playing a match on the pitch"
            s["one_cikan"], ceviri["one_cikan"] = tr, {"tr": tr, "en": en}
        if "kalabalik" in s:
            s["kalabalik"] = "boş" if bos else "kalabalık"
