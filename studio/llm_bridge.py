# -*- coding: utf-8 -*-
"""
VideoTurko Studio — Yerel Qwen 2.5 7B Instruct LLM Köprüsü.
Ollama bağımlılığı olmadan gömülü llama-cli ile istem zenginleştirme,
TR->EN çeviri ve çoklu sahne senaryo üretimi yapar.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
ENGINE_LLM_DIR = ROOT / "engine" / "llm"
MODEL_LLM_DIR = ROOT / "model" / "llm"

MODEL_CATALOG = {
    "censored": {
        "label": "Sansürlü (Qwen 2.5 7B Instruct Q4_K_M)",
        "filename": "Qwen2.5-7B-Instruct-Q4_K_M.gguf",
        "size_str": "4.36 GiB",
    },
    "uncensored": {
        "label": "Sansürsüz (Qwen 2.5 7B Abliterated v2 i1-Q5_K_M)",
        "filename": "Qwen2.5-7B-Instruct-abliterated-v2.i1-Q5_K_M.gguf",
        "size_str": "5.07 GiB",
    },
}

ALLOWED_PROMPT_MODES = (
    "cinematic",
    "slices",
    "photo",
    "realistic_raw",
    "translate_only",
    "short",
)
ALLOWED_FRAME_REFS = ("none", "init_only", "end_only", "flf_both")
ALLOWED_VISUAL_STYLES = (
    "auto",
    "cinema_35mm",
    "zero_fx",
    "cyberpunk",
    "animation_3d",
    "documentary",
)
ALLOWED_MODEL_VARIANTS = ("censored", "uncensored")

CF = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0


def _find_llama_cli() -> Path | None:
    cand = ENGINE_LLM_DIR / ("llama-cli.exe" if sys.platform == "win32" else "llama-cli")
    if cand.is_file():
        return cand
    return None


def _find_model_file(variant: str = "censored") -> Path | None:
    v = variant if variant in ALLOWED_MODEL_VARIANTS else "censored"
    fname = MODEL_CATALOG[v]["filename"]
    cand = MODEL_LLM_DIR / fname
    if cand.is_file():
        return cand
    return None


def check_llm_ready(variant: str = "censored") -> dict[str, Any]:
    """Checks availability of embedded llama-cli and Qwen 2.5 7B GGUF models."""
    cli = _find_llama_cli()
    variants_info: dict[str, Any] = {}
    for vkey, meta in MODEL_CATALOG.items():
        mp = _find_model_file(vkey)
        variants_info[vkey] = {
            "ready": bool(cli and mp),
            "installed": bool(mp),
            "path": str(mp or (MODEL_LLM_DIR / meta["filename"])),
            "size": meta["size_str"],
            "label": meta["label"],
        }

    sel = variant if variant in ALLOWED_MODEL_VARIANTS else "censored"
    sel_info = variants_info[sel]
    return {
        "ready": bool(cli and sel_info["installed"]),
        "engine_installed": bool(cli),
        "model_installed": sel_info["installed"],
        "engine_path": str(cli or (ENGINE_LLM_DIR / "llama-cli.exe")),
        "model_path": sel_info["path"],
        "model_size": sel_info["size"],
        "variants": variants_info,
    }


def _slice_labels_for_frames(frames: int) -> list[str]:
    dur = max(1.0, frames / 24.0)
    q = dur / 4.0
    return [
        f"[0 to {q:.1f} s]",
        f"[{q:.1f} to {2*q:.1f} s]",
        f"[{2*q:.1f} to {3*q:.1f} s]",
        f"[{3*q:.1f} to {dur:.1f} s]",
    ]


def build_qwen_system_prompt(
    mode: str = "cinematic",
    frames: int = 209,
    frame_ref: str = "none",
    visual_style: str = "auto",
    include_audio: bool = True,
    character_context: str = "",
) -> str:
    """Builds strict system prompt for Qwen 2.5 7B MiniMax H3 prompt engineering."""
    parts = [
        "You are an expert MiniMax H3 video prompt engineer. Output ONLY the final English prompt text, no markdown, no explanations, no quotes.",
        "Always write a single continuous shot with no cuts, no edits, and no transitions.",
    ]

    if mode == "photo":
        parts.append("This is for a single still photograph (Z-Image-Turbo). Describe rich composition, lens, lighting, texture. NO audio: line and no camera pan.")
    else:
        if mode == "slices":
            labels = _slice_labels_for_frames(int(frames or 209))
            parts.append(f"Structure the motion across 4 equal time slices using exact markers: {' '.join(labels)}.")
        elif mode == "realistic_raw":
            parts.append("Use ultra-naturalistic real-world documentary photography aesthetics: zero CGI, zero artificial glow, authentic natural light and skin/material textures.")
        elif mode == "translate_only":
            parts.append("Translate the user's Turkish description cleanly into natural MiniMax H3 English without inventing extra plot elements.")
        elif mode == "short":
            parts.append("Keep the prompt concise and punchy (2-3 crisp sentences) while preserving continuous single-shot clarity.")

        if frame_ref == "init_only":
            parts.append("FIRST-FRAME ONLY: The user supplies the exact starting image; animate forward from it without altering initial appearance.")
        elif frame_ref == "end_only":
            parts.append("LAST-FRAME ONLY: The action must build naturally toward and land cleanly on the supplied final frame.")
        elif frame_ref == "flf_both":
            parts.append("FIRST-AND-LAST FRAME: Bridge smoothly between the supplied opening and closing reference frames.")

        if visual_style == "cinema_35mm":
            parts.append("Visual style: 35mm anamorphic cinema film grain, warm practical lighting, shallow depth of field.")
        elif visual_style == "zero_fx":
            parts.append("Visual style: Zero CGI, zero VFX, raw unedited real camera footage.")
        elif visual_style == "cyberpunk":
            parts.append("Visual style: Neon-lit rainy night cyberpunk atmosphere, wet reflections, high contrast.")
        elif visual_style == "animation_3d":
            parts.append("Visual style: High-end 3D stylized CGI animation, crisp subsurface scattering.")
        elif visual_style == "documentary":
            parts.append("Visual style: Handheld 16mm documentary realism, natural ambient light.")

        if include_audio:
            parts.append("End with a concise 'audio:' soundscape description (ambient SFX, footsteps, wind; no music).")
        else:
            parts.append("Do NOT include any 'audio:' line.")

    if character_context and str(character_context).strip():
        parts.append(f"CHARACTER & SCENE CONTINUITY REFERENCE: {str(character_context).strip()}")

    return "\n".join(parts)


def _clean_llama_output(raw: str) -> str:
    """Yalnız modelin yanıtı. Güncel llama-cli stdout'a açılış yazısını, istemin yankısını ve kapanışı da basar."""
    txt = str(raw or "").replace("\r\n", "\n")
    # Yankı: uzun istemin ilk 500 karakteri "... (truncated)" ile, kısa istemin tamamı asistan etiketiyle biter.
    for yanki_sonu in (" ... (truncated)\n", "<|im_start|>assistant\n"):
        if yanki_sonu in txt:
            txt = txt.split(yanki_sonu, 1)[1]
            break
    else:
        txt = re.sub(r"\A(?:.*\n)*?available commands:\n(?:[ \t]+/.*\n?)+", "", txt, count=1)
    txt = re.split(r"<\|im_(?:start|end)\|>|<\|endoftext\|>", txt)[0]
    lines = []
    for ln in txt.splitlines():
        s = ln.strip()
        if s == ">" or s.startswith("> ") or s.startswith("[ Prompt:") or s == "Exiting..." or s.startswith("llama_perf"):
            continue
        lines.append(ln)
    cleaned = "\n".join(lines).strip().removesuffix("[end of text]").rstrip()
    if cleaned.startswith('"') and cleaned.endswith('"') and len(cleaned) > 2:
        cleaned = cleaned[1:-1].strip()
    return cleaned


def run_qwen_cli(
    system_prompt: str,
    user_prompt: str,
    model_variant: str = "censored",
    max_tokens: int = 512,
    temperature: float = 0.6,
    subprocess_run=None,
) -> dict[str, Any]:
    """Runs embedded llama-cli with Qwen 2.5 7B GGUF model."""
    cli = _find_llama_cli()
    model_path = _find_model_file(model_variant)
    runner = subprocess_run or subprocess.run

    # Allow unit tests to mock subprocess.run even if binary isn't on disk
    if runner is subprocess.run:
        if not cli:
            return {"success": False, "error": "Qwen llama-cli.exe bulunamadı. scripts/llm_hazirla.py çalıştırın.", "error_code": "LLM_NOT_READY"}
        if not model_path:
            return {"success": False, "error": f"Qwen model dosyası bulunamadı ({model_variant}).", "error_code": "LLM_NOT_READY"}

    cli_str = str(cli or (ENGINE_LLM_DIR / "llama-cli.exe"))
    mdl_str = str(model_path or (MODEL_LLM_DIR / MODEL_CATALOG.get(model_variant, MODEL_CATALOG["censored"])["filename"]))

    full_prompt = (
        f"<|im_start|>system\n{system_prompt}<|im_end|>\n"
        f"<|im_start|>user\n{user_prompt}<|im_end|>\n"
        f"<|im_start|>assistant\n"
    )
    tmp_file = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".txt", delete=False) as tf:
            tf.write(full_prompt)
            tmp_file = tf.name

        cmd = [
            cli_str,
            "-m", mdl_str,
            "-f", tmp_file,
            "-n", str(int(max_tokens)),
            "--temp", str(float(temperature)),
            "-ngl", "99",
            "--no-display-prompt",
            "-st",
        ]
        # -st ve kapalı stdin: yanıttan sonra yeni soru beklemesin. Beklerse Studio'nun konsolunda 180 sn asılı kalır.
        res = runner(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace",
                     timeout=180, creationflags=CF)
        if res.returncode != 0:
            err = (res.stderr or res.stdout or "").strip()[-300:]
            return {"success": False, "error": f"Dil modeli çalışmadı (kod {res.returncode}). {err}"}
        out_txt = _clean_llama_output(res.stdout)
        if not out_txt:
            return {"success": False, "error": "Dil modeli boş yanıt verdi. Yeniden deneyin."}
        return {"success": True, "text": out_txt, "model_variant": model_variant}
    except subprocess.TimeoutExpired:
        return {"success": False, "error": "Dil modeli 3 dakikada yanıt vermedi. Ekran kartını kullanan başka programları kapatıp yeniden deneyin."}
    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        if tmp_file:
            try:
                os.unlink(tmp_file)
            except OSError:
                pass


def enhance_prompt_with_qwen(
    prompt: str,
    mode: str = "cinematic",
    frames: int = 209,
    frame_ref: str = "none",
    visual_style: str = "auto",
    include_audio: bool = True,
    model_variant: str = "censored",
    character_context: str = "",
    is_gpu_busy_fn=None,
    qwen_runner=None,
) -> dict[str, Any]:
    """Validates inputs, checks VRAM lock, and runs Qwen 2.5 7B prompt enhancement."""
    if is_gpu_busy_fn and is_gpu_busy_fn():
        return {
            "success": False,
            "error": "Ekran kartı meşgul. Süren üretim bitince yeniden deneyin.",
            "error_code": "VRAM_BUSY",
        }
    clean_p = str(prompt or "").strip()
    if not clean_p:
        return {"success": False, "error": "İstem metni boş olamaz."}
    if len(clean_p) > 20000:
        return {"success": False, "error": "İstem metni 20.000 karakteri aşamaz."}

    sys_p = build_qwen_system_prompt(
        mode=mode,
        frames=frames,
        frame_ref=frame_ref,
        visual_style=visual_style,
        include_audio=include_audio,
        character_context=character_context,
    )
    runner = qwen_runner or run_qwen_cli
    if mode == "translate_only":
        from studio import ceviri       # word for word: style, sound and frame notes are not added
        res = ceviri.birebir(clean_p, runner, model_variant, str(character_context or "").strip())
    else:                               # a long prompt was cut off at 512 tokens
        res = runner(sys_p, clean_p, model_variant=model_variant, max_tokens=max(512, min(4096, 256 + len(clean_p) // 2)))
    if not res.get("success"):
        return res
    return {
        "success": True,
        "enhanced_prompt": res["text"],
        "model_variant": res.get("model_variant", model_variant),
        "duration": res.get("duration", 0),
    }


def parse_qwen_film_script(
    raw_text: str,
    scene_count: int = 3,
    connection_mode: str = "zincir",
) -> dict[str, Any]:
    """Parses Qwen multi-scene script blocks (or JSON fallback) into structured scenes."""
    txt = str(raw_text or "").strip()
    title = "Yapay Zekâ Filmi"
    character_note = ""
    scenes: list[dict[str, Any]] = []

    # JSON fallback if Qwen returned fenced JSON
    if "{" in txt and '"sahneler"' in txt:
        try:
            jstr = re.sub(r"^```(?:json)?|```$", "", txt, flags=re.MULTILINE).strip()
            jstr = jstr[jstr.find("{") : jstr.rfind("}") + 1]
            data = json.loads(jstr)
            title = str(data.get("baslik") or data.get("title") or title).strip()
            character_note = str(data.get("karakter") or data.get("character") or "").strip()
            for idx, sc in enumerate(data.get("sahneler") or [], start=1):
                bag = str(sc.get("baglanti") or ("metin" if idx == 1 else "zincir")).lower()
                if connection_mode == "zincir":
                    bag = "metin" if idx == 1 else "zincir"
                elif connection_mode == "kesme":
                    bag = "metin" if idx == 1 else "kesme"
                frames = 192 if bag == "zincir" else 209
                prm = str(sc.get("istem") or sc.get("prompt") or "").strip()
                if bag == "zincir" and "first frame" not in prm.lower():
                    prm = f"Continuing seamlessly from the first frame, {prm}"
                scenes.append({
                    "scene_no": idx,
                    "name": str(sc.get("ad") or sc.get("name") or f"Sahne {idx}").strip(),
                    "baglanti": bag,
                    "frames": frames,
                    "prompt": prm,
                    "anlatim_tr": {"ozet": str(sc.get("ozet") or "").strip()},
                })
            if scenes:
                return {"title": title, "character_note": character_note, "scenes": scenes}
        except Exception:
            pass

    # Block parser
    m_title = re.search(r"^TITLE:\s*(.+)$", txt, re.MULTILINE)
    if m_title:
        title = m_title.group(1).strip()
    m_char = re.search(r"^CHARACTER:\s*(.+)$", txt, re.MULTILINE)
    if m_char:
        character_note = m_char.group(1).strip()

    blocks = re.split(r"---SCENE\s+\d+---", txt)
    for idx, blk in enumerate(blocks[1:], start=1):
        def _field(key: str) -> str:
            m = re.search(rf"^{key}:\s*(.+)$", blk, re.MULTILINE)
            return m.group(1).strip() if m else ""

        name = _field("NAME") or f"Sahne {idx}"
        raw_link = (_field("LINK") or ("metin" if idx == 1 else "zincir")).lower()
        if connection_mode == "zincir":
            bag = "metin" if idx == 1 else "zincir"
        elif connection_mode == "kesme":
            bag = "metin" if idx == 1 else "kesme"
        else:
            bag = raw_link if raw_link in ("metin", "zincir", "kesme", "erime") else ("metin" if idx == 1 else "zincir")

        frames = 192 if bag == "zincir" else 209
        prm = _field("PROMPT")
        if bag == "zincir" and prm and "first frame" not in prm.lower():
            prm = f"Continuing seamlessly from the first frame, {prm}"
        summary_tr = _field("SUMMARY_TR")
        scenes.append({
            "scene_no": idx,
            "name": name,
            "baglanti": bag,
            "frames": frames,
            "prompt": prm,
            "anlatim_tr": {"ozet": summary_tr},
        })

    return {"title": title, "character_note": character_note, "scenes": scenes}
