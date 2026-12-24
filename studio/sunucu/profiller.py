"""Video speed profiles (yuksek832, yuksek896, uzun260): engine check, status for /api/status and
request resolution.

Split out of studio/server.py. Shared state, constants and every server-level function are
reached through ``srv`` (studio.server, or __main__ when server.py runs directly); server.py
binds it at import time, so patches such as mock.patch.object(srv, "JOBS_DIR") reach this code.
"""

import json
import os
from pathlib import Path

srv = None  # bound by studio/server.py at import time

# scripts/uret.ps1 $KucukKartMiB and scripts/uret.sh KUCUK_KART_MIB: 8 GB cards report 8151-8192 MiB, not always 8192.
KUCUK_KART_MIB = 8000


def kare_sinirlari(vram_mib: float) -> dict[str, int]:
    """The longest clip (frames) uret.ps1 accepts on this card: from text only, with a first frame, with a last frame.

    The one place in Studio for these limits; tests/test_inceleme_arka.py compares them with uret.ps1 and uret.sh.
    """
    if vram_mib < KUCUK_KART_MIB:
        return {"metin": 209, "ilk": 192, "son": 175}
    return {"metin": 243, "ilk": 209, "son": 192}


def _profile_engine_state() -> dict:
    """uret.ps1'in motor turu kararini (stock / release) ve motor klasorunu Python'dan ucuza taklit eder.
    Sira uret.ps1 ile ayni: VT_ENGINE_BIN > engine/secili_motor.json 'bin' > engine/bin; tur secili_motor.json
    'motor' (stock_*), VT_ENGINE_BIN baska klasoru gosteriyorsa release, VT_ENGINE_TYPE=stock|release en son ezer."""
    env_bin = os.environ.get("VT_ENGINE_BIN", "")
    motor_dir = Path(env_bin) if env_bin else srv.ROOT / "engine" / "bin"
    motor_name = ""
    stock = False
    secili = None
    try:
        secili = json.loads((srv.ROOT / "engine" / "secili_motor.json").read_text(encoding="utf-8-sig"))
    except Exception:
        secili = None
    if isinstance(secili, dict) and secili.get("motor"):
        motor_name = str(secili.get("motor"))
        sec_bin = str(secili.get("bin") or "")
        if not env_bin and sec_bin:
            motor_dir = srv.ROOT / Path(sec_bin.replace("/", os.sep).replace("\\", os.sep))
        stock = motor_name.lower().startswith("stock_")
        if env_bin and sec_bin:
            try:
                a = os.path.normcase(os.path.abspath(env_bin)).rstrip("\\/")
                b = os.path.normcase(os.path.abspath(str(srv.ROOT / Path(sec_bin.replace("/", os.sep))))).rstrip("\\/")
                if a != b:
                    stock = False
            except Exception:
                pass
    etype = os.environ.get("VT_ENGINE_TYPE", "").strip().lower()
    if etype.startswith("stock"):
        stock = True
        motor_name = motor_name or "stock_elle"
    elif etype.startswith("release"):
        stock = False
    hiz_text = ""
    try:
        hiz_file = motor_dir / "HIZ_PAKETI.txt"
        if hiz_file.is_file():
            hiz_text = hiz_file.read_text(encoding="utf-8-sig", errors="replace")
    except Exception:
        hiz_text = ""
    return {
        "stock": stock,
        "motor": motor_name or ("release" if not stock else "stock"),
        "motor_dir": motor_dir,
        "hiz_text": hiz_text,
        "hiz_override": os.environ.get("VT_HIZ_MOTOR", "") == "1",
    }


def video_profile_unavailable_reason(profile_id: str, frames: int, state: dict | None = None) -> str:
    """Profil bu motorda kosamazsa Turkce sebep, kosabilirse bos metin (uret.ps1 [VT-E-PROFIL]/[VT-E-MOTOR-ESKI] ile ayni)."""
    prof = srv.VIDEO_PROFILES.get(profile_id)
    if not prof:
        return f"Bilinmeyen video profili: {profile_id}"
    st = state if state is not None else srv._profile_engine_state()
    if st["stock"]:
        return (f"Seçili motor stock ({st['motor']}): hız profilleri yamalı hız motoru ister "
                "(uret.ps1 [VT-E-PROFIL]). Profilsiz (varsayılan 640x384) çalıştırın.")
    if st["hiz_override"]:
        return ""
    need = prof["patches"].get(int(frames), [])
    missing = [p for p in need if p not in st["hiz_text"]]
    if missing:
        return (f"Motorda {' + '.join(need)} hız yaması yok (HIZ_PAKETI.txt eksik: {' '.join(missing)}); "
                "hız paketi motorunu kurun (scripts\\kur.ps1) ya da kendi derlemeniz için VT_HIZ_MOTOR=1 verin.")
    return ""


def get_video_profiles_status() -> dict:
    """GET /api/status 'profiles' alani: profil listesi ve bu motorda kullanilabilirlik."""
    st = srv._profile_engine_state()
    items = []
    reasons = []
    for pid, prof in srv.VIDEO_PROFILES.items():
        ok_frames = []
        item_reason = ""
        for fr in prof["frames"]:
            r = srv.video_profile_unavailable_reason(pid, fr, st)
            if r:
                item_reason = item_reason or r
            else:
                ok_frames.append(fr)
        if ok_frames:
            item_reason = ""
        else:
            reasons.append(item_reason)
        items.append({
            "id": pid,
            "label": prof["label"],
            "width": prof["width"],
            "height": prof["height"],
            "frames": list(prof["frames"]),
            "default_frames": prof["default_frames"],
            "available": bool(ok_frames),
            "frames_available": ok_frames,
            "reason": item_reason,
            "note": prof["note"],
        })
    available = any(i["available"] for i in items)
    return {
        "available": available,
        "reason": "" if available else (reasons[0] if reasons else ""),
        "engine_type": "stock" if st["stock"] else "release",
        "list": items,
    }


def resolve_video_profile(
    raw_profile,
    frames: int,
    width: int,
    height: int,
    init_img: str = "",
    end_img: str = "",
    single_process: bool = False,
    frames_given: bool = True,
) -> tuple[str | None, str, int, int, int]:
    """Video profilini dogrular ve uygular. Doner: (hata | None, profil_id, kare, genislik, yukseklik).
    Profil bossa girdiler aynen doner (davranis degismez). Profil varsa: -InitImg/-EndImg/-TekAsama yasak;
    boyut profilin boyutu olmali (bos ya da varsayilan 640x384 verilirse profil boyutu kullanilir); kare profilin
    olculen listesinde olmali (kare verilmediyse profilin varsayilani)."""
    pid = str(raw_profile or "").strip().lower()
    if pid in srv._PROFILE_NONE:
        return None, "", frames, width, height
    prof = srv.VIDEO_PROFILES.get(pid)
    if not prof:
        return (f"Bilinmeyen video profili: '{raw_profile}'. Geçerli profiller: {', '.join(srv.VIDEO_PROFILES)} "
                "(boş = varsayılan 640x384)."), "", frames, width, height
    if init_img or end_img or single_process:
        return (f"'{pid}' profili ilk kare, son kare ya da tek aşama ile birlikte kullanılamaz "
                "(profil yalnız ölçülen metinden-videoya iki aşamalı hücredir)."), pid, frames, width, height
    pw, ph = prof["width"], prof["height"]
    try:
        w_i, h_i = int(width), int(height)
    except (ValueError, TypeError):
        w_i, h_i = 640, 384
    if (w_i, h_i) not in ((pw, ph), (640, 384)):
        return (f"'{pid}' profilinin boyutu {pw}x{ph}; verilen {w_i}x{h_i} farklı "
                "(genişlik/yüksekliği boş bırakın ya da profil boyutunu verin)."), pid, frames, width, height
    if not frames_given:
        frames = prof["default_frames"]
    try:
        frames = int(frames)
    except (ValueError, TypeError):
        frames = -1
    if frames not in prof["frames"]:
        allowed = " / ".join(str(f) for f in prof["frames"])
        return (f"'{pid}' profili yalnız ölçülen kare sayılarında çalışır: {allowed} (verilen: {frames}). "
                "Başka kare sayısı için profilsiz çalıştırın."), pid, frames, width, height
    return None, pid, frames, pw, ph
