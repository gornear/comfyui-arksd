"""ArkSD subtitle and audio saving nodes.

``ArkSD_SaveSubtitle`` writes SRT or JSONL subtitle text to disk, detecting the
format from the content when asked to. ``ArkSD_SaveAudio`` writes one or more
ComfyUI AUDIO tracks as mp3, flac, wav, or ogg_opus, reusing ComfyUI's ``av``-based
encoder.
"""

import io as _io
import logging
import os

import av
import folder_paths

import comfy.audio

from comfy_api.latest import io

LOGGER = logging.getLogger("arksd")

SUBTITLE_FORMATS = ["auto", "srt", "jsonl"]
MP3_QUALITIES = ["V0", "128k", "320k"]
OPUS_QUALITIES = ["64k", "96k", "128k", "192k", "320k"]
OUTPUT_DIRS = ["output", "temp"]

# ogg_opus only supports 48000 Hz.
OPUS_SAMPLE_RATE = 48000


def detect_format(text: str) -> str:
    """Return ``"srt"`` when the text looks like SRT, else ``"jsonl"``."""
    return "srt" if "-->" in (text or "") else "jsonl"


def _output_directory(folder: str) -> str:
    if folder == "temp":
        return folder_paths.get_temp_directory()
    return folder_paths.get_output_directory()


def track_suffix(audio: dict) -> str:
    """Return ``"-<track_type>"`` for a separated track, else an empty string."""
    track_type = audio.get("track_type")
    return f"-{track_type}" if track_type else ""


def _unwrap(value):
    """Return the scalar inside a one-element list, or the value itself."""
    if isinstance(value, list):
        return value[0] if value else None
    return value


def resolve_format(value) -> tuple[str, str | None]:
    """Return ``(format, quality)`` from a DynamicCombo value.

    With ``is_input_list`` the value arrives as a one-element list of dicts
    whose fields are themselves one-element lists, so both layers are
    unwrapped. ``flac`` has no quality option, so its quality is None.
    """
    value = _unwrap(value)
    return _unwrap(value["format"]), _unwrap(value.get("quality"))


def _encode_audio(waveform, sample_rate: int, file_format: str, quality: str) -> bytes:
    """Encode a ``[C, N]`` float waveform to the requested container."""
    if file_format == "ogg_opus":
        if sample_rate != OPUS_SAMPLE_RATE:
            waveform = comfy.audio.resample(waveform, sample_rate, OPUS_SAMPLE_RATE)
            sample_rate = OPUS_SAMPLE_RATE
        container_format, codec = "ogg", "libopus"
    elif file_format == "mp3":
        container_format, codec = "mp3", "libmp3lame"
    elif file_format == "wav":
        container_format, codec = "wav", "pcm_s16le"
    else:
        container_format, codec = "flac", "flac"

    layout = "mono" if waveform.shape[0] == 1 else "stereo"
    buffer = _io.BytesIO()
    container = av.open(buffer, mode="w", format=container_format)
    stream = container.add_stream(codec, rate=sample_rate, layout=layout)
    if file_format == "mp3":
        if quality == "V0":
            stream.codec_context.qscale = 1
        else:
            stream.bit_rate = int(quality.rstrip("k")) * 1000
    elif file_format == "ogg_opus":
        stream.bit_rate = int(quality.rstrip("k")) * 1000

    frame = av.AudioFrame.from_ndarray(
        waveform.movedim(0, 1).reshape(1, -1).float().numpy(),
        format="flt",
        layout=layout,
    )
    frame.sample_rate = sample_rate
    frame.pts = 0
    container.mux(stream.encode(frame))
    container.mux(stream.encode(None))
    container.close()
    return buffer.getvalue()


class ArkSD_SaveSubtitle(io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="ArkSD_SaveSubtitle",
            display_name="ArkSD Save Subtitle",
            category="api node/ArkSD",
            description=(
                "Save subtitle text (SRT or JSONL) to the ComfyUI output "
                "directory. With format 'auto' the type is detected from the "
                "content: SRT when it contains '-->', otherwise JSONL."
            ),
            is_output_node=True,
            inputs=[
                io.String.Input("subtitles", multiline=True, default="", tooltip="Subtitle text to save."),
                io.String.Input("filename_prefix", default="subtitle/ComfyUI"),
                io.Combo.Input("format", options=SUBTITLE_FORMATS, default="auto"),
                io.Combo.Input("output_dir", options=OUTPUT_DIRS, default="output"),
            ],
            outputs=[io.String.Output("file_path", tooltip="Path of the written subtitle file.")],
        )

    @classmethod
    def execute(cls, subtitles, filename_prefix, format, output_dir) -> io.NodeOutput:
        text = subtitles or ""
        if not text.strip():
            # An empty subtitle is a valid no-op: the upstream node may not have
            # requested subtitles. Skip rather than fail the whole workflow.
            LOGGER.info("[ArkSD] no subtitle text to save; skipping")
            return io.NodeOutput("")

        file_format = detect_format(text) if format == "auto" else format
        full_folder, filename, counter, subfolder, _ = folder_paths.get_save_image_path(
            filename_prefix, _output_directory(output_dir)
        )
        file = f"{filename}_{counter:05}.{file_format}"
        path = os.path.join(full_folder, file)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        LOGGER.info("[ArkSD] saved subtitle %s", path)
        return io.NodeOutput(path)


class ArkSD_SaveAudio(io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id="ArkSD_SaveAudio",
            display_name="ArkSD Save Audio",
            category="api node/ArkSD",
            description=(
                "Save one or more audio tracks as mp3, flac, wav, or ogg_opus. "
                "Accepts a list, so every track from ArkSD Audio Separate is "
                "written in one run; separated tracks get a '-<type>' filename "
                "suffix."
            ),
            is_output_node=True,
            is_input_list=True,
            inputs=[
                io.Audio.Input("audio", tooltip="Audio to save. A list is written track by track."),
                io.String.Input("filename_prefix", default="audio/ComfyUI"),
                io.DynamicCombo.Input(
                    "format",
                    options=[
                        io.DynamicCombo.Option(
                            "mp3",
                            [io.Combo.Input("quality", options=MP3_QUALITIES, default="V0")],
                        ),
                        io.DynamicCombo.Option("flac", []),
                        io.DynamicCombo.Option("wav", []),
                        io.DynamicCombo.Option(
                            "ogg_opus",
                            [io.Combo.Input("quality", options=OPUS_QUALITIES, default="128k")],
                        ),
                    ],
                    tooltip="flac and wav are lossless and have no quality setting.",
                ),
                io.Combo.Input("output_dir", options=OUTPUT_DIRS, default="output"),
            ],
            outputs=[io.String.Output("file_paths", is_output_list=True, tooltip="Paths of the written audio files.")],
        )

    @classmethod
    def execute(cls, audio, filename_prefix, format, output_dir) -> io.NodeOutput:
        # is_input_list makes every input a list; scalars are taken from index 0.
        tracks = audio
        prefix = filename_prefix[0]
        file_format, quality_value = resolve_format(format)
        folder = _output_directory(output_dir[0])

        full_folder, filename, counter, _, _ = folder_paths.get_save_image_path(prefix, folder)
        paths = []
        for track in tracks:
            if track is None:
                continue
            waveform = track["waveform"]
            if waveform.dim() == 3:
                waveform = waveform[0]
            payload = _encode_audio(waveform, int(track["sample_rate"]), file_format, quality_value)
            file = f"{filename}{track_suffix(track)}_{counter:05}.{file_format}"
            path = os.path.join(full_folder, file)
            with open(path, "wb") as handle:
                handle.write(payload)
            paths.append(path)
            counter += 1
        LOGGER.info("[ArkSD] saved %d audio file(s)", len(paths))
        return io.NodeOutput(paths)
