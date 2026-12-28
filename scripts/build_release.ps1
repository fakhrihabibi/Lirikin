$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
Set-Location $RootDir

$Py = if (Test-Path ".\.venv\Scripts\python.exe") { ".\.venv\Scripts\python.exe" } else { "python" }
$ReleaseDir = Join-Path $RootDir "dist\release"
New-Item -ItemType Directory -Force -Path $ReleaseDir | Out-Null

Write-Host "[1/4] Building Portable (--onedir)..."
& $Py -m PyInstaller --noconfirm --noconsole --onedir --name Lirikin `
    --icon assets\lirikin.ico `
    --collect-data pykakasi `
    --paths src `
    --distpath $ReleaseDir `
    src\main.py

$PortableDir = Join-Path $ReleaseDir "Lirikin"
Copy-Item "THIRD_PARTY_NOTICES.txt" -Destination $PortableDir -Force
Copy-Item "LICENSE" -Destination $PortableDir -Force

$QuickStart = @"
Lirikin Portable (Windows x64)
==============================
1. Double-click Lirikin.exe (no Python installation required).
2. Play a song in Spotify Desktop or Spotify Microsoft Store Edition.
3. Right-click the widget or system tray icon for options:
   - Offline Mode, Import Local Lyrics (.lrc/.txt), Mascot, Size Presets, Settings.
4. Global Hotkeys:
   - Ctrl + Alt + L : Show / Hide widget
   - Ctrl + Alt + T : Toggle Click-Through
   - Ctrl + Alt + Up / Down : Adjust sync offset (+0.2s / -0.2s)
5. User data & logs are stored locally in %LOCALAPPDATA%\Lirikin\
"@
Set-Content -Path (Join-Path $PortableDir "QUICKSTART.txt") -Value $QuickStart -Encoding UTF8

Write-Host "[2/4] Creating Lirikin-Portable-x64.zip..."
$ZipPath = Join-Path $ReleaseDir "Lirikin-Portable-x64.zip"
if (Test-Path $ZipPath) { Remove-Item $ZipPath -Force }
Compress-Archive -Path "$PortableDir\*" -DestinationPath $ZipPath -CompressionLevel Optimal

Write-Host "[3/4] Building Standalone (--onefile)..."
& $Py -m PyInstaller --noconfirm --noconsole --onefile --name Lirikin-Standalone-x64 `
    --icon assets\lirikin.ico `
    --collect-data pykakasi `
    --paths src `
    --distpath $ReleaseDir `
    src\main.py

Write-Host "[4/4] Generating SHA256SUMS.txt..."
$Artifacts = @(
    (Join-Path $PortableDir "Lirikin.exe"),
    $ZipPath,
    (Join-Path $ReleaseDir "Lirikin-Standalone-x64.exe")
)
$Lines = foreach ($Item in $Artifacts) {
    $Hash = (Get-FileHash -Path $Item -Algorithm SHA256).Hash.ToLower()
    $Rel = $Item.Replace("$ReleaseDir\", "")
    "$Hash  $Rel"
}
Set-Content -Path (Join-Path $ReleaseDir "SHA256SUMS.txt") -Value $Lines -Encoding UTF8
Write-Host "Release build complete in $ReleaseDir"
