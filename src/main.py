import argparse
import atexit
import ctypes
import os
import sys
import threading
import time
from typing import List, Optional, Tuple

from PyQt6.QtCore import QObject, QTimer, pyqtSignal
from PyQt6.QtWidgets import QApplication

from src.audio_reactive import AudioReactiveAnalyzer
from src.config import SHARED_DISK_CACHE, SHARED_USER_LYRICS
from src.logger import get_logger
from src.lyrics_engine import (
    DisplayRow,
    LyricLine,
    LyricsClient,
    LyricTranslator,
    compute_line_progress,
    convert_song_romaji,
    get_lyric_window,
    parse_lrc,
    parse_plain_lyrics,
)
from src.media_session import MediaSnapshot, SpotifyMediaMonitor
from src.ui.widget import LirikinWidget

_LOG = get_logger("lirikin.main")
_ERROR_ALREADY_EXISTS = 183
_SINGLE_INSTANCE_MUTEX_HANDLE = None


def _release_single_instance_mutex() -> None:
    global _SINGLE_INSTANCE_MUTEX_HANDLE
    if _SINGLE_INSTANCE_MUTEX_HANDLE is not None:
        try:
            ctypes.windll.kernel32.CloseHandle(_SINGLE_INSTANCE_MUTEX_HANDLE)
        except Exception:
            pass
        _SINGLE_INSTANCE_MUTEX_HANDLE = None


def _acquire_single_instance_mutex() -> bool:
    global _SINGLE_INSTANCE_MUTEX_HANDLE
    try:
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.CreateMutexW(None, False, "Local\\Lirikin_SingleInstance_Mutex")
        if not handle:
            return True
        if kernel32.GetLastError() == _ERROR_ALREADY_EXISTS:
            kernel32.CloseHandle(handle)
            return False
        _SINGLE_INSTANCE_MUTEX_HANDLE = handle
        atexit.register(_release_single_instance_mutex)
        return True
    except Exception:
        return True


class AppController(QObject):
    snapshot_received = pyqtSignal(object)
    lyrics_loaded = pyqtSignal(int, str, str, object, object)
    translations_loaded = pyqtSignal(int, str, str, str, object)

    def __init__(self, widget: LirikinWidget) -> None:
        super().__init__()
        self._widget = widget
        offline = self._widget.offline_mode
        self._lyrics_client = LyricsClient(offline_mode=offline)
        self._translator = LyricTranslator(offline_mode=offline)
        self._monitor = SpotifyMediaMonitor(self._on_media_snapshot)
        self._audio = AudioReactiveAnalyzer()
        self._audio.set_enabled(self._widget.audio_reactive)
        self._last_beat_count = 0

        self._current_track: Tuple[str, str] = ("", "")
        self._current_lyrics: Optional[List[LyricLine]] = None
        self._current_romaji: Optional[List[Optional[str]]] = None
        self._current_translations: Optional[List[Optional[str]]] = None
        self._last_snapshot: Optional[MediaSnapshot] = None
        self._loading_track: Optional[Tuple[str, str]] = None
        self._optimistic_seek: Optional[Tuple[float, float]] = None
        self._current_offset: float = 0.0
        self._lyrics_req_id = 0
        self._trans_req_id = 0
        self._last_paused_render_key: Optional[tuple] = None

        self.snapshot_received.connect(self._handle_snapshot)
        self.lyrics_loaded.connect(self._handle_lyrics_loaded)
        self.translations_loaded.connect(self._handle_translations_loaded)
        self._widget.mode_changed.connect(self._refresh_display)
        self._widget.reload_requested.connect(self._reload_current_lyrics)
        self._widget.translation_toggled.connect(self._on_translation_toggled)
        self._widget.target_lang_changed.connect(self._on_target_lang_changed)
        self._widget.prev_clicked.connect(self._monitor.previous_track)
        self._widget.play_pause_clicked.connect(self._monitor.toggle_play_pause)
        self._widget.next_clicked.connect(self._monitor.next_track)
        self._widget.seek_absolute_requested.connect(self._seek_absolute)
        self._widget.seek_relative_requested.connect(self._seek_relative)
        self._widget.offset_adjusted.connect(self._adjust_offset)
        self._widget.copy_lyric_requested.connect(self._copy_current_lyric)
        self._widget.audio_reactive_toggled.connect(self._audio.set_enabled)
        self._widget.offline_mode_toggled.connect(self._on_offline_mode_toggled)
        self._widget.import_lyrics_file_selected.connect(self._import_local_lyrics)
        self._widget.clear_cache_requested.connect(self._clear_disposable_cache)

        self._ui_timer = QTimer(self)
        self._ui_timer.setInterval(200)
        self._ui_timer.timeout.connect(self._refresh_display)

    def start(self) -> None:
        _LOG.info("Lirikin controller starting (offline_mode=%s)", self._widget.offline_mode)
        self._monitor.start()
        self._audio.start()
        self._ui_timer.start()

    def stop(self) -> None:
        _LOG.info("Lirikin controller stopping")
        self._ui_timer.stop()
        self._audio.stop()
        self._monitor.stop()
        SHARED_DISK_CACHE.flush()

    def _on_media_snapshot(self, snapshot: MediaSnapshot) -> None:
        self.snapshot_received.emit(snapshot)

    def _handle_snapshot(self, snapshot: MediaSnapshot) -> None:
        self._last_snapshot = snapshot
        if self._optimistic_seek is not None:
            target_pos, set_at = self._optimistic_seek
            elapsed = time.perf_counter() - set_at
            if elapsed >= 0.7 or abs(snapshot.position_sec - target_pos) < 1.5:
                self._optimistic_seek = None

        self._widget.set_playing_state(snapshot.is_playing)
        target_interval = 16 if snapshot.is_playing else 200
        if self._ui_timer.interval() != target_interval:
            self._ui_timer.setInterval(target_interval)
        self._last_paused_render_key = None

        if not snapshot.has_session:
            self._current_track = ("", "")
            self._current_lyrics = None
            self._current_romaji = None
            self._current_translations = None
            self._current_offset = 0.0
            self._lyrics_req_id += 1
            self._trans_req_id += 1
            self._widget.set_album_art(None)
            self._refresh_display()
            return

        track_key = (snapshot.artist, snapshot.title)
        if track_key != self._current_track:
            self._current_track = track_key
            self._current_lyrics = None
            self._current_romaji = None
            self._current_translations = None
            saved_offset = SHARED_DISK_CACHE.get(
                "offsets", self._offset_key(snapshot.artist, snapshot.title)
            )
            self._current_offset = (
                float(saved_offset) if isinstance(saved_offset, (int, float)) else 0.0
            )
            self._widget.set_album_art(snapshot.thumbnail_bytes)
            self._widget.trigger_mascot_jump()
            self._fetch_lyrics_async(
                snapshot.artist, snapshot.title, snapshot.duration_sec, force=False
            )

        self._refresh_display()

    def _fetch_lyrics_async(
        self, artist: str, title: str, duration_sec: float, force: bool
    ) -> None:
        self._lyrics_req_id += 1
        req_id = self._lyrics_req_id
        self._trans_req_id += 1
        track_key = (artist, title)
        self._loading_track = track_key

        def worker() -> None:
            lines: Optional[List[LyricLine]] = None
            romaji: Optional[List[Optional[str]]] = None
            try:
                if not force:
                    user_entry = SHARED_USER_LYRICS.get(artist, title)
                    if isinstance(user_entry, dict) and isinstance(user_entry.get("lines"), list):
                        lines = [
                            LyricLine(float(ts), str(txt))
                            for ts, txt in user_entry["lines"]
                        ]
                if lines is None:
                    lines = self._lyrics_client.get_lyrics(
                        artist, title, duration_sec=duration_sec, force_reload=force
                    )
                if lines:
                    romaji = convert_song_romaji(lines, artist=artist, title=title)
            except Exception as exc:
                _LOG.warning("Lyrics fetch worker failed: %s", exc)
                lines = None
                romaji = None
            self.lyrics_loaded.emit(req_id, artist, title, lines, romaji)

        threading.Thread(target=worker, daemon=True).start()

    def _handle_lyrics_loaded(
        self,
        req_id: int,
        artist: str,
        title: str,
        lines: Optional[List[LyricLine]],
        romaji: Optional[List[Optional[str]]],
    ) -> None:
        if req_id != self._lyrics_req_id or (artist, title) != self._current_track:
            return
        self._loading_track = None
        self._current_lyrics = lines
        self._current_romaji = romaji
        self._current_translations = None
        self._last_paused_render_key = None

        if lines and self._widget.show_translation:
            self._translate_async(artist, title, lines, self._widget.target_lang)

        self._refresh_display()

    def _translate_async(
        self,
        artist: str,
        title: str,
        lines: List[LyricLine],
        target_lang: str,
    ) -> None:
        if target_lang == "original":
            self._current_translations = None
            self._refresh_display()
            return

        cached = self._translator.get_cached(artist, title, target_lang)
        if cached is not None:
            self._current_translations = cached
            self._refresh_display()
            return

        self._trans_req_id += 1
        req_id = self._trans_req_id

        def worker() -> None:
            try:
                translated = self._translator.translate_song(
                    artist, title, lines, target_lang
                )
            except Exception as exc:
                _LOG.warning("Translation worker failed: %s", exc)
                translated = [None] * len(lines)
            self.translations_loaded.emit(req_id, artist, title, target_lang, translated)

        threading.Thread(target=worker, daemon=True).start()

    def _handle_translations_loaded(
        self,
        req_id: int,
        artist: str,
        title: str,
        target_lang: str,
        translations: List[Optional[str]],
    ) -> None:
        if req_id != self._trans_req_id:
            return
        if (artist, title) != self._current_track:
            return
        if target_lang != self._widget.target_lang:
            return
        self._current_translations = translations
        self._last_paused_render_key = None
        self._refresh_display()

    def _on_translation_toggled(self, enabled: bool) -> None:
        self._last_paused_render_key = None
        if (
            enabled
            and self._current_lyrics
            and self._current_translations is None
            and self._widget.target_lang != "original"
        ):
            artist, title = self._current_track
            self._translate_async(
                artist, title, self._current_lyrics, self._widget.target_lang
            )
        self._refresh_display()

    def _on_target_lang_changed(self, target_lang: str) -> None:
        self._current_translations = None
        self._last_paused_render_key = None
        if self._current_lyrics and self._widget.show_translation:
            artist, title = self._current_track
            self._translate_async(artist, title, self._current_lyrics, target_lang)
        self._refresh_display()

    def _on_offline_mode_toggled(self, enabled: bool) -> None:
        self._lyrics_client.set_offline_mode(enabled)
        self._translator.set_offline_mode(enabled)
        _LOG.info("Offline mode toggled: %s", enabled)

    def _import_local_lyrics(self, path: str) -> None:
        snap = self._last_snapshot
        if snap is None or not snap.has_session:
            self._widget.show_toast("Play a track first to associate lyrics", 1800)
            return
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as fh:
                content = fh.read()
        except Exception as exc:
            _LOG.warning("Failed to read local lyrics file %s: %s", path, exc)
            self._widget.show_toast("Failed to read file", 1500)
            return

        if path.lower().endswith(".lrc"):
            lines = parse_lrc(content)
        else:
            lines = parse_plain_lyrics(content)

        if not lines:
            self._widget.show_toast("No lyrics found in file", 1500)
            return

        SHARED_USER_LYRICS.set(
            snap.artist,
            snap.title,
            {"lines": [[line.timestamp, line.text] for line in lines]},
        )
        self._current_lyrics = lines
        self._current_romaji = convert_song_romaji(lines, artist=snap.artist, title=snap.title)
        self._current_translations = None
        self._last_paused_render_key = None
        self._widget.show_toast("Local Lyrics Imported!")
        self._refresh_display()

    def _clear_disposable_cache(self) -> None:
        SHARED_DISK_CACHE.clear_disposable_cache()
        self._lyrics_client = LyricsClient(offline_mode=self._widget.offline_mode)
        self._translator = LyricTranslator(offline_mode=self._widget.offline_mode)
        self._widget.show_toast("Disposable Cache Cleared")
        _LOG.info("Disposable lyrics cache cleared by user")

    def _reload_current_lyrics(self) -> None:
        if not self._last_snapshot or not self._last_snapshot.has_session:
            return
        artist = self._last_snapshot.artist
        title = self._last_snapshot.title
        self._lyrics_client.clear_cache_for(artist, title)
        self._translator.clear_cache_for(artist, title)
        self._current_lyrics = None
        self._current_romaji = None
        self._current_translations = None
        self._last_paused_render_key = None
        self._fetch_lyrics_async(
            artist, title, self._last_snapshot.duration_sec, force=True
        )
        self._refresh_display()

    @staticmethod
    def _offset_key(artist: str, title: str) -> str:
        return f"{artist.strip().lower()}||{title.strip().lower()}"

    def _adjust_offset(self, delta: float) -> None:
        if not self._last_snapshot or not self._last_snapshot.has_session:
            return
        self._current_offset = round(self._current_offset + delta, 2)
        key = self._offset_key(self._last_snapshot.artist, self._last_snapshot.title)
        SHARED_DISK_CACHE.set("offsets", key, self._current_offset)
        self._last_paused_render_key = None
        self._widget.show_toast(f"Sync Offset: {self._current_offset:+.1f}s")
        self._refresh_display()

    def _copy_current_lyric(self) -> None:
        snap = self._last_snapshot
        if snap is None or not snap.has_session:
            return
        active_text = ""
        romaji_text = ""
        for row in self._widget.rows:
            if row.role == "active" and not active_text:
                active_text = row.text
            elif row.role == "romaji_active" and not romaji_text:
                romaji_text = row.text

        if not active_text:
            return
        lyric_part = f"{active_text} ({romaji_text})" if romaji_text else active_text
        meta_part = f"{snap.title} - {snap.artist}".strip(" -")
        formatted = f"{lyric_part} — {meta_part}" if meta_part else lyric_part
        QApplication.clipboard().setText(formatted)
        self._widget.show_toast("Copied!")

    def _effective_position(self, snap: MediaSnapshot) -> float:
        if self._optimistic_seek is not None:
            target_pos, set_at = self._optimistic_seek
            elapsed = time.perf_counter() - set_at
            if elapsed < 0.7:
                pos = target_pos + (elapsed if snap.is_playing else 0.0)
                return min(pos, snap.duration_sec) if snap.duration_sec > 0 else pos
            self._optimistic_seek = None
        if snap.is_playing:
            elapsed = max(0.0, time.perf_counter() - snap.captured_perf)
            pos = snap.position_sec + elapsed
            return min(pos, snap.duration_sec) if snap.duration_sec > 0 else pos
        return snap.position_sec

    def _seek_absolute(self, target_seconds: float) -> None:
        snap = self._last_snapshot
        if snap is None or not snap.has_session:
            return
        clamped = (
            max(0.0, min(target_seconds, snap.duration_sec))
            if snap.duration_sec > 0.0
            else max(0.0, target_seconds)
        )
        self._optimistic_seek = (clamped, time.perf_counter())
        self._last_paused_render_key = None
        self._monitor.seek_to(clamped, snap.duration_sec)
        self._refresh_display()

    def _seek_relative(self, delta_seconds: float) -> None:
        snap = self._last_snapshot
        if snap is None or not snap.has_session:
            return
        curr = self._effective_position(snap)
        self._seek_absolute(curr + delta_seconds)

    def _refresh_display(self) -> None:
        snap = self._last_snapshot
        mode = self._widget.mode_lines

        if snap is None or not snap.has_session:
            idle_key = ("idle", mode)
            if self._last_paused_render_key == idle_key:
                return
            self._last_paused_render_key = idle_key
            self._widget.set_playback_progress(0.0, 0.0)
            self._widget.set_line_progress(0.0)
            self._widget.set_lyrics_display(
                [DisplayRow("Waiting for Spotify...", "active"), DisplayRow("", "dim")]
            )
            return

        if not snap.is_playing:
            eff_pos = self._effective_position(snap)
            paused_key = (
                "paused",
                mode,
                round(eff_pos + self._current_offset, 2),
                self._widget.show_translation,
                self._widget.target_lang,
                self._current_lyrics is not None,
                self._current_translations is not None,
                self._loading_track,
            )
            if self._last_paused_render_key == paused_key:
                return
            self._last_paused_render_key = paused_key
        else:
            self._last_paused_render_key = None
            eff_pos = self._effective_position(snap)

        bands, beat_count, available = self._audio.get_state()
        beat_hit = beat_count != self._last_beat_count
        self._last_beat_count = beat_count
        self._widget.set_audio_bands(bands, beat_hit, available)

        self._widget.set_playback_progress(eff_pos, snap.duration_sec)
        if self._current_lyrics:
            self._widget.set_line_progress(
                compute_line_progress(
                    self._current_lyrics,
                    eff_pos + self._current_offset,
                    snap.duration_sec,
                )
            )
        else:
            self._widget.set_line_progress(0.0)

        track_label = f"{snap.artist} - {snap.title}".strip(" -")

        if self._current_lyrics is None:
            if self._loading_track == (snap.artist, snap.title):
                status_msg = "Loading synced lyrics..."
            elif self._widget.offline_mode:
                status_msg = "Offline mode (no cached lyrics)"
            else:
                status_msg = "No synced lyrics found"
            if mode == 4:
                self._widget.set_lyrics_display(
                    [
                        DisplayRow(track_label, "dim"),
                        DisplayRow(status_msg, "active"),
                        DisplayRow("", "dim"),
                        DisplayRow("", "dim"),
                    ]
                )
            else:
                self._widget.set_lyrics_display(
                    [DisplayRow(status_msg, "active"), DisplayRow(track_label, "dim")]
                )
            return

        show_trans = (
            self._widget.show_translation and self._widget.target_lang != "original"
        )
        rows = get_lyric_window(
            self._current_lyrics,
            eff_pos + self._current_offset,
            mode,
            translations=self._current_translations,
            show_translation=show_trans,
            romaji_lines=self._current_romaji,
        )
        if not snap.is_playing:
            rows = [
                DisplayRow(f"[PAUSED] {r.text}", r.role, r.timestamp)
                if r.role == "active" and r.text
                else r
                for r in rows
            ]
        self._widget.set_lyrics_display(rows)


def main() -> int:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--workdir", default=None)
    args, qt_args = parser.parse_known_args()
    if args.workdir and os.path.isdir(args.workdir):
        os.chdir(args.workdir)

    if not _acquire_single_instance_mutex():
        _LOG.info("Another Lirikin instance is already running; exiting")
        return 0

    app = QApplication([sys.argv[0], *qt_args])
    app.setQuitOnLastWindowClosed(False)

    widget = LirikinWidget()
    controller = AppController(widget)

    app.aboutToQuit.connect(controller.stop)
    app.aboutToQuit.connect(widget.unregister_hotkeys)
    widget.show()
    controller.start()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
