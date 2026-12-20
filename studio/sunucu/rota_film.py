"""Auto Film routes and the Qwen prompt/script helpers.

Split out of studio/server.py. Shared state, constants and every server-level function are
reached through ``srv`` (studio.server, or __main__ when server.py runs directly); server.py
binds it at import time, so patches such as mock.patch.object(srv, "JOBS_DIR") reach this code.
"""

import json
import os
import threading
import time
import urllib.parse
import uuid

srv = None  # bound by studio/server.py at import time


class FilmRoutesMixin:
    """Mixed into studio.server.StudioRequestHandler; the routers call these methods."""

    # -----------------------------------------------------------------------
    # API: Auto-Chain Film Handlers
    # -----------------------------------------------------------------------
    def handle_get_film_status(self, query_str: str):
        target_id = None
        if query_str:
            q = urllib.parse.parse_qs(query_str)
            if "film_id" in q:
                target_id = q["film_id"][0].strip()

        if not target_id:
            target_id = srv._active_film_id

        if not target_id:
            try:
                film_folders = sorted(
                    [f for f in srv.FILM_JOBS_DIR.iterdir() if f.is_dir() and f.name.startswith("film_")],
                    key=lambda x: x.stat().st_mtime,
                    reverse=True
                )
                if film_folders:
                    target_id = film_folders[0].name
            except Exception:
                pass

        if not target_id:
            self.send_json({"success": False, "film": None, "message": "Aktif veya kayıtlı film bulunamadı"})
            return

        film_dir = srv.FILM_JOBS_DIR / target_id
        durum_file = film_dir / "film_durum.json"
        if not durum_file.is_file():
            self.send_error_json(f"Film durumu bulunamadı: {target_id}", 404)
            return

        try:
            durum = json.loads(durum_file.read_text(encoding="utf-8"))
        except Exception as e:
            self.send_error_json(f"Film durum dosyası okunamadı: {e}", 500)
            return

        birlesik_film = durum.get("birlesik_film")
        if birlesik_film:
            video_cand = srv.ROOT / birlesik_film
            if video_cand.is_file():
                durum["video_url"] = f"/media/{birlesik_film.replace(os.sep, '/')}"

        is_active = bool(srv._active_film_id == target_id and srv._active_film_thread is not None and srv._active_film_thread.is_alive())
        if not is_active and durum.get("durum") in ("calisiyor", "birlestiriliyor", "onay_bekliyor"):
            durum["durum"] = "durduruldu"
            durum["hata"] = "Sunucu yeniden başlatıldığı için işlem kesildi."
            durum["hata_turu"] = "SUNUCU_RESTART"
            durum["hata_aciklama"] = "Sunucu yeniden başlatıldığında devam eden arka plan görevi sonlandı."
            durum["hata_cozum"] = "'Filmi Başlat' butonuna tıklayarak işlemi kaldığı yerden devam ettirebilirsiniz."
            try:
                durum_file.write_text(json.dumps(durum, indent=2, ensure_ascii=False), encoding="utf-8")
            except Exception:
                pass

        self.send_json({
            "success": True,
            "film": durum,
            "is_active": is_active
        })

    def handle_get_film_list(self):
        films = []
        try:
            if srv.FILM_JOBS_DIR.exists():
                for f in sorted(srv.FILM_JOBS_DIR.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
                    if not f.is_dir() or not f.name.startswith("film_"):
                        continue
                    durum_file = f / "film_durum.json"
                    if durum_file.is_file():
                        try:
                            d = json.loads(durum_file.read_text(encoding="utf-8"))
                            films.append(d)
                        except Exception:
                            pass
        except Exception:
            pass

        self.send_json({"success": True, "films": films[:20]})

    def handle_post_film_start(self):
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0 or length > 500000:
            self.send_error_json("Geçersiz istek boyutu", 400)
            return

        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception as e:
            self.send_error_json(f"JSON çözümlenemedi: {e}", 400)
            return

        raw_scenes = body.get("scenes")
        if not isinstance(raw_scenes, list) or len(raw_scenes) < 1:
            self.send_error_json("En az 1 sahne belirtilmelidir", 400)
            return
        if len(raw_scenes) > 20:
            self.send_error_json("En fazla 20 sahne eklenebilir", 400)
            return

        if srv.get_active_job() or (srv._active_film_thread and srv._active_film_thread.is_alive()):
            self.send_error_json("GPU meşgul: Aktif bir üretim görevi zaten çalışıyor", 409)
            return

        title = str(body.get("title") or "Otomatik Film").strip()
        single_process = bool(body.get("single_process", True))
        approval_mode = bool(body.get("approval_mode", False))
        width = int(body.get("width", 640))
        height = int(body.get("height", 384))
        seed = int(body.get("seed", 42))
        fps = int(body.get("fps", 24))

        scenes_formatted = []
        for idx, sc in enumerate(raw_scenes, start=1):
            prompt = str(sc.get("prompt") or sc.get("istem") or "").strip()
            if not prompt:
                self.send_error_json(f"Sahne {idx} için istem metni boş olamaz", 400)
                return
            baglanti = str(sc.get("baglanti") or ("metin" if idx == 1 else "zincir")).lower()
            default_kare = 209 if (idx == 1 or baglanti in ("kesme", "erime")) else 192
            kare = int(sc.get("frames") or sc.get("kare") or default_kare)
            scenes_formatted.append({
                "sahne": idx,
                "ad": str(sc.get("name") or sc.get("ad") or f"Sahne {idx}"),
                "istem": prompt,
                "kare": kare,
                "baglanti": baglanti
            })

        senaryo = {
            "baslik": title,
            "tek_asama": single_process,
            "onayli_mod": approval_mode,
            "genislik": width,
            "yukseklik": height,
            "tohum": seed,
            "fps": fps,
            "sahneler": scenes_formatted
        }

        if srv.otomatik_film:
            hatalar = srv.otomatik_film.senaryo_dogrula(senaryo)
            if hatalar:
                self.send_error_json("Senaryo doğrulama hatası: " + "; ".join(hatalar), 400)
                return

        srv._film_eski_dur_temizle()
        film_id = time.strftime("film_%Y%m%d_%H%M%S_") + uuid.uuid4().hex[:6]
        film_dir = srv.FILM_JOBS_DIR / film_id
        film_dir.mkdir(parents=True, exist_ok=True)

        def _worker():
            srv._active_film_id = film_id
            try:
                srv.clean_system_memory()
                if srv.otomatik_film:
                    srv.otomatik_film.calistir_senaryo(
                        senaryo,
                        tek_asama=single_process,
                        film_dir=film_dir,
                        onayli_mod=approval_mode
                    )
            finally:
                srv._film_dur_temizle(film_dir)
                srv._active_film_id = None
                srv.clean_system_memory()

        srv._active_film_thread = threading.Thread(target=_worker, daemon=True)
        srv._active_film_thread.start()

        self.send_json({
            "success": True,
            "film_id": film_id,
            "message": f"'{title}' otomatik film üretimi başlatıldı",
            "total_scenes": len(scenes_formatted),
            "approval_mode": approval_mode
        })

    def handle_post_film_resume(self):
        """Mevcut film_id klasöründen (tamamlanan sahneleri atlayıp) üretimi kaldığı yerden devam ettirir."""
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0 or length > 50000:
            self.send_error_json("Geçersiz istek boyutu", 400)
            return

        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception as e:
            self.send_error_json(f"JSON çözümlenemedi: {e}", 400)
            return

        film_id = str(body.get("film_id") or "").strip()
        if not film_id or not film_id.startswith("film_") or "/" in film_id or "\\" in film_id or ".." in film_id:
            self.send_error_json("Geçersiz film_id", 400)
            return

        film_dir = (srv.FILM_JOBS_DIR / film_id).resolve()
        if not srv.is_safe_subpath(film_dir, [srv.FILM_JOBS_DIR]) or not film_dir.is_dir():
            self.send_error_json(f"Film klasörü bulunamadı: {film_id}", 404)
            return

        senaryo_path = film_dir / "senaryo.json"
        if not senaryo_path.is_file():
            self.send_error_json("senaryo.json bulunamadı; kaldığı yerden devam edilemiyor", 404)
            return

        if srv.get_active_job() or (srv._active_film_thread and srv._active_film_thread.is_alive()):
            self.send_error_json("GPU meşgul: Aktif bir üretim görevi zaten çalışıyor", 409)
            return

        try:
            senaryo = json.loads(senaryo_path.read_text(encoding="utf-8"))
        except Exception as e:
            self.send_error_json(f"senaryo.json okunamadı: {e}", 500)
            return

        single_process = bool(senaryo.get("tek_asama", True))
        approval_mode = bool(senaryo.get("onayli_mod", False))
        srv._film_eski_dur_temizle()

        def _worker():
            srv._active_film_id = film_id
            try:
                srv.clean_system_memory()
                if srv.otomatik_film:
                    srv.otomatik_film.calistir_senaryo(
                        senaryo,
                        tek_asama=single_process,
                        film_dir=film_dir,
                        onayli_mod=approval_mode
                    )
            finally:
                srv._film_dur_temizle(film_dir)
                srv._active_film_id = None
                srv.clean_system_memory()

        srv._active_film_thread = threading.Thread(target=_worker, daemon=True)
        srv._active_film_thread.start()

        self.send_json({
            "success": True,
            "film_id": film_id,
            "message": f"'{senaryo.get('baslik') or film_id}' kaldığı yerden devam ediyor"
        })

    def handle_post_film_action(self):
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0 or length > 500000:
            self.send_error_json("Geçersiz istek boyutu", 400)
            return

        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception as e:
            self.send_error_json(f"JSON çözümlenemedi: {e}", 400)
            return

        film_id = str(body.get("film_id") or "").strip()
        action = str(body.get("action") or "").strip().lower()
        prompt = str(body.get("prompt") or "").strip()

        if not film_id:
            film_id = srv._active_film_id or ""

        if not film_id:
            self.send_error_json("film_id parametresi zorunludur", 400)
            return

        film_dir = srv.FILM_JOBS_DIR / film_id
        if not srv.is_safe_subpath(film_dir, [srv.FILM_JOBS_DIR]) or not film_dir.is_dir():
            self.send_error_json("Geçersiz veya bulunamayan film dizini", 404)
            return

        durum_file = film_dir / "film_durum.json"
        if not durum_file.is_file():
            self.send_error_json("Film durum dosyası bulunamadı", 404)
            return

        if action == "approve":
            sig_file = film_dir / "onay.signal"
            sig_file.write_text("APPROVE", encoding="ascii")
            self.send_json({
                "success": True,
                "message": "Sahne onaylandı; sonraki aşamaya geçiliyor"
            })
            return

        elif action == "retry":
            if prompt:
                try:
                    (film_dir / "guncel_istem.txt").write_text(prompt, encoding="utf-8")
                except Exception:
                    pass
            sig_file = film_dir / "retry.signal"
            sig_file.write_text("RETRY", encoding="ascii")
            self.send_json({
                "success": True,
                "message": "Sahne yeniden üretime alındı; önceki video siliniyor"
            })
            return

        elif action == "stitch":
            sig_file = film_dir / "birlestir.signal"
            sig_file.write_text("STITCH", encoding="ascii")
            self.send_json({
                "success": True,
                "message": "Mevcut onaylanmış sahnelerle montaj başlatılıyor"
            })
            return

        else:
            self.send_error_json(f"Geçersiz aksiyon '{action}'. 'approve', 'retry' veya 'stitch' olmalıdır", 400)
            return

    def handle_post_film_cancel(self):
        try:
            srv.DUR_FILE.write_text("DUR", encoding="ascii")
            if srv._active_film_id:
                film_dur = srv.FILM_JOBS_DIR / srv._active_film_id / "DUR"
                film_dur.write_text("DUR", encoding="ascii")
        except Exception as e:
            self.send_error_json(f"DUR dosyası yazılamadı: {e}", 500)
            return

        self.send_json({"success": True, "message": "Film durdurma sinyali iletildi"})

    # -----------------------------------------------------------------------
    # API: Qwen 2.5 7B Prompt Enhance & Auto-Film AI Script Writer
    # -----------------------------------------------------------------------
    def handle_post_prompt_enhance(self):
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0 or length > 500000:
            self.send_error_json("Geçersiz istek boyutu", 400)
            return
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception as e:
            self.send_error_json(f"JSON çözümlenemedi: {e}", 400)
            return

        prompt = str(body.get("prompt") or "").strip()
        if not prompt:
            self.send_error_json("İstem metni boş olamaz", 400)
            return
        if len(prompt) > 20000:
            self.send_error_json("İstem metni 20.000 karakteri aşamaz", 400)
            return

        mode = str(body.get("mode") or "cinematic").strip()
        frame_ref = str(body.get("frame_ref") or "none").strip()
        visual_style = str(body.get("visual_style") or "auto").strip()
        model_variant = str(body.get("model_variant") or "censored").strip()
        if mode not in srv.ALLOWED_PROMPT_MODES:
            self.send_error_json(f"Geçersiz mod: {mode}", 400)
            return
        if frame_ref not in srv.ALLOWED_FRAME_REFS:
            self.send_error_json(f"Geçersiz kare referansı: {frame_ref}", 400)
            return
        if visual_style not in srv.ALLOWED_VISUAL_STYLES:
            self.send_error_json(f"Geçersiz görsel stil: {visual_style}", 400)
            return
        if model_variant not in srv.ALLOWED_MODEL_VARIANTS:
            self.send_error_json(f"Geçersiz model türü: {model_variant}", 400)
            return

        if srv._is_gpu_busy_for_llm():
            self.send_error_json("GPU meşgul: Video üretimi sırasında LLM çalıştırılamaz", 409)
            return

        res = srv.enhance_prompt_with_qwen(
            prompt=prompt,
            mode=mode,
            frames=int(body.get("frames") or 209),
            frame_ref=frame_ref,
            visual_style=visual_style,
            include_audio=bool(body.get("include_audio", True)),
            model_variant=model_variant,
            character_context=str(body.get("character_context") or ""),
        )
        if not res.get("success"):
            code = 409 if res.get("error_code") == "VRAM_BUSY" else 500
            self.send_error_json(res.get("error") or "İstem zenginleştirilemedi", code)
            return
        self.send_json(res)

    def handle_post_film_generate_script(self):
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0 or length > 500000:
            self.send_error_json("Geçersiz istek boyutu", 400)
            return
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception as e:
            self.send_error_json(f"JSON çözümlenemedi: {e}", 400)
            return

        story = str(body.get("story") or "").strip()
        if not story:
            self.send_error_json("Hikâye metni boş olamaz", 400)
            return
        if len(story) > 10000:
            self.send_error_json("Hikâye metni 10.000 karakteri aşamaz", 400)
            return

        scene_count = int(body.get("scene_count") or 3)
        if scene_count < 2 or scene_count > 8:
            self.send_error_json("Sahne sayısı 2-8 arasında olmalıdır", 400)
            return

        conn_mode = str(body.get("connection_mode") or "zincir").strip()
        if conn_mode not in ("zincir", "kesme", "karma"):
            self.send_error_json(f"Geçersiz bağlantı modu: {conn_mode}", 400)
            return

        variant = str(body.get("model_variant") or "censored").strip()
        if variant not in srv.ALLOWED_MODEL_VARIANTS:
            self.send_error_json(f"Geçersiz model türü: {variant}", 400)
            return

        vstyle = str(body.get("visual_style") or "auto").strip()
        if vstyle not in srv.ALLOWED_VISUAL_STYLES:
            self.send_error_json(f"Geçersiz görsel stil: {vstyle}", 400)
            return

        if srv._is_gpu_busy_for_llm():
            self.send_error_json("GPU meşgul: Video üretimi sırasında senaryo yazılamaz", 409)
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
            self.send_error_json(res.get("error") or "Senaryo üretilemedi", 500)
            return

        parsed = srv.parse_qwen_film_script(res["text"], scene_count=scene_count, connection_mode=conn_mode)
        self.send_json({
            "success": True,
            "title": parsed["title"],
            "character_note": parsed["character_note"],
            "scenes": parsed["scenes"],
            "model_variant": variant,
        })
