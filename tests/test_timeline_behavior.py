import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from tests._stubs import install_optional_dependency_stubs

install_optional_dependency_stubs()

from src.media_session import _compute_position, _is_spotify_session  # noqa: E402


class TestTimelineBehavior(unittest.TestCase):
    def test_is_spotify_session_matching(self) -> None:
        self.assertTrue(_is_spotify_session("Spotify.exe"))
        self.assertTrue(_is_spotify_session("SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify"))
        self.assertFalse(_is_spotify_session("chrome.exe"))
        self.assertFalse(_is_spotify_session(""))

    def test_paused_playback_does_not_extrapolate(self) -> None:
        timeline = SimpleNamespace(
            position=timedelta(seconds=45.0),
            end_time=timedelta(seconds=200.0),
            last_updated_time=datetime.now(timezone.utc) - timedelta(seconds=10.0),
        )
        pos, end = _compute_position(timeline, is_playing=False)
        self.assertEqual(pos, 45.0)
        self.assertEqual(end, 200.0)

    def test_playing_playback_extrapolates_and_clamps_to_duration(self) -> None:
        timeline = SimpleNamespace(
            position=timedelta(seconds=195.0),
            end_time=timedelta(seconds=200.0),
            last_updated_time=datetime.now(timezone.utc) - timedelta(seconds=10.0),
        )
        pos, end = _compute_position(timeline, is_playing=True)
        self.assertEqual(pos, 200.0)
        self.assertEqual(end, 200.0)

    def test_300_second_boundary_extrapolates_without_snap_back(self) -> None:
        # Fixed F-04: playing past 300s without a GSMTC timeline update continues
        # extrapolating smoothly and clamps to end_time without snapping backward.
        now_utc = datetime.now(timezone.utc)
        timeline_299 = SimpleNamespace(
            position=timedelta(seconds=10.0),
            end_time=timedelta(seconds=600.0),
            last_updated_time=now_utc - timedelta(seconds=299.0),
        )
        pos_299, _ = _compute_position(timeline_299, is_playing=True, now_utc=now_utc)
        self.assertAlmostEqual(pos_299, 309.0, places=2)

        timeline_301 = SimpleNamespace(
            position=timedelta(seconds=10.0),
            end_time=timedelta(seconds=600.0),
            last_updated_time=now_utc - timedelta(seconds=301.0),
        )
        pos_301, _ = _compute_position(timeline_301, is_playing=True, now_utc=now_utc)
        self.assertAlmostEqual(pos_301, 311.0, places=2)

    def test_naive_last_updated_time_handled_as_utc(self) -> None:
        naive_utc = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=5.0)
        timeline = SimpleNamespace(
            position=timedelta(seconds=20.0),
            end_time=timedelta(seconds=180.0),
            last_updated_time=naive_utc,
        )
        pos, _ = _compute_position(timeline, is_playing=True)
        self.assertGreaterEqual(pos, 24.5)
        self.assertLessEqual(pos, 26.5)


if __name__ == "__main__":
    unittest.main()
