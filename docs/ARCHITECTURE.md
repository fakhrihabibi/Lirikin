# Lirikin Architecture Overview

## Before (Phase 1) vs After (Phase 9)

### Before
- `AppController` (`src/main.py`) called `convert_song_romaji()` synchronously on the GUI thread, managed `QFileDialog`, and accessed `LirikinWidget._rows` directly.
- `DiskCache.set()` (`src/config.py`) serialized the entire unbounded `cache.json` synchronously on the caller/GUI thread.
- `LirikinWidget` (`src/ui/widget.py`) ran unconditional 33ms marquee repaints, uncached frosted card gradients, and uncached per-pixel `fillRect` mascot loops.
- `pykakasi.kakasi()` initialized eagerly at module import time.
- No rotating diagnostics logger (`except Exception: pass` everywhere).

### After (Phase 9)
```
+-------------------------------------------------------------------+
|                        Presentation Layer                         |
|  src/ui/widget.py (LirikinWidget, QFileDialog, FrostedCardCache)  |
|  src/ui/controls.py (Tray, Context Menu, GlobalHotkeyListener)    |
|  src/ui/glass_effects.py (DWM Blur + DPI-aware FrostedCardCache)  |
|  src/mascot.py (MascotController + bounded lru_cache QPixmap)     |
+---------------------------------+---------------------------------+
                                  | Qt Signals / Public Methods
                                  v
+-------------------------------------------------------------------+
|                      Application / Orchestration                  |
|  src/main.py (AppController, req_id guards, single-instance mutex)|
+--------+--------------------+--------------------+----------------+
         |                    |                    |
         v                    v                    v
+----------------+  +------------------+  +-------------------------+
| Lyrics & NLP   |  | Media & Timeline |  | Audio DSP               |
| lyrics_engine  |  | media_session    |  | audio_reactive          |
| (lazy pykakasi |  | (WinRT GSMTC +   |  | (WASAPI loopback +      |
|  thread-local  |  |  monotonic pos)  |  |  auto-reconnect FFT)    |
|  HTTP, offline)|  +--------+---------+  +------------+------------+
+--------+-------+           |                         |
         |                   v                         v
         |          +-----------------------------------------------+
         +--------->| Storage & Diagnostics (Framework-Independent) |
                    | src/config.py (Debounced/Bounded DiskCache,   |
                    |   UserLyricsStore, AppConfig)                 |
                    | src/logger.py (Rotating %LOCALAPPDATA% logs)  |
                    +-----------------------------------------------+
```

## Key Architectural Boundaries
- **Framework-Independent Core:** `src/config.py`, `src/logger.py`, `src/lyrics_engine.py`, `src/media_session.py`, and `src/audio_reactive.py` have **zero** `PyQt6` imports (enforced by `tests/test_architecture_and_controller.py`).
- **Non-Blocking GUI Thread:** Network I/O, `pykakasi` Romaji conversion, translation, and `DiskCache` disk writes all run off the GUI thread.
- **Explicit Resource Ownership:** WinRT streams (`try...finally`), WASAPI streams (reconnect loop + `finally`), single-instance Win32 mutex (`atexit`), and `DiskCache.flush()` on `aboutToQuit`.
