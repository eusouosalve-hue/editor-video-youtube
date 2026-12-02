# Prepara o ambiente da skill editor-video-youtube (idempotente: pode rodar sempre).
# Saída: %LOCALAPPDATA%\yt-video-editor\config.json com caminhos de ffmpeg, ffprobe, python do venv e pasta de assets.
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$Data = Join-Path $env:LOCALAPPDATA "yt-video-editor"
$Assets = Join-Path $Data "assets"
$Venv = Join-Path $Data "venv"
New-Item -ItemType Directory -Force $Data, $Assets | Out-Null
$SkillDir = Split-Path -Parent $PSScriptRoot

function Find-Exe($name, $extra) {
    $c = Get-Command $name -ErrorAction SilentlyContinue
    if ($c) { return $c.Source }
    foreach ($p in $extra) { if (Test-Path $p) { return $p } }
    return $null
}

# ---------- ffmpeg / ffprobe
$links = Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Links"
$gyan = Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet\Packages" -Directory -Filter "Gyan.FFmpeg*" -ErrorAction SilentlyContinue |
        Get-ChildItem -Recurse -Filter ffmpeg.exe -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty FullName
$ffCandidates = @("$links\ffmpeg.exe", "$env:LOCALAPPDATA\Programs\Stremio\ffmpeg.exe", "C:\ffmpeg\bin\ffmpeg.exe")
$ff = if ($gyan) { $gyan } else { Find-Exe "ffmpeg" $ffCandidates }  # prefere o build completo do Gyan
if (-not $ff) {
    Write-Host "Instalando ffmpeg (winget Gyan.FFmpeg)..."
    winget install -e --id Gyan.FFmpeg --silent --accept-package-agreements --accept-source-agreements --disable-interactivity | Out-Null
    $ff = Find-Exe "ffmpeg" $ffCandidates
    if (-not $ff) {
        $ff = Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet\Packages" -Recurse -Filter ffmpeg.exe -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty FullName
    }
}
if (-not $ff) { throw "ffmpeg nao encontrado nem instalado." }
$ffprobe = Join-Path (Split-Path $ff) "ffprobe.exe"
if (-not (Test-Path $ffprobe)) { $ffprobe = Find-Exe "ffprobe" @() }

# ---------- Python (3.10 a 3.13)
$py = $null
foreach ($v in "Python312", "Python311", "Python313", "Python310") {
    $p = Join-Path $env:LOCALAPPDATA "Programs\Python\$v\python.exe"
    if (Test-Path $p) { $py = $p; break }
}
if (-not $py) {
    Write-Host "Instalando Python 3.12 (escopo de usuario)..."
    winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements --disable-interactivity | Out-Null
    $py = Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"
    if (-not (Test-Path $py)) { throw "Python nao instalado." }
}

# ---------- venv + pacotes
$vpy = Join-Path $Venv "Scripts\python.exe"
if (-not (Test-Path $vpy)) { & $py -m venv $Venv }
$need = & $vpy -c "import importlib.util as u; m=['faster_whisper','PIL','numpy','cv2','rembg','scenedetect']; print(','.join(x for x in m if u.find_spec(x) is None))"
if ($need) {
    Write-Host "Instalando pacotes Python: $need"
    & $vpy -m pip install -q --disable-pip-version-check faster-whisper pillow numpy opencv-python-headless "rembg[cpu]" "scenedetect==0.7.3"
}

# ---------- DeepFilterNet (limpeza de voz por IA; binário oficial, sem Python)
$Bin = Join-Path $Data "bin"; New-Item -ItemType Directory -Force $Bin | Out-Null
$dfn = Join-Path $Bin "deep-filter.exe"
if (-not (Test-Path $dfn)) {
    try { Invoke-WebRequest -Uri "https://github.com/Rikorose/DeepFilterNet/releases/download/v0.5.6/deep-filter-0.5.6-x86_64-pc-windows-msvc.exe" -OutFile $dfn -UseBasicParsing }
    catch { Write-Warning "Falha ao baixar DeepFilterNet: $_ (o pipeline usa afftdn)" }
}

# ---------- WhisperX em venv separado (torch CPU, ~2 GB; não mexe no venv principal)
$Venv2 = Join-Path $Data "venv-align"; $apy = Join-Path $Venv2 "Scripts\python.exe"
if (-not (Test-Path $apy)) {
    Write-Host "Criando venv-align com WhisperX (alinhamento de palavras; demora alguns minutos)..."
    & $py -m venv $Venv2
    & $apy -m pip install -q --disable-pip-version-check --extra-index-url https://download.pytorch.org/whl/cpu whisperx
}

# ---------- fonte + SFX padrão
$cat = Get-Content (Join-Path $SkillDir "assets\catalog.json") -Raw -Encoding UTF8 | ConvertFrom-Json
$items = @($cat.font) + @($cat.sfx) + @($cat.music_defaults)
foreach ($it in $items) {
    $dst = Join-Path $Assets $it.file
    if (-not (Test-Path $dst)) {
        $url = if ($it.url) { $it.url } else { $it.mp3 }
        try { Invoke-WebRequest -Uri $url -OutFile $dst -UserAgent "Mozilla/5.0" -Headers @{ Referer = "https://pixabay.com/" } }
        catch { Write-Warning "Falha ao baixar $($it.file): $_" }
    }
}

# ---------- detector facial YuNet (linha dos olhos para ancorar os zooms; opencv_zoo, MIT)
$yunet = Join-Path $Assets "face_detection_yunet_2023mar.onnx"
if (-not (Test-Path $yunet)) {
    try { Invoke-WebRequest -Uri "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx" -OutFile $yunet -UseBasicParsing }
    catch { Write-Warning "Falha ao baixar YuNet: $_ (detect_eyes.py tenta de novo)" }
}

# ---------- yt-dlp (+ Deno para os desafios JS do YouTube) — B-roll do YouTube
$pk = "$env:LOCALAPPDATA\Microsoft\WinGet\Packages"
$yt = Find-Exe "yt-dlp" @("$links\yt-dlp.exe")
if (-not $yt) {
    Write-Host "Instalando yt-dlp (winget, traz Deno junto)..."
    winget install -e --id yt-dlp.yt-dlp --scope user --silent --accept-package-agreements --accept-source-agreements --disable-interactivity | Out-Null
    $yt = Get-ChildItem $pk -Recurse -Filter yt-dlp.exe -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty FullName
}
$deno = Find-Exe "deno" @("$links\deno.exe")
if (-not $deno) { $deno = Get-ChildItem $pk -Recurse -Filter deno.exe -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty FullName }

$cfg = [ordered]@{ ffmpeg = $ff; ffprobe = $ffprobe; python = $vpy; assets = $Assets; skill = $SkillDir; ytdlp = $yt; deno = $deno;
                   deepfilter = $(if (Test-Path $dfn) { $dfn } else { $null }); python_align = $(if (Test-Path $apy) { $apy } else { $null }) }
$cfg | ConvertTo-Json | Out-File -Encoding utf8 (Join-Path $Data "config.json")
Write-Host "OK"
$cfg | Format-List
