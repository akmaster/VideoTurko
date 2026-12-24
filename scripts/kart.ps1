# VideoTurko kart.ps1: kart tanima ve scripts/kart_tablosu.json okuma. kur.ps1 ve uret.ps1 tarafindan nokta-kaynak (dot-source) yuklenir; tek basina calistirilmaz.
# EN: card parsing + lookup in the single data table scripts/kart_tablosu.json. Read-only: writes nothing, starts nothing, needs no network.
# Kalite ayarlari (6 adim, cfg 1, 640x384, karosuz VAE) bu tabloda yoktur: hicbir kartta degismez.

function Kart-CcOku([string]$s) {
    # "8.6" ya da "8,6" -> 8.6; okunamazsa -1.0
    $v = 0.0
    if ([double]::TryParse(("$s").Trim().Replace(',', '.'), [Globalization.NumberStyles]::Float, [Globalization.CultureInfo]::InvariantCulture, [ref]$v)) { return $v }
    return -1.0
}
function Kart-Satir-Coz([string]$satir) {
    # nvidia-smi --query-gpu=name,memory.total,driver_version,compute_cap --format=csv,noheader,nounits satiri.
    # Ad virgul icerebilir: son uc alan vram, surucu, cc; geri kalani ad. Okunamazsa $null.
    $f = @(("$satir") -split ',' | ForEach-Object { $_.Trim() })
    if ($f.Count -lt 2) { return $null }
    $cc = ''; $surucu = ''; $vramS = ''
    if ($f.Count -ge 4) { $cc = $f[$f.Count - 1]; $surucu = $f[$f.Count - 2]; $vramS = $f[$f.Count - 3]; $ad = ($f[0..($f.Count - 4)] -join ', ') }
    else { $ad = $f[0]; $vramS = $f[1] }
    $vram = 0.0
    if (-not [double]::TryParse($vramS, [Globalization.NumberStyles]::Float, [Globalization.CultureInfo]::InvariantCulture, [ref]$vram)) { $vram = -1.0 }
    return @{ ad = $ad; vram = $vram; surucu = $surucu; cc = (Kart-CcOku $cc) }
}
function Kart-Uretici([string]$ad) {
    # Kart adindan uretici: nvidia | amd | diger
    if ($ad -match 'NVIDIA|GeForce|GTX|RTX|Quadro|Tesla|\bTITAN\b') { return 'nvidia' }
    if ($ad -match 'AMD|Radeon|\bRX\s?\d|Instinct') { return 'amd' }
    return 'diger'
}
function Kart-Tablo-Oku([string]$yol) {
    return (Get-Content -LiteralPath $yol -Raw -Encoding UTF8 | ConvertFrom-Json)
}
function Kart-Sinif($tablo, [string]$uretici, [double]$cc) {
    # Sonuc: tablo satiri (id, motor, ek_ayar, durum, kanit, belge). nvidia + okunamayan cc -> nvidia_cc_okunamadi; bilinmeyen uretici -> diger_uretici.
    if ($uretici -eq 'nvidia') {
        if ($cc -lt 0) { return $tablo.nvidia_cc_okunamadi }
        foreach ($k in $tablo.kartlar) { if ($k.uretici -eq 'nvidia' -and $cc -ge [double]$k.cc_min -and $cc -lt [double]$k.cc_max) { return $k } }
        return $null   # 6.1 altindaki kart (kur.ps1 zaten reddeder)
    }
    if ($uretici -eq 'amd') { foreach ($k in $tablo.kartlar) { if ($k.uretici -eq 'amd') { return $k } } }
    return $tablo.diger_uretici
}
function Kart-Durum($sinif, [string]$ad) {
    # dogrulanmis | topluluk | denenmemis. 'dogrulanmis' yalniz sinifin dogrulanmis_kartlar listesindeki ada sahip kart icin gecerli (ayni mimarinin baska karti denenmemis sayilir).
    if ($null -eq $sinif) { return 'denenmemis' }
    if ($sinif.durum -eq 'dogrulanmis') {
        foreach ($d in @($sinif.dogrulanmis_kartlar)) { if ($ad -like "*$d*") { return 'dogrulanmis' } }
        return 'denenmemis'
    }
    return [string]$sinif.durum
}
function Kart-Ek-Env($sinif) {
    # Sinifin ek_ayar.env tablosu -> sirali hashtable (bos olabilir)
    $h = [ordered]@{}
    if ($sinif -and $sinif.ek_ayar -and $sinif.ek_ayar.env) { foreach ($p in $sinif.ek_ayar.env.PSObject.Properties) { $h[$p.Name] = [string]$p.Value } }
    return $h
}
function Kart-Ek-Model-Arg($sinif, [string]$ad) {
    # Sinifin ek_ayar.model_args.<ad> degeri ya da ''
    if ($sinif -and $sinif.ek_ayar -and $sinif.ek_ayar.model_args) { $p = $sinif.ek_ayar.model_args.PSObject.Properties[$ad]; if ($p) { return [string]$p.Value } }
    return ''
}

# --- Olculmus hiz ayari (runs\hiz_ayari.json) ---
# scripts\hiz_olc.py bu kartta olcer, kullanici arayuzden uygular, uret.ps1 kart + surucu + motor ayniysa okur. Kalite ayari degildir: yalniz metin
# kodlayicinin yeri (te), islemci is parcacigi (is_parcacigi) ve dikkat hesabinin bellek butcesi (dikkat_butcesi, GiB) degisir; baska anahtar kabul edilmez.
function Hiz-Motor-Kimligi([string]$klasor, [string]$ad) {
    # "<motor adi>/<sd-cli.exe boyutu>/<dll boyutlari toplami>": motor degisince degisir. hiz_olc.py motor_kimligi ile ayni kural.
    $sdYol = Join-Path $klasor 'sd-cli.exe'
    if (-not (Test-Path -LiteralPath $sdYol -PathType Leaf)) { return '' }
    $toplam = [long]0
    foreach ($d in @(Get-ChildItem -LiteralPath $klasor -File -ErrorAction SilentlyContinue)) { if ($d.Extension -eq '.dll') { $toplam += $d.Length } }
    return ('{0}/{1}/{2}' -f $ad, (Get-Item -LiteralPath $sdYol).Length, $toplam)
}
function Hiz-Kart-Oku {
    # Ilk kartin adi, toplam bellegi ve surucusu; okunamazsa $null
    if (-not (Get-Command nvidia-smi.exe -ErrorAction SilentlyContinue)) { return $null }
    $satir = $null
    try { $satir = @(& nvidia-smi.exe --query-gpu=name,memory.total,driver_version --format=csv,noheader,nounits 2>$null)[0] } catch { }
    $f = @("$satir" -split ',' | ForEach-Object { $_.Trim() })
    if ($f.Count -lt 3) { return $null }
    return @{ ad = ($f[0..($f.Count - 3)] -join ', '); vram_mb = $f[$f.Count - 2]; surucu = $f[$f.Count - 1] }
}
function Hiz-Deger-Denetle($degerler) {
    # Beyaz liste ve aralik. Taninmayan ya da aralik disi tek deger butun ayari gecersiz kilar (olculen, degerlerin birlikte halidir).
    $s = @{ hata = ''; te = 'cpu'; is = '4'; butce = '0.05' }
    foreach ($ad in @($degerler.Keys)) {
        $v = "$($degerler[$ad])".Trim(); $gecerli = $false
        switch -CaseSensitive ($ad) {
            'te' { if ($v -cmatch '^(cpu|gpu)$') { $s.te = $v; $gecerli = $true } }
            'is_parcacigi' { if ($v -match '^[0-9]{1,2}$' -and [int]$v -ge 1 -and [int]$v -le 64) { $s.is = "$([int]$v)"; $gecerli = $true } }
            'dikkat_butcesi' {
                $d = 0.0
                if ($v -match '^[0-9]+(\.[0-9]+)?$' -and [double]::TryParse($v, [Globalization.NumberStyles]::Float, [Globalization.CultureInfo]::InvariantCulture, [ref]$d) -and $d -le 2) { $s.butce = $d.ToString([Globalization.CultureInfo]::InvariantCulture); $gecerli = $true }
            }
        }
        if (-not $gecerli) { $s.hata = "gecersiz deger ($(("$ad=$v" -replace '[^\x20-\x7E]', '?')))"; return $s }
    }
    return $s
}
function Hiz-Ayari-Bul([string]$kok, [string]$motorKlasor, [string]$motorAd, [bool]$stock) {
    # Sonuc: @{ ayar = $null | @{te; is; butce}; geri = bellek yetmezse varsayilana donulsun mu; satir = gunluk satiri }. Hicbir durumda hata firlatmaz.
    # VT_HIZ_AYARI yalniz olcum icindir ve dosyanin yerine gecer: "varsayilan" ya da "aday=te_gpu;te=gpu;is_parcacigi=4;dikkat_butcesi=2".
    $r = @{ ayar = $null; geri = $false; satir = '' }
    $yok = { param($neden) "bilgi: hiz ayari yok sayildi: $neden; varsayilan ayarla uretiliyor" }
    $dosya = Join-Path (Join-Path $kok 'runs') 'hiz_ayari.json'
    $gecici = "$($env:VT_HIZ_AYARI)".Trim()
    if (-not $gecici -and -not (Test-Path -LiteralPath $dosya -PathType Leaf)) { return $r }
    try {
        $d = @{}; $aday = ''; $sonEk = '(olcum kosusu)'
        if ($gecici) {
            if ($gecici -eq 'varsayilan') { $r.satir = 'bilgi: hiz ayari: varsayilan ayar (olcum kosusu)'; return $r }
            foreach ($p in $gecici.Split(';')) { $i = $p.IndexOf('='); if ($i -gt 0) { $d[$p.Substring(0, $i).Trim()] = $p.Substring($i + 1) } elseif ($p.Trim()) { $d[$p.Trim()] = '' } }
            $aday = "$($d['aday'])".Trim(); $d.Remove('aday')
        } else {
            $j = $null
            try { $j = Get-Content -LiteralPath $dosya -Raw -Encoding UTF8 | ConvertFrom-Json } catch { }
            if ($null -eq $j -or $j -isnot [Management.Automation.PSCustomObject]) { $r.satir = & $yok 'runs\hiz_ayari.json okunamadi (bozuk)'; return $r }
            $aday = "$($j.aday)"
            if ($aday -ceq 'varsayilan') { return $r }
            if (-not $stock) { $r.satir = & $yok 'motor eslesmiyor (olcum hazir CUDA motoruyla yapilir)'; return $r }
            $simdiki = Hiz-Kart-Oku
            if (-not $simdiki) { $r.satir = & $yok 'kart bilgisi okunamadi (nvidia-smi)'; return $r }
            foreach ($a in 'ad', 'vram_mb', 'surucu') {
                $olculen = "$($j.kart.$a)".Trim()
                if ($olculen -cne $simdiki[$a]) { $r.satir = & $yok ("{0} eslesmiyor (olculen '{1}', simdiki '{2}'); karti yeniden olcun" -f @{ ad = 'kart'; vram_mb = 'kart bellegi'; surucu = 'surucu' }[$a], ($olculen -replace '[^\x20-\x7E]', '?'), $simdiki[$a]); return $r }
            }
            $motorKim = Hiz-Motor-Kimligi $motorKlasor $motorAd
            if (-not $motorKim -or "$($j.motor)" -cne $motorKim) { $r.satir = & $yok 'video motoru eslesmiyor (olcumden sonra degisti); karti yeniden olcun'; return $r }
            if ($j.ayar -isnot [Management.Automation.PSCustomObject]) { $r.satir = & $yok 'ayar alani gecersiz'; return $r }
            foreach ($p in $j.ayar.PSObject.Properties) { $d[$p.Name] = $p.Value }
            $sonEk = "(olcum $(("$($j.olcum)" -replace '[^0-9A-Za-z_.:-]', '')))"
        }
        if ($aday -cnotmatch '^[a-z0-9_]{1,40}$') { $r.satir = & $yok 'aday adi gecersiz'; return $r }
        $s = Hiz-Deger-Denetle $d
        if ($s.hata) { $r.satir = & $yok $s.hata; return $r }
        $r.ayar = $s; $r.geri = (-not $gecici)
        $r.satir = "bilgi: hiz ayari: aday=$aday te=$($s.te) is_parcacigi=$($s.is) dikkat_butcesi=$($s.butce) $sonEk"
    } catch { $r.ayar = $null; $r.geri = $false; $r.satir = & $yok 'okunamadi (beklenmeyen icerik)' }
    return $r
}
