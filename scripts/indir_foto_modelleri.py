"""
VideoTurko - Ek Fotograf Modelleri Indiricisi (CHG-123)

  --realvis   RealVisXL V5.0 (SDXL, fp16) + SDXL VAE fp16-fix  -> model/realvis_xl/
  --qwen2511  Qwen-Image-Edit-2511 Q4_K_M GGUF                 -> model/qwen_image_edit/

Bayrak verilmezse ikisi de indirilir. Qwen-Image-Edit-2511, 2509 ile ayni
Qwen2.5-VL kodlayicisini, mmproj ve VAE dosyalarini kullanir; bunlar icin
once `python scripts/indir_qwen_edit.py` calismis olmalidir.

Dosyalar sabitlenmis Hugging Face revizyonlarindan indirilir. Boyut, sunucunun
bildirdigi Content-Length ile; bilinen dosyalarda ayrica SHA-256 ile dogrulanir.
Indirme .part dosyasina yapilir ve kesilirse kaldigi yerden devam eder.

Lisanslar (kullanici adina kabul EDILMEZ, indirmeden once okuyun):
  RealVisXL V5.0          : CreativeML OpenRAIL++-M
  sdxl-vae-fp16-fix       : MIT
  Qwen-Image-Edit-2511    : Apache-2.0
"""
import argparse
import hashlib
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODEL_DIR = ROOT / "model"
CHUNK = 2 * 1024 * 1024
RETRIES = 6
UA = "VideoTurko-FotoModel-Setup/1"

REALVIS_FILES = [
    {
        "dir": "realvis_xl",
        "name": "RealVisXL_V5.0_fp16.safetensors",
        "url": "https://huggingface.co/SG161222/RealVisXL_V5.0/resolve/73292f224427c47770ca965294f8f33576cac71b/RealVisXL_V5.0_fp16.safetensors",
        "sha256": "6a35a7855770ae9820a3c931d4964c3817b6d9e3c6f9c4dabb5b3a94e5643b80",
        "desc": "RealVisXL V5.0 fotogercekci SDXL checkpoint (fp16, ~6.9 GB)",
        "license": "CreativeML OpenRAIL++-M",
    },
    {
        "dir": "realvis_xl",
        "name": "sdxl_vae_fp16_fix.safetensors",
        "url": "https://huggingface.co/madebyollin/sdxl-vae-fp16-fix/resolve/main/sdxl_vae.safetensors",
        "sha256": None,
        "desc": "SDXL VAE fp16-fix (fp16'da siyah/NaN gorsel sorununu onler, ~335 MB)",
        "license": "MIT",
    },
]

QWEN2511_FILES = [
    {
        "dir": "qwen_image_edit",
        "name": "qwen-image-edit-2511-Q4_K_M.gguf",
        "url": "https://huggingface.co/unsloth/Qwen-Image-Edit-2511-GGUF/resolve/52838251db242ddd8e8d0118de36c71006d7c397/qwen-image-edit-2511-Q4_K_M.gguf",
        "sha256": None,
        "desc": "Qwen-Image-Edit-2511 kimlik tutarliligi iyilestirilmis duzenleme modeli (Q4_K_M, ~12.8 GB)",
        "license": "Apache-2.0",
    },
]

QWEN_SHARED = ["Qwen2.5-VL-7B-Instruct-Q4_K_M.gguf", "mmproj-Qwen2.5-VL-7B-Instruct-Q8_0.gguf", "qwen_image_vae.safetensors"]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(8 * 1024 * 1024)
            if not b:
                break
            h.update(b)
    return h.hexdigest().lower()


def remote_size(url: str) -> int | None:
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            val = resp.headers.get("Content-Length")
            return int(val) if val else None
    except Exception as e:
        print(f"[UYARI] Boyut sorgulanamadi: {e}", flush=True)
        return None


class _Progress:
    """Tum parcalarin toplam ilerlemesini 5 sn'de bir tek satirda basar."""

    def __init__(self, base: int, total: int):
        self.lock = threading.Lock()
        self.base = base
        self.done = base
        self.total = total
        self.t0 = self.last = time.time()

    def add(self, n: int) -> None:
        with self.lock:
            self.done += n
            now = time.time()
            if now - self.last >= 5.0:
                speed = (self.done - self.base) / max(1.0, now - self.t0) / (1024 * 1024)
                left = (self.total - self.done) / (speed * 1024 * 1024) if speed > 0 else 0
                print(f"[{self.done * 100 / self.total:5.1f}%] {self.done / (1024**2):.0f} / {self.total / (1024**2):.0f} MB | {speed:.1f} MB/s | kalan ~{left / 60:.0f} dk", flush=True)
                self.last = now


def _download_segment(url: str, seg_path: Path, seg_start: int, seg_end: int, prog: _Progress) -> bool:
    """[seg_start, seg_end] (dahil) araligini seg_path'e indirir; kendi devam etme destegi var.
    Sunucu 206 donmezse False doner (cagiran tek akisa duser)."""
    seg_total = seg_end - seg_start + 1
    for attempt in range(1, RETRIES + 1):
        have = seg_path.stat().st_size if seg_path.is_file() else 0
        if have == seg_total:
            return True
        if have > seg_total:
            seg_path.unlink()
            have = 0
        headers = {"User-Agent": UA, "Range": f"bytes={seg_start + have}-{seg_end}"}
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=60) as resp:
                if getattr(resp, "status", 200) != 206:
                    raise _No206()
                with open(seg_path, "ab") as f:
                    while True:
                        buf = resp.read(CHUNK)
                        if not buf:
                            break
                        f.write(buf)
                        prog.add(len(buf))
            if seg_path.stat().st_size == seg_total:
                return True
        except _No206:
            raise
        except Exception as e:
            print(f"[UYARI] Parca hatasi ({seg_path.name}, deneme {attempt}/{RETRIES}): {e}", flush=True)
            time.sleep(min(3 * attempt, 15))
    return False


class _No206(Exception):
    pass


def _seg_count(remaining: int, parca: int) -> int:
    return max(1, min(parca, remaining // (4 * 1024 * 1024) or 1))


def _salvage_segments(part: Path, expected_size: int, parca: int) -> None:
    """Farkli parca sayisiyla yarim kalmis bir onceki calismanin .seg dosyalarindan,
    .part'in sonundan itibaren kesintisiz olan kismi .part'a ekler. Duzene artik
    uymayan (bosluk birakan) .seg dosyalari yeniden indirilecegi icin kaldirilir."""
    while True:
        have = part.stat().st_size if part.is_file() else 0
        layouts = {}
        for sp in part.parent.glob(part.name + ".*.seg*of*"):
            try:
                start_s, rest = sp.name[len(part.name) + 1:].split(".seg", 1)
                i_s, n_s = rest.split("of", 1)
                layouts.setdefault((int(start_s), int(n_s)), {})[int(i_s)] = sp
            except ValueError:
                continue
        match = [k for k in layouts if k[0] == have]
        if not match:
            # Baslangici .part sonuyla uyusmayan eski parcalar kullanilamaz.
            for files in layouts.values():
                for sp in files.values():
                    sp.unlink(missing_ok=True)
            return
        start, n = match[0]
        files = layouts.pop((start, n))
        remaining = expected_size - start
        step = remaining // n
        # Bu duzen zaten mevcut parca sayisiyla ayniysa dokunma; _parallel_fill devam ettirir.
        if n == _seg_count(remaining, parca):
            return
        with open(part, "ab") as out:
            for i in range(n):
                sp = files.get(i)
                seg_len = (expected_size - (start + i * step)) if i == n - 1 else step
                got = sp.stat().st_size if sp else 0
                if sp:
                    with open(sp, "rb") as inp:
                        while True:
                            b = inp.read(8 * 1024 * 1024)
                            if not b:
                                break
                            out.write(b)
                if got < seg_len:
                    break
        print(f"[KURTARMA] Onceki {n} parcali duzenden {(part.stat().st_size - start) / (1024**2):.0f} MB .part'a eklendi.", flush=True)
        for sp in files.values():
            sp.unlink(missing_ok=True)


def _parallel_fill(url: str, part: Path, expected_size: int, parca: int) -> bool:
    """.part dosyasinin eksik kismini [boyut, toplam) parca sayisi kadar araliga bolup
    paralel indirir, sirayla .part'a ekler. 206 yoksa False doner."""
    _salvage_segments(part, expected_size, parca)
    have = part.stat().st_size if part.is_file() else 0
    remaining = expected_size - have
    if remaining <= 0:
        return True
    # Baslangic noktasi ve parca sayisi .seg adina yazilir; ayni ayarla yeniden
    # baslatilinca parcalar kaldigi yerden devam eder.
    n = _seg_count(remaining, parca)
    step = remaining // n
    segs = []
    for i in range(n):
        s = have + i * step
        e = expected_size - 1 if i == n - 1 else have + (i + 1) * step - 1
        segs.append((part.with_name(f"{part.name}.{have}.seg{i}of{n}"), s, e))
    already = sum(min(sp.stat().st_size, e - s + 1) for sp, s, e in segs if sp.is_file())
    prog = _Progress(have + already, expected_size)
    print(f"[PARALEL] {n} baglanti, kalan {remaining / (1024**2):.0f} MB", flush=True)
    with ThreadPoolExecutor(max_workers=n) as pool:
        futs = [pool.submit(_download_segment, url, sp, s, e, prog) for sp, s, e in segs]
        results = []
        for f in futs:
            try:
                results.append(f.result())
            except _No206:
                results.append(None)
    if any(r is None for r in results):
        return False
    if not all(results):
        raise RuntimeError("Bazi paralel parcalar indirilemedi")
    print(f"[BIRLESTIRILIYOR] {n} parca .part dosyasina ekleniyor...", flush=True)
    with open(part, "ab") as out:
        for sp, _, _ in segs:
            with open(sp, "rb") as inp:
                while True:
                    b = inp.read(8 * 1024 * 1024)
                    if not b:
                        break
                    out.write(b)
    for sp, _, _ in segs:
        sp.unlink(missing_ok=True)
    return True


def _single_fill(url: str, part: Path, expected_size: int, attempt: int) -> None:
    have = part.stat().st_size if part.is_file() else 0
    headers = {"User-Agent": UA}
    mode = "wb"
    if 0 < have < expected_size:
        headers["Range"] = f"bytes={have}-"
        mode = "ab"
        print(f"[DEVAM] {have / (1024**2):.1f} MB'tan devam (deneme {attempt}/{RETRIES})", flush=True)
    if have >= expected_size:
        return
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as resp:
        if have and getattr(resp, "status", 200) != 206:
            have, mode = 0, "wb"
        prog = _Progress(have, expected_size)
        with open(part, mode) as f:
            while True:
                chunk = resp.read(CHUNK)
                if not chunk:
                    break
                f.write(chunk)
                prog.add(len(chunk))


def download_file(item: dict, parca: int = 12) -> bool:
    folder = MODEL_DIR / item["dir"]
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / item["name"]
    part = folder / (item["name"] + ".part")
    expected_sha = (item.get("sha256") or "").lower() or None

    expected_size = remote_size(item["url"])
    if target.is_file():
        if expected_size is None or target.stat().st_size == expected_size:
            if expected_sha is None or sha256_file(target) == expected_sha:
                print(f"[TAMAM] {item['name']} zaten mevcut - {item['desc']}", flush=True)
                return True
        print(f"[UYARI] {item['name']} dogrulanamadi, yeniden indirilecek.", flush=True)
        target.unlink()
    if expected_size is None:
        print(f"[HATA] {item['name']} icin sunucu boyutu alinamadi; indirme dogrulanamaz.", flush=True)
        return False

    print(f"\n[INDIRILIYOR] {item['name']} ({item['desc']})", flush=True)
    print(f"Lisans: {item['license']}", flush=True)
    print(f"Hedef: {target} | Boyut: {expected_size / (1024**3):.2f} GiB", flush=True)

    use_parallel = parca > 1
    for attempt in range(1, RETRIES + 1):
        have = part.stat().st_size if part.is_file() else 0
        if have > expected_size:
            part.unlink()
            have = 0
        try:
            if use_parallel:
                if not _parallel_fill(item["url"], part, expected_size, parca):
                    print("[UYARI] Sunucu 206 (Range) vermedi; tek akisa geciliyor.", flush=True)
                    use_parallel = False
                    _single_fill(item["url"], part, expected_size, attempt)
            else:
                _single_fill(item["url"], part, expected_size, attempt)
            if part.stat().st_size != expected_size:
                raise RuntimeError(f"Boyut uyusmuyor: {part.stat().st_size} != {expected_size}")
            if expected_sha:
                print(f"[DOGRULAMA] {item['name']} SHA-256 hesaplaniyor...", flush=True)
                actual = sha256_file(part)
                if actual != expected_sha:
                    part.unlink()
                    raise RuntimeError(f"SHA-256 uyusmuyor: {actual} != {expected_sha}")
            part.replace(target)
            print(f"[BASARILI] {item['name']} tamamlandi.", flush=True)
            return True
        except Exception as e:
            print(f"[HATA] Deneme {attempt}/{RETRIES} basarisiz ({item['name']}): {e}", flush=True)
            if attempt < RETRIES:
                time.sleep(min(2 * attempt, 10))
    return False


def main(argv: list[str] | None = None) -> bool:
    ap = argparse.ArgumentParser(description="VideoTurko ek fotograf modelleri indiricisi")
    ap.add_argument("--realvis", action="store_true", help="RealVisXL V5.0 (SDXL) indir")
    ap.add_argument("--qwen2511", action="store_true", help="Qwen-Image-Edit-2511 Q4_K_M indir")
    ap.add_argument("--parca", type=int, default=12, help="Paralel Range baglanti sayisi (1 = eski tek akis)")
    args = ap.parse_args(argv)
    want_realvis = args.realvis or not (args.realvis or args.qwen2511)
    want_qwen = args.qwen2511 or not (args.realvis or args.qwen2511)

    items = (REALVIS_FILES if want_realvis else []) + (QWEN2511_FILES if want_qwen else [])
    print("=" * 65, flush=True)
    print("VideoTurko - Ek Fotograf Modelleri Indiricisi", flush=True)
    print("Lisanslar sizin adiniza kabul edilmez; dosya basindaki listeye bakin.", flush=True)
    print("=" * 65, flush=True)
    ok = all([download_file(it, args.parca) for it in items])
    if want_qwen:
        missing = [n for n in QWEN_SHARED if not (MODEL_DIR / "qwen_image_edit" / n).is_file()]
        if missing:
            print(f"[UYARI] 2511 icin ortak dosyalar eksik: {', '.join(missing)}. Once: python scripts/indir_qwen_edit.py", flush=True)
            ok = False
    print("\n[SONUC] " + ("Tum dosyalar hazir." if ok else "Bazi dosyalar eksik veya hatali."), flush=True)
    return ok


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
