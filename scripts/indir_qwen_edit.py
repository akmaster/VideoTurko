"""
VideoTurko - Qwen-Image-Edit-2509 (Q4_K_M GGUF) Model Downloader
Downloads Qwen-Image-Edit-2509 Q4_K_M, Qwen2.5-VL-7B-Instruct Q4_K_M,
mmproj-Qwen2.5-VL-7B-Instruct-Q8_0, and qwen_image_vae.safetensors
with resumable .part downloads and byte-size verification.
"""
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QWEN_EDIT_DIR = ROOT / "model" / "qwen_image_edit"
CHUNK = 4 * 1024 * 1024
RETRIES = 6

QWEN_EDIT_FILES = [
    {
        "name": "qwen_image_vae.safetensors",
        "url": "https://huggingface.co/Comfy-Org/Qwen-Image_ComfyUI/resolve/main/split_files/vae/qwen_image_vae.safetensors",
        "size": 253806246,
        "desc": "Qwen Image VAE (qwen_image_vae.safetensors)",
    },
    {
        "name": "mmproj-Qwen2.5-VL-7B-Instruct-Q8_0.gguf",
        "url": "https://huggingface.co/ggml-org/Qwen2.5-VL-7B-Instruct-GGUF/resolve/main/mmproj-Qwen2.5-VL-7B-Instruct-Q8_0.gguf",
        "size": 853119712,
        "desc": "Qwen2.5-VL-7B Gorsel Projektör (mmproj Q8_0 GGUF)",
    },
    {
        "name": "Qwen2.5-VL-7B-Instruct-Q4_K_M.gguf",
        "url": "https://huggingface.co/ggml-org/Qwen2.5-VL-7B-Instruct-GGUF/resolve/main/Qwen2.5-VL-7B-Instruct-Q4_K_M.gguf",
        "size": 4683072032,
        "desc": "Qwen2.5-VL-7B Metin/Gorsel Kodlayici (Q4_K_M GGUF)",
    },
    {
        "name": "Qwen-Image-Edit-2509-Q4_K_M.gguf",
        "url": "https://huggingface.co/QuantStack/Qwen-Image-Edit-2509-GGUF/resolve/main/Qwen-Image-Edit-2509-Q4_K_M.gguf",
        "size": 13065746976,
        "desc": "Qwen-Image-Edit-2509 Coklu Referans Difuzyon Modeli (Q4_K_M GGUF)",
    },
]


def download_file(item: dict) -> bool:
    target = QWEN_EDIT_DIR / item["name"]
    part = QWEN_EDIT_DIR / (item["name"] + ".part")
    expected_size = item["size"]
    url = item["url"]
    desc = item["desc"]

    if target.is_file() and target.stat().st_size == expected_size:
        print(f"[TAMAM] {item['name']} zaten mevcut ({expected_size / (1024**2):.1f} MB) - {desc}", flush=True)
        return True

    print(f"\n[INDIRILIYOR] {item['name']} ({desc})", flush=True)
    print(f"Hedef: {target}", flush=True)
    print(f"Boyut: {expected_size / (1024**2):.1f} MB ({expected_size / (1024**3):.2f} GiB)", flush=True)

    for attempt in range(1, RETRIES + 1):
        have = part.stat().st_size if part.is_file() else 0
        if have > expected_size:
            part.unlink()
            have = 0

        headers = {"User-Agent": "VideoTurko-QwenEdit-Setup/1"}
        mode = "ab"
        if 0 < have < expected_size:
            print(f"[DEVAM] Kaldigi yerden devam ediliyor: {have / (1024**2):.1f} MB (deneme {attempt}/{RETRIES})", flush=True)
            headers["Range"] = f"bytes={have}-"
        else:
            have = 0
            mode = "wb"

        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                status = getattr(resp, "status", 200)
                if headers.get("Range") and status == 200:
                    have = 0
                    mode = "wb"

                with open(part, mode) as f:
                    last_report = time.time()
                    downloaded = have
                    while True:
                        buf = resp.read(CHUNK)
                        if not buf:
                            break
                        f.write(buf)
                        downloaded += len(buf)
                        now = time.time()
                        if now - last_report >= 3.0:
                            pct = (downloaded / expected_size) * 100
                            print(f"  %{pct:.1f} ({downloaded / (1024**2):.1f} / {expected_size / (1024**2):.1f} MB)", flush=True)
                            last_report = now

            if part.stat().st_size == expected_size:
                if target.exists():
                    target.unlink()
                part.replace(target)
                print(f"[TAMAM] {item['name']} indirildi ve boyut dogrulandi.", flush=True)
                return True
            else:
                print(f"[UYARI] Boyut uyusmuyor: {part.stat().st_size} != {expected_size}", flush=True)
        except Exception as e:
            print(f"[HATA] Indirme hatasi (deneme {attempt}/{RETRIES}): {e}", flush=True)
            time.sleep(min(5 * attempt, 20))

    return False


def main() -> int:
    QWEN_EDIT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"VideoTurko Qwen-Image-Edit-2509 Kurulumu -> {QWEN_EDIT_DIR}", flush=True)
    for item in QWEN_EDIT_FILES:
        if not download_file(item):
            print(f"[BASARISIZ] {item['name']} indirilemedi.", flush=True)
            return 1
    print("\n[HAZIR] Tum Qwen-Image-Edit-2509 dosyalari indirildi ve dogrulandi.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
