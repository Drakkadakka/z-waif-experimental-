"""Tests for the dependency-free music queue primitives."""

import os
import tempfile
import unittest

os.environ.setdefault("ZWAIF_DATA_DIR", tempfile.mkdtemp(prefix="zwaif_test_music_"))

from utils.music_queue import (
    QueueFull,
    Track,
    TrackQueue,
    classify_source,
    format_duration,
    to_yt_dlp_target,
)


class TestClassifySource(unittest.TestCase):
    def test_youtube(self):
        self.assertEqual(classify_source("https://www.youtube.com/watch?v=abc"), "youtube")
        self.assertEqual(classify_source("https://youtu.be/abc"), "youtube")

    def test_direct_url(self):
        self.assertEqual(classify_source("https://example.com/song.mp3"), "url")

    def test_file_by_extension(self):
        self.assertEqual(classify_source("my_song.flac"), "file")

    def test_file_by_existing_path(self):
        path = os.path.join(tempfile.mkdtemp(prefix="zwaif_audio_"), "track.mp3")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("x")
        self.assertEqual(classify_source(path), "file")

    def test_search(self):
        self.assertEqual(classify_source("never gonna give you up"), "search")
        self.assertEqual(classify_source(""), "search")


class TestToYtDlpTarget(unittest.TestCase):
    def test_search_uses_ytsearch(self):
        self.assertEqual(to_yt_dlp_target("lofi beats"), "ytsearch1:lofi beats")

    def test_url_passthrough(self):
        url = "https://youtu.be/abc"
        self.assertEqual(to_yt_dlp_target(url), url)


class TestFormatDuration(unittest.TestCase):
    def test_seconds(self):
        self.assertEqual(format_duration(65), "1:05")

    def test_hours(self):
        self.assertEqual(format_duration(3725), "1:02:05")

    def test_live_and_invalid(self):
        self.assertEqual(format_duration(None), "live")
        self.assertEqual(format_duration(0), "live")
        self.assertEqual(format_duration(-5), "live")


class TestTrackQueue(unittest.TestCase):
    def test_fifo_order(self):
        queue = TrackQueue(max_size=10)
        queue.add(Track(url="a"))
        queue.add(Track(url="b"))
        self.assertEqual(queue.pop_next().url, "a")
        self.assertEqual(queue.pop_next().url, "b")
        self.assertIsNone(queue.pop_next())

    def test_front_insert(self):
        queue = TrackQueue()
        queue.add(Track(url="a"))
        queue.add(Track(url="b"), front=True)
        self.assertEqual(queue.pop_next().url, "b")

    def test_peek_does_not_remove(self):
        queue = TrackQueue()
        queue.add(Track(url="a"))
        self.assertEqual(queue.peek().url, "a")
        self.assertEqual(len(queue), 1)

    def test_queue_full(self):
        queue = TrackQueue(max_size=2)
        queue.add(Track(url="a"))
        queue.add(Track(url="b"))
        with self.assertRaises(QueueFull):
            queue.add(Track(url="c"))

    def test_remove_at(self):
        queue = TrackQueue()
        queue.add(Track(url="a"))
        queue.add(Track(url="b"))
        removed = queue.remove_at(0)
        self.assertEqual(removed.url, "a")
        self.assertEqual(queue.peek().url, "b")
        self.assertIsNone(queue.remove_at(5))

    def test_clear_and_empty(self):
        queue = TrackQueue()
        queue.add(Track(url="a"))
        queue.clear()
        self.assertTrue(queue.is_empty())

    def test_now_playing_field(self):
        queue = TrackQueue()
        self.assertIsNone(queue.now_playing)
        track = Track(url="a", title="Song")
        queue.now_playing = track
        self.assertEqual(queue.now_playing.title, "Song")

    def test_display_includes_requester(self):
        track = Track(url="a", title="Song", duration=200, requester="Alice")
        self.assertIn("Song", track.display())
        self.assertIn("Alice", track.display())
        self.assertIn("3:20", track.display())


if __name__ == "__main__":
    unittest.main()
