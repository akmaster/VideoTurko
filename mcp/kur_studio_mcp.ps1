# VideoTurko Studio MCP kurulumu: .venv'e 'mcp' paketini kurar ve Claude Desktop ayarina sunucuyu ekler.
# Mevcut ayar dosyasi once yedeklenir (claude_desktop_config.json.yedek-<zaman>). Diger MCP sunuculariniza dokunulmaz.
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Py = Join-Path $Root '.venv\Scripts\python.exe'
$Srv = Join-Path $Root 'mcp\videoturko_studio_mcp.py'
if (-not (Test-Path $Py)) { throw ".venv python bulunamadi: $Py" }

Write-Host '1/3 mcp paketi kuruluyor...'
& $Py -m pip install --disable-pip-version-check -q mcp
if ($LASTEXITCODE -ne 0) { throw 'pip install mcp basarisiz' }

Write-Host '2/3 sunucu yukleme testi...'
& $Py -c "import importlib.util,sys; s=importlib.util.spec_from_file_location('m', r'$Srv'); m=importlib.util.module_from_spec(s); sys.argv=['x']; s.loader.exec_module(m); print('OK')"
if ($LASTEXITCODE -ne 0) { throw 'sunucu yuklenemedi' }

Write-Host '3/3 Claude Desktop ve Antigravity ayarlari guncelleniyor...'
$dirs = @(Join-Path $env:APPDATA 'Claude')
Get-ChildItem (Join-Path $env:LOCALAPPDATA 'Packages') -Directory -Filter 'Claude_*' -ErrorAction SilentlyContinue |
    ForEach-Object { $dirs += (Join-Path $_.FullName 'LocalCache\Roaming\Claude') }
$utf8 = New-Object System.Text.UTF8Encoding($false)
foreach ($d in $dirs) {
    if (-not (Test-Path $d)) { if ($d -eq $dirs[0]) { New-Item -ItemType Directory -Path $d | Out-Null } else { continue } }
    $f = Join-Path $d 'claude_desktop_config.json'
    $cfg = New-Object PSObject
    if (Test-Path $f) {
        Copy-Item $f ($f + '.yedek-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
        $txt = [IO.File]::ReadAllText($f)
        if ($txt.Trim()) { $cfg = $txt | ConvertFrom-Json }
    }
    if (-not ($cfg.PSObject.Properties.Name -contains 'mcpServers')) {
        $cfg | Add-Member -NotePropertyName mcpServers -NotePropertyValue (New-Object PSObject)
    }
    $entry = [ordered]@{ command = $Py; args = @($Srv); env = [ordered]@{ VT_MCP_INIT_DIR = 'girdi' } }
    $cfg.mcpServers | Add-Member -NotePropertyName 'videoturko-studio' -NotePropertyValue $entry -Force
    [IO.File]::WriteAllText($f, ($cfg | ConvertTo-Json -Depth 30), $utf8)
    Write-Host "  yazildi: $f"
}

$agyDir = Join-Path $env:USERPROFILE '.gemini\config'
if (Test-Path $agyDir) {
    $af = Join-Path $agyDir 'mcp_config.json'
    $acfg = New-Object PSObject
    if (Test-Path $af) {
        Copy-Item $af ($af + '.yedek-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
        $atxt = [IO.File]::ReadAllText($af)
        if ($atxt.Trim()) { $acfg = $atxt | ConvertFrom-Json }
    }
    if (-not ($acfg.PSObject.Properties.Name -contains 'mcpServers')) {
        $acfg | Add-Member -NotePropertyName mcpServers -NotePropertyValue (New-Object PSObject)
    }
    $aentry = [ordered]@{
        command = $Py
        args = @($Srv)
        env = [ordered]@{ VT_ROOT = $Root; VT_MCP_INIT_DIR = 'girdi' }
        disabled = $false
    }
    $acfg.mcpServers | Add-Member -NotePropertyName 'videoturko-studio' -NotePropertyValue $aentry -Force
    [IO.File]::WriteAllText($af, ($acfg | ConvertTo-Json -Depth 30), $utf8)
    Write-Host "  yazildi: $af"
}

Write-Host ''
Write-Host 'TAMAM. Claude Desktop'"'"'u tamamen kapatip yeniden acin; Antigravity icin ... > MCP Servers uzerinden yenileyin veya yeniden baslatin.' -ForegroundColor Green
