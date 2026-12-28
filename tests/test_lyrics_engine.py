import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from tests._stubs import install_optional_dependency_stubs

install_optional_dependency_stubs()

from src.config import DiskCache  # noqa: E402
from src.lyrics_engine import (  # noqa: E402
    LyricLine,
    LyricsClient,
    LyricTranslator,
    compute_line_progress,
    get_lyric_window,
    parse_lrc,
)


class TestLyricsParsing(unittest.TestCase):
    def test_valid_timestamps_various_precisions(self) -> None:
        lrc = "[00:05]Line A\n[00:10.5]Line B\n[01:02.34]Line C\n[02:03.456]Line D\n"
        lines = parse_lrc(lrc)
        self.assertEqual(
            lines,
            [
                LyricLine(5.0, "Line A"),
                LyricLine(10.5, "Line B"),
                LyricLine(62.34, "Line C"),
                LyricLine(123.456, "Line D"),
            ],
        )

    def test_multiple_timestamps_per_line(self) -> None:
        lrc = "[00:10.00][01:20.00]Chorus line\n"
        lines = parse_lrc(lrc)
        self.assertEqual(
            lines,
            [
                LyricLine(10.0, "Chorus line"),
                LyricLine(80.0, "Chorus line"),
            ],
        )

    def test_empty_lines_and_blank_lyric_body(self) -> None:
        lrc = "\n   \n[00:15.00]   \n[00:20.00]Hello\n"
        lines = parse_lrc(lrc)
        self.assertEqual(
            lines,
            [
                LyricLine(15.0, "♪"),
                LyricLine(20.0, "Hello"),
            ],
        )

    def test_invalid_timestamps_are_ignored(self) -> None:
        lrc = "No timestamp here\n[ab:cd]Bad\n[00:12.00]Valid\n"
        lines = parse_lrc(lrc)
        self.assertEqual(lines, [LyricLine(12.0, "Valid")])

    def test_duplicate_and_out_of_order_timestamps_sorted(self) -> None:
        lrc = "[00:30.00]Later\n[00:10.00]First\n[00:10.00]Duplicate\n"
        lines = parse_lrc(lrc)
        self.assertEqual([line.timestamp for line in lines], [10.0, 10.0, 30.0])
        self.assertEqual(lines[2].text, "Later")

    def test_offset_metadata_shifts_timestamps_correctly(self) -> None:
        # LRC [offset:+500] shifts lyrics 0.5s earlier; [offset:-500] shifts 0.5s later.
        lrc_pos = "[ar:Artist]\n[offset:500]\n[00:10.00]Line 1\n[00:00.20]Early\n"
        lines_pos = parse_lrc(lrc_pos)
        self.assertEqual(lines_pos[0], LyricLine(0.0, "Early"))
        self.assertEqual(lines_pos[1], LyricLine(9.5, "Line 1"))

        lrc_neg = "[offset:-500]\n[00:10.00]Line 1\n"
        lines_neg = parse_lrc(lrc_neg)
        self.assertEqual(lines_neg, [LyricLine(10.5, "Line 1")])

    def test_offline_mode_prevents_http_requests(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cache = DiskCache(path=os.path.join(tmp, "cache.json"), debounce_sec=0.0)
            client = LyricsClient(disk_cache=cache, offline_mode=True)
            with patch.object(client._get_session(), "get") as mock_get:
                res = client.get_lyrics("Artist", "Song", duration_sec=120.0)
                self.assertIsNone(res)
                mock_get.assert_not_called()

            translator = LyricTranslator(disk_cache=cache, offline_mode=True)
            with patch("src.lyrics_engine.GoogleTranslator") as mock_gt:
                tres = translator.translate_song("Artist", "Song", [LyricLine(1.0, "Hi")], "id")
                self.assertEqual(tres, [None])
                mock_gt.assert_not_called()

    def test_unicode_and_japanese_text(self) -> None:
        lrc = "[00:01.00]君の名は 🌸\n[00:05.00]Halo dunia — café\n"
        lines = parse_lrc(lrc)
        self.assertEqual(lines[0].text, "君の名は 🌸")
        self.assertEqual(lines[1].text, "Halo dunia — café")


class TestLyricsSynchronization(unittest.TestCase):
    def setUp(self) -> None:
        self.lines = [
            LyricLine(10.0, "First"),
            LyricLine(20.0, "Second"),
            LyricLine(30.0, "Third"),
            LyricLine(40.0, "Fourth"),
        ]

    def test_before_first_lyric_and_negative_position(self) -> None:
        rows_neg = get_lyric_window(self.lines, -5.0, mode_lines=2)
        self.assertEqual(rows_neg[0].text, "♪")
        self.assertEqual(rows_neg[0].role, "active")
        self.assertEqual(rows_neg[1].text, "First")
        self.assertEqual(compute_line_progress(self.lines, -5.0, 60.0), 0.0)

    def test_last_lyric_and_beyond_duration(self) -> None:
        rows = get_lyric_window(self.lines, 120.0, mode_lines=2)
        self.assertEqual(rows[0].text, "Fourth")
        self.assertEqual(rows[0].role, "active")
        self.assertEqual(rows[1].text, "")
        prog = compute_line_progress(self.lines, 120.0, 60.0)
        self.assertEqual(prog, 1.0)

    def test_repeated_timestamps_and_seek_transitions(self) -> None:
        dup_lines = [
            LyricLine(10.0, "A"),
            LyricLine(10.0, "B"),
            LyricLine(20.0, "C"),
        ]
        rows_fwd = get_lyric_window(dup_lines, 15.0, mode_lines=2)
        self.assertEqual(rows_fwd[0].text, "B")
        rows_back = get_lyric_window(dup_lines, 5.0, mode_lines=2)
        self.assertEqual(rows_back[0].text, "♪")

    def test_compute_line_progress_midpoint(self) -> None:
        prog = compute_line_progress(self.lines, 15.0, 60.0)
        self.assertAlmostEqual(prog, 0.5, places=3)


class TestLyricsClientAndTranslatorMocked(unittest.TestCase):
    def test_lyrics_client_fetches_and_caches_without_network(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cache = DiskCache(path=os.path.join(tmp, "cache.json"))
            client = LyricsClient(disk_cache=cache)
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_resp.json.return_value = {"syncedLyrics": "[00:02.00]Mocked lyric"}
            mock_resp.raise_for_status.return_value = None

            with patch.object(client._get_session(), "get", return_value=mock_resp) as mock_get:
                first = client.get_lyrics("Artist", "Song", duration_sec=120.0)
                second = client.get_lyrics("Artist", "Song", duration_sec=120.0)
                self.assertEqual(first, [LyricLine(2.0, "Mocked lyric")])
                self.assertEqual(second, first)
                self.assertEqual(mock_get.call_count, 1)

    def test_translator_uses_mock_and_caches_to_isolated_disk(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cache = DiskCache(path=os.path.join(tmp, "cache.json"))
            translator = LyricTranslator(disk_cache=cache)
            lines = [LyricLine(1.0, "Hello"), LyricLine(2.0, "♪"), LyricLine(3.0, "World")]

            with patch("src.lyrics_engine.GoogleTranslator") as mock_gt_cls:
                mock_gt = MagicMock()
                mock_gt.translate.return_value = "Halo\nDunia"
                mock_gt_cls.return_value = mock_gt

                res = translator.translate_song("Artist", "Song", lines, "id")
                self.assertEqual(res, ["Halo", None, "Dunia"])
                cached = translator.get_cached("Artist", "Song", "id")
                self.assertEqual(cached, ["Halo", None, "Dunia"])


if __name__ == "__main__":
    unittest.main()
