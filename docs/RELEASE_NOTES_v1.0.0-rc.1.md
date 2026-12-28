# Lirikin v1.0.0-rc.1 Release Notes

**Tag:** `v1.0.0-rc.1`
**Title:** `Lirikin v1.0.0-rc.1`
**Release Type:** Pre-release
**Target Platform:** Windows 10 22H2 (x64, tested) / Windows 11 (x64, unverified on physical Win11 hardware)

## Highlights
- Local-first floating lyrics widget for Spotify Desktop & Spotify Microsoft Store Edition (zero Spotify API key required).
- Synchronized `.lrc` lyrics with `[offset:ms]` support, per-song sync adjustment, Japanese Romaji (`pykakasi`, lazy-loaded), and optional translation (`deep-translator`).
- **Offline Mode** blocking all outbound HTTP requests + **Local `.lrc` / `.txt` Lyrics Import** stored separately from disposable cache.
- Debounced, bounded `DiskCache` (`0.16ms` GUI submission latency), request generation IDs to prevent stale async updates, and monotonic timeline extrapolation past 300s.
- Automatic WASAPI loopback endpoint recovery and rotating local diagnostics logs in `%LOCALAPPDATA%\Lirikin\logs\`.

## Download and Installation
- **`Lirikin-Setup-x64.exe`**: Per-user Windows installer (no administrator required, Start Menu shortcut, optional Desktop & Startup shortcuts, clean uninstaller preserving `%LOCALAPPDATA%\Lirikin\`).
- **`Lirikin-Portable-x64.zip`**: Extract to any folder and run `Lirikin.exe` (no Python installation required).
- **`Lirikin-Standalone-x64.exe`**: Single-file executable (extracts runtime to `%TEMP%` on launch).

Verify any downloaded file against `SHA256SUMS.txt`:
```powershell
Get-FileHash .\Lirikin-Setup-x64.exe -Algorithm SHA256
```

## Known Limitations
- Windows 11 runtime, multi-monitor, 125%–200% DPI scaling, and physical audio endpoint switching have not yet been verified on physical test hardware.
- WASAPI loopback captures all audio routed to the default Windows output device, not exclusively Spotify.
- Unsigned executables may trigger a Windows SmartScreen prompt on first launch.

## License & Corresponding Source (GPL-3.0 / LGPL-3.0)
- Combined application license: **GNU General Public License v3.0 (GPL-3.0)** (preserving original MIT notices in `LICENSES/MIT-ORIGINAL.txt`).
- All distributed packages include `LICENSE`, `THIRD_PARTY_NOTICES.txt`, and `LICENSES/`.
- Complete **Corresponding Source** is provided directly in this GitHub Release:
  - `Lirikin-Corresponding-Source-v1.0.0-rc.1.zip` (Lirikin source, tests, build scripts, and `requirements-lock.txt`)
  - `pyqt6-6.12.2.tar.gz`, `pykakasi-2.3.0.tar.gz`, `certifi-2026.11.20.tar.gz`, `pyinstaller-6.22.3.tar.gz`
  - `qtbase-everywhere-src-6.12.1.tar.xz`, `qtsvg-everywhere-src-6.12.1.tar.xz`, `qttranslations-everywhere-src-6.12.1.tar.xz`
