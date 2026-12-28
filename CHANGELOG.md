# Changelog

## [1.1.0] - 2026-12-28
### Added
- Offline Mode (`Offline Mode: ON/OFF`) blocking all external HTTP requests (`lrclib.net` and translation).
- Local `.lrc` / `.txt` lyrics import (`UserLyricsStore` in `%LOCALAPPDATA%\Lirikin\lyrics\user_lyrics.json`), preserved across disposable cache cleanups.
- LRC `[offset:ms]` metadata parsing in `parse_lrc()`.
- Rotating local diagnostic logs in `%LOCALAPPDATA%\Lirikin\logs\lirikin.log` (privacy-safe, no full lyrics or audio logged).
- Settings Export/Import, Reset Appearance, Clear Disposable Cache, and persistent window position/preset state.
- Win32 single-instance mutex guard, `[CT]` click-through indicator badge, and hotkey conflict toast feedback.
- Automated `unittest` regression suite (`28` tests in `tests/`), application icon (`assets/lirikin.ico`), release build script (`scripts/build_release.ps1`), and Inno Setup installer script (`scripts/Lirikin.iss`).

### Fixed
- Eliminated synchronous GUI-thread disk writes via debounced/bounded `DiskCache` (`0.16ms` submission latency vs `171.25ms` @ 500 songs).
- Moved `pykakasi` Romaji conversion off the GUI thread into the background lyrics worker with request generation IDs.
- Fixed 300-second timeline snap-back defect in `_compute_position()`, `captured_perf` ordering before thumbnail I/O, and premature `_optimistic_seek` reset.
- Added WinRT stream/reader `try...finally` cleanup in `_read_thumbnail_bytes()`.
- Added WASAPI loopback automatic endpoint-change detection and exponential backoff reconnect.
- Eliminated unconditional 33ms marquee repaint, added mascot `QPixmap` sprite caching, and added DPI-aware `FrostedCardCache`.
