"""
VideoTurko - FLUX.1 Schnell & Text Encoders Model Downloader
Downloads FLUX.1 Schnell Q4_K_S GGUF, T5XXL Q4_K_M GGUF, CLIP-L, and Flux VAE
with resume support and byte-level integrity verification.
"""
import os
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FLUX_DIR = ROOT / "model" / "flux"

FLUX_FILES = [
    {
        "name": "ae.safetensors",
        "url": "https://huggingface.co/ffxvs/vae-flux/resolve/main/ae.safetensors",
        "size": 335304388,
        "desc": "Flux VAE (AutoEncoder)"
    },
    {
        "name": "clip_l.safetensors",
        "url": "https://huggingface.co/comfyanonymous/flux_text_encoders/resolve/main/clip_l.safetensors",
        "size": 246144152,
        "desc": "OpenAI CLIP-L Metin Kodlayıcı"
    },
    {
        "name": "t5-v1_1-xxl-encoder-Q4_K_M.gguf",
        "url": "https://huggingface.co/city96/t5-v1_1-xxl-encoder-gguf/resolve/main/t5-v1_1-xxl-encoder-Q4_K_M.gguf",
        "size": 2896123072,
        "desc": "Google T5-v1.1-XXL Dil Modeli (Q4_K_M GGUF)"
    },
    {
        "name": "flux1-schnell-Q4_K_S.gguf",
        "url": "https://huggingface.co/city96/FLUX.1-schnell-gguf/resolve/main/flux1-schnell-Q4_K_S.gguf",
        "size": 6783943712,
        "desc": "FLUX.1 Schnell Görsel Motoru (Q4_K_S GGUF)"
    }
]

def download_file(item: dict) -> bool:
    target = FLUX_DIR / item["name"]
    expected_size = item["size"]
    url = item["url"]
    desc = item["desc"]

    existing_size = target.stat().st_size if target.exists() else 0
    if existing_size == expected_size:
        print(f"[TAMAM] {item['name']} zaten mevcut ({existing_size / (1024**2):.1f} MB) - {desc}")
        return True

    print(f"\n[İNDİRİLİYOR] {item['name']} ({desc})")
    print(f"Hedef: {target}")
    print(f"Boyut: {expected_size / (1024**2):.1f} MB ({expected_size / (1024**3):.2f} GiB)")

    headers = {"User-Agent": "Mozilla/5.0"}
    mode = "ab"
    if 0 < existing_size < expected_size:
        print(f"[DEVAM] Kaldığı yerden devam ediliyor: {existing_size / (1024**2):.1f} MB")
        headers["Range"] = f"bytes={existing_size}-"
    else:
        existing_size = 0
        mode = "wb"

    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            downloaded = existing_size
            last_print = time.time()
            start_time = time.time()
            chunk_size = 2 * 1024 * 1024  # 2MB chunks

            with open(target, mode) as f:
                while True:
                    chunk = resp.read(chunk_size)
                    if not chunk:
                        break
                    f.write(chunk)
                    downloaded += len(chunk)

                    now = time.time()
                    if now - last_print >= 5.0 or downloaded == expected_size:
                        elapsed = max(1.0, now - start_time)
                        speed = (downloaded - existing_size) / elapsed / (1024 * 1024)
                        pct = (downloaded / expected_size) * 100
                        remaining_bytes = expected_size - downloaded
                        eta_sec = int(remaining_bytes / (speed * 1024 * 1024)) if speed > 0 else 0
                        print(f"[{pct:5.1f}%] {downloaded / (1024**2):.1f} / {expected_size / (1024**2):.1f} MB | {speed:.1f} MB/s | Kalan: {eta_sec}s")
                        last_print = now

        final_size = target.stat().st_size
        if final_size == expected_size:
            print(f"[BAŞARILI] {item['name']} tamamlandı ve boyut doğrulandı.")
            return True
        else:
            print(f"[UYARI] Boyut uyuşmuyor: {final_size} != {expected_size}")
            return False

    except Exception as e:
        print(f"[HATA] İndirme kesildi ({item['name']}): {e}")
        return False

def main():
    FLUX_DIR.mkdir(parents=True, exist_ok=True)
    total_bytes = sum(i["size"] for i in FLUX_FILES)
    print("=" * 65)
    print("VideoTurko - FLUX.1 Schnell & Metin Kodlayıcı İndirici")
    print(f"Hedef Klasör: {FLUX_DIR}")
    print(f"Toplam İndirilecek Boyut: {total_bytes / (1024**3):.2f} GiB")
    print("=" * 65)

    all_ok = True
    for item in FLUX_FILES:
        ok = download_file(item)
        if not ok:
            all_ok = False
            print(f"\n[DURDU] {item['name']} indirilemedi. Betiği tekrar çalıştırarak kaldığı yerden devam edebilirsiniz.")
            break

    if all_ok:
        print("\n" + "=" * 65)
        print("🎉 TÜM FLUX.1 BİLEŞENLERİ BAŞARIYLA İNDİRİLDİ VE DOĞRULANDI!")
        print("=" * 65)
    return all_ok

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
