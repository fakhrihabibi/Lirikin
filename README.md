<p align="center">
  <img src="assets/branding/hero-banner.png" alt="Lirikin Hero Banner — Your music. Your lyrics. Your desktop." width="100%">
</p>

<p align="center">
  <strong>Your music. Your lyrics. Your desktop.</strong><br>
  A lightweight, local-first floating lyrics widget for Spotify on Windows.
</p>

<p align="center">
  <a href="docs/README.id.md">Bahasa Indonesia</a> •
  <a href="#download-and-installation">Download</a> •
  <a href="#features">Features</a> •
  <a href="#keyboard-shortcuts">Shortcuts</a> •
  <a href="#privacy-and-external-services">Privacy</a>
</p>

---

## Introduction

**Lirikin** is a compact, local-first floating desktop lyrics companion for **Spotify Desktop** and **Spotify Microsoft Store Edition**. It reads playback state directly from Windows GSMTC (*Global System Media Transport Controls*)—requiring no Spotify Developer API keys, no OAuth login, and no background browser.

> *Disclaimer: Lirikin is an independent open-source project and is not affiliated with, endorsed by, or sponsored by Spotify.*

---

## Download and Installation

Choose the distribution format that fits your workflow from the [GitHub Releases](https://github.com/fakhrihabibi/Lirikin/releases) page (when published):

| Package | Description |
|---|---|
| **`Lirikin-Setup-x64.exe`** | Standard per-user Windows installer (Start Menu shortcut, optional Desktop & Startup shortcuts, clean uninstaller; preserves `%LOCALAPPDATA%\Lirikin\`). |
| **`Lirikin-Portable-x64.zip`** | Extract to any folder and run `Lirikin.exe`. No Python installation required. |
| **`Lirikin-Standalone-x64.exe`** | Single-file executable. Convenient for quick trials (extracts runtime to `%TEMP%` on launch). |

Verify downloads against `SHA256SUMS.txt` included in the release. Unsigned executables may trigger a Windows SmartScreen prompt on first launch.

---

## Features

- **No Spotify API Key Required**: Event-driven Windows GSMTC integration for track metadata, playback state, seek, and album artwork.
- **Synchronized Lyrics & LRC Offsets**: Fetches `.lrc` lyrics from `lrclib.net`, supports `[offset:ms]` LRC tags, and allows per-song sync adjustments (`±0.2s`).
- **Offline Mode & Local Lyrics Import**: Import `.lrc` or `.txt` files per track (preserved separately from disposable cache) and enable **Offline Mode** to block all external network requests.
- **Japanese Romaji & Optional Translation**: Converts Japanese Kanji/Kana to Romaji locally (`pykakasi`, lazy-loaded on demand) and optionally translates lines asynchronously (`deep-translator`).
- **Adaptive Frosted Glass UI**: Subtle 2-color album ambient glow, optional `26x26px` 8-bit pixelated album cover, karaoke line progress fill, and DPI-aware Windows DWM blur.
- **Audio-Reactive Equalizer & Pixel Mascots**: Local WASAPI loopback FFT (`pyaudiowpatch` + `numpy`) drives a 3-bar equalizer and beat-reactive pixel mascots with automatic audio endpoint recovery.

---

## Application Screenshots

<p align="center">
  <img src="assets/branding/features-showcase.png" alt="Lirikin Feature Showcase — Compact 2-line demo, hover controls, Romaji/translation demo, and context menu" width="100%">
</p>

- **Compact 2-Line Mode** *(Demonstration)*: Paused 2-line layout with sleeping Cat mascot and original gradient cover.
- **Hover Media Controls** *(Demonstration)*: Playback controls (`|<`, `||`, `>|`) and Bunny mascot.
- **Romaji, Translation & Equalizer** *(Demonstration)*: 4-line karaoke highlight, Japanese Romaji, English translation, 3-bar audio FFT, and Fox mascot.
- **Customization & Offline Controls** *(Live Capture)*: Right-click context menu for presets, mascots, local `.lrc`/`.txt` import, and offline mode.

---

## Mascot Showcase

<p align="center">
  <img src="assets/branding/mascot-showcase.png" alt="Lirikin Procedural Pixel Mascots — Cat, Fox, and Bunny" width="90%">
</p>

Lirikin includes three procedural `12x12` pixel-art companions (**Cat**, **Fox**, **Bunny**, or **None**) with **Walk**, **Idle**, **Jump**, and **Sleep** states that react to playback and audio beats.

---

## System Requirements

- **Operating System**:
  - **Windows 10 22H2 (x64)**: Tested and verified (Build 19045).
  - **Windows 11 (x64)**: Target platform (compatible APIs used; runtime on Windows 11 not yet verified on a physical Windows 11 host).
- **Audio**: Windows WASAPI output device (for optional audio-reactive equalizer).
- **Media Player**: Spotify Desktop or Spotify Microsoft Store Edition.

---

## Quick Start

1. Launch **Lirikin** (`Lirikin.exe`).
2. Start playing a song in **Spotify**.
3. **Drag** anywhere on the widget to move it, or drag the **left/right edges** to resize.
4. **Right-click** the widget or system tray icon to customize layout, mascot, translation, or offline mode.

---

## Keyboard Shortcuts

| Shortcut / Action | Behavior |
|---|---|
| `Ctrl + Alt + L` | Show / Hide widget |
| `Ctrl + Alt + T` | Toggle Click-Through mode (displays a `CT` badge; also toggleable via System Tray) |
| `Ctrl + Alt + Up` / `Down` | Adjust per-song lyric sync offset (`+0.2s` / `-0.2s`) |
| Mouse Wheel (over lyrics) | Seek playback `+5s` / `-5s` |
| Double-Click Lyric Line | Jump playback to that line's timestamp |
| Click / Drag Progress Bar | Scrub playback position |

---

## Settings and Customization

<p align="center">
  <img src="assets/branding/settings-preview.png" alt="Lirikin Quick Context Menu and Customization Options" width="92%">
</p>

All preferences (`config.json`), disposable lyrics cache (`cache.json`), user-imported lyrics (`lyrics/user_lyrics.json`), and rotating logs (`logs/lirikin.log`) are stored locally under `%LOCALAPPDATA%\Lirikin\`. Settings can be exported, imported, or reset from **Settings & Cache**.

---

## Offline Mode

When **Offline Mode** is enabled from the context menu:
- Lirikin **blocks all outbound HTTP requests** (`lrclib.net` and online translation).
- Previously cached lyrics, Romaji, translations, and locally imported `.lrc`/`.txt` files continue to work normally.
- Note: Spotify's own offline playback requires Spotify's native client features.

---

## Privacy and External Services

- **No Telemetry or Accounts**: Zero analytics, crash telemetry, ads, or user accounts.
- **Local-Only Audio**: WASAPI loopback audio is processed strictly in RAM for FFT visualization; raw audio is never recorded, saved, or uploaded.
- **External Requests (when Offline Mode is OFF)**:
  - `lrclib.net`: Receives only track artist, title, and duration to look up synced `.lrc` lyrics.
  - Google Translate (via `deep-translator`): Optional line translation when translation is enabled.

---

## Architecture

Lirikin follows a lightweight layered architecture separating framework-independent core modules (`src/config.py`, `src/logger.py`, `src/lyrics_engine.py`, `src/media_session.py`, `src/audio_reactive.py`) from the PyQt6 presentation layer (`src/ui/*`, `src/mascot.py`) via `AppController` (`src/main.py`). See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the full diagram and boundaries.

---

## Technology Stack

- **Language & GUI**: Python 3.12, PyQt6
- **Windows Integration**: `winsdk` / `winrt-*` (GSMTC), `ctypes` (`dwmapi`, `user32` global hotkeys)
- **Audio DSP**: `PyAudioWPatch` (WASAPI loopback), `NumPy` (FFT)
- **Lyrics & NLP**: `requests` (`lrclib.net`), `pykakasi` (local Romaji), `deep-translator` (optional translation)
- **Packaging**: PyInstaller, Inno Setup 6

---

## Development Setup

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m src.main
```

Run tests and lint checks:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m ruff check --select E,F,W,B,I --ignore E501 src tests
```

For exact reproducible Windows x64 Python 3.12 dependency versions, see [requirements-lock.txt](requirements-lock.txt).

---

## Build Instructions

Build Portable ZIP (`--onedir`) and Standalone EXE (`--onefile`) into `dist\release\`:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build_release.ps1
```

Compile the Windows Installer (`Lirikin-Setup-x64.exe`) with Inno Setup 6:

```powershell
ISCC.exe scripts\Lirikin.iss
```

---

## Troubleshooting

- **Widget does not detect Spotify**: Ensure Spotify Desktop or Spotify Microsoft Store Edition is open and playing a track. Check `%LOCALAPPDATA%\Lirikin\logs\lirikin.log` for GSMTC session messages.
- **Global hotkeys not working**: Another application may already hold `Ctrl+Alt+L` or `Ctrl+Alt+T`. Lirikin displays a toast notification when a hotkey conflict occurs; use the System Tray icon as a fallback.
- **Equalizer not moving**: Verify an active Windows default audio output device is present. Lirikin automatically reconnects when the default audio endpoint changes.

---

## Known Limitations

- Windows WASAPI system loopback captures all audio routed to the default output device, not exclusively Spotify.
- Online translation uses unofficial Google Translate endpoints via `deep-translator` and may hit rate limits (`TooManyRequests`).
- Multi-monitor, 125%–200% DPI scaling, physical audio device switching, and Windows 11 runtime have not yet been verified on physical test hardware.

---

## Contributing

Contributions, bug reports, and pull requests are welcome. Please run the `unittest` suite and `ruff` checks before submitting changes.

---

## License and Acknowledgments

- Combined application license: **GNU General Public License v3.0 (GPL-3.0)** ([LICENSE](LICENSE)). Original Lirikin source code also preserves its original MIT permission notice ([LICENSES/MIT-ORIGINAL.txt](LICENSES/MIT-ORIGINAL.txt)).
- Third-party license texts and compliance details: [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt), [LICENSES/](LICENSES/), and [docs/LICENSE_COMPLIANCE.md](docs/LICENSE_COMPLIANCE.md).
- Lyrics data powered by [LRCLIB](https://lrclib.net/).
