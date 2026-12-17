"""The save-video node must honour the audio codec the user picked."""

import numpy as np
import pytest

import av

from nodes import video_save


def _audio_codec_of(path):
    with av.open(str(path)) as container:
        return [stream.codec_context.name for stream in container.streams.audio]


@pytest.mark.parametrize("container,ext", [("mp4", "mp4"), ("mkv", "mkv")])
@pytest.mark.parametrize("audio_codec,expected", [
    ("flac", "flac"),
    ("mp3", "mp3float"),
    ("aac", "aac"),
])
def test_every_container_audio_combination_writes_a_readable_file(tmp_path, container, ext, audio_codec, expected):
    from comfy_api.latest._input_impl.video_types import VideoFromFile

    source = _source_file(tmp_path)
    path = tmp_path / f"out.{ext}"
    video_save.write_video(
        str(path),
        VideoFromFile(str(source)),
        container=container,
        video_codec="h264",
        preset="fastest",
        crf=23,
        audio_codec=audio_codec,
        audio_quality="V0",
    )
    assert path.stat().st_size > 0
    assert _audio_codec_of(path) == [expected]


def test_video_without_audio_still_writes(tmp_path):
    from comfy_api.latest._input_impl.video_types import VideoFromFile

    source = _source_file(tmp_path, audio=False)
    path = tmp_path / "silent.mp4"
    video_save.write_video(
        str(path),
        VideoFromFile(str(source)),
        container="mp4", video_codec="h264", preset="fastest", crf=23,
        audio_codec="flac", audio_quality="V0",
    )
    assert _audio_codec_of(path) == []


def test_metadata_survives_the_mp4_write(tmp_path):
    from comfy_api.latest._input_impl.video_types import VideoFromFile

    source = _source_file(tmp_path, audio=False)
    path = tmp_path / "tagged.mp4"
    video_save.write_video(
        str(path),
        VideoFromFile(str(source)),
        container="mp4", video_codec="h264", preset="fastest", crf=23,
        audio_codec="flac", audio_quality="V0",
        metadata={"prompt": '{"1": {}}'},
    )
    with av.open(str(path)) as container:
        assert container.metadata.get("prompt") == '{"1": {}}'


def test_missing_hardware_encoder_falls_back_to_software(tmp_path, monkeypatch):
    from comfy_api.latest._input_impl.video_types import VideoFromFile

    seen = {}
    real = video_save.pick_video_encoder

    def no_nvenc(candidates, width, height, frame_rate, options_for):
        seen["candidates"] = candidates
        return real([name for name in candidates if "_nvenc" not in name], width, height, frame_rate, options_for)

    monkeypatch.setattr(video_save, "pick_video_encoder", no_nvenc)
    source = _source_file(tmp_path, audio=False)
    path = tmp_path / "fallback.mp4"
    video_save.write_video(
        str(path),
        VideoFromFile(str(source)),
        container="mp4", video_codec="h264", preset="fastest", crf=23,
        audio_codec="flac", audio_quality="V0",
    )
    assert seen["candidates"][0] == "h264_nvenc"
    assert path.stat().st_size > 0
    with av.open(str(path)) as container:
        assert container.streams.video[0].codec_context.name == "h264"


def _source_file(tmp_path, *, audio=True):
    """Write an h264+aac mp4 and return its path."""
    path = tmp_path / "source.mp4"
    with av.open(str(path), mode="w", format="mp4") as out:
        vs = out.add_stream("libx264", rate=10)
        vs.width, vs.height, vs.pix_fmt = 64, 64, "yuv420p"
        aus = out.add_stream("aac", rate=44100, layout="stereo") if audio else None
        for i in range(10):
            arr = np.zeros((64, 64, 3), dtype=np.uint8)
            arr[:, :, 0] = i * 20
            frame = av.VideoFrame.from_ndarray(arr, format="rgb24")
            frame.pts = i
            for packet in vs.encode(frame.reformat(format="yuv420p")):
                out.mux(packet)
        for packet in vs.encode(None):
            out.mux(packet)
        if aus is not None:
            samples = 44100
            wave = np.zeros((2, samples), dtype=np.float32)
            wave[0] = np.sin(np.linspace(0, 400, samples))
            af = av.AudioFrame.from_ndarray(wave, format="fltp", layout="stereo")
            af.sample_rate = 44100
            af.pts = 0
            for packet in aus.encode(af):
                out.mux(packet)
            for packet in aus.encode(None):
                out.mux(packet)
    return path


def _stream_codecs(path):
    with av.open(str(path)) as container:
        return [(s.type, s.codec_context.name) for s in container.streams]


@pytest.mark.parametrize("video_codec,audio_codec,expected", [
    ("direct", "direct", [("video", "h264"), ("audio", "aac")]),
    ("direct", "flac", [("video", "h264"), ("audio", "flac")]),
    ("h264", "direct", [("video", "h264"), ("audio", "aac")]),
    ("h264", "flac", [("video", "h264"), ("audio", "flac")]),
])
def test_direct_and_reencode_combinations(tmp_path, video_codec, audio_codec, expected):
    from comfy_api.latest._input_impl.video_types import VideoFromFile

    source = _source_file(tmp_path)
    out_path = tmp_path / "out.mkv"
    video_save.write_video(
        str(out_path),
        VideoFromFile(str(source)),
        container="mkv",
        video_codec=video_codec,
        preset="fastest",
        crf=23,
        audio_codec=audio_codec,
        audio_quality="V0",
    )
    assert out_path.stat().st_size > 0
    assert _stream_codecs(out_path) == expected


def test_h265_reencode_writes_hevc(tmp_path):
    from comfy_api.latest._input_impl.video_types import VideoFromFile

    source = _source_file(tmp_path)
    out_path = tmp_path / "out.mp4"
    video_save.write_video(
        str(out_path),
        VideoFromFile(str(source)),
        container="mp4",
        video_codec="h265",
        preset="fastest",
        crf=23,
        audio_codec="direct",
        audio_quality="V0",
    )
    assert _stream_codecs(out_path) == [("video", "hevc"), ("audio", "aac")]


def test_direct_without_audio_writes_video_only(tmp_path):
    from comfy_api.latest._input_impl.video_types import VideoFromFile

    source = _source_file(tmp_path, audio=False)
    out_path = tmp_path / "out.mp4"
    video_save.write_video(
        str(out_path),
        VideoFromFile(str(source)),
        container="mp4",
        video_codec="direct",
        preset="fastest",
        crf=23,
        audio_codec="direct",
        audio_quality="V0",
    )
    assert _stream_codecs(out_path) == [("video", "h264")]


def test_source_without_frame_rate_still_reencodes(tmp_path):
    """A source stream that reports no frame rate must not crash the re-encode path."""
    from nodes import video_save

    class FakeCodecContext:
        width = 64
        height = 64

    class FakeStream:
        codec_context = FakeCodecContext()
        average_rate = None

    class FakeOut:
        def add_stream(self, encoder, rate):
            assert rate is not None, "a missing frame rate must fall back to a value"
            return FakeStream()

    stream = video_save._add_video_stream(FakeOut(), FakeStream(), "h264", "fastest", 23)
    assert stream is not None


def test_last_audio_stream_skips_undecodable_streams():
    """A stream FFmpeg has no decoder for has no codec context and must be skipped."""
    from nodes import video_save

    class FakeStream:
        def __init__(self, codec_context):
            self.codec_context = codec_context

    class FakeStreams:
        audio = [FakeStream(object()), FakeStream(None)]

    class FakeSrc:
        streams = FakeStreams()

    assert video_save._last_audio_stream(FakeSrc()) is FakeStreams.audio[0]


def test_last_audio_stream_returns_none_without_audio():
    from nodes import video_save

    class FakeStreams:
        audio = []

    class FakeSrc:
        streams = FakeStreams()

    assert video_save._last_audio_stream(FakeSrc()) is None
