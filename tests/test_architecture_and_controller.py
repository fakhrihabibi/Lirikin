import ast
import os
import tempfile
import time
import unittest
from unittest.mock import patch

from PyQt6.QtWidgets import QApplication

from src.audio_reactive import AudioReactiveAnalyzer
from src.config import AppConfig
from src.lyrics_engine import LyricLine
from src.main import AppController
from src.mascot import _get_mascot_pixmap
from src.media_session import MediaSnapshot
from src.ui.widget import LirikinWidget


class TestArchitectureAndController(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._app = QApplication.instance() or QApplication([])

    def test_core_modules_have_no_pyqt6_dependency(self) -> None:
        core_files = (
            "src/config.py",
            "src/logger.py",
            "src/lyrics_engine.py",
            "src/media_session.py",
            "src/audio_reactive.py",
        )
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        for rel in core_files:
            with open(os.path.join(root, rel), "r", encoding="utf-8") as fh:
                tree = ast.parse(fh.read(), filename=rel)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertFalse(alias.name.startswith("PyQt6"), f"{rel} imports {alias.name}")
                elif isinstance(node, ast.ImportFrom) and node.module:
                    self.assertFalse(node.module.startswith("PyQt6"), f"{rel} imports {node.module}")

    def test_mascot_sprite_cache_is_bounded(self) -> None:
        self.assertEqual(_get_mascot_pixmap.cache_info().maxsize, 128)

    def test_hidden_widget_suspends_and_restores_animation_timer(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = AppConfig(path=os.path.join(tmp, "config.json"))
            w = LirikinWidget(config=cfg)
            w.show()
            self._app.processEvents()
            self.assertTrue(w._anim_timer.isActive())
            w.hide()
            self._app.processEvents()
            self.assertFalse(w._anim_timer.isActive())
            w.show()
            self._app.processEvents()
            self.assertTrue(w._anim_timer.isActive())
            w.close()

    def test_controller_rejects_stale_lyrics_and_translation_responses(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = AppConfig(path=os.path.join(tmp, "config.json"))
            w = LirikinWidget(config=cfg)
            ctrl = AppController(w)
            ctrl._current_track = ("Artist A", "Song A")
            ctrl._lyrics_req_id = 5
            ctrl._trans_req_id = 3

            # Stale req_id=4 must be ignored
            ctrl._handle_lyrics_loaded(4, "Artist A", "Song A", [LyricLine(1.0, "Stale")], None)
            self.assertIsNone(ctrl._current_lyrics)

            # Matching req_id=5 accepted (patch _translate_async so _trans_req_id stays 3)
            with patch.object(ctrl, "_translate_async"):
                ctrl._handle_lyrics_loaded(5, "Artist A", "Song A", [LyricLine(1.0, "Fresh")], [None])
            self.assertEqual(ctrl._current_lyrics, [LyricLine(1.0, "Fresh")])

            # Stale translation req_id=2 rejected
            ctrl._handle_translations_loaded(2, "Artist A", "Song A", "id", ["Usang"])
            self.assertIsNone(ctrl._current_translations)

            # Matching translation req_id=3 accepted
            ctrl._handle_translations_loaded(3, "Artist A", "Song A", "id", ["Segar"])
            self.assertEqual(ctrl._current_translations, ["Segar"])
            w.close()

    def test_optimistic_seek_not_cleared_by_stale_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = AppConfig(path=os.path.join(tmp, "config.json"))
            w = LirikinWidget(config=cfg)
            ctrl = AppController(w)
            ctrl._optimistic_seek = (120.0, time.perf_counter())
            stale_snap = MediaSnapshot(
                title="Song", artist="Artist", is_playing=True,
                position_sec=10.0, duration_sec=200.0, has_session=True,
                captured_perf=time.perf_counter(),
            )
            with patch.object(ctrl, "_fetch_lyrics_async"):
                ctrl._handle_snapshot(stale_snap)
            self.assertIsNotNone(ctrl._optimistic_seek)
            w.close()

    def test_config_export_import_and_reset_appearance(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = AppConfig(path=os.path.join(tmp, "config.json"))
            cfg.set("size_preset", "large")
            cfg.set("mascot", "bunny")
            exp_path = os.path.join(tmp, "export.json")
            self.assertTrue(cfg.export_to(exp_path))

            cfg.reset_appearance()
            self.assertEqual(cfg.get("size_preset"), "auto")
            self.assertEqual(cfg.get("mascot"), "cat")

            self.assertTrue(cfg.import_from(exp_path))
            self.assertEqual(cfg.get("size_preset"), "large")
            self.assertEqual(cfg.get("mascot"), "bunny")

    def test_audio_analyzer_graceful_degradation_on_device_failure(self) -> None:
        analyzer = AudioReactiveAnalyzer()
        with patch("src.audio_reactive.pyaudio") as mock_pa:
            mock_pa.PyAudio.side_effect = RuntimeError("No audio device")
            analyzer.start()
            time.sleep(0.15)
            bands, _beats, avail = analyzer.get_state()
            self.assertFalse(avail)
            self.assertEqual(bands, (0.0, 0.0, 0.0))
            analyzer.stop()


if __name__ == "__main__":
    unittest.main()
