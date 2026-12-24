"""Fills a sheet by asking the text model one question per field, in the order of the page.

Every question shows the note, the type and the answers so far, so that a firefighter gets a helmet and no silk scarf,
and the colours of the trousers follow the jacket. The text before the question only grows, so llama-server reuses it
and one question takes well under a second. No server state.
"""

import re

from studio.sunucu import kutuphane_alan as alan
from studio.sunucu import kutuphane_sozcuk as sozcuk

SISTEM = ("You fill in the sheet of one {ne} for a film, one question at a time. The {ne} is: {tur}. Each answer must be true for a typical {tur}, must follow the note, and must fit the answers "
          "already on the sheet. Do not add things that a {tur} does not have: then the answer is none. "
          "Colours and materials differ from thing to thing, as in real life. Answer as JSON.")


def _soru(a: dict) -> tuple[str, dict]:
    """(question, JSON schema of the answer)"""
    if a["tur"] == "sayi":
        return f"{a['ad']}, a number ({'years' if a['birim'] == 'yaş' else a['birim']})?", {"type": "integer", "minimum": a["en_az"], "maximum": a["en_cok"]}
    if a["tur"] in ("secim", "renk"):
        en = [o.get("en") or "none" for o in a["secenekler"]]
        return f"{a['ad']} ({a['id']})? Choose one: {' | '.join(en)}", {"type": "string", "enum": en}
    if sozcuk.var_mi(a):
        return (f"{a['anlam']}? Choose the item, then its details; {sozcuk.BASKA} when the right one is not listed.\nItems: {' | '.join(sozcuk.sema(a['id'])['properties']['item']['enum'])}\n"
                + sozcuk.ek_listeler([a])), sozcuk.sema(a["id"])
    return f"{a['anlam']}? Write 1 to 6 common words, or none.", {"type": "string", "maxLength": 60}


IC_GIYIM = re.compile(r"\b(bras?|brassiere|panties|underwear|underpants|lingerie|thong|knickers|naked|nude|topless)\b")       # everybody stays dressed: "büstiyer" came back as "red bra"


def nottaki_yeniler(model, ne: str, alanlar: list[dict], anlat: str, not_en: str) -> dict:
    """{field id: (Turkish or "", English)} of the things the note names that our lists do not have.

    Seen on the real card: a crop top was not on the list, and instead of "something else" the model picked the nearest item, a tank top.
    One question for all fields together; an answer counts only when its words really stand in the note.
    """
    sorulan = [a for a in alanlar if sozcuk.nottan_mi(a["id"]) and not sozcuk.nottan(a["id"], anlat)]
    if not not_en or not sorulan:
        return {}
    parca = {"type": "object", "properties": {"en": {"type": "string", "maxLength": 50}, "tr": {"type": "string", "maxLength": 50}}, "required": ["en", "tr"]}
    y = model.sor(f"The note describes one {ne}. For each field, copy the words of the note that name exactly that thing: en from the English note, tr from the Turkish note. "
                  "Copy only, do not invent. When the note does not name it, write none. Answer as JSON.\n\nFields:\n" + "\n".join(f"{a['id']}: {a['anlam']}" for a in sorulan),
                  f"English note: {not_en}\nTurkish note: {anlat}", {a["id"]: parca for a in sorulan}, 45 * len(sorulan) + 40, 0.0)
    sonuc, gorulen = {}, set()
    for a in sorulan:
        p = y.get(a["id"]) if isinstance(y.get(a["id"]), dict) else {}
        en, tr = (alan.tek_satir(p.get(d), 50).strip(" .,").casefold() for d in ("en", "tr"))
        if not en or IC_GIYIM.search(en) or en in alan.SONUC_YOK or en in gorulen or f" {en} " not in f" {re.sub(r'[^a-z0-9-]+', ' ', not_en.casefold())} " or sozcuk.listede_mi(a["id"], en):
            continue
        gorulen.add(en)
        sonuc[a["id"]] = (tr if tr and tr in anlat.replace("İ", "i").replace("I", "ı").lower() else "", en)
    return sonuc


def doldur(model, ne: str, tur: str, bilgi: str, alanlar: list[dict], anlat: str, hazir: dict, adim=None, not_en: str = "") -> tuple[dict, dict, dict]:
    """(values, translations, {field id: English text still to be put into Turkish}). hazir: {id: value} the note already gives."""
    degerler, ceviri, yazilan, satirlar = {}, {}, {}, []
    yeniler = nottaki_yeniler(model, ne, [a for a in alanlar if a["id"] not in hazir], anlat, not_en)
    for i, a in enumerate(alanlar):
        if adim:
            adim(i, len(alanlar))
        kimlik = a["id"]
        if kimlik in hazir:
            degerler[kimlik] = hazir[kimlik]
            en = next((o.get("en", "") for o in a.get("secenekler", []) if o["ad"] == hazir[kimlik]), str(hazir[kimlik]))
        elif kimlik in yeniler:
            tr, en = yeniler[kimlik]
            if tr:
                degerler[kimlik] = alan.buyuk_bas(tr)
                ceviri[kimlik] = {"tr": degerler[kimlik], "en": en}
            else:
                yazilan[kimlik] = en
        else:
            soru, sema = _soru(a)
            y = model.sor(SISTEM.format(ne=ne, tur=tur), f"{bilgi}\n\nSheet so far:\n" + "\n".join(satirlar) + f"\n\nQuestion: {soru}", {"answer": sema}, 90, 0.2).get("answer")
            if a["tur"] == "sayi":
                degerler[kimlik] = en = alan.degeri_temizle(a, y)
            elif a["tur"] in ("secim", "renk"):
                degerler[kimlik], en = next((o["ad"], o.get("en") or "none") for o in a["secenekler"] if (o.get("en") or "none") == y)
            else:
                c = sozcuk.birlestir(kimlik, {**(y or {}), **sozcuk.nottan(kimlik, anlat)}) if sozcuk.var_mi(a) else None
                if c:
                    degerler[kimlik], en = c
                    ceviri[kimlik] = {"tr": c[0], "en": c[1]}
                else:
                    if sozcuk.var_mi(a):        # not on the list: in its own words
                        y = model.sor(SISTEM.format(ne=ne, tur=tur), f"{bilgi}\n\nSheet so far:\n" + "\n".join(satirlar) + f"\n\nQuestion: {a['anlam']}? Write 1 to 5 common words, or none.",
                                      {"answer": {"type": "string", "maxLength": 50}}, 40, 0.2).get("answer")
                    en = alan.tek_satir(y).rstrip(".")
                    yazilan[kimlik] = en = "none" if not en or en.casefold() in alan.SONUC_YOK else en
        satirlar.append(f"- {a.get('anlam') or a['ad']}: {en}")
    return degerler, ceviri, yazilan
