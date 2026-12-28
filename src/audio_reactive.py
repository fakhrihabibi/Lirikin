import threading
import time
from typing import Optional, Tuple

import numpy as np

from src.logger import get_logger

try:
    import pyaudiowpatch as pyaudio
except ImportError:
    pyaudio = None

_LOG = get_logger("lirikin.audio")
_MAX_BACKOFF_SEC = 10.0
_ENDPOINT_CHECK_INTERVAL_SEC = 2.5


class AudioReactiveAnalyzer:
    """Captures default Windows WASAPI loopback audio and computes Bass/Mid/Treble FFT.

    Note: Windows WASAPI system loopback captures all audio routed to the default
    output endpoint, not exclusively Spotify Desktop. Audio processing is local-only
    and raw audio is never persisted or transmitted.
    """

    def __init__(self) -> None:
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self._bands: Tuple[float, float, float] = (0.0, 0.0, 0.0)
        self._beat_count = 0
        self._available = False
        self._enabled = True

    @property
    def available(self) -> bool:
        return self._available

    @property
    def enabled(self) -> bool:
        return self._enabled

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        if enabled:
            self.start()
        else:
            self.stop()
            with self._lock:
                self._bands = (0.0, 0.0, 0.0)

    def get_state(self) -> Tuple[Tuple[float, float, float], int, bool]:
        with self._lock:
            return self._bands, self._beat_count, self._available

    def start(self) -> None:
        if not self._enabled or pyaudio is None:
            return
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.5)
        self._available = False

    def _run_loop(self) -> None:
        backoff = 1.0
        while not self._stop_event.is_set() and self._enabled:
            pa = None
            stream = None
            try:
                pa = pyaudio.PyAudio()
                loopback = pa.get_default_wasapi_loopback()
                device_index = int(loopback["index"])
                sample_rate = int(loopback["defaultSampleRate"])
                channels = max(1, int(loopback["maxInputChannels"]))
                chunk_frames = 1024

                stream = pa.open(
                    format=pyaudio.paInt16,
                    channels=channels,
                    rate=sample_rate,
                    frames_per_buffer=chunk_frames,
                    input=True,
                    input_device_index=device_index,
                )
                self._available = True
                backoff = 1.0
                _LOG.info("WASAPI loopback started (rate=%d, ch=%d)", sample_rate, channels)

                window = np.hanning(chunk_frames).astype(np.float32)
                freqs = np.fft.rfftfreq(chunk_frames, d=1.0 / sample_rate)
                bass_mask = (freqs >= 20.0) & (freqs < 250.0)
                mid_mask = (freqs >= 250.0) & (freqs < 2000.0)
                treble_mask = (freqs >= 2000.0) & (freqs <= 8000.0)

                smooth_b, smooth_m, smooth_t = 0.0, 0.0, 0.0
                bass_avg = 0.05
                last_beat_ts = 0.0
                last_endpoint_check = time.monotonic()

                while not self._stop_event.is_set() and self._enabled:
                    now = time.monotonic()
                    if now - last_endpoint_check >= _ENDPOINT_CHECK_INTERVAL_SEC:
                        last_endpoint_check = now
                        try:
                            current_lb = pa.get_default_wasapi_loopback()
                            if int(current_lb["index"]) != device_index:
                                _LOG.info("WASAPI default output endpoint changed; reconnecting")
                                break
                        except Exception:
                            break

                    raw = stream.read(chunk_frames, exception_on_overflow=False)
                    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
                    if channels > 1:
                        samples = samples.reshape(-1, channels).mean(axis=1)
                    if len(samples) != chunk_frames:
                        continue

                    norm = samples / 32768.0
                    # Silence gate to avoid unnecessary FFT work on silent frames
                    if float(np.max(np.abs(norm))) < 1e-4:
                        smooth_b *= 0.72
                        smooth_m *= 0.72
                        smooth_t *= 0.72
                        with self._lock:
                            self._bands = (smooth_b, smooth_m, smooth_t)
                        continue

                    spectrum = np.abs(np.fft.rfft(norm * window))

                    b_val = float(np.mean(spectrum[bass_mask])) if np.any(bass_mask) else 0.0
                    m_val = float(np.mean(spectrum[mid_mask])) if np.any(mid_mask) else 0.0
                    t_val = (
                        float(np.mean(spectrum[treble_mask])) if np.any(treble_mask) else 0.0
                    )

                    b_norm = min(1.0, b_val / 18.0)
                    m_norm = min(1.0, m_val / 7.5)
                    t_norm = min(1.0, t_val / 3.0)

                    smooth_b = max(b_norm, smooth_b * 0.72)
                    smooth_m = max(m_norm, smooth_m * 0.72)
                    smooth_t = max(t_norm, smooth_t * 0.72)

                    bass_avg = bass_avg * 0.92 + b_norm * 0.08
                    beat_hit = (
                        b_norm > max(0.28, bass_avg * 1.45)
                        and (now - last_beat_ts) >= 0.22
                    )
                    if beat_hit:
                        last_beat_ts = now

                    with self._lock:
                        self._bands = (smooth_b, smooth_m, smooth_t)
                        if beat_hit:
                            self._beat_count += 1
            except Exception as exc:
                self._available = False
                _LOG.warning("WASAPI loopback stream error: %s", exc)
            finally:
                if stream is not None:
                    try:
                        stream.stop_stream()
                        stream.close()
                    except Exception:
                        pass
                if pa is not None:
                    try:
                        pa.terminate()
                    except Exception:
                        pass
                self._available = False
                with self._lock:
                    self._bands = (0.0, 0.0, 0.0)

            if not self._stop_event.is_set() and self._enabled:
                self._stop_event.wait(timeout=backoff)
                backoff = min(_MAX_BACKOFF_SEC, backoff * 2.0)
