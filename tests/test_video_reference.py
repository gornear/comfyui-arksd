"""Local VIDEO references: duration gate, then URL guidance.

Ark accepts a reference video only as a web url or an ``asset://<id>`` asset.
A local file from LoadVideo cannot be inlined, so it is refused up front with
guidance to upload it or host it, instead of failing at the API.
"""

import io
from fractions import Fraction

import pytest
import torch

from nodes import nodes_video
from nodes.constants import MODELS


class FakeComponents:
    def __init__(self, frames: int, fps: int):
        self.frame_rate = Fraction(fps, 1)
        self.images = torch.zeros(frames, 8, 8, 3)


class FakeVideo:
    """Stand-in for ComfyUI's VideoInput with a controllable payload."""

    def __init__(self, payload: bytes, frames: int, fps: int):
        self._payload = payload
        self._frames = frames
        self._fps = fps

    def get_stream_source(self):
        return io.BytesIO(self._payload)

    def get_components(self):
        return FakeComponents(self._frames, self._fps)


def _video(payload: bytes, frames: int = 48, fps: int = 24):
    return FakeVideo(payload, frames, fps)


# ------------------------------------------------------------ url guidance


def test_local_video_is_refused_with_url_guidance():
    with pytest.raises(ValueError) as exc:
        nodes_video._normalize_video(_video(b"small-video-bytes"), 0, MODELS["seedance_2_5"])
    message = str(exc.value)
    assert "asset://" in message
    assert "URL" in message or "url" in message


# -------------------------------------------------------- duration gate


def test_video_over_model_duration_is_refused():
    # 24 fps * 16 s = 384 frames, over the 15 s cap of Seedance 2.0.
    with pytest.raises(ValueError) as exc:
        nodes_video._normalize_video(_video(b"x", frames=384), 0, MODELS["seedance_2_0"])
    assert "15" in str(exc.value)


def test_local_video_within_duration_still_asks_for_url():
    # 24 fps * 10 s = 240 frames, inside the 15 s cap of Seedance 2.0: the
    # duration gate passes, so the URL guidance is what surfaces.
    with pytest.raises(ValueError) as exc:
        nodes_video._normalize_video(_video(b"x", frames=240), 0, MODELS["seedance_2_0"])
    assert "asset://" in str(exc.value)


def test_duration_gate_precedes_url_guidance():
    # 20 s at 24 fps is fine for 2.5 (30 s cap) but over 2.0's 15 s cap, so
    # 2.0 reports the duration first, before the URL guidance.
    frames = 24 * 20
    with pytest.raises(ValueError) as exc:
        nodes_video._normalize_video(_video(b"x", frames=frames), 0, MODELS["seedance_2_0"])
    assert "15" in str(exc.value)
    with pytest.raises(ValueError) as exc25:
        nodes_video._normalize_video(_video(b"x", frames=frames), 0, MODELS["seedance_2_5"])
    assert "asset://" in str(exc25.value)


# ------------------------------------------------------------- strings


def test_string_reference_passes_through():
    """An asset:// id or a public URL is used as-is."""
    assert nodes_video._normalize_video("asset://asset-1", 0, MODELS["seedance_2_5"]) == "asset://asset-1"
    url = "https://example.com/a.mp4"
    assert nodes_video._normalize_video(url, 0, MODELS["seedance_2_5"]) == url


# --------------------------------------------------------------- schema


def test_video_slot_accepts_video_and_string():
    from comfy_api.latest import io

    schema = nodes_video.ArkSDSeedance25.define_schema()
    slot = next(i for i in schema.inputs if i.id == "reference_videos")
    io_type = slot.template.input.get_io_type()
    assert "VIDEO" in io_type
    assert "STRING" in io_type
