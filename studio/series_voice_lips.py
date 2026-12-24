# -*- coding: utf-8 -*-
"""
studio/series_voice_lips.py: dudak senkronu. Konuşulan pencereleri mcp/musetalk_runner.py ile MuseTalk'a verir,
sonuçları biter bitmez toplar ve kaç karesinin kullanılabileceğini ölçer.

Sonuç dosyaları seslendirme/dudak/<anahtar>.mp4 adıyla saklanır; aynı görüntü ve aynı konuşma için yeniden üretilmez.
"""

from __future__ import annotations

import importlib.util
import re
import shutil
import threading
import time
from pathlib import Path
from typing import Any, Callable

from studio import series_voice_audio
from studio.series_voice_store import SESSIZLIK_SN, Durduruldu, SesHatasi, surec_kimligi

import sahne_onbellek  # scripts/ klasöründen; yolunu series_voice_audio ekler

KURULU_DEGIL = "Dudak senkronu kurulu değil. Bölüm yalnız sesle hazırlanabilir."
BASKA_IS = "Dudak senkronu şu an başka bir iş için çalışıyor. Bitince yeniden deneyin."
YUZ_YOK, CALISMADI, BELLEK = "yuz_yok", "calismadi", "bellek"
YIGIN, KUCUK_YIGIN = 8, 4     # MuseTalk'ın yığın boyutu; ikincisi bellek yetmezse
_modul: Any = None


def musetalk() -> Any:
    """mcp/musetalk_runner.py modülü (mcp klasörü paket değildir); dosya yoksa None."""
    global _modul
    if _modul is None:
        yol = Path(__file__).resolve().parents[1] / "mcp" / "musetalk_runner.py"
        if yol.is_file():
            tarif = importlib.util.spec_from_file_location("musetalk_runner", yol)
            _modul = importlib.util.module_from_spec(tarif)
            tarif.loader.exec_module(_modul)
    return _modul


def dudak_ortami(srv: Any) -> dict[str, Any]:
    """{"hazir", "neden", "ayrinti"}"""
    mt = musetalk()
    st = mt.check_status(srv.ROOT) if mt else {"ready": False, "venv_ready": False}
    if st["ready"]:
        return {"hazir": True, "neden": "", "ayrinti": ""}
    if not st["venv_ready"]:
        ayrinti = "toolchain/MuseTalk klasöründe Python ortamı yok."
    elif not st["ffmpeg_ready"]:
        ayrinti = "FFmpeg bulunamadı."
    else:
        eksik = [ad for ad, m in st["models"].items() if not m["ready"]]
        ayrinti = f"toolchain/MuseTalk/models klasöründe {len(eksik)} model dosyası eksik: {', '.join(eksik[:3])}"
        ayrinti += " ve diğerleri." if len(eksik) > 3 else "."
    return {"hazir": False, "neden": KURULU_DEGIL, "ayrinti": ayrinti}


def kart_ayir(srv: Any, ayrildi: bool) -> None:
    """Seslendirme sürerken MCP'nin dudak senkronu aracı "Studio meşgul" yanıtı alır."""
    mt = musetalk()
    if mt:
        mt.studio_hold(srv.ROOT, ayrildi)


def disarida_suren(srv: Any) -> bool:
    """MCP'den başlatılmış bir dudak senkronu ekran kartını kullanıyor mu?"""
    mt = musetalk()
    return bool(mt and mt.running_task(srv.ROOT))


def hazir_sonuc(klasor: Path, anahtar: str) -> dict[str, Any] | None:
    """Saklanan sonuç: {"dosya", "atla", "kare"}; kare 0 ise bu pencerede yüz bulunamamıştı. Yoksa None."""
    kayit, dosya = sahne_onbellek.json_oku(klasor / f"{anahtar}.json"), klasor / f"{anahtar}.mp4"
    if not kayit or (kayit.get("kare") and not dosya.is_file()):
        return None
    return {"dosya": dosya, "atla": int(kayit.get("atla") or 0), "kare": int(kayit.get("kare") or 0)}


def _nedenler(gunluk: str, sayi: int) -> list[str]:
    """Çıktısı olmayan pencerelerin nedeni, sırayla. MuseTalk hatayı günlüğe yazıp sıradakine geçer; yüz hiç yoksa
    sıfıra bölme hatası verir."""
    hatalar = re.findall(r"Error occurred during processing\W*(.*)", gunluk)
    sonuc = [YUZ_YOK if "division by zero" in h else BELLEK if "out of memory" in h.lower() else CALISMADI for h in hatalar][:sayi]
    genel = BELLEK if "out of memory" in gunluk[-4000:].lower() else CALISMADI
    return sonuc + [genel] * (sayi - len(sonuc))


class DudakIsi:
    """Bir seslendirme işinin bütün pencereleri.

    pencere: {"anahtar", "sahne", "video", "konusma", "ilk", "son"}; bitince "sonuc" (hazir_sonuc biçimi) ya da "neden" eklenir.
    """

    def __init__(self, srv: Any, klasor: Path, ffmpeg: str, fps: int, iptal: threading.Event,
                 basladi: Callable[[int, str], None], bekle: Callable[[], None]):
        self.srv, self.klasor, self.ffmpeg, self.fps, self.iptal = srv, klasor, ffmpeg, fps, iptal
        self.basladi, self.bekle = basladi, bekle      # süreç başladı (pid, iş kimliği); başka bir dudak işi bekleniyor

    def uret(self, pencereler: list[dict[str, Any]], bitti: Callable[[dict[str, Any]], None]) -> None:
        """Pencereleri üretir; her biri sonuçlanınca bitti(pencere) çağrılır. İptalde Durduruldu."""
        mt = musetalk()
        for artik in self.klasor.glob("s[0-9][0-9]_*"):     # yarıda kalmış bir işin pencereleri
            series_voice_audio.sil(artik)
        for p in pencereler:
            if self.iptal.is_set():
                raise Durduruldu()
            ad = f"s{p['sahne']:02d}_{p['anahtar'][:10]}"
            p.update(v=self.klasor / f"{ad}.mp4", a=self.klasor / f"{ad}_ses.wav")
            series_voice_audio.pencere_hazirla(self.ffmpeg, p["video"], p["konusma"], p["ilk"], p["son"], self.fps, p["v"], p["a"])
        try:
            sinir = mt.CAPABILITIES["batch_limit"]
            for i in range(0, len(pencereler), sinir):
                kalan = self._kos(mt, pencereler[i:i + sinir], YIGIN, bitti)
                bellek = [p for p in kalan if p["neden"] == BELLEK]
                if bellek:
                    for p in bellek:
                        del p["neden"]
                    kalan = [p for p in kalan if "neden" in p] + self._kos(mt, bellek, KUCUK_YIGIN, bitti)
                for p in kalan:
                    if p["neden"] == YUZ_YOK:
                        self._sakla(p, 0, 0)
                    bitti(p)
        finally:
            for p in pencereler:
                series_voice_audio.sil(p["v"])
                series_voice_audio.sil(p["a"])

    def _sakla(self, p: dict[str, Any], atla: int, kare: int) -> None:
        sahne_onbellek.json_yaz(self.klasor / f"{p['anahtar']}.json", {"sahne": p["sahne"], "atla": atla, "kare": kare})
        p["sonuc"] = hazir_sonuc(self.klasor, p["anahtar"])

    def _topla(self, p: dict[str, Any], cikti: Path) -> None:
        """MuseTalk'ın yazdığı pencereyi saklar; kullanılamıyorsa kare 0 olur."""
        atla, kare = series_voice_audio.kullanilir_kareler(self.ffmpeg, p["v"], cikti, p["son"] - p["ilk"], self.fps)
        if kare:
            shutil.move(str(cikti), str(self.klasor / f"{p['anahtar']}.mp4"))
        self._sakla(p, atla, kare)

    def _baslat(self, mt: Any, pencereler: list[dict[str, Any]], yigin: int) -> str:
        """MuseTalk'ı başlatır, iş kimliğini döndürür. MCP'den başlatılmış bir dudak senkronu sürüyorsa bitmesini bekler."""
        bekliyor = False
        while True:
            r = mt.start_task(self.srv.ROOT, [{"video_path": str(p["v"]), "audio_path": str(p["a"])} for p in pencereler],
                              lambda yol: Path(yol), lambda: False, None, fps=self.fps, batch_size=yigin)
            if not r.get("error"):
                return r["task_id"]
            if "zaten calisiyor" not in r["error"]:
                print(f"Dudak senkronu başlatılamadı: {r['error']}", flush=True)
                raise SesHatasi(KURULU_DEGIL)
            if not bekliyor:
                bekliyor = True
                self.bekle()
            if self.iptal.wait(1):
                raise Durduruldu()

    def _kos(self, mt: Any, pencereler: list[dict[str, Any]], yigin: int, bitti: Callable[[dict[str, Any]], None]) -> list[dict[str, Any]]:
        """Tek MuseTalk çalıştırması. Çıktısı oluşmayan pencereleri "neden" ile döndürür."""
        kimlik = self._baslat(mt, pencereler, yigin)
        gorev = self.srv.ROOT / "runs" / "lipsync" / kimlik
        self.basladi(sahne_onbellek.json_oku(gorev / "meta.json")["pid"], kimlik)
        bekleyen, gunluk, son_ses = list(pencereler), "", time.monotonic()
        try:
            while True:
                surec_bitti = mt.get_task_status(self.srv.ROOT, kimlik)["state"] != "running"
                yeni = (gorev / "log.txt").read_text(encoding="utf-8", errors="replace")
                son_ses, gunluk = (time.monotonic() if yeni != gunluk else son_ses), yeni
                for p in list(bekleyen):
                    cikti = gorev / "v15" / f"{p['v'].stem}_{p['a'].stem}.mp4"
                    if cikti.is_file() and (surec_bitti or re.search(rf"Results saved to .*{re.escape(cikti.name)}", gunluk)):
                        bekleyen.remove(p)
                        self._topla(p, cikti)
                        bitti(p)
                if surec_bitti:
                    break
                if self.iptal.wait(0.7) or time.monotonic() - son_ses > SESSIZLIK_SN:
                    mt.cancel_task(self.srv.ROOT, kimlik)
                    if self.iptal.is_set():
                        raise Durduruldu()
                    break
        finally:
            self._kapat(gorev)
        if bekleyen:
            (self.klasor / "gunluk.txt").write_text(gunluk[-200_000:], encoding="utf-8")
            print(f"Dudak senkronu {len(bekleyen)} pencerede sonuç vermedi: {gunluk[-600:]}", flush=True)
            for p, neden in zip(bekleyen, _nedenler(gunluk, len(bekleyen))):
                p["neden"] = neden
        return bekleyen

    def _kapat(self, gorev: Path) -> None:
        """Çalıştırıcının son kaydını bekler, ara dosyaları kaldırır (sonuçlar seslendirme/dudak klasöründedir)."""
        for _ in range(50):
            meta = sahne_onbellek.json_oku(gorev / "meta.json") or {}
            if "exit_code" in meta and not surec_kimligi(self.srv, meta.get("pid")):
                break
            time.sleep(0.2)
        shutil.rmtree(gorev, ignore_errors=True)
