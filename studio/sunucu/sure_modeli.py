"""Robust estimation model for run times: weighted medians per setting, scaling across settings.

A run is split into three parts that scale differently: text encoding (nearly constant), sampling
(grows with tokens) and the rest (model loading, VAE, audio, quality gate; grows with frames x area).
Every part is kept as ln(measured / reference), so runs of different lengths can be compared, and a
faster speed setting or another engine build shows up as one shift per part.
Pure arithmetic: no files, no shared server state. sure_tahmini.py picks the records and calls it.
"""

import math
from typing import NamedTuple

YETERLI = 3          # ayni ayarda bu kadar kayit varsa olceklemeye gerek yok
COK = 8              # aralik modelden degil dogrudan kayitlardan okunur
GRUP_TAVANI = 40     # ayar basina en yeni kayitlar
YARI_OMUR = 20       # bu kadar yeni kayit, eskisinin agirligini yariya indirir
YARI_OMUR_GUN = 120  # baska ayarlardan olceklerken eski grubun agirligi
Z80 = 1.2816         # normal dagilimda yuzde 10-90 araligi
ALAN_640 = 640 * 384

# Kayit yokken fotograf motorlari: (metin, adim basina megapiksel basina, sabit yuk). Olculmedi, temkinli.
FOTO_REFERANS = {
    "z_image_turbo": (6.0, 2.4, 14.0),
    "qwen_edit": (14.0, 11.0, 30.0),
    "qwen_edit_2511": (14.0, 11.0, 30.0),
    "realvis_xl": (2.0, 0.7, 10.0),
}


class Ayar(NamedTuple):
    """Sureyi belirleyen her sey; ayni Ayar'daki kayitlar dogrudan karsilastirilir."""
    mod: str
    foto: str
    kare: int
    alan: int
    ilk: bool
    son: bool
    iki: bool
    profil: str
    adim: int
    adet: int
    tam_vram: bool

    @property
    def jeton(self) -> float:
        """Orneklemenin is miktari; videoda scripts/uret.ps1 ile ayni jeton formulu."""
        if self.mod == "photo":
            return self.alan / 1000.0 * self.adim * self.adet
        return self.alan / 1024.0 * (2 if self.kare <= 5 else (self.kare - 5) // 17 * 5 + 2)

    def referans(self) -> tuple[float, float, float]:
        """(metin, ornekleme, diger) saniye. Duzey: RTX 3070 Ti 8 GB, 640x384, 192 kare, 84 uretim (76,6 / 159,2 / 59,1).
        Uzunlukla degisim: ayni sinif bir kartin 56, 209 ve 243 kare olcumleri."""
        if self.mod == "photo":
            metin, adim_sn, sabit = FOTO_REFERANS.get(self.foto, FOTO_REFERANS["qwen_edit"])
            mp = self.alan / 1e6
            return metin, adim_sn * mp * self.adim * self.adet, sabit + 1.5 * mp * self.adet
        t = self.jeton / 1000.0
        ornekleme = 1.264 * (17.2 + 5.281 * t + 0.1947 * t * t) * (1.03 if self.ilk else 1) * (1.03 if self.son else 1)
        diger = 28.2 + 0.161 * self.kare * self.alan / ALAN_640 + 4 * self.ilk + 4 * self.son
        return 76.6, ornekleme * (1.1 if self.iki else 1), diger + (30 if self.iki else 0)


class _Kosu(NamedTuple):
    ayar: Ayar
    zaman: float
    toplam: float
    oranlar: tuple      # ln(olculen / referans): metin, ornekleme, diger (bilinmeyen None)
    asil: bool = True   # False: baska hiz ayari ya da motor surumunden cevrildi


# ---------------------------------------------------------------------------
# Dayanikli istatistik
# ---------------------------------------------------------------------------
def _yuzdelik(ciftler, q: float) -> float:
    """Agirlikli yuzdelik; ciftler: [(deger, agirlik)]."""
    s = sorted(ciftler)
    toplam = sum(a for _, a in s)
    birikim, onceki = 0.0, None
    for deger, agirlik in s:
        orta = (birikim + agirlik / 2) / toplam
        if orta >= q:
            if onceki is None:
                return deger
            return onceki[0] + (deger - onceki[0]) * (q - onceki[1]) / (orta - onceki[1])
        birikim += agirlik
        onceki = (deger, orta)
    return s[-1][0]


def _ortanca(degerler) -> float:
    return _yuzdelik([(d, 1.0) for d in degerler], 0.5)


def _yeni_agir(degerler):
    """Yeniden eskiye siralanmis degerlere azalan agirlik verir."""
    return [(d, 0.5 ** (i / YARI_OMUR)) for i, d in enumerate(degerler)]


def _istem_etkisi(kayitlar) -> tuple[float, float] | None:
    """(ortanca istem boyu, bayt basina goreli artis). Metin kodlayici islemcide calisinca uzun istem uzun surer;
    boy kayitlardaki farki acikca aciklamiyorsa None (Theil-Sen egimi: aykiri kayit egimi bozmaz)."""
    n = [(k["istem"], k["metin"]) for k in kayitlar if k.get("istem") and k.get("metin")][:50]
    boylar = [(x, 1.0) for x, _ in n]
    if len(n) < COK or _yuzdelik(boylar, 0.9) < 1.25 * _yuzdelik(boylar, 0.1):
        return None
    egimler = [(b[1] - a[1]) / (b[0] - a[0]) for i, a in enumerate(n) for b in n[i + 1:] if abs(b[0] - a[0]) > 20]
    x0, y0 = _ortanca([x for x, _ in n]), _ortanca([y for _, y in n])
    egim = min(_ortanca(egimler), y0 / x0) if egimler else 0.0
    kalan = [y - egim * (x - x0) for x, y in n]
    orta = _ortanca(kalan)
    onceki, sonraki = _ortanca([abs(y - y0) for _, y in n]), _ortanca([abs(y - orta) for y in kalan])
    return (x0, egim / y0) if egim > 0 and sonraki < 0.7 * onceki else None


def _kayma_siniri(kosular) -> int:
    """Surucu, bellek ya da arka plan yuku degisince sureler topluca kayar. En yeniden baslayarak kaymadan
    sonraki kosu sayisini verir; kayma yoksa hepsini."""
    gruplar: dict[Ayar, list[float]] = {}
    for x in kosular:
        gruplar.setdefault(x.ayar, []).append(math.log(x.toplam))
    orta = {a: _ortanca(g) for a, g in gruplar.items() if len(g) >= 4}
    dizi = [(i, math.log(x.toplam) - orta[x.ayar]) for i, x in enumerate(kosular) if x.ayar in orta][:80]
    en_iyi = None
    for m in range(4, len(dizi) - 3):       # iki yani kendi icinde en tutarli yapan sinir
        yeni, eski = [d for _, d in dizi[:m]], [d for _, d in dizi[m:]]
        oy, oe = _ortanca(yeni), _ortanca(eski)
        sapma = [abs(d - oy) for d in yeni] + [abs(d - oe) for d in eski]
        if en_iyi is None or sum(sapma) < en_iyi[0]:
            en_iyi = (sum(sapma), abs(oy - oe), 1.4826 * _ortanca(sapma), dizi[m][0])
    if en_iyi and en_iyi[1] > max(0.10, 3 * en_iyi[2]):
        return en_iyi[3]
    return len(kosular)


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------
def ayar_kayittan(k: dict) -> Ayar:
    foto = k["mod"] == "photo"
    ilk = bool(k.get("ilk")) and not k.get("foto", "").startswith("qwen")      # duzenleme motoru hep gorsel ister
    return Ayar(k["mod"], k.get("foto", ""), k["kare"], k["w"] * k["h"], ilk, bool(k.get("son")),
                k["asama"] == 2, k.get("profil", ""), k.get("adim", 1) if foto else 6, k.get("adet", 1), bool(k.get("tam_vram")))


class SureModeli:
    """kayitlar: gecerli ortamin (kart, motor, hiz ayari) kayitlari. eskiler: baska hiz ayari ya da motor
    surumuyle uretilenler; ilk yeni kosu gelince parca parca yeni ortama cevrilir. Ikisi de yeniden eskiye."""

    def __init__(self, kayitlar, eskiler=()):
        tum = list(kayitlar) + list(eskiler)
        ekler = [k["duvar"] - k["motor_sn"] for k in tum[:200] if k.get("duvar") and k.get("motor_sn")]
        self.ek = _ortanca(ekler) if ekler else (3.0 if tum and tum[0]["mod"] == "photo" else 19.0)
        self.motor = next((k["motor"] for k in tum if k.get("motor")), "")
        self.istem = _istem_etkisi(kayitlar) or _istem_etkisi(eskiler)
        yeni, eski = ([x for x in map(self._kosu, liste) if x] for liste in (kayitlar, eskiler))
        sinir = _kayma_siniri(yeni)
        yeni, eski = yeni[:sinir], yeni[sinir:] + eski
        self.gecis_belirsiz = bool(eski) and not yeni
        if eski:
            eski = self._cevir(yeni, eski)
        self._kur(yeni, eski)

    def _istem_payi(self, boy) -> float:
        """Metin kodlamanin ortanca istem boyuna gore carpani."""
        if not self.istem or not boy:
            return 1.0
        x0, artis = self.istem
        return max(0.2, 1 + artis * (min(max(boy, 0.25 * x0), 4 * x0) - x0))

    def _kosu(self, k: dict) -> _Kosu | None:
        a = ayar_kayittan(k)
        toplam = k.get("duvar") or (k["motor_sn"] + self.ek if k.get("motor_sn") else None)
        m, o = k.get("metin"), k.get("ornekleme")
        if m:
            sade = m / self._istem_payi(k.get("istem"))
            toplam, m = toplam + sade - m if toplam else None, sade
        d = toplam - m - o if toplam and m and o else None
        ref = a.referans()
        oranlar = tuple(math.log(x / r) if x and x > 0.2 else None for x, r in zip((m, o, d), ref))
        if toplam is None:
            if None in oranlar[:2]:
                return None
            toplam = m + o + ref[2]     # iki asamali yarim gunluk: yalniz parcalari kullanilir
        elif oranlar[0] is None and oranlar[1] is None:
            oranlar = (math.log(toplam / sum(ref)),) * 3
        return _Kosu(a, k["zaman"], toplam, oranlar)

    def _kur(self, yeni, eski) -> None:
        self.gruplar: dict[Ayar, list[_Kosu]] = {}
        for x in yeni + eski:
            g = self.gruplar.setdefault(x.ayar, [])
            if len(g) < GRUP_TAVANI and (x.asil or sum(y.asil for y in g) < YETERLI):
                g.append(x)
        self.son = max((x.zaman for x in yeni + eski), default=0.0)
        self.duzey = {a: tuple(self._duzey([x.oranlar[c] for x in g]) for c in range(3)) for a, g in self.gruplar.items()}
        self.sigma = self._yayilim()
        self.etki = {(b, c): self._bayrak(b, c) for b in ("ilk", "son", "iki") for c in range(3)}

    def _cevir(self, yeni, eski) -> list[_Kosu]:
        """Eski kosulari, yeni kosularin her parcada gosterdigi oranla bugunku ortama tasir."""
        self._kur(eski, [])
        kayma = []
        for c in range(3):
            fark = [x.oranlar[c] - o for x in yeni for o in (self._oran(x.ayar, c, self.gruplar),) if x.oranlar[c] is not None and o is not None]
            kayma.append(_ortanca(fark) * len(fark) / (len(fark) + 0.3) if fark else 0.0)
        cikti = []
        for x in eski:
            oranlar = tuple(o + k if o is not None else None for o, k in zip(x.oranlar, kayma))
            carpan = [r * math.exp(o or 0.0) for r, o in zip(x.ayar.referans(), oranlar)]
            once = [r * math.exp(o or 0.0) for r, o in zip(x.ayar.referans(), x.oranlar)]
            cikti.append(x._replace(oranlar=oranlar, toplam=x.toplam * sum(carpan) / sum(once), asil=False))
        return cikti

    @staticmethod
    def _duzey(oranlar) -> tuple[float, float] | None:
        """(ortanca oran, etkin ornek sayisi)"""
        c = _yeni_agir([x for x in oranlar if x is not None])
        return (_yuzdelik(c, 0.5), sum(a for _, a in c)) if c else None

    def _yayilim(self) -> float:
        """Ayni ayardaki kosularin olagan sapmasi (ln olceginde)."""
        sapma = []
        for g in self.gruplar.values():
            if len(g) >= YETERLI:
                orta = _ortanca([math.log(x.toplam) for x in g])
                sapma += [abs(math.log(x.toplam) - orta) for x in g]
        n = len(sapma)
        s = 1.4826 * _ortanca(sapma) if sapma else 0.0
        return max(0.02, math.sqrt((n * s * s + 4 * 0.07 ** 2) / (n + 4)))

    def _bayrak(self, bayrak: str, c: int) -> tuple[float, bool]:
        """Ilk kare, son kare ve iki asamanin referansta olmayan etkisi; yalniz o ozellikte ayrilan gruplardan."""
        pay = agirlik = 0.0
        for a, g in self.gruplar.items():
            es = a._replace(**{bayrak: False})
            if getattr(a, bayrak) and es in self.gruplar and self.duzey[a][c] and self.duzey[es][c]:
                w = min(len(g), len(self.gruplar[es]))
                pay += w * (self.duzey[a][c][0] - self.duzey[es][c][0])
                agirlik += w
        return (pay / (agirlik + 1), agirlik >= 2)

    @staticmethod
    def _uzaklik(q: Ayar, a: Ayar, parca: int) -> float:
        """Iki ayarin benzemezligi (kare); uzunluk farki ln(jeton), boyut ve asama farki ayrica sayilir."""
        fark = (0.7 if q.iki != a.iki else 0) ** 2 + (0.1 if q.son != a.son else 0) ** 2 + (0.05 if q.ilk != a.ilk else 0) ** 2
        if parca == 0:      # metin kodlama uzunluga bagli degil
            return fark
        return fark + math.log(max(q.jeton, 1.0) / max(a.jeton, 1.0)) ** 2 + math.log(q.alan / a.alan) ** 2

    def _oran(self, q: Ayar, c: int, aday) -> float | None:
        """Bir parcanin beklenen ln orani: yakin ayarlar cok, az kayitli ve eski gruplar az konusur."""
        pay = agirlik = 0.0
        for a in aday:
            if not self.duzey[a][c]:
                continue
            duzey, n = self.duzey[a][c]
            for b in ("ilk", "son", "iki"):
                duzey += self.etki[b, c][0] * (getattr(q, b) - getattr(a, b))
            w = n * n / (n * n + 4) / (self._uzaklik(q, a, c) + 0.01)
            w *= 0.5 ** ((self.son - self.gruplar[a][0].zaman) / 86400 / YARI_OMUR_GUN)
            pay, agirlik = pay + w * duzey, agirlik + w
        return pay / agirlik if agirlik else None

    def _olcekle(self, q: Ayar, haric: Ayar | None = None) -> dict | None:
        """Benzer kayitlardan her parcayi ayri olcekler."""
        aday = {a: g for a, g in self.gruplar.items() if a != haric}
        aday = {a: g for a, g in aday.items() if a.profil == q.profil} or aday
        if not aday:
            return None
        parcalar = [r * math.exp(self._oran(q, c, aday) or 0.0) for c, r in enumerate(q.referans())]
        n = sum(len(g) for g in aday.values())
        yakin = min(self._uzaklik(q, a, 1) for a in aday)
        # Katsayilar 1500 sentetik kartla ayarlandi: aralik gercek sureyi yaklasik yuzde 80-90 oraninda icine alir
        var = self.sigma ** 2 + 0.04 ** 2 + 0.10 ** 2 * min(yakin, 2.25) + 0.12 ** 2 / n + (0.15 ** 2 if self.gecis_belirsiz else 0)
        for b, belirsiz in (("ilk", 0.05), ("son", 0.08), ("iki", 0.3)):
            if not self.etki[b, 1][1] and all(getattr(a, b) != getattr(q, b) for a in aday):
                var += belirsiz ** 2
        return {"parcalar": parcalar, "toplam": sum(parcalar), "sigma": math.sqrt(var), "n": n}

    def tahmin(self, q: Ayar, istem: int = 0) -> dict | None:
        """istem: istemin boyu (UTF-8 bayt), biliniyorsa. Kayit yoksa None."""
        t = self._tahmin(q)
        if not t:
            return None
        sn, alt, ust, n, kaynak, metin, ornekleme, ayni = t
        fark = metin * (self._istem_payi(istem) - 1)
        return yanit(sn + fark, alt + fark, ust + fark, n, kaynak, metin + fark, ornekleme, ayni=ayni)

    def _tahmin(self, q: Ayar) -> tuple | None:
        tum = self.gruplar.get(q, [])
        grup = [x for x in tum if x.asil]
        toplamlar = [x.toplam for x in grup]
        if len(grup) < COK:
            es = q._replace(ilk=not q.ilk)   # ilk karenin payi birkac saniyedir: oranlanip ayni ayar sayilir
            ek = [x for x in self.gruplar.get(es, []) if x.asil]
            if ek and len(grup) + len(ek) > YETERLI:
                oran = self._olcekle(q)["toplam"] / self._olcekle(es)["toplam"]
                toplamlar = (toplamlar + [x.toplam * oran for x in ek])[:GRUP_TAVANI]
                grup = (grup + ek)[:GRUP_TAVANI]
        n = len(grup)
        if n >= YETERLI:
            toplamlar = _yeni_agir(toplamlar)
            sn = _yuzdelik(toplamlar, 0.5)
            pay = Z80 * self.sigma * math.sqrt(1 + 1 / n) * (1.0 if n >= COK else 1.2)
            alt, ust = sn * math.exp(-pay), sn * math.exp(pay)
            if n >= COK:   # yeterince cokken aralik dogrudan kayitlardan okunur; az kayitta uclar iceride kalir
                uc = 0.1 - 0.4 / n
                alt, ust = min(_yuzdelik(toplamlar, uc), sn * 0.98), max(_yuzdelik(toplamlar, 1 - uc), sn * 1.02)
            return sn, alt, ust, n, "kayitlar", *self._parcalar(q, grup), n

        olcek = self._olcekle(q, haric=q if len(tum) < YETERLI else None)
        if not olcek:       # elde yalniz bu ayarin bir iki kaydi var
            olcek = self._olcekle(q)
            if not olcek:
                return None
            sn, pay = _ortanca([x.toplam for x in tum]), Z80 * olcek["sigma"]
            return sn, sn * math.exp(-pay), sn * math.exp(pay), len(tum), "kayitlar" if grup else "benzer", *olcek["parcalar"][:2], n
        sn, sigma, w = olcek["toplam"], olcek["sigma"], 0.0
        parca = olcek["parcalar"][:2]
        if grup:   # bir iki ayni ayar kaydi: olceklemeyle uyustugu olcude agirlik alir, ikisi de aykiriysa daha cok
            fark = _ortanca([math.log(t) for t in toplamlar]) - math.log(sn)
            w = n / (n + 1) * min(1.0, 2 * sigma * n * n / max(abs(fark), 1e-9))
            sn *= math.exp(w * fark)
            parca = [p * (g / p) ** w for p, g in zip(parca, self._parcalar(q, grup))]
        pay = Z80 * sigma
        return sn, sn * math.exp(-pay), sn * math.exp(pay), max(n, olcek["n"]) + (n if len(tum) < YETERLI else 0), "benzer", *parca, n

    def _parcalar(self, q: Ayar, grup) -> list[float]:
        """Ayni ayardaki kosularin metin ve ornekleme ortancasi (gunlukte yoksa olceklemeden)."""
        cikti = []
        for c in range(2):
            d = self._duzey([x.oranlar[c] for x in grup])
            cikti.append(q.referans()[c] * math.exp(d[0] if d else self._oran(q, c, self.gruplar) or 0.0))
        return cikti


def yanit(sn, alt, ust, ornek, kaynak, metin, ornekleme, **ek) -> dict:
    """Parcalarin toplami her zaman sn'ye esittir."""
    if metin + ornekleme > sn * 0.97:
        k = sn * 0.97 / (metin + ornekleme)
        metin, ornekleme = metin * k, ornekleme * k
    sn_, m = max(1, round(sn)), round(metin)
    o = min(round(ornekleme), sn_ - m)
    return {"sn": sn_, "alt_sn": min(sn_, max(1, round(alt))), "ust_sn": max(sn_, round(ust)), "ornek": int(ornek),
            "kaynak": kaynak, "metin_sn": m, "ornekleme_sn": o, "diger_sn": sn_ - m - o, **ek}
