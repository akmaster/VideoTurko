# -*- coding: utf-8 -*-
"""
studio/series_voice_state.py: bölümün seslendirme bağlamı, süre tahmini, durum kaydı ve güncellik denetimi.

Seslendirmenin bütün dosyaları filmin klasöründe, seslendirme/ altında durur: durum.json, sahne_<n>_<anahtar>.mp4/.wav,
dudak/ ve birleşik filmler (<film>_sesli_<no>.mp4). Asıl çekimlere ve asıl filme hiç yazılmaz.
"""

from __future__ import annotations

import re
import threading
import time
from pathlib import Path
from typing import Any

from studio import series_manager, series_speech, series_voice, series_voice_audio, series_voice_store
from studio.series_voice_audio import film_ses
from studio.sunucu import film_bilgi

import film_cekimler as fc  # scripts/ klasöründen; yolunu series_voice_audio ekler
from sahne_onbellek import json_oku, json_yaz

KLASOR, DURUM_ADI = "seslendirme", "durum.json"
VARSAYILAN_ORTAM = 0.25
UC_PAYI = 0.16               # üretilmiş satırın başına ve sonuna bırakılan pay (series_voice_audio.konusma_araligi)
YARIM = "Seslendirme yarım kaldı. Hazır sahneler duruyor."

ETKIN: dict[str, Any] = {}   # film_id -> süren iş (series_voice_job.SeslendirmeIsi)
_kilit = threading.Lock()
_klipler: dict[tuple, dict] = {}


class Uygunsuz(Exception):
    """İstek bu hâliyle yerine getirilemez; metni kullanıcıya gösterilir."""

    def __init__(self, mesaj: str, kod: int = 400):
        super().__init__(mesaj)
        self.kod = kod


def tamsayi(ham: Any, ad: str) -> int:
    if isinstance(ham, bool) or not re.fullmatch(r"\s*\d{1,5}\s*", str(ham if ham is not None else "")):
        raise Uygunsuz(f"{ad} gerekli.")
    return int(ham)


def _hazir_sn(satir: dict[str, Any]) -> float:
    try:
        return series_voice_audio.konusma_sn(satir["dosya"])
    except (OSError, series_voice_audio.SesHatasi):     # dosya o anda okunamadı: üretim sırasında yazılan süre
        return satir["sure_sn"] + UC_PAYI


class Bolum:
    """Bölümün dizi kaydı, sahneleri ve (varsa) filmi."""

    def __init__(self, srv: Any, series_id: Any, episode_no: Any):
        self.srv, self.series_id, self.no = srv, str(series_id or "").strip(), tamsayi(episode_no, "Bölüm numarası")
        self.dizi = series_manager.get_series(srv.SERIES_DIR, self.series_id)
        if not self.dizi:
            raise Uygunsuz("Dizi bulunamadı.", 404)
        self.kayit = next((e for e in self.dizi.get("episodes", []) if int(e.get("episode_no") or 0) == self.no), None)
        if not self.kayit:
            raise Uygunsuz("Bölüm bulunamadı.", 404)
        self.sahneler: list[dict] = self.kayit.get("scenes") or []
        self.kadro = {str(c.get("id")): c for c in self.dizi.get("cast", [])}
        self.film_id = str(self.kayit.get("film_id") or "")
        self.film_dir: Path | None = None
        if re.fullmatch(r"film_[A-Za-z0-9_-]{1,80}", self.film_id) and (srv.FILM_JOBS_DIR / self.film_id).is_dir():
            self.film_dir = srv.FILM_JOBS_DIR / self.film_id
        self.senaryo = (json_oku(self.film_dir / "senaryo.json") if self.film_dir else None) or {}
        self.film_sahneleri: list[dict] = self.senaryo.get("sahneler") or []
        self.fps = int(self.senaryo.get("fps") or 24)

    # -- film ----------------------------------------------------------------
    @property
    def ad(self) -> str:
        return f"{self.dizi.get('title') or 'Dizi'} - {self.kayit.get('title') or f'Bölüm {self.no}'}"

    @property
    def klasor(self) -> Path:
        return self.film_dir / KLASOR

    def film_engeli(self) -> str:
        """Bölüm neden seslendirilemez? Engel yoksa boş."""
        if not self.film_dir or not fc.film_yolu(self.film_dir).is_file() or not self.film_sahneleri:
            return "Bölümün filmi henüz hazır değil. Önce bölümü üretin."
        bolum = [str(s.get("name") or "") for s in self.sahneler]
        film = [str(s.get("ad") or "") for s in self.film_sahneleri]
        if len(bolum) != len(film) or (bolum != film and sorted(bolum) == sorted(film)):
            return "Bölümün sahneleri film üretildikten sonra değişti. Seslendirmek için bölümü yeniden üretin."
        return ""

    def filmdeki_klipler(self) -> dict[int, Path]:
        """Birleşik filmi oluşturan sahneler. Film erken bitirildiyse sonraki sahneler filmde değildir."""
        etkin = next((s for s in fc.surumleri_listele(self.film_dir) if s["etkin"]), None) or {}
        nolar = {int(n) for n in etkin.get("cekimler") or {}}
        klipler = fc.film_klipleri(self.film_dir, len(self.film_sahneleri))
        return {n: y for n, y in klipler.items() if not nolar or n in nolar}

    def klip_bilgisi(self, n: int) -> dict | None:
        """Etkin çekimin kare sayısı ve sesi. Dosya değişmedikçe yeniden ölçülmez."""
        if not self.film_dir:
            return None
        yol = fc.sahne_klasoru(self.film_dir, n) / "video.avi"
        try:
            st = yol.stat()
        except OSError:
            return None
        anahtar = (str(yol), st.st_size, st.st_mtime_ns)
        if anahtar not in _klipler:
            ffmpeg = self.srv.find_ffmpeg()
            bilgi = film_ses.klip_bilgisi(yol, self.fps, film_ses.arac("ffprobe", ffmpeg), ffmpeg) if ffmpeg else None
            if not bilgi:
                return None
            _klipler[anahtar] = bilgi
        return _klipler[anahtar]

    def cekim_izi(self, n: int) -> str:
        kunye = fc.etkin_kunye(self.film_dir, n, self.senaryo) if self.film_dir else None
        return f"{kunye.get('no')}-{kunye.get('video_bayt')}" if kunye else ""

    def birlestirme_izi(self) -> str:
        """Filmin sahneler dışında kalan tarifi: geçişler, başlık kartı, ses eşitleme, filmde olan sahneler."""
        turler = [fc.baglanti_turu(s, i) for i, s in enumerate(self.film_sahneleri, start=1)]
        return series_voice.ozet("film", turler, self.senaryo.get("baslik_karti"), bool(self.senaryo.get("ses_esitle", True)),
                                 sorted(self.filmdeki_klipler()))

    # -- sahne ---------------------------------------------------------------
    def sahne_sn(self, n: int) -> float:
        bilgi = None if self.film_engeli() else self.klip_bilgisi(n)
        return (bilgi["kare"] if bilgi else int(self.sahneler[n - 1].get("frames") or 192)) / self.fps

    def kenarlar(self, n: int) -> tuple[float, float]:
        if self.film_engeli():
            turler = [str(s.get("baglanti") or "kesme") for s in self.sahneler]
            kart = bool(self.dizi.get("include_title_card", True))
        else:
            turler = [fc.baglanti_turu(s, i) for i, s in enumerate(self.film_sahneleri, start=1)]
            kart = bool(self.senaryo.get("baslik_karti"))
        return series_voice.kenar_paylari(turler, n - 1, kart)

    def satirlar(self, n: int, replikler: list[dict] | None = None) -> list[dict[str, Any]]:
        """Sahnenin replikleri, karakterin sesi ve satırın kimliğiyle. replikler verilirse kaydedilmiş olanların yerine geçer."""
        if replikler is None:
            replikler = series_voice.replikleri_temizle(self.sahneler[n - 1].get("replikler"))
        sonuc = []
        for r in replikler:
            karakter = self.kadro.get(r["karakter_id"]) or {}
            ses = karakter.get("ses") if isinstance(karakter.get("ses"), dict) else None
            sonuc.append({"replik": r, "ad": str(karakter.get("name") or ""), "ses": ses, "anahtar": series_voice.satir_anahtari(ses, r) if ses else ""})
        return sonuc

    def kendi_sesinde_konusma(self, n: int) -> bool:
        return series_speech.kendi_sesinde_konusma(self.sahneler[n - 1], list(self.kadro.values()))

    def ayar(self, n: int, dudak: bool, ortam: float) -> tuple[bool, float]:
        """Sahnenin geçerli dudak senkronu ve ortam sesi ayarı. Videonun istemi konuşma istiyorsa çekimin kendi sesinde de
        konuşma vardır; kullanıcı o sahne için bir değer seçmediyse çekimin sesi kullanılmaz."""
        sahne = self.sahneler[n - 1]
        ozel = series_voice.sahne_ayari_temizle(sahne.get("seslendirme"))
        if "ortam_sesi" not in ozel and self.kendi_sesinde_konusma(n):
            ortam = 0.0
        return dudak and ozel.get("dudak", True), ozel.get("ortam_sesi", ortam)

    def izler(self, n: int, dudak: bool, ortam: float) -> dict[str, Any]:
        """Seslendirmenin dayandığı her şey. Biri değişirse sahnenin seslendirilmiş hâli güncel değildir."""
        satirlar = self.satirlar(n)
        return {
            "istek": [dudak, ortam],
            "cekim": self.cekim_izi(n),
            "replik": series_voice.ozet([s["replik"] for s in satirlar]) if satirlar else "",
            "ses": series_voice.ozet([s["anahtar"] for s in satirlar]) if satirlar else "",
            "ayar": series_voice.ozet(self.ayar(n, dudak, ortam)) if satirlar else "",
        }

    def yeni_izler(self, n: int, eski: dict[str, Any]) -> dict[str, Any]:
        """Sahnenin şimdiki izleri, eskilerin alındığı seçeneklerle: bir sahne başka seçenekle seslendirildi diye ötekiler eskimez."""
        dudak, ortam = eski.get("istek") or (True, VARSAYILAN_ORTAM)
        return self.izler(n, bool(dudak), float(ortam))

    def tahmin(self, n: int, replikler: list[dict] | None = None) -> dict[str, Any]:
        """Repliklerin sahneye sığıp sığmadığı. Üretilmiş satırın ölçülmüş süresi, üretilmemişin tahmini kullanılır.
        Ölçü ve yerleşim seslendirme işindekiyle aynıdır, ikisi aynı sonucu verir."""
        satirlar = self.satirlar(n, replikler)
        dokum, sureler, uyarilar = [], [], []
        for i, s in enumerate(satirlar, start=1):
            hazir = series_voice_store.satir_bilgisi(self.srv, self.series_id, s["anahtar"]) if s["anahtar"] else None
            ses = s["ses"] or {}
            sn = _hazir_sn(hazir) if hazir else series_speech.sure_tahmini(s["replik"]["metin"], ses.get("dil", "tr"), ses.get("hece_sn"))
            sureler.append(sn)
            dokum.append({**s["replik"], "ad": s["ad"], "sn": round(sn, 2), "olculdu": bool(hazir)})
            if not s["ad"]:
                uyari = f"{i}. repliğin karakteri seçilmedi."
            elif not s["ses"]:
                uyari = f"{s['ad']} için ses seçilmedi."
            else:
                uyari = "" if series_speech.soylenir_mi(s["replik"]["metin"], ses.get("dil", "tr")) else f"{i}. replikte seslendirilecek sözcük yok."
            if uyari and uyari not in uyarilar:
                uyarilar.append(uyari)
        sahne, sahne_sn, (bas, son) = self.sahneler[n - 1], self.sahne_sn(n), self.kenarlar(n)
        yerlesim = series_voice.yerlestir(sureler, sahne_sn, konusanlar=[d["karakter_id"] for d in dokum],
                                          istenen=[d.get("bas_sn") for d in dokum], bas_pay=bas, son_pay=son)
        if len({d["karakter_id"] for d in dokum}) > 1 and self.ayar(n, True, 0)[0]:
            uyarilar.append("Bu sahnede birden çok karakter konuşuyor. Dudak senkronu tek bir yüzü oynatır; "
                            "iki yüz birlikte görünüyorsa bu sahnede kapatın.")
        if dokum and self.kendi_sesinde_konusma(n) and "ortam_sesi" not in (sahne.get("seslendirme") or {}):
            uyarilar.append("Bu sahnenin istemi konuşma içeriyor. İki konuşma üst üste binmesin diye çekimin kendi sesi kullanılmaz.")
        return {
            "sahne": n, "tahmini_sn": yerlesim["gerekli_sn"], "sahne_sn": round(sahne_sn, 2), "sigar": yerlesim["durum"] != "sigmaz",
            "durum": yerlesim["durum"], "hiz": yerlesim["tempo"], "not": series_voice.sigma_notu(yerlesim, sahne_sn),
            "satirlar": dokum, "uyarilar": uyarilar,
        }


# ---------------------------------------------------------------------------
# Durum kaydı
# ---------------------------------------------------------------------------
def bos_durum() -> dict[str, Any]:
    return {"durum": "yok", "asama": None, "sahne": None, "toplam": 0, "biten": 0, "mesaj": "", "hata": None, "sahneler": {}, "film": None}


def durum_yaz(bolum: Bolum, durum: dict[str, Any]) -> None:
    json_yaz(bolum.klasor / DURUM_ADI, durum)


def durum_oku(bolum: Bolum) -> dict[str, Any]:
    """durum.json; sunucu iş sürerken kapandıysa kayıt "durduruldu" yapılır ve sahipsiz kalan alt süreç kapatılır."""
    if not bolum.film_dir:
        return bos_durum()
    with _kilit:
        durum = json_oku(bolum.klasor / DURUM_ADI)
        if not durum:
            return bos_durum()
        if durum.get("durum") == "calisiyor" and bolum.film_id not in ETKIN:
            series_voice_store.artigi_kapat(bolum.srv, durum.get("surecler"))
            durum.update({"durum": "durduruldu", "asama": None, "mesaj": YARIM, "surecler": [],
                          "bitis": durum.get("bitis") or time.strftime("%Y-%m-%dT%H:%M:%S")})
            durum_yaz(bolum, durum)
        return {**bos_durum(), **durum}


def guncel_degil(bolum: Bolum, durum: dict[str, Any]) -> list[dict[str, Any]]:
    """Seslendirilmiş film hangi yönlerden eski? [{"sahne", "neden"}]; sahne None ise nedeni filmin bütünüdür."""
    film = durum.get("film") or {}
    if not film or not bolum.film_dir:
        return []
    engel = bolum.film_engeli()
    if engel:
        return [{"sahne": None, "neden": engel}]
    sonuc = []
    for ad, eski in (film.get("sahneler") or {}).items():
        n = int(ad)
        yeni = bolum.yeni_izler(n, eski)
        if yeni["cekim"] != eski.get("cekim"):
            nolar = [int(re.match(r"\d*", str(c or "")).group() or 0) for c in (yeni["cekim"], eski.get("cekim"))]
            ne = "yeniden çekildi" if nolar[0] > nolar[1] else "için başka bir çekim seçildi"
            neden = f"Sahne {n} {ne}, " + ("seslendirme eski görüntüde kaldı." if eski.get("sesli") else "seslendirilmiş bölümde eski çekim duruyor.")
        elif yeni["replik"] != eski.get("replik"):
            neden = f"Sahne {n}: replikler değişti."
        elif yeni["ses"] != eski.get("ses"):
            neden = f"Sahne {n}: karakterin sesi değişti."
        elif yeni["ayar"] != eski.get("ayar"):
            neden = f"Sahne {n}: seslendirme ayarı değişti."
        else:
            continue
        sonuc.append({"sahne": n, "neden": neden})
    if not sonuc and film.get("birlestirme") != bolum.birlestirme_izi():
        sonuc.append({"sahne": None, "neden": "Bölümün geçişleri ya da başlık kartı değişti."})
    return sonuc


def medya_adresi(srv: Any, yol: Path | None) -> str:
    return film_bilgi.medya_adresi(srv, yol) if yol else ""


def film_dosyasi(bolum: Bolum, durum: dict[str, Any]) -> Path | None:
    ad = str((durum.get("film") or {}).get("dosya") or "")
    yol = bolum.klasor / Path(ad).name if ad and bolum.film_dir else None
    return yol if yol and yol.is_file() else None


def cevap(bolum: Bolum, durum: dict[str, Any] | None = None) -> dict[str, Any]:
    """voice_status yanıtı."""
    durum, srv = durum or durum_oku(bolum), bolum.srv
    film = film_dosyasi(bolum, durum)
    eski = guncel_degil(bolum, durum) if film and durum["durum"] != "calisiyor" else []
    sahneler = []
    for n, s in sorted((int(ad), s) for ad, s in (durum.get("sahneler") or {}).items()):
        if n > len(bolum.sahneler):
            continue
        ses, video = (bolum.klasor / Path(s[a]).name if s.get(a) else None for a in ("ses", "video"))
        izler = s.get("izler") or {}
        sahneler.append({"sahne": n, "durum": s.get("durum"), "ses_url": medya_adresi(srv, ses), "video_url": medya_adresi(srv, video),
                         "sure_sn": s.get("sure_sn"), "dudak": s.get("dudak"), "hiz": s.get("hiz"), "not": s.get("not") or "",
                         "guncel": izler == bolum.yeni_izler(n, izler)})
    asil = fc.film_yolu(bolum.film_dir) if bolum.film_dir else None
    return {
        **{a: durum.get(a) for a in ("durum", "asama", "sahne", "toplam", "biten", "mesaj", "hata", "adim", "yuzde", "uyari", "istek", "baslangic", "bitis")},
        "sahneler": sahneler, "film_id": bolum.film_id, "film_url": medya_adresi(srv, film), "film_sure_sn": (durum.get("film") or {}).get("sure_sn"),
        "asil_film_url": medya_adresi(srv, asil), "guncel": bool(film) and not eski, "guncel_degil": eski,
        "engel": bolum.film_engeli(),
    }
