import ctypes
import random
from ctypes import wintypes
from typing import Dict, Optional, Tuple

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import (
    QColor,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)

GLASS_RADIUS = 10
GLASS_BG = QColor(22, 25, 34, 155)
GLASS_BORDER_BASE = QColor(255, 255, 255, 32)
GLASS_SPECULAR = QColor(255, 255, 255, 75)
SPOTIFY_GREEN = QColor("#1DB954")
ROMAJI_TEXT = QColor("#38BDF8")

DWM_BB_ENABLE = 0x00000001
DWM_BB_BLURREGION = 0x00000002


class _DWM_BLURBEHIND(ctypes.Structure):
    _fields_ = [
        ("dwFlags", wintypes.DWORD),
        ("fEnable", wintypes.BOOL),
        ("hRgnBlur", wintypes.HRGN),
        ("fTransitionOnMaximized", wintypes.BOOL),
    ]


def apply_glass_blur(
    hwnd: int, header_h: int, width: int, height: int, dpr: float = 1.0
) -> None:
    try:
        scale = max(1.0, float(dpr))
        px_header = int(round(header_h * scale))
        px_w = int(round(width * scale))
        px_h = int(round(height * scale))
        px_rad = int(round(GLASS_RADIUS * 2 * scale))
        rgn = ctypes.windll.gdi32.CreateRoundRectRgn(
            0,
            px_header,
            px_w + 1,
            px_h + 1,
            px_rad,
            px_rad,
        )
        bb = _DWM_BLURBEHIND(
            dwFlags=DWM_BB_ENABLE | DWM_BB_BLURREGION,
            fEnable=True,
            hRgnBlur=rgn,
            fTransitionOnMaximized=False,
        )
        ctypes.windll.dwmapi.DwmEnableBlurBehindWindow(hwnd, ctypes.byref(bb))
        if rgn:
            ctypes.windll.gdi32.DeleteObject(rgn)
    except Exception:
        pass


def create_noise_pixmap(size: int = 64) -> QPixmap:
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    rng = random.Random(1337)
    for y in range(size):
        for x in range(size):
            v = 255 if rng.random() > 0.5 else 0
            a = rng.randint(4, 12)
            img.setPixelColor(x, y, QColor(v, v, v, a))
    return QPixmap.fromImage(img)


def extract_dominant_colors(img: QImage) -> Tuple[QColor, QColor]:
    if img.isNull():
        return SPOTIFY_GREEN, ROMAJI_TEXT
    small = img.scaled(
        16,
        16,
        Qt.AspectRatioMode.IgnoreAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    buckets: Dict[Tuple[int, int, int], int] = {}
    for y in range(small.height()):
        for x in range(small.width()):
            c = small.pixelColor(x, y)
            if c.alpha() < 128:
                continue
            r, g, b = c.red(), c.green(), c.blue()
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            if lum < 28 or lum > 235:
                continue
            key = (r // 32 * 32 + 16, g // 32 * 32 + 16, b // 32 * 32 + 16)
            buckets[key] = buckets.get(key, 0) + 1

    if not buckets:
        return SPOTIFY_GREEN, ROMAJI_TEXT
    ranked = sorted(buckets.items(), key=lambda kv: kv[1], reverse=True)
    c1_rgb = ranked[0][0]
    c1 = QColor(*c1_rgb)
    c2 = c1
    for rgb, _cnt in ranked[1:]:
        dist = (
            abs(rgb[0] - c1_rgb[0])
            + abs(rgb[1] - c1_rgb[1])
            + abs(rgb[2] - c1_rgb[2])
        )
        if dist >= 90:
            c2 = QColor(*rgb)
            break
    if c2 == c1:
        c2 = ROMAJI_TEXT if c1 != ROMAJI_TEXT else SPOTIFY_GREEN
    return c1, c2


def lerp_color(curr: QColor, target: QColor, factor: float = 0.12) -> QColor:
    r = int(round(curr.red() + (target.red() - curr.red()) * factor))
    g = int(round(curr.green() + (target.green() - curr.green()) * factor))
    b = int(round(curr.blue() + (target.blue() - curr.blue()) * factor))
    return QColor(max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)))


def create_pixelated_cover(img: QImage, size: int = 26) -> Optional[QPixmap]:
    if img.isNull():
        return None
    tiny = img.scaled(
        12,
        12,
        Qt.AspectRatioMode.IgnoreAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    blocky = tiny.scaled(
        size,
        size,
        Qt.AspectRatioMode.IgnoreAspectRatio,
        Qt.TransformationMode.FastTransformation,
    )
    return QPixmap.fromImage(blocky)


class FrostedCardCache:
    """Caches the static frosted glass card layer per size, glow colors, and DPI."""

    def __init__(self) -> None:
        self._key: Optional[Tuple[int, int, int, int, int, float]] = None
        self._pixmap: Optional[QPixmap] = None

    def invalidate(self) -> None:
        self._key = None
        self._pixmap = None

    def get_or_render(
        self,
        width: int,
        height: int,
        header_h: int,
        glow_1: QColor,
        glow_2: QColor,
        noise_pixmap: QPixmap,
        dpr: float = 1.0,
    ) -> QPixmap:
        scale = max(1.0, round(float(dpr), 2))
        key = (width, height, header_h, glow_1.rgb(), glow_2.rgb(), scale)
        if self._key == key and self._pixmap is not None:
            return self._pixmap

        pix = QPixmap(int(round(width * scale)), int(round(height * scale)))
        pix.setDevicePixelRatio(scale)
        pix.fill(Qt.GlobalColor.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        _render_frosted_card_uncached(p, width, height, header_h, glow_1, glow_2, noise_pixmap)
        p.end()
        self._key = key
        self._pixmap = pix
        return pix


def _render_frosted_card_uncached(
    painter: QPainter,
    width: int,
    height: int,
    header_h: int,
    glow_1: QColor,
    glow_2: QColor,
    noise_pixmap: QPixmap,
) -> None:
    card_rect = QRectF(0.5, header_h + 0.5, width - 1.0, height - header_h - 1.0)
    glass_path = QPainterPath()
    glass_path.addRoundedRect(card_rect, GLASS_RADIUS, GLASS_RADIUS)
    painter.fillPath(glass_path, GLASS_BG)

    painter.save()
    painter.setClipPath(glass_path)
    g1_color = QColor(glow_1.red(), glow_1.green(), glow_1.blue(), 46)
    g1 = QRadialGradient(
        width * 0.22,
        header_h + (height - header_h) * 0.35,
        max(width, height) * 0.55,
    )
    g1.setColorAt(0.0, g1_color)
    g1.setColorAt(1.0, QColor(0, 0, 0, 0))
    painter.fillRect(card_rect, g1)

    g2_color = QColor(glow_2.red(), glow_2.green(), glow_2.blue(), 44)
    g2 = QRadialGradient(
        width * 0.82,
        header_h + (height - header_h) * 0.72,
        max(width, height) * 0.50,
    )
    g2.setColorAt(0.0, g2_color)
    g2.setColorAt(1.0, QColor(0, 0, 0, 0))
    painter.fillRect(card_rect, g2)

    painter.drawTiledPixmap(card_rect.toRect(), noise_pixmap)
    painter.restore()

    painter.setPen(QPen(GLASS_BORDER_BASE, 1.0))
    painter.drawPath(glass_path)

    painter.setPen(QPen(GLASS_SPECULAR, 1.0))
    painter.drawLine(GLASS_RADIUS, header_h + 1, width - GLASS_RADIUS, header_h + 1)
    painter.drawLine(1, header_h + GLASS_RADIUS, 1, height - GLASS_RADIUS)


def paint_frosted_card(
    painter: QPainter,
    width: int,
    height: int,
    header_h: int,
    glow_1: QColor,
    glow_2: QColor,
    noise_pixmap: QPixmap,
    cache: Optional[FrostedCardCache] = None,
    dpr: float = 1.0,
) -> None:
    if cache is not None:
        pix = cache.get_or_render(width, height, header_h, glow_1, glow_2, noise_pixmap, dpr)
        painter.drawPixmap(0, 0, pix)
        return
    _render_frosted_card_uncached(painter, width, height, header_h, glow_1, glow_2, noise_pixmap)
