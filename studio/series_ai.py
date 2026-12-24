#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
studio/series_ai.py: Mini Dizi Oto-Showrunner, Bölüm Senaristi ve TR->EN Çeviri Motoru.
Qwen 2.5 7B için tek hikâyeden Dizi+Cast+Bölüm taslağı üretir ve tüm GPU istemlerini
gönderim öncesi otomatik olarak İngilizceye çevirir.
"""

from __future__ import annotations

import re
from typing import Any


ALLOWED_SERIES_STYLES = {"auto", "zero_fx", "cinema_35mm", "cyberpunk", "animation_3d", "documentary"}
ALLOWED_EPISODE_LINK_MODES = {"storyboard", "zincir", "kesme", "karma"}
ALLOWED_CAMERA_MOVES = {"auto", "dolly_in", "tracking", "pan", "static", "handheld", "orbit"}
CAST_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,48}$")

SERIES_STYLE_DIRECTIVES = {
    "auto": "",
    "zero_fx": (
        "Visual look MUST be raw, natural, candid real-world camera footage with true skin pores, "
        "natural lighting, and grounded physics — no CGI gloss, no neon sci-fi haze."
    ),
    "cinema_35mm": (
        "Visual look MUST emulate 35mm Kodak Vision3 celluloid film with Arri Alexa Mini LF optics, "
        "natural depth of field, organic grain, and rich shadow contrast."
    ),
    "cyberpunk": (
        "Visual look MUST use moody nocturnal neon reflections, wet asphalt highlights, crisp rim lighting, "
        "and atmospheric urban depth."
    ),
    "animation_3d": (
        "Visual look MUST maintain polished 3D animated feature styling with consistent stylized silhouettes, "
        "expressive lighting, and crisp material textures."
    ),
    "documentary": (
        "Visual look MUST use candid documentary observational framing with authentic ambient lighting and realistic textures."
    ),
}

_TURKISH_WORD_RE = re.compile(r"\w*[çğıöşüÇĞİÖŞÜ]\w*")
_TURKISH_WORDS_RE = re.compile(
    r"\b(?:bir|ve|ile|icin|gibi|ama|fakat|ancak|sonra|kadar|olan|olarak|"
    r"yapar|gider|bakar|durur|yurur|acar|kapatir|sokakta|odada|gece|gecede|yagmur|yagmurlu|"
    r"adam|kadin|kiz|cocuk|masada|kapi|gunes|deniz|kirmizi|siyah|mavi|beyaz|"
    r"karanlik|isik|sesi|konusur|gulumser|kosar|oturur|dedektif|hikaye|bolum|sahne|"
    r"altinda|icinde|uzerinde|eski|yasli)\b",
    re.IGNORECASE,
)
_ENGLISH_MARKERS_RE = re.compile(
    r"\b(?:the|a|an|with|and|of|in|on|at|to|from|by|for|into|under|over|is|are|as|his|her|he|she|it|"
    r"walks|turns|looks|says|opens|stands|standing|walking|holding|wearing|looking|camera|shot|lighting|light|frame|audio)\b",
    re.IGNORECASE,
)
# Tırnak içindeki konuşma: 'Kemal'in defteri nerede?' gibi içinde kesme işareti olabilir; captain's coat konuşma değildir.
_REPLIK_RE = re.compile(r"\"[^\"\n]+\"|“[^”\n]+”|‘[^’\n]+’|(?<!\w)'(?:[^'\n]|(?<=\w)'(?=\w))+'(?!\w)")


def tirnakli_konusmalar(text: str) -> list[str]:
    """İstemdeki tırnaklı konuşmalar, tırnakları olmadan."""
    return [r[1:-1].strip() for r in _REPLIK_RE.findall(str(text or ""))]


def has_turkish_text(text: str, istendi: bool = False) -> bool:
    """Metin çevrilecek kadar Türkçe mi? İngilizce istemdeki Türkçe konuşma (tırnak içinde) ile kişi ve yer adları sayılmaz:
    çeviri metni dil modeline baştan yazdırır, değişmeyen sahne de yeniden çekilir. istendi: çeviriyi kullanıcı istedi,
    tırnak dışında tek Türkçe sözcük yeter."""
    s = _REPLIK_RE.sub(" ", str(text or ""))
    turkce = len({m.start() for r in (_TURKISH_WORD_RE, _TURKISH_WORDS_RE) for m in r.finditer(s)})
    return turkce > 0 and (istendi or 2 * turkce > len(_ENGLISH_MARKERS_RE.findall(s)))


def build_single_translation_prompt(
    kind: str,
    text: str,
    visual_style: str = "cinema_35mm",
    character_context: str = "",
    include_audio: bool = True,
) -> tuple[str, str]:
    """Tekil Cast, Storyboard PNG veya MiniMax H3 video istemini İngilizceye çevirmek için prompt üretir."""
    style_hint = SERIES_STYLE_DIRECTIVES.get(visual_style, "")
    char_line = f"\nCONSISTENT CAST REFERENCE (visual traits in English): {character_context.strip()}" if character_context.strip() else ""

    if kind == "cast_identity":
        sys_p = (
            "Translate and refine this Turkish character/location/prop description into a concise pure English visual profile "
            "for AI image & video generation (age, face, hair, clothing, key colors, materials, atmosphere). "
            f"{style_hint}\nOutput ONLY one clean ASCII English paragraph (no intro, no Turkish words, no diacritics, no markdown)."
        )
    elif kind == "hero_image":
        sys_p = (
            "Transform this Turkish scene framing idea into one single cohesive English photographic paragraph for Z-Image-Turbo "
            "(subject, pose, wardrobe, expression, environment, warm/cool lighting, lens). Do NOT add bullet headings (like Subject:/Pose:) or time slices."
            f"{char_line}\n{style_hint}\nOutput ONLY one plain ASCII English paragraph — translate or replace Turkish place/person names visually with zero Turkish letters (no ç/ğ/ı/ö/ş/ü)."
        )
    else:
        audio_rule = (
            "End with 'audio: foreground ..., mid ..., background ...; no music'."
            if include_audio
            else "Do NOT include any 'audio:' section."
        )
        dil_kurali = (
            "Output ONLY English, except the quoted spoken lines: copy each quoted line word for word in Turkish, inside single quotes."
            if tirnakli_konusmalar(text)
            else "Output ONLY ASCII English — zero Turkish words, zero Turkish letters (ç/ğ/ı/ö/ş/ü), zero quotes."
        )
        sys_p = (
            "You are a VideoTurko MiniMax H3 (24 FPS) prompt translator. Convert the Turkish scene prompt into a single natural English paragraph "
            "starting with 'One continuous shot with no cuts, no edits and no transitions, [camera move]:' followed by 4 equal time slices "
            "([0 to 2.0 s], [2.0 to 4.0 s], [4.0 to 6.0 s], [6.0 to 8.0 s]). "
            f"{audio_rule}{char_line}\n{style_hint}\n{dil_kurali}"
        )
    return sys_p.strip(), str(text or "").strip()


def build_series_blueprint_prompts(
    story_tr: str,
    episode_count: int = 0,
    visual_style: str = "auto",
) -> tuple[str, str]:
    """Kısa Türkçe fikirden tüm Mini Dizi İncili + Cast + Mekânlar + Türkçe Bölümler planını çıkarır."""
    safe_ep = int(episode_count or 0)
    ep_rule = (
        "Choose the ideal number of episodes (between 2 and 6) that best tells this story arc cleanly."
        if safe_ep <= 0
        else f"Create an EXACT sequence of {safe_ep} episodes (from EP 1 to EP {safe_ep})."
    )
    style_hint = (
        f"Prefer visual style '{visual_style}'."
        if visual_style in ALLOWED_SERIES_STYLES and visual_style != "auto"
        else "Choose the single best fitting visual style from: cinema_35mm, zero_fx, cyberpunk, animation_3d, documentary."
    )

    system_prompt = (
        "You are an elite Turkish Showrunner & AI Series Architect.\n"
        "From the user's Turkish story concept, design a complete Mini-Series blueprint draft.\n"
        "LANGUAGE RULES (CRITICAL — FOLLOW STRICTLY):\n"
        "- TITLE, LOGLINE, every NAME_TR, every DESC_TR, every EPISODE TITLE_TR and PREMISE_TR MUST be in natural, vivid TURKISH.\n"
        "- ONLY STYLE (enum key), KIND (character|location|prop) and IDENTITY_EN (visual reference prompt for AI) MUST be in ENGLISH.\n"
        f"EPISODE RULE: {ep_rule}\n"
        f"STYLE RULE: {style_hint}\n"
        "OUTPUT FORMAT (follow exact markers and pipe '|' separators, no markdown code blocks):\n"
        "TITLE: <short Turkish series title>\n"
        "LOGLINE: <1-2 sentences Turkish series overview>\n"
        "STYLE: <cinema_35mm|zero_fx|cyberpunk|animation_3d|documentary>\n"
        "---CAST---\n"
        "character | <Türkçe Karakter Adı> | <Türkçe 1 cümle rol/özellik> | <Pure English fixed visual description: age, face, hair, clothes, vibe>\n"
        "location | <Türkçe Mekân Adı> | <Türkçe 1 cümle atmosfer> | <Pure English fixed environment, architecture, lighting, palette>\n"
        "---EPISODES---\n"
        "EP 1 | <Türkçe Bölüm 1 Başlığı> | <Türkçe 2-3 cümle bölüm olay özeti ve final kancası>\n"
        "EP 2 | <Türkçe Bölüm 2 Başlığı> | <Türkçe 2-3 cümle bölüm olay özeti ve final kancası>\n"
    )
    return system_prompt, f"Kullanıcı Dizi Fikri (Türkçe):\n{story_tr.strip()}"


def parse_qwen_series_blueprint(
    raw_text: str,
    requested_episodes: int = 0,
    default_style: str = "cinema_35mm",
) -> dict[str, Any]:
    """Qwen 2.5 7B Oto-Showrunner çıktısını Dizi + Cast + Türkçe Bölümler taslağına çevirir."""
    text = str(raw_text or "").strip()
    title = "Yeni Mini Dizi"
    logline = ""
    style = default_style if (default_style in ALLOWED_SERIES_STYLES and default_style != "auto") else "cinema_35mm"

    m_title = re.search(r"(?im)^TITLE\s*:\s*(.+)$", text)
    if m_title:
        title = m_title.group(1).strip()[:120]
    m_log = re.search(r"(?im)^LOGLINE\s*:\s*(.+)$", text)
    if m_log:
        logline = m_log.group(1).strip()[:1000]
    m_style = re.search(r"(?im)^STYLE\s*:\s*([a-z0-9_]+)", text)
    if m_style and m_style.group(1).strip().lower() in ALLOWED_SERIES_STYLES:
        cand_s = m_style.group(1).strip().lower()
        if cand_s != "auto":
            style = cand_s

    cast_items: list[dict[str, Any]] = []
    ep_items: list[dict[str, Any]] = []
    section = ""
    for line in text.splitlines():
        st = line.strip()
        if not st:
            continue
        up = st.upper()
        if "---CAST---" in up:
            section = "cast"
            continue
        if "---EPISODES---" in up or "---BOLUMLER---" in up:
            section = "episodes"
            continue

        if section == "cast" and "|" in st:
            parts = [p.strip() for p in st.split("|")]
            if len(parts) >= 4:
                raw_kind = parts[0].lower()
                kind = raw_kind if raw_kind in ("character", "location", "prop") else (
                    "location" if "loc" in raw_kind or "mekan" in raw_kind else ("prop" if "prop" in raw_kind or "nesne" in raw_kind else "character")
                )
                cast_items.append({
                    "kind": kind,
                    "name": parts[1][:80],
                    "description_tr": parts[2][:400],
                    "identity_en": " | ".join(parts[3:])[:800],
                })
        elif (section == "episodes" or re.match(r"(?i)^EP\s*\d+\s*\|", st)) and "|" in st:
            parts = [p.strip() for p in st.split("|")]
            if len(parts) >= 3:
                ep_items.append({
                    "title": parts[1][:120] or f"Bölüm {len(ep_items) + 1}",
                    "premise_tr": " | ".join(parts[2:])[:6000],
                })

    if int(requested_episodes or 0) > 0:
        target_n = int(requested_episodes)
        ep_items = ep_items[:target_n]
        while len(ep_items) < target_n and ep_items:
            nxt = len(ep_items) + 1
            ep_items.append({"title": f"Bölüm {nxt}", "premise_tr": "Hikâyenin devamı (düzenlemek için buraya yazın)."})

    if not ep_items:
        ep_items = [{"title": "Bölüm 1", "premise_tr": logline or "Hikâyenin açılış bölümü."}]

    return {
        "title": title,
        "logline": logline,
        "visual_style": style,
        "cast": cast_items,
        "episodes": ep_items,
    }


def build_episode_continuity_context(series_data: dict[str, Any], episode_no: int) -> dict[str, str]:
    """Bölüm senaryosu için Cast & Mekân kasası ile önceki bölüm hafızasını birleştirir."""
    cast_lines = []
    for item in series_data.get("cast", []):
        kind_lbl = {"character": "CHARACTER", "location": "LOCATION", "prop": "PROP"}.get(
            item.get("kind", "character"), "ELEMENT"
        )
        cast_lines.append(f"- [{item.get('id')}] ({kind_lbl}: {item.get('name')}): {item.get('identity_en')}")

    episodes = series_data.get("episodes", [])
    ep = next((e for e in episodes if int(e.get("episode_no", 0)) == int(episode_no)), None)
    prev_ep = next((e for e in episodes if int(e.get("episode_no", 0)) == int(episode_no) - 1), None)

    prev_summary = ""
    if ep and ep.get("continuity_in"):
        prev_summary = str(ep["continuity_in"]).strip()
    elif prev_ep:
        prev_summary = str(prev_ep.get("continuity_out") or prev_ep.get("premise_tr") or "").strip()

    carryover_frame = ""
    if ep and ep.get("carryover_frame"):
        carryover_frame = str(ep["carryover_frame"]).strip()
    elif prev_ep and prev_ep.get("final_frame"):
        carryover_frame = str(prev_ep["final_frame"]).strip()

    return {
        "cast_block": "\n".join(cast_lines),
        "prev_summary": prev_summary,
        "carryover_frame": carryover_frame,
    }


def build_episode_script_prompts(
    series_data: dict[str, Any],
    episode_no: int,
    premise_tr: str,
    scene_count: int = 4,
    connection_mode: str = "storyboard",
    include_audio: bool = True,
) -> tuple[str, str]:
    """Qwen 2.5 7B için çok sahneli Bölüm + Storyboard Hero Kare istemi oluşturur."""
    safe_count = max(2, min(int(scene_count), 8))
    style = series_data.get("visual_style", "cinema_35mm")
    style_line = SERIES_STYLE_DIRECTIVES.get(style, "")
    ctx = build_episode_continuity_context(series_data, episode_no)
    mode = connection_mode if connection_mode in ALLOWED_EPISODE_LINK_MODES else "storyboard"

    audio_rule = (
        "End each video PROMPT with 'audio: foreground ..., mid ..., background ...; no music'."
        if include_audio
        else "Do NOT include any 'audio:' clause inside PROMPT."
    )
    mode_rule = {
        "storyboard": "Use LINK: kesme and FRAMES: 192 for every scene because each scene begins from its generated Storyboard Hero PNG (-InitImg, 8.0 s, 4 slices of 2.0 s each).",
        "zincir": "Scene 1 uses LINK: metin (209 frames). Scenes 2..N MUST use LINK: zincir (192 frames, seamless continuation from previous frame).",
        "kesme": "Scene 1 uses LINK: metin (209 frames). Scenes 2..N use LINK: kesme (209 frames, independent shots).",
        "karma": "Scene 1 uses LINK: metin. Mix LINK: zincir (192 frames) and LINK: kesme (192 frames) smoothly.",
    }[mode]

    cast_section = (
        f"LOCKED SERIES CAST & LOCATIONS (keep these traits identical everywhere):\n{ctx['cast_block']}\n"
        if ctx["cast_block"]
        else "Keep main character appearance, outfit, and world palette strictly consistent across all scenes.\n"
    )
    prev_section = (
        f"PREVIOUS EPISODE CONTINUITY:\n{ctx['prev_summary']}\n"
        if ctx["prev_summary"]
        else "This is the opening episode of the series.\n"
    )

    system_prompt = (
        "You are an elite Showrunner & AI Film Director for VideoTurko Mini-Series (MiniMax H3 24 FPS + Z-Image-Turbo Storyboard).\n"
        f"Series: '{series_data.get('title', 'Mini Dizi')}' | Logline: {series_data.get('logline', '')}\n"
        f"{cast_section}{prev_section}"
        f"Break Episode {episode_no} into an exact {safe_count}-scene sequence.\n"
        "RULES:\n"
        f"1. {mode_rule}\n"
        "2. EPISODE_TITLE, CONTINUITY_OUT, NAME, SUMMARY_TR MUST be in natural TURKISH.\n"
        "3. HERO_PROMPT and PROMPT MUST be 100% pure natural ENGLISH (zero Turkish words inside HERO_PROMPT or PROMPT):\n"
        "   - HERO_PROMPT: Crisp static photographic frame description (pose, wardrobe, environment, lighting, lens — zero time slices or audio).\n"
        "   - PROMPT: Single paragraph MiniMax H3 video prompt starting with 'One continuous shot with no cuts, no edits and no transitions, [camera]:' with 4 equal time slices and fixed character identity.\n"
        f"4. {audio_rule}\n"
        + (f"5. {style_line}\n" if style_line else "")
        + "OUTPUT FORMAT (exact plain labels, no markdown fences):\n"
        "EPISODE_TITLE: <short Turkish episode title>\n"
        "CONTINUITY_OUT: <1-2 sentence Turkish cliffhanger / end state summary for the next episode>\n"
        "---SCENE 1---\n"
        "NAME: <short Turkish scene title>\n"
        "LINK: kesme\n"
        "CAMERA: dolly_in\n"
        "CAST_REFS: <comma-separated matching IDs from CAST list, or none>\n"
        "HERO_PROMPT: <static English storyboard image prompt>\n"
        "SUMMARY_TR: <1 sentence Turkish story beat>\n"
        "PROMPT: <full English MiniMax H3 motion prompt>\n"
        "---SCENE 2---\n"
        "..."
    )
    return system_prompt, f"Episode {episode_no} Turkish Story Premise:\n{premise_tr.strip()}"


def parse_qwen_episode_script(
    raw_text: str,
    scene_count: int = 4,
    connection_mode: str = "storyboard",
) -> dict[str, Any]:
    """Qwen 2.5 7B bölüm çıktısını Storyboard + Video sahne dizisine dönüştürür."""
    text = str(raw_text or "").strip()
    ep_title = "AI Bölüm"
    continuity_out = ""
    raw_scenes: list[dict[str, Any]] = []

    title_m = re.search(r"(?im)^(?:EPISODE_TITLE|TITLE)\s*:\s*(.+)$", text)
    if title_m:
        ep_title = title_m.group(1).strip()
    cont_m = re.search(r"(?im)^CONTINUITY_OUT\s*:\s*(.+)$", text)
    if cont_m:
        continuity_out = cont_m.group(1).strip()

    blocks = re.split(r"(?im)^---\s*SCENE\s+\d+\s*---\s*$", text)
    for blk in blocks[1:] if len(blocks) > 1 else [text]:
        name_m = re.search(r"(?im)^NAME\s*:\s*(.+)$", blk)
        link_m = re.search(r"(?im)^LINK\s*:\s*(.+)$", blk)
        cam_m = re.search(r"(?im)^CAMERA\s*:\s*(.+)$", blk)
        cast_m = re.search(r"(?im)^CAST_REFS\s*:\s*(.+)$", blk)
        sum_m = re.search(r"(?im)^SUMMARY_TR\s*:\s*(.+)$", blk)
        hero_m = re.search(r"(?im)^HERO_PROMPT\s*:\s*(.+?)(?=^(?:SUMMARY_TR|PROMPT)\s*:|\Z)", blk, flags=re.DOTALL)
        prompt_m = re.search(r"(?im)^PROMPT\s*:\s*(.+)$", blk, flags=re.DOTALL)

        prompt_val = prompt_m.group(1).strip() if prompt_m else ""
        prompt_val = re.split(r"(?im)^---\s*SCENE\s+\d+", prompt_val)[0].strip()
        if not prompt_val:
            continue

        hero_val = re.sub(r"\s+", " ", hero_m.group(1)).strip() if hero_m else prompt_val.split("audio:")[0].strip()[:400]
        cam_raw = cam_m.group(1).strip().lower() if cam_m else "auto"
        cast_ids = []
        if cast_m:
            for tok in re.split(r"[,\s]+", cast_m.group(1).strip()):
                t = tok.strip().lower()
                if t and t != "none" and CAST_ID_RE.match(t):
                    cast_ids.append(t)

        raw_scenes.append({
            "name": name_m.group(1).strip() if name_m else "",
            "baglanti": link_m.group(1).strip().lower() if link_m else "",
            "camera_move": cam_raw if cam_raw in ALLOWED_CAMERA_MOVES else "auto",
            "cast_ids": cast_ids,
            "hero_prompt": hero_val,
            "summary_tr": sum_m.group(1).strip() if sum_m else "",
            "prompt": prompt_val,
        })

    normalized = []
    mode = connection_mode if connection_mode in ALLOWED_EPISODE_LINK_MODES else "storyboard"
    for idx, sc in enumerate(raw_scenes[:max(2, min(int(scene_count), 8))]):
        is_first = idx == 0
        if mode == "storyboard":
            baglanti, frames = "kesme", 192
        elif mode == "zincir":
            baglanti, frames = ("metin", 209) if is_first else ("zincir", 192)
        elif mode == "kesme":
            baglanti, frames = ("metin" if is_first else "kesme"), 209
        else:
            raw_l = sc.get("baglanti", "")
            baglanti = "metin" if is_first else (raw_l if raw_l in ("zincir", "kesme", "erime") else "kesme")
            frames = 192 if baglanti == "zincir" else 209

        prompt_txt = sc["prompt"]
        if baglanti == "zincir" and "first frame" not in prompt_txt.lower():
            prompt_txt = f"Same subject design, colors, and environment as the first frame throughout; {prompt_txt}"
        scene_name = sc.get("name") or f"Sahne {idx + 1}"
        summary_tr = sc.get("summary_tr") or scene_name
        normalized.append({
            "scene_no": idx + 1,
            "name": scene_name,
            "baglanti": baglanti,
            "frames": frames,
            "camera_move": sc["camera_move"],
            "cast_ids": sc["cast_ids"],
            "hero_prompt": sc["hero_prompt"],
            "hero_image": "",
            "hero_url": "",
            "prompt": prompt_txt,
            "anlatim_tr": {"ozet": summary_tr, "dilimler": [], "sesler": "Doğal sinematik ses katmanı"},
        })

    if not continuity_out and normalized:
        continuity_out = str(normalized[-1]["anlatim_tr"]["ozet"])

    return {"title": ep_title, "continuity_out": continuity_out, "scenes": normalized}
