#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
film_islemleri.py: biten filmde degisiklik. Sahneyi yeniden cekme, saklanan cekimi filme alma, onceki surume
donme, yeniden birlestirme.
Changes to a finished film: retake a scene, put a stored take into the film, go back to a version, join again.

Degismez kural: filmdeki cekimler ve birlesik dosya, yerine gececek HER SEY hazir olana kadar yerinde kalir.
Yeni cekimler sahne_N/cekimler/<no>/ altinda, yeni film surumler/ altinda hazirlanir, sonra birlikte yer
degistirilir. Is film_isi.json gunlugune yazilir: Studio tam yer degistirirken kapanirsa kurtar() isi sonuna
goturur, daha once kapanirsa film eski haliyle kalir.
Yalniz standart kutuphane + FFmpeg.
"""

import itertools
import threading
import time
from pathlib import Path

import film_cekimler as fc
import sahne_onbellek as so
from film_birlestir import log_yaz
from film_kosu import FilmKosusu, hata_nedeni, rel_kok

ISLEM_ADI = "film_isi.json"
KAPSAMLAR = ("yalniz", "bagli", "uc_kilitli")
ETKIN_DURUMLAR = ("calisiyor", "birlestiriliyor", "onay_bekliyor")

# Is basarisiz olunca filmin eski durumuna donmesi icin saklanan alanlar.
_DURUM_ALANLARI = ("durum", "asama", "aktif_sahne", "hata", "hata_turu", "hata_aciklama", "hata_cozum", "uyari",
                   "bitis_zamani")
_TEMIZ = {"hata": None, "hata_turu": None, "hata_aciklama": None, "hata_cozum": None, "uyari": None}

# Yer degistirirken cikan engel kalkinca (hata_nedeni'nin "sonra"si): isi kurtar() tamamlar.
_KENDILIGINDEN = "biraz bekleyin, değişiklik kendiliğinden tamamlanır"

_kurtarma_kilidi = threading.Lock()


def hedef_sahneler(film_dir: Path, senaryo: dict, sahne: int, kapsam: str) -> list[int]:
    """Yeniden cekimin dokunacagi sahneler: kendisi ve "bagli" ise ardindan kesintisiz gelen zincir."""
    if kapsam != "bagli":
        return [sahne]
    return [sahne, *itertools.takewhile(lambda n: fc.etkin_kunye(film_dir, n, senaryo), fc.bagli_sahneler(senaryo, sahne))]


def kilit_karesi(film_dir: Path, no: int, senaryo: dict | None = None) -> Path | None:
    """Sonraki zincir sahnesinin basladigi goruntu; "ucu kilitli" cekim bu karede biter."""
    for kare in sorted(fc.sahne_klasoru(film_dir, no + 1).glob("ilk_kare.*")):
        return kare
    # Kunyeden once cekilmis film: sonraki sahne, bu sahnenin o gunku cekiminin son karesinden baslamisti.
    for c in sorted(fc.cekimleri_listele(film_dir, no, senaryo), key=lambda c: (not c.get("eski"), not c["etkin"])):
        kare = c["klasor"] / f"devir_kare_{no}.png"
        if kare.is_file():
            return kare
    return None


# ---------------------------------------------------------------------------
# Isler
# ---------------------------------------------------------------------------
def _kosu_ac(film_dir: Path, *, kok: Path, son_kare_cikar, klipleri_birlestir) -> FilmKosusu:
    kurtar(film_dir, kok=kok)
    senaryo = so.json_oku(film_dir / "senaryo.json")
    if not senaryo or not senaryo.get("sahneler"):
        raise FileNotFoundError("Filmin senaryosu okunamadı.")
    durum = so.json_oku(film_dir / "film_durum.json") or {"film_id": film_dir.name, "baslik": senaryo.get("baslik", "")}
    return FilmKosusu(film_dir, senaryo, durum, kok=kok, son_kare_cikar=son_kare_cikar,
                      klipleri_birlestir=klipleri_birlestir)


# Her is iki adimdir: islev isi hazirlar (denetler, gunluge ve film_durum.json'a yazar) ve calistirilacak islevi
# dondurur. Studio boylece istegi yanitlamadan once durumu yazar, uzun kismi arka planda calistirir.
# araclar: kok, son_kare_cikar, klipleri_birlestir. Calisan islev film_durum.json'daki "son_islem" sozlugunu dondurur;
# "sonuc": tamam | korundu (yeni cekim denetimden gecmedi, film degismedi) | hata | durduruldu.
def yeniden_cek(film_dir: Path, sahne: int, tohum: int, istem: str, kapsam: str, **araclar):
    """Sahneyi (kapsam "bagli" ise ardindan gelen zincirle) yeniden ceker ve filmi birlestirir."""
    kosu = _kosu_ac(film_dir, **araclar)
    islem = {"tur": "yeniden_cek", "sahne": sahne, "kapsam": kapsam, "tohum": tohum, "istem": istem,
             "hedefler": hedef_sahneler(film_dir, kosu.senaryo, sahne, kapsam), "biten": 0}
    return _hazirla(kosu, islem, lambda: _yeniden_cek(kosu, islem))


def cekim_sec(film_dir: Path, sahne: int, cekim: int, **araclar):
    """Saklanan cekimi filme alir ve filmi yeniden birlestirir. Ekran karti kullanmaz."""
    kosu = _kosu_ac(film_dir, **araclar)
    klasor = fc.sahne_klasoru(film_dir, sahne) / fc.CEKIM_KLASORU / str(cekim)
    kunye = so.kunye_oku(klasor)
    if not kunye:
        raise FileNotFoundError(f"Sahne {sahne}, çekim {cekim} bulunamadı.")
    islem = {"tur": "cekim_sec", "sahne": sahne, "cekim": cekim, "hedefler": [sahne], "biten": 0}
    return _hazirla(kosu, islem, lambda: _uygula(kosu, islem, {sahne: cekim}, {sahne: klasor}, {sahne: _girdisi(kunye)}))


def surum_sec(film_dir: Path, surum: int, **araclar):
    """Onceki surume doner: o gunku birlesik dosya ve onu olusturan cekimler geri gelir. Ekran karti kullanmaz."""
    kosu = _kosu_ac(film_dir, **araclar)
    kayit = next((s for s in fc.surumleri_listele(film_dir) if s["no"] == surum and not s["etkin"]), None)
    if not kayit:
        raise FileNotFoundError(f"Sürüm {surum} bulunamadı.")
    yeni_no = surum_farki(film_dir, kosu.senaryo, kayit)[0]
    girdiler = {n: _girdisi(so.kunye_oku(fc.sahne_klasoru(film_dir, n) / fc.CEKIM_KLASORU / str(no))) for n, no in yeni_no.items()}
    islem = {"tur": "surum_sec", "sahne": None, "surum": surum, "hedefler": [], "biten": 0}
    film = {"net_sure_sn": kayit.get("sure_sn") or kosu.durum.get("net_sure_sn"), "rapor": kayit.get("rapor")}
    return _hazirla(kosu, islem, lambda: _degistir(kosu, islem, yeni_no, girdiler, film))


def surum_farki(film_dir: Path, senaryo: dict, kayit: dict) -> tuple[dict[int, int], bool]:
    """Surume donunce degisecek cekimler (sahne -> cekim) ve surumun butun cekimleri biliniyor mu."""
    degisecek, tam = {}, bool(kayit.get("cekimler"))
    for n, no in ((int(n), no) for n, no in (kayit.get("cekimler") or {}).items()):
        if no and no != (fc.etkin_kunye(film_dir, n, senaryo) or {}).get("no"):
            klasor = fc.sahne_klasoru(film_dir, n) / fc.CEKIM_KLASORU / str(no)
            if so.kunye_oku(klasor) and so.klip_saglam(klasor / "video.avi"):
                degisecek[n] = no
            else:
                tam = False
    return degisecek, tam


def _girdisi(kunye: dict) -> dict:
    return {"istem": kunye["istem"], "tohum": kunye["tohum"]}


def yeniden_birlestir(film_dir: Path, ses_esitle: bool, **araclar):
    """Filmi var olan cekimlerden yeniden birlestirir. Ekran karti kullanmaz."""
    kosu = _kosu_ac(film_dir, **araclar)
    kosu.senaryo["ses_esitle"] = bool(ses_esitle)
    islem = {"tur": "birlestir", "sahne": None, "hedefler": [], "biten": 0}
    return _hazirla(kosu, islem, lambda: _uygula(kosu, islem, {}, {}, {}))


def _hazirla(kosu: FilmKosusu, islem: dict, islev):
    islem.update({"asama": "hazirlaniyor", "onceki": {a: kosu.durum.get(a) for a in _DURUM_ALANLARI}})
    so.json_yaz(kosu.film_dir / ISLEM_ADI, islem)
    kosu.yaz(durum="calisiyor", asama="hazirlaniyor" if islem["tur"] == "yeniden_cek" else "birlestiriliyor",
             aktif_sahne=(islem["hedefler"] or [kosu.durum.get("aktif_sahne")])[0],
             yeniden_cekim=_ozet(islem), son_islem=None, sahne_basladi=None, cekim_klasoru=None, **_TEMIZ)
    return lambda: _calistir(kosu, islem, islev)


def _calistir(kosu: FilmKosusu, islem: dict, islev) -> dict:
    """Beklenmeyen hatada (disk dolu, dosya kilitli) film eski haliyle kalir ya da degisiklik sonra tamamlanir."""
    try:
        return islev()
    except Exception as e:
        log_yaz(f"Beklenmeyen hata: {type(e).__name__}: {e}", "HATA")
        yeni_no = {int(n): no for n, no in (islem.get("cekimler") or {}).items()}
        if islem["asama"] == "uygulaniyor":  # gunluk duruyor: yer degistirmeyi kurtar() tamamlar
            neden, cozum = hata_nedeni(e, _KENDILIGINDEN)
            son = _son_islem(islem, "yarida_kaldi", yeni_no, f"Değişiklik yarım kaldı. {neden}", cozum, "YARIM_DEGISIM")
            kosu.yaz(**islem["onceki"], yeniden_cekim=None, son_islem=son)
            return son
        neden, cozum = hata_nedeni(e)
        return _birak(kosu, islem, "hata", yeni_no, "GENEL_HATA",
                      f"İşlem tamamlanamadı. {neden} Film eski hâliyle duruyor.{_saklananlar(yeni_no)}", cozum)


def _yeniden_cek(kosu: FilmKosusu, islem: dict) -> dict:
    film_dir, sahne = kosu.film_dir, islem["sahne"]
    degisen: dict[int, Path] = {}
    yeni_no: dict[int, int] = {}
    uyari = None
    for sira, n in enumerate(islem["hedefler"], start=1):
        if kosu.dur_mu():
            return _yarim(kosu, islem, "durduruldu", yeni_no)
        kosu.yaz(aktif_sahne=n, asama=f"sahne_{n}_hazirlaniyor")
        etkin = fc.etkin_kunye(film_dir, n, kosu.senaryo)
        kilitli = n == sahne and islem["kapsam"] == "uc_kilitli"
        ilk = kosu.ilk_kare(n, degisen)
        son = kilit_karesi(film_dir, n, kosu.senaryo) if kilitli else kosu.son_kare(n)
        kaynak = islem if n == sahne else etkin
        girdi = kosu.girdi(n, kaynak["istem"], int(kaynak["tohum"]), ilk, son)
        if n == sahne or not so.ayni_istek(etkin, girdi):
            no, klasor = kosu.sakli_cekim(n, girdi) or (0, None)
            if klasor is None:
                no, klasor = fc.yeni_cekim_klasoru(film_dir, n, kosu.senaryo)
                if not kosu.onbellekten_al(n, girdi, klasor, no):
                    log_yaz(f"Sahne {n} yeniden cekiliyor (cekim {no}, tohum {girdi['tohum']}).", "ADIM")
                    sonuc, kunye = kosu.cek(n, girdi, ilk, son, klasor, no)
                    if sonuc.durum != "tamam":
                        return _yarim(kosu, islem, sonuc.durum, yeni_no, n, sonuc.teshis)
                    if so.kapidan_kaldi(kunye) and not so.kapidan_kaldi(etkin):
                        # Bozuk olabilecek goruntu, denetimden gecmis cekimin yerine kendiliginden gecmez.
                        return _yarim(kosu, islem, "korundu", {**yeni_no, n: no}, n, sonuc.teshis)
                    uyari = uyari or (sonuc.teshis or {}).get("aciklama")
            if kilitli:
                so.kunyeye_ekle(klasor, uc_kilitli=True)
            yeni_no[n], degisen[n] = no, klasor
            islem["cekimler"] = {str(k): v for k, v in yeni_no.items()}
            so.json_yaz(film_dir / ISLEM_ADI, islem)
        islem["biten"] = sira
        kosu.yaz(yeniden_cekim=_ozet(islem))
    return _uygula(kosu, islem, yeni_no, degisen, {sahne: _girdisi(islem)}, uyari)


def _yarim(kosu: FilmKosusu, islem: dict, sonuc: str, yeni_no: dict[int, int], no: int | None = None,
           teshis: dict | None = None) -> dict:
    """Yeniden cekim filme girmeden bitti. Biten yeni cekimler saklanir, istenirse sonradan filme alinir."""
    teshis = teshis or {}
    if sonuc == "durduruldu":
        mesaj, cozum = "Yeniden çekim durduruldu. Film eski hâliyle duruyor.", ""
    elif sonuc == "korundu":
        mesaj = f"Sahne {no}, çekim {yeni_no[no]} görüntü denetiminden geçmedi. Filmdeki çekim değişmedi."
        cozum = "Yeni çekimi izleyin; beğenirseniz filme alın, beğenmezseniz yeniden çekin."
    else:
        mesaj = f"Sahne {no} yeniden çekilemedi. {teshis.get('aciklama', '')} Film eski hâliyle duruyor."
        cozum = teshis.get("cozum", "")
    mesaj += _saklananlar([n for n in yeni_no if n != no])
    return _birak(kosu, islem, sonuc, yeni_no, teshis.get("tur"), mesaj, cozum)


def _saklananlar(sahneler) -> str:
    return " Biten yeni çekimler saklandı: " + ", ".join(f"sahne {n}" for n in sahneler) + "." if sahneler else ""


def _birak(kosu: FilmKosusu, islem: dict, sonuc: str, yeni_no: dict[int, int], tur: str | None, mesaj: str,
           cozum: str) -> dict:
    """Filme dokunmadan bitirir."""
    log_yaz(mesaj, "HATA" if sonuc == "hata" else "UYARI")
    son = _son_islem(islem, sonuc, yeni_no, mesaj, cozum, tur)
    _yeni_filmi_sil(kosu.film_dir)  # once: disk doluysa durum yazilabilsin
    if kosu.yaz(**islem["onceki"], yeniden_cekim=None, son_islem=son):
        (kosu.film_dir / ISLEM_ADI).unlink(missing_ok=True)
    return son  # durum yazilamadiysa gunluk kalir, filmin eski durumunu kurtar() ondan geri koyar


def _yeni_filmi_sil(film_dir: Path) -> None:
    try:
        (film_dir / fc.SURUM_KLASORU / "_yeni.mp4").unlink(missing_ok=True)
    except OSError:
        pass


def _uygula(kosu: FilmKosusu, islem: dict, yeni_no: dict[int, int], degisen: dict[int, Path],
            girdiler: dict[int, dict], uyari: str | None = None) -> dict:
    """Yeni cekimlerle filmi birlestirir; hazir olunca cekimleri ve filmi birlikte degistirir."""
    film_dir = kosu.film_dir
    toplam = len(kosu.sahneler)
    tamam = len(fc.film_klipleri(film_dir, toplam, degisen)) == toplam
    bilgi = None
    # Yarim filmde (sonraki sahneleri henuz cekilmemis) yalniz cekim degisir.
    if tamam or fc.film_yolu(film_dir).is_file() or islem["tur"] == "birlestir":
        kosu.yaz(asama="birlestiriliyor")
        surum = fc.surum_yolu(film_dir)
        surum.unlink(missing_ok=True)
        bilgi = kosu.birlestir(surum, degisen)
        if bilgi is None:
            sakli = " Yeni çekim saklandı." if islem["tur"] == "yeniden_cek" else ""
            return _birak(kosu, islem, "hata", yeni_no, "BIRLESTIRME",
                          f"Sahneler birleştirilemedi. {kosu.birlestirme_hatasi} Film eski hâliyle duruyor.{sakli}",
                          kosu.birlestirme_cozumu)
    return _degistir(kosu, islem, yeni_no, girdiler, bilgi, uyari)


def _degistir(kosu: FilmKosusu, islem: dict, yeni_no: dict[int, int], girdiler: dict[int, dict], film: dict | None,
              uyari: str | None = None) -> dict:
    """Her sey hazir: degisikligi once gunluge yazar, sonra yerine koyar.

    girdiler: senaryoda degisecek sahnelerin istemi ve tohumu. film: yeni birlesik filmin bilgisi, degismiyorsa None.
    """
    fc.degisebilmeli(kosu.film_dir, list(yeni_no), film is not None)
    yazilan = {
        **islem,
        "asama": "uygulaniyor",
        "etkinlesecek": {str(n): no for n, no in yeni_no.items()},
        "girdiler": {str(n): g for n, g in girdiler.items()},
        "ses_esitle": bool(kosu.senaryo.get("ses_esitle", True)),
        "film": film,
        "uyari": uyari,
    }
    so.json_yaz(kosu.film_dir / ISLEM_ADI, yazilan)
    islem.update(yazilan)
    return _yerlestir(kosu.film_dir, kosu.durum, islem, kosu.kok)


def _yerlestir(film_dir: Path, durum: dict, islem: dict, kok: Path) -> dict:
    """Gunluge yazilmis degisikligi yerine koyar. Yarida kalirsa bastan calistirilabilir."""
    yeni_no = {int(n): int(no) for n, no in islem["etkinlesecek"].items()}
    senaryo = so.json_oku(film_dir / "senaryo.json")
    if not (senaryo or {}).get("sahneler"):
        raise OSError("senaryo.json okunamadi")  # bos sanilip ustune yazilirsa filmin istemleri kaybolur
    for n, no in yeni_no.items():
        fc.cekimi_etkinlestir(film_dir, n, no, senaryo)
    fc.gecisleri_kabul_et(film_dir, senaryo, list(yeni_no))
    for n, yeni in islem["girdiler"].items():
        sahne = senaryo["sahneler"][int(n) - 1]
        if yeni["istem"].strip() != str(sahne.get("istem") or "").strip():
            sahne.setdefault("ozgun_istem", sahne.get("istem"))
        sahne.update(yeni)
    senaryo["ses_esitle"] = islem["ses_esitle"]
    so.json_yaz(film_dir / "senaryo.json", senaryo)

    durum.update(islem["onceki"])
    film = islem.get("film")
    if film and islem.get("surum"):
        fc.surume_don(film_dir, islem["surum"])
    elif film:
        fc.surumu_tamamla(film_dir)
        surum = fc.surum_yolu(film_dir)
        if surum.is_file() and surum.stat().st_size > 0:
            fc.surum_etkinlestir(film_dir, surum, {
                "neden": islem["tur"], "sahne": islem.get("sahne"), "sure_sn": film["net_sure_sn"], "rapor": film["rapor"],
                "cekimler": {str(n): (fc.etkin_kunye(film_dir, n, senaryo) or {}).get("no") for n in film["sahneler"]},
            })
    if film:
        durum.update({
            "durum": "tamamlandi", "asama": "tamamlandi", "birlesik_film": rel_kok(fc.film_yolu(film_dir), kok),
            "bitis_zamani": time.strftime("%Y-%m-%dT%H:%M:%S"), "net_sure_sn": film["net_sure_sn"],
            "rapor": film["rapor"], **_TEMIZ,
        })
    durum["uyari"] = islem.get("uyari")
    mesaj = {"yeniden_cek": "Sahne {n} yeniden çekildi.", "cekim_sec": "Sahne {n}, çekim {c} filme alındı.",
             "surum_sec": "Sürüm {s} filme alındı.", "birlestir": "Film yeniden birleştirildi.",
             }[islem["tur"]].format(n=islem.get("sahne"), c=islem.get("cekim"), s=islem.get("surum"))
    son = _son_islem(islem, "tamam", yeni_no, mesaj)
    durum.update({"yeniden_cekim": None, "son_islem": son})
    so.json_yaz(film_dir / "film_durum.json", durum)
    (film_dir / ISLEM_ADI).unlink(missing_ok=True)
    log_yaz(mesaj, "BASARI")
    return son


def _ozet(islem: dict) -> dict | None:
    if islem["tur"] != "yeniden_cek":
        return None
    return {a: islem[a] for a in ("sahne", "kapsam", "hedefler", "biten", "tohum")}


def _son_islem(islem: dict, sonuc: str, yeni_no: dict[int, int], mesaj: str, cozum: str = "", tur: str | None = None) -> dict:
    return {
        "tur": islem["tur"], "sonuc": sonuc, "sahne": islem.get("sahne"), "kapsam": islem.get("kapsam"),
        "tohum": islem.get("tohum"), "istem": islem.get("istem"), "cekimler": {str(n): no for n, no in yeni_no.items()},
        "tarih": time.strftime("%Y-%m-%dT%H:%M:%S"), "mesaj": mesaj, "cozum": cozum, "hata_turu": tur,
    }


# ---------------------------------------------------------------------------
# Yarida kalan isi toparlama
# ---------------------------------------------------------------------------
def taze_mi(film_dir: Path) -> bool:
    """"calisiyor" yazan film_durum.json son saniyelerde mi yazildi? Yazan, komut satirindan calisan otomatik_film.py
    ya da az once kapanan Studio olabilir; hangisi oldugu ancak dosya yenilenmeyince anlasilir."""
    try:
        return time.time() - (film_dir / "film_durum.json").stat().st_mtime < 5
    except OSError:
        return False


def kurtar(film_dir: Path, *, kok: Path, etkin_mi=None, durumu_duzelt: bool = True) -> bool:
    """Studio kapandigi icin yarida kalan isi toparlar. True: film_durum.json degisti.

    etkin_mi: film uzerinde is suruyor mu? Durum sorgusu gibi isin disindan cagrilirken verilir; surerken dokunulmaz.
    durumu_duzelt: "calisiyor" yazan ama calismayan filmi "durduruldu" yapar.
    """
    with _kurtarma_kilidi:
        if etkin_mi is not None and etkin_mi():
            return False
        durum = so.json_oku(film_dir / "film_durum.json")
        yarim = durumu_duzelt and (durum or {}).get("durum") in ETKIN_DURUMLAR
        if etkin_mi is not None and yarim and taze_mi(film_dir):
            return False
        for klasor in film_dir.glob("sahne_*"):
            fc.gecisi_tamamla(klasor)
        islem = so.json_oku(film_dir / ISLEM_ADI)
        yeni_no = {int(n): no for n, no in ((islem or {}).get("cekimler") or {}).items()}
        sonuc = ("yarida_kaldi", yeni_no, "Studio kapandığı için işlem yarıda kaldı. Film eski hâliyle duruyor."
                 + _saklananlar(yeni_no), "Yeniden deneyin.")
        if islem and islem.get("asama") == "uygulaniyor":
            try:
                _yerlestir(film_dir, durum or {"film_id": film_dir.name}, islem, kok)
                return True
            except FileNotFoundError as e:
                if e.errno is not None:
                    raise
                # Filme alinacak cekim ya da surum elle silinmis: gunluk kalsaydi filme bir daha dokunulamazdi.
                sonuc = "hata", yeni_no, f"Değişiklik tamamlanamadı. {e}", "Filmi yeniden birleştirin."
        fc.surumu_tamamla(film_dir)
        if islem:
            _yeni_filmi_sil(film_dir)
            durum = durum or {"film_id": film_dir.name}
            durum.update({**islem["onceki"], "yeniden_cekim": None, "son_islem": _son_islem(islem, *sonuc)})
        elif yarim:
            durum.update({
                "durum": "durduruldu", "hata": "Studio kapandığı için film yarıda kaldı.", "hata_turu": "SUNUCU_RESTART",
                "hata_aciklama": "Studio, film üretilirken kapandı ya da yeniden başladı. Biten sahneler duruyor.",
                "hata_cozum": "Filmi kaldığı yerden sürdürün.",
            })
        else:
            return False
        so.json_yaz(film_dir / "film_durum.json", durum)
        (film_dir / ISLEM_ADI).unlink(missing_ok=True)
        return True
