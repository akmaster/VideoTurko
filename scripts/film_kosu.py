#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
film_kosu.py: bir film uzerinde calisan isin ortak adimlari: sahnenin girdisini kurma, hazir cekim bulma,
sahneyi cekme, klipleri birlestirme.
The steps every job on a film shares: scene input, ready takes, rendering, joining.

otomatik_film.py (filmi bastan ya da kaldigi yerden uretme) ve film_islemleri.py (biten filmde degisiklik)
ayni sinifi kullanir. Yalniz standart kutuphane + FFmpeg.
"""

import errno
import inspect
import random
import shutil
import time
from pathlib import Path

import film_cekimler as fc
import sahne_cekim
import sahne_onbellek as so
from film_birlestir import log_yaz

EN_BUYUK_TOHUM = 2**31 - 1
EN_AZ_BOS_YER = 200 * 1024 * 1024  # bir sahnenin videosu, gunlukleri ve ara dosyalari icin


def rastgele_tohum(haric: int | None = None) -> int:
    while True:
        t = random.randint(1, EN_BUYUK_TOHUM)
        if t != haric:
            return t


def rel_kok(p: Path, kok: Path) -> str:
    """Yolu koke gore yazar; farkli surucudeyse tam yol."""
    try:
        return str(p.relative_to(kok))
    except ValueError:
        return str(p)


def hata_nedeni(e: BaseException, sonra: str = "yeniden deneyin") -> tuple[str, str]:
    """Beklenmeyen hata icin kullaniciya (neden, ne yapmali) cumleleri. Ayrintiyi cagiran gunluge yazar.

    sonra: engel kalkinca yapilacak is.
    """
    if isinstance(e, OSError):
        win = getattr(e, "winerror", None)
        if e.errno == errno.ENOSPC or win in (39, 112):
            return "Diskte yer kalmadı.", f"Yer açıp {sonra}."
        if e.errno == errno.ENAMETOOLONG or win == 206:
            return "Klasör yolu çok uzun.", "VideoTurko klasörünü C:\\VideoTurko gibi kısa bir yola taşıyın."
        if isinstance(e, PermissionError):
            return "Bir dosya başka bir programda açık.", f"Videoyu oynatan ya da klasörü tarayan programı kapatıp {sonra}."
    return "Beklenmeyen bir sorun çıktı.", f"{sonra[0].upper()}{sonra[1:]}; yinelenirse günlüğe bakın."


def durum_guncelle(durum_dosyasi: Path, veri: dict) -> bool:
    """film_durum.json dosyasini gecici dosya uzerinden atomik olarak gunceller. Yazilamamasi uretimi durdurmaz."""
    try:
        so.json_yaz(durum_dosyasi, veri)
        return True
    except OSError as e:
        log_yaz(f"Durum dosyasi yazilamadi: {e}", "UYARI")
        return False


def _dolu(yol: Path) -> bool:
    return yol.is_file() and yol.stat().st_size > 0


def birlestir_cagir(islev, klipler: list[Path], cikti: Path, **secenekler) -> bool:
    """klipleri_birlestir'i, imzasinda olmayan secenekleri atlayarak cagirir."""
    try:
        parametreler = inspect.signature(islev).parameters.values()
    except (TypeError, ValueError):
        parametreler = ()
    if parametreler and not any(p.kind is p.VAR_KEYWORD for p in parametreler):
        adlar = {p.name for p in parametreler}
        secenekler = {a: d for a, d in secenekler.items() if a in adlar}
    return bool(islev(klipler, cikti, **secenekler))


def planla(senaryo: dict, film_koku: Path, kok: Path, onceki_film: Path | None = None) -> list[dict]:
    """Bu senaryo baslatilsa hangi sahne hazir, hangisi cekilecek? Hicbir sey baslatmaz.

    Donen: [{"sahne", "hazir", "neden"}]. neden: hazir | yok | kapi | bozuk | kapali | rastgele | onceki_sahne ya da
    degisen girdi (istem, tohum, sure, boyut, ilk_kare, model). onceki_film: istem degisikligi bu filme gore soylenir.
    """
    kimlik = so.motor_kimligi(kok)
    kunyeler = so.kunyeleri_tara(film_koku)
    sonuc: list[dict] = []
    devir: Path | None = None  # onceki sahnenin son karesi; onceki sahne cekilecekse bilinmez
    for no, sahne in enumerate(senaryo.get("sahneler") or [], start=1):
        zincir = fc.zincir_mi(sahne, no)
        kendi = fc.kendi_ilk_karesi(sahne)
        tohum = fc.sahne_tohumu(senaryo, sahne)
        girdi = so.girdi_hazirla(
            str(sahne.get("istem") or ""), tohum, fc.sahne_karesi(sahne, no), int(senaryo.get("genislik", 640)),
            int(senaryo.get("yukseklik", 384)), int(senaryo.get("fps", 24)), bool(senaryo.get("tek_asama", True)),
            ilk_kare=devir if zincir else kendi or None, son_kare=fc.kendi_son_karesi(sahne) or None, kimlik=kimlik,
        )
        belirsiz = zincir and devir is None
        klasor = None
        if not senaryo.get("onbellek", True):
            neden = "kapali"
        elif tohum < 0:
            neden = "rastgele"
        else:
            neden = "yok"
            if belirsiz:
                girdi.pop("ilk_kare_sha256")
            else:
                klasor, neden = so.hazir_cekim_bul(film_koku, so.anahtar(girdi), kunyeler)
            if neden == "yok":
                adaylar = [k for _, k in kunyeler if k.get("istem") == girdi["istem"]]
                onceki = fc.etkin_kunye(onceki_film, no) if onceki_film else None
                fark = min((so.farklar(k, girdi) for k in adaylar + ([onceki] if onceki else [])), key=len, default=None)
                if fark:
                    neden = "onceki_sahne" if fark[0] == "ilk_kare" and zincir else fark[0]
                elif fark is not None and belirsiz:
                    neden = "onceki_sahne"
        kareler = sorted(klasor.glob("devir_kare_*.png")) if klasor else []
        devir = kareler[0] if kareler else None
        sonuc.append({"sahne": no, "hazir": klasor is not None, "neden": neden})
    return sonuc


class FilmKosusu:
    """Bir filmin senaryosu, durum dosyasi ve uretim ayarlari. Butun cekimler ve birlestirmeler buradan gecer."""

    def __init__(self, film_dir: Path, senaryo: dict, durum: dict, *, kok: Path, son_kare_cikar, klipleri_birlestir,
                 tek_asama: bool | None = None):
        self.film_dir = film_dir
        self.senaryo = senaryo
        self.sahneler = senaryo.get("sahneler") or []
        self.durum = durum
        self.kok = kok
        self.genislik = int(senaryo.get("genislik", 640))
        self.yukseklik = int(senaryo.get("yukseklik", 384))
        self.fps = int(senaryo.get("fps", 24))
        self.tek_asama = bool(senaryo.get("tek_asama", True)) if tek_asama is None else tek_asama
        self.onbellek = bool(senaryo.get("onbellek", True))
        self.birlestirme_hatasi = self.birlestirme_cozumu = ""
        self._son_kare_cikar = son_kare_cikar
        self._klipleri_birlestir = klipleri_birlestir
        self.kimlik = so.motor_kimligi(kok)

    # --- durum ---------------------------------------------------------------
    def yaz(self, **alanlar) -> bool:
        self.durum.update(alanlar)
        return durum_guncelle(self.film_dir / "film_durum.json", self.durum)

    def senaryoyu_yaz(self) -> None:
        so.json_yaz(self.film_dir / "senaryo.json", self.senaryo)

    def dur_mu(self) -> bool:
        return (self.kok / "DUR").exists() or (self.film_dir / "DUR").exists()

    # --- girdi ---------------------------------------------------------------
    def devir_karesi(self, no: int, klasor: Path | None = None) -> Path | None:
        """Sahnenin son karesi. Dosyasi yoksa videodan cikarilir; o da olmazsa None."""
        klasor = klasor or fc.sahne_klasoru(self.film_dir, no)
        kare = klasor / f"devir_kare_{no}.png"
        if not _dolu(kare) and (klasor / "video.avi").is_file():
            gecici = klasor / f".devir_kare_{no}.png"  # yarim yazilan goruntu son kare sanilmasin
            if self._son_kare_cikar(klasor / "video.avi", gecici) and _dolu(gecici):
                fc.yerine_koy(gecici, kare)
                kunye, ozet = so.kunye_oku(klasor), so.dosya_ozeti(kare)
                if kunye and kunye.get("devir_kare_sha256") != ozet:
                    so.kunyeye_ekle(klasor, devir_kare_sha256=ozet)
            else:
                gecici.unlink(missing_ok=True)
        return kare if _dolu(kare) else None

    def _kendi_karesi(self, no: int, yol: str, ad: str) -> Path | None:
        """Sahneye secilmis goruntu; dosyasi tasinmis ya da silinmisse cekimle birlikte saklanan kopyasi."""
        if Path(yol).is_file():
            return Path(yol).resolve()
        return next(iter(sorted(fc.sahne_klasoru(self.film_dir, no).glob(f"{ad}.*"))), None)

    def ilk_kare(self, no: int, degisen: dict[int, Path] | None = None) -> Path | None:
        """Sahnenin baslayacagi goruntu: kendi ilk karesi ya da zincirde onceki sahnenin son karesi."""
        sahne = self.sahneler[no - 1]
        if fc.kendi_ilk_karesi(sahne):
            return self._kendi_karesi(no, fc.kendi_ilk_karesi(sahne), "ilk_kare")
        return self.devir_karesi(no - 1, (degisen or {}).get(no - 1)) if fc.zincir_mi(sahne, no) else None

    def son_kare(self, no: int) -> Path | None:
        kendi = fc.kendi_son_karesi(self.sahneler[no - 1])
        return self._kendi_karesi(no, kendi, "son_kare") if kendi else None

    def girdi(self, no: int, istem: str, tohum: int, ilk: Path | None, son: Path | None) -> dict:
        return so.girdi_hazirla(
            istem, tohum, fc.sahne_karesi(self.sahneler[no - 1], no), self.genislik, self.yukseklik, self.fps,
            self.tek_asama, ilk_kare=ilk, son_kare=son, kimlik=self.kimlik,
        )

    def _eksik_goruntu(self, no: int, ilk: Path | None, son: Path | None) -> dict | None:
        """Baslangic ya da bitis goruntusu gereken sahnede dosya yoksa teshis: dakikalarca yanlis video cekilmesin."""
        sahne = self.sahneler[no - 1]
        if fc.zincir_mi(sahne, no) and ilk is None:
            return {
                "tur": "DEVIR_KARESI",
                "aciklama": f"Sahne {no - 1} videosunun son karesi alınamadı, sahne {no} oradan başlayamıyor.",
                "cozum": "FFmpeg kurulu değilse kurun; kuruluysa önceki sahneyi yeniden çekin.",
            }
        for ne, yol, kare in (("ilk", fc.kendi_ilk_karesi(sahne), ilk), ("son", fc.kendi_son_karesi(sahne), son)):
            if yol and kare is None:
                return {
                    "tur": "GORSEL_YOK",
                    "aciklama": f"Sahne {no} için seçilen {ne} karenin dosyası bulunamadı ({Path(yol).name}).",
                    "cozum": "Görseli yeniden ekleyin ya da sahneden çıkarın.",
                }
        return None

    def _yer_yok(self) -> dict | None:
        """Disk doluysa teshis: motor dakikalarca calisip videoyu yazamadan durmasin."""
        try:
            bos = shutil.disk_usage(self.film_dir).free
        except OSError:
            return None
        if bos >= EN_AZ_BOS_YER:
            return None
        return {"tur": "DISK_DOLU", "aciklama": f"Diskte yer kalmadı, yalnız {bos // 2**20} MB boş.",
                "cozum": "En az 1 GB yer açıp yeniden deneyin."}

    # --- hazir cekim ---------------------------------------------------------
    def hazir_mi(self, no: int, girdi: dict) -> bool:
        """Bu filmin bu sahnesi ayni girdiyle zaten cekilmis mi? (yarida kalan filmi surdurme)"""
        klasor = fc.sahne_klasoru(self.film_dir, no)
        kunye = fc.etkin_kunye(self.film_dir, no, self.senaryo)
        if not kunye:
            return False
        kabul = girdi["ilk_kare_sha256"] in (kunye.get("kabul_ilk_kareler") or [])
        if kunye.get("eski"):
            # Kunyeden once cekilmis klip: yalniz istemi belli. Istem dosyasi yoksa eskisi gibi hazir sayilir.
            onceki = fc.etkin_kunye(self.film_dir, no - 1, self.senaryo) if fc.zincir_mi(self.sahneler[no - 1], no) else None
            istem_ayni = not (klasor / "istem.txt").is_file() or kunye["istem"].strip() == girdi["istem"].strip()
            hazir = istem_ayni and (kabul or not fc.gecis_kopuk(onceki, kunye))
        else:
            girdi = {**girdi}
            if kabul:
                girdi["ilk_kare_sha256"] = kunye.get("ilk_kare_sha256")
            if kunye.get("uc_kilitli") and girdi["son_kare_sha256"] is None:
                girdi["son_kare_sha256"] = kunye.get("son_kare_sha256")
            hazir = so.ayni_istek(kunye, girdi)
        return hazir and so.klip_saglam(klasor / "video.avi", kunye)

    def sakli_cekim(self, no: int, girdi: dict) -> tuple[int, Path] | None:
        """Bu sahnenin saklanan cekimleri arasinda ayni girdiyle cekilmis olan. Yarida kalan "bagli" yeniden
        cekim, ayni tohumla yeniden istenince biten sahneleri bir daha cekmez."""
        aranan = so.anahtar(girdi)
        for c in fc.cekimleri_listele(self.film_dir, no, self.senaryo):
            if not c["etkin"] and aranan in (c.get("anahtarlar") or []) and not so.kapidan_kaldi(c) \
                    and so.klip_saglam(c["klasor"] / "video.avi", c):
                return c["no"], c["klasor"]
        return None

    def onbellekten_al(self, no: int, girdi: dict, hedef: Path, cekim_no: int) -> dict | None:
        """Ayni girdiyle cekilmis saglam bir cekim varsa hedefe kopyalar, kunyesini dondurur."""
        if not self.onbellek:
            return None
        kaynak, _neden = so.hazir_cekim_bul(self.film_dir.parent, so.anahtar(girdi))
        if kaynak is None:
            return None
        kunye = so.hazir_cekimi_kopyala(kaynak, hedef, cekim_no, no, fc.baglanti_turu(self.sahneler[no - 1], no))
        if kunye:
            self.devir_karesi(no, hedef)
        return kunye

    # --- cekim ---------------------------------------------------------------
    def cek(self, no: int, girdi: dict, ilk: Path | None, son: Path | None, hedef: Path, cekim_no: int
            ) -> tuple[sahne_cekim.CekimSonucu, dict | None]:
        """Sahneyi hedef klasorune ceker; basariliysa son karesini cikarir ve kunyesini yazar."""
        eksik = self._eksik_goruntu(no, ilk, son) or self._yer_yok()
        if eksik:
            return sahne_cekim.CekimSonucu("hata", teshis=eksik), None
        self.yaz(asama=f"sahne_{no}_uretiliyor", sahne_basladi=round(time.time(), 1), cekim_klasoru=rel_kok(hedef, self.kok),
                 adim=0, segment=0, blok_adi="", hiz="", eta="", log_tail=[])
        ilk, son = self._girdi_karelerini_sakla(hedef, ilk, son)
        (hedef / f"devir_kare_{no}.png").unlink(missing_ok=True)  # onceki denemeden kaldiysa yeni videonun degil
        sonuc = sahne_cekim.cek(
            hedef, kok=self.kok, istem=girdi["istem"], tohum=girdi["tohum"], kare=girdi["kare"],
            genislik=self.genislik, yukseklik=self.yukseklik, fps=self.fps, tek_asama=self.tek_asama,
            ilk_kare=ilk, son_kare=son, dur_mu=self.dur_mu,
            ilerleme=lambda info: self.yaz(**info),
            kurtarma=lambda: self.yaz(asama=f"sahne_{no}_guvenli_kurtarma_devrede"),
        )
        self.durum.update({"sahne_basladi": None, "cekim_klasoru": None})
        if sonuc.durum != "tamam":
            return sonuc, None
        self.yaz(asama=f"sahne_{no}_son_kare_cikarma")
        if self.devir_karesi(no, hedef) is None:
            log_yaz(f"Sahne {no} son karesi cikarilamadi.", "UYARI")
        kunye = so.kunye_yaz(
            hedef, cekim_no, girdi, baglanti=fc.baglanti_turu(self.sahneler[no - 1], no), sure_sn=sonuc.sure_sn,
            kapi=sonuc.kapi, devir_kare=hedef / f"devir_kare_{no}.png", asama=sonuc.asama, kok=self.kok,
        )
        return sonuc, kunye

    @staticmethod
    def _girdi_karelerini_sakla(hedef: Path, ilk: Path | None, son: Path | None) -> tuple[Path | None, Path | None]:
        """Cekimin basladigi ve bittigi goruntuyu cekimle birlikte saklar: onceki sahne sonradan degisse de durur."""
        hedef.mkdir(parents=True, exist_ok=True)
        sonuc = []
        for ad, kare in (("ilk_kare", ilk), ("son_kare", son)):
            for eski in hedef.glob(f"{ad}.*"):
                if kare is None or eski.resolve() != kare.resolve():
                    eski.unlink(missing_ok=True)
            if kare is not None:
                kopya = hedef / f"{ad}{kare.suffix.lower() or '.png'}"
                if kopya.resolve() != kare.resolve():
                    shutil.copyfile(kare, kopya)
                kare = kopya
            sonuc.append(kare)
        return sonuc[0], sonuc[1]

    # --- birlestirme ---------------------------------------------------------
    def birlestir(self, cikti: Path, degisen: dict[int, Path] | None = None, son_sahne: int | None = None) -> dict | None:
        """Filmdeki klipleri cikti dosyasinda birlestirir: {"sahneler", "net_sure_sn", "rapor"}.

        Olmazsa None doner; nedeni birlestirme_hatasi'nda, ne yapilacagi birlestirme_cozumu'ndedir. Bozuk klip
        atlanmaz: film sessizce kisalmasin.
        """
        degisen = degisen or {}
        son = son_sahne or len(self.sahneler)
        klipler = fc.film_klipleri(self.film_dir, son, degisen)
        bozuk = [n for n in range(1, son + 1) if n not in klipler
                 and ((degisen.get(n) or fc.sahne_klasoru(self.film_dir, n)) / "video.avi").is_file()]
        if bozuk or not klipler:
            self.birlestirme_hatasi, self.birlestirme_cozumu = (
                (f"Sahne {bozuk[0]} videosu bozuk.", "O sahneyi yeniden çekin.") if bozuk
                else ("Hazır sahne yok.", "Önce sahneleri üretin."))
            return None
        nolar = sorted(klipler)
        # Zincirin ilk karesi onceki klibin son karesiyle ayni; filmde iki kez gorunmesin.
        kirp = [fc.zincir_mi(self.sahneler[n - 1], n) and n - 1 in klipler for n in nolar]
        rapor: dict = {}
        ok = birlestir_cagir(
            self._klipleri_birlestir, [klipler[n] for n in nolar], cikti,
            baglanti_turleri=[fc.baglanti_turu(self.sahneler[n - 1], n) for n in nolar], fps=self.fps, trim_mask=kirp,
            baslik_karti=self.senaryo.get("baslik_karti"), genislik=self.genislik, yukseklik=self.yukseklik,
            ses_esitle=bool(self.senaryo.get("ses_esitle", True)), rapor=rapor,
        )
        if not ok or not cikti.is_file() or cikti.stat().st_size == 0:
            self.birlestirme_hatasi = str(rapor.get("hata") or "FFmpeg dosyayı yazamadı.")
            self.birlestirme_cozumu = (
                "Kurduktan sonra VideoTurko'yu yeniden açın. Komut: winget install Gyan.FFmpeg"
                if "FFmpeg bulunamadı" in self.birlestirme_hatasi else "Diskte yer olduğunu denetleyip yeniden deneyin.")
            return None
        kare = sum(fc.sahne_karesi(self.sahneler[n - 1], n) for n in nolar) - sum(kirp)
        return {"sahneler": nolar, "net_sure_sn": float(rapor.get("sure_sn") or kare / self.fps), "rapor": rapor or None}
