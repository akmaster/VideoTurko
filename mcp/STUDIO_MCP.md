# VideoTurko Studio MCP sunucusu (tam özellik)

`mcp/videoturko_studio_mcp.py`, VideoTurko Studio'nun tüm özelliklerini MCP araçları olarak sunar: video ve fotoğraf üretimi, kuyruk, ilk/son kare, otomatik film, mini dizi, yapay zekâ istem/senaryo, ses (TTS/SFX), iyileştirme (upscale, RIFE), medya düzenleme, montaj, karakter/şablon kütüphanesi ve tanı/denetim betikleri.

Studio arka ucunu (`studio/server.py`, yalnız `127.0.0.1`) sarar. Studio açık değilse sunucu onu arka planda `--no-browser` ile kendisi başlatır (log: `runs/studio_mcp.log`). Kilit, kuyruk, doğrulama ve kalite kapıları Studio ile `uret.ps1`'de kalır; bu sunucu hiçbirini atlamaz. Eski `mcp/videoturko_mcp.py` (5 araç) olduğu gibi duruyor.

## Kurulum

```powershell
<ROOT>\.venv\Scripts\python.exe -m pip install mcp
```

`mcp` 1.x ve 2.x ile çalışır. Başka paket gerekmez (HTTP için yalnız standart kütüphane).

Claude Desktop (`%APPDATA%\Claude\claude_desktop_config.json`) ya da başka bir MCP istemcisi:

```json
{
  "mcpServers": {
    "videoturko-studio": {
      "command": "<ROOT>\\.venv\\Scripts\\python.exe",
      "args": ["<ROOT>\\mcp\\videoturko_studio_mcp.py"],
      "env": { "VT_MCP_INIT_DIR": "girdi" }
    }
  }
}
```

Claude Code: `claude mcp add videoturko-studio -- <ROOT>\.venv\Scripts\python.exe <ROOT>\mcp\videoturko_studio_mcp.py`

Google Antigravity (`~/.gemini/config/mcp_config.json`):

```json
{
  "mcpServers": {
    "videoturko-studio": {
      "command": "<ROOT>\\.venv\\Scripts\\python.exe",
      "args": ["<ROOT>\\mcp\\videoturko_studio_mcp.py"],
      "env": {
        "VT_ROOT": "<ROOT>",
        "VT_MCP_INIT_DIR": "girdi"
      },
      "disabled": false
    }
  }
}
```

Antigravity arayüzünde **... > MCP Servers** üzerinden sunucuyu yenileyip aktif araçları görebilirsiniz (`mcp/kur_studio_mcp.ps1` mevcut `~/.gemini/config` klasörünü de otomatik günceller).

## Ortam değişkenleri

| Değişken | Varsayılan | Anlamı |
|---|---|---|
| `VT_ROOT` | dosyanın üst klasörü | proje kökü |
| `VT_STUDIO_URL` | (tarama 7860-7880) | sabit Studio adresi |
| `VT_MCP_AUTOSTART` | `1` | Studio kapalıysa başlat (`0` = başlatma) |
| `VT_PYTHON` | `.venv` python'u | Studio'yu başlatacak python |
| `VT_MCP_INIT_DIR` | boş (açık kip) | `upload_image` / `upload_audio` için izinli klasörler; `girdi` önerilir |
| `VT_MCP_ALLOW_INIT` | `1` | `0` = dosya yüklemeyi kapat |

## Araçlar (69)

| Grup | Araçlar |
|---|---|
| Sistem | `studio_status`, `system_status`, `clean_memory`, `restart_studio`, `diagnose` (tani.ps1 -Json), `install_dry_run` (kur.ps1 -Kuru), `explain_error`, `run_repo_audit`, `check_last_frame`, `check_seams` |
| Üretim | `generate_video`, `dry_run_video`, `generate_photo` (Z-Image-Turbo / Qwen-Image-Edit), `job_status`, `cancel_job`, `list_runs` |
| Kuyruk | `queue_list`, `queue_add_video`, `queue_add_photo`, `queue_remove`, `queue_clear` |
| Dosya | `upload_image`, `upload_audio`, `extract_frame`, `convert_to_mp4`, `media_url` |
| Son işlem | `stitch_clips`, `enhance_video`, `fps_boost`, `edit_video`, `add_audio`, `audio_status`, `postprocess_status` |
| Dudak senk (MuseTalk v1.5) | `lipsync_models_status`, `lipsync_generate`, `lipsync_batch`, `lipsync_job_status`, `lipsync_cancel`, `lipsync_list` |
| Yapay zekâ | `prompt_status`, `enhance_prompt`, `generate_film_script` |
| Film | `film_start`, `film_status`, `film_list`, `film_action`, `film_cancel`, `film_takes` (saklanan çekimler), `film_retake` (biten filmde tek sahneyi yeniden çekme), `film_take_select` |
| Kütüphane | `characters_list/save/delete`, `presets_list/save/delete` |
| Mini dizi | `series_list`, `series_get`, `series_create`, `series_blueprint`, `series_update`, `series_delete`, `series_cast_save`, `series_cast_delete`, `series_translate`, `series_episode_script`, `series_episode_storyboard`, `series_episode_render`, `series_episode_delete` |

> **MuseTalk v1.5 Yetenekleri:** Video (`.mp4`/`.avi`) veya portre fotoğraf (`.png`/`.jpg`/`.webp`) üzerine `.mp3`/`.wav` ses ile tekil (`lipsync_generate`) veya toplu (`lipsync_batch`, 2–20 klip tek model yüklemesiyle) dudak senkronizasyonu yapar; `jaw`/`raw` yüz maskesi harmanlama, `bbox_shift`, `extra_margin`, `left/right_cheek_width`, FP16 (`use_float16`) ve koordinat önbelleği (`saved_coord`/`use_saved_coord`) destekler. Çıktılar `runs/lipsync/` altına kaydedilir.

Kaynaklar: `videoturko://docs/agents-quick`, `prompt-writing`, `director-prompt`, `clip-chain`, `common-errors`, `license-warning`. Hazır istem: `make_short_film(idea)`.

## Bilerek olmayanlar (AGENTS.md sert kuralları)

- Model lisansı kabulü ve model indirme (`kur.ps1 -LisansKabul`): yalnız insan karar verir. `install_dry_run` yalnız kuru çalıştırmadır.
- Kalite düşürme: VAE tiling, adım/cfg değişikliği ve `-Zorla` sunulmaz.
- `init_img`, `end_img`, `ref_images` ve yüklenen dosyalar yalnız kullanıcının verdiği yollar olabilir; Studio ayrıca bunları `girdi/` ve `runs/` ile sınırlar.
- `job_status` içinde yalnız `state == "done"` (çıkış 0) kabul edilmiş videodur; `rejected` (5) ve `gate_not_run` (6) kabul edilmez. Kalite kapısı lisans uygunluğunu denetlemez.
