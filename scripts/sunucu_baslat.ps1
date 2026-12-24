# VideoTurko Studio sunucusunu (127.0.0.1:7860) hizli baslatma ve dogrulama betigi.
# Kullanim: powershell -NoProfile -ExecutionPolicy Bypass -File scripts\sunucu_baslat.ps1
# Cikis kodlari: 0 hazir (zaten acik veya yeni baslatildi), 1 hata / zaman asimi.
# Env: VT_PYTHON (istege bagli). PATH, kayit defteri ve studio.cmd degistirilmez.

param(
    [int]$ZamanAsimiMs = 6000,
    [int]$AralikMs = 120,
    [int]$IstekTimeoutMs = 400
)

$ErrorActionPreference = 'Stop'

$Url = 'http://127.0.0.1:7860'
$StatusUrl = "$Url/api/status"
$Root = Split-Path -Parent $PSScriptRoot
$ServerPy = Join-Path $Root 'studio\server.py'

function Test-StudioHazir {
    param([string]$HedefUrl, [int]$TimeoutMs)
    $resp = $null
    try {
        $req = [System.Net.HttpWebRequest]::Create($HedefUrl)
        $req.Method = 'GET'
        $req.Timeout = $TimeoutMs
        $req.ReadWriteTimeout = $TimeoutMs
        $req.Proxy = $null
        $req.AllowAutoRedirect = $false
        $resp = $req.GetResponse()
        $code = [int]$resp.StatusCode
        return ($code -ge 200 -and $code -lt 400)
    } catch {
        return $false
    } finally {
        if ($null -ne $resp) {
            $resp.Close()
        }
    }
}

function Find-PythonYolu {
    param([string]$RepoRoot)

    $venvPy = Join-Path $RepoRoot '.venv\Scripts\python.exe'
    if (Test-Path -LiteralPath $venvPy -PathType Leaf) {
        return $venvPy
    }

    if ($env:VT_PYTHON) {
        $envPy = $env:VT_PYTHON.Trim('"')
        if (Test-Path -LiteralPath $envPy -PathType Leaf) {
            return $envPy
        }
        $cmdEnv = Get-Command -Name $envPy -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($null -ne $cmdEnv -and $cmdEnv.Source) {
            return $cmdEnv.Source
        }
    }

    $cmdPy = Get-Command -Name 'python' -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($null -ne $cmdPy -and $cmdPy.Source) {
        return $cmdPy.Source
    }

    return $null
}

if (Test-StudioHazir -HedefUrl $StatusUrl -TimeoutMs $IstekTimeoutMs) {
    Write-Output "HAZIR $Url (zaten acik)"
    exit 0
}

if (-not (Test-Path -LiteralPath $ServerPy -PathType Leaf)) {
    Write-Output "HATA: studio\server.py bulunamadi: $ServerPy"
    exit 1
}

$PythonExe = Find-PythonYolu -RepoRoot $Root
if (-not $PythonExe) {
    Write-Output 'HATA: Python bulunamadi (.venv\Scripts\python.exe, VT_PYTHON veya python).'
    exit 1
}

$sw = [System.Diagnostics.Stopwatch]::StartNew()
try {
    $proc = Start-Process -FilePath $PythonExe -ArgumentList @($ServerPy) -WorkingDirectory $Root -WindowStyle Hidden -PassThru
} catch {
    Write-Output "HATA: Sunucu sureci baslatilamadi: $($_.Exception.Message)"
    exit 1
}

while ($sw.ElapsedMilliseconds -lt $ZamanAsimiMs) {
    if (Test-StudioHazir -HedefUrl $StatusUrl -TimeoutMs $IstekTimeoutMs) {
        $sw.Stop()
        Write-Output "HAZIR $Url ($($sw.ElapsedMilliseconds) ms)"
        exit 0
    }
    if ($proc.HasExited) {
        $sw.Stop()
        Write-Output "HATA: Sunucu sureci erken kapandi (cikis kodu: $($proc.ExitCode), $($sw.ElapsedMilliseconds) ms)."
        exit 1
    }
    Start-Sleep -Milliseconds $AralikMs
}

$sw.Stop()
Write-Output "HATA: $Url $($ZamanAsimiMs) ms icinde yanit vermedi (PID: $($proc.Id))."
exit 1
