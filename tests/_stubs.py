import sys
import types


def install_optional_dependency_stubs() -> None:
    """Install in-memory stubs for uninstalled optional packages so core modules can be imported in unit tests."""
    if "pykakasi" not in sys.modules:
        pykakasi_mod = types.ModuleType("pykakasi")
        pykakasi_mod.kakasi = lambda: types.SimpleNamespace(
            convert=lambda text: [{"hepburn": text}]
        )
        sys.modules["pykakasi"] = pykakasi_mod

    if "deep_translator" not in sys.modules:
        dt_mod = types.ModuleType("deep_translator")

        class _DummyTranslator:
            def __init__(self, source="auto", target="en") -> None:
                self.source = source
                self.target = target

            def translate(self, text: str) -> str:
                return text

        dt_mod.GoogleTranslator = _DummyTranslator
        sys.modules["deep_translator"] = dt_mod

    if "deep_translator.exceptions" not in sys.modules:
        dt_exc = types.ModuleType("deep_translator.exceptions")
        dt_exc.TooManyRequests = type("TooManyRequests", (Exception,), {})
        sys.modules["deep_translator.exceptions"] = dt_exc

    if "winsdk" not in sys.modules and "winrt" not in sys.modules:
        winrt_mod = types.ModuleType("winrt")
        winrt_win = types.ModuleType("winrt.windows")
        winrt_media = types.ModuleType("winrt.windows.media")
        winrt_ctrl = types.ModuleType("winrt.windows.media.control")
        winrt_storage = types.ModuleType("winrt.windows.storage")
        winrt_streams = types.ModuleType("winrt.windows.storage.streams")

        class _PlaybackStatus:
            PLAYING = 4
            PAUSED = 5

        winrt_ctrl.GlobalSystemMediaTransportControlsSessionManager = object
        winrt_ctrl.GlobalSystemMediaTransportControlsSessionPlaybackStatus = _PlaybackStatus
        winrt_streams.DataReader = None

        sys.modules["winrt"] = winrt_mod
        sys.modules["winrt.windows"] = winrt_win
        sys.modules["winrt.windows.media"] = winrt_media
        sys.modules["winrt.windows.media.control"] = winrt_ctrl
        sys.modules["winrt.windows.storage"] = winrt_storage
        sys.modules["winrt.windows.storage.streams"] = winrt_streams
