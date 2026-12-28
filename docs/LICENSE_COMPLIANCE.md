# Lirikin License Compliance & Distribution Audit (`v1.0.0-rc.1`)

## 1. Combined Application License
Per project owner authorization for public binary distribution, the combined **Lirikin** application is licensed under the **GNU General Public License v3.0 (GPL-3.0)** ([LICENSE](../LICENSE), [LICENSES/GPL-3.0.txt](../LICENSES/GPL-3.0.txt)).  
Original Lirikin source files also preserve their original **MIT License** copyright and permission notice ([LICENSES/MIT-ORIGINAL.txt](../LICENSES/MIT-ORIGINAL.txt)).

---

## 2. Complete License Compliance Matrix

| Component | Version | License | Category | Bundled in Binary? | License / Notice File |
|---|---|---|---|---|---|
| **Lirikin Source** | `1.0.0-rc.1` | GPL-3.0 (MIT preserved) | Copyleft | Yes | `LICENSE`, `LICENSES/MIT-ORIGINAL.txt` |
| **PyQt6** | `6.12.2` | GPL-3.0-only | Mandatory Source | Yes | `LICENSES/GPL-3.0.txt` |
| **PyQt6-Qt6 (Qt6 DLLs/Plugins)** | `6.12.1` | LGPL-3.0 | Mandatory Source | Yes | `LICENSES/LGPL-3.0.txt` |
| **PyQt6_sip** | `13.13.2` | BSD-2-Clause | Permissive | Yes | `LICENSES/PyQt6_sip-BSD-2-Clause.txt` |
| **pykakasi** | `2.3.0` | GPL-3.0-or-later | Mandatory Source | Yes | `LICENSES/GPL-3.0.txt` |
| **PyInstaller** | `6.22.3` | GPLv2+ w/ Exception | Bootloader | Bootloader | `LICENSES/PyInstaller-COPYING.txt` |
| **certifi** | `2026.11.20` | MPL-2.0 | Mandatory Source (MPL 3.2) | Yes | `LICENSES/MPL-2.0.txt` |
| **NumPy (+ OpenBLAS)** | `2.5.5` | BSD-3 / 0BSD / MIT / Zlib | Permissive | Yes | `LICENSES/NumPy-BSD-3-Clause.txt` |
| **PyAudioWPatch** | `0.2.12.9` | Apache-2.0 | Permissive | Yes | `LICENSES/PyAudioWPatch-Apache-2.0.txt` |
| **requests** | `2.34.2` | Apache-2.0 | Permissive + NOTICE | Yes | `LICENSES/Apache-2.0.txt`, `LICENSES/requests-NOTICE.txt` |
| **packaging** | `26.4` | Apache-2.0 OR BSD-2 | Permissive | Yes | `LICENSES/Apache-2.0.txt` |
| **winsdk / deep-translator / bs4 / etc.** | Various | MIT / BSD-3 / BSD-2 | Permissive | Yes | `LICENSES/winsdk-MIT.txt`, `THIRD_PARTY_NOTICES.txt` |
| **Python 3.12 Runtime & typing_ext.** | `3.12.10` | PSF-2.0 (+ OpenSSL Apache-2.0) | Permissive | Yes | `LICENSES/PSF-2.0.txt` |
| **Pillow / Ruff** | `13.0.0` / `0.17.8` | MIT-CMU / MIT | Dev/Design Only | **No** | N/A |

---

## 3. LGPLv3 Section 4 & Reverse-Engineering Compliance
- In `Lirikin-Portable-x64.zip` and `Lirikin-Setup-x64.exe` (`--onedir`), Qt6 libraries (`Qt6Core.dll`, `Qt6Gui.dll`, `Qt6Network.dll`, `Qt6Svg.dll`, `Qt6Widgets.dll`) are **dynamically linked shared libraries** in `_internal\PyQt6\Qt6\bin\`, allowing end users to replace or relink modified Qt6 DLLs.
- Neither `LICENSE` nor any distributed notice restricts reverse engineering for debugging modifications.
- All distributions (`Lirikin-Portable-x64.zip`, `Lirikin-Setup-x64.exe`, and `Lirikin-Standalone-x64.exe`) bundle `LICENSE`, `THIRD_PARTY_NOTICES.txt`, and `LICENSES/`.

---

## 4. Corresponding Source Resolution (GPLv3 Section 6(d) & LGPLv3 Section 4)
To satisfy **GPLv3 Section 6(d)** from the exact same download location (GitHub Releases) without committing large upstream archives to the main Git repository:

1. **Application Corresponding Source:** `Lirikin-Corresponding-Source-v1.0.0-rc.1.zip` (Lirikin source, tests, build scripts, assets, docs, `LICENSES/`, and `requirements-lock.txt`).
2. **Official Upstream Mandatory Source Archives (SHA-256 Verified & Uploaded as Release Assets):**
   - `pyqt6-6.12.2.tar.gz` (PyPI official sdist)
   - `pykakasi-2.3.0.tar.gz` (PyPI official sdist)
   - `certifi-2026.11.20.tar.gz` (PyPI official sdist)
   - `pyinstaller-6.22.3.tar.gz` (PyPI official sdist)
   - `qtbase-everywhere-src-6.12.1.tar.xz` (`download.qt.io` official Qt 6.12.1 submodule)
   - `qtsvg-everywhere-src-6.12.1.tar.xz` (`download.qt.io` official Qt 6.12.1 submodule)
   - `qttranslations-everywhere-src-6.12.1.tar.xz` (`download.qt.io` official Qt 6.12.1 submodule)

All release assets are verified in `SHA256SUMS.txt` and remain well below GitHub Releases' 2 GiB per-file limit.
