# -*- coding: utf-8 -*-
"""
studio/series_voice_job.py: bölümü seslendiren arka plan işi.

Evreler: bütün satırlar tek seferde seslendirilir (ses), sahneye yerleştirilip ortam sesiyle karıştırılır, konuşulan
bölümlere dudak senkronu yapılır (dudak), film yeniden birleştirilir (birlestirme). Her sahnenin çıktısı içeriğinin
tarifiyle adlandırılır; iş yeniden başlatılınca hazır sahneler atlanır, yalnız değişenler üretilir.
"""

from __future__ import annotations

import re
import threading
import time
import traceback
from typing import Any

from studio import series_manager, series_speech, series_voice, series_voice_audio, series_voice_lips, series_voice_state, series_voice_store
from studio.series_voice_audio import film_ses
from studio.series_voice_state import ETKIN, Bolum, Uygunsuz
from studio.series_voice_store import Durduruldu, SesHatasi

import film_cekimler as fc  # scripts/ klasöründen; yolunu series_voice_audio ekler

DURDU = "Seslendirme durduruldu. Hazır sahneler duruyor."
HAZIR = "Seslendirilmiş bölüm hazır. Asıl bölüm de duruyor."
DENEMELER: set[threading.Event] = set()      # süren ses denemelerinin iptal işaretleri (sunucu/dizi_ses.py)
_kilit = threading.Lock()


def simdi() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


class SeslendirmeIsi:
    """Bir bölümün seslendirilmesi. Durum her adımda seslendirme/durum.json dosyasına yazılır."""

    def __init__(self, srv: Any, bolum: Bolum, hedefler: list[int], dudak: bool, ortam: float, istenen: list[int] | None):
        self.srv, self.bolum, self.hedefler, self.dudak, self.ortam = srv, bolum, hedefler, dudak, ortam
        self.ffmpeg, self.iptal, self.basladi = srv.find_ffmpeg(), threading.Event(), threading.Event()
        self.satirlar = {n: bolum.satirlar(n) for n in hedefler}
        self.sonuclar: dict[str, dict] = {}
        self.uyarilar: dict[str, list[int]] = {}      # dudak senkronu notu -> sahneler
        self.bitenler: set[int] = set()
        self.durum = {
            **series_voice_state.durum_oku(bolum), "durum": "calisiyor", "asama": "ses", "mesaj": "Seslendirme hazırlanıyor.", "hata": None,
            "sahne": hedefler[0], "toplam": len(hedefler), "biten": 0, "adim": None, "yuzde": 0, "uyari": "", "baslangic": simdi(), "bitis": None,
            "istek": {"sahneler": istenen, "dudak": dudak, "ortam_sesi": ortam}, "film_id": bolum.film_id, "surecler": [],
        }
        # Repliği kaldırılan sahnenin sonucu listeden düşer (dosyası durur); seçilmeyen sahnelerinki korunur.
        self.durum["sahneler"] = {ad: s for ad, s in (self.durum.get("sahneler") or {}).items()
                                  if int(ad) <= len(bolum.sahneler) and bolum.satirlar(int(ad))}

    # -- durum ---------------------------------------------------------------
    def yaz(self, **alanlar: Any) -> None:
        self.durum.update(alanlar)
        series_voice_state.durum_yaz(self.bolum, self.durum)

    def _sahne(self, n: int, **alanlar: Any) -> None:
        """Sahnenin sonucunu yazar ve biteni sayar."""
        self.durum["sahneler"][str(n)] = {"ses": "", "video": "", "sure_sn": None, "dudak": "", "not": "", "tarih": simdi(), **alanlar}
        self.bitenler.add(n)
        self.yaz(biten=len(self.bitenler))

    def _surec(self, pid: int, gorev: str = "") -> None:
        self.yaz(surecler=[{"pid": pid, "damga": series_voice_store.surec_kimligi(self.srv, pid), "gorev": gorev}])

    def _dur_mu(self) -> None:
        if self.iptal.is_set():
            raise Durduruldu()

    # -- iş ------------------------------------------------------------------
    def calis(self) -> None:
        try:
            self.yaz()
            self.basladi.set()
            series_voice_lips.kart_ayir(self.srv, True)
            self.srv.clean_system_memory()
            self._seslendir()
            planlar = self._sahneleri_hazirla()
            self._dudaklar(planlar)
            self._birlestir()
        except Durduruldu:
            self.yaz(durum="durduruldu", asama=None, adim=None, mesaj=DURDU)
        except SesHatasi as e:
            self.yaz(durum="hata", asama=None, adim=None, mesaj="", hata=str(e))
        except Exception:
            traceback.print_exc()
            self.yaz(durum="hata", asama=None, adim=None, mesaj="", hata="Seslendirme beklenmedik biçimde durdu. Yeniden deneyin; yinelenirse günlüğe bakın.")
        finally:
            self.basladi.set()
            try:
                series_voice_lips.kart_ayir(self.srv, False)
                self.yaz(surecler=[], bitis=simdi())
                for ara in self.bolum.klasor.glob("_konusma_*"):
                    series_voice_audio.sil(ara)
            finally:
                ETKIN.pop(self.bolum.film_id, None)

    def _seslendir(self) -> None:
        istekler = [{"anahtar": s["anahtar"], "ses": s["ses"], "replik": s["replik"]} for n in self.hedefler for s in self.satirlar[n]]
        sahnesi = {s["anahtar"]: n for n in reversed(self.hedefler) for s in self.satirlar[n]}
        pay = 15 if self.dudak else 70

        def ilerleme(d: dict[str, Any]) -> None:
            if "model" in d:
                yuzde = d.get("yuzde")
                self.yaz(mesaj="Ses modeli yükleniyor." if yuzde is None else f"Ses modeli ilk kullanım için indiriliyor, %{yuzde}")
                return
            self.yaz(sahne=sahnesi[d["anahtar"]], adim={"biten": d["biten"], "toplam": d["toplam"]}, yuzde=round(pay * d["biten"] / d["toplam"]),
                     mesaj=f"Replikler seslendiriliyor, {d['biten']}/{d['toplam']}")

        self.sonuclar = series_voice_store.seslendir(self.srv, self.bolum.series_id, istekler, iptal=self.iptal, ilerleme=ilerleme, basladi=self._surec)
        self._dur_mu()
        self._sesleri_kaydet()

    def _sesleri_kaydet(self) -> None:
        """Üretilen satırlardan karakterin gerçek konuşma hızını öğrenir (sonraki süre tahminleri bununla yapılır)."""
        olcu: dict[str, list[float]] = {}
        for n in self.hedefler:
            for s in self.satirlar[n]:
                r, dil = self.sonuclar[s["anahtar"]], s["ses"].get("dil", "tr")
                if "dosya" in r:
                    metin = series_speech.konusma_metni(s["replik"]["metin"], dil)
                    m = olcu.setdefault(s["replik"]["karakter_id"], [0, 0.0])
                    m[0] += series_speech.hece_say(metin, dil)
                    m[1] += r["sure_sn"] - series_speech.duraklama_sn(metin)
        for karakter, (hece, sn) in olcu.items():
            ses = self.bolum.kadro[karakter]["ses"]
            alanlar = {"hece_sn": round(hece / sn, 2)} if hece >= 20 and sn > 0 else {}
            ornek = series_voice_store.ornek_yolu(self.srv, self.bolum.series_id, ses)
            if not ses.get("ornek_url") and ses["motor"] == "chatterbox" and ornek.is_file():
                alanlar["ornek_url"] = series_voice_state.medya_adresi(self.srv, ornek)
            if alanlar and any(ses.get(a) != d for a, d in alanlar.items()):
                try:
                    series_manager.set_cast_voice(self.srv.SERIES_DIR, self.bolum.series_id, karakter, None, series_voice.ses_izi(ses), **alanlar)
                except ValueError:          # iş sürerken karakter ya da dizi silindi
                    pass

    def _sahneleri_hazirla(self) -> list[dict[str, Any]]:
        """Satırları sahnelere dizer, sesi karıştırır. Dudak senkronu bekleyen sahnelerin planlarını döndürür, ötekileri bitirir."""
        self.dudak_klasoru = self.bolum.klasor / "dudak"
        self.dudak_klasoru.mkdir(parents=True, exist_ok=True)
        planlar = []
        for i, n in enumerate(self.hedefler, start=1):
            self._dur_mu()
            self.yaz(sahne=n, adim=None, mesaj=f"Sahnelerin sesi hazırlanıyor, {i}/{len(self.hedefler)}",
                     yuzde=15 + round(5 * i / len(self.hedefler)) if self.dudak else 70)
            plan = self._planla(n)
            if plan and any(p.get("sonuc") is None for p in plan["pencereler"]):
                planlar.append(plan)
            elif plan:
                self._sahneyi_bitir(plan)
        return planlar

    def _planla(self, n: int) -> dict[str, Any] | None:
        """Sahnenin yerleşimi ve karışık sesi; sahne atlandıysa ya da zaten hazırsa None."""
        satirlar, bolum = self.satirlar[n], self.bolum
        sesler = [self.sonuclar[s["anahtar"]] for s in satirlar]
        hata = next((f"{i}. replik: {s['hata']}" for i, s in enumerate(sesler, start=1) if "hata" in s), "")
        dudak, ortam = bolum.ayar(n, self.dudak, self.ortam)
        izler, bilgi, video = bolum.izler(n, self.dudak, self.ortam), bolum.klip_bilgisi(n), fc.sahne_klasoru(bolum.film_dir, n) / "video.avi"
        if hata or not bilgi:
            self._sahne(n, durum="hata", izler=izler, **{"not": hata or "Sahnenin videosu okunamadı. Sahneyi yeniden çekin."})
            return None
        kare, fps = bilgi["kare"], bolum.fps
        olcu = [series_voice_audio.konusma_araligi(s["dosya"]) for s in sesler]
        bas_pay, son_pay = bolum.kenarlar(n)
        yer = series_voice.yerlestir([son - bas for bas, son, _ in olcu], kare / fps, konusanlar=[s["replik"]["karakter_id"] for s in satirlar],
                                     istenen=[s["replik"].get("bas_sn") for s in satirlar], bas_pay=bas_pay, son_pay=son_pay)
        if yer["durum"] == "sigmaz":
            self._sahne(n, durum="atlandi", izler=izler, **{"not": series_voice.sigma_notu(yer, kare / fps)})
            return None
        konusma_izi = series_voice.ozet(izler["cekim"], [s["anahtar"] for s in satirlar], yer["baslar"], yer["tempo"])
        anahtar = series_voice.ozet("sahne", konusma_izi, ortam, dudak)
        onceki = self.durum["sahneler"].get(str(n)) or {}
        if onceki.get("anahtar") == anahtar and onceki.get("durum") == "hazir" and onceki.get("dudak") != "calismadi" \
                and all((bolum.klasor / onceki[a]).is_file() for a in ("ses", "video")):
            self._sahne(n, **{**onceki, "izler": izler})
            return None
        plan = {"n": n, "video": video, "kare": kare, "izler": izler, "anahtar": anahtar, "hiz": yer["tempo"], "dudak": dudak, "pencereler": [],
                "konusma": bolum.klasor / f"_konusma_{n}.wav", "ses": bolum.klasor / f"sahne_{n}_{anahtar}.wav"}
        uzunluk = film_ses.ornek(kare, fps)
        araliklar = series_voice_audio.konusma_izi(
            self.ffmpeg, [{"dosya": s["dosya"], "bas": b, "son": e, "duzey": d, "yer": y} for s, (b, e, d), y in zip(sesler, olcu, yer["baslar"])],
            yer["tempo"], plan["konusma"], uzunluk)
        series_voice_audio.karistir(self.ffmpeg, video, bilgi, plan["konusma"], araliklar, ortam, plan["ses"], uzunluk)
        for ilk, son in series_voice_audio.pencereler(araliklar, kare, fps) if dudak else []:
            p = {"anahtar": series_voice.ozet("dudak", konusma_izi, ilk, son), "sahne": n, "video": video, "konusma": plan["konusma"], "ilk": ilk, "son": son}
            plan["pencereler"].append({**p, "sonuc": series_voice_lips.hazir_sonuc(self.dudak_klasoru, p["anahtar"])})
        return plan

    def _dudaklar(self, planlar: list[dict[str, Any]]) -> None:
        if not planlar:
            return
        planlari = {plan["n"]: plan for plan in planlar}
        bekleyen = [p for plan in planlar for p in plan["pencereler"] if p["sonuc"] is None]
        toplam, biten = len(bekleyen), [0]
        sira = {n: i for i, n in enumerate(planlari, start=1)}

        def goster(n: int) -> None:
            self.yaz(asama="dudak", sahne=n, adim={"biten": biten[0], "toplam": toplam}, yuzde=20 + round(70 * biten[0] / toplam),
                     mesaj=f"Dudak senkronu yapılıyor, sahne {sira[n]}/{len(sira)}")

        def bitti(p: dict[str, Any]) -> None:
            biten[0] += 1
            plan = planlari[p["sahne"]]
            if all(x.get("sonuc") or x.get("neden") for x in plan["pencereler"]):
                self._sahneyi_bitir(plan)
            siradaki = next((x for x in bekleyen if not x.get("sonuc") and not x.get("neden")), p)
            goster(siradaki["sahne"])

        def basladi(pid: int, gorev: str) -> None:
            self._surec(pid, gorev)
            goster(self.durum["sahne"])

        def bekle() -> None:
            self.yaz(mesaj="Başka bir dudak senkronu işinin bitmesi bekleniyor.")

        goster(bekleyen[0]["sahne"])
        series_voice_lips.DudakIsi(self.srv, self.dudak_klasoru, self.ffmpeg, self.bolum.fps, self.iptal, basladi, bekle).uret(bekleyen, bitti)

    def _sahneyi_bitir(self, plan: dict[str, Any]) -> None:
        """Asıl görüntü + yeni ses + (varsa) dudak senkronu yapılmış ağız bölgesi."""
        self._dur_mu()
        n, hedef = plan["n"], self.bolum.klasor / f"sahne_{plan['n']}_{plan['anahtar']}.mp4"
        dudaklar = [{"dosya": p["sonuc"]["dosya"], "ilk": p["ilk"] + p["sonuc"]["atla"], "kare": p["sonuc"]["kare"]}
                    for p in plan["pencereler"] if p.get("sonuc") and p["sonuc"]["kare"]]
        series_voice_audio.sahneyi_yaz(self.ffmpeg, plan["video"], plan["ses"], hedef, plan["kare"], self.bolum.fps, dudaklar)
        if self.bolum.cekim_izi(n) != plan["izler"]["cekim"]:
            self._sahne(n, durum="hata", **{"not": "Sahne seslendirme sırasında yeniden çekildi. Bölümü yeniden seslendirin."})
            return
        durum, not_ = self._dudak_sonucu(plan, dudaklar)
        if not_ and plan["dudak"]:
            self.uyarilar.setdefault(not_, []).append(n)
        hizli = "Konuşma sahneye sığması için biraz hızlandırıldı." if plan["hiz"] > 1 else ""
        self._sahne(n, durum="hazir", anahtar=plan["anahtar"], izler=plan["izler"], ses=plan["ses"].name, video=hedef.name, dudak=durum, hiz=plan["hiz"],
                    sure_sn=round(plan["kare"] / self.bolum.fps, 2), **{"not": " ".join(x for x in (not_, hizli) if x)})

    @staticmethod
    def _dudak_sonucu(plan: dict[str, Any], dudaklar: list[dict]) -> tuple[str, str]:
        """(kapali | yapildi | kismi | yuz_yok | calismadi, kullanıcıya not)"""
        if not plan["dudak"]:
            return "kapali", ""
        nedenler = {p["neden"] for p in plan["pencereler"] if p.get("neden") and p["neden"] != series_voice_lips.YUZ_YOK}
        if nedenler:
            neden = "Ekran kartı belleği (VRAM) yetmedi." if series_voice_lips.BELLEK in nedenler else "Dudak senkronu çalışmadı."
            return "calismadi", f"{neden} Ses eklendi, dudak senkronu yapılmadı."
        if not dudaklar:
            return "yuz_yok", "Yüz bulunamadı. Ses eklendi, dudak senkronu yapılmadı."
        tam = sum(d["kare"] for d in dudaklar) >= sum(p["son"] - p["ilk"] for p in plan["pencereler"]) - len(plan["pencereler"])
        return ("yapildi", "") if tam else ("kismi", "Yüz konuşmanın bir bölümünde bulunamadı, orada dudak senkronu yapılmadı.")

    # -- film ----------------------------------------------------------------
    def _birlestir(self) -> None:
        """Seslendirilmiş sahnelerle filmi yeniden birleştirir. Seslendirilmeyen sahne asıl çekimiyle girer."""
        self._dur_mu()
        bolum, senaryo = self.bolum, self.bolum.senaryo
        self.yaz(asama="birlestirme", sahne=None, adim=None, mesaj="Bölüm birleştiriliyor.", yuzde=92 if self.dudak else 85)
        klipler, parcalar, kayit = bolum.filmdeki_klipler(), [], {}
        for n, asil in sorted(klipler.items()):
            izler, s = bolum.izler(n, self.dudak, self.ortam), self.durum["sahneler"].get(str(n)) or {}
            sesli = bool(izler["replik"]) and s.get("durum") == "hazir" and s["izler"]["cekim"] == izler["cekim"] and (bolum.klasor / s["video"]).is_file()
            parcalar.append(bolum.klasor / s["video"] if sesli else asil)
            kayit[str(n)] = {**(s["izler"] if sesli else izler), "sesli": sesli, "video": s["video"] if sesli else ""}
        if not any(k["sesli"] for k in kayit.values()):
            neden = next((s["not"] for n in self.hedefler if (s := self.durum["sahneler"].get(str(n)) or {}).get("not")), "")
            raise SesHatasi(f"Hiçbir sahne seslendirilemedi. {re.sub(r'^[0-9]+[.] replik: ', '', neden)}".strip())
        film, birlestirme = self.durum.get("film") or {}, bolum.birlestirme_izi()
        eski = series_voice_state.film_dosyasi(bolum, self.durum)
        if not (eski and film.get("sahneler") == kayit and film.get("birlestirme") == birlestirme):
            nolar = sorted(klipler)
            no = 1 + max((int(p.stem.rsplit("_", 1)[1]) for p in bolum.klasor.glob("*_sesli_*.mp4") if p.stem.rsplit("_", 1)[1].isdigit()), default=0)
            hedef, rapor = bolum.klasor / f"{bolum.film_id}_sesli_{no}.mp4", {}
            sahneler = bolum.film_sahneleri
            ok = self.srv.otomatik_film.klipleri_birlestir(
                parcalar, hedef, baglanti_turleri=[fc.baglanti_turu(sahneler[n - 1], n) for n in nolar], fps=bolum.fps,
                trim_mask=[fc.zincir_mi(sahneler[n - 1], n) and n - 1 in klipler for n in nolar], baslik_karti=senaryo.get("baslik_karti"),
                genislik=int(senaryo.get("genislik") or 640), yukseklik=int(senaryo.get("yukseklik") or 384),
                ses_esitle=bool(senaryo.get("ses_esitle", True)), rapor=rapor)
            if not ok or not hedef.is_file():
                raise SesHatasi(f"Sahneler seslendirildi ama birleştirilemedi. {rapor.get('hata') or 'FFmpeg hata verdi.'}")
            if self.iptal.is_set():
                series_voice_audio.sil(hedef)
                raise Durduruldu()
            self.durum["film"] = {"dosya": hedef.name, "no": no, "sure_sn": rapor.get("sure_sn"), "tarih": simdi(), "sahneler": kayit, "birlestirme": birlestirme}
            eski = hedef
        series_manager.set_episode_voiced(self.srv.SERIES_DIR, bolum.series_id, bolum.film_id, f"runs/{eski.relative_to(self.srv.RUNS_DIR).as_posix()}")
        self.yaz(durum="tamamlandi", asama=None, sahne=None, yuzde=100, mesaj=self._sonuc_mesaji(),
                 uyari=" ".join(f"Sahne {', '.join(map(str, sorted(nolar)))}: {not_[0].lower()}{not_[1:]}" for not_, nolar in self.uyarilar.items()))

    def _sonuc_mesaji(self) -> str:
        durumlar = [self.durum["sahneler"][str(n)]["durum"] for n in self.hedefler]
        sigmayan, hatali = durumlar.count("atlandi"), durumlar.count("hata")
        if not sigmayan and not hatali:
            return HAZIR
        neden = "replikler sığmadı" if not hatali else "nedeni sahnenin altında yazıyor"
        return f"Bölüm hazır, {sigmayan + hatali} sahne seslendirilmedi: {neden}."


# ---------------------------------------------------------------------------
# Başlatma ve durdurma
# ---------------------------------------------------------------------------
def _hedefler(bolum: Bolum, sahneler: Any) -> tuple[list[int], list[int] | None]:
    """(seslendirilecek sahneler, istekte verilen liste)"""
    istenen = None
    if sahneler is not None:
        if not isinstance(sahneler, list) or not all(isinstance(n, int) and not isinstance(n, bool) for n in sahneler):
            raise Uygunsuz("Seslendirilecek sahneler okunamadı. Sayfayı yenileyip yeniden deneyin.")
        yanlis = [n for n in sahneler if not 1 <= n <= len(bolum.sahneler)]
        if yanlis:
            raise Uygunsuz(f"Bu bölümde sahne {yanlis[0]} yok.", 404)
        istenen = sorted(set(sahneler)) or None
    filmde = bolum.filmdeki_klipler()
    disarida = [n for n in istenen or [] if n not in filmde]
    if disarida:
        raise Uygunsuz(f"Sahne {disarida[0]} bölümün filminde yok.")
    hedefler = [n for n in istenen or range(1, len(bolum.sahneler) + 1) if n in filmde and bolum.satirlar(n)]
    if not hedefler:
        raise Uygunsuz("Seçilen sahnelerde replik yok. Önce replik yazın." if istenen else "Bölümde replik yok. Önce sahnelere replik yazın.")
    return hedefler, istenen


def denetle(srv: Any, bolum: Bolum, hedefler: list[int], dudak: bool) -> None:
    """Uzun iş başlamadan bilinebilecek her engel."""
    for n in hedefler:
        for i, s in enumerate(bolum.satirlar(n), start=1):
            if not s["ad"]:
                raise Uygunsuz(f"Sahne {n}: {i}. repliğin karakteri seçilmedi.")
            if not s["ses"]:
                raise Uygunsuz(f"{s['ad']} için ses seçilmedi.")
            if not series_speech.soylenir_mi(s["replik"]["metin"], s["ses"].get("dil", "tr")):
                raise Uygunsuz(f"Sahne {n}: {i}. replikte seslendirilecek sözcük yok.")
    ortam = series_voice_store.ses_ortami(srv)
    if not ortam["hazir"]:
        raise Uygunsuz(ortam["neden"])
    for motor in {s["ses"]["motor"] for n in hedefler for s in bolum.satirlar(n)}:
        if not ortam["motorlar"][motor]["hazir"]:
            raise Uygunsuz(f"{series_voice_store.MODEL_ADI[motor]} kurulu değil. Karakterin ses modelini değiştirin.")
    if dudak and not series_voice_lips.dudak_ortami(srv)["hazir"]:
        raise Uygunsuz(series_voice_lips.KURULU_DEGIL)


def baslat(srv: Any, bolum: Bolum, sahneler: Any = None, dudak: bool = True, ortam: float = series_voice_state.VARSAYILAN_ORTAM) -> SeslendirmeIsi:
    engel = bolum.film_engeli()
    if engel:
        raise Uygunsuz(engel)
    hedefler, istenen = _hedefler(bolum, sahneler)
    dudak_gerek = dudak and any(bolum.ayar(n, True, ortam)[0] for n in hedefler)
    denetle(srv, bolum, hedefler, dudak_gerek)
    surec = srv.surec
    if surec.film_etkin_mi(bolum.film_id):
        raise surec.MesgulHatasi(surec.FILM_MESGUL)
    with _kilit:
        if bolum.film_id in ETKIN:
            raise surec.MesgulHatasi("Bu bölüm zaten seslendiriliyor.")
        is_ = SeslendirmeIsi(srv, bolum, hedefler, dudak, ortam, istenen)      # sahipsiz kalan eski süreci de kapatır
        if series_voice_lips.disarida_suren(srv):
            raise surec.MesgulHatasi(series_voice_lips.BASKA_IS)
        ETKIN[bolum.film_id] = is_
        try:
            if surec.mesgulken_calistir("dizi_sesi", bolum.ad, f"ses_{bolum.film_id}", is_.calis) is None:
                raise surec.MesgulHatasi(surec.mesgul_mesaji())
        except BaseException:
            ETKIN.pop(bolum.film_id, None)
            raise
    is_.basladi.wait(10)
    return is_


def iptal_et(film_id: str | None = None) -> int:
    """Süren seslendirmeyi durdurur; film_id verilmezse ses denemeleriyle birlikte hepsini. Durdurulan iş sayısı."""
    isaretler = [i.iptal for f, i in list(ETKIN.items()) if film_id in (None, f)] + (list(DENEMELER) if film_id is None else [])
    for isaret in isaretler:
        isaret.set()
    return len(isaretler)


def dizide_suren(series_id: str, bolum_no: int | None = None) -> bool:
    """Dizinin (bölüm verilirse o bölümün) seslendirmesi sürüyor mu?"""
    return any(i.bolum.series_id == series_id and bolum_no in (None, i.bolum.no) for i in list(ETKIN.values()))
