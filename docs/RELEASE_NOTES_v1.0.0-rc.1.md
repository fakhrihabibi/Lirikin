# Lirikin v1.0.0-rc.1 Release Notes

**Release Type:** Release Candidate (`v1.0.0-rc.1`)  
**Target Platform:** Windows 10 22H2 (x64, verified) / Windows 11 (x64, unverified on physical Win11 hardware)

## Highlights
- Local-first floating lyrics widget for Spotify Desktop & Spotify Microsoft Store Edition (zero Spotify API key required).
- Synchronized `.lrc` lyrics with `[offset:ms]` support, per-song sync adjustment, Japanese Romaji (`pykakasi`, lazy-loaded), and optional translation (`deep-translator`).
- **Offline Mode** blocking all outbound HTTP requests + **Local `.lrc` / `.txt` Lyrics Import** stored separately from disposable cache.
- Debounced, bounded `DiskCache` (`0.16ms` GUI submission latency), request generation IDs to prevent stale async updates, and monotonic timeline extrapolation past 300s.
- Automatic WASAPI loopback endpoint recovery and rotating local diagnostics logs in `%LOCALAPPDATA%\Lirikin\logs\`.

## Artifacts & SHA-256 Checksums
| Artifact | Size (Bytes) | SHA-256 |
|---|---|---|
| `Lirikin-Setup-x64.exe` | `43,624,148` | `1f2f82a994fe458640b03b6dea0cd2fb071aa85dd18229884af8ee409d05d82f` |
| `Lirikin-Portable-x64.zip` | `63,201,170` | `3e1a27afdeb92a955ee2a446741547efc12d19d44018c5fd94f5e7bd1c9a1330` |
| `Lirikin-Standalone-x64.exe` | `62,932,950` | `9160539e82086c3d8f318664720be6090588b521aa14270150937dd5e57020db` |

## Licensing Notice
Compiled binaries bundle `PyQt6` and `pykakasi` (GPLv3). Public redistribution of compiled binaries requires full GPLv3 compliance (or a commercial PyQt6 license); see `THIRD_PARTY_NOTICES.txt`.
