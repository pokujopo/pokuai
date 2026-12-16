import tempfile
import unittest
from pathlib import Path

from smartcut.input_source import resolve_input_source


class ResolveInputSourceTests(unittest.TestCase):

    def test_youtube_watch_url(self):
        result = resolve_input_source(
            "https://www.youtube.com/watch?v=abc123"
        )
        self.assertEqual(result["type"], "youtube")

    def test_youtube_short_url(self):
        result = resolve_input_source(
            "https://youtu.be/abc123?t=10"
        )
        self.assertEqual(result["type"], "youtube")

    def test_youtube_shorts_url(self):
        result = resolve_input_source(
            "https://www.youtube.com/shorts/abc123"
        )
        self.assertEqual(result["type"], "youtube")

    def test_youtube_embed_url(self):
        result = resolve_input_source(
            "https://www.youtube.com/embed/abc123"
        )
        self.assertEqual(result["type"], "youtube")

    def test_rejects_non_youtube_url(self):
        with self.assertRaises(ValueError):
            resolve_input_source("https://example.com/video.mp4")

    def test_rejects_http_youtube_url(self):
        with self.assertRaises(ValueError):
            resolve_input_source(
                "http://youtube.com/watch?v=abc123"
            )

    def test_local_video_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.mp4"
            path.write_bytes(b"test-video")

            result = resolve_input_source(str(path))

            self.assertEqual(result["type"], "local_file")
            self.assertEqual(result["path"], str(path.resolve()))

    def test_rejects_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            resolve_input_source(
                "/this/path/does/not/exist/video.mp4"
            )


if __name__ == "__main__":
    unittest.main()
