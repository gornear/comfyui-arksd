"""Write a VIDEO to disk with a user-chosen audio codec.

ComfyUI's own ``VideoInput.save_to`` hardcodes the audio stream to aac (or opus
for webm), so there is no way to keep a lossless soundtrack through the official
output nodes. This writes the container itself with PyAV.
"""

import json
import logging
import os
from fractions import Fraction

import av
import folder_paths

from comfy.cli_args import args
from comfy_api.latest import io, ui

from .video_utils import (
    AV1_ENCODERS,
    H264_ENCODERS,
    H265_ENCODERS,
    PRESETS,
    pick_video_encoder,
    video_encoder_options,
)

LOGGER = logging.getLogger("arksd")

AUDIO_ENCODERS = {"flac": "flac", "mp3": "libmp3lame", "aac": "aac"}

AUDIO_LAYOUTS = {1: "mono", 2: "stereo", 6: "5.1"}

VIDEO_ENCODERS = {"h264": H264_ENCODERS, "h265": H265_ENCODERS, "av1": AV1_ENCODERS}


def write_video(
    path: str,
    video,
    container: str,
    video_codec: str,
    preset: str,
    crf: int,
    audio_codec: str,
    audio_quality: str,
    metadata: dict | None = None,
) -> None:
    """Write ``video`` into ``path``, copying or re-encoding each track.

    A track whose codec is ``direct`` is stream-copied; any other codec is
    decoded and re-encoded. Both tracks are walked in one ``demux`` pass, so
    the source is read once and the output is muxed in a single container.
    """
    open_kwargs = {"mode": "w", "format": "mp4" if container == "mp4" else "matroska"}
    if container == "mp4":
        # Without this ffmpeg drops non-standard metadata tags from isobmff.
        open_kwargs["options"] = {"movflags": "use_metadata_tags"}

    with av.open(video.get_stream_source(), mode="r") as src, av.open(path, **open_kwargs) as out:
        if metadata:
            for key, value in metadata.items():
                out.metadata[key] = value if isinstance(value, str) else json.dumps(value)

        vin = src.streams.video[0] if src.streams.video else None
        ain = _last_audio_stream(src)

        vout = _add_video_stream(out, vin, video_codec, preset, crf)
        aout = _add_audio_stream(out, ain, audio_codec, audio_quality)

        for packet in src.demux():
            if packet.dts is None:
                continue
            if vin is not None and packet.stream is vin:
                if video_codec == "direct":
                    packet.stream = vout
                    out.mux(packet)
                else:
                    for frame in packet.decode():
                        for encoded in vout.encode(frame):
                            out.mux(encoded)
            elif ain is not None and packet.stream is ain:
                if audio_codec == "direct":
                    packet.stream = aout
                    out.mux(packet)
                else:
                    for frame in packet.decode():
                        for encoded in aout.encode(frame):
                            out.mux(encoded)

        if video_codec != "direct" and vout is not None:
            for packet in vout.encode(None):
                out.mux(packet)
        if audio_codec != "direct" and aout is not None:
            for packet in aout.encode(None):
                out.mux(packet)


def _last_audio_stream(src):
    """Return the last decodable audio stream, or None when there is none.

    Streams FFmpeg has no decoder for have no codec context; decoding their
    packets crashes the process, so they are skipped.
    """
    return next((s for s in reversed(src.streams.audio) if s.codec_context is not None), None)


def _add_video_stream(out, vin, video_codec, preset, crf):
    """Add the video stream, or return None when the source has no video."""
    if vin is None:
        return None
    if video_codec == "direct":
        return out.add_stream_from_template(template=vin, opaque=True)
    frame_rate = vin.average_rate or Fraction(1)
    candidates = VIDEO_ENCODERS[video_codec]
    encoder = pick_video_encoder(
        candidates,
        vin.codec_context.width,
        vin.codec_context.height,
        frame_rate,
        lambda name: video_encoder_options(name, crf, preset),
    )
    if encoder is None:
        encoder = candidates[-1]
        LOGGER.info("[ArkSD] no hardware encoder available, saving with %s", encoder)
    stream = out.add_stream(encoder, rate=frame_rate)
    stream.width = vin.codec_context.width
    stream.height = vin.codec_context.height
    stream.pix_fmt = "yuv420p"
    stream.options = video_encoder_options(encoder, crf, preset)
    return stream


def _add_audio_stream(out, ain, audio_codec, audio_quality):
    """Add the audio stream, or return None when the source has no audio."""
    if ain is None:
        return None
    if audio_codec == "direct":
        return out.add_stream_from_template(template=ain, opaque=True)
    sample_rate = ain.codec_context.sample_rate
    channels = ain.codec_context.channels
    layout = AUDIO_LAYOUTS.get(channels, "stereo")
    stream = out.add_stream(AUDIO_ENCODERS[audio_codec], rate=sample_rate, layout=layout)
    if audio_codec == "mp3":
        if audio_quality == "V0":
            stream.codec_context.qscale = 1
        else:
            stream.bit_rate = int(audio_quality.rstrip("k")) * 1000
    return stream


class ArkSD_SaveVideo(io.ComfyNode):
    """Save a video, choosing the audio codec instead of always getting aac."""

    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="ArkSD_SaveVideo",
            display_name="ArkSD Save Video",
            category="api node/ArkSD",
            description=(
                "Save a video to the output directory with a selectable audio codec. "
                "The official Save Video node always writes aac, so a lossless track cannot survive it."
            ),
            inputs=[
                io.Video.Input("video", tooltip="The video to save."),
                io.String.Input(
                    "filename_prefix",
                    default="video/ArkSD",
                    tooltip="The prefix for the file to save. May include formatting tokens such as %date:yyyy-MM-dd%.",
                ),
                io.Combo.Input(
                    "container",
                    options=["mp4", "mkv"],
                    default="mp4",
                    tooltip="Both containers carry every audio codec on offer.",
                ),
                io.Combo.Input(
                    "video_codec",
                    options=["direct", "h264", "h265", "av1"],
                    default="direct",
                    tooltip="direct copies the video stream without re-encoding; h264 is the safe re-encode, h265 and av1 are smaller at the same quality but slower.",
                ),
                io.Combo.Input(
                    "preset",
                    options=PRESETS,
                    default="medium",
                    tooltip="Faster presets encode quickly and produce larger files.",
                ),
                io.Int.Input(
                    "crf",
                    default=23,
                    min=0,
                    max=51,
                    tooltip="Lower keeps more detail and makes a larger file. Used for both hardware and software encoding.",
                ),
                io.DynamicCombo.Input(
                    "audio_codec",
                    options=[
                        io.DynamicCombo.Option("direct", []),
                        io.DynamicCombo.Option("flac", []),
                        io.DynamicCombo.Option(
                            "mp3",
                            [
                                io.Combo.Input(
                                    "quality",
                                    options=["V0", "128k", "320k"],
                                    default="V0",
                                    tooltip="V0 is variable bitrate at about 245 kbps; the others are constant bitrate.",
                                ),
                            ],
                        ),
                        io.DynamicCombo.Option("aac", []),
                    ],
                    tooltip="direct copies the audio stream without re-encoding; flac is lossless, mp3 and aac are lossy. flac is saved at 16-bit.",
                ),
            ],
            hidden=[io.Hidden.prompt, io.Hidden.extra_pnginfo],
            is_output_node=True,
            outputs=[io.Video.Output("video", tooltip="The input video, unchanged.")],
        )

    @staticmethod
    def resolve_save_args(audio_codec) -> tuple[str, str]:
        """Return the chosen codec and quality from the dynamic combo value."""
        if isinstance(audio_codec, dict):
            return audio_codec.get("audio_codec", "flac"), audio_codec.get("quality", "V0")
        return audio_codec, "V0"

    @classmethod
    def execute(cls, video, filename_prefix, container, video_codec, preset, crf, audio_codec) -> io.NodeOutput:
        codec, quality = cls.resolve_save_args(audio_codec)
        width, height = video.get_dimensions()
        full_output_folder, filename, counter, subfolder, _ = folder_paths.get_save_image_path(
            filename_prefix,
            folder_paths.get_output_directory(),
            width,
            height,
        )

        metadata = None
        if not args.disable_metadata:
            hidden = cls.hidden
            collected = {}
            if hidden is not None:
                if hidden.extra_pnginfo is not None:
                    collected.update(hidden.extra_pnginfo)
                if hidden.prompt is not None:
                    collected["prompt"] = hidden.prompt
            metadata = collected or None

        file = f"{filename}_{counter:05}_.{container}"
        write_video(
            os.path.join(full_output_folder, file),
            video,
            container=container,
            video_codec=video_codec,
            preset=preset,
            crf=crf,
            audio_codec=codec,
            audio_quality=quality,
            metadata=metadata,
        )
        return io.NodeOutput(video, ui=ui.PreviewVideo([ui.SavedResult(file, subfolder, io.FolderType.output)]))
