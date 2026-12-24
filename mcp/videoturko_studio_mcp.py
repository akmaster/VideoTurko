"""VideoTurko Studio MCP sunucusu: projenin TUM ozelliklerini MCP araclari olarak sunar.

Studio arka ucunun (studio/server.py, yalniz 127.0.0.1) HTTP API'sini sarar; Studio calismiyorsa kendisi
arka planda baslatir (--no-browser). Kilit, kuyruk, dogrulama ve kalite kapilari Studio/uret.ps1'de kalir;
bu sunucu hicbirini atlamaz ya da gevsetmez.

Kapsam (kisaca):
  sistem    : studio_status, system_status, clean_memory, restart_studio, diagnose, install_dry_run,
              explain_error, run_repo_audit, check_last_frame, check_seams
  uretim    : generate_video, generate_photo, dry_run_video, job_status, cancel_job, list_runs
  kuyruk    : queue_list, queue_add_video, queue_add_photo, queue_remove, queue_clear
  dosya     : upload_image, upload_audio, extract_frame, convert_to_mp4, media_url
  son islem : stitch_clips, enhance_video, fps_boost, edit_video, add_audio, audio_status, postprocess_status
  dudak senk: lipsync_models_status, lipsync_generate, lipsync_batch, lipsync_job_status, lipsync_cancel, lipsync_list
  yapay zeka: prompt_status, enhance_prompt, generate_film_script
  film      : film_start, film_status, film_list, film_action, film_cancel, film_takes, film_retake,
              film_take_select
  kutuphane : characters_list/save/delete, presets_list/save/delete
  mini dizi : series_list, series_get, series_create, series_update, series_delete, series_cast_save,
              series_cast_delete, series_blueprint, series_translate, series_episode_script,
              series_episode_storyboard, series_episode_render, series_episode_delete

Bilerek OLMAYANLAR (AGENTS.md sert kurallari):
  * model lisansi kabulu / model indirme (kur.ps1 -LisansKabul): yalniz insan karar verir.
  * kalite dusurme: VAE tiling, adim/cfg degisikligi, -Zorla yok.
  * init_image / yuklenecek dosya YALNIZ kullanicinin verdigi yol olabilir; VT_MCP_INIT_DIR doluysa
    yalniz <ROOT>/girdi/ ve listedeki klasorler kabul edilir (mcp/init_izin.py).

Ortam degiskenleri:
  VT_ROOT            proje koku (varsayilan: bu dosyanin ust klasoru)
  VT_STUDIO_URL      sabit Studio adresi (ornek http://127.0.0.1:7860); yoksa 7860-7880 taranir
  VT_MCP_AUTOSTART   1 (varsayilan) = Studio kapaliysa baslat; 0 = baslatma
  VT_PYTHON          Studio'yu baslatacak python (varsayilan: <ROOT>/.venv/Scripts/python.exe, yoksa bu python)
  VT_MCP_INIT_DIR    init_image / upload icin izinli ek klasorler (bkz. mcp/init_izin.py)
  VT_MCP_ALLOW_INIT  0 = resimden video ve gorsel yuklemeyi kapat
"""
import base64
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

try:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP
except ModuleNotFoundError:  # mcp 2.x: FastMCP -> MCPServer
    from mcp.server.mcpserver import MCPServer as FastMCP

ROOT = Path(os.environ.get("VT_ROOT", Path(__file__).resolve().parent.parent))
HOST = "127.0.0.1"
PORTS = range(7860, 7881)  # studio/server.py DEFAULT_PORT..MAX_PORT_SEARCH
CF = getattr(subprocess, "CREATE_NO_WINDOW", 0)
IS_WIN = sys.platform == "win32"
IMG_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
AUD_EXT = {".mp3", ".wav", ".aac", ".m4a", ".ogg", ".flac"}
MAX_UPLOAD = 50 * 1024 * 1024
LISANS = "Kalite kapisi lisans uygunlugunu denetlemez: ciktinin kullanim sorumlulugu kullanicidadir (docs/LISANS_UYARISI.md)."

mcp = FastMCP("videoturko-studio")


def _load_sibling(filename, mod_name):
    import importlib.util
    spec = importlib.util.spec_from_file_location(mod_name, Path(__file__).resolve().with_name(filename))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


_IZIN = _load_sibling("init_izin.py", "vt_init_izin")
_MUSETALK = _load_sibling("musetalk_runner.py", "vt_musetalk_runner")
_base_url = None


# ---------------------------------------------------------------------------
# Studio baglantisi
# ---------------------------------------------------------------------------
def _probe(url, timeout=2.0):
    """Adreste VideoTurko Studio var mi (/api/status ozgun alanlari)."""
    try:
        with urllib.request.urlopen(url + "/api/status", timeout=timeout) as r:
            d = json.loads(r.read().decode("utf-8"))
        return isinstance(d, dict) and "valid_frames" in d and "engine_ready" in d
    except Exception:
        return False


def _discover():
    fixed = os.environ.get("VT_STUDIO_URL", "").rstrip("/")
    if fixed:
        return fixed if _probe(fixed) else None
    for p in PORTS:
        u = f"http://{HOST}:{p}"
        if _probe(u, 0.8):
            return u
    return None


def _python():
    if os.environ.get("VT_PYTHON"):
        return os.environ["VT_PYTHON"]
    venv = ROOT / ".venv" / ("Scripts/python.exe" if IS_WIN else "bin/python")
    return str(venv) if venv.exists() else sys.executable


def _start_studio(wait=45):
    log = ROOT / "runs" / "studio_mcp.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    flags = 0
    if IS_WIN:
        flags = CF | subprocess.CREATE_NEW_PROCESS_GROUP | 0x00000008  # DETACHED_PROCESS
    with open(log, "ab") as lf:
        env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8:replace"}
        subprocess.Popen([_python(), str(ROOT / "studio" / "server.py"), "--no-browser"], cwd=str(ROOT),
                         stdin=subprocess.DEVNULL, stdout=lf, stderr=lf, creationflags=flags, close_fds=True,
                         start_new_session=not IS_WIN, env=env)
    end = time.time() + wait
    while time.time() < end:
        u = _discover()
        if u:
            return u
        time.sleep(1)
    return None


def _url(autostart=True):
    global _base_url
    if _base_url and _probe(_base_url, 1.5):
        return _base_url
    _base_url = _discover()
    if not _base_url and autostart and os.environ.get("VT_MCP_AUTOSTART", "1") == "1":
        _base_url = _start_studio()
    if not _base_url:
        raise RuntimeError("VideoTurko Studio'ya ulasilamadi. studio.cmd ile baslatin ya da runs/studio_mcp.log'a bakin.")
    return _base_url


def _abs_media(obj, base):
    """'/media/...' degerlerine tam adres ekle (tarayicida acilabilsin)."""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            out[k] = _abs_media(v, base)
            if isinstance(v, str) and v.startswith("/media/"):
                out[k + "_full"] = base + v
        return out
    if isinstance(obj, list):
        return [_abs_media(x, base) for x in obj]
    return obj


def _api(method, path, body=None, query=None, timeout=600):
    """Studio API cagrisi. Hata durumunda {'error':..., 'status':...} doner (istisna atmaz)."""
    try:
        base = _url()
    except RuntimeError as e:
        return {"error": str(e)}
    url = base + path
    qs = urllib.parse.urlencode({k: v for k, v in (query or {}).items() if v not in (None, "")})
    if qs:
        url += "?" + qs
    data = None
    headers = {"Accept": "application/json"}
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            d = json.loads(raw)
        except ValueError:
            d = {"error": raw[:2000]}
        d.setdefault("status", e.code)
        return _abs_media(d, base)
    except Exception as e:
        return {"error": f"Studio istegi basarisiz: {e}"}
    try:
        return _abs_media(json.loads(raw), base)
    except ValueError:
        return {"raw": raw[:4000]}


def _get(path, **query):
    return _api("GET", path, query=query or None)


def _post(path, body=None, timeout=600):
    return _api("POST", path, body or {}, timeout=timeout)


def _clean(d):
    return {k: v for k, v in d.items() if v is not None and v != ""}


def _user_path(path, exts):
    """Kullanicinin verdigi yerel dosya: izinli klasor denetimi + uzanti + boyut."""
    if os.environ.get("VT_MCP_ALLOW_INIT", "1") != "1":
        return None, "dosya yukleme VT_MCP_ALLOW_INIT ayari ile kapatildi"
    if not path or any(c in path for c in "\r\n\0"):
        return None, "gecersiz yol"
    p, err = _IZIN.yol_coz(path, ROOT, _IZIN.izinli_klasorler(ROOT, os.environ.get("VT_MCP_INIT_DIR")))
    if err:
        return None, err
    p = Path(p)
    if not p.is_file():
        return None, "dosya yok"
    if p.suffix.lower() not in exts:
        return None, f"desteklenen uzantilar: {sorted(exts)}"
    if p.stat().st_size > MAX_UPLOAD:
        return None, "dosya en fazla 50 MB olabilir"
    return p, None


def _ps(script, args, timeout=170):
    exe = "powershell" if IS_WIN else "pwsh"
    try:
        r = subprocess.run([exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "scripts" / script), *args],
                           cwd=str(ROOT), capture_output=True, timeout=timeout, creationflags=CF)
    except FileNotFoundError:
        return {"error": f"{exe} bulunamadi"}
    except subprocess.TimeoutExpired:
        return {"error": f"{script} {timeout} sn icinde bitmedi"}
    out = r.stdout.decode("utf-8", errors="replace")
    err = r.stderr.decode("utf-8", errors="replace")
    return {"exit_code": r.returncode, "output": out[-12000:], "stderr": err[-3000:]}


def _py_script(script, args, timeout=170):
    try:
        r = subprocess.run([_python(), "-I", str(ROOT / "scripts" / script), *args], cwd=str(ROOT),
                           capture_output=True, timeout=timeout, creationflags=CF)
    except subprocess.TimeoutExpired:
        return {"error": f"{script} {timeout} sn icinde bitmedi"}
    return {"exit_code": r.returncode, "output": r.stdout.decode("utf-8", errors="replace")[-12000:],
            "stderr": r.stderr.decode("utf-8", errors="replace")[-3000:]}


def _job_note(d):
    if isinstance(d, dict) and str(d.get("exit_code")) in ("0", "5"):
        d["license_note"] = LISANS
    return d


# ---------------------------------------------------------------------------
# Sistem
# ---------------------------------------------------------------------------
@mcp.tool()
def studio_status() -> dict:
    """Studio sunucusuna baglanir (kapaliysa baslatir) ve adresini dondurur. Web arayuzu bu adreste acilir."""
    try:
        u = _url()
    except RuntimeError as e:
        return {"running": False, "error": str(e)}
    return {"running": True, "url": u, "root": "<ROOT>", "python": Path(_python()).name}


@mcp.tool()
def system_status() -> dict:
    """Motor, model dosyalari, GPU/RAM/CPU, kalite kapisi hazirligi, gecerli kare sayilari, aktif is ve film.
    Foto modelleri (Z-Image-Turbo, Qwen-Image-Edit) hazirligini da verir."""
    return _get("/api/status")


@mcp.tool()
def clean_memory() -> dict:
    """RAM ve GPU onbellegini temizler (uretim oncesi bellek bosaltma)."""
    return _post("/api/clean_memory")


@mcp.tool()
def restart_studio() -> dict:
    """Studio sunucusunu yeniden baslatir; aktif uretim varsa o bittikten sonra."""
    global _base_url
    r = _post("/api/restart")
    _base_url = None
    return r


@mcp.tool()
def diagnose() -> dict:
    """scripts/tani.ps1 -Json: SALT OKUNUR tani raporu (sistem, kart, kur.ps1 -Kuru, SAPMALAR). Ilk adimda calistirin
    ve sonucu kullaniciya sade dille anlatin. Indirme/kurulum yapmaz."""
    r = _ps("tani.ps1", ["-Json"], timeout=175)
    try:
        r["report"] = json.loads(r.get("output", ""))
        r.pop("output", None)
    except (ValueError, TypeError):
        pass
    return r


@mcp.tool()
def install_dry_run() -> dict:
    """scripts/kur.ps1 -Kuru: kurulumun KURU calistirmasi; hicbir sey yazmaz/indirmez. HATA/UYARI satirlarindaki
    VT-E-* kodlarini explain_error ile aciklayin. Gercek kurulum ve LISANS KABULU bu sunucuda yoktur: kullanici
    docs/LISANS_KABUL.txt'i okuyup kendisi kur.ps1'i calistirmalidir."""
    return _ps("kur.ps1", ["-Kuru"], timeout=175)


@mcp.tool()
def explain_error(code: str = "") -> dict:
    """VT-E-* / VT-W-* hata kodunun basligi ve ilk adimi (scripts/hata_imzalari.json). Kod bos ise tum kodlari listeler."""
    try:
        d = json.loads((ROOT / "scripts" / "hata_imzalari.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return {"error": f"hata_imzalari.json okunamadi: {e}"}
    kodlar = d.get("kodlar", [])
    if not code:
        return {"codes": [{"kod": k.get("kod"), "baslik_tr": k.get("baslik_tr")} for k in kodlar]}
    c = code.strip().strip("[]").upper()
    for k in kodlar:
        if k.get("kod", "").upper() == c:
            return k
    return {"error": f"kod bulunamadi: {c}"}


@mcp.tool()
def run_repo_audit(fast: bool = True) -> dict:
    """scripts/denetim.py: depo kalite/gizlilik/yama kapilari (ag yok). fast=True -> --hizli."""
    args = ["--json"] + (["--hizli"] if fast else [])
    r = _py_script("denetim.py", args, timeout=175)
    try:
        r["report"] = json.loads(r.get("output", ""))
        r.pop("output", None)
    except (ValueError, TypeError):
        pass
    return r


@mcp.tool()
def check_last_frame(video_paths: list[str]) -> dict:
    """scripts/son_kare_denetim.py: klip sonunda ani sicrama var mi (bilgi amacli, kapi degil). Yollar <ROOT>'a gore
    ya da mutlak; yalniz runs/ ve girdi/ altindaki dosyalar."""
    paths = []
    for v in video_paths:
        p = _resolve_local_media(v)
        if not p:
            return {"error": f"dosya runs/ ya da girdi/ altinda bulunamadi: {v}"}
        paths.append(str(p))
    return _py_script("son_kare_denetim.py", paths)


@mcp.tool()
def check_seams(video_paths: list[str]) -> dict:
    """scripts/dikis_denetim.py: ardisik parcalar arasindaki dikislerin hareket/gurultu denetimi.
    Cikis 0 = TAMAM, 1 = en az bir dikis RED, 3 = girdi hatali, 6 = kapi calismadi."""
    paths = []
    for v in video_paths:
        p = _resolve_local_media(v)
        if not p:
            return {"error": f"dosya runs/ ya da girdi/ altinda bulunamadi: {v}"}
        paths.append(str(p))
    return _py_script("dikis_denetim.py", paths)


def _resolve_local_media(v):
    s = str(v or "").strip()
    if s.startswith("/media/"):
        s = s[len("/media/"):]
    p = Path(s) if Path(s).is_absolute() else ROOT / s
    try:
        p = p.resolve()
    except OSError:
        return None
    for root in (ROOT / "runs", ROOT / "girdi"):
        try:
            p.relative_to(root.resolve())
            return p if p.is_file() else None
        except ValueError:
            continue
    return None


# ---------------------------------------------------------------------------
# Uretim
# ---------------------------------------------------------------------------
def _video_body(prompt, frames, seed, width, height, fps, init_img, end_img, single_process, profile=""):
    profile = (profile or "").strip().lower()
    if profile and frames == 209:
        frames = None   # 209 = arac varsayilani; profilde Studio profilin varsayilan karesini kullanir
    return _clean({"mode": "video", "prompt": prompt, "frames": frames, "seed": seed, "width": width,
                   "height": height, "fps": fps, "init_img": init_img, "end_img": end_img,
                   "single_process": single_process, "profile": profile})


def _photo_body(prompt, photo_model, width, height, seed, batch_count, strength, init_img, ref_images, vram_mode,
                steps=0, cfg_scale=0.0, sampling_method="", scheduler="", negative_prompt="", flow_shift=0.0):
    return _clean({"mode": "photo", "prompt": prompt, "photo_model": photo_model, "width": width, "height": height,
                   "seed": seed, "batch_count": batch_count, "strength": strength, "init_img": init_img,
                   "ref_images": ref_images or None, "vram_mode": vram_mode, "frames": 1,
                   "steps": steps or None, "cfg_scale": cfg_scale or None, "sampling_method": sampling_method or None,
                   "scheduler": scheduler or None, "negative_prompt": negative_prompt or None,
                   "flow_shift": flow_shift or None})


@mcp.tool()
def generate_video(prompt: str, frames: int = 209, seed: int = -1, width: int = 640, height: int = 384, fps: int = 24,
                   init_img: str = "", end_img: str = "", single_process: bool = False, profile: str = "") -> dict:
    """MiniMax H3 ile metinden video (ya da ilk/son kare ile resimden video) uretimini baslatir; hemen job_id doner.
    frames 17k+5 kuralina uymali (system_status 'valid_frames'; tipik 56..209). seed -1 = rastgele.
    width/height 32'nin kati ve alan >= 640x384. init_img ile en fazla 192 kare; end_img ile 4-8 GB kartta 175.
    init_img/end_img YALNIZ kullanicinin verdigi ve once upload_image ile girdi/'ye yuklenmis (ya da runs/ altindaki)
    dosya olabilir; kendin dosya secme. Ilerleme: job_status. Yalniz state=='done' (cikis 0) kabul edilmis videodur;
    'rejected' (5) ve 'gate_not_run' (6) KABUL EDILMEZ. Kalite ayarlari sabittir.
    profile (istege bagli hiz profili, yamali hiz motoru gerekir; system_status 'profiles'): 'yuksek832' (832x480,
    124/141 kare), 'yuksek896' (896x512, 124), 'uzun260' (640x384, 260). init_img/end_img/single_process ile
    kullanilmaz; boyut profilden gelir; frames verilmezse (209) profilin varsayilani. Bos = varsayilan."""
    return _post("/api/generate", _video_body(prompt, frames, seed, width, height, fps, init_img, end_img, single_process,
                                              profile))


@mcp.tool()
def dry_run_video(prompt: str, frames: int = 209, seed: int = -1, width: int = 640, height: int = 384, fps: int = 24,
                  init_img: str = "", end_img: str = "", single_process: bool = False, profile: str = "") -> dict:
    """generate_video ile ayni parametrelerle uret.ps1 -Kuru: GPU kullanmadan parametre/bellek tavani dogrulamasi."""
    b = _video_body(prompt, frames, seed, width, height, fps, init_img, end_img, single_process, profile)
    b["dry_run"] = True
    return _post("/api/generate", b, timeout=60)


@mcp.tool()
def generate_photo(prompt: str, photo_model: str = "z_image_turbo", width: int = 640, height: int = 384, seed: int = -1,
                   batch_count: int = 1, strength: float = 0.6, init_img: str = "", ref_images: list[str] | None = None,
                   vram_mode: str = "offload", steps: int = 0, cfg_scale: float = 0.0, sampling_method: str = "",
                   scheduler: str = "", negative_prompt: str = "", flow_shift: float = 0.0) -> dict:
    """Fotograf uretimi. photo_model: 'z_image_turbo' (metinden gorsel), 'qwen_edit' (Qwen-Image-Edit-2509,
    ref_images ile duzenleme/karakter tutarliligi), 'qwen_edit_2511' (2511, daha guclu yuz koruma, ref_images gerekir),
    'realvis_xl' (RealVisXL V5.0 SDXL fotogercekci, metinden) ya da 'minimax_h3'. batch_count 1-4 varyasyon. strength 0.25-0.95 (init_img ile).
    vram_mode 'offload' | 'full'. Gorseller girdi/ ya da runs/ altinda olmali (upload_image). job_id doner.
    Gelismis (0/bos = motor varsayilani): steps 1-150, cfg_scale 0-30, sampling_method euler|euler_a|dpm++2m|
    dpm++2m_sde|dpm++2s_a|lcm, scheduler discrete|karras|simple|sgm_uniform|exponential, negative_prompt (yalniz
    realvis_xl ve qwen_edit/qwen_edit_2511; yerlesik negatif istemin SONUNA eklenir, nsfw korumasi kalir),
    flow_shift 0.5-12 (yalniz qwen_edit/qwen_edit_2511; varsayilan 3). ref_images en fazla 4."""
    return _post("/api/generate", _photo_body(prompt, photo_model, width, height, seed, batch_count, strength,
                                              init_img, ref_images, vram_mode, steps, cfg_scale, sampling_method,
                                              scheduler, negative_prompt, flow_shift))


@mcp.tool()
def job_status(job_id: str, log_offset: int | None = None) -> dict:
    """Isin durumu: state (running/done/rejected/gate_not_run/failed/cancelled), ilerleme %, kalan sure, faz,
    VRAM tepe, kalite kapisi etiketi, log sonu ve video/mp4/pafta adresleri. Studio ve eski MCP islerini okur."""
    return _job_note(_get(f"/api/job/{urllib.parse.quote(job_id, safe='')}", offset=log_offset))


@mcp.tool()
def cancel_job(job_id: str = "") -> dict:
    """Calisan isi durdurur (once DUR dosyasi ile nazikce, gerekirse surec agaci). job_id bos = aktif is."""
    return _post("/api/cancel", _clean({"job_id": job_id}), timeout=120)


@mcp.tool()
def list_runs(limit: int = 20) -> dict:
    """Gecmis uretimler (video, foto, film, montaj): istem, tohum, kare, video/pafta/mp4 adresleri. Yeniden eskiye."""
    d = _get("/api/runs")
    for k in ("runs", "items", "jobs"):
        if isinstance(d.get(k), list):
            d[k] = d[k][:max(1, limit)]
    return d


# ---------------------------------------------------------------------------
# Kuyruk
# ---------------------------------------------------------------------------
@mcp.tool()
def queue_list() -> dict:
    """Uretim kuyrugu (sirayla tek GPU'da calisir)."""
    return _get("/api/queue")


@mcp.tool()
def queue_add_video(prompt: str, frames: int = 209, seed: int = -1, width: int = 640, height: int = 384, fps: int = 24,
                    init_img: str = "", end_img: str = "", single_process: bool = False, profile: str = "") -> dict:
    """Video isini kuyruga ekler (generate_video ile ayni kurallar). Kuyruk, GPU bosaldikca isleri sirayla baslatir."""
    return _post("/api/queue/add", _video_body(prompt, frames, seed, width, height, fps, init_img, end_img, single_process,
                                               profile))


@mcp.tool()
def queue_add_photo(prompt: str, photo_model: str = "z_image_turbo", width: int = 640, height: int = 384, seed: int = -1,
                    batch_count: int = 1, strength: float = 0.6, init_img: str = "", ref_images: list[str] | None = None,
                    vram_mode: str = "offload", steps: int = 0, cfg_scale: float = 0.0, sampling_method: str = "",
                    scheduler: str = "", negative_prompt: str = "", flow_shift: float = 0.0) -> dict:
    """Fotograf isini kuyruga ekler (generate_photo ile ayni parametreler)."""
    return _post("/api/queue/add", _photo_body(prompt, photo_model, width, height, seed, batch_count, strength,
                                               init_img, ref_images, vram_mode, steps, cfg_scale, sampling_method,
                                               scheduler, negative_prompt, flow_shift))


@mcp.tool()
def queue_remove(queue_id: str) -> dict:
    """Kuyruktan bir ogeyi cikarir."""
    return _post("/api/queue/remove", {"queue_id": queue_id})


@mcp.tool()
def queue_clear() -> dict:
    """Bekleyen tum kuyrugu temizler (calisan isi durdurmaz). Kullaniciya sormadan cagirmayin."""
    return _post("/api/queue/clear")


# ---------------------------------------------------------------------------
# Dosyalar
# ---------------------------------------------------------------------------
@mcp.tool()
def upload_image(local_path: str) -> dict:
    """KULLANICININ VERDIGI yerel gorseli girdi/ klasorune yukler; donen yol init_img/end_img/ref_images/cast icin
    kullanilir. Kendin bir dosya secme (gorsel videonun icine girer). VT_MCP_INIT_DIR doluysa yalniz izinli klasorler."""
    p, err = _user_path(local_path, IMG_EXT)
    if err:
        return {"error": err}
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return _post("/api/upload", {"filename": p.name, "data": b64}, timeout=120)


@mcp.tool()
def upload_audio(local_path: str) -> dict:
    """KULLANICININ VERDIGI ses dosyasini (mp3/wav/aac/m4a/ogg/flac) yukler; edit_video audio_path ya da add_audio
    ref_audio_path (ses klonlama) icin kullanilir."""
    p, err = _user_path(local_path, AUD_EXT)
    if err:
        return {"error": err}
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return _post("/api/upload_audio", {"filename": p.name, "data": b64}, timeout=120)


@mcp.tool()
def extract_frame(job_id: str = "", video_path: str = "", frame_type: str = "last") -> dict:
    """Videodan ilk ya da son kareyi PNG olarak girdi/'ye cikarir (frame_type 'first' | 'last').
    Klip zincirleme icin: son kare -> bir sonraki generate_video'nun init_img'i."""
    return _post("/api/extract_frame", _clean({"job_id": job_id, "video_path": video_path, "frame_type": frame_type}))


@mcp.tool()
def convert_to_mp4(job_id: str = "", video_path: str = "", fps: int | None = None) -> dict:
    """AVI ciktisini paylasilabilir MP4'e (H.264) cevirir."""
    return _post("/api/convert_to_mp4", _clean({"job_id": job_id, "video_path": video_path, "fps": fps}))


@mcp.tool()
def media_url(path: str) -> dict:
    """<ROOT>'a gore bir runs/ ya da girdi/ dosyasi icin tarayicida acilabilir Studio adresi."""
    p = _resolve_local_media(path)
    if not p:
        return {"error": "dosya runs/ ya da girdi/ altinda bulunamadi"}
    rel = p.relative_to(ROOT.resolve()).as_posix()
    try:
        return {"path": rel, "url": f"{_url()}/media/{urllib.parse.quote(rel)}"}
    except RuntimeError as e:
        return {"path": rel, "error": str(e)}


# ---------------------------------------------------------------------------
# Son islem
# ---------------------------------------------------------------------------
@mcp.tool()
def stitch_clips(clips: list[str], ses_esitle: bool = True, gecis: str = "kesme") -> dict:
    """2-50 klibi sirayla tek MP4'te birlestirir (runs/montaj/). Yollar runs/ ya da girdi/ altinda.
    ses_esitle: kliplerin ses duzeyini esitler. gecis: 'kesme' (sert) | 'erime' (yumusak)."""
    return _post("/api/stitch_clips", {"clips": clips, "ses_esitle": ses_esitle, "gecis": gecis}, timeout=1800)


@mcp.tool()
def enhance_video(video_path: str, scale_mode: str = "1080p", target_fps: int = 60, mi_mode: str = "mci",
                  sharpen: bool = True, ai_upscale: bool = False, denoise: bool = False, color_grade: bool = False,
                  normalize_audio: bool = False, cas_sharpen: bool = False, deband: bool = False,
                  deshake: bool = False, film_grain: bool = False, crf: int = 17, run_async: bool = True) -> dict:
    """Video iyilestirme: buyutme (scale_mode '720p'|'1080p'|'4k'; ai_upscale=True Real-ESRGAN), kare arasi
    doldurma (target_fps, mi_mode 'rife'|'mci'|'framerate'|'blend'), keskinlestirme, gurultu, renk, ses normalize,
    deband, sabitleme, film grain. crf 12-28. run_async=True -> task_id; postprocess_status ile izleyin.
    RIFE/AI buyutme GPU kullanir: uretim surerken calismaz."""
    return _post("/api/enhance_video", {
        "video_path": video_path, "scale_mode": scale_mode, "target_fps": target_fps, "mi_mode": mi_mode,
        "sharpen": sharpen, "ai_upscale": ai_upscale, "denoise": denoise, "color_grade": color_grade,
        "normalize_audio": normalize_audio, "cas_sharpen": cas_sharpen, "deband": deband, "deshake": deshake,
        "film_grain": film_grain, "crf": crf, "async": run_async}, timeout=3600)


@mcp.tool()
def fps_boost(job_id: str = "", film_id: str = "", video_path: str = "", target_fps: int = 60, mode: str = "mci",
              run_async: bool = True) -> dict:
    """Kare hizini 30/48/60/120'ye cikarir (mode 'rife' AI | 'mci' | 'framerate' | 'blend'). Is, film ya da dosya."""
    return _post("/api/fps_boost", _clean({"job_id": job_id, "film_id": film_id, "video_path": video_path,
                                           "target_fps": target_fps, "mode": mode, "async": run_async}), timeout=3600)


@mcp.tool()
def edit_video(video_path: str, trim_start: float | None = None, trim_end: float | None = None,
               crop_aspect: str = "original", speed: float = 1.0, reverse: bool = False, audio_mode: str = "keep",
               audio_path: str = "", run_async: bool = False) -> dict:
    """Medya duzenleyici: kirpma (trim_start/trim_end sn), en-boy ('original'|'9:16'|'1:1'|'16:9'),
    hiz (0.5/0.75/1/1.25/1.5/2), ters oynatma, ses ('keep'|'mute'|'replace' + upload_audio ile yuklenen audio_path)."""
    return _post("/api/media/edit", _clean({"video_path": video_path, "trim_start": trim_start, "trim_end": trim_end,
                                            "crop_aspect": crop_aspect, "speed": speed, "reverse": reverse,
                                            "audio_mode": audio_mode, "audio_path": audio_path, "async": run_async}),
                 timeout=3600)


@mcp.tool()
def add_audio(video_path: str, tts_text: str = "", sfx_prompt: str = "", tts_lang: str = "tr",
              tts_engine: str = "chatterbox", voice_pitch: str = "natural", exaggeration: float = 0.5,
              ref_audio_path: str = "", mix_mode: str = "replace", run_async: bool = True) -> dict:
    """Videoya yapay zeka sesi ekler: seslendirme (tts_text; dil 'tr'|'en'; motor 'chatterbox'|'mms';
    voice_pitch 'natural'|'male'|'female'; exaggeration 0.1-1.5; ref_audio_path ile ses klonlama - yalniz
    kullanicinin kendi/izinli sesi) ve/veya ortam efekti (sfx_prompt, AudioLDM). mix_mode 'replace'|'mix'."""
    return _post("/api/audio/generate", _clean({
        "video_path": video_path, "tts_text": tts_text, "sfx_prompt": sfx_prompt, "tts_lang": tts_lang,
        "tts_engine": tts_engine, "voice_pitch": voice_pitch, "exaggeration": exaggeration,
        "ref_audio_path": ref_audio_path, "mix_mode": mix_mode, "async": run_async}), timeout=3600)


@mcp.tool()
def audio_status() -> dict:
    """Ses modelleri (Chatterbox, MMS-TTS, AudioLDM) hazirligi."""
    return _get("/api/audio/status")


@mcp.tool()
def postprocess_status(task_id: str) -> dict:
    """enhance_video / fps_boost / edit_video / add_audio async isinin durumu ve cikti adresi."""
    return _get("/api/postprocess_status", task_id=task_id)


# ---------------------------------------------------------------------------
# Dudak Senkronizasyonu (MuseTalk v1.5)
# ---------------------------------------------------------------------------
def _studio_gpu_busy() -> bool:
    try:
        st = _get("/api/status")
        return bool(isinstance(st, dict) and (st.get("mesgul") or st.get("active_job") or st.get("active_film_id")))
    except Exception:
        return False


def _safe_base_url() -> str | None:
    try:
        return _url(autostart=False)
    except Exception:
        return None


@mcp.tool()
def lipsync_models_status() -> dict:
    """MuseTalk v1.5 dudak senkronizasyonu hazirligini (.venv, ffmpeg, 11 model dosyasi), aktif isi ve tum desteklenen yetenekleri dondurur."""
    return _MUSETALK.check_status(ROOT, active_studio_busy=_studio_gpu_busy())


@mcp.tool()
def lipsync_generate(video_path: str, audio_path: str, bbox_shift: int = 0, extra_margin: int = 10,
                     parsing_mode: str = "jaw", left_cheek_width: int = 90, right_cheek_width: int = 90,
                     fps: int = 24, batch_size: int = 8, audio_padding_left: int = 2, audio_padding_right: int = 2,
                     use_float16: bool = True, saved_coord: bool = False, use_saved_coord: bool = False,
                     version: str = "v15", run_async: bool = True) -> dict:
    """Video (.mp4/.avi) veya portre fotograf (.png/.jpg/.webp) uzerine ses dosyasi (.mp3/.wav/...) ile MuseTalk v1.5 dudak senkronizasyonu baslatir.
    Yollar runs/ veya girdi/ altinda olmalidir (gerekirse once upload_image / upload_audio kullanin).
    Ayarlar: bbox_shift (-30..30 dikey yuz kaydirma), extra_margin (0..40 cene boslugu), parsing_mode ('jaw'|'raw'),
    left/right_cheek_width (20..160 yanak maskesi), fps (15..60 gorsel girdiler icin), batch_size (1..32),
    audio_padding_left/right (0..10), use_float16 (VRAM tasarrufu), saved_coord/use_saved_coord (koordinat onbellegi).
    Tek GPU kuralina uyar; run_async=True ile task_id doner (lipsync_job_status ile izleyin)."""
    return _MUSETALK.start_task(
        ROOT,
        [{"video_path": video_path, "audio_path": audio_path, "bbox_shift": bbox_shift}],
        _resolve_local_media,
        _studio_gpu_busy,
        _safe_base_url,
        extra_margin=extra_margin,
        parsing_mode=parsing_mode,
        left_cheek_width=left_cheek_width,
        right_cheek_width=right_cheek_width,
        fps=fps,
        batch_size=batch_size,
        audio_padding_left=audio_padding_left,
        audio_padding_right=audio_padding_right,
        use_float16=use_float16,
        saved_coord=saved_coord,
        use_saved_coord=use_saved_coord,
        version=version,
        run_async=run_async,
    )


@mcp.tool()
def lipsync_batch(tasks: list[dict], extra_margin: int = 10, parsing_mode: str = "jaw",
                  left_cheek_width: int = 90, right_cheek_width: int = 90, fps: int = 24,
                  batch_size: int = 8, audio_padding_left: int = 2, audio_padding_right: int = 2,
                  use_float16: bool = True, version: str = "v15", run_async: bool = True) -> dict:
    """2-20 adet video/gorsel + ses ciftini MuseTalk v1.5 modelini VRAM'e tek seferde yukleyerek toplu dudak senkronizasyonundan gecirir.
    Her oge: {"video_path": str, "audio_path": str, "bbox_shift": int (istege bagli, varsayilan 0)}.
    Ilerleme ve ciktilar icin lipsync_job_status kullanin."""
    return _MUSETALK.start_task(
        ROOT,
        tasks,
        _resolve_local_media,
        _studio_gpu_busy,
        _safe_base_url,
        extra_margin=extra_margin,
        parsing_mode=parsing_mode,
        left_cheek_width=left_cheek_width,
        right_cheek_width=right_cheek_width,
        fps=fps,
        batch_size=batch_size,
        audio_padding_left=audio_padding_left,
        audio_padding_right=audio_padding_right,
        use_float16=use_float16,
        version=version,
        run_async=run_async,
    )


@mcp.tool()
def lipsync_job_status(task_id: str = "") -> dict:
    """Aktif veya gecmis MuseTalk dudak senkronizasyonu isinin durumunu (state: running/done/failed/cancelled),
    cikti MP4 yollarini, Studio HTTP adresini ve son log satirlarini dondurur. task_id bos = son is."""
    return _MUSETALK.get_task_status(ROOT, task_id=task_id, base_url_fn=_safe_base_url)


@mcp.tool()
def lipsync_cancel(task_id: str = "") -> dict:
    """Calisan MuseTalk dudak senkronizasyonu isini iptal eder (surec agacini sonlandirir). task_id bos = aktif is."""
    return _MUSETALK.cancel_task(ROOT, task_id=task_id)


@mcp.tool()
def lipsync_list(limit: int = 20) -> dict:
    """runs/lipsync/ altindaki gecmis MuseTalk dudak senkronizasyonu uretimlerini yeniden eskiye listeler."""
    return _MUSETALK.list_tasks(ROOT, limit=limit, base_url_fn=_safe_base_url)


# ---------------------------------------------------------------------------
# Yapay zeka (yerel Qwen LLM)
# ---------------------------------------------------------------------------
@mcp.tool()
def prompt_status() -> dict:
    """Yerel Qwen LLM (llama-cli) hazir mi; GPU uretimde mesgul mu."""
    return _get("/api/prompt/status")


@mcp.tool()
def enhance_prompt(prompt: str, mode: str = "cinematic", frame_ref: str = "none", visual_style: str = "auto",
                   model_variant: str = "censored", frames: int = 209, include_audio: bool = True,
                   character_context: str = "") -> dict:
    """Kisa/Turkce fikri MiniMax H3 icin zengin Ingilizce isteme cevirir (yerel Qwen).
    mode: cinematic|slices|photo|realistic_raw|translate_only|short. frame_ref: none|init_only|end_only|flf_both.
    visual_style: auto|cinema_35mm|zero_fx|cyberpunk|animation_3d|documentary. model_variant: censored|uncensored.
    Uretim surerken calismaz (GPU)."""
    return _post("/api/prompt/enhance", {"prompt": prompt, "mode": mode, "frame_ref": frame_ref,
                                         "visual_style": visual_style, "model_variant": model_variant,
                                         "frames": frames, "include_audio": include_audio,
                                         "character_context": character_context}, timeout=900)


@mcp.tool()
def generate_film_script(story: str, scene_count: int = 3, connection_mode: str = "zincir", visual_style: str = "auto",
                         model_variant: str = "censored", include_audio: bool = True) -> dict:
    """Hikayeden cok sahneli film senaryosu (2-8 sahne) yazar; ciktiyi film_start'a verebilirsiniz.
    connection_mode: 'zincir' (son kare -> ilk kare) | 'kesme' (sert gecis) | 'karma'."""
    return _post("/api/film/generate_script", {"story": story, "scene_count": scene_count,
                                               "connection_mode": connection_mode, "visual_style": visual_style,
                                               "model_variant": model_variant, "include_audio": include_audio},
                 timeout=900)


# ---------------------------------------------------------------------------
# Otomatik film (cok sahneli, klip zinciri)
# ---------------------------------------------------------------------------
@mcp.tool()
def film_start(scenes: list[dict], title: str = "Otomatik Film", approval_mode: bool = False,
               single_process: bool = True, width: int = 640, height: int = 384, seed: int = 42, fps: int = 24) -> dict:
    """1-20 sahnelik filmi arka planda uretir ve birlestirir. Her sahne: {"prompt": str, "name": str,
    "frames": int (17k+5), "baglanti": "metin"|"zincir"|"kesme"|"erime"}; istege bagli "seed", "init_img", "end_img".
    'zincir' onceki klibin son karesinden devam eder (en fazla 192 kare). Istemi, tohumu ve ayarlari daha once cekilmis bir
    sahneyle ayni olan sahne yeniden uretilmez; yeni goruntu icin tohumu degistirin.
    approval_mode=True: her sahneden sonra film_action ile onay beklenir."""
    return _post("/api/film/start", {"scenes": scenes, "title": title, "approval_mode": approval_mode,
                                     "single_process": single_process, "width": width, "height": height,
                                     "seed": seed, "fps": fps})


@mcp.tool()
def film_status(film_id: str = "") -> dict:
    """Film isinin durumu (sahne sahne ilerleme, onay bekleyen sahne, final video). film_id bos = aktif film."""
    return _job_note(_get("/api/film/status", film_id=film_id))


@mcp.tool()
def film_list() -> dict:
    """Uretilmis/surmekte olan filmler."""
    return _get("/api/film/list")


@mcp.tool()
def film_action(film_id: str, action: str, prompt: str = "", seed: int | None = None) -> dict:
    """Onayli modda: 'approve' (sahneyi kabul et, devam), 'retry' (istege gore yeni prompt ve seed ile sahneyi yeniden
    uret; onceki cekim saklanir), 'stitch' (onaylanmis sahnelerle montaj). Onay kararini kullaniciya birakin."""
    return _post("/api/film/action", _clean({"film_id": film_id, "action": action, "prompt": prompt, "seed": seed}))


@mcp.tool()
def film_cancel(film_id: str = "") -> dict:
    """Film isini durdurur."""
    return _post("/api/film/cancel", _clean({"film_id": film_id}), timeout=120)


@mcp.tool()
def film_takes(film_id: str) -> dict:
    """Filmin sahneleri, her sahnenin saklanan cekimleri (no, tohum, istem, video; etkin = filmde olan) ve onceki surumler."""
    return _get("/api/film/takes", film_id=film_id)


@mcp.tool()
def film_retake(film_id: str, scene: int, prompt: str = "", seed: int | None = None, scope: str = "yalniz") -> dict:
    """Biten filmde bir sahneyi yeniden ceker ve filmi yeniden birlestirir. Onceki cekim ve film silinmez, saklanir.
    prompt bos = istem ayni; seed yok = yeni tohum. scope: 'yalniz' (bu sahne) | 'bagli' (ondan devam eden sahneler de) |
    'uc_kilitli' (sahnenin son karesi korunur, sonraki sahne oldugu gibi kalir). film_status ile izleyin; sonuc
    son_islem alanindadir."""
    return _post("/api/film/retake", _clean({"film_id": film_id, "sahne": scene, "istem": prompt, "tohum": seed,
                                             "kapsam": scope}))


@mcp.tool()
def film_take_select(film_id: str, scene: int, take: int) -> dict:
    """film_takes'te gorunen saklanmis bir cekimi filme alir ve filmi yeniden birlestirir (ekran karti kullanmaz)."""
    return _post("/api/film/take_select", {"film_id": film_id, "sahne": scene, "cekim": take})


# ---------------------------------------------------------------------------
# Karakter ve istem kutuphanesi
# ---------------------------------------------------------------------------
@mcp.tool()
def characters_list() -> dict:
    """Kayitli karakterler (girdi/karakterler.json)."""
    return _get("/api/characters")


@mcp.tool()
def characters_save(name: str, prompt_snippet: str = "", description: str = "", role: str = "", face_img: str = "",
                    id: str = "") -> dict:
    """Karakter ekler/gunceller (id verilirse gunceller). prompt_snippet istemlere eklenen gorunus tarifidir;
    face_img upload_image ile yuklenmis yuz gorseli."""
    return _post("/api/characters", _clean({"name": name, "prompt_snippet": prompt_snippet, "description": description,
                                            "role": role, "face_img": face_img, "id": id}))


@mcp.tool()
def characters_delete(id: str) -> dict:
    """Karakteri siler. Kullaniciya sormadan cagirmayin."""
    return _post("/api/characters/delete", {"id": id})


@mcp.tool()
def presets_list() -> dict:
    """Kayitli istem sablonlari (girdi/sablonlar.json)."""
    return _get("/api/presets")


@mcp.tool()
def presets_save(name: str, prompt: str, frames: int | None = None, width: int | None = None, height: int | None = None,
                 voice: str = "", action: str = "", ambience: str = "", id: str = "") -> dict:
    """Istem sablonu ekler/gunceller."""
    return _post("/api/presets", _clean({"name": name, "prompt": prompt, "frames": frames, "width": width,
                                         "height": height, "voice": voice, "action": action, "ambience": ambience,
                                         "id": id}))


@mcp.tool()
def presets_delete(id: str) -> dict:
    """Istem sablonunu siler. Kullaniciya sormadan cagirmayin."""
    return _post("/api/presets/delete", {"id": id})


# ---------------------------------------------------------------------------
# Mini dizi
# ---------------------------------------------------------------------------
@mcp.tool()
def series_list() -> dict:
    """Mini diziler."""
    return _get("/api/series")


@mcp.tool()
def series_get(series_id: str) -> dict:
    """Dizinin tamami: oyuncu kadrosu (cast), bolumler, sahneler, storyboard gorselleri."""
    return _get(f"/api/series/{urllib.parse.quote(series_id, safe='')}")


@mcp.tool()
def series_create(title: str, logline: str = "", visual_style: str = "cinema_35mm", aspect: str = "landscape",
                  model_variant: str = "censored", storyboard_engine: str = "z_image_turbo",
                  include_title_card: bool = True) -> dict:
    """Bos dizi olusturur. aspect 'landscape'|'portrait'; storyboard_engine 'z_image_turbo'|'qwen_edit'|'qwen_edit_2511'|'realvis_xl'|'minimax_h3'."""
    return _post("/api/series/create", {"title": title, "logline": logline, "visual_style": visual_style,
                                        "aspect": aspect, "model_variant": model_variant,
                                        "storyboard_engine": storyboard_engine,
                                        "include_title_card": include_title_card})


@mcp.tool()
def series_blueprint(story: str, episode_count: int = 0, visual_style: str = "auto", aspect: str = "landscape",
                     model_variant: str = "censored", storyboard_engine: str = "z_image_turbo",
                     include_title_card: bool = True) -> dict:
    """Hikayeden yerel LLM ile tam dizi taslagi (kadro + 0-12 bolum) olusturur ve kaydeder."""
    return _post("/api/series/blueprint", {"story": story, "episode_count": episode_count,
                                           "visual_style": visual_style, "aspect": aspect,
                                           "model_variant": model_variant, "storyboard_engine": storyboard_engine,
                                           "include_title_card": include_title_card}, timeout=900)


@mcp.tool()
def series_update(series_id: str, meta: dict | None = None, add_episode: bool = False, episode_no: int | None = None,
                  episode_title: str | None = None, premise_tr: str | None = None, scenes: list[dict] | None = None) -> dict:
    """Dizi bilgilerini (meta: title, logline, visual_style ...) gunceller, bolum ekler ya da bir bolumun
    taslagini (episode_title, premise_tr, scenes) kaydeder."""
    b = dict(meta or {})
    b.update(_clean({"series_id": series_id, "episode_no": episode_no, "episode_title": episode_title,
                     "premise_tr": premise_tr}))
    if scenes is not None:
        b["scenes"] = scenes
    if add_episode:
        b["add_episode"] = True
    return _post("/api/series/update", b)


@mcp.tool()
def series_delete(series_id: str) -> dict:
    """Diziyi siler. Kullaniciya sormadan cagirmayin."""
    return _post("/api/series/delete", {"series_id": series_id})


@mcp.tool()
def series_cast_save(series_id: str, name: str, kind: str = "character", description_tr: str = "",
                     identity_en: str = "", ref_image: str = "", generate_portrait: bool = False,
                     asset_id: str = "") -> dict:
    """Kadroya karakter/mekan/obje ekler ya da gunceller (asset_id ile). description_tr verilirse Ingilizce kimlik
    otomatik cevrilir. generate_portrait=True: Z-Image ile 512x512 portre cizer. ref_image upload_image ile yuklenmis."""
    return _post("/api/series/cast", _clean({"series_id": series_id, "name": name, "kind": kind,
                                             "description_tr": description_tr, "identity_en": identity_en,
                                             "ref_image": ref_image, "generate_portrait": generate_portrait or None,
                                             "asset_id": asset_id}), timeout=900)


@mcp.tool()
def series_cast_delete(series_id: str, asset_id: str) -> dict:
    """Kadrodan bir ogeyi siler."""
    return _post("/api/series/cast", {"series_id": series_id, "action": "delete", "asset_id": asset_id})


@mcp.tool()
def series_translate(text: str, kind: str = "video_prompt", series_id: str = "") -> dict:
    """Turkce metni dizinin LLM ayariyla Ingilizce isteme cevirir (kind: video_prompt|hero_image|cast_identity)."""
    return _post("/api/series/translate_prompt", _clean({"text": text, "kind": kind, "series_id": series_id, "requested": True}),
                 timeout=600)


@mcp.tool()
def series_episode_script(series_id: str, episode_no: int, premise_tr: str, scene_count: int = 3,
                          connection_mode: str = "storyboard", include_audio: bool = True) -> dict:
    """Bolum ozetinden (Turkce) sahne sahne senaryo yazar ve bolum taslagina kaydeder."""
    return _post("/api/series/episode/script", {"series_id": series_id, "episode_no": episode_no,
                                                "premise_tr": premise_tr, "scene_count": scene_count,
                                                "connection_mode": connection_mode, "include_audio": include_audio},
                 timeout=900)


@mcp.tool()
def series_episode_storyboard(series_id: str, episode_no: int, scene_no: int, engine: str = "") -> dict:
    """Sahnenin storyboard (hero) gorselini cizer; render'da bu gorsel ilk kare olarak kullanilir."""
    return _post("/api/series/episode/storyboard", _clean({"series_id": series_id, "episode_no": episode_no,
                                                           "scene_no": scene_no, "engine": engine}), timeout=1800)


@mcp.tool()
def series_episode_render(series_id: str, episode_no: int, approval_mode: bool = True, single_process: bool = True,
                          seed: int = 42) -> dict:
    """Bolumun tum sahnelerini film isi olarak uretir (baslik karti dahil); film_id doner -> film_status/film_action."""
    return _post("/api/series/episode/render", {"series_id": series_id, "episode_no": episode_no,
                                                "approval_mode": approval_mode, "single_process": single_process,
                                                "seed": seed})


@mcp.tool()
def series_episode_delete(series_id: str, episode_no: int) -> dict:
    """Bolumu siler. Kullaniciya sormadan cagirmayin."""
    return _post("/api/series/episode/delete", {"series_id": series_id, "episode_no": episode_no})


# ---------------------------------------------------------------------------
# Kaynaklar (belgeler)
# ---------------------------------------------------------------------------
def _doc(rel):
    try:
        return (ROOT / rel).read_text(encoding="utf-8")
    except OSError as e:
        return f"okunamadi: {e}"


@mcp.resource("videoturko://docs/agents-quick")
def res_agents_quick() -> str:
    """Ajanlar icin hizli kart: karar agaci, cikis kodu -> eylem tablosu."""
    return _doc("AGENTS_HIZLI.md")


@mcp.prompt()
def make_short_film(idea: str) -> str:
    """Bir fikirden kisa film: senaryo -> onay -> film_start -> izleme -> mp4."""
    return (f"VideoTurko ile su fikirden kisa film yap: {idea}\n"
            "1) system_status ile hazirligi kontrol et. 2) generate_film_script ile 3-4 sahnelik senaryo yaz ve "
            "kullaniciya goster. 3) Onay gelince film_start(approval_mode=True). 4) film_status ile izle; her sahnede "
            "kullaniciya sorup film_action approve/retry. 5) Bitince final videoyu ve lisans notunu bildir. "
            "Kalite ayarlarini asla dusurme; cikis 5/6 olan klipleri basarili sayma.")


if __name__ == "__main__":
    mcp.run()
