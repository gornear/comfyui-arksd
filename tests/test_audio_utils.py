import io
import wave

import torch

from nodes import audio_utils


def _wav_bytes(seconds=0.1, rate=16000, channels=1):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as h:
        h.setnchannels(channels)
        h.setsampwidth(2)
        h.setframerate(rate)
        h.writeframes(b"\x00\x00" * int(rate * seconds) * channels)
    return buf.getvalue()


def test_decode_audio_shape_and_rate():
    audio = audio_utils.decode_audio(_wav_bytes())
    assert audio["sample_rate"] == 16000
    assert audio["waveform"].dim() == 3
    assert audio["waveform"].shape[0] == 1
    assert audio["waveform"].shape[1] == 1


def test_decode_audio_stereo():
    audio = audio_utils.decode_audio(_wav_bytes(channels=2))
    assert audio["waveform"].shape[1] == 2


def test_encode_wav_data_uri_roundtrip():
    uri = audio_utils.encode_wav_data_uri(torch.zeros(1, 1, 1600), 16000)
    assert uri.startswith("data:audio/wav;base64,")
