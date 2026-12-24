# -*- coding: utf-8 -*-
"""
studio/series_voice.py: karakterin sabit sesi, sahnenin replikleri ve repliklerin sahneye yerleşimi.

Saf hesap: dosya yazmaz, süreç başlatmaz. Kaydı series_manager, sesi ve videoyu series_voice_job yürütür.

Sabit ses: Chatterbox her satırı bir ses örneğine benzeterek söyler. Örnek ya kullanıcının verdiği kayıttan
hazırlanır ya da modelin kendi sesinden, seçilen tonla bir kez üretilir; sonraki bütün satırlar o örneği kullanır.
MMS tek seslidir ve benzetme yapmaz: ses değişmez, ton her satıra aynı oranla uygulanır.
"""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

try:
    from studio import series_speech
except ImportError:
    import series_speech

SURUM = 1                    # örnek ya da satır üretimi değişirse artırılır; eski ses dosyaları yeniden kullanılmaz
MOTORLAR = ("chatterbox", "mms")
DILLER = ("tr", "en")
# İlk oran seçilen tondur. Aynı tonu alan ikinci ve üçüncü karakter ötekilerle karıştırılmasın diye biraz ayrılır.
PERDELER = {"dogal": (1.0, 0.95, 1.05), "kalin": (0.84, 0.80, 0.88), "ince": (1.18, 1.12, 1.24)}
VARSAYILAN_DUYGU, VARSAYILAN_TOHUM = 0.5, 7
EN_COK_REPLIK, EN_UZUN_REPLIK = 12, 400
ORNEK_METNI = {
    "tr": "Merhaba. Bugün hava biraz serin, ama güneş birazdan yüzünü gösterecek. Çayımı aldım, pencerenin önüne oturdum; "
          "sokaktan geçenleri izliyorum. Acelem yok, konuşacak çok şeyimiz var.",
    "en": "Hello. It is a little cool today, but the sun will be out soon. I made some tea and sat down by the window; "
          "I am watching people walk by. There is no rush, we have a lot to talk about.",
}
DENEME_METNI = {"tr": "Merhaba, ben {ad}. Bu bölümde beni bu sesle duyacaksınız.",
                "en": "Hello, I am {ad}. This is how I will sound in this episode."}

# Yerleşim (saniye)
KENAR_SN = 0.2               # sahnenin iki ucunda konuşmasız kalan en az pay
ERIME_PAYI_SN = 0.8          # erimede sahnenin ucu öteki sahneye karışır; konuşma oraya girerse ilk ya da son sözcük kaybolur
EN_AZ_ARA_SN = 0.15
EN_COK_HIZ = 1.12            # konuşma en çok bu kadar hızlandırılır; fazlası duyulur


def ozet(*parcalar: Any) -> str:
    return hashlib.sha256(json.dumps([SURUM, *parcalar], ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def sayi(ham: Any, varsayilan: float | None, alt: float, ust: float) -> float | None:
    """Sınırlar içinde ondalık sayı; okunamıyorsa varsayılan."""
    try:
        x = float(ham)
    except (TypeError, ValueError):
        return varsayilan
    return varsayilan if x != x else round(max(alt, min(ust, x)), 3)


def virgullu(sn: float) -> str:
    return f"{sn:.1f}".replace(".", ",").removesuffix(",0")


# ---------------------------------------------------------------------------
# Karakterin sesi
# ---------------------------------------------------------------------------
def ses_kaydi(ham: dict[str, Any], onceki: dict[str, Any] | None, digerleri: list[dict[str, Any]], ref_ozet: str = "") -> dict[str, Any]:
    """Kadro kaydındaki "ses" alanı. digerleri: dizideki öbür karakterlerin ses kayıtları.
    ref_ozet: ref_wav dosyasının içerik özeti (dosya değişirse örnek yeniden hazırlanır)."""
    if not isinstance(ham, dict):
        raise ValueError("Ses ayarı okunamadı. Sayfayı yenileyip yeniden deneyin.")
    motor, dil, perde = (str(ham.get(a) or v).strip().lower() for a, v in (("motor", "chatterbox"), ("dil", "tr"), ("perde", "dogal")))
    if motor not in MOTORLAR:
        raise ValueError("Ses modeli Chatterbox ya da MMS olmalıdır.")
    if dil not in DILLER:
        raise ValueError("Seslendirme dili Türkçe ya da İngilizce olmalıdır.")
    if perde not in PERDELER:
        raise ValueError("Ses tonu doğal, kalın ya da ince olmalıdır.")
    ref = str(ham.get("ref_wav") or "").strip()
    if ref and ham.get("izin_onayi") is not True:
        raise ValueError("Ses örneğini kullanmak için izin kutusunu işaretleyin.")
    grup = (motor, perde, ref_ozet if motor == "chatterbox" else "")
    eski_grup = (onceki or {}).get("motor"), (onceki or {}).get("perde"), (onceki or {}).get("ref_ozet", "")
    kullanilan = [d.get("perde_orani") for d in digerleri
                  if (d.get("motor"), d.get("perde"), d.get("ref_ozet", "") if motor == "chatterbox" else "") == grup]
    oran = (onceki or {}).get("perde_orani") if eski_grup == (motor, perde, ref_ozet) else None
    if oran not in PERDELER[perde] or oran in kullanilan:
        oran = next((o for o in PERDELER[perde] if o not in kullanilan), PERDELER[perde][len(kullanilan) % 3])
    kayit = {
        "motor": motor, "dil": dil, "perde": perde, "perde_orani": oran,
        "duygu": sayi(ham.get("duygu"), VARSAYILAN_DUYGU, 0.1, 1.5),
        "ref_wav": ref, "ref_ozet": ref_ozet if ref else "", "izin_onayi": bool(ref),
        "tohum": int(sayi(ham.get("tohum"), VARSAYILAN_TOHUM, 0, 2**31 - 1)),
        "ornek_url": "", "tarih": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    if onceki and ses_izi(onceki) == ses_izi(kayit):        # ses aynı kaldı: örneği ve ölçülmüş konuşma hızını koru
        kayit.update({a: onceki[a] for a in ("ornek_url", "hece_sn") if onceki.get(a)})
    return kayit


def ornek_anahtari(ses: dict[str, Any]) -> str:
    """Chatterbox'un benzeteceği örneğin tarifi. Dosya adı bundan kurulur; ayar değişince yeni dosya olur."""
    return ozet("ornek", ses.get("dil"), ses.get("perde_orani"), ses.get("ref_ozet") or ses.get("tohum"))


def ses_izi(ses: dict[str, Any] | None) -> str:
    """Sesin duyulan kimliği. Duygu satıra yazıldığı için burada yoktur."""
    if not ses:
        return ""
    if ses.get("motor") == "mms":
        return ozet("mms", ses.get("dil"), ses.get("perde_orani"), ses.get("tohum"))
    return ozet("chatterbox", ses.get("dil"), ornek_anahtari(ses))


def satir_anahtari(ses: dict[str, Any], replik: dict[str, Any]) -> str:
    """Seslendirilmiş satırın kimliği: metni, sesi ve duygusu aynıysa yeniden üretilmez."""
    duygu = None if ses.get("motor") == "mms" else satir_duygusu(ses, replik)
    return ozet("satir", ses_izi(ses), series_speech.konusma_metni(replik["metin"], ses.get("dil", "tr")), duygu, replik.get("tohum"))


def satir_duygusu(ses: dict[str, Any], replik: dict[str, Any]) -> float:
    d = replik.get("duygu")
    return float(ses.get("duygu", VARSAYILAN_DUYGU) if d is None else d)


def satir_tohumu(anahtar: str) -> int:
    return int(anahtar[:7], 16)


# ---------------------------------------------------------------------------
# Replikler
# ---------------------------------------------------------------------------
def _replik(ham: dict[str, Any]) -> dict[str, Any]:
    satir = {
        "karakter_id": str(ham.get("karakter_id") or "").strip()[:48],
        "metin": " ".join(str(ham.get("metin") or "").split())[:EN_UZUN_REPLIK],
        "duygu": sayi(ham.get("duygu"), None, 0.1, 1.5),
    }
    bas = sayi(ham.get("bas_sn"), None, 0.0, 60.0)
    if bas is not None:
        satir["bas_sn"] = bas
    if ham.get("tohum") is not None and str(ham["tohum"]).lstrip("-").isdigit():
        satir["tohum"] = abs(int(ham["tohum"])) % 2**31
    return satir


def replikleri_temizle(ham: Any) -> list[dict[str, Any]]:
    """Kayıttan ya da istemciden gelen listeyi biçime sokar; boş metinli satırlar düşer."""
    satirlar = [_replik(r) for r in ham if isinstance(r, dict)] if isinstance(ham, list) else []
    return [s for s in satirlar if s["metin"]][:EN_COK_REPLIK]


def replikleri_dogrula(ham: Any, kadro: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not isinstance(ham, list):
        raise ValueError("Replikler okunamadı. Sayfayı yenileyip yeniden deneyin.")
    if len(ham) > EN_COK_REPLIK:
        raise ValueError(f"Bir sahnede en çok {EN_COK_REPLIK} replik olabilir.")
    kimlikler = {str(c.get("id")) for c in kadro}
    for i, r in enumerate(ham, start=1):
        if not isinstance(r, dict):
            raise ValueError(f"{i}. replik okunamadı.")
        if len(" ".join(str(r.get("metin") or "").split())) > EN_UZUN_REPLIK:
            raise ValueError(f"{i}. replik çok uzun. En çok {EN_UZUN_REPLIK} karakter yazın ya da ikiye bölün.")
        if str(r.get("karakter_id") or "").strip() and str(r["karakter_id"]).strip() not in kimlikler:
            raise ValueError(f"{i}. repliğin karakteri kadroda yok. Karakteri yeniden seçin.")
    return replikleri_temizle(ham)


def sahne_ayari_temizle(ham: Any) -> dict[str, Any]:
    """Sahnenin seslendirme ayarı: dudak senkronu kapalı mı, ortam sesi bölümünkinden farklı mı?"""
    if not isinstance(ham, dict):
        return {}
    ayar: dict[str, Any] = {}
    if ham.get("dudak") is False:
        ayar["dudak"] = False
    ortam = sayi(ham.get("ortam_sesi"), None, 0.0, 1.0)
    if ortam is not None:
        ayar["ortam_sesi"] = ortam
    return ayar


# ---------------------------------------------------------------------------
# Sahneye yerleşim
# ---------------------------------------------------------------------------
def kenar_paylari(turler: list[str], sira: int, kart: bool = False) -> tuple[float, float]:
    """Sahnenin başında ve sonunda konuşmasız kalacak süre. turler: filmin bağlantı türleri; kart: film başlık kartıyla başlıyor."""
    bas = turler[sira] == "erime" and (sira > 0 or kart)
    son = sira + 1 < len(turler) and turler[sira + 1] == "erime"
    return ERIME_PAYI_SN if bas else KENAR_SN, ERIME_PAYI_SN if son else KENAR_SN


def _sirala(sureler, konusanlar, istenen, bas_pay, bolluk, tempo) -> tuple[list[float], float]:
    """bolluk: 0 en sıkı yerleşim, 1 doğal boşluk, 2 geniş. (başlangıçlar, son satırın bitişi) döner."""
    baslar, an = [], bas_pay + 0.35 * bolluk
    for i, sure in enumerate(sureler):
        if i:
            an += EN_AZ_ARA_SN + (0.3 if konusanlar[i] != konusanlar[i - 1] else 0.15) * bolluk
        an = max(an, istenen[i] or 0.0)
        baslar.append(round(an, 3))
        an += sure / tempo
    return baslar, an


def yerlestir(sureler: list[float], sahne_sn: float, *, konusanlar: list[str] | None = None, istenen: list[float | None] | None = None,
              bas_pay: float = KENAR_SN, son_pay: float = KENAR_SN) -> dict[str, Any]:
    """Replikleri sahneye dizer: önce geniş, sonra doğal boşlukla; sığmazsa boşluklar kısalır, o da yetmezse
    konuşma en çok yüzde 12 hızlanır. Hiçbiri yetmezse "sigmaz": konuşma kesilmez.

    {"durum": "bos|sigar|hizlandirilir|sigmaz", "tempo", "baslar", "gerekli_sn"}; gerekli_sn normal hızda gereken en kısa süre.
    istenen: satırın en erken başlayacağı an (repliğin bas_sn alanı); yer kalmazsa öne alınır.
    """
    if not sureler:
        return {"durum": "bos", "tempo": 1.0, "baslar": [], "gerekli_sn": 0.0}
    konusanlar = konusanlar or [""] * len(sureler)
    bosluk = bas_pay + son_pay + EN_AZ_ARA_SN * (len(sureler) - 1)
    gerekli = round(bosluk + sum(sureler), 2)
    sinir = sahne_sn - son_pay + 1e-6
    tempolar = [1.0 + i / 100 for i in range(1, round((EN_COK_HIZ - 1) * 100) + 1)]
    for zamanlar in ([istenen] if istenen and any(istenen) else []) + [[None] * len(sureler)]:
        for bolluk, tempo in [(b, 1.0) for b in (2.0, 1.5, 1.0, 0.75, 0.5, 0.25, 0.0)] + [(0.0, t) for t in tempolar]:
            baslar, son = _sirala(sureler, konusanlar, zamanlar, bas_pay, bolluk, tempo)
            if son + (0.25 * bolluk if bolluk >= 1 else 0.0) <= sinir:
                return {"durum": "hizlandirilir" if tempo > 1 else "sigar", "tempo": tempo, "baslar": baslar, "gerekli_sn": gerekli}
    return {"durum": "sigmaz", "tempo": EN_COK_HIZ, "baslar": [], "gerekli_sn": max(gerekli, round(sahne_sn + 0.1, 2))}


def sigma_notu(yerlesim: dict[str, Any], sahne_sn: float) -> str:
    if yerlesim["durum"] == "sigmaz":
        return (f"Replikler sığmıyor: {virgullu(yerlesim['gerekli_sn'])} sn konuşma, sahne {virgullu(sahne_sn)} sn. "
                "Kısaltın ya da sahneyi uzatın.")
    return "Konuşma sahneye sığması için biraz hızlandırılır." if yerlesim["durum"] == "hizlandirilir" else ""
