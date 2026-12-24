# -*- coding: utf-8 -*-
"""
studio/series_voice_store.py: karakter seslerinin ve seslendirilmiş satırların üretilmesi ve saklanması.

Dosyalar dizinin kendi klasöründe durur (runs/series/<dizi>/ses): ornek_<anahtar>.wav karakterin sabit sesi,
satir_<anahtar>.wav seslendirilmiş satır. Ad, içeriğin tarifinden (metin, ses, duygu) kurulur: tarif aynıysa dosya
yeniden kullanılır, değişirse yeni dosya olur; eskisinin üstüne yazılmaz.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Callable

from studio import audio_ai, series_speech, series_voice, series_voice_audio

import sahne_onbellek  # scripts/ klasöründen; yolunu series_voice_audio ekler

CF = getattr(subprocess, "CREATE_NO_WINDOW", 0)
SESSIZLIK_SN = 900            # alt süreç bu kadar süre hiçbir şey yazmazsa takılmış sayılır
INDIRME_SN = 4 * 3600         # modelin ilk indirilişi (yaklaşık 3 GB) yavaş bağlantıda saatler sürebilir
MODEL_ADI = {"chatterbox": "Chatterbox", "mms": "MMS"}
MODEL_KLASORU = {"chatterbox": "models--ResembleAI--chatterbox", "mms": "models--facebook--mms-tts-*"}
INDIRME_GB = {"chatterbox": 3.0, "mms": 0.2}

SesHatasi = series_voice_audio.SesHatasi


class Durduruldu(Exception):
    """Kullanıcı işi durdurdu."""


# ---------------------------------------------------------------------------
# Alt süreç
# ---------------------------------------------------------------------------
def surec_kimligi(srv: Any, pid: int | None) -> int:
    """Sürecin başlangıç damgası; süreç yoksa 0. Aynı numara sonradan başka bir programa verilebilir."""
    bilgi = srv.proc_info(pid) if pid else None
    if not bilgi or not bilgi[0]:
        return 0
    if bilgi[1]:
        return int(bilgi[1])
    try:
        return int(Path(f"/proc/{int(pid)}/stat").read_text(errors="replace").rpartition(")")[2].split()[19])
    except (OSError, IndexError, ValueError):
        return 0


def sureci_kapat(pid: int) -> None:
    """Süreci çocuklarıyla kapatır (.venv içindeki python.exe asıl Python'u çocuk süreç olarak açar)."""
    try:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, timeout=30, creationflags=CF)
        else:
            os.killpg(pid, 9) if os.getpgid(pid) == pid else os.kill(pid, 15)
    except (OSError, subprocess.SubprocessError):
        pass


def artigi_kapat(srv: Any, kayit: Any) -> None:
    """Sunucu iş sürerken kapandıysa alt süreç sahipsiz çalışıyor olabilir: numarası ve başlangıç damgası tutuyorsa kapatır.
    Yarım kalan dudak senkronu görevinin geçici klasörü de kalkar (biten sonuçlar seslendirme/dudak klasöründedir)."""
    for s in kayit if isinstance(kayit, list) else []:
        if not isinstance(s, dict):
            continue
        if s.get("damga") and surec_kimligi(srv, s.get("pid")) == s["damga"]:
            sureci_kapat(int(s["pid"]))
            for _ in range(15):
                if not surec_kimligi(srv, s["pid"]):
                    break
                time.sleep(0.2)
        if re.fullmatch(r"lip_\w+", str(s.get("gorev") or "")):
            shutil.rmtree(srv.ROOT / "runs" / "lipsync" / s["gorev"], ignore_errors=True)


def calistir(komut: list[str], satir: Callable[[str], None], iptal: threading.Event, basladi: Callable[[int], None],
             sessizlik: Callable[[], float]) -> tuple[int, str]:
    """Komutu çalıştırır, her çıktı satırını satir() ile iletir: (çıkış kodu, son satırlar). iptal kurulursa Durduruldu."""
    ortam = {**os.environ, "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1", "TQDM_POSITION": "-1"}   # -1: indirme yüzdesi yazılsın
    p = subprocess.Popen(komut, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                         errors="replace", env=ortam, creationflags=CF, start_new_session=sys.platform != "win32")
    basladi(p.pid)
    son_ses, takildi = [time.monotonic()], []

    def bekci() -> None:
        while p.poll() is None:
            takildi[:] = [True] if time.monotonic() - son_ses[0] > sessizlik() else []
            if iptal.is_set() or takildi:
                sureci_kapat(p.pid)
                return
            iptal.wait(0.3)

    threading.Thread(target=bekci, daemon=True).start()
    kuyruk: list[str] = []
    try:
        with p.stdout:
            for ham in p.stdout:
                son_ses[0] = time.monotonic()
                if ham.strip():
                    kuyruk = [*kuyruk[-11:], ham.strip()]
                    satir(ham.strip())
    except BaseException:       # sonuç yazılamadı (disk dolu gibi): model ekran kartında sahipsiz çalışmasın
        sureci_kapat(p.pid)
        raise
    kod = p.wait()
    if iptal.is_set():
        raise Durduruldu()
    if takildi:
        raise SesHatasi("Ses modeli yanıt vermedi ve durduruldu. Yeniden deneyin.")
    return kod, "\n".join(kuyruk)


# ---------------------------------------------------------------------------
# Dosyalar
# ---------------------------------------------------------------------------
def ses_klasoru(srv: Any, series_id: str) -> Path:
    return srv.SERIES_DIR / series_id / "ses"


def ornek_yolu(srv: Any, series_id: str, ses: dict[str, Any]) -> Path:
    return ses_klasoru(srv, series_id) / f"ornek_{series_voice.ornek_anahtari(ses)}.wav"


def satir_bilgisi(srv: Any, series_id: str, anahtar: str) -> dict[str, Any] | None:
    """Hazır satır: {"dosya", "sure_sn"}; yoksa None."""
    dosya = ses_klasoru(srv, series_id) / f"satir_{anahtar}.wav"
    try:
        kayit = json.loads(dosya.with_suffix(".json").read_text(encoding="utf-8"))
        if dosya.stat().st_size > 1000 and float(kayit["sure_sn"]) > 0:
            return {"dosya": dosya, "sure_sn": float(kayit["sure_sn"])}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def indirilecek_mi(srv: Any, motor: str) -> bool:
    """Model bu bilgisayara daha indirilmedi mi? İlk kullanımda indirilir."""
    hub = Path(os.environ.get("HF_HUB_CACHE") or srv.ROOT / ".onbellek" / "hf" / "hub")      # ses_uret.py ile aynı kural
    return not any(any(k.glob("snapshots/*/*")) and not any(k.glob("blobs/*.incomplete")) for k in hub.glob(MODEL_KLASORU[motor]))


def ses_ortami(srv: Any) -> dict[str, Any]:
    """{"hazir", "neden", "motorlar": {ad: {"hazir", "indirilecek_gb"}}}"""
    python = audio_ai.find_audio_venv_python(srv.ROOT)
    kurulu = audio_ai.check_audio_ai_ready(srv.ROOT)["ready"]
    paketler = [p for d in ("Lib/site-packages", "lib/python*/site-packages") for p in python.parents[1].glob(d)] if python else []
    motorlar = {}
    for motor, paket in (("chatterbox", "chatterbox"), ("mms", "transformers")):
        var = kurulu and (not paketler or any((p / paket).exists() for p in paketler))
        motorlar[motor] = {"hazir": var, "indirilecek_gb": INDIRME_GB[motor] if var and indirilecek_mi(srv, motor) else 0}
    hazir = any(m["hazir"] for m in motorlar.values())
    neden = "" if hazir else "Ses modeli kurulu değil, seslendirme yapılamaz."
    if hazir and not srv.find_ffmpeg():
        hazir, neden = False, "FFmpeg bulunamadı. Ses işlemleri için gerekir."
    return {"hazir": hazir, "neden": neden, "motorlar": motorlar}


# ---------------------------------------------------------------------------
# Üretim
# ---------------------------------------------------------------------------
def ornegi_hazirla(srv: Any, series_id: str, ses: dict[str, Any]) -> bool:
    """Kullanıcının kaydından örnek dosyası (ekran kartı kullanmaz). False: kayıt yok, örneği model üretecek."""
    hedef = ornek_yolu(srv, series_id, ses)
    if ses.get("motor") != "chatterbox" or not ses.get("ref_wav"):
        return hedef.is_file()
    if not hedef.is_file():
        kaynak = srv.resolve_media_path(ses["ref_wav"], [srv.GIRDI_DIR, srv.RUNS_DIR])
        if not kaynak or not kaynak.is_file():
            raise SesHatasi("Ses örneğinin dosyası bulunamadı. Örneği yeniden ekleyin.")
        ffmpeg = srv.find_ffmpeg()
        if not ffmpeg:
            raise SesHatasi("FFmpeg bulunamadı. Ses işlemleri için gerekir.")
        series_voice_audio.ornek_hazirla(ffmpeg, kaynak, hedef, float(ses.get("perde_orani") or 1.0))
    return True


def _satirlari_kur(srv: Any, series_id: str, istekler: list[dict[str, Any]]) -> tuple[list[dict], dict[str, str]]:
    """Toplu üretim listesi ve baştan bilinen hatalar (anahtar -> neden). Sıra: örnekler, onlara benzetilen satırlar, MMS;
    böylece model en az kez değişir ve her örnek kullanılmadan önce hazır olur."""
    ornekler, chatterbox, mms, hatalar = {}, [], [], {}
    for i in istekler:
        ses, replik, anahtar = i["ses"], i["replik"], i["anahtar"]
        dil, benzet = ses.get("dil", "tr"), ses["motor"] == "chatterbox"
        ornek = ornek_yolu(srv, series_id, ses)
        try:
            if benzet and not ornegi_hazirla(srv, series_id, ses) and ornek.name not in ornekler:
                metin = series_speech.konusma_metni(series_voice.ORNEK_METNI[dil], dil)
                ornekler[ornek.name] = {
                    "tur": "ornek", "cikti": str(ornek), "metin": metin, "motor": "chatterbox", "dil": dil, "duygu": 0.5, "ref_wav": "",
                    "perde_orani": ses["perde_orani"], "tohum": ses["tohum"], "beklenen_sn": series_speech.sure_tahmini(metin, dil)}
        except SesHatasi as e:
            hatalar[anahtar] = str(e)
            continue
        metin = series_speech.konusma_metni(replik["metin"], dil)
        if not series_speech.soylenir_mi(replik["metin"], dil):
            hatalar[anahtar] = "Metinde seslendirilecek sözcük yok."
            continue
        (chatterbox if benzet else mms).append({
            "tur": "satir", "anahtar": anahtar, "metin": metin, "motor": ses["motor"], "dil": dil,
            "cikti": str(ses_klasoru(srv, series_id) / f"satir_{anahtar}.wav"), "ref_wav": str(ornek) if benzet else "",
            "duygu": series_voice.satir_duygusu(ses, replik), "perde_orani": 1.0 if benzet else ses["perde_orani"],
            "tohum": replik["tohum"] if replik.get("tohum") is not None else series_voice.satir_tohumu(anahtar),
            "beklenen_sn": series_speech.sure_tahmini(replik["metin"], dil, ses.get("hece_sn"))})
    return [*ornekler.values(), *chatterbox, *sorted(mms, key=lambda s: s["dil"])], hatalar


def _anlasilir(hata: str, motor: str, model: bool) -> str:
    ad = MODEL_ADI[motor]
    if "memory" in hata.lower():
        return "Ekran kartı belleği (VRAM) yetmedi. Kartı kullanan diğer programları kapatıp yeniden deneyin."
    if not model:
        return "Bu satır seslendirilemedi. Metni değiştirip yeniden deneyin."
    if re.search(r"No module named|cannot import", hata):
        return f"{ad} kurulu değil. Karakterin ses modelini değiştirin."
    if re.search(r"connect|resolve|timed? ?out|offline|huggingface|HTTP|SSL|locate the file", hata, re.I):
        return f"{ad} ilk kullanımda indirilir, ama indirilemedi. İnternet bağlantısını denetleyip yeniden deneyin."
    return f"{ad} açılamadı. Yeniden deneyin; yinelenirse karakterin ses modelini değiştirin."


def seslendir(srv: Any, series_id: str, istekler: list[dict[str, Any]], *, iptal: threading.Event | None = None,
              ilerleme: Callable[[dict[str, Any]], None] | None = None, basladi: Callable[[int], None] | None = None) -> dict[str, dict]:
    """İstenen satırların hepsini üretir ya da hazır olanı bulur: anahtar -> {"dosya", "sure_sn"} ya da {"hata"}.

    istekler: [{"anahtar", "ses", "replik"}]. Eksik satırların hepsi tek süreçte, model bir kez yüklenerek üretilir.
    Model hiç açılamazsa SesHatasi. ilerleme: {"biten", "toplam", "anahtar"} ya da {"model": ad, "yuzde"}.
    """
    iptal, ilerleme = iptal or threading.Event(), ilerleme or (lambda _: None)
    tekil = {i["anahtar"]: i for i in istekler}
    sonuc: dict[str, dict] = {a: b for a in tekil if (b := satir_bilgisi(srv, series_id, a))}
    satirlar, hatalar = _satirlari_kur(srv, series_id, [i for a, i in tekil.items() if a not in sonuc])
    sonuc.update({a: {"hata": h} for a, h in hatalar.items()})
    if not satirlar:
        return sonuc
    python, ffmpeg = audio_ai.find_audio_venv_python(srv.ROOT), srv.find_ffmpeg()
    if not python or not ffmpeg:
        raise SesHatasi(ses_ortami(srv)["neden"] or "Ses modeli kurulu değil, seslendirme yapılamaz.")
    klasor = ses_klasoru(srv, series_id)
    klasor.mkdir(parents=True, exist_ok=True)
    for artik in klasor.glob("_is_*.json"):         # sunucu üretim sürerken kapanmış; aynı anda tek üretim olur
        series_voice_audio.sil(artik)
    liste = klasor / f"_is_{uuid.uuid4().hex[:8]}.json"
    toplam, bekleyen = sum(s["tur"] == "satir" for s in satirlar), {"indir": False}
    ornek_hatasi: dict[str, str] = {}
    acilamadi: dict[str, str] = {}

    def biten() -> int:
        return sum(1 for s in satirlar if s["tur"] == "satir" and s["anahtar"] in sonuc)

    def satir(yazi: str) -> None:
        etiket, _, veri = yazi.partition(" ")
        if etiket not in ("ASAMA", "SATIR"):
            yuzde = re.search(r"(\d{1,3})%\|", yazi)
            if yuzde and bekleyen["indir"]:
                ilerleme({"model": bekleyen["motor"], "yuzde": int(yuzde.group(1))})
            return
        try:
            v = json.loads(veri)
        except ValueError:
            return
        if etiket == "ASAMA":
            bekleyen.update(motor=v.get("motor"), indir=indirilecek_mi(srv, v.get("motor")))
            ilerleme({"model": v.get("motor"), "yuzde": 0 if bekleyen["indir"] else None})
            return
        bekleyen["indir"] = False
        s = satirlar[int(v["no"]) - 1]
        hata = None if v.get("durum") == "tamam" else _anlasilir(str(v.get("hata") or ""), s["motor"], bool(v.get("model")))
        if hata:
            print(f"Ses üretilemedi ({s['motor']}): {v.get('hata')}", flush=True)       # ham neden sunucu günlüğünde
        if v.get("model"):
            acilamadi[s["motor"]] = hata
        if s["tur"] == "ornek":
            if hata:
                ornek_hatasi[s["cikti"]] = hata
            return
        if hata:
            sonuc[s["anahtar"]] = {"hata": ornek_hatasi.get(s["ref_wav"], hata)}
        else:
            sahne_onbellek.json_yaz(Path(s["cikti"]).with_suffix(".json"), {"sure_sn": v["sure_sn"], "metin": s["metin"]})
            sonuc[s["anahtar"]] = {"dosya": Path(s["cikti"]), "sure_sn": float(v["sure_sn"])}
        ilerleme({"biten": biten(), "toplam": toplam, "anahtar": s["anahtar"]})

    try:
        liste.write_text(json.dumps({"ffmpeg": ffmpeg, "satirlar": satirlar}, ensure_ascii=False), encoding="utf-8")
        komut = [str(python), str(srv.ROOT / "scripts" / "ses_uret.py"), "--mode", "tts-toplu", "--liste", str(liste)]
        kod, son = calistir(komut, satir, iptal, basladi or (lambda _: None), lambda: INDIRME_SN if bekleyen["indir"] else SESSIZLIK_SN)
    finally:
        series_voice_audio.sil(liste)
    eksik = [s for s in satirlar if s["tur"] == "satir" and s["anahtar"] not in sonuc]
    if acilamadi and not any("dosya" in sonuc.get(s.get("anahtar"), {}) for s in satirlar):
        raise SesHatasi(next(iter(acilamadi.values())))
    if eksik:
        print(f"Ses modeli beklenmedik biçimde kapandı (kod {kod}): {son}", flush=True)
        if len(eksik) == toplam:
            raise SesHatasi("Ses modeli beklenmedik biçimde kapandı. Yeniden deneyin; yinelenirse günlüğe bakın.")
        sonuc.update({s["anahtar"]: {"hata": "Ses modeli bu satırda kapandı. Yeniden deneyin."} for s in eksik})
    return sonuc
