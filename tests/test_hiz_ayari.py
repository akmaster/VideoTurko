"""Olculmus hiz ayari: uret.ps1 / uret.sh ayari ne zaman uygular, ne zaman yok sayar, bellek yetmeyince ne yapar.
GPU, motor ve model gerekmez: sahte nvidia-smi ve sahte sd-cli. Olcumun kendisi: tests/test_hiz_olcumu.py

python -B -m unittest tests/test_hiz_ayari.py -v"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
SC = KOK / "scripts"
sys.path.insert(0, str(SC))
import hiz_ayari  # noqa: E402

PS = shutil.which("powershell") or shutil.which("pwsh")
BASH = shutil.which("bash") if sys.platform != "win32" else None
MODELLER = ("minimax_h3_fl2va_hyperflow_flash_14b-Q4_K_M.gguf", "qwen3vl_32b_minimax_h3-Q4_K_M.gguf",
            "minimax_h3_sol_vae_fp16.safetensors", "minimax_h3_audio_vae_fp32.safetensors")
KART = {"ad": "NVIDIA GeForce RTX 3070 Ti", "vram_mb": 8192, "surucu": "581.57"}
AYAR = {"te": "gpu", "is_parcacigi": 4, "dikkat_butcesi": 2}
# Hiz ayari yokken uretilen komutun yol icermeyen kismi: bu satir degisirse kullanicinin bugunku sonucu degisir.
VARSAYILAN_KOMUT = ("--steps 6 --sampling-method euler --sigmas hyperflow-h3-flash-6 --cfg-scale 1.0 --rng cpu --seed 42 -t 4 "
                    "--flash-attn off,diffusion=on --model-args minimax_h3_attn_chunk_budget=0.05 --offload-to-cpu --mmap --backend te=cpu --log-level debug")
SAHTE_SMI = """#!/usr/bin/env bash
case "$*" in
  *name,memory.used,memory.total,compute_cap,driver_version,*) echo "${SMI_AD-NVIDIA GeForce RTX 3070 Ti}, 1240, ${SMI_VRAM-8192}, 8.6, ${SMI_SURUCU-581.57}, 4, 40";;
  *name,memory.total,driver_version*) echo "${SMI_AD-NVIDIA GeForce RTX 3070 Ti}, ${SMI_VRAM-8192}, ${SMI_SURUCU-581.57}";;
  *memory.used,memory.total*) echo "1240, 8192";;
  *memory.total*) echo 8192;; *memory.used*) echo 1240;; *compute_cap*) echo 8.6;;
esac
"""
# Metin kodlayici kartta istenirse (te=cpu yazilmamissa) SD_MOD'a gore bellek yetmez; aksi halde video yazar.
SAHTE_SD = r"""#!/usr/bin/env bash
echo "$*" >> "$SD_KAYIT"
out=""; k=" $* "; while [[ $# -gt 0 ]]; do [[ "$1" == "-o" ]] && out="$2"; shift; done
if [[ "$SD_MOD" != ok && "$k" != *" te=cpu "* ]]; then
  [[ "$SD_MOD" == vram ]] && echo "[E] execution engine cannot make enough memory available on CUDA0: need 9000.00 MB device"
  [[ "$SD_MOD" == cuda ]] && echo "ggml_backend_cuda_buffer_type_alloc_buffer: allocating 900.00 MiB on device 0: cudaMalloc failed: out of memory"
  exit 1
fi
head -c 20000 /dev/zero > "$out"; exit 0
"""


def yaz(yol, icerik):
    Path(yol).parent.mkdir(parents=True, exist_ok=True)
    Path(yol).write_text(icerik, encoding="utf-8", newline="\n")
    os.chmod(yol, 0o755)


def kok_kur(t, ayar=None):
    """Sahte kurulum: secili hazir CUDA motoru, bos modeller, istem; ayar verilirse gecerli bir hiz_ayari.json."""
    kok = Path(t) / "kok"
    motor = kok / "engine" / "stock_cuda12" / "bin"
    yaz(kok / "engine" / "secili_motor.json", json.dumps({"motor": "stock_cuda12", "bin": "engine/stock_cuda12/bin", "kart_sinifi": "ampere"}))
    yaz(motor / "sd-cli.exe", SAHTE_SD)
    yaz(motor / "ggml-cuda.dll", "x" * 700)
    yaz(motor / "beni_oku.txt", "kimlige girmez")
    for ad in MODELLER:
        yaz(kok / "model" / ad, "x")
    yaz(kok / "istem.txt", "A calm lake at sunrise.")
    (kok / "runs").mkdir(exist_ok=True)
    if ayar is not None:
        yaz(kok / "runs" / "hiz_ayari.json", ayar if isinstance(ayar, str) else json.dumps(ayar, ensure_ascii=False))
    return kok


def gecerli(kok_ya_da_motor=None, **ek):
    motor = hiz_ayari.motor_kimligi(Path(kok_ya_da_motor) / "engine" / "stock_cuda12" / "bin", "stock_cuda12") if kok_ya_da_motor else "stock_cuda12/1/2"
    return {"surum": 1, "aday": "te_gpu_butce", "ad": "İstem ekran kartında", "kart": dict(KART), "motor": motor,
            "ayar": dict(AYAR), "olcum": "20261223-140500", **ek}


def ortam(t, **ek):
    env = {k: os.environ[k] for k in os.environ if not k.startswith("VT_") and k != "GGML_CUDA_CUBLAS_COMPUTE_TYPE"}
    env.update({"VT_ROOT": str(Path(t) / "kok"), "VT_PYTHON": sys.executable, "PATH": str(Path(t) / "bin") + os.pathsep + env.get("PATH", ""), **ek})
    return env


def sahte_smi(t):
    for ad in ("nvidia-smi.exe", "nvidia-smi"):
        yaz(Path(t) / "bin" / ad, SAHTE_SMI)


def kos(args, env, timeout=120):
    r = subprocess.run([str(a) for a in args], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
                       timeout=timeout, stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout + r.stderr


class Kurallar(unittest.TestCase):
    def test_adaylar_kaliteye_dokunmaz(self):
        liste = hiz_ayari.adaylar(8)
        self.assertLessEqual(len(liste), 4)
        for a in liste:
            with self.subTest(aday=a["aday"]):
                self.assertEqual(set(a["ayar"]), {"te", "is_parcacigi", "dikkat_butcesi"})
                self.assertEqual(hiz_ayari.denetle(a["ayar"]), (a["ayar"], ""))
                self.assertNotEqual(a["ayar"], hiz_ayari.VARSAYILAN_AYAR)
                self.assertNotRegex(a["ad"] + a["aciklama"], "[—→]")

    def test_az_cekirdekli_islemcide_cekirdek_adayi_yok(self):
        self.assertEqual([a["aday"] for a in hiz_ayari.adaylar(4)], ["te_gpu_butce", "te_gpu"])
        self.assertEqual(hiz_ayari.adaylar(64)[-1]["ayar"]["is_parcacigi"], hiz_ayari.AZAMI_CEKIRDEK)
        self.assertGreaterEqual(hiz_ayari.performans_cekirdegi(), 1)

    def test_beyaz_liste_ve_aralik(self):
        for ayar in ({"te": "vulkan"}, {"te": "gpu", "steps": 4}, {"is_parcacigi": 0}, {"is_parcacigi": 65}, {"is_parcacigi": "4 --steps 2"},
                     {"dikkat_butcesi": 2.5}, {"dikkat_butcesi": -1}, {"dikkat_butcesi": "1,cfg=2"}, {"dikkat_butcesi": True}, {"te": ["gpu"]}):
            with self.subTest(ayar=ayar):
                self.assertIsNone(hiz_ayari.denetle(ayar)[0])

    def test_motor_degisince_kimlik_degisir(self):
        with tempfile.TemporaryDirectory() as t:
            kok = kok_kur(t)
            klasor, ad, stock = hiz_ayari.motor_secimi(kok)
            self.assertEqual((ad, stock), ("stock_cuda12", True))
            once = hiz_ayari.motor_kimligi(klasor, ad)
            yaz(klasor / "beni_oku.txt", "baska metin")
            self.assertEqual(hiz_ayari.motor_kimligi(klasor, ad), once)
            yaz(klasor / "ggml-cuda.dll", "x" * 701)
            self.assertNotEqual(hiz_ayari.motor_kimligi(klasor, ad), once)
            (klasor / "sd-cli.exe").unlink()
            self.assertEqual(hiz_ayari.motor_kimligi(klasor, ad), "")


@unittest.skipUnless(PS and sys.platform != "win32", "sahte nvidia-smi.exe yalniz POSIX'te kurulabilir (pwsh gerekir)")
class PowerShellPythonEsligi(unittest.TestCase):
    """kart.ps1 Hiz-Ayari-Bul ile hiz_ayari.coz ayni dosyada ayni karari vermeli."""

    BETIK = """param($Sc, $Durumlar)
$ErrorActionPreference = 'Stop'
. (Join-Path $Sc 'kart.ps1')
foreach ($k in Get-ChildItem -LiteralPath $Durumlar -Directory) {
    $kok = Join-Path $k.FullName 'kok'
    $r = Hiz-Ayari-Bul $kok (Join-Path $kok 'engine/stock_cuda12/bin') 'stock_cuda12' $true
    @{ ad = $k.Name; ayar = $r.ayar; geri = $r.geri; satir = $r.satir } | ConvertTo-Json -Compress
}
"""

    def test_ayni_karar(self):
        # ad -> (dosya icerigini kuran islev, uygulanacak (te, is, butce) ya da None, gunluk satirinda gecmesi gereken parca)
        durumlar = {
            "gecerli": (lambda k: gecerli(k), ("gpu", "4", "2"), "hiz ayari: aday=te_gpu_butce te=gpu is_parcacigi=4 dikkat_butcesi=2 (olcum 20261223-140500)"),
            "ondalik": (lambda k: gecerli(k, ayar={"te": "cpu", "is_parcacigi": 8, "dikkat_butcesi": 0.05}), ("cpu", "8", "0.05"), "dikkat_butcesi=0.05"),
            "metin_sayi": (lambda k: gecerli(k, ayar={"is_parcacigi": "08"}), ("cpu", "8", "0.05"), "is_parcacigi=8"),
            "varsayilan": (lambda k: {"aday": "varsayilan"}, None, None),
            "bozuk_json": (lambda k: '{"aday": "te_gpu", ', None, "bozuk"),
            "bos_dosya": (lambda k: "", None, "bozuk"),
            "liste": (lambda k: "[1, 2]", None, "bozuk"),
            "sayi": (lambda k: "5", None, "bozuk"),
            "eksik_alanlar": (lambda k: {"aday": "te_gpu"}, None, "eslesmiyor"),
            "baska_kart": (lambda k: gecerli(k, kart={**KART, "ad": "NVIDIA GeForce RTX 4070"}), None, "kart eslesmiyor"),
            "baska_vram": (lambda k: gecerli(k, kart={**KART, "vram_mb": 12282}), None, "kart bellegi eslesmiyor"),
            "baska_surucu": (lambda k: gecerli(k, kart={**KART, "surucu": "566.03"}), None, "surucu eslesmiyor"),
            "baska_motor": (lambda k: gecerli(k, motor="stock_cuda12/1/2"), None, "motoru eslesmiyor"),
            "motor_bos": (lambda k: gecerli(k, motor=""), None, "motoru eslesmiyor"),
            "ayar_metin": (lambda k: gecerli(k, ayar="te=gpu"), None, "ayar alani gecersiz"),
            "yasak_anahtar": (lambda k: gecerli(k, ayar={"te": "gpu", "steps": 4}), None, "gecersiz deger"),
            "aralik_disi": (lambda k: gecerli(k, ayar={"dikkat_butcesi": 9}), None, "gecersiz deger"),
            "komut_sokma": (lambda k: gecerli(k, ayar={"is_parcacigi": "4 --cfg-scale 9"}), None, "gecersiz deger"),
            "aday_adi": (lambda k: gecerli(k, aday="te gpu\n--steps"), None, "aday adi gecersiz"),
        }
        with tempfile.TemporaryDirectory() as t:
            sahte_smi(t)
            for ad, (kur, _, _) in durumlar.items():
                kok = kok_kur(Path(t) / "d" / ad)
                icerik = kur(kok)
                yaz(kok / "runs" / "hiz_ayari.json", icerik if isinstance(icerik, str) else json.dumps(icerik, ensure_ascii=False))
            yaz(Path(t) / "b.ps1", self.BETIK)
            kod, c = kos([PS, "-NoProfile", "-File", Path(t) / "b.ps1", SC, Path(t) / "d"], ortam(t))
            self.assertEqual(kod, 0, c)
            sonuc = {s["ad"]: s for s in map(json.loads, c.strip().splitlines())}
            self.assertEqual(set(sonuc), set(durumlar))
            for ad, (_, beklenen, parca) in durumlar.items():
                with self.subTest(durum=ad):
                    ps = sonuc[ad]
                    kok = Path(t) / "d" / ad / "kok"
                    klasor, motor_ad, _ = hiz_ayari.motor_secimi(kok)
                    py = hiz_ayari.coz(hiz_ayari.json_oku(kok / "runs" / "hiz_ayari.json"), KART, hiz_ayari.motor_kimligi(klasor, motor_ad))
                    ps_ayar = (ps["ayar"]["te"], ps["ayar"]["is"], ps["ayar"]["butce"]) if ps["ayar"] else None
                    py_ayar = tuple(str(x) for x in py["ayar"].values()) if py["ayar"] else None
                    self.assertEqual(ps_ayar, beklenen, ps["satir"])
                    self.assertEqual(py_ayar, beklenen, py["satir"])
                    self.assertEqual(ps["geri"], beklenen is not None)
                    for satir in (ps["satir"], py["satir"]):
                        if parca is None:
                            self.assertEqual(satir, "")
                        else:
                            self.assertIn(parca, satir)
                            self.assertNotIn("\n", satir)


@unittest.skipUnless(PS and sys.platform != "win32", "sahte nvidia-smi.exe yalniz POSIX'te kurulabilir (pwsh gerekir)")
class UretPs1(unittest.TestCase):
    def kuru(self, t, *args, betik=None, **env):
        kod, c = kos([PS, "-NoProfile", "-File", betik or SC / "uret.ps1", "-Istem", Path(t) / "kok" / "istem.txt",
                      "-Cikti", Path(t) / "kok" / "runs" / "d" / "video.avi", *args], ortam(t, **env))
        return kod, c, re.sub(r"\S*kok/", "", " ".join(re.findall(r"komut: sd-cli\.exe (.*)", c)))

    def test_ayar_yokken_komut_bugunkuyle_ayni(self):
        with tempfile.TemporaryDirectory() as t:
            sahte_smi(t)
            kok_kur(t)
            kod, c, komut = self.kuru(t, "-Kare", "192", "-Kuru")
            self.assertEqual(kod, 0, c)
            self.assertNotIn("hiz ayar", c)
            self.assertEqual(komut, "-M vid_gen --diffusion-model model/%s --llm model/%s --vae model/%s --audio-vae model/%s --prompt-file istem.txt "
                                    "-W 640 -H 384 --video-frames 192 --fps 24 %s -o runs/d/video.avi" % (*MODELLER, VARSAYILAN_KOMUT))

    def test_ayar_dosyasi_ve_gecici_aday(self):
        with tempfile.TemporaryDirectory() as t:
            sahte_smi(t)
            kok = kok_kur(t)
            yaz(kok / "runs" / "hiz_ayari.json", json.dumps(gecerli(kok), ensure_ascii=False))
            _, c, komut = self.kuru(t, "-Kare", "192", "-Kuru")
            self.assertIn("bilgi: hiz ayari: aday=te_gpu_butce", c)
            hizli = VARSAYILAN_KOMUT.replace("budget=0.05", "budget=2").replace(" --backend te=cpu", "")
            self.assertIn(hizli, komut)
            # Olcum kosusu dosyaya bakmaz: mevcut ayar da, baska aday da ortam degiskeniyle gelir.
            _, c, komut = self.kuru(t, "-Kare", "56", "-Kuru", VT_HIZ_AYARI="varsayilan")
            self.assertIn(VARSAYILAN_KOMUT, komut)
            self.assertEqual(c.count("hiz ayari"), 1)
            _, c, komut = self.kuru(t, "-Kare", "56", "-Kuru", VT_HIZ_AYARI=hiz_ayari.ortam_degeri(hiz_ayari.adaylar(8)[-1]))
            self.assertIn("aday=cekirdek te=cpu is_parcacigi=8", c)
            self.assertIn(VARSAYILAN_KOMUT.replace("-t 4", "-t 8"), komut)
            _, c, komut = self.kuru(t, "-Kare", "56", "-Kuru", SMI_SURUCU="999.99")
            self.assertIn("yok sayildi: surucu eslesmiyor", c)
            self.assertIn(VARSAYILAN_KOMUT, komut)

    def test_bellek_yetmeyince_bir_kez_varsayilan_ayarla(self):
        """Gercek kosu yolu, sahte sd-cli ile. pwsh'te olmayan -WindowStyle yalniz bu kopyada cikarilir."""
        with tempfile.TemporaryDirectory() as t:
            sahte_smi(t)
            kok = kok_kur(t)
            yaz(kok / "runs" / "hiz_ayari.json", json.dumps(gecerli(kok), ensure_ascii=False))
            sc = Path(t) / "sc"
            shutil.copytree(SC, sc, ignore=shutil.ignore_patterns("__pycache__"))
            u = (sc / "uret.ps1").read_text(encoding="ascii")
            self.assertEqual(u.count(" -WindowStyle Hidden"), 1)
            yaz(sc / "uret.ps1", u.replace(" -WindowStyle Hidden", "").replace("Start-Sleep -Seconds 5", "Start-Sleep -Milliseconds 100"))
            kayit = Path(t) / "kayit.txt"
            for mod, cagri, geri in (("vram", 2, True), ("cuda", 2, True), ("baska", 1, False), ("ok", 1, False)):
                with self.subTest(mod=mod):
                    kayit.unlink(missing_ok=True)
                    shutil.rmtree(kok / "runs" / "d", ignore_errors=True)
                    # -Kontrol: kalite kapisi yok; ffprobe sahte videoyu okuyamadigi icin kare sayimi hata verir, burada onemsiz
                    _, c, _ = self.kuru(t, "-Kare", "56", "-Kontrol", betik=sc / "uret.ps1", SD_MOD=mod, SD_KAYIT=str(kayit))
                    komutlar = kayit.read_text(encoding="utf-8").splitlines()
                    self.assertEqual(len(komutlar), cagri, c)
                    self.assertNotIn("te=cpu", komutlar[0])
                    self.assertEqual("uyari: hiz ayariyla bellek yetmedi, varsayilan ayarla yeniden deneniyor" in c, geri, c)
                    if geri:
                        self.assertIn(VARSAYILAN_KOMUT, komutlar[1])
                        self.assertTrue((kok / "runs" / "d" / "ham_out_video_hiz.txt").is_file())
                    self.assertFalse((kok / "runs" / "gpu.kilit").exists())
            # Olcum kosusunda geri donulmez: aday sigmadiysa sonuc "sigmadi" olmali.
            kayit.unlink()
            _, c, _ = self.kuru(t, "-Kare", "56", "-Kontrol", betik=sc / "uret.ps1", SD_MOD="vram", SD_KAYIT=str(kayit),
                                VT_HIZ_AYARI=hiz_ayari.ortam_degeri(hiz_ayari.adaylar(8)[1]))
            self.assertEqual(len(kayit.read_text(encoding="utf-8").splitlines()), 1, c)


@unittest.skipUnless(BASH, "bash gerekir")
class UretSh(unittest.TestCase):
    """uret.sh ayni dosyayi ayni kurallarla okur (Linux'ta motor adi secili_motor.json'dan, dosya adi sd-cli)."""

    def hazirla(self, t, ayarli=True):
        sahte_smi(t)
        kok = kok_kur(t)
        yaz(kok / "engine" / "bin" / "sd-cli", SAHTE_SD)
        if ayarli:
            motor = hiz_ayari.motor_kimligi(kok / "engine" / "bin", "stock_cuda12")
            yaz(kok / "runs" / "hiz_ayari.json", json.dumps(gecerli(motor=motor), ensure_ascii=False))
        return kok

    def kos(self, t, *args, **env):
        return kos([BASH, SC / "uret.sh", "--istem", Path(t) / "kok" / "istem.txt", *args], ortam(t, **env))

    def test_kuru(self):
        with tempfile.TemporaryDirectory() as t:
            self.hazirla(t, ayarli=False)
            _, c = self.kos(t, "--kare", "56", "--kuru")
            self.assertIn(VARSAYILAN_KOMUT, c)
            self.assertNotIn("hiz ayar", c)
            kok = self.hazirla(t)
            _, c = self.kos(t, "--kare", "56", "--kuru")
            self.assertIn("aday=te_gpu_butce te=gpu is_parcacigi=4 dikkat_butcesi=2", c)
            self.assertIn(VARSAYILAN_KOMUT.replace("budget=0.05", "budget=2").replace(" --backend te=cpu", ""), c)
            _, c = self.kos(t, "--kare", "56", "--kuru", SMI_SURUCU="1.0")
            self.assertIn("yok sayildi: surucu eslesmiyor", c)
            self.assertIn(VARSAYILAN_KOMUT, c)
            yaz(kok / "runs" / "hiz_ayari.json", "{bozuk")
            kod, c = self.kos(t, "--kare", "56", "--kuru")
            self.assertEqual(kod, 0, c)
            self.assertIn("bozuk", c)
            self.assertIn(VARSAYILAN_KOMUT, c)
            _, c = self.kos(t, "--kare", "56", "--kuru", VT_HIZ_AYARI="aday=cekirdek;te=cpu;is_parcacigi=8;dikkat_butcesi=0.05")
            self.assertIn(VARSAYILAN_KOMUT.replace("-t 4", "-t 8"), c)

    def test_bellek_yetmeyince_varsayilan(self):
        with tempfile.TemporaryDirectory() as t:
            self.hazirla(t)
            kayit = Path(t) / "kayit.txt"
            _, c = self.kos(t, "--kare", "56", "--kontrol", SD_MOD="vram", SD_KAYIT=str(kayit))
            komutlar = kayit.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(komutlar), 2, c)
            self.assertIn("uyari: hiz ayariyla bellek yetmedi, varsayilan ayarla yeniden deneniyor", c)
            self.assertIn(VARSAYILAN_KOMUT, komutlar[1])


if __name__ == "__main__":
    unittest.main()
