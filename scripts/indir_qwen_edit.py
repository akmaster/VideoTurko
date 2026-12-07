"""
VideoTurko - Qwen-Image-Edit-2509 (Q4_K_M GGUF) Model Downloader
Downloads Qwen-Image-Edit-2509 Q4_K_M, Qwen2.5-VL-7B-Instruct Q4_K_M,
mmproj-Qwen2.5-VL-7B-Instruct-Q8_0, and qwen_image_vae.safetensors
with 8-connection parallel Range downloads, resumable .part/.seg files,
and byte-size verification.
"""
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QWEN_EDIT_DIR = ROOT / "model" / "qwen_image_edit"
CHUNK = 2 * 1024 * 1024
RETRIES = 6
PARALLEL_WORKERS = 12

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


def _download_segment(url: str, seg_path: Path, seg_start: int, seg_end: int, progress_cb) -> bool:
    seg_total = seg_end - seg_start + 1
    for attempt in range(1, RETRIES + 1):
        have = seg_path.stat().st_size if seg_path.is_file() else 0
        if have == seg_total:
            return True
        if have > seg_total:
            seg_path.unlink()
            have = 0

        req_start = seg_start + have
        headers = {
            "User-Agent": "VideoTurko-QwenEdit-Setup/2",
            "Range": f"bytes={req_start}-{seg_end}",
        }
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                status = getattr(resp, "status", 200)
                if status != 206:
                    return False
                with open(seg_path, "ab") as f:
                    while True:
                        buf = resp.read(CHUNK)
                        if not buf:
                            break
                        f.write(buf)
                        progress_cb(len(buf))
            if seg_path.is_file() and seg_path.stat().st_size == seg_total:
                return True
        except Exception as e:
            print(f"[UYARI] Parca hatasi ({seg_path.name}, deneme {attempt}/{RETRIES}): {e}", flush=True)
            time.sleep(min(3 * attempt, 15))
    return False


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

    have_base = part.stat().st_size if part.is_file() else 0
    if have_base > expected_size:
        part.unlink()
        have_base = 0

    if have_base == expected_size:
        if target.exists():
            target.unlink()
        part.replace(target)
        print(f"[TAMAM] {item['name']} zaten tam boyutta, dogrulandi.", flush=True)
        return True

    remaining = expected_size - have_base
    workers = PARALLEL_WORKERS if remaining > 32 * 1024 * 1024 else 1
    print(f"[PARALEL] Mevcut: {have_base / (1024**2):.1f} MB | Kalan: {remaining / (1024**2):.1f} MB | Baglanti: {workers}x", flush=True)

    # Split remaining bytes into `workers` segments
    seg_size = remaining // workers
    segments = []
    cur = have_base
    for idx in range(workers):
        s_end = (expected_size - 1) if idx == workers - 1 else (cur + seg_size - 1)
        seg_file = QWEN_EDIT_DIR / f"{item['name']}.seg_{idx}"
        segments.append((idx, seg_file, cur, s_end))
        cur = s_end + 1

    # Account for already downloaded bytes in segments
    seg_existing = sum((sf.stat().st_size if sf.is_file() else 0) for _, sf, _, _ in segments)
    lock = threading.Lock()
    state = {"downloaded": have_base + seg_existing, "session_bytes": 0, "t0": time.time(), "last": time.time()}

    def on_bytes(n: int):
        with lock:
            state["downloaded"] += n
            state["session_bytes"] += n
            now = time.time()
            if now - state["last"] >= 3.0:
                dt = max(now - state["t0"], 0.1)
                speed = (state["session_bytes"] / (1024 * 1024)) / dt
                pct = (state["downloaded"] / expected_size) * 100
                print(
                    f"  %{pct:.1f} ({state['downloaded'] / (1024**2):.1f} / {expected_size / (1024**2):.1f} MB) | Hiz: {speed:.2f} MB/sn",
                    flush=True,
                )
                state["last"] = now

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = [pool.submit(_download_segment, url, sf, s_start, s_end, on_bytes) for _, sf, s_start, s_end in segments]
        results = [f.result() for f in futs]

    if not all(results):
        print(f"[HATA] Bazi paralel parcalar indirilemedi: {item['name']}", flush=True)
        return False

    print(f"[BIRLESTIRILIYOR] {len(segments)} parca birlestiriliyor...", flush=True)
    with open(part, "ab") as out_f:
        for _, sf, _, _ in segments:
            with open(sf, "rb") as in_f:
                while True:
                    b = in_f.read(8 * 1024 * 1024)
                    if not b:
                        break
                    out_f.write(b)
            sf.unlink(missing_ok=True)

    if part.stat().st_size == expected_size:
        if target.exists():
            target.unlink()
        part.replace(target)
        print(f"[TAMAM] {item['name']} indirildi ve boyut dogrulandi.", flush=True)
        return True

    print(f"[HATA] Birlestirme sonrasi boyut uyusmuyor: {part.stat().st_size} != {expected_size}", flush=True)
    return False


def main() -> int:
    QWEN_EDIT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"VideoTurko Qwen-Image-Edit-2509 Kurulumu (8x Paralel) -> {QWEN_EDIT_DIR}", flush=True)
    for item in QWEN_EDIT_FILES:
        if not download_file(item):
            print(f"[BASARISIZ] {item['name']} indirilemedi.", flush=True)
            return 1
    print("\n[HAZIR] Tum Qwen-Image-Edit-2509 dosyalari indirildi ve dogrulandi.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
