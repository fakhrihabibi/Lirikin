"""Reproducible generator for Lirikin GitHub branding assets.

Uses actual screenshots in assets/screenshots/ and procedural mascot data from src/mascot.py.
Requires Pillow (design-only dependency in .venv).
"""

import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from PyQt6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Ensure QColor in src.mascot works cleanly
_QT_APP = QApplication.instance() or QApplication([])
from src.mascot import _FRAMES, _PALETTES  # noqa: E402

BG = (13, 17, 23, 255)        # #0D1117
SURFACE = (22, 27, 34, 255)   # #161B22
BORDER = (48, 54, 61, 255)    # #30363D
TEXT_PRI = (230, 237, 243, 255)  # #E6EDF3
TEXT_SEC = (139, 148, 158, 255)  # #8B949E
TEXT_SEC_BRIGHT = (182, 190, 200, 255)  # #B6BEC8 (higher contrast for settings)
ACCENT = (63, 185, 80, 255)   # #3FB950

SCREENSHOTS = ROOT / "assets" / "screenshots"
OUT_DIR = ROOT / "assets" / "branding"


def _font(name: str, size: int) -> ImageFont.FreeTypeFont:
    candidates = [
        Path(r"C:\Windows\Fonts") / name,
        Path(r"C:\Windows\Fonts\segoeui.ttf"),
        Path(r"C:\Windows\Fonts\consola.ttf"),
    ]
    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def _create_base(w: int, h: int, glow_center=(0.75, 0.45)) -> Image.Image:
    img = Image.new("RGBA", (w, h), BG)
    # Subtle restrained green ambient glow
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gx, gy = int(w * glow_center[0]), int(h * glow_center[1])
    max_r = int(max(w, h) * 0.48)
    gd = ImageDraw.Draw(glow)
    steps = 28
    for i in range(steps, 0, -1):
        r = int(max_r * (i / steps))
        alpha = int(16 * (1.0 - i / steps) ** 1.6)
        gd.ellipse((gx - r, gy - r, gx + r, gy + r), fill=(63, 185, 80, alpha))
    img = Image.alpha_composite(img, glow)

    # Subtle deterministic grain
    rng = random.Random(1337)
    grain = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    px = grain.load()
    for y in range(128):
        for x in range(128):
            v = 255 if rng.random() > 0.5 else 0
            px[x, y] = (v, v, v, rng.randint(2, 6))
    tiled = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    for ty in range(0, h, 128):
        for tx in range(0, w, 128):
            tiled.paste(grain, (tx, ty))
    return Image.alpha_composite(img, tiled)


def _draw_card(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], radius: int = 14) -> None:
    draw.rounded_rectangle(box, radius=radius, fill=SURFACE, outline=BORDER, width=1)


def _paste_scaled(canvas: Image.Image, img_path: Path, xy: tuple[int, int], scale: float, nearest: bool = True) -> tuple[int, int]:
    src = Image.open(img_path).convert("RGBA")
    nw, nh = int(round(src.width * scale)), int(round(src.height * scale))
    resample = Image.Resampling.NEAREST if nearest else Image.Resampling.LANCZOS
    resized = src.resize((nw, nh), resample=resample)
    canvas.alpha_composite(resized, dest=xy)
    return nw, nh


def _render_mascot_pil(species: str, state: str = "idle", frame_idx: int = 0, scale: int = 10) -> Image.Image:
    palette = _PALETTES[species]
    grid = _FRAMES[species][state][frame_idx % len(_FRAMES[species][state])]
    rows = len(grid)
    cols = len(grid[0]) if grid else 12
    img = Image.new("RGBA", (cols * scale, rows * scale), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for r_i, row_str in enumerate(grid):
        for c_i, ch in enumerate(row_str):
            qc = palette.get(ch)
            if qc is not None:
                rgba = (qc.red(), qc.green(), qc.blue(), 255)
                d.rectangle((c_i * scale, r_i * scale, (c_i + 1) * scale - 1, (r_i + 1) * scale - 1), fill=rgba)
    return img


def build_hero_banner() -> Path:
    w, h = 1600, 900
    canvas = _create_base(w, h, glow_center=(0.68, 0.50))
    draw = ImageDraw.Draw(canvas)

    # Logo
    ico = Image.open(ROOT / "assets" / "lirikin.ico").convert("RGBA").resize((88, 88), Image.Resampling.NEAREST)
    canvas.alpha_composite(ico, dest=(80, 195))

    f_title = _font("segoeuib.ttf", 76)
    f_tag = _font("segoeuib.ttf", 29)
    f_desc = _font("segoeui.ttf", 25)
    f_pill = _font("consola.ttf", 18)
    f_cap = _font("consola.ttf", 16)

    draw.text((188, 196), "Lirikin", font=f_title, fill=TEXT_PRI)
    draw.text((80, 314), "Your music. Your lyrics. Your desktop.", font=f_tag, fill=ACCENT)
    draw.text((80, 374), "A lightweight floating lyrics companion\nfor your Windows desktop.", font=f_desc, fill=TEXT_SEC_BRIGHT, spacing=8)

    # Minimal pills (aligned with actual tested OS status)
    px = 80
    for label in ("Local-First", "Windows 10 x64", "No API Key"):
        tw = int(draw.textlength(label, font=f_pill))
        pw = tw + 26
        draw.rounded_rectangle((px, 484, px + pw, 522), radius=8, fill=SURFACE, outline=BORDER, width=1)
        draw.text((px + 13, 492), label, font=f_pill, fill=TEXT_PRI)
        px += pw + 12

    # Right showcase card with larger Fox demo screenshot (2.25x)
    card_x, card_y, card_w, card_h = 630, 130, 890, 635
    _draw_card(draw, (card_x, card_y, card_x + card_w, card_y + card_h), radius=16)
    shot_w, shot_h = _paste_scaled(canvas, SCREENSHOTS / "demo-romaji-translation-4line-fox.png", (card_x + 38, card_y + 44), 2.25, nearest=True)
    draw.text((card_x + 38, card_y + 44 + shot_h + 30), "DEMONSTRATION  |  4-Line Synced Lyrics, Romaji, Translation & Fox Mascot", font=f_cap, fill=TEXT_SEC_BRIGHT)

    out = OUT_DIR / "hero-banner.png"
    canvas.save(out, optimize=True)
    return out


def build_social_preview() -> Path:
    w, h = 1280, 640
    canvas = _create_base(w, h, glow_center=(0.72, 0.50))
    draw = ImageDraw.Draw(canvas)

    ico = Image.open(ROOT / "assets" / "lirikin.ico").convert("RGBA").resize((72, 72), Image.Resampling.NEAREST)
    canvas.alpha_composite(ico, dest=(76, 150))

    f_title = _font("segoeuib.ttf", 64)
    f_tag = _font("segoeuib.ttf", 26)
    f_desc = _font("segoeui.ttf", 21)
    f_cap = _font("consola.ttf", 14)

    draw.text((166, 148), "Lirikin", font=f_title, fill=TEXT_PRI)
    draw.text((76, 250), "Your music. Your lyrics.\nYour desktop.", font=f_tag, fill=ACCENT, spacing=8)
    draw.text((76, 355), "Synced lyrics, Romaji, translations,\nand audio-reactive pixel mascots.", font=f_desc, fill=TEXT_SEC, spacing=8)

    card_x, card_y, card_w, card_h = 540, 96, 664, 448
    _draw_card(draw, (card_x, card_y, card_x + card_w, card_y + card_h), radius=14)
    _, shot_h = _paste_scaled(canvas, SCREENSHOTS / "demo-romaji-translation-4line-fox.png", (card_x + 36, card_y + 34), 1.63, nearest=False)
    draw.text((card_x + 36, card_y + 34 + shot_h + 20), "Demo: 4-Line Lyrics + Romaji + Translation", font=f_cap, fill=TEXT_SEC)

    out = OUT_DIR / "social-preview.png"
    canvas.save(out, optimize=True)
    return out


def build_features_showcase() -> Path:
    w, h = 1600, 1000
    canvas = _create_base(w, h, glow_center=(0.50, 0.50))
    draw = ImageDraw.Draw(canvas)

    f_head = _font("segoeuib.ttf", 40)
    f_sub = _font("segoeui.ttf", 20)
    f_card_t = _font("segoeuib.ttf", 24)
    f_card_d = _font("segoeui.ttf", 18)

    draw.text((80, 48), "Feature Showcase", font=f_head, fill=TEXT_PRI)
    draw.text((80, 102), "Designed to stay lightweight, readable, and unobtrusive on your Windows desktop.", font=f_sub, fill=TEXT_SEC)

    cards = [
        (80, 160, 700, 360, "Compact 2-Line Mode", "Demonstration — 2-line floating widget with sleeping Cat mascot", "demo-2line-cat.png", 1.80, True),
        (820, 160, 700, 360, "Hover Media Controls", "Demonstration — Playback controls, Bunny mascot & progress scrub", "demo-hover-controls-bunny.png", 1.68, True),
        (80, 560, 700, 380, "Romaji, Translation & Equalizer", "Demonstration — Karaoke highlight, Romaji & 3-bar audio FFT", "demo-romaji-translation-4line-fox.png", 1.25, False),
        (820, 560, 700, 380, "Customization & Offline Controls", "Live Capture — Presets, mascots, local import & offline toggle", "settings-context-menu.png", 0.66, False),
    ]

    for cx, cy, cw, ch, title, desc, fname, scale, near in cards:
        _draw_card(draw, (cx, cy, cx + cw, cy + ch), radius=14)
        draw.text((cx + 28, cy + 22), title, font=f_card_t, fill=TEXT_PRI)
        draw.text((cx + 28, cy + 56), desc, font=f_card_d, fill=TEXT_SEC)

        src = Image.open(SCREENSHOTS / fname).convert("RGBA")
        nw, nh = int(round(src.width * scale)), int(round(src.height * scale))
        sx = cx + (cw - nw) // 2
        sy = cy + 96 + ((ch - 110 - nh) // 2)
        resample = Image.Resampling.NEAREST if near else Image.Resampling.LANCZOS
        canvas.alpha_composite(src.resize((nw, nh), resample=resample), dest=(sx, sy))

    out = OUT_DIR / "features-showcase.png"
    canvas.save(out, optimize=True)
    return out


def build_mascot_showcase() -> Path:
    w, h = 1200, 600
    canvas = _create_base(w, h, glow_center=(0.50, 0.52))
    draw = ImageDraw.Draw(canvas)

    f_head = _font("segoeuib.ttf", 38)
    f_sub = _font("segoeui.ttf", 19)
    f_name = _font("segoeuib.ttf", 26)
    f_cap = _font("consola.ttf", 16)

    draw.text((70, 44), "Procedural Pixel Mascots", font=f_head, fill=TEXT_PRI)
    draw.text((70, 94), "Beat-reactive desktop companions rendered directly from Lirikin's pixel-art sprites.", font=f_sub, fill=TEXT_SEC)

    specs = [
        ("Cat", "cat", "idle", 0, "Walk / Idle / Jump / Sleep"),
        ("Fox", "fox", "walk", 0, "Walk / Idle / Jump / Sleep"),
        ("Bunny", "bunny", "idle", 0, "Walk / Idle / Jump / Sleep"),
    ]
    card_w, card_h = 330, 360
    start_x = 70
    gap = 35
    for idx, (label, key, state, frame, sub) in enumerate(specs):
        cx = start_x + idx * (card_w + gap)
        cy = 165
        _draw_card(draw, (cx, cy, cx + card_w, cy + card_h), radius=14)
        sprite = _render_mascot_pil(key, state=state, frame_idx=frame, scale=12)
        sx = cx + (card_w - sprite.width) // 2
        sy = cy + 65
        canvas.alpha_composite(sprite, dest=(sx, sy))
        tw = int(draw.textlength(label, font=f_name))
        draw.text((cx + (card_w - tw) // 2, cy + 245), label, font=f_name, fill=TEXT_PRI)
        sw = int(draw.textlength(sub, font=f_cap))
        draw.text((cx + (card_w - sw) // 2, cy + 288), sub, font=f_cap, fill=TEXT_SEC)

    out = OUT_DIR / "mascot-showcase.png"
    canvas.save(out, optimize=True)
    return out


def build_settings_preview() -> Path:
    w, h = 1100, 560
    canvas = _create_base(w, h, glow_center=(0.22, 0.50))
    draw = ImageDraw.Draw(canvas)

    f_head = _font("segoeuib.ttf", 34)
    f_sub = _font("segoeui.ttf", 18)
    f_item = _font("segoeuib.ttf", 20)
    f_desc = _font("segoeui.ttf", 17)

    _draw_card(draw, (48, 48, 376, 512), radius=14)
    _paste_scaled(canvas, SCREENSHOTS / "settings-context-menu.png", (76, 72), 1.0, nearest=True)

    rx = 420
    draw.text((rx, 56), "Quick Context Menu", font=f_head, fill=TEXT_PRI)
    draw.text((rx, 102), "Right-click anywhere on the widget or system tray icon.", font=f_sub, fill=TEXT_SEC_BRIGHT)

    bullets = [
        ("Layout & Size Presets", "Switch between 2-line and 4-line modes, Auto, Small, Medium, or Large."),
        ("Language & Transliteration", "Toggle translations (ID / EN / Original) with automatic Japanese Romaji."),
        ("Audio Reactive & Mascots", "Enable WASAPI 3-bar equalizer, pixelated cover art, and Cat/Fox/Bunny."),
        ("Offline Mode & Local Import", "Block external requests and import local .lrc or .txt lyrics per track."),
        ("Settings & Cache Tools", "Export/import preferences, reset appearance, or clear disposable cache."),
    ]
    by = 160
    for title, desc in bullets:
        draw.ellipse((rx, by + 8, rx + 8, by + 16), fill=ACCENT)
        draw.text((rx + 22, by), title, font=f_item, fill=TEXT_PRI)
        draw.text((rx + 22, by + 28), desc, font=f_desc, fill=TEXT_SEC_BRIGHT)
        by += 70

    out = OUT_DIR / "settings-preview.png"
    canvas.save(out, optimize=True)
    return out


def build_contact_sheet(paths: list[Path], out_path: Path) -> None:
    cols = 2
    thumb_w, thumb_h = 760, 440
    pad = 30
    rows = (len(paths) + 1) // 2
    sheet = Image.new("RGBA", (cols * thumb_w + (cols + 1) * pad, rows * (thumb_h + 40) + pad), BG)
    draw = ImageDraw.Draw(sheet)
    f = _font("consolab.ttf", 18)

    for idx, p in enumerate(paths):
        r, c = divmod(idx, cols)
        x = pad + c * (thumb_w + pad)
        y = pad + r * (thumb_h + 40)
        im = Image.open(p).convert("RGBA")
        im.thumbnail((thumb_w, thumb_h), Image.Resampling.LANCZOS)
        sheet.alpha_composite(im, dest=(x, y))
        draw.rectangle((x, y, x + im.width - 1, y + im.height - 1), outline=BORDER, width=1)
        draw.text((x, y + im.height + 8), f"{p.name} ({Image.open(p).size[0]}x{Image.open(p).size[1]})", font=f, fill=TEXT_PRI)

    sheet.save(out_path, optimize=True)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    generated = [
        build_hero_banner(),
        build_social_preview(),
        build_features_showcase(),
        build_mascot_showcase(),
        build_settings_preview(),
    ]
    scratch = Path(r"C:\Users\User\.gemini\antigravity\brain\8bb59e98-4b57-4952-9bb9-e1c2eb87f99d\scratch\branding-contact-sheet-v2.png")
    scratch.parent.mkdir(parents=True, exist_ok=True)
    build_contact_sheet(generated, scratch)
    for p in generated:
        im = Image.open(p)
        print(f"{p.relative_to(ROOT)} -> {im.size[0]}x{im.size[1]}, {p.stat().st_size} bytes")


if __name__ == "__main__":
    main()
