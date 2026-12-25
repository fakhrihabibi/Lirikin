import json
import os
import threading
from typing import Any, Dict, Optional

APP_NAME = "Lirikin"


def _app_data_dir() -> str:
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, APP_NAME)


def default_cache_path() -> str:
    return os.path.join(_app_data_dir(), "cache.json")


def default_config_path() -> str:
    return os.path.join(_app_data_dir(), "config.json")


class DiskCache:
    """Thread-safe JSON cache for lyrics, translations, romaji, and sync offsets."""

    def __init__(self, path: Optional[str] = None) -> None:
        self._path = path or default_cache_path()
        self._lock = threading.Lock()
        self._data: Dict[str, Dict[str, Any]] = {
            "lyrics": {},
            "translations": {},
            "romaji": {},
            "offsets": {},
        }
        self._load()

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
        except Exception:
            pass

    def _save(self) -> None:
        try:
            os.makedirs(os.path.dirname(self._path), exist_ok=True)
            tmp_path = f"{self._path}.tmp"
            with open(tmp_path, "w", encoding="utf-8") as fh:
                json.dump(self._data, fh, ensure_ascii=False)
            os.replace(tmp_path, self._path)
        except Exception:
            pass

    def get(self, section: str, key: str) -> Any:
        with self._lock:
            return self._data.get(section, {}).get(key)

    def set(self, section: str, key: str, value: Any) -> None:
        with self._lock:
            self._data.setdefault(section, {})[key] = value
            self._save()

    def delete_prefix(self, section: str, prefix: str) -> None:
        with self._lock:
            bucket = self._data.get(section, {})
            keys = [k for k in bucket if k == prefix or k.startswith(f"{prefix}||")]
            if not keys:
                return
            for k in keys:
                bucket.pop(k, None)
            self._save()


class AppConfig:
    """Persistent user preferences stored in %LOCALAPPDATA%/Lirikin/config.json."""

    def __init__(self, path: Optional[str] = None) -> None:
        self._path = path or default_config_path()
        self._data: Dict[str, Any] = {
            "size_preset": "auto",
            "mascot": "cat",
            "audio_reactive": True,
            "show_pixel_cover": True,
        }
        self._load()

    def _load(self) -> None:
        if not os.path.exists(self._path):
            return
        try:
            with open(self._path, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
            if isinstance(raw, dict):
                self._data.update(raw)
        except Exception:
            pass

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self._data[key] = value
        try:
            os.makedirs(os.path.dirname(self._path), exist_ok=True)
            tmp_path = f"{self._path}.tmp"
            with open(tmp_path, "w", encoding="utf-8") as fh:
                json.dump(self._data, fh, ensure_ascii=False, indent=2)
            os.replace(tmp_path, self._path)
        except Exception:
            pass


SHARED_DISK_CACHE = DiskCache()
SHARED_APP_CONFIG = AppConfig()
