#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_series_manager.py: Faz 1 doğrulama testleri (studio/series_manager.py)
"""

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import studio.series_manager as sm


class TestSeriesManager(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="vt_test_series_"))
        self.series_root = self.tmp / "runs" / "series"
        self.film_jobs = self.tmp / "runs" / "film_jobs"
        self.girdi_dir = self.tmp / "girdi"
        self.series_root.mkdir(parents=True, exist_ok=True)
        self.film_jobs.mkdir(parents=True, exist_ok=True)
        self.girdi_dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_01_module_line_budget_and_create_crud(self):
        line_count = len(Path("studio/series_manager.py").read_text(encoding="utf-8").splitlines())
        self.assertLessEqual(line_count, 700, f"series_manager.py satır sınırı aşıldı: {line_count}")

        created = sm.create_series(
            self.series_root,
            title="Yağmurun İzinde",
            logline="İstanbul arka sokaklarında kayıp mektubun peşindeki dedektif.",
            visual_style="cinema_35mm",
            aspect="landscape",
            model_variant="censored",
            storyboard_engine="z_image_turbo",
            include_title_card=True,
        )
        sid = created["series_id"]
        self.assertRegex(sid, sm.SERIES_ID_RE)
        self.assertEqual(created["width"], 640)
        self.assertEqual(created["height"], 384)
        self.assertEqual(len(created["episodes"]), 1)

        loaded = sm.get_series(self.series_root, sid)
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded["title"], "Yağmurun İzinde")

        updated = sm.update_series_meta(self.series_root, sid, {"aspect": "portrait", "storyboard_engine": "z_image_turbo"})
        self.assertEqual(updated["width"], 384)
        self.assertEqual(updated["height"], 640)
        self.assertEqual(updated["storyboard_engine"], "z_image_turbo")

        items = sm.list_series(self.series_root)
        self.assertEqual(len(items), 1)
        self.assertTrue(sm.delete_series(self.series_root, sid))
        self.assertIsNone(sm.get_series(self.series_root, sid))

    def test_02_path_traversal_and_id_guards(self):
        self.assertIsNone(sm.get_series(self.series_root, "../secret"))
        self.assertIsNone(sm.get_series(self.series_root, "series_invalid"))
        self.assertFalse(sm.delete_series(self.series_root, "../etc"))
        self.assertFalse(sm.is_safe_subpath(self.tmp / "outside.png", [self.series_root, self.girdi_dir]))

        created = sm.create_series(self.series_root, title="Güvenlik Testi")
        sid = created["series_id"]
        outside = self.tmp / "secret.png"
        outside.write_bytes(b"PNG")
        with self.assertRaises(ValueError):
            sm.upsert_cast_asset(
                self.series_root,
                sid,
                kind="character",
                name="Hero",
                identity_en="Detective in coat",
                ref_image=str(outside),
                allowed_roots=[self.series_root, self.girdi_dir],
                base_root=self.tmp,
            )

    def test_03_cast_vault_and_episode_continuity(self):
        created = sm.create_series(self.series_root, title="Sisli Liman")
        sid = created["series_id"]

        hero_png = self.girdi_dir / "kerem.png"
        hero_png.write_bytes(b"\x89PNG\r\n\x1a\n")
        after_cast = sm.upsert_cast_asset(
            self.series_root,
            sid,
            kind="character",
            name="Dedektif Kerem",
            identity_en="38-year-old Turkish detective in charcoal trench coat",
            ref_image="girdi/kerem.png",
            allowed_roots=[self.series_root, self.girdi_dir],
            base_root=self.tmp,
        )
        self.assertEqual(len(after_cast["cast"]), 1)
        self.assertEqual(after_cast["cast"][0]["ref_image"], "girdi/kerem.png")
        self.assertEqual(after_cast["cast"][0]["ref_url"], "/media/girdi/kerem.png")

        # İkinci güncellemede ref_image boş bırakılırsa mevcut görsel korunmalı
        cid = after_cast["cast"][0]["id"]
        after_edit = sm.upsert_cast_asset(
            self.series_root,
            sid,
            kind="character",
            name="Dedektif Kerem",
            identity_en="38-year-old detective in dark wet trench coat",
            asset_id=cid,
        )
        self.assertEqual(after_edit["cast"][0]["ref_image"], "girdi/kerem.png")

        # Bölüm 1 film çıktısı & son kare simülasyonu -> Bölüm 2 devri
        film_dir = self.film_jobs / "film_20261125_111600_abcdef"
        s2_dir = film_dir / "sahne_2"
        s2_dir.mkdir(parents=True, exist_ok=True)
        mp4 = film_dir / "film_20261125_111600_abcdef_birlesik.mp4"
        mp4.write_bytes(b"MP4DATA")
        devir = s2_dir / "devir_kare_2.png"
        devir.write_bytes(b"PNGDATA")
        (film_dir / "film_durum.json").write_text(
            json.dumps({
                "durum": "tamamlandi",
                "birlesik_film": f"runs/film_jobs/{film_dir.name}/{mp4.name}",
            }),
            encoding="utf-8",
        )

        sm.save_episode_draft(
            self.series_root,
            sid,
            1,
            title="İlk İz",
            premise_tr="Kerem limana girer",
            continuity_out="Kerem depoda gizli sandığı açtı.",
        )
        data = sm.get_series(self.series_root, sid)
        data["episodes"][0]["film_id"] = film_dir.name
        sm.save_series(self.series_root, data)

        # Bölüm 2'yi aç ve tamamlama senkronunu çalıştır
        sm.ensure_episode(self.series_root, sid, 2)
        synced = sm.sync_episode_film_completion(self.series_root, sid, 1, self.film_jobs, self.tmp)
        ep1, ep2 = synced["episodes"][0], synced["episodes"][1]
        self.assertEqual(ep1["status"], "completed")
        self.assertTrue(ep1["final_video_url"].startswith("/media/runs/film_jobs/"))
        self.assertIn("devir_kare_2.png", ep2["carryover_frame"])
        self.assertEqual(ep2["continuity_in"], "Kerem depoda gizli sandığı açtı.")

        sys_p, usr_p = sm.build_episode_script_prompts(synced, 2, "Sandığın içinden eski anahtar çıkar.", scene_count=3)
        self.assertIn("Dedektif Kerem", sys_p)
        self.assertIn("Kerem depoda gizli sandığı açtı.", sys_p)
        self.assertIn("HERO_PROMPT:", sys_p)

    def test_04_parse_qwen_episode_script_modes(self):
        raw = """EPISODE_TITLE: Gizli Geçit
CONTINUITY_OUT: Kerem yer altı merdivenlerinden aşağı indi.
---SCENE 1---
NAME: Depo Kapısı
LINK: kesme
CAMERA: dolly_in
CAST_REFS: char_dedektif_kerem
HERO_PROMPT: Static 35mm cinematic medium shot of detective Kerem standing before a rusted warehouse door at night, moody amber sidelight.
SUMMARY_TR: Kerem paslı depo kapısının önünde durur.
PROMPT: One continuous shot with no cuts, no edits and no transitions, slow dolly-in: detective Kerem inspects the padlock. [0 to 2.0 s] Hand reaches lock. [2.0 to 4.0 s] Opens door slowly. [4.0 to 6.0 s] Steps inside dark room. [6.0 to 8.0 s] Beam sweeps stone floor; audio: metallic creak, footsteps; no music.
---SCENE 2---
NAME: Yer Altı Merdiveni
LINK: zincir
CAMERA: tracking
CAST_REFS: char_dedektif_kerem
HERO_PROMPT: Static shot at top of damp concrete stairs descending into shadow.
SUMMARY_TR: Kerem karanlık merdivenlerden aşağı iner.
PROMPT: One continuous shot with no cuts, no edits and no transitions, tracking shot: detective steps down damp concrete stairs; audio: dripping water, echoing footsteps; no music.
"""
        sb_parsed = sm.parse_qwen_episode_script(raw, scene_count=2, connection_mode="storyboard")
        self.assertEqual(sb_parsed["title"], "Gizli Geçit")
        self.assertEqual(len(sb_parsed["scenes"]), 2)
        self.assertEqual([s["frames"] for s in sb_parsed["scenes"]], [192, 192])
        self.assertEqual([s["baglanti"] for s in sb_parsed["scenes"]], ["kesme", "kesme"])
        self.assertEqual(sb_parsed["scenes"][0]["camera_move"], "dolly_in")
        self.assertIn("char_dedektif_kerem", sb_parsed["scenes"][0]["cast_ids"])

        z_parsed = sm.parse_qwen_episode_script(raw, scene_count=2, connection_mode="zincir")
        self.assertEqual([s["frames"] for s in z_parsed["scenes"]], [209, 192])
        self.assertEqual([s["baglanti"] for s in z_parsed["scenes"]], ["metin", "zincir"])
        self.assertIn("first frame", z_parsed["scenes"][1]["prompt"].lower())

    def test_05_real_ffmpeg_title_card_and_storyboard_stitch(self):
        import subprocess
        import sys
        ff = shutil.which("ffmpeg")
        if not ff:
            self.skipTest("ffmpeg ikilisi kurulu değil")
        sys.path.insert(0, str(Path("scripts").resolve()))
        import otomatik_film

        c1 = self.tmp / "c1.avi"
        c2 = self.tmp / "c2.avi"
        for idx, dst in enumerate((c1, c2), start=1):
            r = subprocess.run(
                [
                    ff, "-hide_banner", "-v", "error", "-y",
                    "-f", "lavfi", "-t", "0.5", "-i", f"color=c={'blue' if idx == 1 else 'red'}:s=640x384:r=24",
                    "-f", "lavfi", "-t", "0.5", "-i", "anullsrc=r=48000:cl=stereo",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", str(dst),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(r.returncode, 0, r.stderr)

        out_mp4 = self.tmp / "ep1_final.mp4"
        ok = otomatik_film.klipleri_birlestir(
            [c1, c2],
            out_mp4,
            baglanti_turleri=["kesme", "kesme"],
            fps=24,
            trim_mask=[False, False],
            baslik_karti={"ust_baslik": "SİSLİ LİMAN • BÖLÜM 1", "alt_baslik": "Kayıp Mektup"},
            genislik=640,
            yukseklik=384,
        )
        self.assertTrue(ok)
        self.assertTrue(out_mp4.is_file() and out_mp4.stat().st_size > 1000)

        ffp = shutil.which("ffprobe")
        if ffp:
            pr = subprocess.run(
                [ffp, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(out_mp4)],
                capture_output=True,
                text=True,
            )
            dur = float(pr.stdout.strip())
            # 1.5s baslik karti + 0.5s + 0.5s = ~2.5s (trim_mask False oldugu icin kesinti olmamali)
            self.assertGreater(dur, 2.2)

    def test_06_blueprint_unlimited_episodes_and_delete(self):
        self.assertTrue(sm.series_ai.has_turkish_text("Yağmurlu bir akşam sokakta yürüyor."))
        self.assertTrue(sm.series_ai.has_turkish_text("dedektif ile eski dostu limanda buluşur"))
        self.assertFalse(sm.series_ai.has_turkish_text("Detective Kerem walks down the wet harbor dock."))
        self.assertFalse(sm.series_ai.has_turkish_text("Once upon a time a lonely lighthouse on wet stone pier."))
        self.assertFalse(sm.series_ai.has_turkish_text("Old wooden pier in Fener Adası, rain-soaked planks with golden lantern light."))

        raw_bp = """TITLE: Sisli İskele
LOGLINE: Emekli komiser Kemal kayıp kardeşini bulmak için karanlık bir liman kasabasına döner.
STYLE: cinema_35mm
---CAST---
character | Komiser Kemal | Yorgun bakışlı, eski trençkotlu deneyimli dedektif | Weathered 48-year-old Turkish man with grey stubble, worn wool trench coat, moody noir rim lighting
location | Eski Fener İskelesi | Sisler içindeki paslı demir iskele | Foggy rusted iron harbor pier at dusk, wet cobblestones, amber dock lanterns
---EPISODES---
EP 1 | İlk İpucu | Kemal yıllar sonra limana iner ve kardeşinin paslı saatini balıkçı kulübesinde bulur.
EP 2 | Karanlık Ambar | İskeledeki gece bekçisiyle yüzleşen Kemal, ambar defterindeki gizli sevkiyatı çözer.
EP 3 | Büyük Hesaplaşma | Fırtınalı gecede fener kulesinin tepesinde kaçakçı şefiyle son kez karşılaşır.
"""
        bp = sm.series_ai.parse_qwen_series_blueprint(raw_bp, requested_episodes=0, default_style="auto")
        self.assertEqual(bp["title"], "Sisli İskele")
        self.assertEqual(bp["visual_style"], "cinema_35mm")
        self.assertEqual(len(bp["cast"]), 2)
        self.assertEqual(bp["cast"][0]["description_tr"], "Yorgun bakışlı, eski trençkotlu deneyimli dedektif")
        self.assertEqual(len(bp["episodes"]), 3)
        self.assertIn("balıkçı kulübesinde", bp["episodes"][0]["premise_tr"])

        created = sm.create_series_from_blueprint(self.series_root, bp)
        sid = created["series_id"]
        self.assertEqual(len(created["cast"]), 2)
        self.assertEqual(created["cast"][0]["ref_image"], "")
        self.assertEqual([e["episode_no"] for e in created["episodes"]], [1, 2, 3])
        self.assertEqual(created["episodes"][1]["title"], "Karanlık Ambar")

        # Sınırsız bölüm testi (50+ bölüm kısıtı kalktı)
        with_60, ep60 = sm.ensure_episode(self.series_root, sid, 60)
        self.assertEqual(ep60["episode_no"], 60)
        self.assertEqual(with_60["episodes"][-1]["episode_no"], 60)

        # Bölüm 2 silinince kalanlar 1..N yeniden numaralanır (1, 3, 60 -> 1, 2, 3)
        after_del = sm.delete_episode(self.series_root, sid, 2)
        self.assertEqual(len(after_del["episodes"]), 3)
        self.assertEqual([e["episode_no"] for e in after_del["episodes"]], [1, 2, 3])
        self.assertEqual(after_del["episodes"][1]["title"], "Büyük Hesaplaşma")

        # Tek bölüm kalana kadar silip son bölümü silmeye çalışınca ValueError beklenir
        sm.delete_episode(self.series_root, sid, 3)
        sm.delete_episode(self.series_root, sid, 2)
        with self.assertRaises(ValueError):
            sm.delete_episode(self.series_root, sid, 1)

    def test_07_series_is_not_missing_while_it_is_being_saved(self):
        """Windows'ta görülen hata: kayıt sürerken gelen okuma reddediliyor, dizi "bulunamadı" sayılıyordu."""
        sid = sm.create_series(self.series_root, title="Gece")["series_id"]
        asil = Path.read_text

        def oku_yarisi(islev):
            kalan = [2]

            def oku(yol, *a, **k):
                if kalan[0]:
                    kalan[0] -= 1
                    raise PermissionError(13, "Permission denied")
                return asil(yol, *a, **k)

            with mock.patch.object(Path, "read_text", oku):
                return islev()

        self.assertEqual(oku_yarisi(lambda: sm.get_series(self.series_root, sid))["title"], "Gece")
        self.assertEqual([d["title"] for d in oku_yarisi(lambda: sm.list_series(self.series_root))], ["Gece"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
