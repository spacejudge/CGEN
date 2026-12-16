import json
import subprocess

import pytest

from proxy_generator import build_scale_filter, verify_proxy


def test_build_scale_filter_landscape():
    assert build_scale_filter(3840, 2160) == "scale=-2:720"


def test_build_scale_filter_portrait():
    assert build_scale_filter(1080, 1920) == "scale=720:-2"


@pytest.mark.parametrize(
    ("proxy_frame_count", "expected"),
    [(101, True), (102, False)],
)
def test_verify_proxy_frame_count_parity(tmp_path, monkeypatch, proxy_frame_count, expected):
    proxy_path = tmp_path / "clip_Proxy.mp4"
    proxy_path.write_bytes(b"placeholder; ffprobe is mocked")
    probe_data = {
        "streams": [{
            "width": 1280,
            "height": 720,
            "r_frame_rate": "24/1",
            "nb_frames": str(proxy_frame_count),
            "codec_name": "h264",
        }],
        "format": {"duration": "4.25"},
    }

    def fake_run(command, **kwargs):
        assert command[0] == "ffprobe"
        assert command[-1] == str(proxy_path)
        return subprocess.CompletedProcess(
            command,
            0,
            stdout=json.dumps(probe_data),
            stderr="",
        )

    monkeypatch.setattr(subprocess, "run", fake_run)

    assert verify_proxy({"frame_count": 100}, proxy_path) is expected


def test_verify_proxy_rejects_missing_file(tmp_path, monkeypatch):
    def fail_if_called(*args, **kwargs):
        pytest.fail("ffprobe should not run when the proxy is missing")

    monkeypatch.setattr(subprocess, "run", fail_if_called)

    assert not verify_proxy({"frame_count": 100}, tmp_path / "missing.mp4")
