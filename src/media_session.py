import asyncio
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable, Optional

from src.logger import get_logger

_LOG = get_logger("lirikin.media")

try:
    from winsdk.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionManager as SessionManager,
    )
    from winsdk.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionPlaybackStatus as PlaybackStatus,
    )
    from winsdk.windows.storage.streams import DataReader
except ImportError:
    from winrt.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionManager as SessionManager,
    )
    from winrt.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionPlaybackStatus as PlaybackStatus,
    )
    try:
        from winrt.windows.storage.streams import DataReader
    except ImportError:
        DataReader = None


@dataclass(frozen=True)
class MediaSnapshot:
    title: str
    artist: str
    is_playing: bool
    position_sec: float
    duration_sec: float
    has_session: bool
    captured_perf: float
    thumbnail_bytes: Optional[bytes] = None


async def _read_thumbnail_bytes(thumb_ref) -> Optional[bytes]:
    if thumb_ref is None or DataReader is None:
        return None
    stream = None
    reader = None
    try:
        stream = await thumb_ref.open_read_async()
        size = int(stream.size)
        if size <= 0 or size > 4_000_000:
            return None
        reader = DataReader(stream.get_input_stream_at(0))
        await reader.load_async(size)
        buf = bytearray(size)
        reader.read_bytes(buf)
        return bytes(buf)
    except Exception:
        return None
    finally:
        if reader is not None:
            try:
                reader.close()
            except Exception:
                pass
        if stream is not None:
            try:
                stream.close()
            except Exception:
                pass


def _is_spotify_session(app_id: str) -> bool:
    return "spotify" in (app_id or "").lower()


def _compute_position(
    timeline, is_playing: bool, now_utc: Optional[datetime] = None
) -> tuple[float, float]:
    pos_sec = timeline.position.total_seconds() if timeline.position else 0.0
    end_sec = timeline.end_time.total_seconds() if timeline.end_time else 0.0

    if is_playing and timeline.last_updated_time is not None:
        last_updated = timeline.last_updated_time
        if last_updated.year >= 2000:
            if last_updated.tzinfo is None:
                last_updated = last_updated.replace(tzinfo=timezone.utc)
            current_utc = now_utc if now_utc is not None else datetime.now(timezone.utc)
            elapsed = (current_utc - last_updated).total_seconds()
            if elapsed >= 0.0:
                max_extrap = end_sec if end_sec > 0.0 else 1800.0
                pos_sec += min(elapsed, max_extrap)

    pos_sec = max(0.0, pos_sec)
    if end_sec > 0.0:
        pos_sec = min(pos_sec, end_sec)
    return pos_sec, max(0.0, end_sec)


class SpotifyMediaMonitor:
    """Event-driven Windows GSMTC monitor for Spotify Desktop."""

    def __init__(self, on_update: Callable[[MediaSnapshot], None]) -> None:
        self._on_update = on_update
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._loop_lock = threading.Lock()
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._dirty_event: Optional[asyncio.Event] = None
        self._dirty_lock = threading.Lock()
        self._sessions_dirty = False
        self._manager = None
        self._sessions_token = None
        self._active_session = None
        self._session_tokens: list = []
        self._last_thumb_key: tuple[str, str] = ("", "")
        self._last_thumb_bytes: Optional[bytes] = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        with self._loop_lock:
            if self._loop and not self._loop.is_closed() and self._dirty_event is not None:
                try:
                    self._loop.call_soon_threadsafe(self._dirty_event.set)
                except RuntimeError:
                    pass
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)

    def previous_track(self) -> None:
        self._dispatch_control("previous")

    def toggle_play_pause(self) -> None:
        self._dispatch_control("toggle")

    def next_track(self) -> None:
        self._dispatch_control("next")

    def seek_to(self, target_seconds: float, duration_seconds: float) -> None:
        if self._loop is None or self._loop.is_closed():
            return
        clamped = (
            max(0.0, min(target_seconds, duration_seconds))
            if duration_seconds > 0.0
            else max(0.0, target_seconds)
        )
        target_ticks = int(clamped * 10_000_000)
        asyncio.run_coroutine_threadsafe(self._send_seek(target_ticks), self._loop)

    def _dispatch_control(self, action: str) -> None:
        if self._loop is None or self._loop.is_closed():
            return
        asyncio.run_coroutine_threadsafe(self._send_control(action), self._loop)

    async def _send_control(self, action: str) -> None:
        target = self._find_spotify_session()
        if target is None:
            return
        try:
            if action == "previous":
                await target.try_skip_previous_async()
            elif action == "toggle":
                await target.try_toggle_play_pause_async()
            elif action == "next":
                await target.try_skip_next_async()
        except Exception:
            pass

    async def _send_seek(self, target_ticks: int) -> None:
        target = self._find_spotify_session()
        if target is None:
            return
        try:
            await target.try_change_playback_position_async(target_ticks)
        except Exception:
            pass

    def _signal_dirty(self, sessions_changed: bool = False) -> None:
        if sessions_changed:
            with self._dirty_lock:
                self._sessions_dirty = True
        with self._loop_lock:
            if self._loop and not self._loop.is_closed() and self._dirty_event is not None:
                try:
                    self._loop.call_soon_threadsafe(self._dirty_event.set)
                except RuntimeError:
                    pass

    def _run_loop(self) -> None:
        loop = asyncio.new_event_loop()
        with self._loop_lock:
            self._loop = loop
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(self._listen_forever())
        except Exception as exc:
            _LOG.warning("GSMTC monitor loop exited with error: %s", exc)
        finally:
            self._detach_session_listeners()
            self._detach_manager_listener()
            with self._loop_lock:
                self._loop = None
            loop.close()

    def _detach_manager_listener(self) -> None:
        if self._manager is not None and self._sessions_token is not None:
            try:
                self._manager.remove_sessions_changed(self._sessions_token)
            except Exception:
                pass
        self._sessions_token = None

    def _detach_session_listeners(self) -> None:
        if self._active_session is not None and self._session_tokens:
            removers = (
                self._active_session.remove_media_properties_changed,
                self._active_session.remove_playback_info_changed,
                self._active_session.remove_timeline_properties_changed,
            )
            for remover, tok in zip(removers, self._session_tokens, strict=False):
                try:
                    remover(tok)
                except Exception:
                    pass
        self._active_session = None
        self._session_tokens = []

    def _attach_session_listeners(self, session) -> None:
        if session is self._active_session:
            return
        self._detach_session_listeners()
        if session is None:
            return
        self._active_session = session
        try:
            t1 = session.add_media_properties_changed(
                lambda _s, _a: self._signal_dirty(False)
            )
            t2 = session.add_playback_info_changed(
                lambda _s, _a: self._signal_dirty(False)
            )
            t3 = session.add_timeline_properties_changed(
                lambda _s, _a: self._signal_dirty(False)
            )
            self._session_tokens = [t1, t2, t3]
        except Exception:
            self._session_tokens = []

    async def _listen_forever(self) -> None:
        self._dirty_event = asyncio.Event()
        self._manager = await SessionManager.request_async()
        try:
            self._sessions_token = self._manager.add_sessions_changed(
                lambda _m, _a: self._signal_dirty(True)
            )
        except Exception:
            self._sessions_token = None

        self._sessions_dirty = True
        self._dirty_event.set()

        while not self._stop_event.is_set():
            await self._dirty_event.wait()
            if self._stop_event.is_set():
                break
            self._dirty_event.clear()

            with self._dirty_lock:
                need_reattach = self._sessions_dirty
                self._sessions_dirty = False
            if need_reattach:
                self._attach_session_listeners(self._find_spotify_session())

            snapshot = await self._read_spotify_snapshot()
            self._on_update(snapshot)

    def _find_spotify_session(self):
        if self._manager is None:
            return None
        try:
            sessions = self._manager.get_sessions()
        except Exception:
            return None
        for session in sessions:
            if _is_spotify_session(session.source_app_user_model_id):
                return session
        return None

    async def _read_spotify_snapshot(self) -> MediaSnapshot:
        target = self._active_session or self._find_spotify_session()
        if target is None:
            return MediaSnapshot("", "", False, 0.0, 0.0, False, time.perf_counter())

        try:
            props = await target.try_get_media_properties_async()
            playback = target.get_playback_info()
            timeline = target.get_timeline_properties()
            captured_perf = time.perf_counter()
        except Exception:
            return MediaSnapshot("", "", False, 0.0, 0.0, False, time.perf_counter())

        title = (props.title or "").strip() if props else ""
        artist = (props.artist or "").strip() if props else ""
        thumb_key = (artist, title)
        if thumb_key != self._last_thumb_key:
            self._last_thumb_key = thumb_key
            self._last_thumb_bytes = (
                await _read_thumbnail_bytes(props.thumbnail)
                if props and props.thumbnail
                else None
            )

        is_playing = (
            playback is not None
            and playback.playback_status == PlaybackStatus.PLAYING
        )
        pos_sec, end_sec = (
            _compute_position(timeline, is_playing) if timeline else (0.0, 0.0)
        )

        return MediaSnapshot(
            title=title,
            artist=artist,
            is_playing=is_playing,
            position_sec=pos_sec,
            duration_sec=end_sec,
            has_session=bool(title or artist),
            captured_perf=captured_perf,
            thumbnail_bytes=self._last_thumb_bytes,
        )
