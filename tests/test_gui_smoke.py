import os
import tempfile
import unittest

from PyQt6.QtWidgets import QApplication

from src.config import AppConfig
from src.lyrics_engine import DisplayRow
from src.ui.widget import LirikinWidget


class TestGuiSmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._app = QApplication.instance() or QApplication([])

    def test_widget_lifecycle_and_rendering_isolated(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = AppConfig(path=os.path.join(tmp, "config.json"))
            w = LirikinWidget(config=cfg)
            w.show()
            w.set_lyrics_display(
                [
                    DisplayRow("Test active lyric line", "active", 1.0),
                    DisplayRow("Test romaji line", "romaji_active", 1.0),
                ]
            )
            w.set_size_preset("medium")
            w.set_mascot("fox")
            w.switch_mode()
            w.repaint()
            self._app.processEvents()
            w.hide()
            w.close()


if __name__ == "__main__":
    unittest.main()
