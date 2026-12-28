import atexit
import copy
import json
import os
import threading
from typing import Any, Dict, Optional

from src.logger import get_app_data_dir, get_logger

APP_NAME = "Lirikin"
DEFAULT_MAX_CACHE_ENTRIES = 300
_LOG = get_logger("lirikin.config")


def _app_data_dir() -> str:
    return get_app_data_dir()


def default_cache_path() -> str:
    return os.path.join(_app_data_dir(), "cache.json")


def default_config_path() -> str:
    return os.path.join(_app_data_dir(), "config.json")


def default_user_lyrics_path() -> str:
    return os.path.join(_app_data_dir(), "lyrics", "user_lyrics.json")


class DiskCache:
    """Thread-safe, debounced, bounded JSON cache for lyrics, translations, romaji, and offsets."""

    _EVICTABLE_SECTIONS = ("lyrics", "translations", "romaji")

    def __init__(
        self,
        path: Optional[str] = None,
        debounce_sec: float = 0.4,
        max_entries_per_section: int = DEFAULT_MAX_CACHE_ENTRIES,
    ) -> None:
        self._path = path or default_cache_path()
        self._debounce_sec = max(0.0, debounce_sec)
        self._max_entries = max(10, max_entries_per_section)
        self._lock = threading.Lock()
        self._save_lock = threading.Lock()
        self._save_timer: Optional[threading.Timer] = None
        self._dirty = False
        self._data: Dict[str, Dict[str, Any]] = {
            "lyrics": {},
            "translations": {},
            "romaji": {},
            "offsets": {},
        }
        self._load()
        atexit.register(self.flush)

    def _load(self) -> None:
        if not os.path.exists(self._path):
            return
        try:
            with open(self._path, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
            if isinstance(raw, dict):
                for section in ("lyrics", "translations", "romaji", "offsets"):
                    if isinstance(raw.get(section), dict):
                        self._data[section] = raw[section]
        except Exception as exc:
            _LOG.warning("Failed to load cache from %s: %s", self._path, exc)

    def _write_snapshot(self, snapshot: Dict[str, Dict[str, Any]]) -> None:
        with self._save_lock:
            try:
                os.makedirs(os.path.dirname(self._path), exist_ok=True)
                tmp_path = f"{self._path}.tmp"
                with open(tmp_path, "w", encoding="utf-8") as fh:
                    json.dump(snapshot, fh, ensure_ascii=False)
                os.replace(tmp_path, self._path)
            except Exception as exc:
                _LOG.warning("Failed to save cache to %s: %s", self._path, exc)

    def _schedule_save_locked(self) -> None:
        self._dirty = True
        if self._debounce_sec <= 0.0:
            snapshot = copy.deepcopy(self._data)
            self._dirty = False
            self._write_snapshot(snapshot)
            return

        if self._save_timer is not None:
            self._save_timer.cancel()
        timer = threading.Timer(self._debounce_sec, self.flush)
        timer.daemon = True
        self._save_timer = timer
        timer.start()

    def flush(self) -> None:
        with self._lock:
            if self._save_timer is not None:
                self._save_timer.cancel()
                self._save_timer = None
            if not self._dirty:
                return
            snapshot = copy.deepcopy(self._data)
            self._dirty = False
        self._write_snapshot(snapshot)

    def get(self, section: str, key: str) -> Any:
        with self._lock:
            bucket = self._data.get(section, {})
            if key in bucket and section in self._EVICTABLE_SECTIONS:
                val = bucket.pop(key)
                bucket[key] = val
                return val
            return bucket.get(key)

    def set(self, section: str, key: str, value: Any) -> None:
        with self._lock:
            bucket = self._data.setdefault(section, {})
            if key in bucket:
                bucket.pop(key)
            bucket[key] = value
            if section in self._EVICTABLE_SECTIONS:
                while len(bucket) > self._max_entries:
                    oldest = next(iter(bucket))
                    bucket.pop(oldest, None)
            self._schedule_save_locked()

    def delete_prefix(self, section: str, prefix: str) -> None:
        with self._lock:
            bucket = self._data.get(section, {})
            keys = [k for k in bucket if k == prefix or k.startswith(f"{prefix}||")]
            if not keys:
                return
            for k in keys:
                bucket.pop(k, None)
            self._schedule_save_locked()

    def clear_disposable_cache(self) -> None:
        """Clear lyrics/translations/romaji cache while preserving user sync offsets."""
        with self._lock:
            for section in self._EVICTABLE_SECTIONS:
                self._data[section] = {}
            self._schedule_save_locked()
        self.flush()


class UserLyricsStore:
    """Separate persistent store for user-imported LRC/TXT lyrics (never evicted)."""

    def __init__(self, path: Optional[str] = None) -> None:
        self._path = path or default_user_lyrics_path()
        self._lock = threading.Lock()
        self._data: Dict[str, Any] = {}
        self._load()

    def _load(self) -> None:
        if not os.path.exists(self._path):
            return
        try:
            with open(self._path, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
            if isinstance(raw, dict):
                self._data = raw
        except Exception as exc:
            _LOG.warning("Failed to load user lyrics store: %s", exc)

    def _save_locked(self) -> None:
        try:
            os.makedirs(os.path.dirname(self._path), exist_ok=True)
            tmp_path = f"{self._path}.tmp"
            with open(tmp_path, "w", encoding="utf-8") as fh:
                json.dump(self._data, fh, ensure_ascii=False, indent=2)
            os.replace(tmp_path, self._path)
        except Exception as exc:
            _LOG.warning("Failed to save user lyrics store: %s", exc)

    @staticmethod
    def _key(artist: str, title: str) -> str:
        return f"{artist.strip().lower()}||{title.strip().lower()}"

    def get(self, artist: str, title: str) -> Optional[dict]:
        with self._lock:
            return self._data.get(self._key(artist, title))

    def set(self, artist: str, title: str, payload: dict) -> None:
        with self._lock:
            self._data[self._key(artist, title)] = payload
            self._save_locked()

    def delete(self, artist: str, title: str) -> None:
        with self._lock:
            if self._data.pop(self._key(artist, title), None) is not None:
                self._save_locked()


class AppConfig:
    """Persistent user preferences stored in %LOCALAPPDATA%/Lirikin/config.json."""

    DEFAULTS: Dict[str, Any] = {
        "config_version": 1,
        "size_preset": "auto",
        "mascot": "cat",
        "audio_reactive": True,
        "show_pixel_cover": True,
        "offline_mode": False,
        "show_translation": True,
        "target_lang": "id",
        "mode_lines": 2,
        "show_controls": True,
    }

    def __init__(self, path: Optional[str] = None) -> None:
        self._path = path or default_config_path()
        self._lock = threading.Lock()
        self._data: Dict[str, Any] = dict(self.DEFAULTS)
        self._load()

    def _load(self) -> None:
        if not os.path.exists(self._path):
            return
        try:
            with open(self._path, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
            if isinstance(raw, dict):
                self._data.update(raw)
        except Exception as exc:
            _LOG.warning("Failed to load config from %s: %s", self._path, exc)

    def _save_locked(self) -> None:
        try:
            os.makedirs(os.path.dirname(self._path), exist_ok=True)
            tmp_path = f"{self._path}.tmp"
            with open(tmp_path, "w", encoding="utf-8") as fh:
                json.dump(self._data, fh, ensure_ascii=False, indent=2)
            os.replace(tmp_path, self._path)
        except Exception as exc:
            _LOG.warning("Failed to save config to %s: %s", self._path, exc)

    def get(self, key: str, default: Any = None) -> Any:
        with self._lock:
            return self._data.get(key, default)

    def set(self, key: str, value: Any) -> None:
        with self._lock:
            self._data[key] = value
            self._save_locked()

    def export_to(self, target_path: str) -> bool:
        with self._lock:
            try:
                with open(target_path, "w", encoding="utf-8") as fh:
                    json.dump(self._data, fh, ensure_ascii=False, indent=2)
                return True
            except Exception as exc:
                _LOG.warning("Failed to export config: %s", exc)
                return False

    def import_from(self, source_path: str) -> bool:
        try:
            with open(source_path, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
            if not isinstance(raw, dict):
                return False
            with self._lock:
                merged = dict(self.DEFAULTS)
                for k, v in raw.items():
                    if k in self.DEFAULTS or k in ("pos_x", "pos_y", "manual_width"):
                        merged[k] = v
                self._data = merged
                self._save_locked()
            return True
        except Exception as exc:
            _LOG.warning("Failed to import config: %s", exc)
            return False

    def reset_appearance(self) -> None:
        with self._lock:
            for k in (
                "size_preset",
                "mascot",
                "audio_reactive",
                "show_pixel_cover",
                "mode_lines",
                "show_controls",
                "manual_width",
                "pos_x",
                "pos_y",
            ):
                if k in self.DEFAULTS:
                    self._data[k] = self.DEFAULTS[k]
                else:
                    self._data.pop(k, None)
            self._save_locked()


SHARED_DISK_CACHE = DiskCache()
SHARED_APP_CONFIG = AppConfig()
SHARED_USER_LYRICS = UserLyricsStore()
