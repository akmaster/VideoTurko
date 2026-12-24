"""Auto Film routes and the Qwen prompt/script helpers.

Split out of studio/server.py. Shared state, constants and every server-level function are
reached through ``srv`` (studio.server, or __main__ when server.py runs directly); server.py
binds it at import time, so patches such as mock.patch.object(srv, "JOBS_DIR") reach this code.
What the film answers contain is put together in film_bilgi.py; retakes, takes and versions are in
film_yeniden.py.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import threading
import urllib.parse
from pathlib import Path

from studio.sunucu import film_bilgi, film_durumu

srv = None  # bound by studio/server.py at import time


_FILM_ID_RE = re.compile(r"^film_[A-Za-z0-9_-]{1,80}$")
_KARARLAR = {  # action -> (file the engine looks for, answer)
    "approve": ("onay.signal", "Sahne onaylandı."),
    "retry": ("retry.signal", "Sahne yeniden çekiliyor. Önceki çekim saklandı."),
    "stitch": ("birlestir.signal", "Film bu sahneyle bitiriliyor."),
}
_PREVIEW_LOCK = threading.Lock()
_PREVIEW_CF = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0


def _onizleme_guncel(avi_path: Path, mp4_path: Path) -> bool:
    if not mp4_path.is_file():
        return False
    st = mp4_path.stat()
    return st.st_size > 10000 and st.st_mtime >= avi_path.stat().st_mtime


def _ensure_preview_mp4(avi_path: Path) -> Path | None:
    """Tarayıcı uyumlu H.264/AAC preview.mp4 üretir (yalnızca CPU, GPU'ya dokunmaz)."""
    mp4_path = avi_path.with_name("preview.mp4")
    try:
        if _onizleme_guncel(avi_path, mp4_path):
            return mp4_path
    except OSError:
        return None
    ffmpeg = os.environ.get("VT_FFMPEG") or shutil.which("ffmpeg")
    if not ffmpeg:
        return None
    tmp_path = mp4_path.with_name(f".preview_{os.getpid()}_{threading.get_ident()}.tmp.mp4")
    cmd = [
        ffmpeg, "-hide_banner", "-v", "error", "-y",
        "-i", str(avi_path),
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "24", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart",
        str(tmp_path),
    ]
    with _PREVIEW_LOCK:
        try:
            for _ in range(2):  # another take can become the clip while the old one is being converted
                once = avi_path.stat()
                if _onizleme_guncel(avi_path, mp4_path):
                    return mp4_path
                r = subprocess.run(cmd, capture_output=True, timeout=60, creationflags=_PREVIEW_CF)
                uretildi = r.returncode == 0 and tmp_path.is_file() and tmp_path.stat().st_size > 10000
                if uretildi:
                    srv.otomatik_film.fc.yerine_koy(tmp_path, mp4_path)
                simdi = avi_path.stat()
                if (simdi.st_mtime_ns, simdi.st_size) == (once.st_mtime_ns, once.st_size):
                    return mp4_path if uretildi else None
                mp4_path.unlink(missing_ok=True)
        except Exception as e:
            print(f"[Film] Ön izleme üretilemedi: {type(e).__name__}: {e}")
        finally:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass
    return None


class FilmRoutesMixin:
    """Mixed into studio.server.StudioRequestHandler; the routers call these methods."""

    # -----------------------------------------------------------------------
    # API: Auto-Chain Film Handlers
    # -----------------------------------------------------------------------
    def _istek_bozuk(self, ayrinti: str) -> None:
        """For requests the interface never sends: the detail is only useful in the server window."""
        print(f"[Film] {self.path.partition('?')[0]}: {ayrinti}")
        self.send_error_json(film_bilgi.ISTEK_BOZUK, 400)

    def _film_govdesi(self, azami: int = 500000) -> dict | None:
        """The JSON body of a film request; answers 400 and returns None when it is not usable."""
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= azami:
                raise ValueError(f"{length} bayt")
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(body, dict):
                raise ValueError("JSON nesnesi değil")
        except ValueError as e:
            self._istek_bozuk(f"gövde okunamadı: {e}")
            return None
        return body

    def handle_get_film_status(self, query_str: str):
        target_id = (urllib.parse.parse_qs(query_str or "").get("film_id") or [""])[0].strip() or srv._active_film_id
        if not target_id:
            try:
                target_id = max((f for f in srv.FILM_JOBS_DIR.iterdir() if f.is_dir() and f.name.startswith("film_")),
                                key=lambda f: f.stat().st_mtime).name
            except (OSError, ValueError):
                self.send_json({"success": False, "film": None, "message": "Henüz film yok."})
                return

        film_dir = srv.FILM_JOBS_DIR / target_id
        if not _FILM_ID_RE.match(target_id) or not srv.is_safe_subpath(film_dir, [srv.FILM_JOBS_DIR]):
            self._istek_bozuk(f"film_id {target_id!r}")
            return
        try:
            durum, etkin = film_durumu.film_durumu(srv, film_dir)
        except Exception as e:
            print(f"[Film] {target_id} durumu okunamadı: {type(e).__name__}: {e}")
            self.send_error_json("Filmin durumu okunamadı.", 500)
            return
        if durum is None:
            self.send_error_json(film_bilgi.FILM_YOK, 404)
            return
        self.send_json({"success": True, "film": durum, "is_active": etkin})

    def handle_get_film_preview(self, query_str: str):
        """Tekil sahne video.avi klibi için CPU-only H.264/AAC preview.mp4 üretir/döndürür."""
        qs = urllib.parse.parse_qs(query_str or "")
        raw_path = (qs.get("path") or [""])[0].strip()
        if not raw_path:
            self._istek_bozuk("path yok")
            return
        cand = srv.resolve_media_path(raw_path, [srv.FILM_JOBS_DIR])
        if not cand or not cand.is_file() or cand.suffix.lower() != ".avi":
            self.send_error_json("Sahnenin videosu bulunamadı.", 404)
            return
        mp4 = _ensure_preview_mp4(cand)
        adres = film_bilgi.medya_adresi(srv, mp4) if mp4 else ""
        if not adres:
            self.send_error_json("Bu sahne burada açılmadı. İndirip izleyebilirsiniz.", 500)
            return
        self.send_json({"success": True, "video_url": adres})

    def handle_get_film_list(self):
        films = []
        try:
            klasorler = sorted((f for f in srv.FILM_JOBS_DIR.iterdir() if f.is_dir() and f.name.startswith("film_")),
                               key=lambda f: f.stat().st_mtime, reverse=True)
        except OSError:
            klasorler = []
        for f in klasorler:
            if len(films) == 20:
                break
            try:
                etkin = srv.surec.film_etkin_mi(f.name)  # before reading: see film_durumu.film_durumu
                durum = srv.otomatik_film.so.json_oku(f / "film_durum.json")
                films.append(film_bilgi.liste_satiri(srv, f, durum, etkin))
            except Exception:
                continue
        self.send_json({"success": True, "films": films})

    def handle_post_film_start(self):
        body = self._film_govdesi()
        if body is None:
            return
        try:
            senaryo = film_bilgi.senaryo_kur(srv, body)
        except film_bilgi.IstekHatasi as e:
            self.send_error_json(str(e), 400)
            return
        self._film_baslat(senaryo, None, {
            "message": f"'{senaryo['baslik']}' üretiliyor.",
            "total_scenes": len(senaryo["sahneler"]),
            "approval_mode": senaryo["onayli_mod"],
        })

    def _film_baslat(self, senaryo: dict, film_id: str | None, yanit: dict) -> None:
        try:
            film_id = srv._launch_film_job(senaryo, film_id=film_id)
        except srv.surec.MesgulHatasi as e:
            self.send_error_json(str(e), 409)
        except Exception as e:
            print(f"[Film] {type(e).__name__}: {e}")
            neden = srv.otomatik_film.film_kosu.hata_nedeni(e) if srv.otomatik_film else ()
            self.send_error_json(" ".join(("Film başlatılamadı.", *neden)), 500)
        else:
            self.send_json({"success": True, "film_id": film_id, **yanit})

    def handle_post_film_resume(self):
        """Mevcut film_id klasöründen (tamamlanan sahneleri atlayıp) üretimi kaldığı yerden devam ettirir."""
        body = self._film_govdesi(50000)
        if body is None:
            return
        film_id = str(body.get("film_id") or "").strip()
        if not _FILM_ID_RE.match(film_id):
            self._istek_bozuk(f"film_id {film_id!r}")
            return
        film_dir = srv.FILM_JOBS_DIR / film_id
        if not srv.is_safe_subpath(film_dir, [srv.FILM_JOBS_DIR]) or not film_dir.is_dir():
            self.send_error_json(film_bilgi.FILM_YOK, 404)
            return
        if not (film_dir / "senaryo.json").is_file():
            self.send_error_json("Filmin senaryosu bulunamadı, kaldığı yerden devam edilemiyor.", 404)
            return
        if not srv.surec.film_etkin_mi(film_id):
            film_durumu.toparla(srv, film_dir)
        senaryo = srv.otomatik_film.so.json_oku(film_dir / "senaryo.json")
        if not senaryo:
            print(f"[Film] {film_id}: senaryo.json okunamadı")
            self.send_error_json("Filmin senaryosu okunamadı, kaldığı yerden devam edilemiyor.", 500)
            return
        self._film_baslat(senaryo, film_id, {"message": f"'{senaryo.get('baslik') or film_id}' kaldığı yerden devam ediyor."})

    def handle_post_film_action(self):
        """The user's decision on the scene the film is waiting with: approve, retry or stitch (end the film here)."""
        body = self._film_govdesi()
        if body is None:
            return
        film_id = str(body.get("film_id") or "").strip() or srv._active_film_id or ""
        action = str(body.get("action") or "").strip().lower()
        prompt = str(body.get("prompt") or "").strip()
        if not film_id or action not in _KARARLAR:
            self._istek_bozuk(f"film_id {film_id!r}, action {action!r}")
            return
        film_dir = srv.FILM_JOBS_DIR / film_id
        if not srv.is_safe_subpath(film_dir, [srv.FILM_JOBS_DIR]) or not (film_dir / "film_durum.json").is_file():
            self.send_error_json(film_bilgi.FILM_YOK, 404)
            return
        durum = srv.otomatik_film.so.json_oku(film_dir / "film_durum.json") or {}
        bekleyen = durum.get("bekleyen_sahne")
        # A second click must not decide about the next scene, which nobody has seen yet.
        if durum.get("durum") != "onay_bekliyor" or str(body.get("sahne") or bekleyen) != str(bekleyen):
            self.send_error_json("Bu sahne artık onay beklemiyor.", 409)
            return
        # While the film waits, the card is free for an AI enhancement or a text; the next render must not start on top of it.
        cekim_var = action == "retry" or (action == "approve" and str(bekleyen) != str(durum.get("toplam_sahne")))
        suren = "sonislem" if srv._is_gpu_postprocess_busy() else "istem" if srv.surec.metin_yaziliyor() else ""
        if cekim_var and suren:
            self.send_error_json(srv.surec.mesgul_mesaji({"tur": suren}), 409)
            return
        sinyal, mesaj = _KARARLAR[action]
        try:
            if action == "retry":
                tohum = film_bilgi.onayda_tohum(srv, film_dir, body.get("seed"), prompt)
                # The engine reads the two text files when it sees retry.signal, so the signal comes last.
                for ad, metin in (("guncel_istem.txt", prompt), ("guncel_tohum.txt", "" if tohum is None else str(tohum))):
                    if metin:
                        (film_dir / ad).write_text(metin, encoding="utf-8")
                    else:
                        (film_dir / ad).unlink(missing_ok=True)
            (film_dir / sinyal).write_text(action, encoding="ascii")
        except film_bilgi.IstekHatasi as e:
            self.send_error_json(str(e), 400)
        except OSError as e:
            print(f"[Film] Karar kaydedilemedi: {e}")
            self.send_error_json("Karar kaydedilemedi. Yeniden deneyin.", 500)
        else:
            self.send_json({"success": True, "message": mesaj})

    def handle_post_film_cancel(self):
        """Stops the running film. A DUR file is left only when something will read it: a stale one blocks the next job."""
        film_id = srv._active_film_id
        if not film_id and (srv.surec.mesgul_bilgisi() or {}).get("tur") != "dis":
            self.send_json({"success": True, "stopping": False, "message": "Süren film yok."})
            return
        try:
            srv.DUR_FILE.write_text("DUR", encoding="ascii")
            if film_id:
                (srv.FILM_JOBS_DIR / film_id / "DUR").write_text("DUR", encoding="ascii")
        except OSError as e:
            print(f"[Film] DUR dosyası yazılamadı: {e}")
            self.send_error_json("Durdurma isteği kaydedilemedi. Yeniden deneyin.", 500)
            return
        if film_id and srv._active_film_id != film_id:  # it ended meanwhile and has cleaned up already
            srv._film_dur_temizle(srv.FILM_JOBS_DIR / film_id)
        self.send_json({"success": True, "stopping": True, "film_id": film_id, "message": "Film durduruluyor. Biten sahneler duruyor."})

    # -----------------------------------------------------------------------
    # API: Qwen 2.5 7B Prompt Enhance & Auto-Film AI Script Writer
    # -----------------------------------------------------------------------
    def handle_post_prompt_enhance(self):
        body = self._film_govdesi()
        if body is None:
            return
        prompt = str(body.get("prompt") or "").strip()
        if not prompt:
            self.send_error_json("İstem boş. Çekilecek görüntüyü yazın.", 400)
            return
        if len(prompt) > film_bilgi.AZAMI_ISTEM:
            self.send_error_json(film_bilgi.ISTEM_UZUN, 400)
            return

        mode = str(body.get("mode") or "cinematic").strip()
        frame_ref = str(body.get("frame_ref") or "none").strip()
        visual_style = str(body.get("visual_style") or "auto").strip()
        model_variant = str(body.get("model_variant") or "censored").strip()
        frames = body.get("frames") or 209
        for alan, deger, gecerli in (("mode", mode, srv.ALLOWED_PROMPT_MODES), ("frame_ref", frame_ref, srv.ALLOWED_FRAME_REFS),
                                     ("visual_style", visual_style, srv.ALLOWED_VISUAL_STYLES),
                                     ("model_variant", model_variant, srv.ALLOWED_MODEL_VARIANTS)):
            if deger not in gecerli:
                self._istek_bozuk(f"{alan} {deger!r}")
                return
        if not str(frames).isdigit():
            self._istek_bozuk(f"frames {frames!r}")
            return

        if srv._is_gpu_busy_for_llm():
            self.send_error_json(srv.surec.mesgul_mesaji(), 409)
            return

        res = srv.enhance_prompt_with_qwen(
            prompt=prompt,
            mode=mode,
            frames=int(frames),
            frame_ref=frame_ref,
            visual_style=visual_style,
            include_audio=bool(body.get("include_audio", True)),
            model_variant=model_variant,
            character_context=str(body.get("character_context") or ""),
        )
        if not res.get("success"):
            code = 409 if res.get("error_code") == "VRAM_BUSY" else 500
            self.send_error_json(res.get("error") or "Model yanıt vermedi, yeniden deneyin.", code)
            return
        self.send_json(res)

    def handle_post_film_generate_script(self):
        body = self._film_govdesi()
        if body is None:
            return
        story = str(body.get("story") or "").strip()
        if not story:
            self.send_error_json("Hikâye boş. Filmde ne olacağını yazın.", 400)
            return
        if len(story) > 10000:
            self.send_error_json("Hikâye en çok 10.000 karakter olabilir.", 400)
            return
        scene_count = str(body.get("scene_count") or 3).strip()
        if not scene_count.isdigit() or not 2 <= int(scene_count) <= 8:
            self.send_error_json("Sahne sayısı 2 ile 8 arasında olmalı.", 400)
            return
        scene_count = int(scene_count)

        conn_mode = str(body.get("connection_mode") or "zincir").strip()
        variant = str(body.get("model_variant") or "censored").strip()
        vstyle = str(body.get("visual_style") or "auto").strip()
        for alan, deger, gecerli in (("connection_mode", conn_mode, ("zincir", "kesme", "karma")),
                                     ("model_variant", variant, srv.ALLOWED_MODEL_VARIANTS),
                                     ("visual_style", vstyle, srv.ALLOWED_VISUAL_STYLES)):
            if deger not in gecerli:
                self._istek_bozuk(f"{alan} {deger!r}")
                return

        if srv._is_gpu_busy_for_llm():
            self.send_error_json(srv.surec.mesgul_mesaji(), 409)
            return

        include_audio = bool(body.get("include_audio", True))
        sys_p = (
            f"You are an expert MiniMax H3 film director. Break the story into exactly {scene_count} sequential scenes.\n"
            f"Output strictly in blocks:\nTITLE: <title>\nCHARACTER: <consistent character look in English>\n"
            f"---SCENE 1---\nNAME: <short name>\nLINK: <metin|zincir|kesme>\nFRAMES: <209|192>\nSUMMARY_TR: <1 Turkish sentence>\nPROMPT: <English MiniMax H3 prompt>\n"
            f"Connection mode: {conn_mode}. Visual style: {vstyle}. Include audio: {include_audio}."
        )
        res = srv._run_qwen_cli(sys_p, story, model_variant=variant, max_tokens=1536)
        if not res.get("success"):
            self.send_error_json(res.get("error") or "Model yanıt vermedi, yeniden deneyin.", 500)
            return

        parsed = srv.parse_qwen_film_script(res["text"], scene_count=scene_count, connection_mode=conn_mode)
        self.send_json({
            "success": True,
            "title": parsed["title"],
            "character_note": parsed["character_note"],
            "scenes": parsed["scenes"],
            "model_variant": variant,
        })
