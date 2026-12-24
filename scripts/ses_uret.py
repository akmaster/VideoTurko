#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VideoTurko — İzole Yerel AI Seslendirme (Chatterbox Multilingual / MMS-TTS)
ve Ses Efekti (Foley AudioLDM) Üreteci.
Tüm model ve önbellekleri <VT_ROOT>/.onbellek altına yazar.

Tek satır: --mode tts --text ... --out ...
Toplu:     --mode tts-toplu --liste is.json   (model bir kez yüklenir; Mini Dizi seslendirmesi kullanır)
"""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = ROOT / ".onbellek"
os.environ.setdefault("HF_HOME", str(CACHE_DIR / "hf"))
os.environ.setdefault("HF_HUB_CACHE", str(CACHE_DIR / "hf" / "hub"))
os.environ.setdefault("TORCH_HOME", str(CACHE_DIR / "torch"))


def generate_tts(
    text: str,
    out_wav: Path,
    lang: str = "tr",
    tts_engine: str = "chatterbox",
    exaggeration: float = 0.5,
    ref_wav: Path | None = None,
) -> None:
    """Generates natural expressive speech WAV using Chatterbox Multilingual or MMS-TTS."""
    import numpy as np
    import soundfile as sf
    import torch

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    device = "cuda" if torch.cuda.is_available() else "cpu"

    if tts_engine == "chatterbox":
        try:
            from chatterbox.mtl_tts import ChatterboxMultilingualTTS

            model = ChatterboxMultilingualTTS.from_pretrained(device=device)
            kwargs = {
                "language_id": lang,
                "exaggeration": max(0.1, min(1.5, float(exaggeration or 0.5))),
            }
            if ref_wav and ref_wav.is_file():
                kwargs["audio_prompt_path"] = str(ref_wav.resolve())
            wav = model.generate(text, **kwargs)
            audio = np.clip(wav.squeeze().detach().cpu().numpy().astype(np.float32), -0.98, 0.98)
            sf.write(str(out_wav), audio, int(getattr(model, "sr", 24000)), subtype="PCM_16")
            return
        except Exception as exc:
            print(f"UYARI: Chatterbox basarisiz, MMS-TTS yedegine geciliyor: {exc}", file=sys.stderr)

    from transformers import AutoTokenizer, VitsModel

    model_id = "facebook/mms-tts-tur" if lang == "tr" else "facebook/mms-tts-eng"
    tokenizer = AutoTokenizer.from_pretrained(model_id)
    model = VitsModel.from_pretrained(model_id).to(device)
    model.eval()

    inputs = tokenizer(text, return_tensors="pt").to(device)
    with torch.no_grad():
        output = model(**inputs).waveform
    audio = np.clip(output.squeeze().detach().cpu().numpy().astype(np.float32), -0.98, 0.98)
    sr = int(getattr(model.config, "sampling_rate", 16000))
    sf.write(str(out_wav), audio, sr, subtype="PCM_16")


def generate_sfx(prompt: str, out_wav: Path, duration_sec: float = 5.0) -> None:
    """Generates ambient/foley sound effects WAV locally using AudioLDM."""
    import numpy as np
    import scipy.io.wavfile as wavfile
    import torch
    from diffusers import AudioLDMPipeline

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else torch.float32

    repo_id = "cvssp/audioldm-s-full-v2"
    pipe = AudioLDMPipeline.from_pretrained(repo_id, torch_dtype=dtype).to(device)

    dur = max(2.0, min(15.0, float(duration_sec or 5.0)))
    result = pipe(prompt, num_inference_steps=25, audio_length_in_s=dur)
    audio = result.audios[0]
    audio_norm = np.clip(audio, -1.0, 1.0)
    wavfile.write(str(out_wav), rate=16000, data=(audio_norm * 32767).astype(np.int16))


# ---------------------------------------------------------------------------
# Toplu seslendirme
# ---------------------------------------------------------------------------
def _bildir(etiket: str, veri: dict) -> None:
    """Sunucunun okuduğu ilerleme satırı. ASCII: Windows konsol kod sayfası Türkçe harfleri bozabilir."""
    print(f"{etiket} {json.dumps(veri, ensure_ascii=True)}", flush=True)


class _Chatterbox:
    """Tek yükleme, çok ses. Model en son kullandığı sesi bellekte tutar: sesi verilmeyen satır bir önceki
    karakterin sesiyle okunurdu. Bu yüzden her satırdan önce o satırın sesi açıkça seçilir."""

    def __init__(self, device: str):
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS

        self.model = ChatterboxMultilingualTTS.from_pretrained(device=device)
        self.sr = int(getattr(self.model, "sr", 24000))
        self._sesler = {"": getattr(self.model, "conds", None)}

    def soyle(self, satir: dict):
        ref, duygu = str(satir.get("ref_wav") or ""), max(0.1, min(1.5, float(satir.get("duygu") or 0.5)))
        dil = satir.get("dil") or "tr"
        if ref not in self._sesler:
            self.model.prepare_conditionals(ref, exaggeration=duygu)
            self._sesler[ref] = self.model.conds
        self.model.conds = self._sesler[ref]
        # cfg_weight, modelin kendi önerisi: örnek başka dildeyse 0 (aksan geçmesin), yoğun duyguda 0.3 (hızlanmasın).
        cfg = 0.0 if not ref and dil != "en" else (0.3 if duygu >= 0.7 else 0.5)
        # Baştaki boşluk: model cümlenin ilk harfini büyütüp sonra İngilizce kuralla küçültür, "ı" "i" olurdu.
        wav = self.model.generate(" " + satir["metin"], language_id=dil, exaggeration=duygu, cfg_weight=cfg)
        return wav.squeeze().detach().cpu().numpy()


class _Mms:
    """Tek sesli yedek. Noktalamayı okumadığı için cümleler ayrı üretilir, arasına sessizlik konur."""

    def __init__(self, device: str, dil: str):
        from transformers import AutoTokenizer, VitsModel

        kimlik = "facebook/mms-tts-tur" if dil == "tr" else "facebook/mms-tts-eng"
        self.device = device
        self.tokenizer = AutoTokenizer.from_pretrained(kimlik)
        self.model = VitsModel.from_pretrained(kimlik).to(device)
        self.model.eval()
        self.sr = int(getattr(self.model.config, "sampling_rate", 16000))

    def soyle(self, satir: dict):
        import numpy as np
        import torch

        parcalar = []
        for cumle in re.split(r"(?<=[.!?…])\s+", satir["metin"]):
            if not re.search(r"\w", cumle):
                continue
            girdi = self.tokenizer(cumle, return_tensors="pt").to(self.device)
            with torch.no_grad():
                ses = self.model(**girdi).waveform.squeeze().detach().cpu().numpy()
            if parcalar:
                parcalar.append(np.zeros(int(self.sr * 0.3), dtype=np.float32))
            parcalar.append(ses)
        return np.concatenate(parcalar)


def _konusma_sn(audio, sr: int) -> float:
    """Baştaki ve sondaki sessizlik dışında kalan süre."""
    import numpy as np

    n = max(1, sr // 100)
    kare = np.asarray(audio, dtype=np.float32)
    kare = kare[: len(kare) // n * n].reshape(-1, n)
    if not len(kare):
        return 0.0
    guc = np.sqrt((kare ** 2).mean(axis=1))
    dolu = np.nonzero(guc > max(float(guc.max()) * 0.015, 1e-4))[0]
    return float(dolu[-1] - dolu[0] + 1) / 100 if len(dolu) else 0.0


def _perde(wav: Path, oran: float, sr: int, ffmpeg: str) -> None:
    """Tonu kalınlaştırır (oran < 1) ya da inceltir; süre değişmez. audio_ai.py'deki tekil seslendirmeyle aynı yöntem."""
    gecici = wav.with_name(wav.stem + ".perde.wav")
    kod = subprocess.run(
        [ffmpeg, "-y", "-v", "error", "-nostdin", "-i", str(wav), "-af",
         f"asetrate={round(sr * oran)},aresample={sr},atempo={1 / oran:.4f}", "-c:a", "pcm_s16le", str(gecici)],
        capture_output=True, timeout=120, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if kod.returncode != 0 or not gecici.is_file():
        raise RuntimeError(f"Ses tonu uygulanamadi: {kod.stderr.decode('utf-8', 'replace')[-200:]}")
    os.replace(gecici, wav)


def _satiri_uret(motor, satir: dict, ffmpeg: str, oran: float) -> float:
    """Satırı üretip yazar, konuşmanın süresini döndürür. Model bazen metnin yarısını yutar ya da sonuna
    anlamsız ses ekler; süre beklenenden çok sapıyorsa başka tohumla en çok iki kez daha denenir."""
    import numpy as np
    import soundfile as sf
    import torch

    cikti, tohum = Path(satir["cikti"]), int(satir.get("tohum") or 0)
    beklenen, en_iyi = float(satir.get("beklenen_sn") or 0), None
    for deneme in range(3 if beklenen > 0 else 1):
        torch.manual_seed(tohum + deneme * 1009)
        audio = np.clip(np.asarray(motor.soyle(satir), dtype=np.float32), -0.98, 0.98)
        sn = _konusma_sn(audio, motor.sr)
        sapma = abs(np.log(max(sn, 0.05) / beklenen)) if beklenen > 0 else 0.0
        if en_iyi is None or sapma < en_iyi[0]:
            en_iyi = (sapma, sn, audio)
        if 0.45 * beklenen <= sn <= 1.9 * beklenen + 0.6 or not beklenen:
            break
    _, sn, audio = en_iyi
    if sn <= 0:
        raise RuntimeError("Model sessiz ses uretti")
    cikti.parent.mkdir(parents=True, exist_ok=True)
    gecici = cikti.with_name(cikti.stem + ".yeni.wav")
    sf.write(str(gecici), audio, motor.sr, subtype="PCM_16")
    if abs(oran - 1.0) > 0.005:
        _perde(gecici, oran, motor.sr, ffmpeg)
    os.replace(gecici, cikti)
    return sn


def toplu_tts(liste: Path) -> int:
    """Listedeki satırları sırayla seslendirir: {"ffmpeg": yol, "satirlar": [{metin, cikti, motor, dil, duygu,
    ref_wav, perde_orani, tohum, beklenen_sn}]}. ref_wav listede daha önce üretilen bir dosya olabilir.

    Her satırın sonucu "SATIR {no, durum, sure_sn}" ya da "SATIR {no, durum: hata, hata, model}" olarak yazılır; bir
    satırın hatası ötekileri durdurmaz. Model yüklenemezse (model: true) satır başka modelle üretilmez: tekil
    seslendirmedeki sessiz MMS yedeği burada karakterin sesini değiştirirdi.
    """
    import torch

    is_ = json.loads(liste.read_text(encoding="utf-8"))
    ffmpeg, device = str(is_.get("ffmpeg") or "ffmpeg"), "cuda" if torch.cuda.is_available() else "cpu"
    motorlar: dict = {}
    yuklenemedi: dict = {}
    hatali = 0

    def yukle(ad: str, dil: str):
        anahtar = ad if ad == "chatterbox" else (ad, dil)
        if anahtar not in motorlar and anahtar not in yuklenemedi:
            motorlar.clear()        # ekran kartında aynı anda tek model
            import gc
            gc.collect()
            if device == "cuda":
                torch.cuda.empty_cache()
            _bildir("ASAMA", {"asama": "model", "motor": ad})
            try:
                motorlar[anahtar] = _Chatterbox(device) if ad == "chatterbox" else _Mms(device, dil)
            except Exception as e:
                yuklenemedi[anahtar] = str(e) or type(e).__name__
        return motorlar.get(anahtar), yuklenemedi.get(anahtar)

    for no, satir in enumerate(is_["satirlar"], start=1):
        motor, neden = yukle("mms" if satir.get("motor") == "mms" else "chatterbox", satir.get("dil") or "tr")
        if motor is None:
            hatali += 1
            _bildir("SATIR", {"no": no, "durum": "hata", "hata": neden[:300], "model": True})
            continue
        oran = float(satir.get("perde_orani") or 1.0)
        try:
            try:
                sn = _satiri_uret(motor, satir, ffmpeg, oran)
            except RuntimeError as e:
                if device != "cuda" or "memory" not in str(e).lower():
                    raise
                torch.cuda.empty_cache()
                sn = _satiri_uret(motor, satir, ffmpeg, oran)
            _bildir("SATIR", {"no": no, "durum": "tamam", "sure_sn": round(sn, 3)})
        except Exception as e:
            hatali += 1
            _bildir("SATIR", {"no": no, "durum": "hata", "hata": (str(e) or type(e).__name__)[:300]})
    return 1 if hatali else 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", required=True, choices=["tts", "sfx", "tts-toplu"])
    parser.add_argument("--text")
    parser.add_argument("--out")
    parser.add_argument("--liste", help="tts-toplu: satirlarin JSON dosyasi")
    parser.add_argument("--lang", default="tr", choices=["tr", "en"])
    parser.add_argument("--duration", type=float, default=5.0)
    parser.add_argument("--tts-engine", default="chatterbox", choices=["chatterbox", "mms"])
    parser.add_argument("--exaggeration", type=float, default=0.5)
    parser.add_argument("--ref-wav", default="")
    args = parser.parse_args()

    if args.mode == "tts-toplu":
        if not args.liste:
            parser.error("--mode tts-toplu icin --liste gerekli")
        return toplu_tts(Path(args.liste))
    if args.text is None or args.out is None:
        parser.error("--text ve --out gerekli")
    out_path = Path(args.out)
    if args.mode == "tts":
        ref_p = Path(args.ref_wav) if args.ref_wav else None
        generate_tts(
            args.text,
            out_path,
            lang=args.lang,
            tts_engine=args.tts_engine,
            exaggeration=args.exaggeration,
            ref_wav=ref_p,
        )
    else:
        generate_sfx(args.text, out_path, duration_sec=args.duration)

    if not out_path.is_file() or out_path.stat().st_size < 100:
        print("HATA: Ses dosyası üretilemedi.", file=sys.stderr)
        return 1
    print(f"TAMAM: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
