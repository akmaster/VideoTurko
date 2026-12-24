# -*- coding: utf-8 -*-
"""
studio/series_speech.py: repliğin söylenecek metne çevrilmesi, süre tahmini ve istemden replik önerisi.

Saf metin işlemleri; dosya, süreç ve model kullanmaz.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any

# Saniyede hece. Karakterin ölçülmüş hızı (ses kaydındaki hece_sn) varsa o kullanılır.
HECE_HIZI = {"tr": 5.6, "en": 4.3}
CUMLE_ARASI_SN, VIRGUL_SN, UC_PAYI_SN = 0.35, 0.18, 0.12

_BIRLER = ("", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz")
_ONLAR = ("", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan")
_ONES = ("", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen",
         "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen")
_TENS = ("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")


# ---------------------------------------------------------------------------
# Sayılar
# ---------------------------------------------------------------------------
def _uc_basamak(n: int, dil: str) -> str:
    yuz, kalan = divmod(n, 100)
    if dil == "en":
        kalan_metni = _ONES[kalan] if kalan < 20 else f"{_TENS[kalan // 10]} {_ONES[kalan % 10]}".strip()
        return " ".join(p for p in (f"{_ONES[yuz]} hundred" if yuz else "", kalan_metni) if p)
    yuz_metni = "" if not yuz else ("yüz" if yuz == 1 else f"{_BIRLER[yuz]} yüz")
    return " ".join(p for p in (yuz_metni, _ONLAR[kalan // 10], _BIRLER[kalan % 10]) if p)


def sayi_oku(rakamlar: str, dil: str = "tr") -> str:
    """Rakam dizisini yazıya çevirir. MMS rakamları sessizce atar, Chatterbox Türkçede yanlış okuyabilir.
    Sıfırla başlayan ve 12 basamaktan uzun diziler (telefon, kod) rakam rakam okunur."""
    sifir = "zero" if dil == "en" else "sıfır"
    birler = _ONES if dil == "en" else _BIRLER
    if len(rakamlar) > 12 or (len(rakamlar) > 1 and rakamlar[0] == "0"):
        return " ".join(birler[int(r)] or sifir for r in rakamlar)
    n = int(rakamlar)
    if n == 0:
        return sifir
    adlar = ("", "thousand", "million", "billion") if dil == "en" else ("", "bin", "milyon", "milyar")
    parcalar, basamak = [], 0
    while n:
        n, grup = divmod(n, 1000)
        if grup:
            metin = "" if dil == "tr" and basamak == 1 and grup == 1 else _uc_basamak(grup, dil)
            parcalar.insert(0, f"{metin} {adlar[basamak]}".strip())
        basamak += 1
    return " ".join(parcalar)


def sira_oku(rakamlar: str) -> str:
    """"2." -> "ikinci"."""
    *bas, son = sayi_oku(rakamlar).split()
    if son == "dört":
        son = "dörd"
    unlu = next(h for h in reversed(son) if h in "aeıioöuü")
    ek = {"a": "ı", "ı": "ı", "e": "i", "i": "i", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}[unlu]
    return " ".join([*bas, son + ("" if son[-1] in "aeıioöuü" else ek) + "nc" + ek])


def _sayilari_yaz(metin: str, dil: str) -> str:
    oku = lambda s: sayi_oku(s, dil)  # noqa: E731
    if dil == "tr":
        metin = re.sub(r"%\s*(\d+)", lambda m: f"yüzde {oku(m.group(1))}", metin)
        metin = re.sub(r"(\d+)\s*%", lambda m: f"yüzde {oku(m.group(1))}", metin)
        metin = re.sub(r"(?<!\d)(\d{1,3}(?:\.\d{3})+)(?!\d)", lambda m: m.group(1).replace(".", ""), metin)
        metin = re.sub(r"(\d+),(\d+)", lambda m: f"{oku(m.group(1))} virgül {oku(m.group(2))}", metin)
        metin = re.sub(r"\b(\d{1,2})[:.](\d{2})\b", lambda m: f"{oku(m.group(1))} {oku(m.group(2))}", metin)
        metin = re.sub(r"\b(\d{1,9})\.(?=\s+[a-zçğıöşü])", lambda m: sira_oku(m.group(1)), metin)       # 2. kat -> ikinci kat
        metin = re.sub(r"(?<![\w-])-(?=\d)", "eksi ", metin)
        metin = re.sub(r"(\d)(?=[^\W\d_])", r"\1 ", metin)                                               # 3D -> üç D
        return re.sub(r"(\d+)(?:'(?=\w))?", lambda m: oku(m.group(1)), metin)      # 5'te -> beşte
    metin = re.sub(r"(\d+)\s*%", lambda m: f"{oku(m.group(1))} percent", metin)
    metin = re.sub(r"(?<!\d)(\d{1,3}(?:,\d{3})+)(?!\d)", lambda m: m.group(1).replace(",", ""), metin)
    metin = re.sub(r"(\d+)\.(\d+)", lambda m: f"{oku(m.group(1))} point {' '.join(oku(r) for r in m.group(2))}", metin)
    return re.sub(r"\d+", lambda m: oku(m.group(0)), metin)


# ---------------------------------------------------------------------------
# Söylenecek metin
# ---------------------------------------------------------------------------
def konusma_metni(metin: str, dil: str = "tr") -> str:
    """Ses modeline verilecek metin. Yazıdaki yönergeler, "[fısıldayarak]" ya da "(gülerek)", söylenmez.

    Türkçede I ve İ önceden küçültülür: iki model de metni İngilizce kuralla küçültür, "Işık" "işık" olurdu.
    """
    m = unicodedata.normalize("NFC", str(metin or ""))
    m = re.sub(r"\[[^\]]*\]|\([^)]*\)|\*[^*]*\*", " ", m)
    m = m.translate(str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "«": '"', "»": '"', "–": "-", "—": ",", "\u00a0": " "}))
    m = _sayilari_yaz(m, dil)
    if dil == "tr":
        m = re.sub(r"(?<=\w)'(?=\w)", "", m).replace("I", "ı").replace("İ", "i")
    m = re.sub(r"[\"<>{}|_#~^=\\/]+", " ", m)
    m = re.sub(r"\s+([,.;:!?…])", r"\1", re.sub(r"\s+", " ", m)).strip(" ,;:-")
    return m


def cumleler(metin: str) -> list[str]:
    return [c.strip() for c in re.split(r"(?<=[.!?…])\s+", str(metin or "")) if re.search(r"\w", c)]


def hece_say(metin: str, dil: str = "tr") -> int:
    """Türkçede her ünlü bir hecedir. İngilizcede ünlü öbekleri sayılır, sondaki sessiz e düşülür."""
    m = str(metin or "").lower()
    if dil == "tr":
        return len(re.findall(r"[aeıioöuüâîû]", m))
    toplam = 0
    for sozcuk in re.findall(r"[a-z']+", m):
        n = len(re.findall(r"[aeiouy]+", sozcuk))
        toplam += max(1, n - 1 if n > 1 and sozcuk.endswith("e") and not sozcuk.endswith("le") else n)
    return toplam


def soylenir_mi(metin: str, dil: str = "tr") -> bool:
    """Metinde seslendirilecek sözcük var mı? Yönergeler ve noktalama çıkınca satır boş kalabilir."""
    return hece_say(konusma_metni(metin, dil), dil) > 0


def duraklama_sn(metin: str) -> float:
    ic = re.sub(r"[\s.!?…,;:]+$", "", str(metin or ""))
    return len(re.findall(r"[.!?…]+", ic)) * CUMLE_ARASI_SN + len(re.findall(r"[,;:]", ic)) * VIRGUL_SN


def sure_tahmini(metin: str, dil: str = "tr", hece_sn: float | None = None) -> float:
    """Repliğin normal hızdaki yaklaşık süresi (saniye)."""
    soylenecek = konusma_metni(metin, dil)
    hece = hece_say(soylenecek, dil)
    if not hece:
        return 0.0
    hiz = float(hece_sn or 0)
    hiz = hiz if 2.5 <= hiz <= 9.0 else HECE_HIZI.get(dil, 5.0)
    return round(hece / hiz + duraklama_sn(soylenecek) + UC_PAYI_SN, 2)


# ---------------------------------------------------------------------------
# İstemden replik önerisi (model çağrısı yok)
# ---------------------------------------------------------------------------
_TIRNAKLI = re.compile(
    r"\"([^\"\n]{2,300})\"|“([^”\n]{2,300})”|«([^»\n]{2,300})»|‘((?:[^’\n]|(?<=\w)’(?=\w)){2,300})’"
    r"|(?<!\w)'((?:[^'\n]|(?<=\w)'(?=\w)){2,300})'(?!\w)")
_FIIL = (
    r"(?:say|says|said|saying|whispers?|whispering|asks?|asking|repl(?:y|ies)|answers?|shouts?|yells?|murmurs?|mutters?|speaks?|"
    r"speaking|exclaims?|calls? out|voice|dialogue|spoken|line|der|diyor|dedi|sorar|soruyor|sordu|fısılda\w*|bağır\w*|söyle\w*|"
    r"söylü\w*|cevap\w*|yanıtla\w*|mırıldan\w*|seslen\w*|replik)")
_SOYLEME = re.compile(rf"\b{_FIIL}\b|:\s*$", re.I)
_SONRA_SOYLEME = re.compile(rf"[\s,]*(?:\w+\s+){{0,2}}{_FIIL}\b", re.I)
_YAZI = re.compile(r"\b(?:sign|signs|reads?|reading|label\w*|written|caption|subtitle|logo|title|poster|tabela\w*|yazı\w*|yazan)\b", re.I)
_ARALIK = re.compile(r"(\d+(?:\.\d+)?)\s*s?\s*(?:-|–|to|and|ile)\s*(\d+(?:\.\d+)?)\s*(?:s\b|sec|seconds|sn)", re.I)
_KADIN = re.compile(r"\b(?:woman|women|female|girl|she|her|lady|mother|sister|kad[ıi]n|k[ıi]z|anne|abla)\b", re.I)
_ERKEK = re.compile(r"\b(?:man|men|male|boy|he|his|him|gentleman|father|brother|erkek|adam|baba|a[ğg]abey)\b", re.I)
_ETIKETLI = re.compile(r"^\s*(?:\[([^\]]{2,30})\]\s*:?|([^\W\d][\w .]{1,29}?)\s*:)\s+(\S.{1,300})$", re.M)
_ETIKET_DISI = {"audio", "ses", "sesler", "music", "müzik", "camera", "kamera", "style", "foreground", "background", "mid", "note"}


def _cinsiyet(metin: str) -> str:
    """Metinde son geçen: "k", "e" ya da ""."""
    k, e = [max((m.start() for m in kalip.finditer(metin)), default=-1) for kalip in (_KADIN, _ERKEK)]
    return "" if k == e else ("k" if k > e else "e")


def _konusan(once: str, karakterler: list[dict[str, Any]]) -> str:
    """Tırnaktan önceki cümleye göre konuşan karakterin kimliği. Belli değilse boş döner; kullanıcı seçer."""
    if len(karakterler) == 1:
        return str(karakterler[0].get("id") or "")
    son = [(m.start(), c) for c in karakterler for m in re.finditer(rf"\b{re.escape(str(c.get('name') or '?'))}", once, re.I)]
    if son:
        return str(max(son, key=lambda s: s[0])[1].get("id") or "")
    cins = _cinsiyet(once)
    uyan = [c for c in karakterler if cins and _cinsiyet(f"{c.get('identity_en') or ''} {c.get('description_tr') or ''}") == cins]
    return str(uyan[0].get("id") or "") if len(uyan) == 1 else ""


def _metin_parcalari(sahne: dict[str, Any]) -> list[str]:
    anlatim = sahne.get("anlatim_tr") if isinstance(sahne.get("anlatim_tr"), dict) else {}
    parcalar = [str(sahne.get("prompt") or "")]
    for alan in ("dilimler", "sesler", "ozet"):
        deger = anlatim.get(alan)
        for d in deger if isinstance(deger, list) else [deger]:
            parcalar.extend(str(x) for x in d.values()) if isinstance(d, dict) else parcalar.append(str(d or ""))
    return [p for p in parcalar if p.strip()]


def replik_onerisi(sahne: dict[str, Any], kadro: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Sahnenin isteminde ve Türkçe anlatımında yazılı konuşmaları replik satırına çevirir.

    Tırnak içindeki metin yalnız yanında bir söyleme fiili varsa alınır; tabela ya da başlık yazısı alınmaz.
    """
    secili = {str(c) for c in sahne.get("cast_ids") or []}
    karakterler = [c for c in kadro if (c.get("kind") or "character") == "character"]
    karakterler = [c for c in karakterler if str(c.get("id")) in secili] or karakterler
    sonuc: list[dict[str, Any]] = []
    gorulen: set[str] = set()

    def ekle(metin: str, once: str, sonra: str = "", ara: str = "") -> None:
        temiz = re.sub(r"\s+", " ", metin).strip()
        iz = re.sub(r"\W+", "", temiz.lower())
        if len(iz) < 2 or iz in gorulen:
            return
        gorulen.add(iz)
        aralik = list(_ARALIK.finditer(ara[-240:]))
        zaman = _ARALIK.search(re.split(r"[.;]\s", sonra[:60])[0]) or (aralik[-1] if aralik else None)
        konusan = _konusan(once[-160:], karakterler) or _konusan(sonra[:60], karakterler)
        satir = {"karakter_id": konusan, "metin": temiz[:400], "duygu": None}
        if zaman and float(zaman.group(1)) < 60:
            satir["bas_sn"] = float(zaman.group(1))
        sonuc.append(satir)

    for parca in _metin_parcalari(sahne):
        onceki_son = 0
        for m in _TIRNAKLI.finditer(parca):
            once, sonra, ara = parca[:m.start()], parca[m.end():], parca[onceki_son:m.start()]
            onceki_son = m.end()
            yakin = re.split(r"(?<=[.!?])\s", once[-120:])[-1]
            if _YAZI.search(yakin[-50:]) or not (_SOYLEME.search(yakin) or _SONRA_SOYLEME.match(sonra)):
                continue
            ekle(next(g for g in m.groups() if g), once, sonra, ara)
        for m in _ETIKETLI.finditer(parca):
            etiket = (m.group(1) or m.group(2) or "").strip()
            adlar = [str(c.get("name") or "").lower() for c in karakterler]
            if etiket.lower() in _ETIKET_DISI or not (etiket.lower() in adlar or _cinsiyet(etiket)) or _TIRNAKLI.search(m.group(3)):
                continue
            ekle(m.group(3).strip("\"“”'"), etiket)
    return sonuc[:12]


def kendi_sesinde_konusma(sahne: dict[str, Any], kadro: list[dict[str, Any]] | None = None) -> bool:
    """Video istemi konuşma istiyorsa çekimin kendi sesinde de konuşma olabilir; üstüne seslendirme binince iki ses duyulur."""
    istem = str(sahne.get("prompt") or "")
    return bool(istem) and bool(replik_onerisi({"prompt": istem}, kadro or []))
