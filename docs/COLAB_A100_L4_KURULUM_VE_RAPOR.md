# Google Colab (A100 40 GB, A100 80 GB ve L4) kurulum notu ve topluluk deneyleri (TR)

> **Topluluk bildirimi.** Bakımcılar bu Colab koşularını tekrar etmedi; aşağıdakiler tek bir katkıcının Google Colab üzerinde toplu video üretiminde aldığı kayıtlardan derlendi. Tüm koşular VideoTurko'nun varsayılan **`scripts/kur.sh` / `scripts/uret.sh` hattıyla değil**, doğrudan stock `leejet/stable-diffusion.cpp` (`532d2c1`) ikilisine `sd-cli` çağrısıyla yapıldı; bu nedenle **ana kart tablosuna girmez**, [docs/KART_PROFILLERI.md](KART_PROFILLERI.md#community-experiments--topluluk-deneyleri) altındaki **Topluluk deneyleri** bölümünde yer alır.

> **Bakımcı notu (PR #41, 2026-12-02).** Katkıcı @rtahsin; bu belgedeki tüm sayı ve beyanlar katkıcıya aittir, biz ölçmedik, bakımcılar tekrar etmedi. Katkıcının kendi ölçüm/okuma etiketleri `[kullanıcı bildirdi, PR #41]` olarak yazıldı. Bu belge VideoTurko'nun desteklenen bir profili değildir; kalite sabitleri (6 adım, cfg 1, karosuz VAE) bu koşularda değişmedi.
> **EN summary:** a community report from one contributor (@rtahsin) on Google Colab (Linux): A100 40 GB, A100 80 GB and L4, stock `stable-diffusion.cpp` `532d2c1` built with `sd-cli` and run directly (not through `kur.sh` / `uret.sh`), 276 clips at `640x384x141` (`--init-img`) and `832x480x73` (`--init-img --end-img`). Everything below is `[user-reported, PR #41]`; the maintainers did not repeat it. The L4 needed `--backend te=cpu`; whether that is required is not tested. The engine memory buffer for L4 at `640x384x141` (1911.17 MB, against 17172.11 MB on the A100 for the same profile) is not explained. Not a supported VideoTurko profile; it does not enter the main card table.


Aşağıdaki ölçümler katkıcının üretim günlüklerinden, depo/sürüm bilgileri dosya ve çıkış kayıtlarından alınmıştır (katkıcının beyanı). Günlüklerde **kaydedilmeyen** ortam alanları aşağıda açıkça belirtilmiştir; tahmin yazılmamıştır.

---

## Koşu kapsamı ve varsayılandan farklar

- **Motor [kullanıcı bildirdi, PR #41]:** Stock `leejet/stable-diffusion.cpp` commit `532d2c1` (bu repodan yama yok; VideoTurko yamaları uygulanmadı).
- **Kalite kapısı [kullanıcı bildirdi, PR #41]:** VideoTurko'nun kendi kapısı (`scripts/uretim_kapi.ps1`, Windows, ve `scripts/dikis_denetim.py`; `uretim_kapi.sh` diye bir betik yoktur, Linux karşılığı yok) çalıştırılmadı. Bunun yerine her klip sonrasında beklenen kare sayısını, ses kanalını (`has_audio`), parçalı VAE olmamasını (`no_tiling`) ve kendi özel doku/optik akış eşiğini (`orta_akis >= 0.05`) denetleyen bir Python kontrolü kullanıldı; bu nedenle kalite değerleri ana tablodaki `dikis_denetim` sonuçlarıyla doğrudan karşılaştırılamaz.
- **Varsayılandan değişen üretim parametreleri (`Neyi değiştirdim`) [kullanıcı bildirdi, PR #41]:**
  - VideoTurko'nun varsayılan `640x384` `209` kare (`8,7 sn`) metinden-videoya (`scripts/uret.sh` + `docs/ornek_istem_R0.txt`) koşusu yapılmadı.
  - Yerine iki toplu profil koşuldu: (1) `640x384`, `141` kare (`5,875 sn`, `24 fps`) + `--init-img`, (2) `832x480`, `73` kare (`3,04 sn`, `24 fps`) + `--init-img` + `--end-img`.
  - Her iki profilde kendi istemleri, `--sigmas hyperflow-h3-flash-6` ve `--flash-attn on` kullanıldı (`6` adım, `cfg-scale 1.0`, `euler`, `--rng cpu`, `--offload-to-cpu`, `--mmap`, `24 fps`, tohum klip sırasına göre değiştirildi, parçalı VAE kapalı; not: Hücre 4 şablonunda `--seed 42` sabit yazılıdır, şablon koşulan tohumları göstermez).
  - `NVIDIA L4` (`23034 MiB`) üzerinde toplam ağırlık sığmadığı için ek olarak `--backend te=cpu --max-vram 18 --model-args minimax_h3_attn_chunk_budget=0.03` bayrakları verildi.

---

## 1. Ortam ve kurulum süreleri

Tüm Colab oturumlarında ortak derleme zinciri [kullanıcı bildirdi, PR #41]: GNU `13.3.0` (`gcc`/`g++`), `CUDAToolkit 13.0.88` (`nvcc 13.0.88`), CMake + Ninja, sistem Python'ı (`.venv` oluşturulmadı; PyTorch `2.14.1+cu130` çalışma zamanında hazırdı; yalnızca isteğe bağlı üçüncü taraf büyütme için `pip install -q spandrel` kuruldu). Modeller `scripts/modeller.json` içindeki dört MiniMax H3 dosyasıdır (~`29,31 GiB`).

| Kart (`nvidia-smi` / CUDA toplam VRAM) | CC | Boş sistem RAM | `sd-cli` derleme süresi (`-j 6`) | 4 MiniMax modeli indirme (`aria2c -x 8`) | Tamamlanan klip sayısı |
|---|---|---|---|---|---|
| `NVIDIA A100-SXM4-40GB` (`40960 MiB` / `40441 MiB`) | `8.0` | ~`81 GB` | `20 dk 15 sn` | `97 sn` | `35` (`29` + `6`) |
| `NVIDIA A100-SXM4-80GB` (`81920 MiB` / `81152 MiB`) | `8.0` | ~`164 GB` | `20 dk 53 sn` – `21 dk 59 sn` (2 oturum) | `103 sn` | `24` (`20` + `4`) |
| `NVIDIA L4` (`23034 MiB` / `22563 MiB`) | `8.9` | ~`51 GB` | `18 dk 56 sn` | `96 sn` | `217` (`150` + `66` + `1`*) |

\* 1 ek L4 klibinde günlükte motor çözünürlük başlığı yakalanmadı (`wall=168,64 sn`, `doku_N=0,05`, `orta_akis=0,10`); toplam tamamlanan klip `276`'dır [kullanıcı bildirdi, PR #41].

**Günlüklerde ölçülmeyen / kaydedilmeyen alanlar:** `nvidia-smi` sürücü sürümü, Colab Python tam sürümü, `/content` boş disk alanı ve `nvidia-smi` üzerinden tüm kart tepe VRAM değeri (`MiB`) günlüklerde saklanmadı. Bellek bölümünde motorun kendi raporladığı `staged compute params` ve `compute buffer size` değerleri verilmiştir.

---

## 2. Adım adım Google Colab kurulum notu

VideoTurko'nun `scripts/kur.sh` betiği yerel makinede Python `.venv`, `--require-hashes` doğrulaması ve `DURUM.md` lisans onayını yönetir; aşağıda benim toplu Colab oturumlarında kullandığım yalın stock derleme + `aria2c` adımları yer almaktadır (kişisel yol veya defter bağlantısı yoktur, `<ROOT>` olarak `/content/vt` varsayılmıştır).

> **Colab hücre kuralı:** Colab hücreleri varsayılan olarak Python çalıştırır; bu yüzden aşağıdaki her kabuk hücresi `%%bash` satırıyla başlar. Ayrıca her `%%bash` hücresi ayrı bir alt kabuk açtığından `ROOT=/content/vt` değişkeni kullanan her hücrenin başında yeniden tanımlanır.

### GPU seçimi

- **A100 40 GB veya A100 80 GB (High-RAM):** Metin kodlayıcı dahil tüm aşamalar GPU üzerinde çalışır; `te=cpu` gerekmez.
- **L4 24 GB (`23034 MiB`):** Maliyet/kota için uygun ancak `--backend te=cpu` olmadan toplam `30040,19 MB` ağırlık bellek bütçesini aşar; metin kodlama CPU'ya taşınır [tahmin: L4'te `te=cpu` olmadan koşu denenmedi; "aşar" ölçüm değil, çıkarımdır].

### Hücre 1 — Sistem paketleri

```bash
%%bash
set -euo pipefail
apt-get update -qq
apt-get install -y -qq cmake ninja-build aria2 ffmpeg git
```

### Hücre 2 — `stable-diffusion.cpp` (`532d2c1`) kaynağını çekip derleme

GPU mimarisini (`80` A100 için, `89` L4 için) vererek yalnız `sd-cli` hedefini derledim (RAM başına 4 GB kuralıyla `-j 6`):

```bash
%%bash
set -euo pipefail
ROOT=/content/vt
mkdir -p "$ROOT"
git clone --no-checkout https://github.com/leejet/stable-diffusion.cpp "$ROOT/src/stable-diffusion.cpp"
git -C "$ROOT/src/stable-diffusion.cpp" checkout --quiet 532d2c1
git -C "$ROOT/src/stable-diffusion.cpp" submodule update --init --recursive --depth 1

CC_ARCH=$(nvidia-smi --query-gpu=compute_cap --format=csv,noheader | head -n1 | tr -d '.')
cmake -S "$ROOT/src/stable-diffusion.cpp" -B "$ROOT/build" -G Ninja \
  -DSD_CUDA=ON \
  -DGGML_CUDA_FA_ALL_QUANTS=ON \
  -DGGML_NATIVE=OFF \
  -DCMAKE_CUDA_ARCHITECTURES="$CC_ARCH" \
  -DCMAKE_BUILD_TYPE=Release
cmake --build "$ROOT/build" --target sd-cli -j 6
```

### Hücre 3 — Modelleri `aria2c` ile indirme ve SHA256 doğrulama

**Bölge ve lisans:** MiniMax H3 Community License bölge sınırı koyar (AB, Birleşik Krallık, Güney Kore ve ABD hariç; çıktılar dahil, ayrıntı `LISANS_KABUL.txt` satır 7). Bu hücre `kur.sh` gibi lisansı sormaz; lisansı kabul etmek insanın kararıdır, otomasyon ya da ajan adına verilmez, bölge sınırı sizin için geçerliyse bu hücreyi çalıştırmayın.

Model dosyaları MiniMax H3 Community License kapsamındadır; indirmeden önce [LISANS_KABUL.txt](LISANS_KABUL.txt) (ve genel kurulum adımları için [KURULUM.md](KURULUM.md)) okunup onaylanmalıdır. `--branch v0.1.4` etiketi bilerek sabitlenmiştir: model adreslerinin commit'e bağlı olduğu `modeller.json` bu etikette var, `main` ise hareketli bir adrestir. Önceki hücre yalnız motoru klonladığı için aşağıda VideoTurko manifesti ([`scripts/modeller.json`](../scripts/modeller.json)) çekilir; tanımlı 4 MiniMax H3 dosyası (`minimax_h3_fl2va_hyperflow_flash_14b-Q4_K_M.gguf`, `qwen3vl_32b_minimax_h3-Q4_K_M.gguf`, `minimax_h3_sol_vae_fp16.safetensors`, `minimax_h3_audio_vae_fp32.safetensors` — toplam ~`29,31 GiB`) `aria2c -x 8 -s 8 -k 4M -c` ile `$ROOT/models` dizinine indirilir (`~96–103 sn`) ve her dosya SHA256 ile doğrulanır [kullanıcı bildirdi, PR #41; katkıcı `scripts/modeller.json` okudu]:

```bash
%%bash
set -euo pipefail
ROOT=/content/vt
mkdir -p "$ROOT/models"
if [ ! -f "$ROOT/repo/scripts/modeller.json" ]; then
  git clone --depth 1 --branch v0.1.4 https://github.com/alexturkey/VideoTurko.git "$ROOT/repo"
fi

python3 - "$ROOT" <<'PY'
import hashlib, json, pathlib, subprocess, sys

root = pathlib.Path(sys.argv[1])
manifest = json.loads((root / "repo" / "scripts" / "modeller.json").read_text(encoding="utf-8"))
models_dir = root / "models"

for item in manifest["dosyalar"]:
    dest = models_dir / item["hedef"]
    subprocess.run(
        ["aria2c", "-x", "8", "-s", "8", "-k", "4M", "-c", "-d", str(models_dir), "-o", item["hedef"], item["url"]],
        check=True,
    )
    h = hashlib.sha256()
    with dest.open("rb") as f:
        for chunk in iter(lambda: f.read(2 * 1024 * 1024), b""):
            h.update(chunk)
    got = h.hexdigest()
    if got != item["sha256"]:
        raise SystemExit(f"SHA256 eslesmedi ({item['hedef']}): beklenen {item['sha256']}, alinan {got}")
    print(f"OK: {item['hedef']} ({got})")
PY
```

### Hücre 4 — Üretim komutu (`sd-cli`)

A100 (`40 GB` ve `80 GB`) koşularında kullanılan şablon (bu hücreyi çalıştırmadan önce kendi `prompt.txt` ve `init.png` dosyalarınızı `$ROOT` altına koyun):

```bash
%%bash
set -euo pipefail
ROOT=/content/vt
"$ROOT/build/bin/sd-cli" -M vid_gen \
  --diffusion-model "$ROOT/models/minimax_h3_fl2va_hyperflow_flash_14b-Q4_K_M.gguf" \
  --llm "$ROOT/models/qwen3vl_32b_minimax_h3-Q4_K_M.gguf" \
  --vae "$ROOT/models/minimax_h3_sol_vae_fp16.safetensors" \
  --audio-vae "$ROOT/models/minimax_h3_audio_vae_fp32.safetensors" \
  --prompt-file "$ROOT/prompt.txt" \
  -W 640 -H 384 --video-frames 141 --fps 24 \
  --steps 6 --sampling-method euler --sigmas hyperflow-h3-flash-6 \
  --cfg-scale 1.0 --rng cpu --seed 42 \
  --flash-attn on --offload-to-cpu --mmap \
  --init-img "$ROOT/init.png" \
  -v -o "$ROOT/out.avi"
```

- **İlk+son kare (`832x480`, `73` kare) modu:** Hücre 4 içinde `-W 832 -H 480 --video-frames 73` kullanılıp `--end-img "$ROOT/end.png"` eklendi.
- **`NVIDIA L4` (`23034 MiB`) için ek bayraklar:** Ayrı bir hücre değildir; yukarıdaki Hücre 4 `sd-cli` komutunun sonuna (`-v -o "$ROOT/out.avi"` öncesine) eklenir:

```text
--backend te=cpu --max-vram 18 --model-args minimax_h3_attn_chunk_budget=0.03
```

---

## 3. Nerede takıldım, nasıl çözdüm

1. **L4 (23034 MiB) üzerinde metin kodlayıcı ve bütçe darlığı:** Modelin toplam ağırlığı `30040,19 MB` (`text_encoders 17375,93 MB`, `diffusion_model 8643,76 MB`, `vae 4020,50 MB`). `--backend te=cpu --max-vram 18 --model-args minimax_h3_attn_chunk_budget=0.03` ile L4 üzerinde **217 klip boyunca 0 OOM ve 0 parçalı VAE düşüşü** sağlandı; bedeli `get_learned_condition` süresinin ~`5,6–6,3 sn` bandından `61,6 sn` (`640x384x141`) ve `160,1 sn` (`832x480x73`) bandına çıkması oldu [kullanıcı bildirdi, PR #41].
2. **Oturum kopmaları ve paralel kapasite sınırı (`503`):** Uzun koşular sırasında Colab çalışma zamanı/WebSocket kopması (`404`) ve ikinci GPU oturumu istendiğinde `Service Unavailable (503)` görüldü. Çözüm: her klip biter bitmez çıktıyı yerel diske almak ve yeni oturum açıldığında derleme/indirmeyi baştan kurmak [kullanıcı bildirdi, PR #41].
3. **Düşük hareketli ilk+son kare sahnesinde özel kapı reddi:** L4 üzerinde `832x480x73` profilinde tek bir sahne (`ep-39_s01`) üç ayrı tohumda (`3901`, `3918`, `3935`) video başarıyla üretmesine (`73/73` kare) karşın özel kapının `orta_akis >= 0.05` eşiğini geçemedi (`akis=0,04`, `doku_N=0,064–0,065`) [kullanıcı bildirdi, PR #41]. Donanım/motor hatası değil, verilen ilk-son kare çiftinin hareket azlığı kaynaklıydı.

---

## 4. Oturum kapanınca ne kaybolur

Colab çalışma zamanındaki `/content` dizini geçicidir:

- **Kaybolur:** Derlenen `sd-cli` ikilisi ve build dizini (geri kazanmak için ~`19–22 dk` yeniden derleme gerekir), indirilen ~`29,31 GiB` MiniMax H3 model dosyaları (~`96–103 sn` yeniden indirme gerekir) ve `/content` içinde bırakılan `.avi` / `.mp4` çıktıları.
- **Kalıcı tutmak için:** Her klip üretildikten hemen sonra yerel makineye indirilmeli veya harici depolamaya aktarılmalıdır.

---

## 5. Ölçüm sonuçları (276 tamamlanan klip)

Tüm koşularda `generate_video` günlüğünde parçalı VAE'ye düşüş (`retrying with temporal tiling`) **`0`** ve OOM **`0`** görüldü [kullanıcı bildirdi, PR #41].

### Süreler (saniye — min / medyan / maks) [kullanıcı bildirdi, PR #41]

| GPU | Profil (`WxHxK`) | Klip | `get_learned_condition` | `sampling` | `audio VAE` | `generate_video` | İşlem duvar süresi (`wall`) |
|---|---|---|---|---|---|---|---|
| `A100-SXM4-40GB` | `640x384x141` (`--init-img`) | `29` | `5,50 / 5,56 / 5,63` | `34,16 / 34,36 / 34,66` | `1,95 / 1,96 / 1,98` | `46,91 / 47,47 / 47,79` | `49,45 / 50,01 / 51,57` |
| `A100-SXM4-40GB` | `832x480x73` (`--init-img --end-img`) | `6` | `5,66 / 6,09 / 6,20` | `30,22 / 34,05 / 34,26` | `1,27 / 1,28 / 1,29` | `42,50 / 48,50 / 48,73` | `45,04 / 51,02 / 51,45` |
| `A100-SXM4-80GB` | `640x384x141` (`--init-img`) | `20` | `5,64 / 5,71 / 5,72` | `34,36 / 34,47 / 34,61` | `1,89 / 1,96 / 1,98` | `47,32 / 47,59 / 47,75` | `49,93 / 50,14 / 51,32` |
| `A100-SXM4-80GB` | `832x480x73` (`--init-img --end-img`) | `4` | `6,25 / 6,28 / 6,32` | `34,11 / 34,22 / 34,38` | `1,28 / 1,28 / 1,29` | `48,55 / 48,81 / 48,95` | `51,00 / 51,26 / 51,50` |
| `NVIDIA L4` (`te=cpu`) | `640x384x141` (`--init-img`) | `150` | `60,58 / 61,64 / 67,87` | `84,63 / 90,78 / 95,27` | `2,37 / 2,44 / 2,53` | `158,63 / 164,71 / 171,27` | `161,03 / 167,20 / 174,81` |
| `NVIDIA L4` (`te=cpu`) | `832x480x73` (`--init-img --end-img`) | `66` | `85,53 / 160,11 / 173,19` | `71,32 / 80,69 / 108,58` | `1,40 / 1,44 / 1,49` | `169,32 / 254,80 / 291,85` | `171,53 / 257,07 / 294,31` |

*(Not: 1 ek L4 klibinde günlükte motor çözünürlük başlığı yoktu; `wall=168,64 sn` ölçüldü.)*

Gözlenen iki dikkat çekici nokta [kullanıcı bildirdi, PR #41]:
1. `A100 40 GB` ile `A100 80 GB` aynı `compute_cap` (`8.0`) taşıdığı için bu iki profilde neredeyse aynı hızda (`640x384x141` için medyan `50,01 sn` vs `50,14 sn`) çalıştı; `80 GB` daha büyük/uzun çözünürlükler için bellek payı sağlar.
2. `L4` kartında `832x480x73` (`--init-img --end-img`) modunda `get_learned_condition` süresi `640x384x141` (`--init-img`) moduna kıyasla CPU üzerinde `61,64 sn`'den `160,11 sn`'ye çıktı (ilk ve son kare görsel kodlaması CPU'da).

### Motor bellek tamponları (VRAM MB — motor günlüğünden) [kullanıcı bildirdi, PR #41]

Tüm koşularda başlangıç parametre yükü: `total params memory size = 30040.19MB (VRAM 0.00MB, RAM 30040.19MB)`.

| GPU | Profil (`WxHxK`) | En yüksek `staged compute params` | `qwen3vl` compute buffer | `minimax_h3` DiT compute buffer | `sol_h3_vae` compute buffer | `minimax_h3_audio_vae` |
|---|---|---|---|---|---|---|
| `A100 40 GB` / `80 GB` | `640x384x141` | `16239,66 MB` (`qwen3vl`); DiT `8643,81 MB` | `110,55–144,20 MB` | `2902,08–2976,61 MB` | `17172,11 MB` | `118,82 MB` |
| `A100 40 GB` / `80 GB` | `832x480x73` | `16239,66 MB` (`qwen3vl`); DiT `8643,81 MB` | `184,92–377,13 MB` | `2504,57–2658,07 MB` | `14607,34 MB` | `61,80 MB` |
| `NVIDIA L4` (`te=cpu`) | `640x384x141` | `8643,81 MB` (DiT; `qwen3vl` CPU'da) | CPU'da | `2863,40–3064,81 MB` | `1911,17 MB` | `118,82 MB` |
| `NVIDIA L4` (`te=cpu`) | `832x480x73` | `8643,81 MB` (DiT; `qwen3vl` CPU'da) | CPU'da | `2504,90–3321,30 MB` | `14607,34 MB` | `61,80 MB` |

*(Not: `NVIDIA L4` üzerinde `832x480x73` ile `sol_h3_vae` tamponu `14607,34 MB`, `640x384x141` ile `1911,17 MB` ölçüldü; buna rağmen her iki L4 profili de `22563 MiB` CUDA bütçesinde OOM olmadan tamamlandı. L4'te `640x384x141` tamponunun A100'deki aynı profilin (`17172,11 MB`) yaklaşık onda biri olmasının nedeni belgede yok ve doğrulanmadı.)*

### İsteğe bağlı VideoTurko dışı son işlem (4x büyütme) [kullanıcı bildirdi, PR #41]

Üretilen kliplerin VideoTurko dışında `RealESRGAN_x4plus.pth` + `spandrel` ile 4 kat büyütülmesi de aynı oturumlarda ölçüldü (bu araçlar VideoTurko parçası değildir). **Uyarı:** `RealESRGAN_x4plus.pth` pickle tabanlı bir ağırlık dosyasıdır; kaynağı ve sha256'sı bu belgede yoktur, bakımcılar denetlemedi. Yalnız güvendiğiniz kaynaktan ve kendi sorumluluğunuzda indirin; ajanlar bunu kendiliğinden indirmez:
- `A100 40 GB`: `640x384x141` medyan `83,44 sn` (`79,95–86,82`), `832x480x73` medyan `68,23 sn` (`67,19–68,69`).
- `A100 80 GB`: `640x384x141` medyan `80,89 sn` (`79,25–82,62`), `832x480x73` medyan `66,75 sn` (`66,59–66,88`).
- `NVIDIA L4`: `640x384x141` medyan `163,11 sn` (`159,37–167,05`), `832x480x73` medyan `141,94 sn` (`139,40–145,68`).

---

## 6. Üçüncü taraf bileşenler ve lisanslar

- `leejet/stable-diffusion.cpp` (`532d2c1`): MIT [kullanıcı bildirdi, PR #41].
- `scripts/modeller.json` içindeki dört MiniMax H3 modeli: MiniMax H3 Community License; indirme ve kullanım onayı katkıcının kendi kurulumunda verilmiştir [kullanıcı bildirdi, PR #41].
- İsteğe bağlı büyütme adımında kullanılan `spandrel` (MIT; sürüm belgede sabitlenmemiş, bakımcı denetiminde PyPI'daki güncel sürüm 0.4.2 idi) ve `RealESRGAN_x4plus` ağırlığı (BSD-3-Clause) VideoTurko'ya dahil değildir.
