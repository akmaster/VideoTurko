"""Photo engines: model readiness checks and the advanced photo overrides (sampler, scheduler,
negative prompt, flow shift).

Split out of studio/server.py. Shared state, constants and every server-level function are
reached through ``srv`` (studio.server, or __main__ when server.py runs directly); server.py
binds it at import time, so patches such as mock.patch.object(srv, "JOBS_DIR") reach this code.
"""

import json
import os
from pathlib import Path

srv = None  # bound by studio/server.py at import time


# Engine path resolution (VT_ENGINE_BIN, engine/secili_motor.json, RTX 5060 sm_120, then engine/bin)
def get_engine_dir() -> Path:
    if "VT_ENGINE_BIN" in os.environ:
        return Path(os.environ["VT_ENGINE_BIN"])
    secili_json = srv.ROOT / "engine" / "secili_motor.json"
    if secili_json.exists():
        try:
            with open(secili_json, "r", encoding="utf-8") as f:
                data = json.load(f)
                if data.get("bin"):
                    p = srv.ROOT / Path(data["bin"].replace("/", os.sep))
                    if (p / "sd-cli.exe").exists():
                        return p
        except Exception:
            pass
    sm120 = srv.ROOT / "engine" / "bin_sm120"
    if (sm120 / "sd-cli.exe").exists():
        return sm120
    return srv.ROOT / "engine" / "bin"

def check_z_image_ready() -> bool:
    return all(f.exists() for f in [srv.Z_IMAGE_DIT, srv.Z_IMAGE_LLM, srv.Z_IMAGE_VAE])

def check_qwen_edit_ready() -> bool:
    return all(f.exists() for f in [srv.QWEN_EDIT_DIT, srv.QWEN_EDIT_LLM, srv.QWEN_EDIT_MMPROJ, srv.QWEN_EDIT_VAE])

def check_qwen_edit_2511_ready() -> bool:
    return all(f.exists() for f in [srv.QWEN_EDIT_2511_DIT, srv.QWEN_EDIT_LLM, srv.QWEN_EDIT_MMPROJ, srv.QWEN_EDIT_VAE])

def check_realvis_ready() -> bool:
    return all(f.exists() for f in [srv.REALVIS_CKPT, srv.REALVIS_VAE])


def parse_photo_overrides(body: dict) -> dict:
    """Istek govdesinden gelismis fotograf ayarlarini dogrular. Gecersiz/bos alan None olur (yok sayilir)."""
    src = body.get("photo_overrides") if isinstance(body.get("photo_overrides"), dict) else body
    out: dict = {"steps": None, "cfg_scale": None, "sampling_method": None, "scheduler": None, "negative_prompt": None,
                 "flow_shift": None}
    try:
        if src.get("steps") not in (None, ""):
            out["steps"] = max(1, min(150, int(float(src.get("steps")))))
    except (ValueError, TypeError):
        pass
    try:
        if src.get("cfg_scale") not in (None, ""):
            out["cfg_scale"] = round(max(0.0, min(30.0, float(src.get("cfg_scale")))), 2)
    except (ValueError, TypeError):
        pass
    sm = str(src.get("sampling_method") or "").strip().lower()
    out["sampling_method"] = sm if sm in srv.PHOTO_SAMPLERS else None
    sc = str(src.get("scheduler") or "").strip().lower()
    out["scheduler"] = sc if sc in srv.PHOTO_SCHEDULERS else None
    neg = str(src.get("negative_prompt") or "").strip()
    out["negative_prompt"] = neg[:2000] if neg else None
    try:
        # Yalniz Qwen-Image-Edit motorlarinda uygulanir (--flow-shift); 0.5..12 araligina sikistirilir.
        if src.get("flow_shift") not in (None, ""):
            fs = float(src.get("flow_shift"))
            if fs == fs:  # NaN degil
                out["flow_shift"] = round(max(0.5, min(12.0, fs)), 2)
    except (ValueError, TypeError):
        pass
    return out


def _set_arg(args: list, flag: str, value: str) -> None:
    if flag in args:
        args[args.index(flag) + 1] = value
    else:
        idx = args.index("-s") if "-s" in args else len(args)
        args[idx:idx] = [flag, value]


def _overrides_dry_line(ov: dict | None, engine: str) -> str:
    """Kuru test ciktisi icin gelismis ayar satiri (yoksa bos)."""
    if not ov:
        return ""
    parts = []
    if ov.get("steps") is not None:
        parts.append(f"Adim={ov['steps']}")
    if ov.get("cfg_scale") is not None:
        parts.append(f"CFG={ov['cfg_scale']:g}")
    if ov.get("sampling_method"):
        parts.append(f"Ornekleyici={ov['sampling_method']}")
    if ov.get("scheduler"):
        parts.append(f"Zamanlayici={ov['scheduler']}")
    if engine in srv.NEGATIVE_PROMPT_ENGINES and ov.get("negative_prompt"):
        parts.append("Ek negatif istem var")
    if engine in srv.QWEN_EDIT_MODELS and ov.get("flow_shift") is not None:
        parts.append(f"FlowShift={ov['flow_shift']:g}")
    return ("Gelismis Ayarlar: " + " | ".join(parts) + "\n") if parts else ""


def apply_photo_overrides(args: list, ov: dict | None, engine: str) -> dict:
    """photo_args listesine gelismis ayarlari uygular; uygulananlari doner (job.json icin).
    Negatif istem yalniz realvis_xl ve Qwen-Image-Edit (2509/2511) motorlarinda, yerlesik REALVIS_NEGATIVE /
    QWEN_NEGATIVE'in SONUNA eklenir (nsfw/ciplaklik korumasi kaldirilamaz). flow_shift yalniz Qwen motorlarinda."""
    applied: dict = {}
    if not ov:
        return applied
    if ov.get("steps") is not None:
        srv._set_arg(args, "--steps", str(ov["steps"]))
        applied["steps"] = ov["steps"]
    if ov.get("cfg_scale") is not None:
        srv._set_arg(args, "--cfg-scale", f"{ov['cfg_scale']:g}")
        applied["cfg_scale"] = ov["cfg_scale"]
    if ov.get("sampling_method"):
        srv._set_arg(args, "--sampling-method", ov["sampling_method"])
        applied["sampling_method"] = ov["sampling_method"]
    if ov.get("scheduler"):
        srv._set_arg(args, "--scheduler", ov["scheduler"])
        applied["scheduler"] = ov["scheduler"]
    builtin_neg = srv.NEGATIVE_PROMPT_ENGINES.get(engine)
    if builtin_neg and ov.get("negative_prompt") and "--negative-prompt" in args:
        args[args.index("--negative-prompt") + 1] = builtin_neg + ", " + ov["negative_prompt"]
        applied["negative_prompt_extra"] = ov["negative_prompt"]
    if engine in srv.QWEN_EDIT_MODELS and ov.get("flow_shift") is not None and "--flow-shift" in args:
        args[args.index("--flow-shift") + 1] = f"{ov['flow_shift']:g}"
        applied["flow_shift"] = ov["flow_shift"]
    return applied
