"""Character and prompt-template (sablon) storage under girdi/.

Split out of studio/server.py. Shared state, constants and every server-level function are
reached through ``srv`` (studio.server, or __main__ when server.py runs directly); server.py
binds it at import time, so patches such as mock.patch.object(srv, "JOBS_DIR") reach this code.
"""

import json
from pathlib import Path
import shutil
import time

from studio.series_manager import _atomic_write_json

srv = None  # bound by studio/server.py at import time


def _liste_oku(dosya: Path) -> list[dict] | None:
    """The records in the file; None when it cannot be read. utf-8-sig: Notepad can put a BOM at the start."""
    try:
        veri = json.loads(dosya.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    return [k for k in veri if isinstance(k, dict)] if isinstance(veri, list) else None


def _liste_yaz(dosya: Path, veri: list[dict]) -> bool:
    """Replaces the file in one step. A file that cannot be read may still hold the user's records: a copy of it stays."""
    try:
        if dosya.exists() and dosya.stat().st_size and _liste_oku(dosya) is None:
            shutil.copy2(dosya, dosya.with_name(f"{dosya.stem}_okunamadi_{time.strftime('%Y%m%d_%H%M%S')}{dosya.suffix}"))
        _atomic_write_json(dosya, veri)
        return True
    except (OSError, TypeError, ValueError) as e:
        print(f"{dosya.name} kaydedilemedi: {e}")
        return False


def load_characters() -> list[dict]:
    """Loads character presets from girdi/karakterler.json or creates default if missing."""
    if not srv.CHARACTERS_FILE.exists():
        _liste_yaz(srv.CHARACTERS_FILE, srv.DEFAULT_CHARACTERS)
        return list(srv.DEFAULT_CHARACTERS)
    kayitlar = _liste_oku(srv.CHARACTERS_FILE)
    return list(srv.DEFAULT_CHARACTERS) if kayitlar is None else kayitlar


def save_characters(chars: list[dict]) -> bool:
    """Saves character presets to girdi/karakterler.json."""
    return _liste_yaz(srv.CHARACTERS_FILE, chars)


def load_presets() -> list[dict]:
    """Loads prompt presets from girdi/sablonlar.json."""
    return _liste_oku(srv.SABLONLAR_FILE) or []


def save_presets(presets: list[dict]) -> bool:
    """Saves prompt presets to girdi/sablonlar.json."""
    return _liste_yaz(srv.SABLONLAR_FILE, presets)
