#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
film_cekimler.py: bir filmin cekimleri ve birlesik film surumleri.
Takes of a film's scenes and the versions of the joined film.

Klasor duzeni (runs/film_jobs/<film_id>/):
  sahne_N/video.avi, cekim.json, ...    filmdeki cekim (her zamanki yer)
  sahne_N/cekimler/<no>/                saklanan cekimler; yeni cekim de once burada uretilir
  <film_id>_birlesik.mp4                gecerli film (kokte tek: galeri kokteki ilk eslesmeyi alir)
  surumler/<no>.mp4, surumler.json      onceki surumler

Hicbir cekim ve surum silinmez. Yer degistirme gunluklu yapilir (gecis.json): yarida kalirsa bir sonraki
acilista tamamlanir. Windows, baska bir yerde acik dosyanin degistirilmesine izin vermez (tarayici filmi
oynatirken sunucu dosyayi acik tutar); o durumda dosyanin icerigi yazilir.
Yalniz standart kutuphane.
"""

import errno
import os
import shutil
import time
from pathlib import Path

from sahne_onbellek import (EN_KUCUK_KLIP, KUNYE_ADI, dosya_ozeti, json_oku, json_yaz, klip_saglam, kunye_oku,
                            kunyeye_ekle)

CEKIM_KLASORU = "cekimler"
GECIS_ADI = "gecis.json"
SURUM_KLASORU = "surumler"
SURUM_LISTESI = "surumler.json"

_BEKLEMELER = (0.0, 0.2, 0.5, 1.0)
_YEDEK_PAY = 20 * 1024 * 1024  # kunyeler, durum ve surum kaydi icin
_TURETILEN = {"preview.mp4", "video.mp4"}  # videodan yeniden uretilir, baska cekimin yaninda kalamaz


# ---------------------------------------------------------------------------
# Dosya yer degistirme
# ---------------------------------------------------------------------------
def yerine_koy(kaynak: Path, hedef: Path) -> None:
    """kaynak dosyasini hedef yapar. Dosyalardan biri baska yerde aciksa icerigini yazar; hata olursa kaynak durur."""
    for bekle in _BEKLEMELER:
        time.sleep(bekle)
        try:
            os.replace(kaynak, hedef)
            return
        except PermissionError:
            continue
    st = kaynak.stat()
    yeni_dosya = not hedef.exists()
    try:
        with open(kaynak, "rb") as k, open(hedef, "wb" if yeni_dosya else "r+b") as h:
            _yer_ayir(h, st.st_size)
            shutil.copyfileobj(k, h, 1024 * 1024)
            h.truncate()
            h.flush()
            os.fsync(h.fileno())
    except OSError:
        if yeni_dosya:
            _kaldir(hedef)
        raise
    os.utime(hedef, ns=(st.st_atime_ns, st.st_mtime_ns))
    _kaldir(kaynak)


def _yer_ayir(dosya, boyut: int) -> None:
    """Dosyayi once buyutur: diske sigmayacaksa eski icerige dokunulmadan burada hata cikar."""
    onceki = os.fstat(dosya.fileno()).st_size
    if boyut > onceki:
        try:
            dosya.truncate(boyut)
        except OSError:
            dosya.truncate(onceki)
            raise


def _kopyala(kaynak: Path, hedef: Path) -> None:
    """Kopyayi diske de indirir: asli hemen ardindan degisecek, elektrik kesilirse ikisi birden gitmesin."""
    shutil.copy2(kaynak, hedef)
    try:
        with open(hedef, "r+b") as f:
            os.fsync(f.fileno())
    except PermissionError:  # salt okunur isaretli dosya
        pass


def _kaldir(yol: Path) -> None:
    """Kopyasi baska yerde duran dosyayi kaldirir; acik oldugu icin silinemezse icini bosaltir."""
    for bekle in _BEKLEMELER:
        time.sleep(bekle)
        try:
            yol.unlink(missing_ok=True)
            return
        except PermissionError:
            continue
    try:
        with open(yol, "r+b") as f:
            f.truncate(0)
    except OSError:
        pass


def _dosyalar(klasor: Path) -> list[Path]:
    try:
        return sorted(p for p in klasor.iterdir() if p.is_file() and p.name != GECIS_ADI and not p.name.startswith("."))
    except OSError:
        return []


# ---------------------------------------------------------------------------
# Senaryo
# ---------------------------------------------------------------------------
def sahne_klasoru(film_dir: Path, no: int) -> Path:
    return film_dir / f"sahne_{no}"


def baglanti_turu(sahne: dict, no: int) -> str:
    return str(sahne.get("baglanti") or ("metin" if no == 1 else "zincir")).lower()


def kendi_ilk_karesi(sahne: dict) -> str:
    return str(sahne.get("ilk_kare") or sahne.get("init_img") or "")


def kendi_son_karesi(sahne: dict) -> str:
    return str(sahne.get("son_kare") or sahne.get("end_img") or "")


def zincir_mi(sahne: dict, no: int) -> bool:
    """Sahne onceki sahnenin son karesinden mi baslar? Kendi ilk karesi varsa hayir."""
    return no > 1 and baglanti_turu(sahne, no) == "zincir" and not kendi_ilk_karesi(sahne)


def sahne_karesi(sahne: dict, no: int) -> int:
    if sahne.get("kare"):
        return int(sahne["kare"])
    return 192 if (kendi_ilk_karesi(sahne) or baglanti_turu(sahne, no) == "zincir") else 209


def sahne_tohumu(senaryo: dict, sahne: dict) -> int:
    return int(sahne["tohum"] if sahne.get("tohum") is not None else senaryo.get("tohum", 42))


def bagli_sahneler(senaryo: dict, no: int) -> list[int]:
    """no'dan sonra kesintisiz zincirle gelen sahneler."""
    sahneler = senaryo.get("sahneler") or []
    sonuc = []
    for n in range(no + 1, len(sahneler) + 1):
        if not zincir_mi(sahneler[n - 1], n):
            break
        sonuc.append(n)
    return sonuc


def _eski_surumden(sahne: dict, kunye: dict) -> bool:
    """Senaryodaki kayit da cekim de kunyelerden onceki surumden mi (yeni surum biten sahneye tohum yazar)? O surum
    onayda degistirilen istemi yalniz istem.txt'ye yaziyor, hazir sahneyi yeniden cekmiyordu."""
    return bool(kunye.get("eski")) and sahne.get("tohum") is None


def onceki_ayarlari_devral(film_dir: Path, senaryo: dict) -> None:
    """Dizi bolumu surdurulurken senaryo bolumden yeniden kurulur. Filmde yeniden cekilen sahnenin istemi ile
    tohumu ve bitmis sahnelerin tohumu korunur; yoksa sahneler bastan cekilirdi."""
    eski = json_oku(film_dir / "senaryo.json") or {}
    for i, (sahne, onceki) in enumerate(zip(senaryo.get("sahneler") or [], eski.get("sahneler") or []), start=1):
        kunye = etkin_kunye(film_dir, i, eski) if isinstance(onceki, dict) and sahne.get("tohum") is None else None
        if not kunye:
            continue
        istem = str(sahne.get("istem") or "").strip()
        if istem in (str(onceki.get(a) or "").strip() for a in ("istem", "ozgun_istem")):
            sahne.update({a: onceki[a] for a in ("istem", "ozgun_istem") if onceki.get(a)})
            if _eski_surumden(onceki, kunye) and kunye["istem"].strip() not in ("", istem):
                sahne.update({"istem": kunye["istem"], "ozgun_istem": onceki["istem"]})
            sahne["tohum"] = sahne_tohumu(eski, onceki)
        elif _eski_surumden(onceki, kunye):     # kullanici istemi simdi degistirdi: sonraki surdurmede eskisine donulmesin
            sahne["tohum"] = sahne_tohumu(senaryo, sahne)


def secilen_cekimleri_tasi(film_dir: Path, senaryo: dict) -> None:
    """Dizi bolumu yeni bir film olarak uretilirken istemi degismeyen sahneler onceki filmde secilen cekimin istemini ve
    tohumunu alir (sahnelerin sirasi degismis olabilir). Yoksa begenilmeyip yeniden cekilen ilk cekim geri gelirdi."""
    eski = json_oku(film_dir / "senaryo.json") or {}
    onceki = eski.get("sahneler") or []
    kalan = list(range(len(onceki)))
    for i, sahne in enumerate(senaryo.get("sahneler") or []):
        istem = str(sahne.get("istem") or "").strip()
        ayni = [j for j in kalan if istem in (str(onceki[j].get(a) or "").strip() for a in ("istem", "ozgun_istem"))]
        if not istem or not ayni or sahne.get("tohum") is not None:
            continue
        j = i if i in ayni else ayni[0]
        kalan.remove(j)
        sahne.update({a: onceki[j][a] for a in ("istem", "ozgun_istem") if onceki[j].get(a)})
        sahne["tohum"] = sahne_tohumu(eski, onceki[j])


# ---------------------------------------------------------------------------
# Cekimler
# ---------------------------------------------------------------------------
def devir_karesi(film_dir: Path, no: int) -> Path:
    return sahne_klasoru(film_dir, no) / f"devir_kare_{no}.png"


def etkin_kunye(film_dir: Path, no: int, senaryo: dict | None = None) -> dict | None:
    """Filmdeki cekimin kunyesi. Kunye yazilmadan once uretilmis kliplerde senaryodan turetilir ("eski": True)."""
    klasor = sahne_klasoru(film_dir, no)
    video = klasor / "video.avi"
    try:
        st = video.stat()
    except OSError:
        return None
    if st.st_size <= EN_KUCUK_KLIP:
        return None
    kunye = kunye_oku(klasor)
    if kunye:
        return kunye
    senaryo = senaryo if senaryo is not None else (json_oku(film_dir / "senaryo.json") or {})
    sahneler = senaryo.get("sahneler") or []
    sahne = sahneler[no - 1] if 0 < no <= len(sahneler) else {}
    try:
        istem = (klasor / "istem.txt").read_text(encoding="utf-8")
    except OSError:
        istem = str(sahne.get("istem") or "")
    return {
        "no": 1,
        "eski": True,
        "istem": istem,
        "tohum": int(senaryo.get("tohum", 42)),
        "kare": sahne_karesi(sahne, no),
        "genislik": int(senaryo.get("genislik", 640)),
        "yukseklik": int(senaryo.get("yukseklik", 384)),
        "fps": int(senaryo.get("fps", 24)),
        "baglanti": baglanti_turu(sahne, no),
        "anahtarlar": [],
        "devir_kare_sha256": dosya_ozeti(klasor / f"devir_kare_{no}.png"),
        "video_bayt": st.st_size,
        "sure_sn": None,
        "tarih": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(st.st_mtime)),
        "kapi": {"sonuc": ""},
        "onbellekten": None,
    }


def cekimleri_listele(film_dir: Path, no: int, senaryo: dict | None = None) -> list[dict]:
    """Sahnenin butun biten cekimleri, eskiden yeniye: kunye + "etkin" + "klasor"."""
    sonuc = []
    etkin = etkin_kunye(film_dir, no, senaryo)
    if etkin:
        sonuc.append({**etkin, "etkin": True, "klasor": sahne_klasoru(film_dir, no)})
    for klasor in _cekim_klasorleri(film_dir, no):
        if etkin and int(klasor.name) == etkin["no"]:
            continue
        kunye = kunye_oku(klasor)
        if kunye and klip_saglam(klasor / "video.avi"):
            sonuc.append({**kunye, "no": int(klasor.name), "etkin": False, "klasor": klasor})
    return sorted(sonuc, key=lambda c: c["no"])


def gecis_kopuk(onceki: dict | None, kunye: dict | None) -> bool:
    """Zincir sahnesi, onceki sahnenin filmdeki cekiminin son karesinden baska bir goruntuden mi basliyor?"""
    if not onceki or not kunye:
        return False
    if not kunye.get("ilk_kare_sha256"):  # kunyesiz eski klip: onceki sahne o gunden beri yenilendi mi?
        return bool(kunye.get("eski")) and not onceki.get("eski") and not onceki.get("uc_kilitli")
    kareler = [onceki.get("devir_kare_sha256")] + ([onceki.get("son_kare_sha256")] if onceki.get("uc_kilitli") else [])
    return kunye["ilk_kare_sha256"] not in kareler


def sahne_guncel(senaryo: dict, no: int, kunye: dict | None, onceki: dict | None) -> bool:
    """Filmdeki cekim senaryodaki sahnenin kendisi mi? Durum gosterimi icin: dosya ozeti almadan, kunyelere bakar."""
    if not kunye:
        return False
    sahne = senaryo["sahneler"][no - 1]
    ayni = _eski_surumden(sahne, kunye) or kunye["istem"].strip() == str(sahne.get("istem") or "").strip()
    if not kunye.get("eski"):
        ayni = ayni and (kunye["tohum"], kunye["kare"]) == (sahne_tohumu(senaryo, sahne), sahne_karesi(sahne, no))
    if ayni and zincir_mi(sahne, no) and gecis_kopuk(onceki, kunye):
        return onceki.get("devir_kare_sha256") in (kunye.get("kabul_ilk_kareler") or [])
    return ayni


def gecisleri_kabul_et(film_dir: Path, senaryo: dict, degisen: list[int]) -> None:
    """Degisen cekimlerin iki yanindaki kopuk gecisi kullanicinin tercihi olarak kaydeder. Kayit olmasaydi film
    surdurulunce sonraki sahne, ilk karesi tutmadigi icin yeniden cekilirdi."""
    sahneler = senaryo.get("sahneler") or []
    for n in sorted({*degisen, *(d + 1 for d in degisen)}):
        if not 1 < n <= len(sahneler) or not zincir_mi(sahneler[n - 1], n):
            continue
        onceki, kunye = etkin_kunye(film_dir, n - 1, senaryo), etkin_kunye(film_dir, n, senaryo)
        kare = (onceki or {}).get("devir_kare_sha256")
        if not kare or not kunye or kunye.get("ilk_kare_sha256") == kare or (kunye.get("eski") and onceki.get("eski")):
            continue
        kabul = sorted({*(kunye.get("kabul_ilk_kareler") or []), kare})
        kunyeye_ekle(sahne_klasoru(film_dir, n), kunye, kabul_ilk_kareler=kabul)


def _cekim_klasorleri(film_dir: Path, no: int) -> list[Path]:
    try:
        return [k for k in (sahne_klasoru(film_dir, no) / CEKIM_KLASORU).iterdir() if k.is_dir() and k.name.isdigit()]
    except OSError:
        return []


def bos_cekim_no(film_dir: Path, no: int, senaryo: dict | None = None) -> int:
    """Siradaki cekim numarasi. Video birakmadan biten denemenin numarasi yeniden kullanilir."""
    etkin = etkin_kunye(film_dir, no, senaryo)
    ust = sahne_klasoru(film_dir, no) / CEKIM_KLASORU
    yeni = 1
    while (etkin and etkin["no"] == yeni) or (ust / str(yeni) / KUNYE_ADI).exists() or (ust / str(yeni) / "video.avi").exists():
        yeni += 1
    return yeni


def yeni_cekim_klasoru(film_dir: Path, no: int, senaryo: dict | None = None) -> tuple[int, Path]:
    yeni = bos_cekim_no(film_dir, no, senaryo)
    klasor = sahne_klasoru(film_dir, no) / CEKIM_KLASORU / str(yeni)
    klasor.mkdir(parents=True, exist_ok=True)
    return yeni, klasor


def cekimi_etkinlestir(film_dir: Path, no: int, cekim_no: int, senaryo: dict | None = None) -> None:
    """Saklanan cekimi filmdeki cekim yapar; onceki cekim cekimler/<no>/ altina kopyalanip saklanir."""
    klasor = sahne_klasoru(film_dir, no)
    gecisi_tamamla(klasor)
    yeni = klasor / CEKIM_KLASORU / str(cekim_no)
    etkin = etkin_kunye(film_dir, no, senaryo)
    if etkin and etkin["no"] == cekim_no:
        return
    if not kunye_oku(yeni):
        raise FileNotFoundError(f"Sahne {no}, çekim {cekim_no} bulunamadı.")
    if etkin:
        arsiv = klasor / CEKIM_KLASORU / str(etkin["no"])
        if kunye_oku(arsiv) and dosya_ozeti(arsiv / "video.avi") != dosya_ozeti(klasor / "video.avi"):
            # Filmdeki cekimin kunyesi kaybolmus, turetilen numara baska bir cekimin: onun yerine yazilmaz.
            etkin["no"] = bos_cekim_no(film_dir, no, senaryo)
            arsiv = klasor / CEKIM_KLASORU / str(etkin["no"])
        arsiv.mkdir(parents=True, exist_ok=True)
        for dosya in _dosyalar(klasor):
            if dosya.name != KUNYE_ADI:
                _kopyala(dosya, arsiv / dosya.name)
        json_yaz(arsiv / KUNYE_ADI, etkin)
    json_yaz(klasor / GECIS_ADI, {
        "eski": etkin["no"] if etkin else None,
        "yeni": cekim_no,
        "dosyalar": {p.name: p.stat().st_size for p in _dosyalar(yeni)},
    })
    gecisi_tamamla(klasor)


def degisebilmeli(film_dir: Path, sahneler: list[int], film_de: bool) -> None:
    """Yer degistirmeden once: dosyalar yazilabiliyor mu, eskilerin kopyasina yer var mi? Degilse OSError.

    Yarida kalan degisim sonradan tamamlanir, ama film o arada karisik kalir. Engel basta belliyse hic baslanmaz.
    """
    dosyalar = [d for n in sahneler for d in _dosyalar(sahne_klasoru(film_dir, n))]
    if film_de and film_yolu(film_dir).is_file():
        dosyalar.append(film_yolu(film_dir))
    for dosya in dosyalar:
        for sira, bekle in enumerate(_BEKLEMELER, start=1):
            time.sleep(bekle)
            try:
                with open(dosya, "r+b"):
                    break
            except PermissionError:
                if sira == len(_BEKLEMELER):
                    raise
    if shutil.disk_usage(film_dir).free < sum(d.stat().st_size for d in dosyalar) + _YEDEK_PAY:
        raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC), str(film_dir))


def gecisi_tamamla(sahne_dir: Path) -> bool:
    """Gunluge yazilmis yer degistirmeyi (ilk kez ya da yarida kaldigi yerden) sonuna goturur."""
    gecis = json_oku(sahne_dir / GECIS_ADI)
    if not gecis:
        return False
    boyutlar = gecis.get("dosyalar") or {}
    yeni = sahne_dir / CEKIM_KLASORU / str(gecis.get("yeni"))
    arsiv = sahne_dir / CEKIM_KLASORU / str(gecis.get("eski"))
    # Kunye en son: gelmisse gecis bitmistir. Video en once: o sirada uretilen on izleme eskidigini anlasin.
    for ad in sorted(boyutlar, key=lambda a: (a == KUNYE_ADI, a != "video.avi")):
        # Boyutu tutmayan kaynak onceki denemede tasinmis, acik oldugu icin silinemeyip bosaltilmistir (_kaldir).
        if (yeni / ad).is_file() and (yeni / ad).stat().st_size == boyutlar[ad]:
            yerine_koy(yeni / ad, sahne_dir / ad)
    for dosya in _dosyalar(sahne_dir):
        if dosya.name not in boyutlar and (dosya.name in _TURETILEN or (arsiv / dosya.name).is_file()):
            _kaldir(dosya)
    try:
        yeni.rmdir()
    except OSError:
        pass
    (sahne_dir / GECIS_ADI).unlink(missing_ok=True)
    return True


# ---------------------------------------------------------------------------
# Birlesik film surumleri
# ---------------------------------------------------------------------------
def film_yolu(film_dir: Path) -> Path:
    return film_dir / f"{film_dir.name}_birlesik.mp4"


def _surum_kaydi(film_dir: Path) -> dict:
    """surumler.json. Kayit yoksa (eski film) ya da bozulmussa diskteki dosyalardan kurulur: hicbir surum ezilmesin."""
    kayit = json_oku(film_dir / SURUM_KLASORU / SURUM_LISTESI) or {}
    if isinstance(kayit.get("surumler"), list) and kayit["surumler"]:
        return kayit
    dosyalar = {int(d.stem): d for d in (film_dir / SURUM_KLASORU).glob("*.mp4") if d.stem.isdigit()}
    etkin = 0
    if film_yolu(film_dir).is_file():
        etkin = max(dosyalar, default=0) + 1
        dosyalar[etkin] = film_yolu(film_dir)
    return {"etkin": etkin, "surumler": [{
        "no": no,
        "tarih": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(d.stat().st_mtime)),
        "bayt": d.stat().st_size,
    } for no, d in sorted(dosyalar.items())]}


def surumleri_listele(film_dir: Path) -> list[dict]:
    """Eskiden yeniye: {"no", "etkin", "tarih", "bayt", "dosya": Path, ...}. Dosyasi olmayan surum listelenmez."""
    kayit = _surum_kaydi(film_dir)
    sonuc = []
    for s in kayit["surumler"]:
        etkin = s.get("no") == kayit["etkin"]
        dosya = film_yolu(film_dir) if etkin else film_dir / SURUM_KLASORU / f"{s.get('no')}.mp4"
        if dosya.is_file() and dosya.stat().st_size > 0:
            sonuc.append({**s, "etkin": etkin, "dosya": dosya, "bayt": dosya.stat().st_size})
    return sonuc


def surum_yolu(film_dir: Path) -> Path:
    """Birlestirmenin yazacagi gecici dosya. Hazir olunca surum_etkinlestir ile film olur."""
    yol = film_dir / SURUM_KLASORU / "_yeni.mp4"
    yol.parent.mkdir(parents=True, exist_ok=True)
    return yol


def surum_etkinlestir(film_dir: Path, yeni: Path, bilgi: dict | None = None) -> Path:
    """Yeni birlestirilen dosyayi gecerli film yapar; onceki film surumler/<no>.mp4 olarak saklanir."""
    surumu_tamamla(film_dir)
    kayit = _surum_kaydi(film_dir)
    film = film_yolu(film_dir)
    _filmi_sakla(film_dir, kayit)
    no = max([int(s.get("no") or 0) for s in kayit["surumler"]] + [0]) + 1
    kayit["surumler"].append({
        "no": no,
        "tarih": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "bayt": yeni.stat().st_size,
        **(bilgi or {}),
    })
    kayit.update({"etkin": no, "yerlesiyor": yeni.name})
    json_yaz(film_dir / SURUM_KLASORU / SURUM_LISTESI, kayit)
    surumu_tamamla(film_dir)
    return film


def _filmi_sakla(film_dir: Path, kayit: dict) -> None:
    """Gecerli filmin kopyasini surumler/<etkin>.mp4 olarak yazar."""
    if film_yolu(film_dir).is_file():
        eski = film_dir / SURUM_KLASORU / f"{kayit['etkin']}.mp4"
        eski.parent.mkdir(parents=True, exist_ok=True)
        gecici = eski.with_suffix(".tmp")
        try:
            _kopyala(film_yolu(film_dir), gecici)
            yerine_koy(gecici, eski)
        except OSError:  # disk dolu: yarim kopya da yer kaplamasin
            _kaldir(gecici)
            raise


def surume_don(film_dir: Path, no: int) -> Path:
    """Saklanan surumu gecerli film yapar; o ana kadarki film kendi numarasiyla saklanir."""
    surumu_tamamla(film_dir)
    kayit = _surum_kaydi(film_dir)
    kaynak = film_dir / SURUM_KLASORU / f"{no}.mp4"
    if kayit["etkin"] != no:
        if not kaynak.is_file() or no not in [s.get("no") for s in kayit["surumler"]]:
            raise FileNotFoundError(f"Sürüm {no} bulunamadı.")
        _filmi_sakla(film_dir, kayit)
        kayit.update({"etkin": no, "yerlesiyor": kaynak.name})
        json_yaz(film_dir / SURUM_KLASORU / SURUM_LISTESI, kayit)
        surumu_tamamla(film_dir)
    return film_yolu(film_dir)


def surumu_tamamla(film_dir: Path) -> None:
    """Kaydi yazilmis surumun dosyasini (ilk kez ya da yarida kaldigi yerden) film yapar.

    Kayit dosyadan once yazilir: tersi olsaydi yarida kalan degisimden sonra yeni film eski surum sanilir,
    bir sonraki birlestirme de eski surumun kopyasini ezerdi.
    """
    kayit = json_oku(film_dir / SURUM_KLASORU / SURUM_LISTESI)
    if not kayit or not kayit.get("yerlesiyor"):
        return
    yeni = film_dir / SURUM_KLASORU / str(kayit["yerlesiyor"])
    if yeni.is_file() and yeni.stat().st_size > 0:
        yerine_koy(yeni, film_yolu(film_dir))
    kayit.pop("yerlesiyor")
    json_yaz(film_dir / SURUM_KLASORU / SURUM_LISTESI, kayit)


def film_klipleri(film_dir: Path, toplam: int, degisen: dict[int, Path] | None = None) -> dict[int, Path]:
    """Sahne no -> filmde kullanilacak klip. degisen: henuz etkin olmayan cekim klasorleri."""
    klipler = {}
    for n in range(1, toplam + 1):
        klasor = (degisen or {}).get(n) or sahne_klasoru(film_dir, n)
        if klip_saglam(klasor / "video.avi"):
            klipler[n] = klasor / "video.avi"
    return klipler
