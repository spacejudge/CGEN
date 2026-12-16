import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from proxy_generator import build_scale_filter, verify_proxy


class BuildScaleFilterTests(unittest.TestCase):
    def test_landscape_scales_short_edge_to_target(self):
        self.assertEqual(build_scale_filter(3840, 2160), "scale=-2:720")

    def test_portrait_scales_short_edge_to_target(self):
        self.assertEqual(build_scale_filter(1080, 1920), "scale=720:-2")


class VerifyProxyTests(unittest.TestCase):
    def test_accepts_frame_count_difference_of_one(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            proxy_path = Path(temp_dir) / "clip_Proxy.mp4"
            proxy_path.write_bytes(b"proxy")
            source_meta = {"frame_count": 100}
            proxy_meta = {
                "frame_count": 101,
                "width": 1280,
                "height": 720,
                "fps": 24.0,
            }

            with patch("proxy_generator.probe_media", return_value=proxy_meta):
                self.assertTrue(verify_proxy(source_meta, proxy_path))

    def test_rejects_frame_count_difference_greater_than_one(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            proxy_path = Path(temp_dir) / "clip_Proxy.mp4"
            proxy_path.write_bytes(b"proxy")
            source_meta = {"frame_count": 100}
            proxy_meta = {
                "frame_count": 102,
                "width": 1280,
                "height": 720,
                "fps": 24.0,
            }

            with patch("proxy_generator.probe_media", return_value=proxy_meta):
                self.assertFalse(verify_proxy(source_meta, proxy_path))

    def test_rejects_missing_proxy(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            source_meta = {"frame_count": 100}
            proxy_path = Path(temp_dir) / "missing_proxy.mp4"

            self.assertFalse(verify_proxy(source_meta, proxy_path))


if __name__ == "__main__":
    unittest.main()
