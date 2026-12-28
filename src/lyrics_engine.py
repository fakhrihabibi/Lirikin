import re
import threading
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import pykakasi
import requests
from deep_translator import GoogleTranslator
from deep_translator.exceptions import TooManyRequests

from src.config import SHARED_DISK_CACHE, DiskCache
from src.logger import get_logger

_LOG = get_logger("lirikin.lyrics")
LRCLIB_GET_URL = "https://lrclib.net/api/get"
LRCLIB_SEARCH_URL = "https://lrclib.net/api/search"
_TIMESTAMP_RE = re.compile(r"\[(\d{1,3}):(\d{2})(?:[.:](\d{1,3}))?\]")
_OFFSET_TAG_RE = re.compile(r"^\[offset:\s*([+-]?\d+)\s*\]$", re.IGNORECASE)
_METADATA_TAG_RE = re.compile(r"^\[[a-zA-Z]+:.*\]$")
_JP_CHAR_RE = re.compile(r"[\u3040-\u309f\u30a0-\u30ff\u4e00-\u9faf]")
_KAKASI_LOCK = threading.Lock()
_KAKASI_INSTANCE = None
_CHUNK_CHAR_LIMIT = 2000
_MAX_MEM_CACHE = 128


def _get_kakasi():
    global _KAKASI_INSTANCE
    if _KAKASI_INSTANCE is None:
        with _KAKASI_LOCK:
            if _KAKASI_INSTANCE is None:
                _KAKASI_INSTANCE = pykakasi.kakasi()
    return _KAKASI_INSTANCE


@dataclass(frozen=True)
class LyricLine:
    timestamp: float
    text: str


@dataclass(frozen=True)
class DisplayRow:
    text: str
    role: str
    timestamp: Optional[float] = None


def parse_lrc(lrc_text: str) -> List[LyricLine]:
    if not lrc_text:
        return []

    offset_sec = 0.0
    parsed: List[LyricLine] = []
    for raw_line in lrc_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        offset_match = _OFFSET_TAG_RE.match(line)
        if offset_match:
            try:
                # LRC spec: positive [offset:+ms] shifts lyrics earlier (subtract from timestamp).
                offset_sec = int(offset_match.group(1)) / 1000.0
            except ValueError:
                pass
            continue

        matches = list(_TIMESTAMP_RE.finditer(line))
        if not matches:
            if _METADATA_TAG_RE.match(line):
                continue
            continue

        lyric_body = _TIMESTAMP_RE.sub("", line).strip()
        display_text = lyric_body if lyric_body else "♪"

        for match in matches:
            minutes = int(match.group(1))
            seconds = int(match.group(2))
            frac_raw = match.group(3)
            if frac_raw is None:
                frac = 0.0
            elif len(frac_raw) == 1:
                frac = int(frac_raw) / 10.0
            elif len(frac_raw) == 2:
                frac = int(frac_raw) / 100.0
            else:
                frac = int(frac_raw) / 1000.0

            timestamp = max(0.0, minutes * 60.0 + seconds + frac - offset_sec)
            parsed.append(LyricLine(timestamp=timestamp, text=display_text))

    parsed.sort(key=lambda item: item.timestamp)
    return parsed


def parse_plain_lyrics(text: str) -> List[LyricLine]:
    """Parse unsynced plain text lyrics into LyricLine entries with 0.0s timestamps."""
    if not text:
        return []
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return [LyricLine(timestamp=0.0, text=ln) for ln in lines]


def compute_line_progress(
    lines: List[LyricLine], position_sec: float, duration_sec: float = 0.0
) -> float:
    if not lines:
        return 0.0
    active_idx = -1
    for idx, line in enumerate(lines):
        if line.timestamp <= position_sec + 0.12:
            active_idx = idx
        else:
            break
    if active_idx < 0:
        return 0.0
    start_ts = lines[active_idx].timestamp
    if active_idx + 1 < len(lines):
        end_ts = lines[active_idx + 1].timestamp
    else:
        end_ts = max(start_ts + 4.0, duration_sec)
    span = max(0.2, end_ts - start_ts)
    return max(0.0, min(1.0, (position_sec - start_ts) / span))


def get_lyric_window(
    lines: List[LyricLine],
    position_sec: float,
    mode_lines: int,
    translations: Optional[List[Optional[str]]] = None,
    show_translation: bool = False,
    romaji_lines: Optional[List[Optional[str]]] = None,
) -> List[DisplayRow]:
    if not lines:
        return []

    active_idx = -1
    for idx, line in enumerate(lines):
        if line.timestamp <= position_sec + 0.12:
            active_idx = idx
        else:
            break

    def _trans(idx: int) -> Optional[str]:
        if (
            not show_translation
            or not translations
            or idx < 0
            or idx >= len(translations)
        ):
            return None
        return translations[idx]

    def _romaji(idx: int) -> Optional[str]:
        if not romaji_lines or idx < 0 or idx >= len(romaji_lines):
            return None
        return romaji_lines[idx]

    if active_idx < 0:
        first = lines[0].text if len(lines) > 0 else ""
        second = lines[1].text if len(lines) > 1 else ""
        t0 = lines[0].timestamp if len(lines) > 0 else None
        t1 = lines[1].timestamp if len(lines) > 1 else None
        if mode_lines == 4:
            return [
                DisplayRow("", "dim"),
                DisplayRow("♪", "active"),
                DisplayRow(first, "dim", t0),
                DisplayRow(second, "dim", t1),
            ]
        return [DisplayRow("♪", "active"), DisplayRow(first, "dim", t0)]

    curr_text = lines[active_idx].text
    curr_ts = lines[active_idx].timestamp
    curr_trans = _trans(active_idx)
    next_1 = lines[active_idx + 1].text if active_idx + 1 < len(lines) else ""
    next_1_ts = lines[active_idx + 1].timestamp if active_idx + 1 < len(lines) else None
    next_1_trans = _trans(active_idx + 1)

    has_any_romaji = any(
        _romaji(i) is not None
        for i in range(max(0, active_idx - 1), min(len(lines), active_idx + 3))
    )

    if has_any_romaji:
        def _append_line(rows_out: List[DisplayRow], idx: int, is_active: bool) -> None:
            if idx < 0 or idx >= len(lines):
                return
            ts = lines[idx].timestamp
            rows_out.append(
                DisplayRow(lines[idx].text, "active" if is_active else "dim", ts)
            )
            rom = _romaji(idx)
            if rom is not None:
                rows_out.append(
                    DisplayRow(rom, "romaji_active" if is_active else "romaji_dim", ts)
                )
            if is_active:
                tr = _trans(idx)
                if tr is not None:
                    rows_out.append(DisplayRow(tr, "translation_active", ts))

        rows: List[DisplayRow] = []
        if mode_lines == 4:
            if active_idx - 1 >= 0:
                _append_line(rows, active_idx - 1, False)
            _append_line(rows, active_idx, True)
            _append_line(rows, active_idx + 1, False)
            _append_line(rows, active_idx + 2, False)
        else:
            _append_line(rows, active_idx, True)
            _append_line(rows, active_idx + 1, False)
        return rows

    if mode_lines == 4:
        has_any_trans = show_translation and (
            curr_trans is not None or next_1_trans is not None
        )
        if has_any_trans:
            return [
                DisplayRow(curr_text, "active", curr_ts),
                DisplayRow(curr_trans or "", "translation_active", curr_ts),
                DisplayRow(next_1, "dim", next_1_ts),
                DisplayRow(next_1_trans or "", "translation_dim", next_1_ts),
            ]

        prev_line = lines[active_idx - 1].text if active_idx - 1 >= 0 else ""
        prev_ts = lines[active_idx - 1].timestamp if active_idx - 1 >= 0 else None
        next_2 = lines[active_idx + 2].text if active_idx + 2 < len(lines) else ""
        next_2_ts = (
            lines[active_idx + 2].timestamp if active_idx + 2 < len(lines) else None
        )
        return [
            DisplayRow(prev_line, "dim", prev_ts),
            DisplayRow(curr_text, "active", curr_ts),
            DisplayRow(next_1, "dim", next_1_ts),
            DisplayRow(next_2, "dim", next_2_ts),
        ]

    if curr_trans is not None:
        return [
            DisplayRow(curr_text, "active", curr_ts),
            DisplayRow(curr_trans, "translation_active", curr_ts),
        ]
    return [
        DisplayRow(curr_text, "active", curr_ts),
        DisplayRow(next_1, "dim", next_1_ts),
    ]


class LyricsClient:
    def __init__(
        self,
        timeout: float = 6.0,
        disk_cache: Optional[DiskCache] = None,
        offline_mode: bool = False,
    ) -> None:
        self._timeout = timeout
        self._local = threading.local()
        self._lock = threading.Lock()
        self._cache: Dict[Tuple[str, str], Optional[List[LyricLine]]] = {}
        self._disk = disk_cache if disk_cache is not None else SHARED_DISK_CACHE
        self._offline_mode = offline_mode

    def _get_session(self) -> requests.Session:
        sess = getattr(self._local, "session", None)
        if sess is None:
            sess = requests.Session()
            sess.headers.update({"User-Agent": "Lirikin/1.0"})
            self._local.session = sess
        return sess

    def set_offline_mode(self, enabled: bool) -> None:
        self._offline_mode = bool(enabled)

    @staticmethod
    def _cache_key(artist: str, title: str) -> Tuple[str, str]:
        return artist.strip().lower(), title.strip().lower()

    @staticmethod
    def _disk_key(artist: str, title: str) -> str:
        return f"{artist.strip().lower()}||{title.strip().lower()}"

    def clear_cache_for(self, artist: str, title: str) -> None:
        key = self._cache_key(artist, title)
        with self._lock:
            self._cache.pop(key, None)
        self._disk.delete_prefix("lyrics", self._disk_key(artist, title))

    def _put_mem_cache(self, key: Tuple[str, str], value: Optional[List[LyricLine]]) -> None:
        with self._lock:
            if key in self._cache:
                self._cache.pop(key)
            self._cache[key] = value
            while len(self._cache) > _MAX_MEM_CACHE:
                self._cache.pop(next(iter(self._cache)), None)

    def get_lyrics(
        self,
        artist: str,
        title: str,
        duration_sec: float = 0.0,
        force_reload: bool = False,
    ) -> Optional[List[LyricLine]]:
        key = self._cache_key(artist, title)
        dkey = self._disk_key(artist, title)
        if not force_reload:
            with self._lock:
                if key in self._cache:
                    return self._cache[key]

        if not force_reload:
            disk_hit = self._disk.get("lyrics", dkey)
            if isinstance(disk_hit, list) and disk_hit:
                restored = [LyricLine(float(ts), str(txt)) for ts, txt in disk_hit]
                self._put_mem_cache(key, restored)
                return restored

        if self._offline_mode:
            return None

        if not artist.strip() and not title.strip():
            return None

        params_list = []
        base_params = {"artist_name": artist.strip(), "track_name": title.strip()}
        if duration_sec > 1.0:
            params_list.append({**base_params, "duration": int(round(duration_sec))})
        params_list.append(base_params)

        lines: Optional[List[LyricLine]] = None
        session = self._get_session()
        for params in params_list:
            try:
                resp = session.get(
                    LRCLIB_GET_URL, params=params, timeout=self._timeout
                )
                if resp.status_code == 404:
                    continue
                resp.raise_for_status()
                payload = resp.json()
                synced = payload.get("syncedLyrics") or ""
                parsed = parse_lrc(synced)
                if parsed:
                    lines = parsed
                    break
            except requests.RequestException as exc:
                _LOG.warning("LRCLIB get failed: %s", exc)
                with self._lock:
                    return self._cache.get(key)

        if lines is None:
            lines = self._search_synced_fallback(artist, title, duration_sec)

        self._put_mem_cache(key, lines)
        if lines:
            self._disk.set(
                "lyrics", dkey, [[line.timestamp, line.text] for line in lines]
            )
        return lines

    def _search_synced_fallback(
        self, artist: str, title: str, duration_sec: float
    ) -> Optional[List[LyricLine]]:
        query = f"{artist.strip()} {title.strip()}".strip()
        if not query:
            return None
        try:
            resp = self._get_session().get(
                LRCLIB_SEARCH_URL, params={"q": query}, timeout=self._timeout
            )
            resp.raise_for_status()
            items = resp.json()
        except requests.RequestException as exc:
            _LOG.warning("LRCLIB search failed: %s", exc)
            return None

        if not isinstance(items, list):
            return None

        target_artist = artist.strip().lower()
        target_title = title.strip().lower()
        candidates = []
        for item in items:
            synced = item.get("syncedLyrics") or ""
            if not synced:
                continue
            item_artist = (item.get("artistName") or "").strip().lower()
            item_title = (item.get("trackName") or "").strip().lower()
            exact = (
                not target_artist
                or target_artist in item_artist
                or item_artist in target_artist
            ) and (
                not target_title
                or target_title in item_title
                or item_title in target_title
            )
            if not exact:
                continue
            dur_diff = (
                abs(float(item.get("duration") or 0.0) - duration_sec)
                if duration_sec > 1.0
                else 0.0
            )
            candidates.append((dur_diff, synced))

        candidates.sort(key=lambda x: x[0])
        for _diff, synced in candidates:
            parsed = parse_lrc(synced)
            if parsed:
                return parsed
        return None


def _normalize(text: str) -> str:
    return " ".join(text.strip().lower().split())


def contains_japanese(text: str) -> bool:
    return bool(text and _JP_CHAR_RE.search(text))


def to_romaji(text: str) -> Optional[str]:
    if not contains_japanese(text):
        return None
    tokens = _get_kakasi().convert(text)
    parts = [tok.get("hepburn", "").strip() for tok in tokens]
    romaji = " ".join(p for p in parts if p)
    return romaji or None


def convert_song_romaji(
    lines: List[LyricLine], artist: str = "", title: str = ""
) -> List[Optional[str]]:
    dkey = (
        f"{artist.strip().lower()}||{title.strip().lower()}"
        if artist or title
        else ""
    )
    if dkey:
        cached = SHARED_DISK_CACHE.get("romaji", dkey)
        if isinstance(cached, list) and len(cached) == len(lines):
            return cached

    result = [
        to_romaji(line.text) if line.text.strip() and line.text.strip() != "♪" else None
        for line in lines
    ]
    if dkey and result:
        SHARED_DISK_CACHE.set("romaji", dkey, result)
    return result


class LyricTranslator:
    def __init__(
        self, disk_cache: Optional[DiskCache] = None, offline_mode: bool = False
    ) -> None:
        self._lock = threading.Lock()
        self._cache: Dict[Tuple[str, str, str], List[Optional[str]]] = {}
        self._disk = disk_cache if disk_cache is not None else SHARED_DISK_CACHE
        self._offline_mode = offline_mode

    def set_offline_mode(self, enabled: bool) -> None:
        self._offline_mode = bool(enabled)

    @staticmethod
    def _cache_key(artist: str, title: str, target_lang: str) -> Tuple[str, str, str]:
        return artist.strip().lower(), title.strip().lower(), target_lang.strip().lower()

    @staticmethod
    def _disk_key(artist: str, title: str, target_lang: str) -> str:
        return f"{artist.strip().lower()}||{title.strip().lower()}||{target_lang.strip().lower()}"

    def clear_cache_for(self, artist: str, title: str) -> None:
        a = artist.strip().lower()
        t = title.strip().lower()
        with self._lock:
            keys = [k for k in self._cache if k[0] == a and k[1] == t]
            for k in keys:
                self._cache.pop(k, None)
        self._disk.delete_prefix("translations", f"{a}||{t}")
        self._disk.delete_prefix("romaji", f"{a}||{t}")

    def _put_mem_cache(
        self, key: Tuple[str, str, str], value: List[Optional[str]]
    ) -> None:
        with self._lock:
            if key in self._cache:
                self._cache.pop(key)
            self._cache[key] = value
            while len(self._cache) > _MAX_MEM_CACHE:
                self._cache.pop(next(iter(self._cache)), None)

    def get_cached(
        self, artist: str, title: str, target_lang: str
    ) -> Optional[List[Optional[str]]]:
        key = self._cache_key(artist, title, target_lang)
        with self._lock:
            if key in self._cache:
                return self._cache[key]
        disk_hit = self._disk.get(
            "translations", self._disk_key(artist, title, target_lang)
        )
        if isinstance(disk_hit, list):
            self._put_mem_cache(key, disk_hit)
            return disk_hit
        return None

    def translate_song(
        self,
        artist: str,
        title: str,
        lines: List[LyricLine],
        target_lang: str,
    ) -> List[Optional[str]]:
        if not lines or target_lang == "original":
            return [None] * len(lines)

        key = self._cache_key(artist, title, target_lang)
        cached = self.get_cached(artist, title, target_lang)
        if cached is not None:
            return cached

        if self._offline_mode:
            return [None] * len(lines)

        results: List[Optional[str]] = [None] * len(lines)
        translatable_indices: List[int] = []
        translatable_texts: List[str] = []

        for idx, line in enumerate(lines):
            txt = line.text.strip()
            if txt and txt != "♪":
                translatable_indices.append(idx)
                translatable_texts.append(txt)

        if not translatable_texts:
            self._put_mem_cache(key, results)
            return results

        translator = GoogleTranslator(source="auto", target=target_lang)
        translated_flat = self._translate_chunked(translator, translatable_texts)

        any_translated = False
        for idx, orig_text, trans_text in zip(
            translatable_indices, translatable_texts, translated_flat, strict=False
        ):
            if trans_text:
                any_translated = True
                if _normalize(trans_text) != _normalize(orig_text):
                    results[idx] = trans_text.strip()

        if any_translated:
            self._put_mem_cache(key, results)
            self._disk.set(
                "translations", self._disk_key(artist, title, target_lang), results
            )
        return results

    def _translate_chunked(
        self, translator: GoogleTranslator, texts: List[str]
    ) -> List[Optional[str]]:
        output: List[Optional[str]] = []
        chunk: List[str] = []
        chunk_len = 0

        for text in texts:
            clean = text.replace("\n", " ").strip()
            if chunk and chunk_len + len(clean) + 1 > _CHUNK_CHAR_LIMIT:
                output.extend(self._translate_single_chunk(translator, chunk))
                chunk = []
                chunk_len = 0
                time.sleep(0.25)
            chunk.append(clean)
            chunk_len += len(clean) + 1

        if chunk:
            output.extend(self._translate_single_chunk(translator, chunk))

        return output

    @staticmethod
    def _translate_with_retry(
        translator: GoogleTranslator, text: str, retries: int = 1
    ) -> Tuple[Optional[str], bool]:
        for attempt in range(retries + 1):
            try:
                return translator.translate(text), False
            except TooManyRequests:
                if attempt < retries:
                    time.sleep(1.0)
                else:
                    return None, True
            except Exception:
                return None, False
        return None, False

    def _translate_single_chunk(
        self, translator: GoogleTranslator, chunk: List[str]
    ) -> List[Optional[str]]:
        if len(chunk) == 1:
            res, _ = self._translate_with_retry(translator, chunk[0])
            return [res]

        joined = "\n".join(chunk)
        translated, rate_limited = self._translate_with_retry(translator, joined)
        if rate_limited:
            return [None] * len(chunk)
        if translated:
            parts = [p for p in translated.splitlines() if p.strip()]
            if len(parts) == len(chunk):
                return parts

        fallback: List[Optional[str]] = []
        for idx, item in enumerate(chunk):
            res, limited = self._translate_with_retry(translator, item)
            if limited:
                fallback.extend([None] * (len(chunk) - idx))
                break
            fallback.append(res)
            time.sleep(0.25)
        return fallback
