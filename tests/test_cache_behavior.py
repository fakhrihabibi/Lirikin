import json
import os
import tempfile
import threading
import unittest

from src.config import AppConfig, DiskCache, UserLyricsStore


class TestCacheBehavior(unittest.TestCase):
    def test_missing_cache_file_initializes_empty(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "missing_cache.json")
            cache = DiskCache(path=path, debounce_sec=0.0)
            self.assertIsNone(cache.get("lyrics", "a||b"))

    def test_invalid_json_does_not_crash_and_recovers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "corrupt.json")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("{not valid json!!!")
            cache = DiskCache(path=path, debounce_sec=0.0)
            self.assertIsNone(cache.get("lyrics", "any"))
            cache.set("offsets", "artist||title", 0.4)
            cache.flush()
            reloaded = DiskCache(path=path, debounce_sec=0.0)
            self.assertEqual(reloaded.get("offsets", "artist||title"), 0.4)

    def test_debounced_write_persists_on_flush_and_bounds_entries(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "bounded.json")
            cache = DiskCache(path=path, debounce_sec=5.0, max_entries_per_section=10)
            for i in range(15):
                cache.set("lyrics", f"a||{i}", [[1.0, f"line {i}"]])
            cache.set("offsets", "a||0", 0.5)
            cache.flush()

            reloaded = DiskCache(path=path, debounce_sec=0.0)
            self.assertIsNone(reloaded.get("lyrics", "a||0"))
            self.assertIsNotNone(reloaded.get("lyrics", "a||14"))
            # Offsets are never evicted as disposable cache
            self.assertEqual(reloaded.get("offsets", "a||0"), 0.5)

    def test_user_lyrics_store_survives_disposable_clear(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cache = DiskCache(path=os.path.join(tmp, "cache.json"), debounce_sec=0.0)
            ustore = UserLyricsStore(path=os.path.join(tmp, "user_lyrics.json"))
            ustore.set("Artist", "Song", {"lines": [[1.0, "Custom lyric"]]})
            cache.set("lyrics", "artist||song", [[1.0, "Cached"]])
            cache.clear_disposable_cache()
            self.assertIsNone(cache.get("lyrics", "artist||song"))
            self.assertIsNotNone(ustore.get("Artist", "Song"))

    def test_unicode_persistence_and_existing_data_preservation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "cache.json")
            cache = DiskCache(path=path)
            cache.set("lyrics", "yoasobi||idol", [[1.0, "無敵の笑顔で荒らすメディア 🎤"]])
            cache.set("offsets", "yoasobi||idol", -0.2)
            cache.flush()

            reloaded = DiskCache(path=path)
            self.assertEqual(
                reloaded.get("lyrics", "yoasobi||idol"),
                [[1.0, "無敵の笑顔で荒らすメディア 🎤"]],
            )
            self.assertEqual(reloaded.get("offsets", "yoasobi||idol"), -0.2)

    def test_atomic_replacement_leaves_no_tmp_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "cache.json")
            cache = DiskCache(path=path)
            cache.set("offsets", "a||b", 1.2)
            cache.flush()
            self.assertTrue(os.path.exists(path))
            self.assertFalse(os.path.exists(f"{path}.tmp"))

    def test_concurrent_access_preserves_valid_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "concurrent.json")
            cache = DiskCache(path=path)
            errors = []

            def worker(idx: int) -> None:
                try:
                    for j in range(10):
                        cache.set("offsets", f"artist_{idx}||song_{j}", float(idx + j))
                        _ = cache.get("offsets", f"artist_{idx}||song_{j}")
                except Exception as exc:  # pragma: no cover
                    errors.append(exc)

            threads = [threading.Thread(target=worker, args=(i,)) for i in range(4)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()

            cache.flush()
            self.assertEqual(errors, [])
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            self.assertEqual(len(data["offsets"]), 40)

    def test_app_config_read_write_isolated(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "config.json")
            cfg = AppConfig(path=path)
            self.assertEqual(cfg.get("size_preset"), "auto")
            cfg.set("size_preset", "medium")
            cfg2 = AppConfig(path=path)
            self.assertEqual(cfg2.get("size_preset"), "medium")


if __name__ == "__main__":
    unittest.main()
