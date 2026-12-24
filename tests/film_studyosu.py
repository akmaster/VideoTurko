"""Testler icin gercek HTTP sunuculu Studio: gecici kok klasor, sahte motor, internet ve ekran karti yok.

    with FilmStudyosu(cekerken=islev) as s:
        kod, yanit = s.post("/api/film/start", {...})
        film = s.bitene_kadar(yanit["film_id"])
"""

import json
import shutil
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import studio.server as srv  # noqa: E402
from film_sahte_motor import SahteMotor, motorla, sahte_birlestir  # noqa: E402


class FilmStudyosu:
    def __init__(self, sonuclar=(), cekerken=None, birlestir=sahte_birlestir, vram=8192):
        self.motor = SahteMotor(sonuclar, cekerken)
        self.kok = Path(tempfile.mkdtemp(prefix="vt_film_studyosu_"))
        runs = self.kok / "runs"
        self.filmler = runs / "film_jobs"
        klasorler = {"RUNS_DIR": runs, "JOBS_DIR": runs / "studio_jobs", "MCP_JOBS_DIR": runs / "mcp_jobs",
                     "FILM_JOBS_DIR": self.filmler, "SERIES_DIR": runs / "series", "GIRDI_DIR": self.kok / "girdi"}
        for k in klasorler.values():
            k.mkdir(parents=True, exist_ok=True)
        self._yamalar = [mock.patch.object(srv, ad, k) for ad, k in klasorler.items()] + [
            mock.patch.object(srv, "ROOT", self.kok),
            mock.patch.object(srv, "DUR_FILE", self.kok / "DUR"),
            mock.patch.object(srv, "GPU_LOCK_FILE", runs / "gpu.kilit"),
            mock.patch.object(srv, "QUEUE_FILE", runs / "queue.json"),
            mock.patch.object(srv, "_job_queue", []),
            mock.patch.object(srv, "_active_film_id", None),
            mock.patch.object(srv, "_active_film_thread", None),
            mock.patch.object(srv, "clean_system_memory"),
            mock.patch.object(srv, "get_gpu_info", return_value={"vram_total": vram}),
            mock.patch.object(srv.StudioRequestHandler, "log_message"),
        ] + motorla(self.kok, self.motor, birlestir)

    def __enter__(self):
        for y in self._yamalar:
            y.start()
        self._sunucu = srv.ThreadedHTTPServer(("127.0.0.1", 0), srv.StudioRequestHandler)
        self.adres = f"http://127.0.0.1:{self._sunucu.server_address[1]}"
        threading.Thread(target=self._sunucu.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        return self

    def __exit__(self, *_):
        (self.kok / "DUR").write_text("DUR", encoding="ascii")  # onay bekleyen film kapansin
        self.bos_olana_kadar()
        self._sunucu.shutdown()
        self._sunucu.server_close()
        for y in reversed(self._yamalar):
            y.stop()
        shutil.rmtree(self.kok, ignore_errors=True)

    # --- istekler ------------------------------------------------------------
    def _iste(self, istek) -> tuple[int, dict]:
        try:
            with urllib.request.urlopen(istek, timeout=30) as y:
                return y.status, json.loads(y.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode("utf-8"))

    def get(self, yol: str) -> tuple[int, dict]:
        return self._iste(self.adres + yol)

    def post(self, yol: str, govde: dict) -> tuple[int, dict]:
        return self._iste(urllib.request.Request(self.adres + yol, json.dumps(govde).encode("utf-8"),
                                                 {"Content-Type": "application/json"}))

    # --- film ----------------------------------------------------------------
    def durum(self, film_id: str) -> dict:
        kod, y = self.get(f"/api/film/status?film_id={film_id}")
        assert kod == 200, y
        return {**y["film"], "is_active": y["is_active"]}

    def bekle(self, kosul, sn: float = 20.0):
        son = time.monotonic() + sn
        while time.monotonic() < son:
            sonuc = kosul()
            if sonuc:
                return sonuc
            time.sleep(0.02)
        raise AssertionError("Beklenen durum olusmadi")

    def durum_olana_kadar(self, film_id: str, **alanlar) -> dict:
        def _kosul():
            f = self.durum(film_id)
            return f if all(f.get(a) == d for a, d in alanlar.items()) else None
        return self.bekle(_kosul)

    def bitene_kadar(self, film_id: str) -> dict:
        return self.durum_olana_kadar(film_id, is_active=False)

    def bos_olana_kadar(self) -> None:
        self.bekle(lambda: srv.surec.mesgul_bilgisi() is None and srv.surec.film_birlestirme_bilgisi() is None)

    def film_uret(self, sahneler=("Rihtim", "Halat", "Acik deniz", "Fener"), **ek) -> str:
        """Zincirli film uretir ve bitmesini bekler; film_id doner."""
        kod, y = self.post("/api/film/start", senaryo_govdesi(sahneler, **ek))
        assert kod == 200, y
        self.bitene_kadar(y["film_id"])
        return y["film_id"]


def senaryo_govdesi(sahneler=("Rihtim", "Halat", "Acik deniz", "Fener"), **ek) -> dict:
    return {
        "title": "Liman", "seed": 42,
        "scenes": [s if isinstance(s, dict) else {"name": s, "prompt": f"{s} manzarasi", "frames": 192} for s in sahneler],
        **ek,
    }
