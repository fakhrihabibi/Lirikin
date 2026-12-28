$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
Set-Location $RootDir

$Py = if (Test-Path ".\.venv\Scripts\python.exe") { ".\.venv\Scripts\python.exe" } else { "python" }
$ReleaseDir = Join-Path $RootDir "dist\release"
New-Item -ItemType Directory -Force -Path $ReleaseDir | Out-Null

Write-Host "[1/5] Building Portable (--onedir)..."
& $Py -m PyInstaller --noconfirm --noconsole --onedir --name Lirikin `
    --icon assets\lirikin.ico `
    --collect-data pykakasi `
    --paths src `
    --distpath $ReleaseDir `
    src\main.py

$PortableDir = Join-Path $ReleaseDir "Lirikin"
Copy-Item "THIRD_PARTY_NOTICES.txt" -Destination $PortableDir -Force
Copy-Item "LICENSE" -Destination $PortableDir -Force
Copy-Item "LICENSES" -Destination $PortableDir -Recurse -Force

$QuickStart = @"
Lirikin Portable (Windows x64) — GPL-3.0
=========================================
1. Double-click Lirikin.exe (no Python installation required).
2. Play a song in Spotify Desktop or Spotify Microsoft Store Edition.
3. Right-click the widget or system tray icon for options:
   - Offline Mode, Import Local Lyrics (.lrc/.txt), Mascot, Size Presets, Settings.
4. Global Hotkeys:
   - Ctrl + Alt + L : Show / Hide widget
   - Ctrl + Alt + T : Toggle Click-Through
   - Ctrl + Alt + Up / Down : Adjust sync offset (+0.2s / -0.2s)
5. User data & logs are stored locally in %LOCALAPPDATA%\Lirikin\
6. License texts are included in LICENSE, THIRD_PARTY_NOTICES.txt, and LICENSES\.
"@
Set-Content -Path (Join-Path $PortableDir "QUICKSTART.txt") -Value $QuickStart -Encoding UTF8

Write-Host "[2/5] Creating Lirikin-Portable-x64.zip..."
$ZipPath = Join-Path $ReleaseDir "Lirikin-Portable-x64.zip"
if (Test-Path $ZipPath) { Remove-Item $ZipPath -Force }
Compress-Archive -Path "$PortableDir\*" -DestinationPath $ZipPath -CompressionLevel Optimal

Write-Host "[3/5] Building Standalone (--onefile)..."
& $Py -m PyInstaller --noconfirm --noconsole --onefile --name Lirikin-Standalone-x64 `
    --icon assets\lirikin.ico `
    --add-data "LICENSE;." `
    --add-data "THIRD_PARTY_NOTICES.txt;." `
    --add-data "LICENSES;LICENSES" `
    --collect-data pykakasi `
    --paths src `
    --distpath $ReleaseDir `
    src\main.py

Write-Host "[4/5] Creating Lirikin-Corresponding-Source-v1.0.0-rc.1.zip..."
$SrcZip = Join-Path $ReleaseDir "Lirikin-Corresponding-Source-v1.0.0-rc.1.zip"
if (Test-Path $SrcZip) { Remove-Item $SrcZip -Force }
$StageSrc = Join-Path $env:TEMP ("lirikin_src_stage_" + [guid]::NewGuid().ToString("N").Substring(0, 6))
New-Item -ItemType Directory -Force -Path $StageSrc | Out-Null
try {
    foreach ($item in @("LICENSE", "THIRD_PARTY_NOTICES.txt", "README.md", "CHANGELOG.md", ".gitignore", "requirements.txt", "requirements-dev.txt", "requirements-lock.txt")) {
        if (Test-Path $item) { Copy-Item $item -Destination $StageSrc -Force }
    }
    foreach ($dir in @("LICENSES", "assets", "docs", "scripts", "src", "tests")) {
        if (Test-Path $dir) { Copy-Item $dir -Destination $StageSrc -Recurse -Force }
    }
    Get-ChildItem -Path $StageSrc -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
    Compress-Archive -Path "$StageSrc\*" -DestinationPath $SrcZip -CompressionLevel Optimal
} finally {
    Remove-Item $StageSrc -Recurse -Force -ErrorAction SilentlyContinue
}

Write-Host "[5/5] Compiling Installer & Generating SHA256SUMS.txt..."
$Iscc = "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
if (-not (Test-Path $Iscc)) { $Iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" }
if (Test-Path $Iscc) {
    & $Iscc "scripts\Lirikin.iss"
}

$Artifacts = @(
    (Join-Path $PortableDir "Lirikin.exe"),
    $ZipPath,
    (Join-Path $ReleaseDir "Lirikin-Standalone-x64.exe"),
    $SrcZip
)
$SetupExe = Join-Path $ReleaseDir "Lirikin-Setup-x64.exe"
if (Test-Path $SetupExe) { $Artifacts += $SetupExe }

foreach ($up in @(
    "pyqt6-6.12.2.tar.gz",
    "pykakasi-2.3.0.tar.gz",
    "certifi-2026.11.20.tar.gz",
    "pyinstaller-6.22.3.tar.gz",
    "qtbase-everywhere-src-6.12.1.tar.xz",
    "qtsvg-everywhere-src-6.12.1.tar.xz",
    "qttranslations-everywhere-src-6.12.1.tar.xz"
)) {
    $upPath = Join-Path $ReleaseDir $up
    if (Test-Path $upPath) { $Artifacts += $upPath }
}

$Lines = foreach ($Item in $Artifacts) {
    $Hash = (Get-FileHash -Path $Item -Algorithm SHA256).Hash.ToLower()
    $Rel = $Item.Replace("$ReleaseDir\", "")
    "$Hash  $Rel"
}
Set-Content -Path (Join-Path $ReleaseDir "SHA256SUMS.txt") -Value $Lines -Encoding UTF8
Write-Host "Release build complete in $ReleaseDir"
