#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VideoTurko — İzole Yerel AI Seslendirme (Chatterbox Multilingual / MMS-TTS)
ve Ses Efekti (Foley AudioLDM) Üreteci.
Tüm model ve önbellekleri <VT_ROOT>/.onbellek altına yazar.
"""

import argparse
import os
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


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", required=True, choices=["tts", "sfx"])
    parser.add_argument("--text", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--lang", default="tr", choices=["tr", "en"])
    parser.add_argument("--duration", type=float, default=5.0)
    parser.add_argument("--tts-engine", default="chatterbox", choices=["chatterbox", "mms"])
    parser.add_argument("--exaggeration", type=float, default=0.5)
    parser.add_argument("--ref-wav", default="")
    args = parser.parse_args()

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
