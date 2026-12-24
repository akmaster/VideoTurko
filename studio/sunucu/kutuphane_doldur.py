"""Fills the fields of a library record from a short Turkish note with the local text model.

Asking for eighty fields at once gives a person whose parts do not belong together. So the model works in the
order a person would: translate the note, choose the type, write a short English portrait, then answer one question
per field while seeing the earlier answers (kutuphane_tek). Most texts are put together from word lists
(kutuphane_sozcuk), the rest is written in English and then translated. Every answer is bound by a JSON schema. Fields the user locked are told to the model as facts and never change.

llama-server is started for one job on a free local port and ended with it: loading the model once is most of the
time, and the graphics card must be free for the next job. llama-cli cannot answer with a schema (it stops with
a grammar error).
"""

import json
import random
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

from studio import llm_bridge
from studio.sunucu import kutuphane_alan as alan
from studio.sunucu import kutuphane_giyim as giyim
from studio.sunucu import kutuphane_sozcuk as sozcuk
from studio.sunucu import kutuphane_tek as tek
from studio.sunucu import kutuphane_tur as turler
from studio.sunucu.kutuphane_is import Is, IsHatasi
from studio.sunucu.kutuphane_uyum import hayvani_uyumla, kiyafeti_uyumla, nesneyi_uyumla, nota_gore, uyumla

srv = None  # bound by studio/server.py at import time

ACILIS_SINIRI_SN = 180
YANIT_SINIRI_SN = 180
BAGLAM = 6144

# Turkish words that the model translates into something else (seen on the real card).
SOZLUK = {"nine": "grandmother", "nene": "grandmother", 
    r"karadenizli": "from the Black Sea coast of Turkey (a region, not a skin colour)", r"egeli": "from the Aegean coast of Turkey",
    r"akdenizli": "from the Mediterranean coast of Turkey", r"doğulu": "from eastern Turkey", r"trakyalı": "from Thrace in Turkey",
    r"anadolulu": "from Anatolia, Turkey", r"laz": "Laz, from the eastern Black Sea coast of Turkey", r"yörük": "a Turkish nomad",
    r"yaramaz": "mischievous and playful", r"kangal": "Kangal shepherd dog", r"tekir": "tabby cat", r"esmer": "with brown skin and dark hair",
    r"kumral": "with light brown hair", r"sarışın": "blond", r"buğday tenli": "with light tan skin", r"tonton": "chubby and sweet",
    r"yayla": "highland meadow", r"iskele": "wooden pier", r"kahvehane": "traditional Turkish coffee house",
    r"tribün": "the stands of a stadium", r"trübün": "the stands of a stadium", r"sahada": "on the football pitch", r"sahaya": "to the football pitch",
    r"futbolcu": "football player", r"dolu st": "a stadium packed with spectators", r"tıklım tıklım": "packed with people",
}
NE = {"karakter": "film character", "kiyafet": "outfit", "mekan": "film location", "nesne": "film prop", "stil": "visual style of a film"}
TIPIK = (" Describe the most typical version of it, with everything that people expect to see in it. Do not invent an unusual job, event or story that the note does not mention. "
         "Nothing gloomy, worn or broken unless the note says so.")
PORTRE = {
    "insan": "You are a casting director. From a short note, describe one specific, believable person for a film, in 150 to 190 words of plain English. Keep everything the note says. "
             "Decide the rest so that it fits the age, origin and job: body and height, skin, face shape, eyes, eyebrows, nose, mouth, hair colour, length and style, beard if any, "
             "posture, expression and voice. Hair, eyebrows and skin must match each other. Do not give a name and do not describe clothes, jewellery or bags. Add two small distinctive details of the face. No list, no headings.",
    "hayvan": "You are an animal casting director. From a short note, describe one specific, believable animal for a film, in 90 to 130 words of plain English. Keep everything the note says. "
              "Decide the rest so that it is true to the species and breed: size, build, coat, colours and pattern, head, eyes, ears, nose, legs, tail, distinctive mark, collar, "
              "temperament, movement and sound. No list, no headings.",
    "kiyafet": "You are a costume designer. From a short note, describe one specific, wearable outfit, in 80 to 120 words of plain English. Keep everything the note says. Describe the upper "
               "garment, lower garment, outer layer if any, shoes, fabric, colours, accessories and wear. The outfit covers the body and suits a family film. No list, no headings.",
    "mekan": "You are a film location scout. From a short note, describe one specific, believable place, in 100 to 140 words of plain English. Keep everything the note says. Describe size, "
             "architecture, walls and ground, furniture, one object that catches the eye, plants and view, light, time, weather, mood and ambient sound. No people by name, no list, no headings.",
    "nesne": "You are a prop master. From a short note, describe one specific object for a film, in 60 to 90 words of plain English. Keep everything the note says. Describe size, shape, "
             "parts, material, colours, condition, one distinctive mark and its sound. No brand names, no list, no headings.",
    "stil": "You are a cinematographer. From a short note, describe one consistent visual style for a film, in 60 to 90 words of plain English. Keep everything the note says. Describe light, "
            "shadow, colour palette, contrast, texture, camera movement and angle, lens, depth of field, pacing and mood. No list, no headings.",
}
CIPLAK = re.compile(r"\b(?:(?:half|semi|partially|completely|fully)[- ]?)?(?:naked|nude|topless|undressed|unclothed|shirtless|bare-?chested)\b ?", re.I)      # people here are always dressed
YAS_ARALIGI = {"Bebek": (0, 2), "Çocuk": (3, 12), "Ergen": (13, 17), "Genç yetişkin": (18, 35), "Orta yaşlı": (36, 59), "Yaşlı": (60, 110)}


# ---------------------------------------------------------------------------
# The text model
# ---------------------------------------------------------------------------
class Model:
    """llama-server for the length of a with block."""

    def __init__(self, is_: Is):
        self.is_, self.surec, self.port = is_, None, 0
        self.gunluk = None

    @staticmethod
    def _komut() -> list[str]:
        sunucu = llm_bridge.ENGINE_LLM_DIR / ("llama-server.exe" if sys.platform == "win32" else "llama-server")
        # Qwen3 comes with Z-Image; on the real card it dressed a firefighter as one, Qwen2.5 gave him a silk scarf
        model = srv.Z_IMAGE_LLM if srv.Z_IMAGE_LLM.is_file() else llm_bridge._find_model_file("censored")
        if not sunucu.is_file() or not model:
            raise IsHatasi("Dil modeli kurulu değil. scripts/llm_hazirla.py ile kurabilirsiniz.")
        return [str(sunucu), "-m", str(model), "-ngl", "99", "-c", str(BAGLAM), "-np", "1", "--no-webui"]

    def __enter__(self):
        komut = self._komut()
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.gunluk = tempfile.TemporaryFile()
        self.surec = subprocess.Popen(
            [*komut, "--host", "127.0.0.1", "--port", str(self.port)],
            stdin=subprocess.DEVNULL, stdout=self.gunluk, stderr=subprocess.STDOUT, creationflags=llm_bridge.CF)
        self.is_.surec = self.surec
        try:
            self._bekle()
        except BaseException:
            self.__exit__()
            raise
        return self

    def _bekle(self) -> None:
        son = time.monotonic() + ACILIS_SINIRI_SN
        while time.monotonic() < son:
            self.is_.durdu_mu()
            if self.surec.poll() is not None:
                self.gunluk.seek(0)
                kuyruk = self.gunluk.read().decode("utf-8", "replace")[-3000:]
                print(f"Dil modeli açılamadı (kod {self.surec.returncode}): {kuyruk[-400:]}", flush=True)
                raise IsHatasi("Ekran kartı belleği (VRAM) yetmedi. Kartı kullanan diğer programları kapatıp yeniden deneyin."
                               if re.search(r"out of memory|failed to allocate|unable to allocate", kuyruk, re.I) else "Dil modeli açılamadı. Yeniden deneyin.")
            try:
                with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{self.port}/health", timeout=2) as y:
                    if y.status == 200:
                        return
            except OSError:
                time.sleep(0.4)
        raise IsHatasi("Dil modeli 3 dakikada açılmadı. Ekran kartını kullanan başka programları kapatıp yeniden deneyin.")

    def __exit__(self, *_):
        if self.surec is not None and self.surec.poll() is None:
            self.surec.terminate()
            try:
                self.surec.wait(15)
            except subprocess.TimeoutExpired:
                self.surec.kill()
                self.surec.wait(10)
        self.is_.surec = None
        if self.gunluk:
            self.gunluk.close()

    def _iste(self, govde: dict) -> str:
        istek = urllib.request.Request(f"http://127.0.0.1:{self.port}/completion", json.dumps(govde).encode(), {"Content-Type": "application/json"})
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(istek, timeout=YANIT_SINIRI_SN) as y:
                return json.loads(y.read()).get("content") or ""
        except (OSError, ValueError) as e:
            self.is_.durdu_mu()
            print(f"Dil modeli yanıt vermedi: {e}", flush=True)
            raise IsHatasi("Dil modeli yanıt vermedi. Yeniden deneyin.") from None

    def sor(self, sistem: str, soru: str, ozellikler: dict | None = None, n: int = 400, sicaklik: float = 0.2):
        """The answer text, or the decoded object when ozellikler (JSON schema properties) is given."""
        govde = {"prompt": f"<|im_start|>system\n{sistem}<|im_end|>\n<|im_start|>user\n{soru}<|im_end|>\n<|im_start|>assistant\n",
                 "n_predict": n, "temperature": sicaklik, "top_p": 0.9, "min_p": 0.05, "cache_prompt": True}
        if ozellikler:
            govde["json_schema"] = {"type": "object", "properties": ozellikler, "required": list(ozellikler)}
        for _ in range(2):
            self.is_.durdu_mu()
            metin = self._iste({**govde, "seed": random.randrange(1, 2**31)}).strip()
            if not ozellikler:
                if metin:
                    return metin
                continue
            try:
                yanit = json.loads(metin)
                if isinstance(yanit, dict):
                    return yanit
            except ValueError:
                pass                # cut off at n_predict: ask once more
        raise IsHatasi("Dil modelinin yanıtı okunamadı. Yeniden deneyin.")


# ---------------------------------------------------------------------------
# Steps
# ---------------------------------------------------------------------------
def notu_oku(anlat: str) -> dict:
    """Numbers the note states outright; the model must not change them."""
    t, sonuc = anlat.casefold().replace("i̇", "i"), {}
    if m := re.search(r"\b(\d{1,3})\s*(?:yaş|yas\b|yasında|yasinda)", t):
        sonuc["yas"] = int(m[1])
    if m := re.search(r"\b(\d{2,3})\s*(?:cm|santim)", t):
        sonuc["boy_cm"] = int(m[1])
    elif m := re.search(r"\b([12])[.,](\d{2})\s*(?:m\b|metre|boy)", t):
        sonuc["boy_cm"] = int(m[1]) * 100 + int(m[2])
    if m := re.search(r"\b(\d{1,3})\s*(?:kg|kilo)", t):
        sonuc["kilo_kg"] = int(m[1])
    return sonuc


def yas_grubu(yas: int) -> str:
    return next((g for g, (_, ust) in YAS_ARALIGI.items() if yas <= ust), "Yaşlı")


def _sozluk(metin: str, koleksiyon: str = "") -> str:
    notlar = [f"{k} = {en}" for k, en in SOZLUK.items() if re.search(rf"\b{k}", metin.casefold().replace("i̇", "i"))]
    notlar += [f"{tr} = {en}" for tr, en in sozcuk.notun_sozlugu(koleksiyon, metin).items()] if koleksiyon else []
    return "\nMeaning of some words: " + "; ".join(notlar) + "." if notlar else ""


def cevir(model: Model, metinler: dict) -> dict:
    """{key: Turkish} -> {key: {"tr", "en"}} for short field texts."""
    if not metinler:
        return {}
    anahtar = {f"t{i}": a for i, a in enumerate(metinler)}
    y = model.sor("Translate each short Turkish film production note into natural English. Keep names, places and breeds. Answer as JSON with the same keys." + _sozluk(" ".join(map(str, metinler.values()))),
                  "\n".join(f"{t}: {metinler[a]}" for t, a in anahtar.items()), {t: {"type": "string", "maxLength": 200} for t in anahtar}, 60 * len(anahtar) + 60, 0.0)
    return {a: {"tr": metinler[a], "en": alan.tek_satir(y.get(t), 200)} for t, a in anahtar.items() if alan.tek_satir(y.get(t))}


def agaci_sec(model: Model, koleksiyon: str, not_en: str, agac: dict, ceviri: dict, sayilar: dict, anlat: str = "", eklenen: list | None = None) -> dict:
    """Walks down the type tree; what the user chose stays."""
    agac = dict(agac)
    if e := turler.nottaki_eklenen(eklenen or [], agac, anlat):         # a type that an earlier record added
        ceviri[f"agac.{e['basamak']}"] = {"tr": e["ad"], "en": e["en"]}
        agac = dict(e["agac"])
    if koleksiyon == "karakter" and not agac.get("tur") and sozcuk.insan_mi(anlat):
        agac["tur"] = "İnsan"
    while True:
        b = alan.basamaklar(koleksiyon, agac)[-1]
        if agac.get(b["id"]):
            return agac
        if b["id"] == "yas_grubu" and agac.get("tur") == "İnsan" and "yas" in sayilar:
            agac["yas_grubu"] = yas_grubu(sayilar["yas"])
            continue
        if koleksiyon in turler.NE and not_en:
            return turler.bul(model, koleksiyon, not_en, agac, ceviri, anlat, eklenen or [])
        if gecen := sozcuk.nottaki_tur(koleksiyon, agac, b, anlat):
            agac[b["id"]] = gecen
            continue
        en = {o["en"]: o["ad"] for o in b["secenekler"]}
        secili = ", ".join(alan.agac_en(koleksiyon, agac, ceviri).values())
        y = model.sor(f"Classify the {NE[koleksiyon]}. Choose the option that fits the note best{', or other when none fits' if b['elle'] else ''}. Answer as JSON.\nOptions: {', '.join(en)}",
                      f"Note: {not_en or 'no note, choose freely'}\nAlready known: {secili or 'nothing'}", {"choice": {"type": "string", "enum": [*en, *(["other"] if b["elle"] else [])]}},
                      40, 0.0 if not_en else 1.2)
        if y["choice"] in en:
            agac[b["id"]] = en[y["choice"]]
            continue
        ad = model.sor("Name what the note describes in 1 to 3 words, in English and in Turkish. Answer as JSON.", f"Note: {not_en}\nKind: {secili}",
                       {"en": {"type": "string", "maxLength": 40}, "tr": {"type": "string", "maxLength": 40}}, 60, 0.0)
        tr = alan.tek_satir(ad.get("tr") or ad.get("en"), 40) or b["secenekler"][0]["ad"]
        agac[b["id"]] = tr = alan.buyuk_bas(tr)
        ceviri[f"agac.{b['id']}"] = {"tr": tr, "en": alan.tek_satir(ad.get("en"), 40) or tr}


def turkceye(model: Model, alanlar: list[dict], en: dict, kisi: bool) -> tuple[dict, dict]:
    """English field texts -> (values in Turkish, translations)"""
    alanlar = [a for a in alanlar if a["id"] in en]
    en = {k: "none" if not d or d.casefold() in alan.SONUC_YOK else d for k, d in en.items()}
    sorulan = [a for a in alanlar if en[a["id"]] != "none" and not (a["id"] == "ad" and kisi)]
    tr = model.sor("Translate each short English film production note into short, natural, everyday Turkish. Turkish examples of each field show the style. Answer as JSON with the same keys."
                   "\n\nStyle:\n" + "\n".join(f"tr_{a['id']}: {a.get('ornek') or '-'}" for a in sorulan),
                   "\n".join(f"tr_{a['id']}: {en[a['id']]}" for a in sorulan), {f"tr_{a['id']}": {"type": "string", "maxLength": 70} for a in sorulan},
                   40 * len(sorulan) + 60, 0.0) if sorulan else {}
    degerler, ceviri = {}, {}
    for k, e in en.items():
        if k == "ad" and e == "none":
            continue
        t = alan.buyuk_bas("Yok" if e == "none" else alan.tek_satir(tr.get(f"tr_{k}")).rstrip(".") or e)
        if len(set(t.casefold().split())) < len(t.split()) - 1:          # "kuruşuk kuruşuk kuruşuk"
            t, e = "Yok", "none"
        degerler[k], ceviri[k] = t, {"tr": t, "en": e}
    return degerler, ceviri


def alan_kisi(bilgi: str) -> bool:
    return bilgi.startswith("Person.")


def ad_sec(koleksiyon: str, insan: bool, anlat: str) -> str:
    """A ready name where the model's own would be clumsy: a pet name, or the first words of the note. "" asks the model."""
    if koleksiyon == "karakter":
        return "" if insan else random.choice(sozcuk.liste("hayvan_adlari"))
    ilk = alan.tek_satir(anlat, 200).rstrip(".")
    ilk = ilk if len(ilk) <= 44 else re.split(r"[,.;:]", ilk)[0]
    return alan.buyuk_bas(ilk) if 2 < len(ilk) <= 44 else ""


def _alanlari_sor(model: Model, is_: Is, koleksiyon: str, veri: dict, agac: dict, alanlar: list[dict], sabit: dict, ceviri: dict, bilgi: str, not_en: str) -> dict:
    """One question per open field, then the Turkish of the free texts and the consistency rules."""
    insan, anlat = agac.get("tur") == "İnsan", veri["anlat"]
    sorulan = [a for a in alanlar if a["id"] not in sabit]
    if insan:           # an age outside the chosen group is not on offer
        alt, ust = YAS_ARALIGI[agac["yas_grubu"]]
        sorulan = [{**a, "en_az": max(alt, a["en_az"]), "en_cok": min(ust, a["en_cok"])} if a["id"] == "yas" else a for a in sorulan]
        sorulan.sort(key=lambda a: a["id"] == "ad")         # the name comes last and fits the origin: a Turkish baker was called Leo Martin
    hazir = {a["id"]: d for a in sorulan if a["tur"] != "metin" and (d := sozcuk.nottaki_secenek(a, anlat))}
    if ad := ("" if "ad" in sabit else ad_sec(koleksiyon, insan, anlat)):
        hazir["ad"], ceviri["ad"] = ad, {"tr": ad, "en": ad}
    if insan and not_en and any(a["id"] == "meslek" for a in sorulan):      # a young beauty became a firefighter, then a mountain guide
        y = model.sor("Answer yes or no, as JSON.", f"Note: {not_en}\nQuestion: does the note say what work this person does?", {"answer": {"type": "string", "enum": ["yes", "no"]}}, 20, 0.0)
        if y.get("answer") == "no":
            hazir["meslek"], ceviri["meslek"] = "Yok", {"tr": "Yok", "en": "none"}
    if insan and not_en and "bas_aksesuar" not in sabit and not re.search(r"\bhats?\b|\bcap\b|scarf|hijab|veil|turban|helmet|headband|crown|beret|beanie|fez|hair ?(clip|pin|band)", not_en, re.I):
        hazir["bas_aksesuar"], ceviri["bas_aksesuar"] = "Yok", {"tr": "Yok", "en": "none"}
    if koleksiyon == "mekan" and not_en and "kadraj" not in sabit:
        # Seen on the real card: the view and the players of "from the stands to the pitch" were in no field and got lost
        bakis = alan.buyuk_bas(alan.tek_satir(anlat))
        hazir["kadraj"], ceviri["kadraj"] = bakis, {"tr": bakis, "en": alan.tek_satir(not_en, 200).rstrip(".")}
    turler_en = list(alan.agac_en(koleksiyon, agac, ceviri).values())
    tur = turler_en[-1] if koleksiyon in turler.NE else (koleksiyon == "kiyafet" and not_en or ", ".join(turler_en))
    s, yeni, yazilan = tek.doldur(model, NE[koleksiyon], tur, bilgi, sorulan, anlat, hazir, lambda i, n: is_.adim(f"Alanlar tek tek soruluyor, {i + 1}/{n}", 2), not_en)
    ceviri.update(yeni)
    is_.adim("Türkçeye çevriliyor", 3)
    d, yeni = turkceye(model, sorulan, yazilan, insan)
    s.update(d)
    ceviri.update(yeni)
    uyumla(agac, s, not_en)
    if not_en and (insan or koleksiyon == "kiyafet"):
        nota_gore(s, yas=s.get("yas", sabit.get("yas", 99)), not_en=not_en)
    if agac.get("tur") == "Hayvan":
        hayvani_uyumla(agac, s, ceviri, not_en)
    if koleksiyon == "kiyafet":
        kiyafeti_uyumla(s, ceviri, not_en, agac.get("kim", ""))
    if koleksiyon == "nesne":
        nesneyi_uyumla(agac, s, ceviri, anlat, not_en)
    if s.get("donem") == "Günümüz":
        ceviri["donem"] = {"tr": "Günümüz", "en": "present-day"}
    if koleksiyon == "mekan":
        turler.mekani_uyumla(agac, s, ceviri, not_en)
    tumu = {**s, **sabit}
    return {"agac": agac, "alanlar": {a["id"]: tumu[a["id"]] for a in alanlar if tumu.get(a["id"]) is not None},
            "ceviri": {a: c for a, c in ceviri.items() if a.startswith("agac.") or a in tumu}}


def doldur(model: Model, is_: Is, koleksiyon: str, veri: dict) -> dict:
    """veri is a cleaned record (kutuphane.istekten). Returns {"agac", "alanlar", "ceviri", "portre"}."""
    kilitli = set(veri["el"])
    sabit = {a: d for a, d in veri["alanlar"].items() if a in kilitli}
    ceviri = dict(veri["ceviri"])
    sayilar = {a: d for a, d in notu_oku(veri["anlat"]).items() if a not in sabit} if koleksiyon == "karakter" else {}
    if isinstance(sabit.get("yas"), int):
        sayilar["yas"] = sabit["yas"]

    is_.adim("Tür seçiliyor", 0)
    not_en = ""
    if veri["anlat"]:
        not_en = model.sor("Translate the Turkish note into English. Keep every detail; keep names, places and breeds as proper nouns. Write only the translation." + _sozluk(veri["anlat"], koleksiyon),
                           veri["anlat"], None, 260, 0.0)
        not_en = CIPLAK.sub("", not_en).strip()
    agac = agaci_sec(model, koleksiyon, not_en, veri["agac"] if "agac" in kilitli else {}, ceviri, sayilar, veri["anlat"], veri.get("eklenen"))
    alanlar = alan.alanlar(koleksiyon, agac)
    eski_giyim = {}
    if koleksiyon == "karakter":            # clothes come from the Kıyafet page; what an older version wrote stays as it is
        gizli = giyim.giyim_alanlari()
        eski_giyim = {a["id"]: veri["alanlar"][a["id"]] for a in alanlar if a["id"] in gizli and a["id"] in veri["alanlar"]}
        alanlar, sabit = [a for a in alanlar if a["id"] not in gizli], {a: d for a, d in sabit.items() if a not in gizli}
    sabit.update({a["id"]: d for a in alanlar if a["tur"] == "sayi" and (d := alan.degeri_temizle(a, sayilar.get(a["id"]))) is not None})

    insan = agac.get("tur") == "İnsan"
    if insan and not_en and "koken" not in sabit and not sozcuk.nottan("koken", veri["anlat"]) and not re.search(r"\s[A-Z][a-z]", not_en):      # no country or name in the note: a villager became English
        sabit["koken"], ceviri["koken"] = "Türk", {"tr": "Türk", "en": "Turkish"}

    is_.adim("Tarif yazılıyor", 1)
    ceviri.update(cevir(model, alan.cevrilmemis(koleksiyon, agac, sabit, ceviri)))
    bilinen = alan.tarif(koleksiyon, agac, {a: d for a, d in sabit.items() if a != "ad"}, ceviri)
    if sabit.get("ad"):
        bilinen += f", called {sabit['ad']}"
    tur = ("insan" if insan else "hayvan") if koleksiyon == "karakter" else koleksiyon
    genc = insan and agac.get("yas_grubu") in ("Bebek", "Çocuk", "Ergen")
    portre = model.sor(PORTRE[tur] + TIPIK + (" This is a minor: no makeup, no tattoos." if genc else ""),
                       f"Note: {not_en or 'none, invent an original one'}\nFixed facts: {bilinen}", None, 420, 0.7 if not_en else 0.95)

    bilgi = f"{'Person. ' if insan else ''}Note: {not_en}\nFixed facts: {bilinen}\n\nDescription: {portre}"
    sonuc = _alanlari_sor(model, is_, koleksiyon, veri, agac, alanlar, sabit, ceviri, bilgi, not_en)
    sonuc["alanlar"].update(eski_giyim)
    sonuc["ceviri"].update({a: veri["ceviri"][a] for a in eski_giyim if a in veri["ceviri"]})
    return sonuc


# ---------------------------------------------------------------------------
# Jobs
# ---------------------------------------------------------------------------
def baslat(body: dict) -> Is:
    kutuphane = srv.kutuphane
    koleksiyon = kutuphane.koleksiyon_oku(body.get("koleksiyon"))
    veri = kutuphane.istekten(koleksiyon, body)
    veri["eklenen"] = kutuphane.eklenen_turler(koleksiyon)

    def _calis(is_):
        is_.adim("Dil modeli açılıyor")
        with Model(is_) as model:
            sonuc = doldur(model, is_, koleksiyon, veri)
        return sonuc

    return srv.kutuphane_is.baslat(Is("doldur", koleksiyon, str(body.get("id") or ""), veri["alanlar"].get("ad") or alan.KOLEKSIYONLAR[koleksiyon], 4), _calis)


def kaydi_cevir(is_: Is, koleksiyon: str, kimlik: str) -> dict:
    """Translates the hand-written fields of a stored record that have no English text yet. Returns the record."""
    k = srv.kutuphane.bul(koleksiyon, kimlik)
    eksik = alan.cevrilmemis(koleksiyon, k.get("agac") or {}, k.get("alanlar") or {}, k.get("ceviri"))
    if not eksik or k.get("tarif_el"):
        return k
    is_.adim("Alanlar İngilizceye çevriliyor")
    with Model(is_) as model:
        yeni = cevir(model, eksik)
    return srv.kutuphane.degistir(koleksiyon, kimlik, lambda x: x.update(ceviri={**(x.get("ceviri") or {}), **yeni}))


def ceviri_baslat(body: dict) -> Is:
    koleksiyon = srv.kutuphane.koleksiyon_oku(body.get("koleksiyon"))
    k = srv.kutuphane.bul(koleksiyon, body.get("id"))

    def _calis(is_):
        return {"kayit": srv.kutuphane.gorunum(koleksiyon, kaydi_cevir(is_, koleksiyon, k["id"]))}

    return srv.kutuphane_is.baslat(Is("ceviri", koleksiyon, k["id"], str(k.get("name") or k.get("ad") or ""), 1), _calis)
