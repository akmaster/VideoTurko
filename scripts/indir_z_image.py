"""
VideoTurko - Z-Image-Turbo (Q8_0 GGUF) Model Downloader
Downloads Z-Image-Turbo Q8_0, Qwen3-4B-Instruct-2507 Q8_0, and ae.safetensors
from pinned Hugging Face revisions (alexturkey/z-image-turbo-pascal-4gb)
with resumable .part downloads, byte-size and SHA-256 verification.
"""
import hashlib
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
Z_IMAGE_DIR = ROOT / "model" / "z_image_turbo"
CHUNK = 2 * 1024 * 1024
RETRIES = 6

Z_IMAGE_FILES = [
    {
        "name": "ae.safetensors",
        "url": "https://huggingface.co/Comfy-Org/Z-Image-Turbo/resolve/6fc90a3b1b653e935a0d175e260736de25b84df5/split_files/vae/ae.safetensors",
        "size": 335304388,
        "sha256": "afc8e28272cd15db3919bacdb6918ce9c1ed22e96cb12c4d5ed0fba823529e38",
        "desc": "Z-Image-Turbo VAE (ae.safetensors)",
    },
    {
        "name": "Qwen3-4B-Instruct-2507-Q8_0.gguf",
        "url": "https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/a06e946bb6b655725eafa393f4a9745d460374c9/Qwen3-4B-Instruct-2507-Q8_0.gguf",
        "size": 4280405600,
        "sha256": "391c1e410fd9f4cf2de2b510273b56a84c19ce18f4fa3bfb3774031dac4ef068",
        "desc": "Qwen3-4B-Instruct-2507 Metin Kodlayici (Q8_0 GGUF)",
    },
    {
        "name": "z_image_turbo-Q8_0.gguf",
        "url": "https://huggingface.co/leejet/Z-Image-Turbo-GGUF/resolve/c61c0e422dc8b541b7548cf33a4ef8302b0f8085/z_image_turbo-Q8_0.gguf",
        "size": 6577440704,
        "sha256": "df1c5baa86d1398c979495a6072dbcee79444fdb884a2445582ba0769c44e9a1",
        "desc": "Z-Image-Turbo Difuzyon Modeli (Q8_0 GGUF)",
    },
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(8 * 1024 * 1024)
            if not b:
                break
            h.update(b)
    return h.hexdigest().lower()


def download_file(item: dict) -> bool:
    target = Z_IMAGE_DIR / item["name"]
    part = Z_IMAGE_DIR / (item["name"] + ".part")
    expected_size = item["size"]
    expected_sha = item["sha256"].lower()
    url = item["url"]
    desc = item["desc"]

    if target.is_file() and target.stat().st_size == expected_size:
        actual_sha = sha256_file(target)
        if actual_sha == expected_sha:
            print(f"[TAMAM] {item['name']} zaten mevcut ve SHA-256 dogrulandi ({expected_size / (1024**2):.1f} MB) - {desc}", flush=True)
            return True
        print(f"[UYARI] {item['name']} SHA-256 uyusmuyor, yeniden indirilecek.", flush=True)
        target.unlink()

    print(f"\n[INDIRILIYOR] {item['name']} ({desc})", flush=True)
    print(f"Hedef: {target}", flush=True)
    print(f"Boyut: {expected_size / (1024**2):.1f} MB ({expected_size / (1024**3):.2f} GiB)", flush=True)

    for attempt in range(1, RETRIES + 1):
        have = part.stat().st_size if part.is_file() else 0
        if have > expected_size:
            part.unlink()
            have = 0

        headers = {"User-Agent": "VideoTurko-ZImage-Setup/1"}
        mode = "ab"
        if 0 < have < expected_size:
            print(f"[DEVAM] Kaldigi yerden devam ediliyor: {have / (1024**2):.1f} MB (deneme {attempt}/{RETRIES})", flush=True)
            headers["Range"] = f"bytes={have}-"
        else:
            have = 0
            mode = "wb"

        try:
            if have < expected_size:
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=60) as resp:
                    status = getattr(resp, "status", 200)
                    if have and status != 206:
                        have = 0
                        mode = "wb"
                    downloaded = have
                    last_print = time.time()
                    start_time = time.time()
                    with open(part, mode) as f:
                        while True:
                            chunk = resp.read(CHUNK)
                            if not chunk:
                                break
                            f.write(chunk)
                            downloaded += len(chunk)
                            now = time.time()
                            if now - last_print >= 5.0 or downloaded == expected_size:
                                elapsed = max(1.0, now - start_time)
                                speed = (downloaded - have) / elapsed / (1024 * 1024)
                                pct = (downloaded / expected_size) * 100
                                rem = expected_size - downloaded
                                eta_sec = int(rem / (speed * 1024 * 1024)) if speed > 0 else 0
                                print(f"[{pct:5.1f}%] {downloaded / (1024**2):.1f} / {expected_size / (1024**2):.1f} MB | {speed:.1f} MB/s | Kalan: {eta_sec}s", flush=True)
                                last_print = now

            if part.stat().st_size != expected_size:
                raise RuntimeError(f"Boyut uyusmuyor: {part.stat().st_size} != {expected_size}")

            print(f"[DOGRULAMA] {item['name']} SHA-256 hesaplaniyor...", flush=True)
            actual_sha = sha256_file(part)
            if actual_sha != expected_sha:
                part.unlink()
                raise RuntimeError(f"SHA-256 uyusmuyor: {actual_sha} != {expected_sha}")

            part.replace(target)
            print(f"[BASARILI] {item['name']} tamamlandi ve SHA-256 dogrulandi.", flush=True)
            return True
        except Exception as e:
            print(f"[HATA] Deneme {attempt}/{RETRIES} basarisiz ({item['name']}): {e}", flush=True)
            if attempt < RETRIES:
                time.sleep(min(2 * attempt, 10))
    return False


def main() -> bool:
    Z_IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    total_bytes = sum(i["size"] for i in Z_IMAGE_FILES)
    print("=" * 65, flush=True)
    print("VideoTurko - Z-Image-Turbo (Q8_0 GGUF) Indirici", flush=True)
    print(f"Hedef Klasor: {Z_IMAGE_DIR}", flush=True)
    print(f"Toplam Boyut: {total_bytes / (1024**3):.2f} GiB", flush=True)
    print("=" * 65, flush=True)

    for item in Z_IMAGE_FILES:
        if not download_file(item):
            print(f"\n[DURDU] {item['name']} indirilemedi. Betigi tekrar calistirarak kaldigi yerden devam edebilirsiniz.", flush=True)
            return False

    print("\n" + "=" * 65, flush=True)
    print("TUM Z-IMAGE-TURBO BILESENLERI INDIRILDI VE SHA-256 DOGRULANDI!", flush=True)
    print("=" * 65, flush=True)
    return True


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
