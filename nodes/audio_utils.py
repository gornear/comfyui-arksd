"""Audio decoding and WAV encoding for the ArkSD audio nodes.

Ark returns generated audio as a file URL. ComfyUI's AUDIO type is an in-memory
waveform dict, so the downloaded bytes are decoded with ``av`` (a ComfyUI core
dependency) into ``{"waveform": [1, C, N], "sample_rate": int}``.

``encode_wav_data_uri`` is the inverse, used to inline a ComfyUI AUDIO as a
reference for the generation API.
"""

import base64
import io
import wave

import av
import torch

from .constants import AUDIO_MIME, AUDIO_SAMPLE_WIDTH


def _f32_pcm(wav: torch.Tensor) -> torch.Tensor:
    """Convert integer PCM to float32 in [-1, 1], matching ComfyUI's loader."""
    if wav.dtype.is_floating_point:
        return wav
    if wav.dtype == torch.int16:
        return wav.float() / (2 ** 15)
    if wav.dtype == torch.int32:
        return wav.float() / (2 ** 31)
    raise ValueError(f"Unsupported wav dtype: {wav.dtype}")


def decode_audio(data: bytes) -> dict:
    """Decode audio bytes into a ComfyUI AUDIO dict of shape ``[1, C, N]``."""
    with av.open(io.BytesIO(data)) as container:
        if not container.streams.audio:
            raise ValueError("The downloaded file has no audio stream.")
        stream = container.streams.audio[0]
        sample_rate = stream.codec_context.sample_rate
        channels = stream.channels

        frames = []
        for frame in container.decode(streams=stream.index):
            buffer = torch.from_numpy(frame.to_ndarray())
            if buffer.shape[0] != channels:
                buffer = buffer.view(-1, channels).t()
            frames.append(buffer)

        if not frames:
            raise ValueError("No audio frames decoded from the downloaded file.")

        waveform = _f32_pcm(torch.cat(frames, dim=1))

    return {"waveform": waveform.unsqueeze(0), "sample_rate": sample_rate}


def encode_wav_data_uri(waveform, sample_rate: int) -> str:
    """Encode a ``[1, C, N]`` float waveform as a 16-bit PCM WAV data URI."""
    if waveform.dim() == 3:
        channels = int(waveform.shape[1])
        samples = waveform
    elif waveform.dim() == 2:
        channels = int(waveform.shape[0])
        samples = waveform.unsqueeze(0)
    else:
        raise ValueError(f"Unexpected waveform shape {tuple(waveform.shape)}.")

    pcm = (
        samples[0]
        .transpose(0, 1)
        .clamp(0.0, 1.0)
        .mul(32767.0)
        .round()
        .to("cpu")
        .to(torch.int16)
        .numpy()
        .tobytes()
    )

    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as handle:
        handle.setnchannels(channels)
        handle.setsampwidth(AUDIO_SAMPLE_WIDTH)
        handle.setframerate(sample_rate)
        handle.writeframes(pcm)

    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:{AUDIO_MIME};base64,{encoded}"
