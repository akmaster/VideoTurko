#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VideoTurko - Yerel LLM Hazırlık ve Yönetim Modülü (Qwen 2.5 7B Instruct)
Ollama bağımlılığı olmadan VideoTurko içine gömülü llama-cli ve GGUF modelini kurar,
doğrular ve test eder.
"""

import os
import sys
import json
import time
import zipfile
import hashlib
import urllib.request
import subprocess
from pathlib import Path

# Sabit yollar
SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_DIR = SCRIPT_DIR.parent
ENGINE_LLM_DIR = ROOT_DIR / "engine" / "llm"
MODEL_LLM_DIR = ROOT_DIR / "model" / "llm"

# Resmi İndirme Kaynakları
LLAMA_CUDA_ZIP_URL = "https://github.com/ggerganov/llama.cpp/releases/download/b12716/llama-b12716-bin-win-cuda-12.4-x64.zip"
LLAMA_CUDART_ZIP_URL = "https://github.com/ggerganov/llama.cpp/releases/download/b12716/cudart-llama-bin-win-cuda-12.4-x64.zip"

MODEL_FILENAME = "Qwen2.5-7B-Instruct-Q4_K_M.gguf"
MODEL_URL = f"https://huggingface.co/bartowski/Qwen2.5-7B-Instruct-GGUF/resolve/main/{MODEL_FILENAME}"
MODEL_EXPECTED_SIZE = 4683074240  # 4.36 GiB
MODEL_EXPECTED_SHA256 = "65b8fcd92af6b4fefa935c625d1ac27ea29dcb6ee14589c55a8f115ceaaa1423"

MODEL_CATALOG = {
    "censored": {
        "label": "Sansürlü (Resmi Qwen 2.5 7B Instruct Q4_K_M)",
        "filename": MODEL_FILENAME,
        "url": MODEL_URL,
        "size": MODEL_EXPECTED_SIZE,
        "sha256": MODEL_EXPECTED_SHA256,
    },
    "uncensored": {
        "label": "Sansürsüz (Qwen 2.5 7B Instruct Abliterated v2 i1-Q5_K_M)",
        "filename": "Qwen2.5-7B-Instruct-abliterated-v2.i1-Q5_K_M.gguf",
        "url": "https://huggingface.co/mradermacher/Qwen2.5-7B-Instruct-abliterated-v2-i1-GGUF/resolve/main/Qwen2.5-7B-Instruct-abliterated-v2.i1-Q5_K_M.gguf",
        "size": 5444832512,  # 5.07 GiB
        "sha256": "2b15def933d4e03a75c8287b7c3d245021246fc497e248f4482aaf88eebd481a",
    },
}


def format_bytes(num_bytes: int) -> str:
    """Bayt miktarını insan tarafından okunabilir birime dönüştürür."""
    if num_bytes < 1024:
        return f"{num_bytes} B"
    elif num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.2f} KB"
    elif num_bytes < 1024 * 1024 * 1024:
        return f"{num_bytes / (1024 * 1024):.2f} MB"
    else:
        return f"{num_bytes / (1024 * 1024 * 1024):.2f} GB"


def download_with_progress(url: str, dest_path: Path, expected_size: int = 0) -> bool:
    """İlerleme çubuğu ve devam edebilme (.part) desteğiyle dosya indirir."""
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    part_path = dest_path.with_suffix(dest_path.suffix + ".part")
    
    headers = {"User-Agent": "VideoTurko-LLM-Installer/1.0"}
    existing_bytes = 0
    if part_path.exists():
        existing_bytes = part_path.stat().st_size
        headers["Range"] = f"bytes={existing_bytes}-"
        print(f"[*] Kaldığı yerden devam ediliyor ({format_bytes(existing_bytes)})...")

    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            code = response.getcode()
            if code == 206:
                total_bytes = existing_bytes + int(response.headers.get("Content-Length", 0))
                mode = "ab"
            else:
                total_bytes = int(response.headers.get("Content-Length", expected_size or 0))
                mode = "wb"
                existing_bytes = 0

            downloaded = existing_bytes
            start_time = time.time()
            last_print = 0

            with open(part_path, mode) as f:
                while True:
                    chunk = response.read(1024 * 1024)  # 1 MB chunk
                    if not chunk:
                        break
                    f.write(chunk)
                    downloaded += len(chunk)
                    now = time.time()
                    if now - last_print >= 0.5:
                        elapsed = now - start_time
                        speed = (downloaded - existing_bytes) / elapsed if elapsed > 0 else 0
                        pct = (downloaded / total_bytes * 100) if total_bytes > 0 else 0
                        speed_str = f"{format_bytes(int(speed))}/s"
                        print(f"\rİndiriliyor: %{pct:.1f} ({format_bytes(downloaded)} / {format_bytes(total_bytes)}) - {speed_str}   ", end="", flush=True)
                        last_print = now

            print(f"\n[+] İndirme tamamlandı: {dest_path.name}")
        
        # .part dosyasını hedef dosyaya taşı
        if dest_path.exists():
            dest_path.unlink()
        part_path.rename(dest_path)
        return True
    except Exception as e:
        print(f"\n[!] İndirme hatası: {e}")
        return False


def verify_sha256(file_path: Path, expected_hash: str) -> bool:
    """Dosyanın SHA256 özetini kontrol eder."""
    if not file_path.exists():
        return False
    print(f"[*] SHA256 doğrulanıyor: {file_path.name}...")
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(4 * 1024 * 1024):
            h.update(chunk)
    calculated = h.hexdigest().lower()
    match = calculated == expected_hash.lower()
    if match:
        print(f"[+] SHA256 Doğrulandı: {calculated[:16]}... OK")
    else:
        print(f"[!] SHA256 Uyuşmazlığı! Beklenen: {expected_hash}, Hesaplanan: {calculated}")
    return match


def install_engine() -> bool:
    """llama.cpp Windows CUDA motorunu indirir ve engine/llm klasörüne açar."""
    ENGINE_LLM_DIR.mkdir(parents=True, exist_ok=True)
    cli_path = ENGINE_LLM_DIR / "llama-cli.exe"
    if cli_path.exists():
        print(f"[+] Çıkarım motoru zaten mevcut: {cli_path}")
        return True

    temp_zip = ENGINE_LLM_DIR / "llama_cuda.zip"
    print(f"[*] Çıkarım motoru indiriliyor: {LLAMA_CUDA_ZIP_URL}...")
    if not download_with_progress(LLAMA_CUDA_ZIP_URL, temp_zip):
        return False

    print("[*] Arşiv ayıklanıyor...")
    try:
        with zipfile.ZipFile(temp_zip, "r") as z:
            z.extractall(ENGINE_LLM_DIR)
        temp_zip.unlink(missing_ok=True)
    except Exception as e:
        print(f"[!] Arşiv ayıklama hatası: {e}")
        return False

    # cudart dll'lerini de kontrol et (cublas64_12.dll vb.)
    cublas_path = ENGINE_LLM_DIR / "cublas64_12.dll"
    if not cublas_path.exists():
        # VideoTurko'nun kendi engine/bin klasöründe varsa oradan kopyala
        vt_engine_bin = ROOT_DIR / "engine" / "bin"
        copied_any = False
        for dll_name in ["cublas64_12.dll", "cublasLt64_12.dll", "cudart64_12.dll"]:
            src = vt_engine_bin / dll_name
            dst = ENGINE_LLM_DIR / dll_name
            if src.exists() and not dst.exists():
                import shutil
                shutil.copy2(src, dst)
                copied_any = True
                print(f"[+] Paylaşılan CUDA DLL aktarıldı: {dll_name}")
        
        # Eğer engine/bin'de yoksa resmi cudart paketinden indir
        if not (ENGINE_LLM_DIR / "cublas64_12.dll").exists():
            print("[*] CUDA çalışma zamanı kütüphaneleri indiriliyor...")
            temp_cudart_zip = ENGINE_LLM_DIR / "llama_cudart.zip"
            if download_with_progress(LLAMA_CUDART_ZIP_URL, temp_cudart_zip):
                with zipfile.ZipFile(temp_cudart_zip, "r") as z:
                    z.extractall(ENGINE_LLM_DIR)
                temp_cudart_zip.unlink(missing_ok=True)

    print(f"[+] Çıkarım motoru başarıyla kuruldu: {cli_path}")
    return True


def install_model(variant: str = "censored") -> bool:
    """Seçilen Qwen 2.5 7B GGUF modelini indirir ve model/llm klasörüne yerleştirir."""
    if variant not in MODEL_CATALOG:
        print(f"[!] Geçersiz model varyantı: {variant}")
        return False
    spec = MODEL_CATALOG[variant]
    MODEL_LLM_DIR.mkdir(parents=True, exist_ok=True)
    model_path = MODEL_LLM_DIR / spec["filename"]
    if model_path.exists() and model_path.stat().st_size == spec["size"]:
        print(f"[+] Model dosyası zaten mevcut ({format_bytes(spec['size'])}): {model_path.name}")
        return True

    print(f"[*] {spec['label']} indiriliyor ({format_bytes(spec['size'])})...")
    if not download_with_progress(spec["url"], model_path, spec["size"]):
        return False

    return verify_sha256(model_path, spec["sha256"])


def check_status() -> dict:
    """Motor ve modellerin mevcut durumunu raporlar."""
    cli_path = ENGINE_LLM_DIR / "llama-cli.exe"
    engine_ready = cli_path.exists()

    models_info = {}
    for key, spec in MODEL_CATALOG.items():
        mpath = MODEL_LLM_DIR / spec["filename"]
        ok = mpath.exists() and mpath.stat().st_size == spec["size"]
        models_info[key] = {
            "installed": ok,
            "path": str(mpath) if ok else None,
            "size": mpath.stat().st_size if mpath.exists() else 0,
            "filename": spec["filename"],
        }

    default_ok = models_info["censored"]["installed"]
    status = {
        "engine_installed": engine_ready,
        "engine_path": str(cli_path) if engine_ready else None,
        "model_installed": default_ok,
        "model_path": models_info["censored"]["path"],
        "model_size": models_info["censored"]["size"],
        "models": models_info,
        "ready": engine_ready and (default_ok or models_info["uncensored"]["installed"]),
    }
    return status


def extract_assistant_text(raw_output: str) -> str:
    """llama-cli çıktısından banner, prompt yankısı ve telemetri satırlarını temizler."""
    if "[ Prompt:" in raw_output:
        raw_output = raw_output.split("[ Prompt:")[0]
    if "\nExiting..." in raw_output:
        raw_output = raw_output.split("\nExiting...")[0]

    if "... (truncated)" in raw_output:
        raw_output = raw_output.split("... (truncated)")[-1]
    elif "<|im_start|>assistant" in raw_output:
        raw_output = raw_output.split("<|im_start|>assistant")[-1]
    elif "> " in raw_output:
        lines = raw_output.splitlines()
        last_prompt_idx = -1
        for idx, line in enumerate(lines):
            if line.startswith("> "):
                last_prompt_idx = idx
        if last_prompt_idx != -1:
            raw_output = "\n".join(lines[last_prompt_idx+1:])

    for stop_tok in ["<|im_end|>", "<|endoftext|>", "<|im_start|>"]:
        if stop_tok in raw_output:
            raw_output = raw_output.split(stop_tok)[0]

    return raw_output.strip()


def test_inference(prompt_tr: str = "Gün batımında deniz kenarında koşan beyaz bir at", variant: str = "censored") -> str:
    """LLM çıkarımını test eder ve Türkçe promptu VideoTurko sinematik İngilizceye çevirir."""
    status = check_status()
    m_info = status.get("models", {}).get(variant, {})
    if not status["engine_installed"] or not m_info.get("installed"):
        print(f"[!] Motor veya '{variant}' modeli henüz hazır değil!")
        return ""

    cli_path = Path(status["engine_path"])
    model_path = Path(m_info["path"])

    system_prompt = (
        "You are an expert AI cinematography prompt engineer specialized in VideoTurko and MiniMax H3. "
        "Transform the user's Turkish scene idea into a single, highly detailed, professional cinematic English video prompt. "
        "Requirements:\n"
        "1. Write exactly one continuous scene paragraph without cuts.\n"
        "2. Include smooth camera movement (dolly, pan, tracking shot), realistic lighting (golden hour, volumetric, dramatic), atmosphere, and realistic textures.\n"
        "3. Natural 24 FPS tempo.\n"
        "4. End with an 'audio: ...' sentence describing realistic layered sound effects and ambient noise.\n"
        "5. Output ONLY the raw final English prompt, no explanations, no quotes, no markdown formatting."
    )

    full_prompt = (
        f"<|im_start|>system\n{system_prompt}<|im_end|>\n"
        f"<|im_start|>user\n{prompt_tr}<|im_end|>\n"
        f"<|im_start|>assistant\n"
    )

    # Geçici girdi dosyası ile güvenli besleme (Shell injection engeli)
    temp_prompt_file = ROOT_DIR / "engine" / "llm" / "temp_prompt.txt"
    with open(temp_prompt_file, "w", encoding="utf-8") as f:
        f.write(full_prompt)

    cmd = [
        str(cli_path),
        "-m", str(model_path),
        "-f", str(temp_prompt_file),
        "-ngl", "99",              # Tüm katmanlar GPU VRAM'ine
        "-c", "2048",              # Hızlı bağlam
        "-n", "256",               # Azami token
        "--temp", "0.7",
        "--top-p", "0.9",
        "-st",                     # Single turn: üretimi bitirip hemen kapan
        "-b", "512"
    ]

    print(f"[*] Çıkarım başlatılıyor (GPU RTX 3070 Ti)...")
    start_time = time.time()
    try:
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=45,
            cwd=str(cli_path.parent)
        )
        elapsed = time.time() - start_time
        temp_prompt_file.unlink(missing_ok=True)

        if result.returncode != 0:
            print(f"[!] llama-cli hata verdi (Kod: {result.returncode}):")
            print(result.stderr[:500])
            return ""

        output = extract_assistant_text(result.stdout)

        print(f"[+] Çıkarım {elapsed:.2f} saniyede tamamlandı! (VRAM sıfırlandı)")
        print(f"\n--- Üretilen Prompt ---\n{output}\n------------------------")
        return output
    except Exception as e:
        print(f"[!] Test hatası: {e}")
        temp_prompt_file.unlink(missing_ok=True)
        return ""


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="VideoTurko Yerel LLM Kurulum ve Yönetim Aracı")
    parser.add_argument("--durum", action="store_true", help="Motor ve model durumunu gösterir")
    parser.add_argument("--indir-motor", action="store_true", help="Sadece llama.cpp motorunu indirir")
    parser.add_argument("--indir-model", action="store_true", help="Resmi (sansürlü) Qwen 2.5 7B modelini indirir")
    parser.add_argument("--indir-sansursuz", action="store_true", help="Sansürsüz (abliterated v2 i1-Q5_K_M) modeli indirir")
    parser.add_argument("--model", choices=["censored", "uncensored"], default="censored", help="Test için kullanılacak model varyantı")
    parser.add_argument("--hepsi", action="store_true", help="Motor ve her iki modeli kurup test eder")
    parser.add_argument("--test", type=str, nargs="?", const="Gün batımında deniz kenarında koşan beyaz bir at", help="Test çıkarımı yapar")
    args = parser.parse_args()

    if args.durum:
        print(json.dumps(check_status(), indent=2, ensure_ascii=False))
    elif args.indir_motor:
        install_engine()
    elif args.indir_model:
        install_model("censored")
    elif args.indir_sansursuz:
        install_model("uncensored")
    elif args.hepsi:
        print("=== 1/3 Motor Kurulumu ===")
        ok_eng = install_engine()
        print("\n=== 2/3 Modellerin Kurulumu ===")
        ok_c = install_model("censored")
        ok_u = install_model("uncensored")
        if ok_eng and ok_c:
            print("\n=== 3/3 GPU Çıkarım Testi ===")
            test_inference(variant="uncensored" if ok_u else "censored")
    elif args.test:
        test_inference(args.test, variant=args.model)
    else:
        parser.print_help()
