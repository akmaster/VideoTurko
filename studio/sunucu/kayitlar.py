"""Character and prompt-template (sablon) storage under girdi/.

Split out of studio/server.py. Shared state, constants and every server-level function are
reached through ``srv`` (studio.server, or __main__ when server.py runs directly); server.py
binds it at import time, so patches such as mock.patch.object(srv, "JOBS_DIR") reach this code.
"""

import json

srv = None  # bound by studio/server.py at import time


def load_characters() -> list[dict]:
    """Loads character presets from girdi/karakterler.json or creates default if missing."""
    if not srv.CHARACTERS_FILE.exists():
        try:
            srv.CHARACTERS_FILE.parent.mkdir(parents=True, exist_ok=True)
            srv.CHARACTERS_FILE.write_text(json.dumps(srv.DEFAULT_CHARACTERS, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            return list(srv.DEFAULT_CHARACTERS)
    try:
        data = json.loads(srv.CHARACTERS_FILE.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data
        return list(srv.DEFAULT_CHARACTERS)
    except Exception:
        return list(srv.DEFAULT_CHARACTERS)


def save_characters(chars: list[dict]) -> bool:
    """Saves character presets to girdi/karakterler.json."""
    try:
        srv.CHARACTERS_FILE.parent.mkdir(parents=True, exist_ok=True)
        srv.CHARACTERS_FILE.write_text(json.dumps(chars, ensure_ascii=False, indent=2), encoding="utf-8")
        return True
    except Exception:
        return False


def load_presets() -> list[dict]:
    """Loads prompt presets from girdi/sablonlar.json."""
    if not srv.SABLONLAR_FILE.exists():
        return []
    try:
        data = json.loads(srv.SABLONLAR_FILE.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data
        return []
    except Exception:
        return []


def save_presets(presets: list[dict]) -> bool:
    """Saves prompt presets to girdi/sablonlar.json."""
    try:
        srv.SABLONLAR_FILE.parent.mkdir(parents=True, exist_ok=True)
        srv.SABLONLAR_FILE.write_text(json.dumps(presets, ensure_ascii=False, indent=2), encoding="utf-8")
        return True
    except Exception:
        return False
