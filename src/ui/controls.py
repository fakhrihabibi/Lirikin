import ctypes
import os
import sys
import threading
import winreg
from ctypes import wintypes
from typing import Dict, List, Optional, Tuple

from PyQt6.QtCore import QObject, QRect, Qt, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import QApplication, QMenu, QPushButton, QWidget

from src.mascot import MASCOT_OPTIONS

BTN_SIZE = 18
BTN_GAP = 2
CONTROLS_WIDTH = (BTN_SIZE * 3) + (BTN_GAP * 2)
CONTROLS_RIGHT_PAD = 8
CONTROLS_CLEARANCE = CONTROLS_WIDTH + 8

WM_HOTKEY = 0x0312
WM_QUIT = 0x0012
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_NOREPEAT = 0x4000
VK_L = 0x4C
VK_T = 0x54
VK_UP = 0x26
VK_DOWN = 0x28

HOTKEY_TOGGLE_VIS = 1
HOTKEY_CLICK_THROUGH = 2
HOTKEY_OFFSET_UP = 3
HOTKEY_OFFSET_DOWN = 4

STARTUP_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
STARTUP_VALUE_NAME = "Lirikin"

LANG_OPTIONS = [
    ("Indonesian (id)", "id"),
    ("English (en)", "en"),
    ("Romaji / Original", "original"),
]

SIZE_PRESETS: Dict[str, Tuple[Optional[int], float, float]] = {
    "auto": (None, 10.0, 8.5),
    "small": (320, 9.0, 8.0),
    "medium": (440, 10.0, 8.5),
    "large": (560, 11.5, 9.5),
}

SIZE_PRESET_OPTIONS: List[Tuple[str, str]] = [
    ("Auto (Flexible)", "auto"),
    ("Small (320px)", "small"),
    ("Medium (440px)", "medium"),
    ("Large (560px)", "large"),
]

_BTN_STYLE = """
QPushButton {
    background-color: rgba(30, 34, 45, 200);
    color: #FFFFFF;
    border: 1px solid rgba(255, 255, 255, 75);
    border-radius: 4px;
    padding: 0px;
}
QPushButton:hover {
    color: #1DB954;
    border: 1px solid #1DB954;
}
QPushButton:pressed {
    background-color: rgba(20, 22, 29, 220);
}
"""

_MENU_STYLE = """
QMenu {
    background-color: #161922;
    color: #F8FAFC;
    border: 1px solid rgba(255, 255, 255, 75);
    padding: 4px;
}
QMenu::item {
    padding: 4px 12px;
    border-radius: 3px;
}
QMenu::item:selected {
    background-color: #1DB954;
    color: #090A0F;
}
QMenu::separator {
    height: 1px;
    background: rgba(255, 255, 255, 40);
    margin: 3px 4px;
}
"""


def fmt_mmss(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    return f"{total // 60:02d}:{total % 60:02d}"


def progress_bar_hitbox(width: int, height: int) -> QRect:
    bar_x = 10
    bar_w = max(20, width - 20)
    return QRect(bar_x, height - 10, bar_w, 9)


def progress_ratio_from_x(x: float, width: int) -> float:
    bar_x = 10.0
    bar_w = float(max(20, width - 20))
    return max(0.0, min(1.0, (x - bar_x) / bar_w))


def _startup_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    exe_dir = os.path.dirname(sys.executable)
    pythonw = os.path.join(exe_dir, "pythonw.exe")
    runner = pythonw if os.path.exists(pythonw) else sys.executable
    root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    return f'"{runner}" -m src.main --workdir "{root_dir}"'


def is_startup_enabled() -> bool:
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, STARTUP_REG_PATH, 0, winreg.KEY_READ
        ) as key:
            winreg.QueryValueEx(key, STARTUP_VALUE_NAME)
            return True
    except OSError:
        return False


def set_startup_enabled(enabled: bool) -> bool:
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, STARTUP_REG_PATH, 0, winreg.KEY_SET_VALUE
        ) as key:
            if enabled:
                winreg.SetValueEx(
                    key, STARTUP_VALUE_NAME, 0, winreg.REG_SZ, _startup_command()
                )
            else:
                try:
                    winreg.DeleteValue(key, STARTUP_VALUE_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


class GlobalHotkeyListener(QObject):
    """Native Win32 RegisterHotKey listener running on a dedicated message thread."""

    triggered = pyqtSignal(int)
    registration_failed = pyqtSignal(list)

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._thread: Optional[threading.Thread] = None
        self._thread_id: Optional[int] = None
        self._registered = False

    @property
    def is_registered(self) -> bool:
        return self._registered

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._thread_id is not None:
            try:
                ctypes.windll.user32.PostThreadMessageW(
                    self._thread_id, WM_QUIT, 0, 0
                )
            except Exception:
                pass
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        self._registered = False

    def _run(self) -> None:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        self._thread_id = kernel32.GetCurrentThreadId()
        mods = MOD_CONTROL | MOD_ALT | MOD_NOREPEAT
        hotkeys = (
            (HOTKEY_TOGGLE_VIS, VK_L),
            (HOTKEY_CLICK_THROUGH, VK_T),
            (HOTKEY_OFFSET_UP, VK_UP),
            (HOTKEY_OFFSET_DOWN, VK_DOWN),
        )
        ok_any = False
        failed: List[int] = []
        for hk_id, vk in hotkeys:
            if user32.RegisterHotKey(None, hk_id, mods, vk):
                ok_any = True
            else:
                failed.append(hk_id)
        self._registered = ok_any
        if failed:
            self.registration_failed.emit(failed)

        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_HOTKEY:
                self.triggered.emit(int(msg.wParam))

        for hk_id, _ in hotkeys:
            try:
                user32.UnregisterHotKey(None, hk_id)
            except Exception:
                pass
        self._registered = False


def create_control_button(
    parent: QWidget, label: str, tooltip: str, font: QFont, signal: pyqtSignal
) -> QPushButton:
    btn = QPushButton(label, parent)
    btn.setFixedSize(BTN_SIZE, BTN_SIZE)
    btn.setFont(font)
    btn.setStyleSheet(_BTN_STYLE)
    btn.setToolTip(tooltip)
    btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.clicked.connect(signal.emit)
    return btn


def create_tray_icon() -> QIcon:
    pixmap = QPixmap(16, 16)
    pixmap.fill(QColor("#090A0F"))
    painter = QPainter(pixmap)
    painter.fillRect(1, 1, 14, 14, QColor("#161922"))
    painter.fillRect(2, 2, 12, 12, QColor("#3A415A"))
    painter.fillRect(3, 3, 10, 10, QColor("#161922"))
    painter.fillRect(5, 5, 6, 6, QColor("#1DB954"))
    painter.end()
    return QIcon(pixmap)


def _build_size_submenu(widget, parent_menu: QMenu, font: QFont) -> QMenu:
    size_menu = QMenu("Size Preset", parent_menu)
    size_menu.setFont(font)
    size_menu.setStyleSheet(_MENU_STYLE)
    for label, key in SIZE_PRESET_OPTIONS:
        active = widget.size_preset == key and not widget.has_manual_width
        prefix = "[x] " if active else "[ ] "
        act = QAction(f"{prefix}{label}", size_menu)
        act.triggered.connect(lambda _c=False, k=key: widget.set_size_preset(k))
        size_menu.addAction(act)
    return size_menu


def _build_mascot_submenu(widget, parent_menu: QMenu, font: QFont) -> QMenu:
    mascot_menu = QMenu("Mascot", parent_menu)
    mascot_menu.setFont(font)
    mascot_menu.setStyleSheet(_MENU_STYLE)
    for label, key in MASCOT_OPTIONS:
        prefix = "[x] " if widget.mascot == key else "[ ] "
        act = QAction(f"{prefix}{label}", mascot_menu)
        act.triggered.connect(lambda _c=False, k=key: widget.set_mascot(k))
        mascot_menu.addAction(act)
    return mascot_menu


def build_tray_menu(widget, font: QFont) -> QMenu:
    menu = QMenu(widget)
    menu.setFont(font)
    menu.setStyleSheet(_MENU_STYLE)

    vis_label = "Hide Widget" if widget.isVisible() else "Show Widget"
    act_vis = QAction(vis_label, menu)
    act_vis.triggered.connect(widget.toggle_visibility)
    menu.addAction(act_vis)

    menu.addMenu(_build_size_submenu(widget, menu, font))
    menu.addMenu(_build_mascot_submenu(widget, menu, font))

    ct_label = (
        "Toggle Click-Through [ON]"
        if widget.click_through
        else "Toggle Click-Through [OFF]"
    )
    act_ct = QAction(ct_label, menu)
    act_ct.triggered.connect(widget.toggle_click_through)
    menu.addAction(act_ct)

    act_reset = QAction("Reset Position", menu)
    act_reset.triggered.connect(widget.reset_position)
    menu.addAction(act_reset)

    startup_label = (
        "Run at Windows Startup [ON]"
        if is_startup_enabled()
        else "Run at Windows Startup [OFF]"
    )
    act_startup = QAction(startup_label, menu)
    act_startup.triggered.connect(widget.toggle_startup)
    menu.addAction(act_startup)

    menu.addSeparator()

    act_exit = QAction("Exit", menu)
    act_exit.triggered.connect(QApplication.quit)
    menu.addAction(act_exit)
    return menu


def build_context_menu(widget, font: QFont) -> QMenu:
    menu = QMenu(widget)
    menu.setFont(font)
    menu.setStyleSheet(_MENU_STYLE)

    mode_label = (
        "Switch Mode (2 Lines)" if widget.mode_lines == 4 else "Switch Mode (4 Lines)"
    )
    act_mode = QAction(mode_label, menu)
    act_mode.triggered.connect(widget.switch_mode)
    menu.addAction(act_mode)

    menu.addMenu(_build_size_submenu(widget, menu, font))
    menu.addMenu(_build_mascot_submenu(widget, menu, font))

    ctrl_label = (
        "Show Media Controls: ON"
        if widget.show_controls
        else "Show Media Controls: OFF"
    )
    act_ctrl = QAction(ctrl_label, menu)
    act_ctrl.triggered.connect(widget.toggle_controls)
    menu.addAction(act_ctrl)

    trans_label = (
        "Show Translation: ON" if widget.show_translation else "Show Translation: OFF"
    )
    act_trans = QAction(trans_label, menu)
    act_trans.triggered.connect(widget.toggle_translation)
    menu.addAction(act_trans)

    ar_label = (
        "Audio Reactive: ON" if widget.audio_reactive else "Audio Reactive: OFF"
    )
    act_ar = QAction(ar_label, menu)
    act_ar.triggered.connect(widget.toggle_audio_reactive)
    menu.addAction(act_ar)

    cov_label = (
        "Show Pixel Cover: ON" if widget.show_pixel_cover else "Show Pixel Cover: OFF"
    )
    act_cov = QAction(cov_label, menu)
    act_cov.triggered.connect(widget.toggle_pixel_cover)
    menu.addAction(act_cov)

    lang_menu = QMenu("Translate To", menu)
    lang_menu.setFont(font)
    lang_menu.setStyleSheet(_MENU_STYLE)
    for label, code in LANG_OPTIONS:
        prefix = "[x] " if widget.target_lang == code else "[ ] "
        act_lang = QAction(f"{prefix}{label}", lang_menu)
        act_lang.triggered.connect(lambda _c=False, code=code: widget.set_target_lang(code))
        lang_menu.addAction(act_lang)
    menu.addMenu(lang_menu)

    menu.addSeparator()

    ct_label = (
        "Toggle Click-Through [ON]"
        if widget.click_through
        else "Toggle Click-Through [OFF]"
    )
    act_ct = QAction(ct_label, menu)
    act_ct.triggered.connect(widget.toggle_click_through)
    menu.addAction(act_ct)

    act_reset = QAction("Reset Position", menu)
    act_reset.triggered.connect(widget.reset_position)
    menu.addAction(act_reset)

    act_copy = QAction("Copy Current Lyric", menu)
    act_copy.triggered.connect(widget.copy_lyric_requested.emit)
    menu.addAction(act_copy)

    startup_label = (
        "Run at Windows Startup [ON]"
        if is_startup_enabled()
        else "Run at Windows Startup [OFF]"
    )
    act_startup = QAction(startup_label, menu)
    act_startup.triggered.connect(widget.toggle_startup)
    menu.addAction(act_startup)

    act_reload = QAction("Reload Lyrics", menu)
    act_reload.triggered.connect(widget.reload_requested.emit)
    menu.addAction(act_reload)

    act_import = QAction("Import Local Lyrics (.lrc/.txt)...", menu)
    act_import.triggered.connect(widget.import_lyrics_dialog)
    menu.addAction(act_import)

    off_label = "Offline Mode: ON" if widget.offline_mode else "Offline Mode: OFF"
    act_offline = QAction(off_label, menu)
    act_offline.triggered.connect(widget.toggle_offline_mode)
    menu.addAction(act_offline)

    settings_menu = QMenu("Settings & Cache", menu)
    settings_menu.setFont(font)
    settings_menu.setStyleSheet(_MENU_STYLE)

    act_export = QAction("Export Settings...", settings_menu)
    act_export.triggered.connect(widget.export_settings_dialog)
    settings_menu.addAction(act_export)

    act_import_cfg = QAction("Import Settings...", settings_menu)
    act_import_cfg.triggered.connect(widget.import_settings_dialog)
    settings_menu.addAction(act_import_cfg)

    act_reset_app = QAction("Reset Appearance", settings_menu)
    act_reset_app.triggered.connect(widget.reset_appearance)
    settings_menu.addAction(act_reset_app)

    act_clear_cache = QAction("Clear Lyrics Cache", settings_menu)
    act_clear_cache.triggered.connect(widget.clear_cache_requested.emit)
    settings_menu.addAction(act_clear_cache)

    menu.addMenu(settings_menu)

    menu.addSeparator()

    act_exit = QAction("Exit", menu)
    act_exit.triggered.connect(QApplication.quit)
    menu.addAction(act_exit)
    return menu
