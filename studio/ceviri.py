"""Word-for-word Turkish to English translation of a prompt ("Birebir").

The language model used to get the whole prompt with a "prompt engineer" instruction; it rewrote the parts that were
already English and dropped or added details. Now only the Turkish parts go to the model, as numbered lines. English
parts, record labels ("[Karakter: Ad]") and quoted dialogue stay exactly as they were typed.
"""

import re

from studio import series_ai

SISTEM = (
    "You are a professional Turkish-to-English translator. The user sends numbered Turkish lines from one video or photo prompt. "
    "Translate each line literally and completely into natural English.\n"
    "Rules: Keep every detail: people, actions and their order, numbers, colours, clothes, objects, places, directions, camera and sound. "
    "Do not add, drop, shorten, explain, soften or embellish anything. Never invent camera, light, mood, clothes or sound. "
    "Turkish 'o' has no gender: take he, she or it from the context. Copy markers such as \"Q1\" unchanged. "
    "Keep people's names as they are. The answer is always English, never Turkish.\n"
    "Output the same numbers in the same order, one line each, and nothing else."
)
# Colours the model gets wrong ("lacivert" came out as plain blue); given to it only when the prompt has them
RENKLER = {"lacivert": "navy blue", "bordo": "burgundy", "turkuaz": "turquoise", "haki": "khaki", "vişne": "dark cherry red", "kiremit": "brick red",
           "hardal": "mustard yellow", "vizon": "mink taupe", "fuşya": "fuchsia", "lila": "lilac", "ekru": "ecru", "füme": "smoky dark grey"}
_ETIKET = re.compile(r"^\s*\[[^\]\n]*\]\s*")
_CUMLE_SONU = re.compile(r"(?<=[.!?…])\s+")


def _turkce_mi(s: str) -> bool:
    """Anything that is not clearly English goes to the model."""
    s = series_ai._REPLIK_RE.sub(" ", s)
    if not re.search(r"[^\W\d_]{2}", s):
        return False
    return series_ai.has_turkish_text(s, True) or not series_ai._ENGLISH_MARKERS_RE.search(s)


def _parcala(cumle: str) -> list[tuple[bool, str]]:
    """(translate?, text) pieces of one sentence; joined together they give the sentence back."""
    if not _turkce_mi(cumle):
        return [(False, cumle)]
    # An English description pasted into a Turkish sentence: at least three clauses in a row without a Turkish word
    parcalar = re.split(r"(?<=,)(?=\s)", cumle)
    ingilizce = [not series_ai.has_turkish_text(p, True) for p in parcalar]
    sonuc: list[tuple[bool, str]] = []
    i = 0
    while i < len(parcalar):
        j = i
        while j < len(parcalar) and ingilizce[j] == ingilizce[i]:
            j += 1
        metin = "".join(parcalar[i:j])
        kalir = ingilizce[i] and j - i >= 3 and len(series_ai._ENGLISH_MARKERS_RE.findall(metin)) >= 2
        if sonuc and sonuc[-1][0] and not kalir:
            sonuc[-1] = (True, sonuc[-1][1] + metin)
        else:
            sonuc.append((not kalir, metin))
        i = j
    return sonuc


def _bol(metin: str) -> list[tuple[bool, str]]:
    hepsi: list[tuple[bool, str]] = []
    for satir in re.split(r"(\n+)", metin):
        if not satir.strip():
            hepsi.append((False, satir))
            continue
        etiket = _ETIKET.match(satir)
        bas = etiket.end() if etiket else 0
        hepsi.append((False, satir[:bas]))
        son = bas
        for m in [*_CUMLE_SONU.finditer(satir, bas), None]:
            cumle, ara = (satir[son:m.start()], m.group()) if m else (satir[son:], "")
            for cevir, p in _parcala(cumle):
                if cevir and len(hepsi) > 1 and hepsi[-1][0]:       # neighbouring sentences go together: context for he/she
                    hepsi[-1] = (True, hepsi[-1][1] + p)
                else:
                    hepsi.append((cevir, p))
            if ara:
                hepsi[-1] = (hepsi[-1][0], hepsi[-1][1] + ara)
            son = m.end() if m else son
    return [(c, p) for c, p in hepsi if p]


def _numarali(metin: str, n: int) -> list[str] | None:
    satirlar = re.findall(r"^\s*(\d+)\s*[).:|-]\s*(.+?)\s*$", metin, re.M)
    return [s for _, s in satirlar] if [int(no) for no, _ in satirlar] == list(range(1, n + 1)) else None


def _cevrilmedi_mi(girdi: str, cikti: str) -> bool:
    """Seen with the real model: the Turkish line came back as it was."""
    a, b = (set(re.findall(r"[^\W\d_]{2,}", s.casefold())) for s in (girdi, cikti))
    return len(a) > 2 and len(a & b) > len(a) * 0.6


def birebir(metin: str, calistir, model_variant: str = "censored", baglam: str = "") -> dict:
    """calistir: run_qwen_cli or a stand-in. Returns its answer format, with the whole translated prompt in "text"."""
    replikler: list[str] = []

    def _sakla(m):
        replikler.append(m.group())
        return f'"Q{len(replikler)}"'

    # Dialogue is spoken as typed; splitting at "." inside it would break it as well
    parcalar = _bol(series_ai._REPLIK_RE.sub(_sakla, metin))
    isler = [i for i, (cevir, _) in enumerate(parcalar) if cevir]
    sonuc = {"success": True, "model_variant": model_variant}
    if isler:
        ingilizce = " ".join([baglam, *(p for c, p in parcalar if not c)]).strip()
        sistem = SISTEM + (f"\nContext, only for he/she and names, do not output it: {ingilizce[:600]}" if ingilizce else "")
        girdi = [" ".join(parcalar[i][1].split()) for i in isler]
        renkler = [f"{tr} = {en}" for tr, en in RENKLER.items() if re.search(rf"\b{tr}", " ".join(girdi), re.I)]
        ek = f"\nWords: {'; '.join(renkler)}" if renkler else ""
        sistem += ek

        def _sor(satirlar):         # reads "sistem" when it is called
            r = calistir(sistem, "Translate into English:\n" + "\n".join(f"{n}) {s}" for n, s in enumerate(satirlar, 1)), model_variant=model_variant,
                         max_tokens=min(4096, 256 + sum(map(len, satirlar))), temperature=0.1)
            return r, _numarali(r.get("text") or "", len(satirlar)) if r.get("success") else None

        r, ceviriler = _sor(girdi)
        if not r.get("success"):
            return r
        if ceviriler is None or any(map(_cevrilmedi_mi, girdi, ceviriler)):       # lines merged, lost or left in Turkish: one at a time
            ceviriler, sistem = [], SISTEM + ek
            for s in girdi:
                r, tek = _sor([s])
                if not r.get("success"):
                    return r
                ceviriler.append(tek[0] if tek else re.sub(r"^\s*\d+\s*[).:|-]\s*", "", " ".join(str(r["text"]).split())))
                if _cevrilmedi_mi(s, ceviriler[-1]):
                    return {"success": False, "error": "Dil modeli metni Türkçe bıraktı. Yeniden deneyin."}
        sonuc = {**r, "success": True}
        for i, c in zip(isler, ceviriler):
            eski = parcalar[i][1]
            bas, son = re.match(r"\s*", eski).group(), re.search(r"\s*$", eski).group()
            if eski.rstrip().endswith(",") and not c.endswith(","):
                c = c.rstrip(".") + ","
            parcalar[i] = (False, bas + c + son)
    # The video model reads its sound description after "audio:"
    cikti = re.sub(r"(^|(?<=[.!?])\s+|\n)sounds?:", r"\1audio:", "".join(p for _, p in parcalar), flags=re.I)
    for n, replik in enumerate(replikler, 1):
        yeni = re.sub(rf"[\"“']?\bQ{n}\b[\"”']?", lambda _: replik, cikti, count=1)
        cikti = yeni if yeni != cikti else f"{cikti.rstrip()} Spoken line in Turkish: {replik}"
    return {**sonuc, "text": cikti.strip()}
