import ctypes
from typing import List, Optional, Tuple

from PyQt6.QtCore import (
    QEasingCurve,
    QPoint,
    QPropertyAnimation,
    QRect,
    Qt,
    QTimer,
    pyqtProperty,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QImage,
    QLinearGradient,
    QPainter,
    QPen,
    QPixmap,
)
from PyQt6.QtWidgets import QFileDialog, QSystemTrayIcon, QToolTip, QWidget

from src.config import SHARED_APP_CONFIG, AppConfig
from src.logger import get_logger
from src.lyrics_engine import DisplayRow
from src.mascot import MASCOT_OPTIONS, MascotController
from src.ui.controls import (
    BTN_GAP,
    BTN_SIZE,
    CONTROLS_CLEARANCE,
    CONTROLS_RIGHT_PAD,
    CONTROLS_WIDTH,
    HOTKEY_CLICK_THROUGH,
    HOTKEY_OFFSET_DOWN,
    HOTKEY_OFFSET_UP,
    HOTKEY_TOGGLE_VIS,
    SIZE_PRESETS,
    GlobalHotkeyListener,
    build_context_menu,
    build_tray_menu,
    create_control_button,
    create_tray_icon,
    fmt_mmss,
    is_startup_enabled,
    progress_bar_hitbox,
    progress_ratio_from_x,
    set_startup_enabled,
)
from src.ui.glass_effects import (
    ROMAJI_TEXT,
    SPOTIFY_GREEN,
    FrostedCardCache,
    apply_glass_blur,
    create_noise_pixmap,
    create_pixelated_cover,
    extract_dominant_colors,
    lerp_color,
    paint_frosted_card,
)

_LOG = get_logger("lirikin.widget")

TEXT_SHADOW = QColor(0, 0, 0, 175)
PROGRESS_TRACK = QColor(30, 34, 45, 190)
ACTIVE_TEXT = QColor("#FFFFFF")
DIM_TEXT = QColor("#CBD5E1")
ROMAJI_DIM_TEXT = QColor("#94A3B8")
TRANS_ACTIVE_TEXT = QColor("#A3E635")
TRANS_DIM_TEXT = QColor("#94A3B8")

MASCOT_HEADER_H = 30
MAX_CHARS = 64
HEIGHT_2_LINES = 58
HEIGHT_4_LINES = 102
MAIN_ROW_H = 21
SUB_ROW_H = 17
BORDER_PAD = 6
H_PADDING = 12
INDICATOR_SPACE = 16
MIN_WIDTH = 220
MAX_AUTO_WIDTH = 620
SCREEN_MARGIN = 12
RESIZE_EDGE_PX = 6
PIXEL_COVER_SIZE = 26
PIXEL_COVER_SPACE = 34

_EQ_FRAMES = ((3, 9, 5), (7, 4, 10), (10, 6, 3), (5, 10, 7), (8, 3, 9))
_EQ_PAUSED = (2, 2, 2)

GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020


def truncate_line(text: str, max_chars: int = MAX_CHARS) -> str:
    clean = " ".join(text.split())
    if len(clean) <= max_chars:
        return clean
    return clean[: max_chars - 3].rstrip() + "..."


class LirikinWidget(QWidget):
    mode_changed = pyqtSignal(int)
    reload_requested = pyqtSignal()
    translation_toggled = pyqtSignal(bool)
    target_lang_changed = pyqtSignal(str)
    prev_clicked = pyqtSignal()
    play_pause_clicked = pyqtSignal()
    next_clicked = pyqtSignal()
    seek_absolute_requested = pyqtSignal(float)
    seek_relative_requested = pyqtSignal(float)
    offset_adjusted = pyqtSignal(float)
    copy_lyric_requested = pyqtSignal()
    audio_reactive_toggled = pyqtSignal(bool)
    offline_mode_toggled = pyqtSignal(bool)
    import_lyrics_requested = pyqtSignal()
    import_lyrics_file_selected = pyqtSignal(str)
    clear_cache_requested = pyqtSignal()

    def __init__(self, config: Optional[AppConfig] = None) -> None:
        super().__init__()
        self._config = config if config is not None else SHARED_APP_CONFIG
        saved_preset = str(self._config.get("size_preset", "auto"))
        if saved_preset not in SIZE_PRESETS:
            saved_preset = "auto"

        saved_mascot = str(self._config.get("mascot", "cat"))
        if saved_mascot not in {code for _, code in MASCOT_OPTIONS}:
            saved_mascot = "cat"

        self._size_preset = saved_preset
        self._mascot_ctrl = MascotController(saved_mascot)
        self._audio_reactive = bool(self._config.get("audio_reactive", True))
        self._show_pixel_cover = bool(self._config.get("show_pixel_cover", True))
        self._offline_mode = bool(self._config.get("offline_mode", False))
        self._audio_available = False
        self._fft_bands: Tuple[float, float, float] = (0.0, 0.0, 0.0)
        self._line_progress = 0.0
        self._transition_progress = 1.0
        self._noise_pixmap = create_noise_pixmap(64)
        self._card_cache = FrostedCardCache()
        self._pixel_cover: Optional[QPixmap] = None
        self._glow_1 = QColor(SPOTIFY_GREEN)
        self._glow_2 = QColor(ROMAJI_TEXT)
        self._target_glow_1 = QColor(SPOTIFY_GREEN)
        self._target_glow_2 = QColor(ROMAJI_TEXT)

        saved_mw = self._config.get("manual_width", None)
        self._manual_width: Optional[int] = (
            int(saved_mw) if isinstance(saved_mw, (int, float)) else None
        )
        saved_mode = self._config.get("mode_lines", 2)
        self._mode_lines = 4 if saved_mode == 4 else 2
        self._show_translation = bool(self._config.get("show_translation", True))
        self._show_controls = bool(self._config.get("show_controls", True))
        self._is_hovered = False
        self._is_playing = False
        self._has_marquee_overflow = False
        self._progress = 0.0
        self._duration_sec = 0.0
        self._scrubbing = False
        self._seek_badge = ""
        self._toast_text = ""
        self._marquee_tick = 0
        self._eq_frame = 0
        self._anim_tick = 0
        self._target_lang = str(self._config.get("target_lang", "id"))
        self._rows: List[DisplayRow] = [
            DisplayRow("Waiting for Spotify...", "active"),
            DisplayRow("", "dim"),
        ]
        self._row_heights: List[int] = [MAIN_ROW_H, MAIN_ROW_H]
        self._row_rects: List[QRect] = []
        saved_x = self._config.get("pos_x", None)
        saved_y = self._config.get("pos_y", None)
        self._manually_moved = isinstance(saved_x, int) and isinstance(saved_y, int)
        self._click_through = False
        self._drag_offset: Optional[QPoint] = None
        self._resize_edge: Optional[str] = None
        self._resize_start_x = 0
        self._resize_start_geo = QRect()

        self._font = QFont("Consolas", 10, QFont.Weight.Bold)
        self._font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
        self._trans_font = QFont("Consolas", 9, QFont.Weight.Normal)
        self._trans_font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
        self._metrics = QFontMetrics(self._font)
        self._trans_metrics = QFontMetrics(self._trans_font)
        self._apply_preset_fonts()

        self._btn_font = QFont("Consolas", 8, QFont.Weight.Bold)
        self._btn_font.setStyleStrategy(QFont.StyleStrategy.NoAntialias)

        self.setWindowTitle("Lirikin")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMouseTracking(True)

        self._btn_prev = create_control_button(
            self, "|<", "Previous", self._btn_font, self.prev_clicked
        )
        self._btn_play = create_control_button(
            self, ">", "Play / Pause", self._btn_font, self.play_pause_clicked
        )
        self._btn_next = create_control_button(
            self, ">|", "Next", self._btn_font, self.next_clicked
        )

        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(33)
        self._anim_timer.timeout.connect(self._advance_animation)
        self._anim_timer.start()

        self._seek_badge_timer = QTimer(self)
        self._seek_badge_timer.setSingleShot(True)
        self._seek_badge_timer.setInterval(800)
        self._seek_badge_timer.timeout.connect(self._clear_seek_badge)

        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.setInterval(1000)
        self._toast_timer.timeout.connect(self._clear_toast)

        self._hotkey_listener = GlobalHotkeyListener(self)
        self._hotkey_listener.triggered.connect(self._on_global_hotkey)
        self._hotkey_listener.registration_failed.connect(self._on_hotkey_reg_failed)
        self._hotkey_listener.start()

        self._transition_anim = QPropertyAnimation(self, b"transitionProgress", self)
        self._transition_anim.setDuration(220)
        self._transition_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._tray = QSystemTrayIcon(create_tray_icon(), self)
        self._tray.setToolTip("Lirikin")
        self._tray.setContextMenu(build_tray_menu(self, self._font))
        self._tray.activated.connect(self._on_tray_activated)
        self._tray.show()

        self._recalculate_geometry()
        if self._manually_moved and isinstance(saved_x, int) and isinstance(saved_y, int):
            self.move(saved_x, saved_y)
            self._clamp_to_screen()
        self._update_controls_visibility()

    def _apply_preset_fonts(self) -> None:
        _, main_pt, sub_pt = SIZE_PRESETS[self._size_preset]
        self._font.setPointSizeF(main_pt)
        self._trans_font.setPointSizeF(sub_pt)
        self._metrics = QFontMetrics(self._font)
        self._trans_metrics = QFontMetrics(self._trans_font)

    @property
    def mode_lines(self) -> int:
        return self._mode_lines

    @property
    def show_translation(self) -> bool:
        return self._show_translation

    @property
    def show_controls(self) -> bool:
        return self._show_controls

    @property
    def target_lang(self) -> str:
        return self._target_lang

    @property
    def size_preset(self) -> str:
        return self._size_preset

    @property
    def has_manual_width(self) -> bool:
        return self._manual_width is not None

    @property
    def mascot(self) -> str:
        return self._mascot_ctrl.species

    @property
    def audio_reactive(self) -> bool:
        return self._audio_reactive

    @property
    def show_pixel_cover(self) -> bool:
        return self._show_pixel_cover

    @property
    def click_through(self) -> bool:
        return self._click_through

    @property
    def offline_mode(self) -> bool:
        return self._offline_mode

    @property
    def rows(self) -> List[DisplayRow]:
        return list(self._rows)

    @pyqtProperty(float)
    def transitionProgress(self) -> float:
        return self._transition_progress

    @transitionProgress.setter
    def transitionProgress(self, value: float) -> None:
        self._transition_progress = value
        self.update()

    def _header_height(self) -> int:
        return MASCOT_HEADER_H if self._mascot_ctrl.species != "none" else 0

    def set_album_art(self, thumb_bytes: Optional[bytes]) -> None:
        if not thumb_bytes:
            self._pixel_cover = None
            self._target_glow_1 = QColor(SPOTIFY_GREEN)
            self._target_glow_2 = QColor(ROMAJI_TEXT)
            self._recalculate_geometry()
            self.update()
            return

        img = QImage.fromData(thumb_bytes)
        if img.isNull():
            self._pixel_cover = None
            return

        c1, c2 = extract_dominant_colors(img)
        self._target_glow_1 = c1
        self._target_glow_2 = c2
        self._pixel_cover = create_pixelated_cover(img, PIXEL_COVER_SIZE)
        self._recalculate_geometry()
        self.update()

    def set_audio_bands(
        self, bands: Tuple[float, float, float], beat_hit: bool, available: bool
    ) -> None:
        self._audio_available = available
        self._fft_bands = bands
        if beat_hit:
            self._mascot_ctrl.trigger_beat(self._header_height(), self._is_playing)

    def set_line_progress(self, progress: float) -> None:
        clamped = max(0.0, min(1.0, progress))
        if abs(clamped - self._line_progress) < 0.008:
            return
        self._line_progress = clamped
        self.update()

    def trigger_mascot_jump(self) -> None:
        self._mascot_ctrl.trigger_jump(self._header_height())
        self.update()

    def _advance_animation(self) -> None:
        if not self.isVisible():
            return
        self._anim_tick += 1
        needs_repaint = False

        if self._is_playing and self._anim_tick % 5 == 0:
            self._eq_frame = (self._eq_frame + 1) % len(_EQ_FRAMES)
            needs_repaint = True
        elif self._is_playing and self._audio_reactive and self._audio_available:
            needs_repaint = True

        if (
            self._is_playing
            and self._has_marquee_overflow
            and (self._size_preset != "auto" or self._manual_width is not None)
        ):
            self._marquee_tick += 1
            needs_repaint = True

        if self._mascot_ctrl.tick(
            self._is_playing, self.width(), self._header_height(), self._anim_tick
        ):
            needs_repaint = True

        if self._glow_1 != self._target_glow_1 or self._glow_2 != self._target_glow_2:
            self._glow_1 = lerp_color(self._glow_1, self._target_glow_1)
            self._glow_2 = lerp_color(self._glow_2, self._target_glow_2)
            needs_repaint = True

        if needs_repaint:
            self.update()

    def set_playing_state(self, is_playing: bool) -> None:
        if is_playing == self._is_playing:
            return
        self._is_playing = is_playing
        self._btn_play.setText("||" if is_playing else ">")
        self.update()

    def _clear_seek_badge(self) -> None:
        self._seek_badge = ""
        self.update()

    def _show_seek_badge(self, text: str) -> None:
        self._seek_badge = text
        self._seek_badge_timer.start()
        self.update()

    def _clear_toast(self) -> None:
        self._toast_text = ""
        self.update()

    def show_toast(self, text: str, duration_ms: int = 1000) -> None:
        self._toast_text = text
        self._toast_timer.start(duration_ms)
        self.update()

    def set_playback_progress(self, position_sec: float, duration_sec: float) -> None:
        self._duration_sec = max(0.0, duration_sec)
        if self._scrubbing:
            return
        progress = position_sec / duration_sec if duration_sec > 0.0 else 0.0
        self.set_progress(progress)

    def set_progress(self, progress: float) -> None:
        clamped = max(0.0, min(1.0, progress))
        if abs(clamped - self._progress) < 0.002:
            return
        self._progress = clamped
        self.update()

    def set_lyrics_display(self, rows: List[DisplayRow]) -> None:
        max_len = 96 if self._size_preset != "auto" else MAX_CHARS
        truncated = [
            DisplayRow(truncate_line(r.text, max_len), r.role, r.timestamp) for r in rows
        ]
        while len(truncated) < self._mode_lines:
            truncated.append(DisplayRow("", "dim"))

        if truncated == self._rows:
            return

        old_active = next((r.text for r in self._rows if r.role == "active"), "")
        new_active = next((r.text for r in truncated if r.role == "active"), "")
        self._rows = truncated
        self._marquee_tick = 0
        self._recalculate_geometry()
        if new_active and new_active != old_active:
            self._transition_anim.stop()
            self._transition_anim.setStartValue(0.0)
            self._transition_anim.setEndValue(1.0)
            self._transition_anim.start()
        else:
            self.update()

    def switch_mode(self) -> None:
        self._mode_lines = 4 if self._mode_lines == 2 else 2
        self._config.set("mode_lines", self._mode_lines)
        self._recalculate_geometry()
        self.mode_changed.emit(self._mode_lines)
        self.update()

    def set_size_preset(self, preset: str) -> None:
        if preset not in SIZE_PRESETS:
            return
        self._size_preset = preset
        self._manual_width = None
        self._config.set("size_preset", preset)
        self._config.set("manual_width", None)
        self._apply_preset_fonts()
        self._recalculate_geometry()
        self._refresh_tray_menu()
        self.update()

    def set_mascot(self, mascot: str) -> None:
        if mascot not in {code for _, code in MASCOT_OPTIONS}:
            return
        self._mascot_ctrl.species = mascot
        self._config.set("mascot", mascot)
        self._recalculate_geometry()
        self._refresh_tray_menu()
        self.update()

    def toggle_translation(self) -> None:
        self._show_translation = not self._show_translation
        self._config.set("show_translation", self._show_translation)
        self.translation_toggled.emit(self._show_translation)
        self._refresh_tray_menu()

    def toggle_offline_mode(self) -> None:
        self._offline_mode = not self._offline_mode
        self._config.set("offline_mode", self._offline_mode)
        self.offline_mode_toggled.emit(self._offline_mode)
        self.show_toast("Offline Mode: ON" if self._offline_mode else "Offline Mode: OFF")
        self._refresh_tray_menu()

    def import_lyrics_dialog(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Import Local Lyrics",
            "",
            "Lyrics Files (*.lrc *.txt);;All Files (*)",
        )
        if path:
            self.import_lyrics_file_selected.emit(path)

    def export_settings_dialog(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Lirikin Settings", "lirikin-settings.json", "JSON Files (*.json)"
        )
        if path and self._config.export_to(path):
            self.show_toast("Settings Exported!")

    def import_settings_dialog(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Import Lirikin Settings", "", "JSON Files (*.json)"
        )
        if path and self._config.import_from(path):
            self.show_toast("Settings Imported (Restart to apply all)", 1800)

    def reset_appearance(self) -> None:
        self._config.reset_appearance()
        self._size_preset = "auto"
        self._manual_width = None
        self._mascot_ctrl.species = "cat"
        self._audio_reactive = True
        self._show_pixel_cover = True
        self._mode_lines = 2
        self._show_controls = True
        self._manually_moved = False
        self._apply_preset_fonts()
        self._recalculate_geometry()
        self._snap_to_bottom_right()
        self.audio_reactive_toggled.emit(True)
        self.mode_changed.emit(2)
        self._refresh_tray_menu()
        self.show_toast("Appearance Reset")
        self.update()

    def toggle_audio_reactive(self) -> None:
        self._audio_reactive = not self._audio_reactive
        self._config.set("audio_reactive", self._audio_reactive)
        self.audio_reactive_toggled.emit(self._audio_reactive)
        self.show_toast(
            "Audio Reactive: ON" if self._audio_reactive else "Audio Reactive: OFF"
        )
        self._refresh_tray_menu()

    def toggle_pixel_cover(self) -> None:
        self._show_pixel_cover = not self._show_pixel_cover
        self._config.set("show_pixel_cover", self._show_pixel_cover)
        self.show_toast(
            "Pixel Cover: ON" if self._show_pixel_cover else "Pixel Cover: OFF"
        )
        self._recalculate_geometry()
        self._refresh_tray_menu()
        self.update()

    def toggle_controls(self) -> None:
        self._show_controls = not self._show_controls
        self._update_controls_visibility()
        self._refresh_tray_menu()
        self.update()

    def toggle_visibility(self) -> None:
        if self.isVisible():
            self.hide()
        else:
            self.show()
            self.raise_()
        self._refresh_tray_menu()

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.toggle_visibility()

    def set_target_lang(self, lang_code: str) -> None:
        if lang_code == self._target_lang:
            return
        self._target_lang = lang_code
        self._config.set("target_lang", lang_code)
        self.target_lang_changed.emit(lang_code)
        self._refresh_tray_menu()

    def toggle_click_through(self) -> None:
        self._click_through = not self._click_through
        self._apply_win32_click_through(self._click_through)
        self.show_toast(
            "Click-Through: ON (Tray/Ctrl+Alt+T)"
            if self._click_through
            else "Click-Through: OFF"
        )
        self._refresh_tray_menu()
        self.update()

    def toggle_startup(self) -> None:
        enabled = not is_startup_enabled()
        set_startup_enabled(enabled)
        self.show_toast("Startup: ON" if enabled else "Startup: OFF")
        self._refresh_tray_menu()

    def reset_position(self) -> None:
        self._manually_moved = False
        self._config.set("pos_x", None)
        self._config.set("pos_y", None)
        self._snap_to_bottom_right()

    def _on_hotkey_reg_failed(self, failed_ids: list) -> None:
        _LOG.warning("Global hotkey registration conflict for IDs: %s", failed_ids)
        self.show_toast("Some hotkeys conflicted with another app", 2200)

    def _update_controls_visibility(self) -> None:
        visible = self._show_controls and self._is_hovered
        for btn in (self._btn_prev, self._btn_play, self._btn_next):
            btn.setVisible(visible)

    def _refresh_tray_menu(self) -> None:
        self._tray.setContextMenu(build_tray_menu(self, self._font))

    def _apply_win32_click_through(self, enabled: bool) -> None:
        hwnd = int(self.winId())
        user32 = ctypes.windll.user32
        ex_style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        if enabled:
            ex_style |= WS_EX_LAYERED | WS_EX_TRANSPARENT
        else:
            ex_style &= ~WS_EX_TRANSPARENT
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, ex_style)

    @staticmethod
    def _is_sub_role(role: str) -> bool:
        return role.startswith("translation") or role.startswith("romaji")

    def _compute_row_heights(self, text_w: int) -> List[int]:
        heights: List[int] = []
        allow_wrap = self._size_preset == "small" or self._manual_width is not None
        for row in self._rows:
            is_sub = self._is_sub_role(row.role)
            base_h = SUB_ROW_H if is_sub else MAIN_ROW_H
            if allow_wrap and row.text and text_w > 40:
                metrics = self._trans_metrics if is_sub else self._metrics
                bound = metrics.boundingRect(
                    QRect(0, 0, text_w, 200), Qt.TextFlag.TextWordWrap, row.text
                )
                line_h = metrics.lineSpacing()
                lines_count = min(2, max(1, (bound.height() + line_h - 1) // line_h))
                heights.append(max(base_h, lines_count * line_h + 2))
            else:
                heights.append(base_h)
        return heights

    def _recalculate_geometry(self) -> None:
        preset_width, _, _ = SIZE_PRESETS[self._size_preset]
        cover_space = (
            PIXEL_COVER_SPACE
            if (self._show_pixel_cover and self._pixel_cover is not None)
            else 0
        )
        if self._manual_width is not None:
            width = max(MIN_WIDTH, min(MAX_AUTO_WIDTH, self._manual_width))
        elif preset_width is not None:
            width = preset_width
        else:
            max_text_width = 0
            for row in self._rows:
                if row.text:
                    metrics = (
                        self._trans_metrics
                        if self._is_sub_role(row.role)
                        else self._metrics
                    )
                    w = metrics.horizontalAdvance(row.text)
                    if w > max_text_width:
                        max_text_width = w
            raw_w = (
                max_text_width
                + (BORDER_PAD * 2)
                + (H_PADDING * 2)
                + INDICATOR_SPACE
                + cover_space
            )
            width = max(MIN_WIDTH, min(MAX_AUTO_WIDTH, raw_w))

        text_w = max(
            40,
            width - (BORDER_PAD * 2) - (H_PADDING * 2) - INDICATOR_SPACE - cover_space,
        )
        self._has_marquee_overflow = any(
            r.text
            and r.role in ("active", "romaji_active", "translation_active")
            and (
                self._trans_metrics if self._is_sub_role(r.role) else self._metrics
            ).horizontalAdvance(r.text)
            > text_w
            for r in self._rows
        )
        self._row_heights = self._compute_row_heights(text_w)

        header_h = self._header_height()
        min_card_h = HEIGHT_4_LINES if self._mode_lines == 4 else HEIGHT_2_LINES
        needed_card_h = (BORDER_PAD * 2) + 8 + sum(self._row_heights)
        card_h = max(min_card_h, needed_card_h)
        total_h = header_h + card_h

        self.setMinimumSize(MIN_WIDTH, total_h)
        self.setMaximumSize(MAX_AUTO_WIDTH, total_h)
        self.resize(width, total_h)
        self._mascot_ctrl.clamp_x(self.width())
        self._layout_controls()
        if self.isVisible():
            apply_glass_blur(
                int(self.winId()),
                header_h,
                self.width(),
                self.height(),
                self.devicePixelRatioF(),
            )

        if not self._manually_moved:
            self._snap_to_bottom_right()
        else:
            self._clamp_to_screen()

    def _layout_controls(self) -> None:
        start_x = self.width() - CONTROLS_RIGHT_PAD - CONTROLS_WIDTH
        top_y = self._header_height() + 6
        for i, btn in enumerate((self._btn_prev, self._btn_play, self._btn_next)):
            btn.move(start_x + i * (BTN_SIZE + BTN_GAP), top_y)
        self._update_controls_visibility()

    def _current_screen(self):
        return self.screen() or QGuiApplication.screenAt(self.frameGeometry().center()) or QGuiApplication.primaryScreen()

    def _clamp_to_screen(self) -> None:
        screen = self._current_screen()
        if screen is None:
            return
        avail: QRect = screen.availableGeometry()
        nx = max(avail.left(), min(self.x(), avail.right() - self.width() + 1))
        ny = max(avail.top(), min(self.y(), avail.bottom() - self.height() + 1))
        if nx != self.x() or ny != self.y():
            self.move(nx, ny)

    def _snap_to_bottom_right(self) -> None:
        screen = self._current_screen()
        if screen is None:
            return
        avail: QRect = screen.availableGeometry()
        x = max(avail.left(), avail.right() - self.width() - SCREEN_MARGIN + 1)
        y = max(avail.top(), avail.bottom() - self.height() - SCREEN_MARGIN + 1)
        self.move(x, y)

    def _on_global_hotkey(self, hk_id: int) -> None:
        if hk_id == HOTKEY_TOGGLE_VIS:
            self.toggle_visibility()
        elif hk_id == HOTKEY_CLICK_THROUGH:
            self.toggle_click_through()
        elif hk_id == HOTKEY_OFFSET_UP:
            self.offset_adjusted.emit(0.2)
        elif hk_id == HOTKEY_OFFSET_DOWN:
            self.offset_adjusted.emit(-0.2)

    def unregister_hotkeys(self) -> None:
        self._hotkey_listener.stop()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not self._anim_timer.isActive():
            self._anim_timer.start()
        apply_glass_blur(
            int(self.winId()),
            self._header_height(),
            self.width(),
            self.height(),
            self.devicePixelRatioF(),
        )

    def hideEvent(self, event) -> None:
        if self._anim_timer.isActive():
            self._anim_timer.stop()
        super().hideEvent(event)

    def closeEvent(self, event) -> None:
        self.unregister_hotkeys()
        super().closeEvent(event)

    def enterEvent(self, event) -> None:
        self._is_hovered = True
        self._update_controls_visibility()
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._is_hovered = False
        self._update_controls_visibility()
        if self._resize_edge is None:
            self.unsetCursor()
        self.update()
        super().leaveEvent(event)

    def _hit_resize_edge(self, pos: QPoint) -> Optional[str]:
        if (
            pos.y() < self._header_height()
            or progress_bar_hitbox(self.width(), self.height()).contains(pos)
        ):
            return None
        if pos.x() <= RESIZE_EDGE_PX:
            return "left"
        if pos.x() >= self.width() - RESIZE_EDGE_PX:
            return "right"
        return None

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position().toPoint()
            if self._mascot_ctrl.rect(self._header_height()).contains(pos):
                self.trigger_mascot_jump()
                event.accept()
                return
            if (
                progress_bar_hitbox(self.width(), self.height()).contains(pos)
                and self._duration_sec > 0.0
            ):
                self._scrubbing = True
                ratio = progress_ratio_from_x(event.position().x(), self.width())
                self.set_progress(ratio)
                self.seek_absolute_requested.emit(ratio * self._duration_sec)
                event.accept()
                return
            edge = self._hit_resize_edge(pos)
            if edge is not None:
                self._resize_edge = edge
                self._resize_start_x = int(event.globalPosition().x())
                self._resize_start_geo = self.geometry()
                event.accept()
                return
            self._drag_offset = (
                event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            )
            event.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            menu = build_context_menu(self, self._font)
            menu.exec(event.globalPosition().toPoint())
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if self._scrubbing and (event.buttons() & Qt.MouseButton.LeftButton):
            ratio = progress_ratio_from_x(event.position().x(), self.width())
            self.set_progress(ratio)
            if self._duration_sec > 0.0:
                hover_sec = ratio * self._duration_sec
                QToolTip.showText(
                    event.globalPosition().toPoint(),
                    f"{fmt_mmss(hover_sec)} / {fmt_mmss(self._duration_sec)}",
                    self,
                )
            event.accept()
            return

        if self._resize_edge is not None and (
            event.buttons() & Qt.MouseButton.LeftButton
        ):
            dx = int(event.globalPosition().x()) - self._resize_start_x
            geo = self._resize_start_geo
            if self._resize_edge == "right":
                new_w = max(MIN_WIDTH, min(MAX_AUTO_WIDTH, geo.width() + dx))
                self._manual_width = new_w
                self._recalculate_geometry()
                self.move(geo.x(), self.y())
            else:
                new_w = max(MIN_WIDTH, min(MAX_AUTO_WIDTH, geo.width() - dx))
                new_x = geo.right() - new_w + 1
                self._manual_width = new_w
                self._manually_moved = True
                self._recalculate_geometry()
                self.move(new_x, geo.y())
            event.accept()
            return

        if self._drag_offset is not None and (
            event.buttons() & Qt.MouseButton.LeftButton
        ):
            self._manually_moved = True
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return

        pos = event.position().toPoint()
        if (
            progress_bar_hitbox(self.width(), self.height()).contains(pos)
            and self._duration_sec > 0.0
        ):
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            ratio = progress_ratio_from_x(event.position().x(), self.width())
            hover_sec = ratio * self._duration_sec
            QToolTip.showText(
                event.globalPosition().toPoint(),
                f"{fmt_mmss(hover_sec)} / {fmt_mmss(self._duration_sec)}",
                self,
            )
            return

        edge = self._hit_resize_edge(pos)
        if edge is not None:
            self.setCursor(Qt.CursorShape.SizeHorCursor)
        else:
            self.unsetCursor()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            if self._scrubbing:
                self._scrubbing = False
                if self._duration_sec > 0.0:
                    ratio = progress_ratio_from_x(event.position().x(), self.width())
                    self.set_progress(ratio)
                    self.seek_absolute_requested.emit(ratio * self._duration_sec)
            if self._drag_offset is not None and self._manually_moved:
                self._config.set("pos_x", self.x())
                self._config.set("pos_y", self.y())
            if self._resize_edge is not None and self._manual_width is not None:
                self._config.set("manual_width", self._manual_width)
            self._drag_offset = None
            self._resize_edge = None
            event.accept()

    def mouseDoubleClickEvent(self, event) -> None:
        if not self._click_through and event.button() == Qt.MouseButton.LeftButton:
            pos = event.position().toPoint()
            if progress_bar_hitbox(self.width(), self.height()).contains(
                pos
            ) or self._mascot_ctrl.rect(self._header_height()).contains(pos):
                return
            for idx, rect in enumerate(self._row_rects):
                if rect.contains(pos) and idx < len(self._rows):
                    ts = self._rows[idx].timestamp
                    if ts is not None:
                        self.seek_absolute_requested.emit(ts)
                        event.accept()
                        return
        super().mouseDoubleClickEvent(event)

    def wheelEvent(self, event) -> None:
        if (
            not self._click_through
            and event.position().y() >= self._header_height()
            and self._duration_sec > 0.0
        ):
            delta = event.angleDelta().y()
            if delta != 0:
                step = 5.0 if delta > 0 else -5.0
                self._show_seek_badge("+5s" if step > 0 else "-5s")
                self.seek_relative_requested.emit(step)
                event.accept()
                return
        super().wheelEvent(event)

    def _draw_equalizer(self, painter: QPainter, x: int, y: int) -> None:
        if not self._is_playing:
            heights = _EQ_PAUSED
        elif self._audio_reactive and self._audio_available:
            heights = tuple(
                max(2, min(10, 2 + int(round(band * 8.0))))
                for band in self._fft_bands
            )
        else:
            heights = _EQ_FRAMES[self._eq_frame]
        for i, bar_h in enumerate(heights):
            bar_x = x + i * 4
            bar_y = y + (10 - bar_h)
            painter.fillRect(bar_x, bar_y, 2, bar_h, SPOTIFY_GREEN)

    def _draw_karaoke_text(
        self,
        painter: QPainter,
        rect: QRect,
        text: str,
        full_w: int,
        progress: float,
        flags: Qt.AlignmentFlag,
    ) -> None:
        self._draw_text_with_shadow(painter, rect, ACTIVE_TEXT, text, flags)
        if progress <= 0.01 or full_w <= 0:
            return
        fill_w = min(rect.width(), int(round(full_w * progress)))
        if fill_w <= 0:
            return
        grad = QLinearGradient(rect.x(), 0, rect.x() + fill_w, 0)
        grad.setColorAt(0.0, SPOTIFY_GREEN)
        grad.setColorAt(0.85, QColor("#4ADE80"))
        grad.setColorAt(1.0, ACTIVE_TEXT)

        painter.save()
        painter.setClipRect(QRect(rect.x(), rect.y(), fill_w, rect.height()))
        painter.setPen(QPen(grad, 1.0))
        painter.drawText(rect, flags, text)
        painter.restore()

    def _draw_text_with_shadow(
        self,
        painter: QPainter,
        rect: QRect,
        color: QColor,
        text: str,
        flags: Qt.AlignmentFlag,
    ) -> None:
        painter.setPen(TEXT_SHADOW)
        painter.drawText(rect.translated(1, 1), flags, text)
        painter.setPen(color)
        painter.drawText(rect, flags, text)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, False)

        w = self.width()
        h = self.height()
        header_h = self._header_height()

        paint_frosted_card(
            painter,
            w,
            h,
            header_h,
            self._glow_1,
            self._glow_2,
            self._noise_pixmap,
            cache=self._card_cache,
            dpr=self.devicePixelRatioF(),
        )

        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        self._mascot_ctrl.paint(painter, header_h, self._anim_tick)

        bar_x = 10
        bar_w = max(20, w - 20)
        bar_y = h - 6
        painter.fillRect(bar_x, bar_y, bar_w, 3, PROGRESS_TRACK)
        fill_w = int(round(bar_w * self._progress))
        if fill_w > 0:
            painter.fillRect(bar_x, bar_y, fill_w, 3, SPOTIFY_GREEN)

        card_h = h - header_h
        total_rows_h = sum(self._row_heights)
        curr_y = header_h + max(BORDER_PAD, (card_h - 4 - total_rows_h) // 2)
        cover_visible = self._show_pixel_cover and self._pixel_cover is not None
        cover_space = PIXEL_COVER_SPACE if cover_visible else 0
        if cover_visible:
            cov_x = BORDER_PAD + H_PADDING
            cov_y = header_h + max(BORDER_PAD, (card_h - 4 - PIXEL_COVER_SIZE) // 2)
            painter.drawPixmap(cov_x, cov_y, self._pixel_cover)
            painter.setPen(QPen(QColor(255, 255, 255, 70), 1.0))
            painter.drawRect(cov_x, cov_y, PIXEL_COVER_SIZE - 1, PIXEL_COVER_SIZE - 1)

        text_x = BORDER_PAD + H_PADDING + INDICATOR_SPACE + cover_space
        base_text_w = w - text_x - BORDER_PAD - H_PADDING
        controls_visible = self._show_controls and self._is_hovered
        allow_wrap = self._size_preset == "small" or self._manual_width is not None
        self._row_rects = []

        slide_y = round((1.0 - self._transition_progress) * 6.0)
        row_opacity = 0.35 + (0.65 * self._transition_progress)

        for idx, row in enumerate(self._rows):
            row_h = self._row_heights[idx] if idx < len(self._row_heights) else MAIN_ROW_H
            text_w = (
                base_text_w - CONTROLS_CLEARANCE
                if idx == 0 and controls_visible
                else base_text_w
            )

            if row.role == "active":
                ind_x = BORDER_PAD + H_PADDING + cover_space
                ind_y = curr_y + (row_h - 10) // 2
                self._draw_equalizer(painter, ind_x, ind_y)
                painter.setFont(self._font)
                color = ACTIVE_TEXT
            elif row.role == "romaji_active":
                painter.setFont(self._trans_font)
                color = ROMAJI_TEXT
            elif row.role == "romaji_dim":
                painter.setFont(self._trans_font)
                color = ROMAJI_DIM_TEXT
            elif row.role == "translation_active":
                painter.setFont(self._trans_font)
                color = TRANS_ACTIVE_TEXT
            elif row.role == "translation_dim":
                painter.setFont(self._trans_font)
                color = TRANS_DIM_TEXT
            else:
                painter.setFont(self._font)
                color = DIM_TEXT

            row_rect = QRect(text_x, curr_y, max(0, text_w), row_h)
            self._row_rects.append(row_rect)

            if row.text and text_w > 0:
                painter.save()
                painter.setOpacity(row_opacity)
                anim_rect = row_rect.translated(0, slide_y)
                metrics = (
                    self._trans_metrics
                    if self._is_sub_role(row.role)
                    else self._metrics
                )
                full_w = metrics.horizontalAdvance(row.text)
                is_active_row = row.role in (
                    "active",
                    "romaji_active",
                    "translation_active",
                )
                use_marquee = (
                    (self._size_preset != "auto" or self._manual_width is not None)
                    and is_active_row
                    and full_w > text_w
                )

                if use_marquee:
                    overflow = full_w - text_w
                    scroll_ticks = max(1, int(overflow / 1.1))
                    pause_ticks = 30
                    cycle = pause_ticks + scroll_ticks + pause_ticks
                    pos_in_cycle = self._marquee_tick % cycle
                    if pos_in_cycle <= pause_ticks:
                        dx = 0
                    elif pos_in_cycle >= pause_ticks + scroll_ticks:
                        dx = overflow
                    else:
                        dx = int((pos_in_cycle - pause_ticks) * 1.1)

                    painter.save()
                    painter.setClipRect(row_rect)
                    draw_rect = QRect(
                        anim_rect.x() - dx,
                        anim_rect.y(),
                        full_w + 8,
                        anim_rect.height(),
                    )
                    if row.role == "active":
                        self._draw_karaoke_text(
                            painter,
                            draw_rect,
                            row.text,
                            full_w,
                            self._line_progress,
                            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                        )
                    else:
                        self._draw_text_with_shadow(
                            painter,
                            draw_rect,
                            color,
                            row.text,
                            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                        )
                    painter.restore()
                elif allow_wrap:
                    self._draw_text_with_shadow(
                        painter,
                        anim_rect,
                        color,
                        row.text,
                        Qt.AlignmentFlag.AlignLeft
                        | Qt.AlignmentFlag.AlignVCenter
                        | Qt.TextFlag.TextWordWrap,
                    )
                else:
                    elided = metrics.elidedText(
                        row.text, Qt.TextElideMode.ElideRight, text_w
                    )
                    if row.role == "active":
                        elided_w = metrics.horizontalAdvance(elided)
                        self._draw_karaoke_text(
                            painter,
                            anim_rect,
                            elided,
                            elided_w,
                            self._line_progress,
                            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                        )
                    else:
                        self._draw_text_with_shadow(
                            painter,
                            anim_rect,
                            color,
                            elided,
                            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                        )
                painter.restore()

            curr_y += row_h

        if self._seek_badge:
            badge_rect = QRect(w - 46, header_h + 6, 36, 16)
            painter.fillRect(badge_rect, QColor(15, 23, 42, 210))
            painter.setFont(self._btn_font)
            self._draw_text_with_shadow(
                painter,
                badge_rect,
                SPOTIFY_GREEN,
                self._seek_badge,
                Qt.AlignmentFlag.AlignCenter,
            )

        if self._toast_text:
            painter.setFont(self._btn_font)
            toast_w = min(w - 16, self._metrics.horizontalAdvance(self._toast_text) + 18)
            toast_rect = QRect((w - toast_w) // 2, header_h + 6, toast_w, 18)
            painter.fillRect(toast_rect, QColor(15, 23, 42, 230))
            painter.setPen(QPen(SPOTIFY_GREEN, 1.0))
            painter.drawRect(toast_rect.adjusted(0, 0, -1, -1))
            self._draw_text_with_shadow(
                painter,
                toast_rect,
                ACTIVE_TEXT,
                self._toast_text,
                Qt.AlignmentFlag.AlignCenter,
            )

        if self._click_through:
            ct_rect = QRect(w - 26, header_h + 4, 20, 13)
            painter.fillRect(ct_rect, QColor(15, 23, 42, 180))
            painter.setFont(self._btn_font)
            self._draw_text_with_shadow(
                painter, ct_rect, ROMAJI_TEXT, "CT", Qt.AlignmentFlag.AlignCenter
            )

        painter.end()
