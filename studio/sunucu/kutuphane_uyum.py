"""Consistency rules of the filled fields: takes out what contradicts another field or what the note never asked for.

The model answers one field at a time and still picks a ponytail for short hair. Each rule here was seen on the real
card. Pure functions that change the values (s) and translations (ceviri) in place; kutuphane_doldur calls them.
"""

import re

from studio.sunucu import kutuphane_alan as alan
from studio.sunucu import kutuphane_sozcuk as sozcuk

# Styles that need long hair, and what a man wears unless the note says otherwise.
UZUN_SAC = {"açık", "at kuyruğu", "topuz", "örgü", "bob kesim", "kat kat"}
KISA_SAC = {"kazınmış", "çok kısa", "kısa"}


def uyumla(agac: dict, s: dict, not_en: str) -> None:
    """Changes chosen options that contradict each other, in place. The model picks each field on its own."""
    def yaz(**k):
        s.update({a: d for a, d in k.items() if a in s})
    if s.get("sac_uzunlugu") in KISA_SAC and s.get("sac_modeli") in UZUN_SAC:
        yaz(sac_modeli="yana taranmış")
    if s.get("sac_uzunlugu") == "kazınmış":
        yaz(sac_ayrimi="yok", kahkul="yok", sac_ikinci="yok")
        s.pop("sac_modeli", None)
        s.pop("sac_tipi", None)
    if agac.get("cinsiyet") == "Erkek" and not re.search(r"make-?up|lipstick|drag|nail", not_en, re.I):
        yaz(makyaj="yok", tirnak="kısa doğal", kahkul="yok", sac_ikinci="yok")
        if s.get("kas_stili") == "alınmış":
            yaz(kas_stili="doğal")
        if re.search(r"(başörtüsü|saç tokası|taç|saç bandı)$", s.get("bas_aksesuar", "")):
            yaz(bas_aksesuar="Yok")
    if not re.search(r"centur|\bera\b|period|ottoman|medieval|ancient|histor|future|\d0s\b|\b1[0-9]{3}\b", not_en, re.I) and agac.get("tarz") not in ("Tarihî", "Kostüm"):
        yaz(donem="Günümüz")
    if s.get("isik_kaynagi") in ("ay", "güneş"):
        yaz(isik_kaynagi="ay" if s.get("saat") == "gece" else "güneş")
    if s.get("makyaj") == "yok":
        yaz(ruj="yok")
    if s.get("sakal") == "yok" and s.get("biyik") == "yok":
        s.pop("sakal_rengi", None)
    # Seen on the real card: knee-length jeans were drawn as shorts, and a sweater had no sleeves
    if re.search(r"(pantolon|pantolonu|tayt|eşofman altı|tulumu)$", s.get("alt_parca", ""), re.I) and not re.search(r"short (trousers|pants)|shorts|knee|cropped (trousers|pants|jeans)|capri", not_en, re.I):
        yaz(alt_boy="uzun")
    if re.search(r"şort$", s.get("alt_parca", ""), re.I) and s.get("alt_boy") in ("uzun", "bilek üstü"):       # "ankle-length shorts"
        yaz(alt_boy="diz üstü")
    if re.search(r"(gömlek|kazak|hırka|sweatshirt|kaftan)$", s.get("ust_parca", ""), re.I) and s.get("kol") == "yok" and "sleeveless" not in not_en.lower():
        yaz(kol="uzun")
    if s.get("dis_parca") == "Yok":
        yaz(dis_boy="yok", dis_giyilis="yok")
    elif "dis_parca" in s:
        for a, d in (("dis_boy", "kalça"), ("dis_giyilis", "kapalı")):
            if s.get(a) == "yok":
                yaz(**{a: d})


def nota_gore(s: dict, yas: int, not_en: str) -> None:
    """The small model likes a belly, dark circles and worn clothes for everybody; they stay only when the note asks for them."""
    def yok(desen):
        return not re.search(desen, not_en, re.I)
    if yas <= 35 and yok(r"wrinkle|weathered") and "kirisiklik" in s:
        s["kirisiklik"] = "yok"
    if yas <= 45 and yok(r"belly|chubby|fat\b|plump|overweight|heavy") and s.get("yapi") not in ("dolgun", "iri") and "karin" in s:
        s["karin"] = "düz"
    if yok(r"\bscar") and "yara_izi" in s:          # a sweet grandmother got a scar through the eyebrow
        s["yara_izi"] = "yok"
    if yas >= 65 and yok(r"\bhair|blond|brunette|redhead|\bdyed\b") and s.get("sac_rengi") not in (None, "gri", "beyaz"):
        s["sac_rengi"] = "gri"                      # the 70-year-old got bright chestnut hair
    if yas >= 65 and s.get("kirisiklik") in ("yok", "ince göz kenarı"):
        s["kirisiklik"] = "belirgin"
    if not yok(r"smil|cheerful|sweet|happy|joyful|friendly|jolly") and yok(r"\bsad\b|serious|stern|angry"):
        for a, d in (("ifade", "gülümser"), ("gulumseme", "geniş")):
            if a in s:
                s[a] = d
    if yok(r"tired|sleepless|exhausted|sick|ill\b|dark circles|sad") and "goz_alti" in s:
        s["goz_alti"] = "temiz"
    if yok(r"worn|old clothes|poor|ragged|shabby|dirty|homeless") and "giysi_durumu" in s:
        s["giysi_durumu"] = "yeni"
    if yok(r"farmer|villager|worker|fisher|smith|mason|labou?r|calloused|craft") and s.get("eller") == "nasırlı":
        s["eller"] = "orta"


OMUZ_CM = {"Köpek": (18, 90), "Kedi": (20, 32), "At": (100, 190), "Eşek": (80, 150), "İnek": (110, 160)}


def hayvani_uyumla(agac: dict, s: dict, ceviri: dict, not_en: str) -> None:
    """A white poodle got red paws that looked like blood, and was 10 cm tall."""
    renk = re.search(r"\b(red|blue|green|pink|purple|turquoise|orange)\b", (ceviri.get("ikinci_renk") or {}).get("en", ""))
    if agac.get("sinif") == "Memeli" and "ikinci_renk" in s and renk and renk[1] not in not_en.lower():
        s["ikinci_renk"], ceviri["ikinci_renk"] = "Yok", {"tr": "Yok", "en": "none"}
    if agac.get("hayvan") in OMUZ_CM and s.get("ortu") == "deri" and not re.search(r"hairless|sphynx", not_en, re.I):
        s["ortu"] = "kürk"
    ana, ikinci = s.get("ana_renk", ""), s.get("ikinci_renk", "Yok").lower()
    if "desen" in s and (ikinci == "yok" or ikinci.startswith(f"{ana} ")) and agac.get("hayvan") in OMUZ_CM and not re.search(r"strip|spot|tabby|patch|zebra", not_en, re.I):
        s["desen"] = "yok"              # a black horse got black stripes
    if agac.get("hayvan") in OMUZ_CM and agac.get("yas_grubu") != "Yavru" and isinstance(s.get("yukseklik_cm"), int):
        alt, ust = OMUZ_CM[agac["hayvan"]]
        s["yukseklik_cm"] = min(ust, max(alt, s["yukseklik_cm"]))


def nesneyi_uyumla(agac: dict, s: dict, ceviri: dict, anlat: str, not_en: str) -> None:
    """The note itself goes into the description: "children's" of a blue children's bicycle was in no field."""
    if not_en and "model" in s and len(anlat) <= 80:
        tr = alan.buyuk_bas(alan.tek_satir(anlat).rstrip("."))
        s["model"], ceviri["model"] = tr, {"tr": tr, "en": alan.tek_satir(not_en, 120).rstrip(".")}
    if re.search(r"\bchild|\bkids?\b|toy|small|little|mini", not_en, re.I) and s.get("boyut") == "insan boyu":
        s.pop("boyut")
    if s.get("calisma") == "hareketli" and not re.search(r"mov|driv|rid|fly|spin|turn|run", not_en, re.I) or s.get("calisma") in ("açık", "kapalı") and agac.get("tur") != "Elektronik" and not re.search(r"lamp|lantern|light|candle|\bcar\b|motor|machine|engine", not_en, re.I):
        s["calisma"] = "yok"                # a teapot is not "switched off"
    if s.get("durum") == "yeni" and s.get("iz") not in (None, "Yok") and not re.search(r"mark|scratch|dent|sticker|engrav|carved|notch", not_en, re.I):
        s["iz"], ceviri["iz"] = "Yok", {"tr": "Yok", "en": "none"}


def _renk(en: str) -> str:
    """The colour of our list that a garment text starts with: "dark grey" in "dark grey silk trousers"."""
    return max((r for _, r in sozcuk._oku()[0]["renk"] if re.search(rf"\b{r}\b", en)), key=len, default="")


def _renkleri_uyumla(s: dict, ceviri: dict) -> None:
    """The main colour is that of the outermost piece and the second one that of the trousers: black pieces were "mainly red"."""
    def renk(a):
        return _renk((ceviri.get(a) or {}).get("en", "")) if s.get(a) not in (None, "Yok") else ""

    def secenek(kimlik, en):
        o = next(a for a in alan.alanlar("kiyafet", {}) if a["id"] == kimlik)["secenekler"]
        en = {"cream": "beige"}.get(en, en)
        return next((x["ad"] for ad in (en, en.split(" ")[-1]) for x in o if ad and x.get("en") == ad), None)
    ana = renk("dis_parca") or renk("ust_parca")
    if ana and "ana_renk" in s:
        s["ana_renk"] = secenek("ana_renk", ana) or s["ana_renk"]
        if "ikinci_renk" in s:
            ikinci = secenek("ikinci_renk", (renk("ust_parca") if renk("dis_parca") else "") or renk("alt_parca"))
            s["ikinci_renk"] = ikinci if ikinci and ikinci != s["ana_renk"] else "yok"


KISA_UST = re.compile(r"short crop top with its hem at the ribs, a clear gap between the hem and the waistband")


def kiyafeti_uyumla(s: dict, ceviri: dict, not_en: str, kim: str = "") -> None:
    """A dress has no trousers (a red evening dress was drawn as a blouse and trousers), and a scarf or bag must be asked for."""
    def yaz(a, tr, en):
        if a in s:
            s[a], ceviri[a] = tr, {"tr": tr, "en": en}
    ust = (ceviri.get("ust_parca") or {}).get("en", "")
    if KISA_UST.search(ust) and (kim == "Çocuk" or re.search(r"\bchild|\bkids?\b|\bgirl|\bboy|teen|baby", not_en, re.I)):       # a minor's clothes stay modest
        ust = KISA_UST.sub("T-shirt", ust)
        yaz("ust_parca", re.sub(r"(?i)\bcrop\b", "tişört", s.get("ust_parca", "")), ust)
    if KISA_UST.search(ust):                    # a loose cut and a high waist close the gap: the crop top was drawn as a plain sleeveless top
        for a, d in (("ust_kesim", "dar"), ("bel", "normal")):
            if a in s and not re.search(r"loose|oversize|high.waist", not_en, re.I):
                s[a] = d
    if "suit jacket" in ust:                                    # one jacket is enough, and the trousers match it
        yaz("dis_parca", "Yok", "none")
        uyumla({}, s, not_en)
        renk = ust.split(" suit jacket")[0]
        yaz("alt_parca", s["ust_parca"].replace("takım elbise", "kumaş pantolon").replace("Takım elbise", "Kumaş pantolon"), f"matching {renk} suit trousers" if renk != ust else "matching suit trousers")
        for a, d in (("yaka", "gömlek"), ("kol", "uzun"), ("alt_boy", "uzun")):
            if a in s:
                s[a] = d
    if re.search(r"\b(dress|gown)$", ust):
        yaz("alt_parca", "Yok", "none")
        for a in ("alt_kesim", "bel"):
            s.pop(a, None)
        if re.search(r"\blong\b|evening|gown|wedding", not_en, re.I) and "short" not in not_en.lower():
            s.pop("alt_boy", None)
            yaz("ust_parca", f"Yere kadar uzanan {s['ust_parca'][:1].replace('I', 'ı').replace('İ', 'i').lower()}{s['ust_parca'][1:]}", f"floor-length {ust}, one piece")
        if re.search(r"evening|gown|gala|wedding|formal|elegant", not_en, re.I):
            for a, d in (("topuk", "yüksek"), ("ust_kesim", "dar"), ("kol", "yok")):
                if a in s and not (a == "kol" and "sleeve" in not_en.lower()):
                    s[a] = d
    if re.search(r"sport|gym|yoga|fitness|running|swim|beach", not_en, re.I) and not re.search(r"coat|jacket|rain|winter", not_en, re.I):
        yaz("dis_parca", "Yok", "none")         # sportswear came with a raincoat
        uyumla({}, s, not_en)
        # ... and with silk trousers
        for a, uyan, yeni in (("ust_parca", r"T-shirt|tank top|hoodie|sweatshirt|\btop$|dress$|\bvest$", "T-shirt"), ("alt_parca", r"leggings|sweatpants|shorts|skirt$", "leggings" if re.search(r"\bwom[ae]n|girl|female|lad(y|ies)", not_en, re.I) else "sweatpants"), ("ayakkabi", r"sneakers$", "sneakers")):
            en = (ceviri.get(a) or {}).get("en", "")
            if a in s and not re.search(uyan, en):
                yaz(a, *sozcuk.birlestir(a, {"item": yeni, "colour": _renk(en)}))
        for a in ("ust_parca", "alt_parca"):
            en = (ceviri.get(a) or {}).get("en", "")
            madde = next(((tr, m) for tr, m in sozcuk._oku()[0]["kumas"] if m in ("silk", "satin", "wool", "knitted", "leather", "corduroy", "denim") and f"{m} " in en), None)
            if a in s and madde and madde[1] not in not_en.lower():
                yaz(a, alan.buyuk_bas(re.sub(rf"(?i)\b{madde[0]} ", "", s[a])), en.replace(f"{madde[1]} ", ""))
        if "kumas" in s:
            s["kumas"] = "sentetik"
        if "doku" in s:
            s["doku"] = "düz"
    if "dis_parca" in s and not re.search(r"coat|jacket|parka|blazer|cape|cloak|vest|cardigan|rain|winter|snow|cold|autumn|fisher|firefighter|soldier|military|cowboy|traditional|costume", not_en, re.I):
        yaz("dis_parca", "Yok", "none")             # a nurse's uniform came with a pink padded jacket
        uyumla({}, s, not_en)
    if re.search(r"winter|snow|cold", not_en, re.I) and s.get("kol") in ("yok", "kısa", "dirsek") and "sleeve" not in not_en.lower():
        s["kol"] = "uzun"
    if re.search(r"tank top$", (ceviri.get("ust_parca") or {}).get("en", "")) and "kol" in s:
        s["kol"] = "yok"
    for a, desen in (("sapka", r"\bhats?\b|\bcap\b|beret|beanie|helmet|headscarf|crown|fez|headband|uniform|firefighter|winter|snow|cold|costume|traditional|fisher|farmer|cowboy|chef"),
                     ("taki", r"jewel|necklace|ring\b|bracelet|earring|watch|brooch|beads|evening|wedding|gala|traditional|costume"), ("eldiven", r"glove|winter|snow|cold|firefighter|worker|costume")):
        if not re.search(desen, not_en, re.I):
            yaz(a, "Yok", "none")           # a tracksuit came with a red headscarf
    if s.get("desen") != "yok" and "desen" in s and not re.search(r"strip|check|plaid|dot|flor|flower|pattern|print|embroider|traditional|costume", f"{not_en} {ust}", re.I):
        s["desen"] = "yok"
    _renkleri_uyumla(s, ceviri)
    if not re.search(r"scarf|\btie\b|shawl|suit|tuxedo|uniform|winter|snow|cold", not_en, re.I):
        yaz("atki", "Yok", "none")
    if not re.search(r"\bbag|purse|clutch|suitcase|briefcase|backpack|basket|carr(y|ies)", not_en, re.I):
        yaz("canta", "Yok", "none")
