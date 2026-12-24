"""Queue, restart, character and template routes.

Split out of studio/server.py. Shared state, constants and every server-level function are
reached through ``srv`` (studio.server, or __main__ when server.py runs directly); server.py
binds it at import time, so patches such as mock.patch.object(srv, "JOBS_DIR") reach this code.
"""

import json
import re
import time
import uuid

from studio.series_scenes import bos_ad

srv = None  # bound by studio/server.py at import time


class QueueRoutesMixin:
    """Mixed into studio.server.StudioRequestHandler; the routers call these methods."""

    # -----------------------------------------------------------------------
    # API: Queue Handlers
    # -----------------------------------------------------------------------
    def handle_get_queue(self):
        with srv._queue_lock:
            q_copy = list(srv._job_queue)
        self.send_json({"success": True, "queue": q_copy})

    def handle_post_queue_add(self):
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
        mode = str(body.get("mode") or "video").strip().lower()
        strength = max(0.25, min(0.95, float(body.get("strength", 0.60))))
        photo_model = str(body.get("photo_model", "z_image_turbo")).strip().lower()
        try:
            batch_count = max(1, min(4, int(body.get("batch_count", 1) or 1)))
        except (ValueError, TypeError):
            batch_count = 1
        vae_tiling = bool(body.get("vae_tiling", False))
        vram_mode = "full" if str(body.get("vram_mode", "offload")).strip().lower() == "full" else "offload"
        raw_refs = body.get("ref_images")
        ref_images = [str(x).strip() for x in raw_refs if str(x).strip()] if isinstance(raw_refs, list) else []
        photo_overrides = srv.parse_photo_overrides(body)

        if mode == "photo":
            frames = int(body.get("frames", 1))
        else:
            frames = int(body.get("frames", 209))

        raw_seed = body.get("seed")
        if raw_seed is None or raw_seed == "" or str(raw_seed).strip().lower() in ("-1", "random", "null", "none"):
            seed = -1
        else:
            try:
                seed = int(raw_seed)
            except (ValueError, TypeError):
                seed = -1

        width = int(body.get("width", 640))
        height = int(body.get("height", 384))
        raw_init = body.get("init_img")
        init_img = str(raw_init).strip() if raw_init and str(raw_init).strip().lower() not in ("none", "null", "") else ""
        raw_end = body.get("end_img")
        end_img = str(raw_end).strip() if raw_end and str(raw_end).strip().lower() not in ("none", "null", "") else ""
        single_process = bool(body.get("single_process", False))
        fps = int(body.get("fps", 24))

        if not prompt:
            self.send_error_json("İstem (prompt) boş olamaz", 400)
            return
        if len(prompt) > 20000:
            self.send_error_json("İstem en fazla 20000 karakter olabilir", 400)
            return
        profile_id = ""
        if mode != "photo":
            p_err, profile_id, frames, width, height = srv.resolve_video_profile(
                body.get("profile"), frames, width, height,
                init_img=init_img, end_img=end_img, single_process=single_process,
                frames_given=body.get("frames") not in (None, ""),
            )
            if p_err:
                self.send_error_json(p_err, 400)
                return
            if profile_id:
                p_why = srv.video_profile_unavailable_reason(profile_id, frames)
                if p_why:
                    self.send_error_json(p_why, 400)
                    return
        if mode != "photo" and not profile_id and frames not in srv.VALID_FRAMES:
            self.send_error_json(f"Kare sayısı {srv.VALID_FRAMES} listesinden biri olmalıdır", 400)
            return
        if seed != -1 and not (0 <= seed <= 2**31 - 1):
            self.send_error_json("Tohum (seed) 0 ile 2147483647 arasında olmalıdır veya -1 (rastgele) bırakılmalıdır", 400)
            return
        if width % 32 != 0 or height % 32 != 0:
            self.send_error_json("Genişlik ve yükseklik 32'nin tam katı olmalıdır", 400)
            return
        if mode != "photo" and (width * height) < (640 * 384):
            self.send_error_json("Çözünürlük alanı kalibre standarttan küçük olamaz", 400)
            return

        qid = f"q-{time.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:4]}"
        item = {
            "queue_id": qid,
            "prompt": prompt,
            "mode": mode,
            "photo_model": photo_model,
            "strength": strength,
            "batch_count": batch_count,
            "vae_tiling": vae_tiling,
            "vram_mode": vram_mode,
            "ref_images": ref_images[:4],
            "photo_overrides": {k: v for k, v in photo_overrides.items() if v is not None},
            "frames": frames,
            "fps": fps,
            "seed": seed,
            "width": width,
            "height": height,
            "init_img": init_img,
            "end_img": end_img,
            "single_process": single_process,
            "status": "pending",
            "job_id": None,
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "started_at": None,
            "completed_at": None,
            "error": None,
        }
        if profile_id:
            item["profile"] = profile_id
        with srv._queue_lock:
            srv._job_queue.append(item)
        srv.save_queue_to_disk()
        self.send_json({"success": True, "item": item, "queue_len": len(srv._job_queue)})

    def handle_post_restart(self):
        """Restarts the server. Work on the graphics card, scene breaks of a film included, is never cut short."""
        beklenen = srv.kuyruk.yeniden_baslat()
        if beklenen:
            self.send_json({
                "success": True,
                "waiting": True,
                "status": "waiting",
                "active_job": beklenen["kimlik"],
                "message": f"Şu an {srv.surec.mesgul_ne(beklenen)} sürüyor. Bitince Studio kendiliğinden yeniden açılacak. "
                           "O zamana kadar kuyruktan yeni iş başlamaz."
            })
        else:
            self.send_json({
                "success": True,
                "waiting": False,
                "status": "restarting",
                "message": "Studio yeniden başlatılıyor."
            })

    def handle_post_queue_remove(self):
        length = int(self.headers.get("Content-Length", 0))
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
        except Exception as e:
            self.send_error_json(f"JSON çözümlenemedi: {e}", 400)
            return
        qid = str(body.get("queue_id") or "").strip()
        if not qid:
            self.send_error_json("queue_id belirtilmelidir", 400)
            return
        removed = False
        with srv._queue_lock:
            for i, it in enumerate(srv._job_queue):
                if it.get("queue_id") == qid:
                    if it.get("status") == "pending":
                        srv._job_queue.pop(i)
                        removed = True
                    break
        if removed:
            srv.save_queue_to_disk()
            self.send_json({"success": True, "removed": qid})
        else:
            self.send_error_json("Kuyruk öğesi bulunamadı veya beklemede değil", 404)

    def handle_post_queue_clear(self):
        with srv._queue_lock:
            srv._job_queue = [it for it in srv._job_queue if it.get("status") == "running"]
        srv.save_queue_to_disk()
        self.send_json({"success": True, "queue": srv._job_queue})

    # -----------------------------------------------------------------------
    # API: Characters Handlers
    # -----------------------------------------------------------------------
    def handle_post_characters(self):
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0 or length > 500000:
            self.send_error_json("Geçersiz istek boyutu", 400)
            return
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception as e:
            self.send_error_json(f"JSON çözümlenemedi: {e}", 400)
            return

        name = str(body.get("name") or "").strip()
        if not name:
            self.send_error_json("Karakter adı boş olamaz", 400)
            return

        chars = srv.load_characters()
        cid = str(body.get("id") or "").strip().lower()
        if not cid:
            # The same name again updates that character. Another name with the same plain letters (Gül and Göl are both
            # g-l) is another character and must not replace it.
            ayni = (str(c.get("id") or "") for c in chars if str(c.get("name")).casefold() == name.casefold())
            kok = re.sub(r"[^a-z0-9_-]+", "-", name.lower()).strip("-") or "char-" + uuid.uuid4().hex[:4]
            cid = next(ayni, "") or bos_ad(kok, {c.get("id") for c in chars})

        role = str(body.get("role") or "").strip()
        description = str(body.get("description") or "").strip()
        prompt_snippet = str(body.get("prompt_snippet") or "").strip()
        face_img = str(body.get("face_img") or "").strip()
        avatar_url = str(body.get("avatar_url") or "").strip()

        updated = False
        for c in chars:
            if c.get("id") == cid:
                c.update({
                    "name": name,
                    "role": role,
                    "description": description,
                    "prompt_snippet": prompt_snippet,
                    "face_img": face_img,
                    "avatar_url": avatar_url,
                })
                updated = True
                break
        if not updated:
            chars.append({
                "id": cid,
                "name": name,
                "role": role,
                "description": description,
                "prompt_snippet": prompt_snippet,
                "face_img": face_img,
                "avatar_url": avatar_url,
            })
        if not srv.save_characters(chars):
            self.send_error_json("Karakter kaydedilemedi. Diskte yer kalmamış ya da dosya başka bir programda açık olabilir.", 500)
            return
        self.send_json({"success": True, "characters": chars, "character_id": cid})

    def handle_post_characters_delete(self):
        length = int(self.headers.get("Content-Length", 0))
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
        except Exception as e:
            self.send_error_json(f"JSON çözümlenemedi: {e}", 400)
            return
        cid = str(body.get("id") or "").strip().lower()
        if not cid:
            self.send_error_json("Karakter id belirtilmelidir", 400)
            return
        chars = srv.load_characters()
        new_chars = [c for c in chars if c.get("id") != cid]
        if not srv.save_characters(new_chars):
            self.send_error_json("Karakter silinemedi. Dosya başka bir programda açık olabilir.", 500)
            return
        self.send_json({"success": True, "characters": new_chars})

    def handle_post_presets(self):
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0 or length > 500000:
            self.send_error_json("Geçersiz istek boyutu", 400)
            return
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception as e:
            self.send_error_json(f"JSON çözümlenemedi: {e}", 400)
            return

        name = str(body.get("name") or "").strip()
        if not name:
            self.send_error_json("Şablon adı boş olamaz", 400)
            return
        if len(name) > 100:
            self.send_error_json("Şablon adı en fazla 100 karakter olabilir", 400)
            return

        prompt = str(body.get("prompt") or "").strip()
        if not prompt:
            self.send_error_json("İstem boş olamaz", 400)
            return
        if len(prompt) > 20000:
            self.send_error_json("İstem en fazla 20000 karakter olabilir", 400)
            return

        pid = str(body.get("id") or "").strip().lower()
        if not pid:
            pid = "preset-" + uuid.uuid4().hex[:8]

        frames = int(body.get("frames") or 209)
        width = int(body.get("width") or 640)
        height = int(body.get("height") or 384)
        voice = str(body.get("voice") or "").strip()
        action = str(body.get("action") or "").strip()
        ambience = str(body.get("ambience") or "").strip()

        presets = srv.load_presets()
        updated = False
        for p in presets:
            if p.get("id") == pid:
                p.update({
                    "name": name,
                    "prompt": prompt,
                    "frames": frames,
                    "width": width,
                    "height": height,
                    "voice": voice,
                    "action": action,
                    "ambience": ambience,
                })
                updated = True
                break
        if not updated:
            presets.append({
                "id": pid,
                "name": name,
                "prompt": prompt,
                "frames": frames,
                "width": width,
                "height": height,
                "voice": voice,
                "action": action,
                "ambience": ambience,
            })
        if not srv.save_presets(presets):
            self.send_error_json("Şablon kaydedilemedi. Diskte yer kalmamış ya da dosya başka bir programda açık olabilir.", 500)
            return
        self.send_json({"success": True, "presets": presets, "preset_id": pid})

    def handle_post_presets_delete(self):
        length = int(self.headers.get("Content-Length", 0))
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
        except Exception as e:
            self.send_error_json(f"JSON çözümlenemedi: {e}", 400)
            return
        pid = str(body.get("id") or "").strip().lower()
        if not pid:
            self.send_error_json("Şablon id belirtilmelidir", 400)
            return
        presets = srv.load_presets()
        new_presets = [p for p in presets if p.get("id") != pid]
        if not srv.save_presets(new_presets):
            self.send_error_json("Şablon silinemedi. Dosya başka bir programda açık olabilir.", 500)
            return
        self.send_json({"success": True, "presets": new_presets})
