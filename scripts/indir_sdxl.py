"""
VideoTurko - SDXL Lightning Model Downloader
Downloads RealVisXL V5.0 Lightning (fp16, 6.46 GB) with resume support and integrity verification.
"""
import os
import sys
import time
import urllib.request
from pathlib import Path

MODEL_DIR = Path(__file__).resolve().parent.parent / "model"
TARGET_FILE = MODEL_DIR / "RealVisXL_V5.0_Lightning_fp16.safetensors"
EXPECTED_SIZE = 6938065512
URL = "https://huggingface.co/SG161222/RealVisXL_V5.0_Lightning/resolve/main/RealVisXL_V5.0_Lightning_fp16.safetensors"

def download_model():
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    existing_size = TARGET_FILE.stat().st_size if TARGET_FILE.exists() else 0

    if existing_size == EXPECTED_SIZE:
        print(f"[TAMAM] Model zaten tam indirilmiş: {TARGET_FILE} ({existing_size} bayt)")
        return True

    print(f"[BAŞLAT] RealVisXL V5.0 Lightning indiriliyor...")
    print(f"Hedef: {TARGET_FILE}")
    print(f"Toplam Boyut: {EXPECTED_SIZE / (1024**3):.2f} GiB ({EXPECTED_SIZE} bayt)")

    headers = {"User-Agent": "Mozilla/5.0"}
    mode = "ab"
    if existing_size > 0 and existing_size < EXPECTED_SIZE:
        print(f"[DEVAM] Kaldığı yerden devam ediliyor: {existing_size / (1024**3):.2f} GiB")
        headers["Range"] = f"bytes={existing_size}-"
    else:
        existing_size = 0
        mode = "wb"

    req = urllib.request.Request(URL, headers=headers)
    
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            downloaded = existing_size
            last_print = time.time()
            start_time = time.time()
            chunk_size = 2 * 1024 * 1024 # 2MB chunks

            with open(TARGET_FILE, mode) as f:
                while True:
                    chunk = resp.read(chunk_size)
                    if not chunk:
                        break
                    f.write(chunk)
                    downloaded += len(chunk)

                    now = time.time()
                    if now - last_print >= 5.0 or downloaded == EXPECTED_SIZE:
                        elapsed = max(1.0, now - start_time)
                        speed = (downloaded - existing_size) / elapsed / (1024 * 1024)
                        pct = (downloaded / EXPECTED_SIZE) * 100
                        print(f"[{pct:5.1f}%] {downloaded / (1024**3):.2f} / {EXPECTED_SIZE / (1024**3):.2f} GiB | {speed:.1f} MB/s")
                        last_print = now

        final_size = TARGET_FILE.stat().st_size
        if final_size == EXPECTED_SIZE:
            print(f"[BAŞARILI] İndirme tamamlandı ve boyut doğrulandı: {final_size} bayt")
            return True
        else:
            print(f"[UYARI] Boyut uyuşmuyor: {final_size} != {EXPECTED_SIZE}")
            return False

    except Exception as e:
        print(f"[HATA] İndirme kesildi: {e}")
        return False

if __name__ == "__main__":
    success = download_model()
    sys.exit(0 if success else 1)
